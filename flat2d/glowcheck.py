"""Principle glow visibility (formula rule "glow"): how much the KEY part's
signal-red stands out from its surround in a rendered frame.

redness = R - (G + B) / 2 (the key colour #FF4B3A scores ~190; ivory lines,
steel, fuel amber score far lower, so lines/metal do not fake a glow).
contrast = (mean of the top 30 % redness inside the part box padded by 60 %
            - median redness of the ring 2.5-4 box-sizes away) / 255."""
from __future__ import annotations

import numpy as np
from PIL import Image


def glow_contrast(img, box_px, W) -> float:
    a = np.asarray(img.convert("RGB") if isinstance(img, Image.Image) else img, np.float32)
    red = a[..., 0] - 0.5 * (a[..., 1] + a[..., 2])
    H_, W_ = red.shape
    x0, y0, x1, y1 = box_px
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    r = max(x1 - x0, y1 - y0, 0.02 * W) / 2
    ys = slice(int(max(0, cy - 4 * r)), int(min(H_, cy + 4 * r + 1)))
    xs = slice(int(max(0, cx - 4 * r)), int(min(W_, cx + 4 * r + 1)))
    sub = red[ys, xs]
    yy, xx = np.mgrid[ys, xs]
    d = np.maximum(np.abs(xx - cx), np.abs(yy - cy))
    inner = np.sort(sub[d <= r * 1.6].ravel())
    ring = sub[(d > r * 2.5) & (d <= r * 4.0)]
    if inner.size == 0 or ring.size == 0:
        return 0.0
    top = inner[int(0.7 * inner.size):]
    return float((top.mean() - np.median(ring)) / 255.0)
