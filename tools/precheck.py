#!/usr/bin/env python3
"""Audio/caption preflight with no 3D render.

    nice -n 19 python3 tools/precheck.py storyboards/hs_018_ai_glasses.json

Runs TTS (cached when possible), measures duration and beat lengths from
the same pads/mechanism rules as amp.run.produce, lints authored captions,
and checks overflow / Shorts safe-zone using amp.captions. Thresholds match
Routinizer QA in amp/qa.py (duration_range, beat_range ±0.05 s, onset_max,
captions_no_overflow, captions_in_safe_zone). Exits 0 on pass, 2 on fail,
10 if the storyboard will not load.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from amp import audio, captions, storyboard, tts  # noqa: E402

MECH_SPEED, MECH_PAUSE = 0.88, 0.45  # must match amp/run.py

BEAT_TOL = 0.05  # amp/qa.py: lo - 0.05 <= length <= hi + 0.05


def _vo_onset(wav: Path) -> float:
    """Same silencedetect settings as amp/qa.py shorts onset check."""
    r = subprocess.run(
        ["ffmpeg", "-i", str(wav), "-af", "silencedetect=n=-35dB:d=0.05", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    m = re.search(r"silence_start: (-?[\d.]+)\s.*?silence_end: ([\d.]+)", r.stderr or "", re.S)
    if m and float(m.group(1)) <= 0.01:
        return float(m.group(2))
    return 0.0


def _shot_spans(sb: dict, windows: list) -> list:
    """Visual beat spans without rasterizing — same split as visuals.Renderer.shot_spans
    for single shots; sequences are split evenly (no ASR cues)."""
    out = []
    for i, sc in enumerate(sb["scenes"]):
        a, b = windows[i]
        v = sc.get("visual") or {}
        if v.get("type") == "sequence":
            shots = v.get("shots") or [{}]
            n = max(1, len(shots))
            for k, sh in enumerate(shots):
                sa = a + (b - a) * k / n
                sb_ = a + (b - a) * (k + 1) / n
                out.append((round(sa, 3), round(sb_, 3), (sh or {}).get("label", f"s{i}.{k}")))
        else:
            out.append((a, b, v.get("label", f"s{i}")))
    return out


def precheck(sb_path: Path) -> dict:
    t0 = time.time()
    sb = storyboard.load(sb_path)
    dmin, dmax = (sb.get("duration_range") or [25, 60])[:2]
    shorts = sb.get("qa_shorts") or {}
    beat_lo, beat_hi = (shorts.get("beat_range") or (1.5, 4.0))[:2]
    onset_max = float(shorts.get("onset_max", 0.3))

    work = ROOT / "out" / sb["id"] / "precheck_work"
    work.mkdir(parents=True, exist_ok=True)

    mech = {"speed_factor": MECH_SPEED, "pause_s": MECH_PAUSE, **(sb.get("mechanism") or {})}
    is_mech = [sc.get("beat") == "mechanism" for sc in sb["scenes"]]
    items = []
    for i, sc in enumerate(sb["scenes"]):
        it = {"text": sc["narration"], "out": str(work / f"vo_{i:02d}.wav")}
        if is_mech[i] or "speed" in sc:
            it["speed"] = round(sc.get("speed", sb["speed"] * mech["speed_factor"]), 3)
        items.append(it)
    tts.synthesize(items, sb["voice"], sb["lang"], sb["speed"], work)

    pads = sb.get("pads") or {}
    extra = [sc.get("pause_after", mech["pause_s"] if is_mech[i] else 0.0)
             for i, sc in enumerate(sb["scenes"])]
    kw = {k: pads[k] for k in ("lead", "gap", "tail") if k in pads}
    windows, total = audio.build_track(
        [it["out"] for it in items], work / "vo.wav", extra=extra, **kw,
    )
    spans = _shot_spans(sb, windows)
    beat_lens = [round(b - a, 2) for a, b, _ in spans]
    onset = _vo_onset(work / "vo.wav")

    style = sb.get("caption_style") or "keyword_chunks"
    fallback = [(sc["narration"], *audio.build_track.spans[i]) for i, sc in enumerate(sb["scenes"])]
    words = []
    # Authored phrases do not need ASR; keep a cheap spread so styles that
    # fall back to speech still have timings.
    try:
        from amp import align
        words = align.spread_words(fallback)
    except Exception:
        words = []
    if style == "keywords":
        ev = captions.keyword_events(sb, windows, words)
    else:
        ev = captions.chunk_events(sb, windows, words)
    cap = captions.build_ass(words, work / "captions.ass", total, style=style, keywords=ev)

    quality_errs = []
    for i, sc in enumerate(sb["scenes"]):
        phrases = captions.authored_phrases(sc) or []
        if not phrases:
            text = captions.coherent_caption(sc.get("narration") or "")
            phrases = [text] if text else []
        for text in phrases:
            quality_errs.extend(captions.caption_quality_errors(text, label=f"scene {i} caption"))

    safe = cap.get("safe_zone") or captions.check_safe_zone([(e[0], e[2], e[3]) for e in ev])
    overflow = cap.get("overflow") or []
    script_words = sum(len(sc["narration"].split()) for sc in sb["scenes"])

    checks = {
        "duration_in_target": dmin <= total <= dmax,
        f"beats_{beat_lo:.1f}-{beat_hi:.1f}s": all(
            beat_lo - BEAT_TOL <= x <= beat_hi + BEAT_TOL for x in beat_lens
        ),
        f"vo_onset_le_{onset_max:.1f}s": onset <= onset_max,
        "captions_present": (cap.get("events") or 0) > 0,
        "captions_no_overflow": not overflow,
        "captions_in_safe_zone": bool(safe.get("ok")),
        "caption_quality": not quality_errs,
    }
    if script_words:
        # Authored cards are one phrase per scene, not a word-for-word transcript.
        # Treat "every scene produced a card" as the no-3D stand-in for cover.
        checks["captions_cover_scenes"] = len(ev) >= len(sb["scenes"])

    report = {
        "id": sb["id"],
        "storyboard": str(sb_path),
        "duration_s": round(total, 3),
        "duration_range": [dmin, dmax],
        "beat_lengths_s": beat_lens,
        "beat_range": [beat_lo, beat_hi],
        "vo_onset_s": round(onset, 3),
        "windows": windows,
        "spans": [{"start": a, "end": b, "label": lab} for a, b, lab in spans],
        "caption_events": cap.get("events"),
        "overflow": overflow,
        "safe_zone": safe,
        "caption_quality_errors": quality_errs,
        "checks": checks,
        "pass": all(checks.values()),
        "wall_s": round(time.time() - t0, 2),
        "wav": str(work / "vo.wav"),
    }
    out_json = ROOT / "out" / sb["id"] / "precheck.json"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=1, default=str))
    report["report"] = str(out_json)
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("storyboard")
    args = ap.parse_args(argv)
    path = Path(args.storyboard)
    if not path.is_absolute():
        path = (ROOT / path) if (ROOT / path).exists() else path
    try:
        rep = precheck(path)
    except ValueError as e:
        print(json.dumps({"exit": 10, "error": str(e)}))
        return 10
    failed = [k for k, v in rep["checks"].items() if not v]
    status = "PASS" if rep["pass"] else "FAIL"
    print(f"{path.name}: {status}  {rep['duration_s']:.2f}s  wall {rep['wall_s']:.1f}s")
    print(f"  duration_in_target  {rep['duration_s']:.2f}s  ({rep['duration_range'][0]}–{rep['duration_range'][1]})")
    beat_key = next(k for k in rep["checks"] if k.startswith("beats_"))
    print(f"  {beat_key}  {rep['beat_lengths_s']}")
    print(f"  vo_onset  {rep['vo_onset_s']:.3f}s")
    print(f"  captions  events={rep['caption_events']} overflow={len(rep['overflow'])} "
          f"safe={'ok' if (rep['safe_zone'] or {}).get('ok') else 'FAIL'}")
    for err in rep["caption_quality_errors"]:
        print(f"  ERROR  {err}")
    for name in failed:
        print(f"  FAIL   {name}")
    print(f"  wrote {rep['report']}")
    return 0 if rep["pass"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
