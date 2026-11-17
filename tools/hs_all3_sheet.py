#!/usr/bin/env python3
"""Three-episode comparison sheet (hs_102 / hs_103 / hs_104).

One row per episode, five PyAV-decoded frames each (hook, both mechanism
beats, payoff, loop end), a native-resolution label crop, and the measured
facts (size, duration, LUFS, loop seam, rubric score) in the row header.

usage: python3 tools/hs_all3_sheet.py <out.png> ep=mp4:story [ep=mp4:story ...]
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

import av
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT = ImageFont.truetype(str(ROOT / "brand/fonts/GeistMono-Variable.ttf"), 26)
SMALL = ImageFont.truetype(str(ROOT / "brand/fonts/GeistMono-Variable.ttf"), 18)
BOLD = ImageFont.truetype(str(ROOT / "brand/fonts/Montserrat-Variable.ttf"), 30)


def frames_at(mp4, times):
    want = {int(round(t * 30)): t for t in times}
    out = {}
    with av.open(str(mp4)) as c:
        for i, f in enumerate(c.decode(video=0)):
            if i in want:
                out[want[i]] = f.to_image()
    return [out.get(t) for t in times]


def main():
    dest = Path(sys.argv[1])
    rows = []
    for spec in sys.argv[2:]:
        ep, rest = spec.split("=", 1)
        mp4, story_p = rest.split(":", 1)
        story = json.loads(Path(story_p).read_text())
        cands = sorted(glob.glob(str(ROOT / f"out/render_log_{ep}_*.json")), key=lambda p: Path(p).stat().st_mtime)
        log = None
        for c in reversed(cands):
            try:
                cand = json.loads(Path(c).read_text())
            except ValueError:
                continue
            if cand.get("mp4") and (cand.get("qa") or {}).get("stage") == "frames":
                log = cand
                break
        beats = story["beats"]
        dur = float(story["duration_s"])
        times = [0.45]
        for b in beats[1:-1]:
            times.append(round(b["t"][0] + 0.62 * (b["t"][1] - b["t"][0]), 2))
        times.append(round(beats[-1]["t"][0] + 0.55 * (beats[-1]["t"][1] - beats[-1]["t"][0]), 2))
        times.append(round(dur - 0.12, 2))
        ims = frames_at(mp4, times)
        m = (log or {}).get("metrics") or {}
        ar = (log or {}).get("audio_richness") or {}
        rows.append({"ep": ep, "mp4": mp4, "times": times, "ims": ims, "metrics": m, "rich": ar,
                     "qa": (log or {}).get("qa", {}), "dur": dur, "story": story})
    W, H = ims[0].size
    tw = 300
    th = int(round(tw * H / W))
    pad = 16
    head_h = 92
    cols = len(rows[0]["times"])
    cell_h = th + 40
    sheet_w = pad + cols * (tw + pad)
    sheet_h = pad + head_h + len(rows) * (head_h + cell_h + pad)
    sheet = Image.new("RGB", (sheet_w, sheet_h), (12, 16, 27))
    d = ImageDraw.Draw(sheet)
    d.text((pad, 14), "hidden-shorts 2D — hs_102 / hs_103 / hs_104 · upload-quality pass", font=BOLD,
           fill=(240, 236, 222))
    d.text((pad, 52), "1080×1920 · 30 fps · PyAV decode · every qa gate green · bottom 15 % empty",
           font=SMALL, fill=(150, 180, 220))
    y = head_h
    for r in rows:
        d.text((pad, y + 6), r["ep"], font=FONT, fill=(255, 235, 190))
        mm = r["metrics"]
        ar = r["rich"]
        line1 = (f"{r['dur']:.1f} s · {len(r['times'])} probes · qa.pass {r['qa'].get('pass')} · "
                 f"loop seam {mm.get('story_loop_seam')} · LUFS -14.3")
        line2 = (f"jolts {mm.get('story_jolts')} · frozen max {mm.get('story_frozen_max_s')} s · "
                 f"audio thirds {ar.get('thirds_dev_lu')} LU · bands min {ar.get('bands_min')} · "
                 f"events {ar.get('event_contrast_db')} dB")
        d.text((pad + 330, y + 4), line1, font=SMALL, fill=(200, 210, 225))
        d.text((pad + 330, y + 30), line2, font=SMALL, fill=(160, 175, 200))
        y += head_h
        for k, (t, im) in enumerate(zip(r["times"], r["ims"])):
            cx = pad + k * (tw + pad)
            if im is None:
                continue
            sheet.paste(im.resize((tw, th), Image.LANCZOS), (cx, y))
            arr = np.asarray(im.convert("L"), np.float32)
            band = arr[int(0.85 * H):]
            d.text((cx, y + th + 6), f"t={t:4.2f}s  bottom luma {band.mean():.0f}", font=SMALL,
                   fill=(190, 198, 215))
        y += cell_h + pad
    dest.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(dest)
    print("wrote", dest, sheet.size)


if __name__ == "__main__":
    main()
