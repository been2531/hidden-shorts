"""One command builds any of the six @HiddenSystemsX formats end to end.

    python3 -m nfmt.build --list
    python3 -m nfmt.build paper_diagram                 # -> out/nfmt/hs_style1_paper_diagram.mp4
    python3 -m nfmt.build doodle_story --tag v2         # -> out/nfmt/hs_style4_doodle_story_v2.mp4
    python3 -m nfmt.build quiz_pe --rate +3%
    python3 -m nfmt.build kurzgesagt --voice en-US-AndrewMultilingualNeural
    python3 -m nfmt.build minimal_icon --story episodes/hs_v3_csat.json   # JSON-driven format

Chain (identical for all six):
    edge-tts narration (service WordBoundary = the caption clock)
      -> padded track                    nfmt.engine.build_track   (amp.audio arithmetic)
      -> 1-3 word captions               <format>.captions_cls
      -> voice chain to -14 LUFS         amp.audio.voice_process
      -> SFX from the format's cue map   nfmt.snd + <format>.sfx
      -> master to -14.5 LUFS + limiter  amp.sfx.master
      -> frames + H.264/AAC encode       <format>.renderer + encode()
      -> mp4 QA 14 checks                amp.qa
      -> style gate (per format)         nfmt.style_qc / style_vec_qc / spot.qc

Everything the formats import lives in this repo, so a clean checkout runs with no
`/workspace` paths and no whisper pass.
"""
import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import config
from . import engine

# the repo root holds amp/ (audio chain + QA) and q5/ (style 5)
sys.path.insert(0, str(config.REPO2))


def encode(frames_iter, wav, out_mp4, crf=18, preset="medium", noise=0.7):
    """Raw RGB frames + one wav -> H.264/AAC 1080x1920 30 fps (faststart)."""
    cmd = ["nice", "-n", "19", config.ffmpeg(), "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{config.W}x{config.H}",
           "-r", str(config.FPS), "-i", "-",
           "-i", str(wav), "-filter_complex",
           f"[0:v]noise=alls={noise}:allf=t+u[v];[1:a]anull[a]",
           "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
           "-pix_fmt", "yuv420p", "-r", str(config.FPS), "-threads", "3",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
           "-movflags", "+faststart", "-shortest", str(out_mp4)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = 0
    for fr in frames_iter:
        p.stdin.write(fr)
        n += 1
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("ffmpeg encode failed")
    return n


# ------------------------------------------------------------------ registry
def registry():
    """name -> format instance factory. Imported lazily so `--list` never pays for PIL/numpy."""
    from .formats import FORMATS
    return FORMATS


def make(name):
    reg = registry()
    if name not in reg:
        raise SystemExit(f"unknown format {name!r}; --list shows {sorted(reg)}")
    return reg[name]()


# ------------------------------------------------------------------ style gate
def style_report(name, fmt, mp4, total, log):
    """The format's own 'does this look like the reference channel' gate, on real frames."""
    kind = getattr(fmt, "style_gate", None)
    if not kind:
        return None
    n = getattr(fmt, "style_frames", 15)
    times = [i * (total - 0.4) / max(1, n - 1) for i in range(n)]
    try:
        if kind == "vec":
            from . import style_vec_qc as qc
        elif kind == "spot":
            from .spot import qc
        else:
            from . import style_qc as qc
        res = qc.report(str(mp4), times)
        log["style_qc"] = {"pass": res["pass"], "checks": res["checks"],
                           "worst": {k: (min if k in ("bg",) else max)(r[k] for r in res["frames"])
                                     for k in ("n90", "sat_hi", "soft", "bg") if k in res["frames"][0]}}
        return res
    except Exception as e:                       # noqa: BLE001 — a gate failure must not lose a render
        log["warnings"].append(f"style gate failed to run: {e.__class__.__name__}: {e}")
        return None


# ------------------------------------------------------------------ the chain
def build(name, voice=None, rate=None, tag=None, out_dir=None, lufs_target=-14.5, caption_cuts=True,
          story=None):
    fmt = make(name)
    if story:                                    # data-driven formats accept a story JSON
        if not hasattr(fmt, "load_story"):
            raise SystemExit(f"format {name!r} does not take --story")
        fmt.load_story(story)
    key = getattr(fmt, "key", None) or getattr(fmt, "name", None) or getattr(fmt, "id", name)
    voice = voice or getattr(fmt, "voice", None) or engine.DEFAULT_VOICE
    rate = rate or getattr(fmt, "rate", None) or engine.DEFAULT_RATE
    run = config.RUNS / (getattr(fmt, "run_id", None) or key)
    work = run / "work"
    work.mkdir(parents=True, exist_ok=True)
    log = {"id": key, "story": getattr(fmt, "id", None), "steps": {}, "warnings": [],
           "tts_engine": "edge-tts", "tts_voice": voice, "tts_rate": rate}
    log["warnings"].extend(getattr(fmt, "story_warnings", []) or [])
    t_all = time.time()

    scenes = fmt.scenes
    log["script_words"] = sum(len(s["text"].split()) for s in scenes)

    # 1. narration: edge-tts + the service's own word boundaries
    t = time.time()
    windows, total, words, info, bd_report = engine.narrate(
        scenes, work, voice, rate, pads=getattr(fmt, "pads", None))
    log["steps"]["tts"] = round(time.time() - t, 2)
    log["word_timing_source"] = "edge-tts WordBoundary"
    log["duration_s"] = round(total, 3)
    log["scene_windows"] = [[round(a, 3), round(b, 3)] for a, b in windows]
    log["timed_words"] = len(words)
    log["word_boundary_report"] = bd_report
    log["edge_lines"] = info
    if not all(r["match"] for r in bd_report):
        log["warnings"].append("boundary tokens != script tokens on some lines")
    if not words:
        raise RuntimeError("no word timings")

    # 1b. the format's own duration standard (3호: 35-50 s; under 25 s is a logged warning)
    tw = getattr(fmt, "timing_warnings", None)
    for msg in (tw(total) if tw else []):
        log["warnings"].append(msg)
        if msg.startswith("short_duration_warn"):
            log["short_duration_warn"] = msg

    # 2. captions (in-frame, 1-3 word contract drawn by the format's own renderer)
    cls = fmt.captions_cls
    if caption_cuts:
        try:
            caps = cls(words, total, cuts=[w[0] for w in windows])
        except TypeError:
            caps = cls(words, total)
    else:
        caps = cls(words, total)
    log["caption_report"] = caps.report()

    # 3. voice chain to -14 LUFS
    from amp import audio, qa
    t = time.time()
    lufs_vo = audio.voice_process(work / "vo.wav", work / "vo_proc.wav")
    log["steps"]["voice_fx"] = round(time.time() - t, 2)

    # 4. frames/sfx handle (some formats hang their cue map on the renderer)
    r = fmt.renderer(words, windows, total, caps)

    # 5. SFX
    from . import snd
    from amp.sfx import master as amp_master
    t = time.time()
    trk = snd.Track(total)
    sfx = getattr(r, "sfx", None) or getattr(fmt, "sfx", None)
    if sfx is not None:
        sfx(trk, words, windows, total)
    trk.write(work / "fx.wav")
    log["sfx_events"] = trk.log
    log["steps"]["sfx"] = round(time.time() - t, 2)

    # 6. master mix to -14.5 LUFS
    t = time.time()
    lufs = amp_master(work / "vo_proc.wav", work / "fx.wav", work / "mix.wav", target=lufs_target)
    log["steps"]["master"] = round(time.time() - t, 2)
    log["lufs_mix"] = round(lufs, 2)
    log["lufs_vo"] = round(lufs_vo, 2)

    # 7. frames + encode
    t = time.time()
    n = encode(r.frames(), work / "mix.wav", run / f"{key}.mp4", **getattr(fmt, "encode", {}))
    dt = time.time() - t
    log["steps"]["frames+encode"] = round(dt, 2)
    log["frames"] = n
    log["render_s"] = round(dt, 2)
    log["s_per_frame"] = round(dt / max(1, n), 4)

    # 7b. canvas text budget (data-driven formats measure it while drawing)
    tq = getattr(r, "text_qc", None)
    if tq is not None:
        log["text_qc"] = tq

    # 8. QA 14 checks
    t = time.time()
    q = qa.run(run / f"{key}.mp4", dur_range=getattr(fmt, "dur_range", (15.0, 22.5)),
               caption_report=log["caption_report"])
    log["qa"] = {"pass": q["pass"], "n": len(q["checks"]),
                 "passed": sum(1 for v in q["checks"].values() if v is True),
                 "failed": [k for k, v in q["checks"].items() if v is False],
                 "checks": q["checks"]}
    log["steps"]["qa"] = round(time.time() - t, 2)

    # 9. style gate on real frames (paper / vector / spot)
    g = style_report(key, fmt, run / f"{key}.mp4", total, log)
    if g is not None:
        log["style_gate_pass"] = bool(g["pass"])

    # 10. deliverable name
    base = getattr(fmt, "out_name", f"hs_{key}.mp4")
    if tag:
        base = base[:-4] + f"_{tag}.mp4" if base.endswith(".mp4") else f"{base}_{tag}.mp4"
    dest_dir = Path(out_dir) if out_dir else config.OUT
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / base
    shutil.copyfile(run / f"{key}.mp4", dest)
    log["mp4"] = str(dest)
    log["wall_s"] = round(time.time() - t_all, 2)

    (run / "build_log.json").write_text(json.dumps(log, indent=1))
    print(json.dumps({k: log.get(k) for k in ("id", "story", "duration_s", "frames", "render_s",
                                              "wall_s", "lufs_mix", "word_timing_source", "mp4")},
                     indent=1))
    print("QA", "PASS" if log["qa"]["pass"] else f"FAIL {log['qa']['failed']}",
          f"({log['qa']['passed']}/{log['qa']['n']})",
          "| style gate", {True: "PASS", False: "FAIL", None: "n/a"}[log.get("style_gate_pass")],
          "| text gate", {True: "PASS", False: "FAIL", None: "n/a"}.get(
              (log.get("text_qc") or {}).get("pass")),
          f"| {log['lufs_mix']} LUFS",
          "| SHORT" if log.get("short_duration_warn") else "",
          "|", f"{log['duration_s']} s")
    return log, dest


# ------------------------------------------------------------------ smoke test
def _fake_timeline(fmt, wps=3.0, gap=0.36):
    """Plausible timings without TTS, for the smoke test and composition stills."""
    t, words, windows = 0.25, [], []
    for sc in fmt.scenes:
        toks = sc["text"].split()
        d = max(1.0, len(toks) / wps) + float(sc.get("hold", 0.0))
        for k, w in enumerate(toks):
            s = t + k * d / max(1, len(toks))
            words.append({"w": w, "s": round(s, 3), "e": round(s + d / max(1, len(toks)) * 0.9, 3)})
        windows.append([round(t, 3), round(t + d, 3)])
        t += d + gap
    return words, windows, round(t, 3)


def smoke(out=None):
    """Build one frame per format with fake timings: proves imports, fonts, geometry and the
    caption renderer run in this checkout without a single TTS call. No mp4, no encode."""
    from PIL import Image
    dest = (Path(out) if out else config.OUT) / "_smoke"
    dest.mkdir(parents=True, exist_ok=True)
    rows = []
    for name in registry():
        fmt = make(name)
        words, windows, total = _fake_timeline(fmt)
        try:
            caps = fmt.captions_cls(words, total, cuts=[w[0] for w in windows])
        except TypeError:
            caps = fmt.captions_cls(words, total)
        r = fmt.renderer(words, windows, total, caps)
        fr = next(r.frames())
        im = Image.frombytes("RGB", (config.W, config.H), fr)
        png = dest / f"{getattr(fmt, 'key', name)}.png"
        im.save(png)
        rows.append((name, getattr(fmt, "out_name", "-"), len(words), png))
        print(f"OK  {name:14} frame 1080x1920 · {len(words)} words · {png}")
    print(f"smoke: {len(rows)}/{len(registry())} formats rendered a frame")
    return rows


def main():
    ap = argparse.ArgumentParser(description="Build one @HiddenSystemsX format end to end.")
    ap.add_argument("format", nargs="?", help="format id (see --list)")
    ap.add_argument("--list", action="store_true", help="list the six formats and exit")
    ap.add_argument("--smoke", action="store_true",
                    help="render one frame per format with fake timings (no TTS, no encode)")
    ap.add_argument("--voice", default=None, help=f"edge-tts voice (default {engine.DEFAULT_VOICE})")
    ap.add_argument("--rate", default=None, help=f"edge-tts rate (default {engine.DEFAULT_RATE})")
    ap.add_argument("--tag", default=None, help="suffix for the deliverable, e.g. v2")
    ap.add_argument("--out", default=None, help="output directory (default <repo>/out/nfmt)")
    ap.add_argument("--lufs", type=float, default=-14.5, help="master target (default -14.5)")
    ap.add_argument("--story", default=None,
                    help="story JSON for data-driven formats (minimal_icon); omit for the built-in episode")
    ap.add_argument("--no-caption-cuts", action="store_true",
                    help="do not pass scene cut times to the caption chunker")
    a = ap.parse_args()
    if a.smoke:
        smoke(a.out)
        return
    if a.list or not a.format:
        reg = registry()
        print(f"{'format':14} {'deliverable':34} {'dur target':12} voice")
        for k, cls in reg.items():
            f = cls()
            v = getattr(f, "voice", None) or engine.DEFAULT_VOICE
            r = getattr(f, "rate", None) or engine.DEFAULT_RATE
            print(f"{k:14} {getattr(f, 'out_name', '-'):34} "
                  f"{str(getattr(f, 'dur_range', (15.0, 22.5))):12} {v} {r}")
        return
    build(a.format, a.voice, a.rate, a.tag, a.out, a.lufs, not a.no_caption_cuts, a.story)


if __name__ == "__main__":
    main()
