#!/usr/bin/env python3
"""A contact sheet of one rendered episode, for the eyes — the H2 pilot's review instrument.

    python3 tools/rank_stills.py out/nfmt/hs_h2_gdp2075.mp4 --times 0.5,3.3,6.1,27.5,31
    python3 tools/rank_stills.py out/nfmt/hs_h2_gdp2075.mp4 --from 5.8 --to 6.6 --step 0.2
    python3 tools/rank_stills.py out/nfmt/hs_h2_gdp2075.mp4 --n 12 --cols 4 --out downloads/sheet.jpg

`--times` picks exact moments; `--from/--to/--step` is the dense strip used to judge a transition
frame by frame (0.2-0.5 s apart, per the owner's motion-review rule); `--n` spaces N frames over
the whole film. Each tile is 270x480 (9:16) with its timestamp printed under it, so a still that
is cropped, overlapping or mis-set can be pointed at by time.

Seeking is done AFTER the input (`-i file -ss t`) on purpose: with `-ss` before `-i`, ffmpeg jumps
to a keyframe and a "3.6 s" still can show the 3.3 s frame — which once read as a ghosting bug in
a transition that was already clean.

Exit codes: 0 sheet written · 2 no frames could be read.
"""
from __future__ import annotations

import argparse
import io
import os
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FW, FH = 270, 480
REPO = Path(__file__).resolve().parents[1]
FONT = REPO / "nfmt" / "assets" / "fonts" / "Montserrat-SemiBold.ttf"


def ffmpeg() -> str:
    hit = shutil.which("ffmpeg")
    if hit:
        return hit
    env = os.environ.get("HS_FFMPEG") or os.environ.get("LONGFORM_FFMPEG")
    if env:
        return env
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def duration(mp4: str) -> float:
    out = subprocess.run([ffmpeg().replace("ffmpeg", "ffprobe"), "-v", "error", "-show_entries",
                          "format=duration", "-of", "csv=p=0", str(mp4)],
                         capture_output=True, text=True)
    try:
        return float(out.stdout.strip())
    except ValueError:
        return 0.0


def frame(mp4: str, t: float):
    p = subprocess.run([ffmpeg(), "-v", "error", "-i", str(mp4), "-ss", f"{max(0.0, t):.3f}",
                        "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"],
                       capture_output=True)
    if not p.stdout:
        return None
    im = Image.open(io.BytesIO(p.stdout)).convert("RGB")
    return im.resize((FW, FH), Image.LANCZOS)


def sheet(tiles, cols, path, title):
    if not tiles:
        return None
    rows = (len(tiles) + cols - 1) // cols
    pad, label_h = 10, 26
    w = cols * FW + pad * (cols + 1)
    h = rows * (FH + label_h) + pad * (rows + 1) + 30
    out = Image.new("RGB", (w, h), (246, 243, 235))
    d = ImageDraw.Draw(out)
    try:
        f = ImageFont.truetype(str(FONT), 17)
        ft = ImageFont.truetype(str(FONT), 20)
    except OSError:
        f = ft = ImageFont.load_default()
    d.text((pad, 8), title, font=ft, fill=(20, 20, 20))
    for i, (t, im) in enumerate(tiles):
        r, c = divmod(i, cols)
        x = pad + c * (FW + pad)
        y = 30 + pad + r * (FH + label_h + pad)
        out.paste(im, (x, y))
        d.rectangle([x, y, x + FW - 1, y + FH - 1], outline=(222, 222, 214))
        d.text((x + 2, y + FH + 4), f"{t:.2f} s", font=f, fill=(120, 120, 116))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path, quality=92)
    return path


def main() -> int:
    ap = argparse.ArgumentParser(description="Contact sheet of one episode for eyeball QC.")
    ap.add_argument("mp4")
    ap.add_argument("--times", default=None, help="comma separated seconds")
    ap.add_argument("--from", dest="t0", type=float, default=None)
    ap.add_argument("--to", dest="t1", type=float, default=None)
    ap.add_argument("--step", type=float, default=0.25)
    ap.add_argument("--n", type=int, default=None, help="N frames spread over the film")
    ap.add_argument("--cols", type=int, default=5)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    total = duration(a.mp4)
    if a.times:
        times = [float(x) for x in a.times.split(",") if x.strip()]
    elif a.t0 is not None:
        t1 = a.t1 if a.t1 is not None else min(total, a.t0 + a.step * (a.cols * 3))
        times, t = [], a.t0
        while t <= t1 + 1e-9:
            times.append(round(t, 3))
            t += a.step
    elif a.n:
        times = [round(total * (i + 0.5) / a.n, 2) for i in range(a.n)]
    else:
        times = [round(total * f, 2) for f in (0.05, 0.2, 0.4, 0.6, 0.8, 0.95)]

    tiles = []
    for t in times:
        im = frame(a.mp4, t)
        if im is not None:
            tiles.append((t, im))
    out = a.out or str(Path(a.mp4).with_name(Path(a.mp4).stem + "_sheet.jpg"))
    p = sheet(tiles, a.cols, out, f"{Path(a.mp4).name}  ·  {total:.2f} s  ·  {len(tiles)} stills")
    if p is None:
        print("no frames could be read", file=sys.stderr)
        return 2
    print(p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
