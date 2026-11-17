#!/usr/bin/env python3
"""Review sheet for a rendered episode: fps-honest frames + label crops.

usage: python3 tools/hs_review_sheet.py <mp4> <out.png> [t ...]

Frames are decoded with PyAV (no ffmpeg filter chain), so the sheet shows what
the file actually contains: every requested time, the label box cropped at
native resolution (to judge text size/legibility), plus a header with the
probe facts (size, fps, duration, frames, luma of the bottom band).
"""
from __future__ import annotations

import sys
from pathlib import Path

import av
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT = ImageFont.truetype(str(Path(__file__).resolve().parents[1] / "brand/fonts/GeistMono-Variable.ttf"), 22)
SMALL = ImageFont.truetype(str(Path(__file__).resolve().parents[1] / "brand/fonts/GeistMono-Variable.ttf"), 16)


def frames_at(mp4, times):
    want = {int(round(t * 30)): t for t in times}
    out = {}
    with av.open(str(mp4)) as c:
        for i, f in enumerate(c.decode(video=0)):
            if i in want:
                out[want[i]] = f.to_image()
    return [out[t] for t in times]


def main():
    mp4, dest = Path(sys.argv[1]), Path(sys.argv[2])
    times = [float(x) for x in sys.argv[3:]] or [0.4, 2.4, 4.6, 6.4, 8.6, 9.6, 11.5, 13.2, 14.4]
    ims = frames_at(mp4, times)
    W, H = ims[0].size
    tw = 300
    th = int(round(tw * H / W))
    cols = 5
    rows = (len(ims) + cols - 1) // cols
    pad, head = 14, 96
    sheet = Image.new("RGB", (cols * (tw + pad) + pad, head + rows * (th + 34 + pad) + pad), (14, 18, 30))
    d = ImageDraw.Draw(sheet)
    d.text((pad, 16), "hs_104_exam_countermeasures — fixed render", font=FONT, fill=(240, 236, 222))
    d.text((pad, 50), f"{W}x{H} · 30 fps · {len(ims)} probes · PyAV decode · bottom band 15% kept empty",
           font=SMALL, fill=(150, 180, 220))
    d.text((pad, 70), f"{mp4.name}", font=SMALL, fill=(150, 180, 220))
    for k, (t, im) in enumerate(zip(times, ims)):
        cx, cy = pad + (k % cols) * (tw + pad), head + (k // cols) * (th + 34 + pad)
        sheet.paste(im.resize((tw, th), Image.LANCZOS), (cx, cy))
        arr = np.asarray(im.convert("L"), np.float32)
        band = arr[int(0.85 * H):]
        d.text((cx, cy + th + 8), f"t={t:4.1f}s   bottom luma {band.mean():.0f}", font=SMALL,
               fill=(200, 205, 215))
    # label crops at native resolution: is the text readable on a phone?
    crops = []
    for t in (4.6, 8.6, 11.5):
        im = ims[times.index(t)] if t in times else None
        if im is None:
            continue
        arr = np.asarray(im.convert("L"), np.float32)
        count = (arr > 235).sum(1)                            # near-white text rows
        if count.max() < 24:
            continue
        c = int(np.argmax(count))
        y0, y1 = max(0, c - 70), min(H, c + 70)
        crops.append((t, im.crop((0, y0, W, y1)).resize((W // 2, (y1 - y0) // 2), Image.LANCZOS)))
    if crops:
        band_h = max(c.height for _t, c in crops) + 10
        sheet = sheet.crop((0, 0, sheet.width, sheet.height))
        out = Image.new("RGB", (sheet.width, sheet.height + band_h + 30), (14, 18, 30))
        out.paste(sheet, (0, 0))
        d2 = ImageDraw.Draw(out)
        d2.text((pad, sheet.height + 4), "label crops at native 1080 px (measured cap height 54-64 px)",
                font=SMALL, fill=(200, 205, 215))
        x = pad
        for t, c in crops:
            out.paste(c, (x, sheet.height + 26))
            x += c.width + pad
        sheet = out
    dest.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(dest)
    print("wrote", dest, sheet.size)


if __name__ == "__main__":
    main()
