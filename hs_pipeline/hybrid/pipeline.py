"""Run one hybrid episode: story.json -> mp4 + full log.

    run_hybrid(story_path, out_dir, W, H, tag=..., final=True, keep_frames=...)

Steps (each one is a module above, so a new hybrid episode needs only a story):

 1 stock    every stock still resolved (downloaded, license recorded) and
            checked against LICENSES.csv
 2 voice    narration synthesized per caption chunk, durations measured
 3 timeline AUDIO FIRST: chunk timings -> segment windows + word timings
 4 cutaway  the 2D window retimed to its segment and rendered (plates burnt in)
 5 audio    narration + SFX bed, one track normalized to -14 LUFS
 6 picture  frame loop -> H.264/AAC
 7 qc       encode / audio / caption / picture / license gates + contact sheet
 8 sheet    the review sheet (whole timeline, caption band + UI-safe line)

The pipeline module `hs_pipeline.modules.hybrid` calls this twice: a 540x960
preview that must pass, then the 1080x1920 final for the same story hash.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import captions as CAP
from . import compose as COMP
from . import cutaway as CUT
from . import qc as QCH
from ..common import input_hash
from . import stock as STK
from . import timeline as TL
from . import voice as V

ROOT = Path(__file__).resolve().parents[2]


def _style(story: dict) -> dict:
    p = ROOT / story["style"] if story.get("style") else None
    return json.loads(p.read_text()) if p and p.exists() else {}


def run_hybrid(story_path: Path | str, out_dir: Path | str, W: int = 1080, H: int = 1920, tag: str | None = None,
               final: bool = True, keep_frames: bool = False, only: str | None = None, log=print) -> dict:
    """only="cutaway": render the 2D insert and stop (a 1080 cutaway + a 1080
    frame loop do not fit one short call window on a bare box; the next call
    resumes from the on-disk frames)."""
    story_path, out_dir = Path(story_path), Path(out_dir)
    story = json.loads(story_path.read_text())
    if story.get("mode") != "hybrid":
        raise ValueError(f"{story_path} is mode {story.get('mode')!r}, not 'hybrid'")
    story["_style"] = _style(story)
    fps = int(story.get("fps", 30))
    tag = tag or f"{story['id']}_{W}"
    work = out_dir / f"{tag}_work"
    work.mkdir(parents=True, exist_ok=True)
    hy = story.get("hybrid") or {}
    if hy.get("final_size") and final:
        W, H = hy["final_size"]
    out = {"story": str(story_path), "id": story["id"], "mode": "hybrid", "size": f"{W}x{H}", "fps": fps,
           "final": final, "steps": {}, "style": story.get("_style", {}).get("name")}

    # 1 ---------------------------------------------------------------- stock
    lic_files, layers = [], {}
    for seg in story["segments"]:
        if seg.get("kind") != "stock":
            continue
        stills = seg.get("stills") or ([seg["still"]] if seg.get("still") else [])
        if not stills:
            raise ValueError(f"stock segment {seg['id']} has no still(s)")
        objs, moves = [], []
        for st in stills:
            r = STK.resolve(st, ROOT, story["id"], allow=hy.get("allow_licenses"))
            lic_files.append(r["path"])
            objs.append(STK.Still(r["path"], W, H, crop=st.get("crop")))
            moves.append(st.get("move") or {})
            log(f"  stock {seg['id']}: {Path(r['path']).name} [{r['license'].get('license')}] "
                f"{r['size']} move={moves[-1]}")
        layers[seg["id"]] = {"kind": "stock", "stills": objs, "moves": moves,
                             "cut_at": seg.get("cut_at") or []}
    lic = QCH.license_gates(ROOT, lic_files, STK.lic_ok)
    out["license_qc"] = lic

    # 2 ---------------------------------------------------------------- voice
    narr = story.get("narration") or {}
    cp = story.get("captions") or {}
    chunks0 = []
    for line in narr.get("lines") or []:
        for ci, text in enumerate(TL.chunk_line(line["text"], int(cp.get("max_words", 9)), int(cp.get("max_chars", 46)))):
            chunks0.append({"id": f"{line['id']}_{ci}", "text": text})
    wavs = V.synth(chunks0, narr.get("voice", "M1"), narr.get("lang", "en"), float(narr.get("speed", 1.0)),
                   work)
    out["steps"]["voice"] = {"chunks": len(wavs), "durs": {k: v["dur"] for k, v in wavs.items()},
                             "voice": narr.get("voice", "M1"), "speed": float(narr.get("speed", 1.0)),
                             "engine": "supertonic-3 (ONNX, local)"}
    log(f"  voice: {len(wavs)} chunks, total speech {sum(v['dur'] for v in wavs.values()):.2f}s")

    # 3 ------------------------------------------------------------- timeline
    tl = TL.build(story, {k: v["dur"] for k, v in wavs.items()})
    out["timeline"] = {k: tl[k] for k in ("duration_s", "end_voice", "wpm", "n_words", "word_source")}
    out["timeline"]["segments"] = [{k: s[k] for k in ("id", "kind", "t0", "t1", "dur", "voice_t0", "voice_t1")}
                                   for s in tl["segments"]]
    (work / "timeline.json").write_text(json.dumps(tl, indent=1))
    log(f"  timeline: {tl['duration_s']}s, {tl['n_words']} words, {tl['wpm']} wpm, "
        f"{len(tl['segments'])} segments")

    # 4 -------------------------------------------------------------- cutaway
    cap_band = tuple(cp.get("band") or CAP.DEFAULT_BAND)
    for seg in tl["segments"]:
        if seg.get("kind") != "cutaway":
            continue
        cspec = story.get("cutaway") or {}
        src_path = ROOT / (cspec.get("story") or story["story"])
        src = json.loads(src_path.read_text())
        cstory = CUT.build(src, tuple(seg.get("window") or cspec.get("window")),
                           round(seg["dur"] - float(story.get("cutaway_pre_s", 0.0)), 3),
                           drop=tuple(cspec.get("drop") or ("hook",)),
                           labels={k: v for k, v in (cspec.get("labels") or {}).items()},
                           keep_audio=False, fill=cspec.get("fill"))
        parts = cspec.get("parts") or (src.get("asset") or {}).get("path")
        cdir = work / f"cut_{seg['id']}"
        meta_p = cdir / "cut_meta.json"
        key = input_hash([], [W, H, str(cap_band), cstory])
        meta = json.loads(meta_p.read_text()) if meta_p.exists() else {}
        have = len(list((cdir / "cutaway_frames").glob("*.jpg"))) if (cdir / "cutaway_frames").exists() else 0
        if meta.get("key") == key and have == meta.get("n"):
            info = {"frames_dir": str(cdir / "cutaway_frames"), "n": have, "fps": fps,
                    "labels": meta.get("labels") or [], "render": {"resumed": True}, "reused": True}
            log(f"  cutaway {seg['id']}: reused {have} frames from a previous call")
        else:
            info = CUT.render(cstory, parts, cdir, W, H, caption_band=cap_band, log=log)
            meta_p.write_text(json.dumps({"key": key, "n": info["n"], "labels": info["labels"],
                                          "render": info["render"]}, indent=1, default=str))
        layers[seg["id"]] = {"kind": "cutaway", "frames_dir": info["frames_dir"], "n": info["n"]}
        out["steps"].setdefault("cutaway", {})[seg["id"]] = {
            "frames": info["n"], "source": cspec.get("story"), "window": seg.get("window") or cspec.get("window"),
            "scale": cstory.get("hybrid_source", {}).get("scale"), "labels": info["labels"],
            "render": info["render"]}
        (work / f"cut_{seg['id']}_story.json").write_text(json.dumps(cstory, indent=1))
    if only == "cutaway":
        out["steps"]["partial"] = "cutaway only"
        (work / "hybrid_log.json").write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str))
        log("  cutaway only: stopping before voice/audio (next call resumes)")
        return out

    # 5 ---------------------------------------------------------------- audio
    narr_wav = work / "narration.wav"
    V.assemble(tl, wavs, narr_wav)
    level = V.level_report(narr_wav, tl)
    events, beds = [], []
    for seg in tl["segments"]:
        for ev in seg.get("sfx") or []:
            t = seg["t0"] + float(ev.get("at", 0.0))
            events.append({**ev, "t": round(t, 3)})
    from overlay_qc.audio import mix
    au = story.get("audio") or {}
    amix = mix(tl["duration_s"], events, work / "mix.wav", au.get("drone", {"base_hz": 55.0, "level_db": -22.0}),
               float(au.get("lufs", -14.0)), beds=beds, fps=fps, narration=narr_wav,
               duck_voice_db=float(au.get("duck_voice_db", -7.0)))
    out["steps"]["audio"] = {**{k: amix.get(k) for k in ("lufs", "true_peak", "lra", "narration")},
                             "events": len(events), "voice_level": level}
    log(f"  audio: {amix['lufs']} LUFS, TP {amix['true_peak']}, voiced {level['voiced_frac']}")

    # 6 -------------------------------------------------------------- picture
    caps = CAP.Captions(W, H, {"captions": cp}, band=cap_band, font_px=cp.get("font_px_at_1080"),
                        max_width=float(cp.get("max_width", 0.86)), uppercase=bool(cp.get("uppercase", False)),
                        max_lines=int(cp.get("max_lines", 3)))
    mp4 = out_dir / f"{tag}.mp4"
    comp = COMP.render(story, tl, layers, W, H, fps, mp4, work / "mix.wav", caps, log=log,
                       crf=int((story.get("encode") or {}).get("crf", 17 if final else 21)),
                       preset=(story.get("encode") or {}).get("preset", "slow" if final else "veryfast"))
    out["probe"] = comp["probe"]
    out["mp4"] = str(mp4)

    # 7 ------------------------------------------------------------------ qc
    recs = caps.records(tl)
    durs = tuple((story.get("hybrid") or {}).get("duration_s") or (20.0, 25.0))
    g_enc = QCH.encode_gates(comp["probe"], W, H, fps, durs)
    g_aud = QCH.audio_gates(amix, level)
    g_cap = QCH.caption_gates(recs, tl, W, H, band=cap_band, max_w=float(cp.get("max_width", 0.86)),
                              max_lines=int(cp.get("max_lines", 3)))
    g_pic = QCH.picture_gates(comp["stats"], tl, fps)
    why = g_enc["why"] + g_aud["why"] + g_cap["why"] + g_pic["why"] + lic["why"]
    out["qc"] = {"encode": g_enc, "audio": g_aud, "captions": g_cap, "picture": g_pic, "license": lic,
                 "pass": not why, "why": why}
    out["captions"] = recs
    (work / "frame_stats.json").write_text(json.dumps(comp["stats"]))
    (work / "qc.json").write_text(json.dumps(out["qc"], indent=1, ensure_ascii=False))
    log(f"  qc: {'PASS' if not why else 'FAIL'} {why}")
    if keep_frames:
        out["captions_preview"] = str(work / "captions.json")
        (work / "captions.json").write_text(json.dumps(recs, indent=1, ensure_ascii=False))
    (work / "hybrid_log.json").write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str))
    return out
