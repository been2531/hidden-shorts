"""Warm paper ground for the F2 (paper + ink) look.

Cream stock with a printed dot grid (the sketchbook / engineering-pad pattern), a barely
there stock grain and a few flecks. Deliberately almost flat: a smooth mottle or film grain
would show up in the 'soft' (1<grad<6) measure as glow-like bleed, which is exactly the
tell this format must not have. The paper reads from the dot pitch and the ink on top of
it, the same way MinuteEarth's ground is a flat fill.
"""
from functools import lru_cache

import numpy as np
from PIL import Image

PAPER = (243, 237, 224)          # warm cream
DOT = 0.87                      # multiply: printed dot grid


@lru_cache(maxsize=8)
def paper(w=1080, h=1920, pitch=54, r=2, seed=7, base=PAPER, dot=DOT, grain=0.0, flecks=14):
    """Static paper field (RGB). Cached: one stock for every frame of the episode."""
    rng = np.random.default_rng(seed)
    arr = np.empty((h, w, 3), np.float32)
    arr[:] = base

    if grain > 0:                      # kept sub-level: texture you feel, not noise you see
        arr += rng.normal(0, grain, (h, w, 1)).astype(np.float32)

    # dot grid at every intersection
    yy = np.arange(h)[:, None]
    xx = np.arange(w)[None, :]
    m = ((yy % pitch) <= (r - 1)) & ((xx % pitch) <= (r - 1))
    k = np.ones((h, w), np.float32)
    k[m] = dot
    arr *= k[:, :, None]

    # a few flecks in the stock
    for _ in range(flecks):
        x = int(rng.integers(6, w - 6))
        y = int(rng.integers(6, h - 6))
        rr = int(rng.integers(1, 3))
        arr[y - rr:y + rr, x - rr:x + rr] *= 0.95

    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
