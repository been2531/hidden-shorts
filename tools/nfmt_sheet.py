#!/usr/bin/env python3
"""Contact sheet + opening strip for an nfmt render, decoded with PyAV.

    python3 tools/nfmt_sheet.py out.mp4 sheet.png --cuts 12 --strip 3.5

The frames are taken from the encoded file at the exact frame index (t*30), so what the
sheet shows is what the mp4 contains — not a re-render that could differ from it.

Two deliverables:
  <sheet.png>   9-12 evenly spaced cuts, 4 per row, each labelled with its timecode
  <sheet>_strip.png   frames every 0.5 s from 0.0 s, to judge the opening move frame by frame
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import av
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT = ImageFont.truetype(str(ROOT / "nfmt/assets/fonts/Poppins-Bold.ttf"), 22)
TITLE = ImageFont.truetype(str(ROOT / "nfmt/assets/fonts/Poppins-ExtraBold.ttf"), 30)


def grab(path, times):
    """Decode once, keep the frame nearest each requested time (fps-honest)."""
    want = {}
    for t in times:
        want.setdefault(int(round(float(t) * 30)), float(t))
    out = {}
    with av.open(str(path)) as c:
        for i, f in enumerate(c.decode(video=0)):
            if i in want:
                out[want[i]] = f.to_image().convert("RGB")
            if len(out) == len(want):
                break
    return [out[t] for t in times if t in out], [t for t in times if t in out]


def sheet(path, dest, times, thumbs=280, cols=4):
    ims, ts = grab(path, times)
    if not ims:
        raise SystemExit(f"no frames decoded from {path}")
    W, H = ims[0].size
    tw = thumbs
    th = int(round(tw * H / W))
    rows = (len(ims) + cols - 1) // cols
    pad, head = 16, 104
    img = Image.new("RGB", (cols * (tw + pad) + pad, head + rows * (th + 40 + pad) + pad),
                    (18, 18, 20))
    d = ImageDraw.Draw(img)
    d.text((pad, 18), f"{Path(path).stem} — {len(ims)} cuts", font=TITLE, fill=(248, 246, 240))
    d.text((pad, 58), f"{W}×{H} · 30 fps · PyAV decode from the encoded mp4 · "
                      f"{Path(path).stat().st_size / 1e6:.1f} MB",
           font=FONT, fill=(150, 150, 146))
    for k, (t, im) in enumerate(zip(ts, ims)):
        x = pad + (k % cols) * (tw + pad)
        y = head + (k // cols) * (th + 40 + pad)
        img.paste(im.resize((tw, th), Image.LANCZOS), (x, y))
        d.text((x, y + th + 8), f"{t:5.2f}s", font=FONT, fill=(236, 232, 224))
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest)
    return dest


def strip(path, dest, until=3.5, step=0.5, thumbs=300, start=0.0, title=None):
    times = [round(start + step * i, 3) for i in range(int(max(0.0, until - start) / step) + 1)]
    ims, ts = grab(path, times)
    W, H = ims[0].size
    tw = thumbs
    th = int(round(tw * H / W))
    pad, head = 12, 66
    img = Image.new("RGB", (len(ims) * (tw + pad) + pad, head + th + 34 + pad), (18, 18, 20))
    d = ImageDraw.Draw(img)
    d.text((pad, 14), title or f"{Path(path).stem} — strip from {start:g}s, every {step:g}s",
           font=TITLE, fill=(248, 246, 240))
    for k, (t, im) in enumerate(zip(ts, ims)):
        x = pad + k * (tw + pad)
        img.paste(im.resize((tw, th), Image.LANCZOS), (x, head))
        d.text((x, head + th + 8), f"{t:.2f}s", font=FONT, fill=(236, 232, 224))
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest)
    return dest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mp4")
    ap.add_argument("out")
    ap.add_argument("--times", default=None, help="comma separated seconds (default: 12 even cuts)")
    ap.add_argument("--cuts", type=int, default=12)
    ap.add_argument("--strip", type=float, default=3.5)
    ap.add_argument("--step", type=float, default=0.5)
    ap.add_argument("--strip-from", type=float, default=0.0,
                    help="start of the strip (default 0.0 = the opening)")
    ap.add_argument("--end-strip", type=float, default=None,
                    help="also write <out>_end_strip.png from this second to the end of the file")
    a = ap.parse_args()

    if a.times:
        times = [float(x) for x in a.times.split(",")]
    else:
        with av.open(a.mp4) as c:
            dur = float(c.duration or 0) / 1e6
        n = max(2, a.cuts)
        times = [round(0.3 + (dur - 0.7) * i / (n - 1), 2) for i in range(n)]
    out = Path(a.out)
    sheet(a.mp4, out, times)
    strip(a.mp4, out.with_name(out.stem + "_strip" + out.suffix), until=a.strip, step=a.step,
          start=a.strip_from)
    print("wrote", out, "and", out.with_name(out.stem + "_strip" + out.suffix))
    if a.end_strip is not None:
        with av.open(a.mp4) as c:
            dur = float(c.duration or 0) / 1e6
        end = out.with_name(out.stem + "_end_strip" + out.suffix)
        strip(a.mp4, end, start=a.end_strip, until=max(a.end_strip, dur - 0.04), step=a.step,
              title=f"{Path(a.mp4).stem} — ending strip from {a.end_strip:g}s, every {a.step:g}s")
        print("wrote", end)


if __name__ == "__main__":
    main()
