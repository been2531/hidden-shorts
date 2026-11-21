#!/usr/bin/env python3
"""One lite episode: stories/lite/<id>.json -> mp4 (+ 3x5 sheet).

    python3 tools/lite_episode.py stories/lite/hs_104_lite_stock.json
    python3 tools/lite_episode.py stories/lite/hs_104_lite_stock.json --width 540   # preview
    python3 tools/lite_episode.py stories/lite/hs_104_lite_stock.json --sheet /workspace/downloads/x.png

Steps: TTS per line -> word alignment (ASR, script-snapped) -> beat plan
-> ASS (1-3 word karaoke captions + overlays) -> audio (voice + SFX + room tone,
-14 LUFS) -> frames (snap-burst camera) -> encode -> gates.
Exit 0 = every gate passed, 2 = a gate failed (file still written), 3 = spec error.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from hs_pipeline.templates import lite_hook_stock as L  # noqa: E402
L.ensure_ffmpeg()


def sheet(mp4: Path, dest: Path, planned: dict, spec: dict, cols=3, rows=5) -> Path:
    """3x5 verification sheet: 15 evenly spaced frames with the beat they belong to."""
    from PIL import Image, ImageDraw, ImageFont
    from tools.hs_review_sheet import frames_at
    total = planned["total"]
    times = [round(total * (k + 0.5) / (cols * rows), 3) for k in range(cols * rows)]
    ims = frames_at(mp4, times)
    tw = 288
    W, H = ims[0].size
    th = int(round(tw * H / W))
    pad, head = 12, 78
    sh = Image.new("RGB", (cols * (tw + pad) + pad, head + rows * (th + 30 + pad) + pad), (12, 14, 22))
    d = ImageDraw.Draw(sh)
    font = ImageFont.truetype(str(ROOT / "brand/fonts/GeistMono-Variable.ttf"), 20)
    small = ImageFont.truetype(str(ROOT / "brand/fonts/GeistMono-Variable.ttf"), 14)
    beats = planned["beats"]
    d.text((pad, 12), f"{spec['id']} — lite_hook_stock sheet", font=font, fill=(240, 236, 222))
    d.text((pad, 42), f"{W}x{H} · {spec['fps']} fps · {total:.2f}s · {len(beats)} beats · "
                      f"snap-burst camera · word-synced 1-3 word captions · SFX layer", font=small, fill=(150, 180, 220))
    for k, (t, im) in enumerate(zip(times, ims)):
        beat = next((b for b in beats if b["start"] <= t < b["end"]), beats[-1])
        cx, cy = pad + (k % cols) * (tw + pad), head + (k // cols) * (th + 30 + pad)
        sh.paste(im.resize((tw, th), Image.LANCZOS), (cx, cy))
        ov = ",".join(o["type"] for o in beat.get("overlays", [])) or "-"
        d.text((cx, cy + th + 7), f"t={t:5.2f}s  {beat['id']}  ov:{ov}", font=small, fill=(200, 205, 215))
    dest.parent.mkdir(parents=True, exist_ok=True)
    sh.save(dest)
    return dest


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("story")
    ap.add_argument("--width", type=int, default=0, help="preview width (height = 16:9 of it)")
    ap.add_argument("--out", default=None)
    ap.add_argument("--sheet", default=None)
    ap.add_argument("--crf", type=int, default=19)
    ap.add_argument("--skip-tts", action="store_true")
    ap.add_argument("--no-sfx", action="store_true")
    a = ap.parse_args(argv)

    try:
        spec = L.load(a.story)
    except ValueError as e:
        print(json.dumps({"error": str(e)}))
        return 3
    if a.no_sfx:
        spec["sfx"] = False
    ep = spec["id"]
    out_dir = Path(a.out or (ROOT / "out" / ep))
    out_dir.mkdir(parents=True, exist_ok=True)
    size = (a.width, round(a.width * 16 / 9 / 2) * 2) if a.width else tuple(spec["size"])

    wavs = L.synthesize(spec, out_dir / "tts")
    planned = L.plan(spec, wavs)
    (out_dir / "plan.json").write_text(json.dumps(planned, indent=1))

    aligned = L.align(spec, planned, out_dir / "asr")
    (out_dir / "words.json").write_text(json.dumps(aligned, indent=1))

    ass = out_dir / f"{ep}.ass"
    cap_report = L.build_ass(spec, planned, ass, size=size, aligned=aligned)
    cap_report["caption_errors"] = L.captions_quality(spec, planned)
    chunks = L.karaoke_chunks(planned, aligned)
    cap_report["chunks"] = chunks
    cap_report["sync"] = L.caption_sync_report(chunks, aligned, planned)
    (out_dir / "captions.json").write_text(json.dumps(cap_report, indent=1, ensure_ascii=False))
    if cap_report["caption_errors"]:
        print(json.dumps({"ep": ep, "state": "caption_rules_failed", "why": cap_report["caption_errors"]}, ensure_ascii=False))
        return 2

    sfx = L.sfx_events(spec, planned)
    wav = out_dir / "mix.wav"
    aud = L.build_audio(spec, planned, wav, sfx=sfx, target=float(spec.get("target_lufs", -14.0)))
    mp4 = out_dir / f"{ep}.mp4"
    v = L.render(spec, planned, mp4, ass, wav, size=size, crf=a.crf)
    loud = L.fix_loudness(mp4, target=float(spec.get("target_lufs", -14.0)))
    cap_report["audio"] = aud
    rep = L.qc(spec, planned, mp4, size, report=cap_report)
    rep["loudness_fix"] = loud
    rep.update({"ep": ep, "spec": str(a.story), "out": str(mp4), "audio": aud, "render": v,
                "align": {"source": aligned["source"], "matched": aligned["matched"],
                          "words": len(aligned["words"])},
                "caption_cards": cap_report["cards_preview"], "overlays": cap_report["overlays"],
                "sfx": sfx})
    (out_dir / "report.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False))
    if a.sheet:
        sheet(mp4, Path(a.sheet), planned, spec)
        rep["sheet"] = str(a.sheet)
    print(json.dumps({k: rep[k] for k in ("ep", "pass", "checks", "lufs", "total_s", "out")}, ensure_ascii=False))
    return 0 if rep["pass"] else 2


if __name__ == "__main__":
    sys.exit(main())
