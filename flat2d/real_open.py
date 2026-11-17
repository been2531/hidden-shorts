"""HS Signal "real opening": 0.0-t1 s a real photo/still of the everyday
moment, registered to the 2D world, then the teal scan line peels it into
the matching cutaway (same framing, same pose).

story["opening_real"] = {
  "media": "assets/real/<topic>/<file>.jpg" | null,   # null + "pending" = media not sourced yet
  "pending": "why / what is needed",
  "license": "...", "url": "...", "author": "...",
  "crop": [x0, y0, x1, y1],                 # photo px used (rest is masked)
  "flip": false,                            # mirror the photo horizontally first
  "anchors": [[[px, py], [wx, wy], name?, role?], ...],  # >= 3; role "key" (gated, default) or "ref" (reported)
  "fit": "similarity" | "scale_translate",  # scale_translate keeps the photo upright (camera-only fit)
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


def is_key(anchor):
    return (anchor[3] if len(anchor) > 3 else "key") == "key"


def fit(op, photo_w=None):
    """-> (a, b, residuals_world over ALL anchors): world = a * p + b (complex).
    Only "key" anchors drive the fit; "ref" anchors are evaluated, not fitted."""
    import numpy as np
    flip = bool(op.get("flip"))
    allp = np.array([_flip_pt(a[0], photo_w or 0, flip) for a in op["anchors"]])
    allw = np.array([complex(*a[1]) for a in op["anchors"]])
    k = np.array([is_key(a) for a in op["anchors"]])
    ps, ws = allp[k], allw[k]
    if op.get("fit") == "scale_translate":
        M = np.zeros((2 * len(ps), 3))
        y = np.zeros(2 * len(ps))
        M[0::2, 0], M[0::2, 1], M[1::2, 0], M[1::2, 2] = ps.real, 1, ps.imag, 1
        y[0::2], y[1::2] = ws.real, ws.imag
        (sc, tx, ty), *_ = np.linalg.lstsq(M, y, rcond=None)
        a, b = complex(sc, 0), complex(tx, ty)
    else:
        A = np.stack([ps, np.ones_like(ps)], 1)
        (a, b), *_ = np.linalg.lstsq(A, ws, rcond=None)
    res = np.abs(a * allp + b - allw)
    return complex(a), complex(b), [float(r) for r in res]


def opening_pose(op, photo_wh, W, H, world_w, lens_r, lens_c=(0.5, 0.45), margin=1.03):
    """Camera pose for the real shot: the photo's real-content crop covers the
    visible stage lens (with margin) and is centred on it. The 2D first key
    is derived from the photo fit, never the other way round."""
    a, b, _ = fit(op, photo_wh[0])
    x0, y0, x1, y1 = op.get("crop") or [0, 0, photo_wh[0], photo_wh[1]]
    if op.get("flip"):
        x0, x1 = photo_wh[0] - 1 - x1, photo_wh[0] - 1 - x0
    need_h = (min(1.0, lens_c[1] + lens_r) - max(0.0, lens_c[1] - lens_r)) * H * margin
    need_w = min(1.0, 2 * lens_r * H / W) * W * margin
    k = max(need_h / (y1 - y0), need_w / (x1 - x0))     # screen px per photo px
    z = k / abs(a) * world_w / W
    fc = op.get("focus_px") or ((x0 + x1) / 2, (y0 + y1) / 2)
    hw, hh = (need_w / 2) / k, (need_h / 2) / k
    cxp = min(max(fc[0], x0 + hw), x1 - hw)
    cyp = min(max(fc[1], y0 + hh), y1 - hh)
    lens_mid = (max(0.0, lens_c[1] - lens_r) + min(1.0, lens_c[1] + lens_r)) / 2
    cw = a * complex(cxp, cyp) + b                       # world point at the lens middle
    cy = cw.imag - (lens_mid - 0.5) * H / (z * W / world_w)
    return (cw.real, cy, z)


def _trapezoid(u, r=0.2):
    """Constant-speed travel with short soft starts/stops (velocity is a
    trapezoid, ramps r of the duration): the visual change per frame stays
    flat instead of peaking mid-way (formula transition.max_frame_change)."""
    u = min(1.0, max(0.0, u))
    vmax = 1.0 / (1.0 - r)
    if u < r:
        return 0.5 * vmax * u * u / r
    if u > 1 - r:
        return 1.0 - 0.5 * vmax * (1 - u) ** 2 / r
    return 0.5 * vmax * r + vmax * (u - r)


_EASES = {"sine": lambda u: 0.5 - 0.5 * math.cos(math.pi * u),
          "smootherstep": lambda u: u * u * u * (u * (u * 6 - 15) + 10),
          "trapezoid": _trapezoid}


def loop_s(op, default=0.55) -> float:
    """Duration of the closing re-cover (reverse peel)."""
    return float(op.get("loop_scan_s", op.get("scan_s", default)))


def wipe_at(op, t, scan_s, dur=None):
    """None = real layer gone; else 0 (photo full) .. 1 (fully peeled).
    With "loop_back" (default) the last scan_s seconds re-cover the 2D with
    the photo (reverse peel), so the last frame equals frame 0."""
    t1 = float(op.get("t1", 1.0))
    # "sine" keeps the scan line visibly travelling for most of scan_s
    # (smootherstep spends ~half of it nearly still at the ends).
    ease = _EASES.get(op.get("scan_ease"), _EASES["smootherstep"])
    ls = float(op.get("loop_scan_s", scan_s))     # the re-cover may be slower than the peel
    if dur and op.get("loop_back", True) and t >= dur - ls - 1.0 / 30:
        u = min(1.0, max(0.0, (dur - 1.0 / 30 - t) / ls))
        return ease(u)
    if t < t1:
        return 0.0
    if t < t1 + scan_s:
        return ease((t - t1) / scan_s)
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
    """Max residual over KEY anchors (fraction of frame width) + per-anchor table."""
    _, _, res = fit(op, photo_w)
    k = pose[2] / world_w
    table = {(an[2] if len(an) > 2 else f"a{i}"): (round(r * k, 4), "key" if is_key(an) else "ref")
             for i, (an, r) in enumerate(zip(op["anchors"], res))}
    keys = [r * k for an, r in zip(op["anchors"], res) if is_key(an)]
    return (max(keys) if keys else math.inf), table
