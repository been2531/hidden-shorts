#!/usr/bin/env python3
"""Contact sheet + strips for a morph_rail render, decoded from the encoded mp4 with PyAV.

    python3 tools/morph_rail_sheet.py out.mp4 sheet.png --cuts 12 --strip 2.0

The frames are taken at the exact frame index (t*30) of the delivered file, so the sheet shows
what the mp4 contains, not a re-render that could differ from it.

  <sheet.png>          N evenly spaced cuts (12 by default), 4 per row, timecoded
  <sheet>.strip.png    every `--strip` seconds across the whole file (2 s = the full check)
  <sheet>.open.png     every `--open-step` seconds over the first `--open` seconds (motion check)
"""
from __future__ import annotations

import argparse
from pathlib import Path

import av
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT = ImageFont.truetype(str(ROOT / "nfmt/assets/fonts/Poppins-Bold.ttf"), 22)
TITLE = ImageFont.truetype(str(ROOT / "nfmt/assets/fonts/Poppins-ExtraBold.ttf"), 30)


def duration(path):
    with av.open(str(path)) as c:
        return float(c.duration or 0) / 1e6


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


def grid(path, dest, times, thumbs, cols, title):
    ims, ts = grab(path, times)
    if not ims:
        raise SystemExit(f"no frames decoded from {path}")
    W, H = ims[0].size
    tw = thumbs
    th = int(round(tw * H / W))
    rows = (len(ims) + cols - 1) // cols
    pad, head = 14, 96
    img = Image.new("RGB", (cols * (tw + pad) + pad, head + rows * (th + 36 + pad) + pad),
                    (18, 18, 20))
    d = ImageDraw.Draw(img)
    d.text((pad, 16), title, font=TITLE, fill=(248, 246, 240))
    d.text((pad, 56), f"{W}×{H} · 30 fps · PyAV decode from the encoded mp4 · "
                      f"{Path(path).stat().st_size / 1e6:.1f} MB",
           font=FONT, fill=(150, 150, 146))
    for k, (t, im) in enumerate(zip(ts, ims)):
        x = pad + (k % cols) * (tw + pad)
        y = head + (k // cols) * (th + 36 + pad)
        img.paste(im.resize((tw, th), Image.LANCZOS), (x, y))
        d.text((x, y + th + 6), f"{t:5.2f}s", font=FONT, fill=(236, 232, 224))
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest)
    return dest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mp4")
    ap.add_argument("out")
    ap.add_argument("--cuts", type=int, default=12)
    ap.add_argument("--thumbs", type=int, default=270)
    ap.add_argument("--strip", type=float, default=2.0, help="strip interval in seconds")
    ap.add_argument("--open", type=float, default=4.0, help="opening strip length in seconds")
    ap.add_argument("--open-step", type=float, default=0.4)
    a = ap.parse_args()
    dur = duration(a.mp4)
    out = Path(a.out)
    n = max(2, a.cuts)
    cuts = [round(0.25 + (dur - 0.55) * i / (n - 1), 2) for i in range(n)]
    grid(a.mp4, out, cuts, a.thumbs, 4, f"{Path(a.mp4).stem} — {n} cuts · {dur:.2f} s")
    step = a.strip
    strip_t = [round(0.1 + step * i, 2) for i in range(int((dur - 0.2) / step) + 1)]
    grid(a.mp4, out.with_name(out.stem + "_strip" + out.suffix), strip_t, a.thumbs, 7,
         f"{Path(a.mp4).stem} — every {step:g} s · {dur:.2f} s")
    open_t = [round(a.open_step * i, 2) for i in range(int(a.open / a.open_step) + 1)]
    grid(a.mp4, out.with_name(out.stem + "_open" + out.suffix), open_t, a.thumbs, 7,
         f"{Path(a.mp4).stem} — opening every {a.open_step:g} s")
    print("wrote", out, out.with_name(out.stem + "_strip" + out.suffix),
          out.with_name(out.stem + "_open" + out.suffix))


if __name__ == "__main__":
    main()
