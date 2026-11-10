"""End-to-end: storyboard JSON -> TTS -> align -> captions -> visuals -> mp4 -> QA.
Usage: python3 -m amp.run storyboards/x.json [--out DIR] [--min 45 --max 90]"""
import argparse, json, os, time, wave
from pathlib import Path
from . import storyboard, tts, align, audio, captions, visuals, render, qa, sfx
from .config import ROOT

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("sb"); ap.add_argument("--out"); ap.add_argument("--min", type=float, default=45); ap.add_argument("--max", type=float, default=90)
    a = ap.parse_args(); sb = storyboard.load(a.sb)
    out = Path(a.out or f"out/{sb['id']}"); log = produce(a.sb, sb, out, a.min, a.max, verbose=True)
    return 0 if log["qa"]["pass"] else 2

MECH_SPEED, MECH_PAUSE = 0.88, 0.45   # template default: mechanism beats read ~12% slower and hold 0.45 s after the line

def produce(sb_path, sb, out, dmin=45, dmax=90, verbose=False):
    """Deterministic chain: shots(cache) -> TTS -> align -> captions -> voice/sfx mix -> visuals+encode -> QA. Returns log dict."""
    from . import shots
    out = Path(out); out.mkdir(parents=True, exist_ok=True); work = out / "work"; work.mkdir(exist_ok=True)
    log = {"storyboard": str(sb_path), "steps": {}}; t0 = time.time()
    def step(name, t): log["steps"][name] = round(time.time() - t, 2)
    t = time.time()
    from tools.prerender_gate import run as prerender_run
    pre = prerender_run(sb)
    log["prerender"] = pre
    step("prerender", t)
    if not pre.get("ok"):
        log["publish_status"] = "DRAFT"
        log["qa"] = {"pass": False, "why": pre.get("why"), "checks": {"prerender_ok": False}}
        (out / "render_log.json").write_text(json.dumps(log, indent=2, default=str))
        if verbose: print(json.dumps(log, indent=2, default=str))
        return log
    t = time.time(); log["shots"] = shots.resolve(sb); step("shots", t)
    t = time.time()
    from tools.blender_hook import apply_hybrid_hook
    log["blender_hook"] = apply_hybrid_hook(sb, out)
    step("blender_hook", t)
    # Mechanism beats (scene "beat": "mechanism") explain the principle: slower read + a held pause after the line, so the
    # viewer sees each state (press -> cam turns -> locks -> press again -> retracts). Defaults MECH_SPEED / MECH_PAUSE;
    # storyboard "mechanism": {"speed_factor": .., "pause_s": ..} or per-scene "speed" / "pause_after" override.
    mech = {"speed_factor": MECH_SPEED, "pause_s": MECH_PAUSE, **sb.get("mechanism", {})}
    is_mech = [s.get("beat") == "mechanism" for s in sb["scenes"]]
    t = time.time(); items = [{"text": s["narration"], "out": str(work / f"vo_{i:02d}.wav"),
                               **({"speed": round(s.get("speed", sb["speed"] * mech["speed_factor"]), 3)} if is_mech[i] or "speed" in s else {})}
                              for i, s in enumerate(sb["scenes"])]
    skip_tts = bool(sb.get("skip_tts")) or os.environ.get("AMP_SKIP_TTS", "").strip() in {"1", "true", "yes"}
    if skip_tts:
        from .audio import SR
        for i, sc in enumerate(sb["scenes"]):
            dur = max(1.6, min(3.6, len(sc["narration"].split()) / 2.6))
            n = int(dur * SR)
            with wave.open(items[i]["out"], "wb") as fh:
                fh.setnchannels(1); fh.setsampwidth(2); fh.setframerate(SR); fh.writeframes(b"\x00\x00" * n)
        log["tts"] = "skipped"
    else:
        tts.synthesize(items, sb["voice"], sb["lang"], sb["speed"], work)
    step("tts", t)
    pads = sb.get("pads", {})
    extra = [s.get("pause_after", mech["pause_s"] if is_mech[i] else 0.0) for i, s in enumerate(sb["scenes"])]
    t = time.time(); windows, total = audio.build_track([x["out"] for x in items], work / "vo.wav", extra=extra, **{k: pads[k] for k in ("lead", "gap", "tail") if k in pads}); step("audio_track", t)
    spans = audio.build_track.spans
    fallback = [(s["narration"], *spans[i]) for i, s in enumerate(sb["scenes"])]
    t = time.time()
    if skip_tts:
        words = align.spread_words(fallback); (work / "words.json").write_text(json.dumps(words)); wsrc = "skip_tts"
    else:
        words, wsrc = align.words(work / "vo.wav", work / "words.json", work, sb["lang"],
            fallback_scenes=fallback)
    step("align", t)
    log["word_timing_source"] = wsrc
    if not words: raise RuntimeError("no word timings - captions would be empty; refusing to render")
    cap_style = sb.get("caption_style") or "keyword_chunks"
    if cap_style == "keywords":
        cap_kw = captions.keyword_events(sb, windows, words)
    elif cap_style in {"keyword_chunks", "chunks"}:
        cap_kw = captions.chunk_events(sb, windows, words)
    else:
        cap_kw = None
    t = time.time(); cap = captions.build_ass(words, work / "captions.ass", total, style=cap_style, keywords=cap_kw)
    cap["words"] = len(words); cap["script_words"] = sum(len(s["narration"].split()) for s in sb["scenes"]); step("captions", t)
    t = time.time()
    if skip_tts:
        import shutil; shutil.copyfile(work / "vo.wav", work / "vo_proc.wav"); lufs = None
    else:
        lufs = audio.voice_process(work / "vo.wav", work / "vo_proc.wav")
    af = "anull"; step("voice_fx+loudness", t)
    final_wav = work / "vo_proc.wav"
    if any(s.get("sfx") for s in sb["scenes"]) or sb.get("ambience") or sb.get("music"):
        t = time.time(); log["sfx"] = sfx.build(sb, windows, words, total, work / "fx.wav", ROOT)
        lufs = sfx.master(work / "vo_proc.wav", work / "fx.wav", work / "mix.wav"); final_wav = work / "mix.wav"; step("sfx+master", t)
    from tools.postrender_gate import gate as postrender_gate, write_alert
    from .qa import write_root_cause, retry_is_allowed, failed_check_ids, same_checks_failed_twice
    attempts = []
    mp4 = out / f"{sb['id']}.mp4"
    n = 0
    spans = None
    rep = None
    post = None
    last_params = {"pipeline": "visuals+encode", "encode": dict(sb.get("encode") or {})}
    for attempt in range(3):
        if attempt > 0:
            log["root_cause"] = write_root_cause(out, rep, post, attempts)
            allowed, reason = retry_is_allowed(last_params, last_params, attempts)
            if not allowed:
                log["retry_stopped"] = reason
                break
        t = time.time(); r = visuals.Renderer(sb, windows, words)
        n = render.encode(r.frames(total), final_wav, work / "captions.ass", af, mp4, **sb.get("encode", {})); step("visuals+encode", t)
        t = time.time(); spans = r.shot_spans()
        focus_samples = []
        boxes = ((cap.get("safe_zone") or {}).get("boxes") or [])
        for i, sc in enumerate(sb.get("scenes") or []):
            v = sc.get("visual") or {}
            fd = v.get("frames")
            if not fd or i >= len(boxes):
                continue
            frames = sorted(Path(fd).glob("*.jpg"))
            if not frames:
                continue
            focus_samples.append({"path": str(frames[len(frames) // 2]), "caption_bbox": boxes[i]["bbox"],
                                  "label": v.get("label", str(i))})
        camera_plan = None
        all_samples = []
        for sc in sb.get("scenes") or []:
            fd = (sc.get("visual") or {}).get("frames")
            if not fd:
                continue
            pj = Path(fd) / "camera_plan.json"
            if not pj.exists():
                continue
            try:
                doc = json.loads(pj.read_text())
            except Exception:
                continue
            if camera_plan is None:
                camera_plan = {k: v for k, v in doc.items() if k != "samples"}
            all_samples.extend(doc.get("samples") or [])
        if camera_plan is not None:
            camera_plan["samples"] = all_samples
        rep = qa.run(mp4, (dmin, dmax), caption_report=cap, shorts=sb.get("qa_shorts"), spans=spans,
                     focus_samples=focus_samples, camera_plan=camera_plan); step("qa", t)
        angles = [b.get("angle") for b in (camera_plan or {}).get("beats") or []] or None
        post = postrender_gate(
            mp4, spans, angles=angles,
            encoded=rep.get("encoded_motion"),
            home_angle=(camera_plan or {}).get("home_angle") or "front",
        )
        failed = failed_check_ids(rep, post)
        attempts.append({"attempt": attempt, "qa_pass": bool(rep.get("pass")),
                         "post_ok": bool(post.get("ok")), "why": post.get("why"),
                         "failed_checks": failed, "params": dict(last_params)})
        if post.get("ok") and rep.get("pass"):
            break
        if attempt > 0 and same_checks_failed_twice(attempts):
            log["retry_stopped"] = "same check failed twice"
            log["root_cause"] = write_root_cause(out, rep, post, attempts)
            break
    log["postrender"] = post
    log["render_attempts"] = attempts
    failed_final = (post and not post.get("ok")) or (rep and not rep.get("pass"))
    if failed_final:
        log["publish_status"] = "DRAFT"
        log["root_cause"] = write_root_cause(out, rep, post, attempts)
        log["alert"] = write_alert(out, (post or {}).get("why") or ["qa failed"], extra=f"attempts={len(attempts)}")
    from tools.video_review import write_review
    log["video_review"] = write_review(
        {"prerender": log.get("prerender"), "postrender": post, "qa": rep,
         "encoded_motion": (rep or {}).get("encoded_motion"),
         "publish_status": log.get("publish_status")},
        out / "video_review.md",
    )
    log.update(windows=windows, total=round(total, 3), frames=n, captions=cap, qa=rep, spans=spans, wall_s=round(time.time() - t0, 2))
    (out / "render_log.json").write_text(json.dumps(log, indent=2, default=str))
    if verbose: print(json.dumps(log, indent=2, default=str))
    return log

if __name__ == "__main__": raise SystemExit(main())
