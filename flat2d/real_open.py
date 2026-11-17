"""HS Signal "real opening": 0.0-t1 s a real photo/still of the everyday
moment, registered to the 2D world, then the teal scan line peels it into
the matching cutaway (same framing, same pose).

story["opening_real"] = {
  "media": "assets/real/<topic>/<file>.jpg" | null,   # null + "pending" = media not sourced yet
  "pending": "why / what is needed",
  "license": "...", "url": "...", "author": "...",
  "crop": [x0, y0, x1, y1],                 # photo px used (rest is masked)
  "flip": false,                            # mirror the photo horizontally first
  "anchors": [[[px, py], [wx, wy]], ...],   # >= 3 photo px <-> 2D world points
  "t1": 1.0,                                # wipe starts here (photo fully shown before)
  "max_resid_w": 0.015                      # alignment gate (anchor residual / frame width)
}
The photo -> world map is a least-squares similarity (scale, rotation,
translation). Anchors are given in ORIGINAL photo px (before flip).
"""
from __future__ import annotations

import math


def spec(story):
    op = story.get("opening_real")
    return op if isinstance(op, dict) else None


def ready(op) -> bool:
    return bool(op and op.get("media"))


def photo_size(op, root):
    from PIL import Image
    with Image.open(root / op["media"]) as im:
        return im.size


def _flip_pt(p, w, flip):
    return complex(w - 1 - p[0], p[1]) if flip else complex(p[0], p[1])


def fit(op, photo_w=None):
    """-> (a, b, residuals_world): world = a * p + b (complex)."""
    import numpy as np
    flip = bool(op.get("flip"))
    ps = np.array([_flip_pt(a[0], photo_w or 0, flip) for a in op["anchors"]])
    ws = np.array([complex(*a[1]) for a in op["anchors"]])
    A = np.stack([ps, np.ones_like(ps)], 1)
    (a, b), *_ = np.linalg.lstsq(A, ws, rcond=None)
    res = np.abs(A @ np.array([a, b]) - ws)
    return complex(a), complex(b), [float(r) for r in res]


def wipe_at(op, t, scan_s):
    """None = real layer gone; else 0 (photo full) .. 1 (fully peeled)."""
    t1 = float(op.get("t1", 1.0))
    if t < t1:
        return 0.0
    if t < t1 + scan_s:
        u = (t - t1) / scan_s
        return u * u * u * (u * (u * 6 - 15) + 10)
    return None


def photo_quad_world(op, photo_wh):
    """Crop corners mapped to world (flip-aware)."""
    a, b, _ = fit(op, photo_wh[0])
    x0, y0, x1, y1 = op.get("crop") or [0, 0, photo_wh[0], photo_wh[1]]
    if op.get("flip"):
        x0, x1 = photo_wh[0] - 1 - x1, photo_wh[0] - 1 - x0
    out = []
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        z = a * complex(x, y) + b
        out.append((z.real, z.imag))
    return out


def inverse_affine(op, photo_w, pose, W, H, world_w):
    """PIL affine coeffs (output px -> flipped photo px) for one frame."""
    a, b, _ = fit(op, photo_w)
    cx, cy, z = pose
    s1 = z * W / world_w
    A = 1 / (s1 * a)
    B = (complex(-W / 2, -H / 2) / s1 + complex(cx, cy) - b) / a
    return (A.real, -A.imag, B.real, A.imag, A.real, B.imag)


def resid_frac(op, photo_w, pose, W, world_w):
    _, _, res = fit(op, photo_w)
    return max(res) * pose[2] * W / world_w / W if res else math.inf
