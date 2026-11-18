"""Hand-drawn ink: strokes with real pen behaviour (wobble, pressure, taper) and a
progressive 'drawn on the page' reveal.

The look is not a blur or a texture pass: each stroke is a jittered polyline with a
per-point width profile, so a line is thicker where the pen slowed down, thin at both
ends, and never perfectly straight. `draw(u)` reveals only the first u of the arc, so an
element appears the way a hand draws it.
"""
import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw


# --------------------------------------------------------------------- geometry
def resample(pts, step=4.0, closed=False):
    P = np.asarray(pts, np.float64)
    if len(P) < 2:
        P = np.vstack([P, P[:1] + 0.01])
    if closed and not np.allclose(P[0], P[-1]):
        P = np.vstack([P, P[:1]])
    d = np.linalg.norm(np.diff(P, axis=0), axis=1)
    keep = np.concatenate([[True], d > 1e-9])
    P = P[keep]
    if len(P) < 2:
        P = np.vstack([P, P[:1] + 0.01])
    s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    total = float(s[-1])
    n = max(2, int(total / step) + 1)
    u = np.linspace(0.0, total, n)
    out = np.stack([np.interp(u, s, P[:, 0]), np.interp(u, s, P[:, 1])], 1)
    return out, total


def smooth_noise(n, amp, seed, kernel=9):
    rng = np.random.default_rng(seed)
    v = rng.standard_normal(n)
    g = np.exp(-0.5 * (np.arange(-kernel, kernel + 1) / max(1.0, kernel / 2.2)) ** 2)
    g /= g.sum()
    pad = len(g) // 2
    if n > 1:
        v = np.convolve(np.pad(v, pad, mode="edge"), g, mode="valid")[:n]
    m = np.abs(v).max()
    return v / m * amp if m > 1e-9 else v


def bez(p0, p1, p2, n=26):
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) ** 2 * np.array(p0) + 2 * (1 - t) * t * np.array(p1) + t ** 2 * np.array(p2)


def bez3(p0, p1, p2, p3, n=34):
    t = np.linspace(0, 1, n)[:, None]
    return ((1 - t) ** 3 * np.array(p0) + 3 * (1 - t) ** 2 * t * np.array(p1)
            + 3 * (1 - t) * t ** 2 * np.array(p2) + t ** 3 * np.array(p3))


def arc_pts(center, rx, ry, a0, a1, n=None, rot=0.0):
    """Points on an ellipse arc, angles in degrees. rot rotates the whole ellipse."""
    if n is None:
        n = max(6, int(abs(a1 - a0) / 6))
    a = np.radians(np.linspace(a0, a1, n))
    x = rx * np.cos(a)
    y = ry * np.sin(a)
    if rot:
        c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        x, y = c * x - s * y, s * x + c * y
    return np.stack([x + center[0], y + center[1]], 1)


def rounded_rect_pts(box, r, n_corner=5, inset=0.0):
    x0, y0, x1, y1 = box
    x0 += inset; y0 += inset; x1 -= inset; y1 -= inset
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    q = [(x1 - r, y0 + r, -90, 0), (x1 - r, y1 - r, 0, 90),
         (x0 + r, y1 - r, 90, 180), (x0 + r, y0 + r, 180, 270)]
    out = []
    for cx, cy, a0, a1 in q:
        for a in np.linspace(a0, a1, n_corner):
            out.append((cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))))
    return np.array(out)


def cut_rect_pts(box, amp=5.0, zig=(0.0, 1.0, -1.0, 1.0, 0.0), bow=3.0):
    """Rectangle whose left and right ends are broken zigzags: the drawing convention for
    'this material continues past the cut'. """
    x0, y0, x1, y1 = box
    out = []
    n = 10
    for i in range(n):
        u = i / (n - 1)
        out.append((x0 + (x1 - x0) * u, y0 + math.sin(math.pi * u) * bow))
    m = len(zig)
    for i in range(1, m):
        v = i / (m - 1)
        out.append((x1 + 3.0 + zig[i] * amp, y0 + (y1 - y0) * v))
    for i in range(n - 1, -1, -1):
        u = i / (n - 1)
        out.append((x0 + (x1 - x0) * u, y1 - math.sin(math.pi * u) * bow))
    for i in range(m - 2, -1, -1):
        v = i / (m - 1)
        out.append((x0 - 3.0 + zig[i] * amp, y0 + (y1 - y0) * v))
    return np.array(out)


# --------------------------------------------------------------------- stroke
class Stroke:
    """One pen stroke. Cheap to draw repeatedly; caches its finished sprite."""

    def __init__(self, pts, width=6.0, seed=0, jitter=1.1, step=4.0, pressure=0.13,
                 taper_in=0.16, taper_out=0.20, closed=False, min_w=0.30, label=""):
        P, total = resample(pts, step, closed)
        n = len(P)
        d = np.gradient(P, axis=0)
        L = np.linalg.norm(d, axis=1)
        L[L < 1e-6] = 1e-6
        nx, ny = -d[:, 1] / L, d[:, 0] / L
        off = smooth_noise(n, jitter, seed)
        self.pts = P + np.stack([nx * off, ny * off], 1)
        self.nrm = np.stack([nx, ny], 1)
        s = np.linspace(0.0, total, n)
        tin = max(1e-6, taper_in * total)
        tout = max(1e-6, taper_out * total)
        w = min_w + (1 - min_w) * np.clip(s / tin, 0, 1) ** 0.65
        w *= min_w + (1 - min_w) * np.clip((total - s) / tout, 0, 1) ** 0.85
        w *= 1.0 + pressure * np.sin(2 * math.pi * (1.13 * s / max(total, 1e-6)) + (seed % 9) * 0.7)
        self.wid = (width * w).astype(np.float64)
        self.total = total
        self.label = label
        self._cache = {}

    # ---------------------------------------------------------------- draw
    def draw(self, im, color, u=1.0, wscale=1.0, alpha=255, ss=2):
        if u <= 0.0:
            return
        key = (color, round(wscale, 3), alpha) if u >= 1.0 else None
        if key is not None and key in self._cache:
            tile, x0, y0 = self._cache[key]
            _paste(im, tile, x0, y0, color, alpha)
            return
        n = len(self.pts)
        k = max(2, int(round((n - 1) * min(1.0, u))) + 1)
        P = self.pts[:k]
        Wd = self.wid[:k] * wscale
        m = float(Wd.max()) + 4
        x0 = max(0, int(math.floor(P[:, 0].min() - m)))
        y0 = max(0, int(math.floor(P[:, 1].min() - m)))
        x1 = min(im.width, int(math.ceil(P[:, 0].max() + m)))
        y1 = min(im.height, int(math.ceil(P[:, 1].max() + m)))
        if x1 - x0 < 2 or y1 - y0 < 2:
            return
        tile = Image.new("L", ((x1 - x0) * ss, (y1 - y0) * ss), 0)
        td = ImageDraw.Draw(tile)
        offs = self.nrm[:k] * (Wd / 2)[:, None]
        left = P + offs
        right = P - offs
        poly = np.vstack([left, right[::-1]])
        td.polygon([((px - x0) * ss, (py - y0) * ss) for px, py in poly.tolist()], fill=255)
        for (px, py), r in ((P[0], Wd[0] / 2.0), (P[-1], Wd[-1] / 2.0)):
            if r > 0.3:
                td.ellipse([((px - r - x0) * ss), ((py - r - y0) * ss),
                            ((px + r - x0) * ss), ((py + r - y0) * ss)], fill=255)
        tile = tile.resize((x1 - x0, y1 - y0), Image.LANCZOS)
        if key is not None:
            self._cache[key] = (tile, x0, y0)
        _paste(im, tile, x0, y0, color, alpha)


BITE = 24          # alpha below this is paper, not ink: keeps stroke edges from smearing


def bite(mask, lo=BITE):
    """Cut the faintest fringe off an AA mask (ink sinks into the paper, it does not fade)."""
    return mask.point(lambda v: 0 if v <= lo else min(255, int((v - lo) * 255 / (255 - lo * 1.6))))


def _paste(im, tile, x0, y0, color, alpha):
    tile = bite(tile)
    if alpha >= 255 and im.mode == "RGB":
        im.paste(Image.new("RGB", tile.size, color), (x0, y0), tile)
    else:
        layer = Image.new("RGBA", tile.size, color + (0,))
        if alpha < 255:
            layer.putalpha(tile.point(lambda v: v * alpha // 255))
        else:
            layer.putalpha(tile)
        im.paste(layer, (x0, y0), layer)


# --------------------------------------------------------------------- shapes
def line(a, b, **kw):
    return Stroke([a, b], **kw)


def bow(a, b, bend=0.0, n=18, **kw):
    """A slightly bowed line: a hand never draws a straight edge."""
    a = np.array(a, float); b = np.array(b, float)
    m = (a + b) / 2
    d = b - a
    nrm = np.array([-d[1], d[0]]) / (np.linalg.norm(d) + 1e-9)
    return Stroke(bez(a, m + nrm * bend, b, n), **kw)


def arrow(a, b, head=26.0, spread=24.0, seed=0, width=6.0, jitter=1.0, curve=0.0):
    """Shaft + two head barbs. Returns list of strokes (draw them in order)."""
    a = np.array(a, float); b = np.array(b, float)
    d = b - a
    L = np.linalg.norm(d) + 1e-9
    ux, uy = d / L
    nrm = np.array([-uy, ux])
    out = [Stroke([a, b + ux * head * 0.15], width=width, seed=seed, jitter=jitter,
                  pressure=0.10) if not curve else
           Stroke(bez(a, (a + b) / 2 + nrm * curve, b), width=width, seed=seed, jitter=jitter,
                  pressure=0.10)]
    for s in (-1, 1):
        tip = b
        back = b - d / L * head + nrm * s * spread
        out.append(Stroke(bez(tip, b - d / L * head * 0.55 + nrm * s * spread * 0.45, back, 8),
                          width=width * 0.9, seed=seed + 11 + s, jitter=jitter * 0.8,
                          taper_in=0.05, taper_out=0.5))
    return out


def circle(center, r, start=-100.0, sweep=372.0, wobble=2.2, squash=1.0, seed=0, width=7.0,
           jitter=1.2, n=None):
    """Hand-drawn loop: starts over, ends past its start, radius breathes."""
    if n is None:
        n = max(24, int(abs(sweep) / 4))
    a = np.radians(np.linspace(start, start + sweep, n))
    rr = r + smooth_noise(n, wobble, seed)
    pts = np.stack([center[0] + rr * np.cos(a), center[1] + rr * np.sin(a) * squash], 1)
    return Stroke(pts, width=width, seed=seed, jitter=jitter, taper_in=0.10, taper_out=0.14,
                  pressure=0.17)


def hatch_rect(box, angle=45.0, spacing=18.0, width=3.2, seed=0, inset=2.0):
    """Parallel hand strokes clipped to a rectangle (frame/wall hatching)."""
    x0, y0, x1, y1 = box
    x0 += inset; y0 += inset; x1 -= inset; y1 -= inset
    a = math.radians(angle)
    dx, dy = math.cos(a), math.sin(a)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    half = math.hypot(x1 - x0, y1 - y0) / 2
    out = []
    k = 0
    s = -half
    while s <= half:
        px, py = cx - dy * s, cy + dx * s
        # line through (px,py) along (dx,dy); clip analytically to the box
        p0 = np.array([px, py]) - np.array([dx, dy]) * half * 2
        p1 = np.array([px, py]) + np.array([dx, dy]) * half * 2
        t0, t1 = 0.0, 1.0
        ok = True
        for i, (lo, hi) in enumerate(((x0, x1), (y0, y1))):
            d = p1[i] - p0[i]
            if abs(d) < 1e-9:
                if not (lo <= p0[i] <= hi):
                    ok = False
                continue
            ta = (lo - p0[i]) / d
            tb = (hi - p0[i]) / d
            if ta > tb:
                ta, tb = tb, ta
            t0 = max(t0, ta)
            t1 = min(t1, tb)
        if ok and t1 - t0 > 0.02:
            qa = p0 + (p1 - p0) * t0
            qb = p0 + (p1 - p0) * t1
            if np.linalg.norm(qb - qa) > 6:
                out.append(Stroke([qa, qb], width=width, seed=seed + k * 3, jitter=0.7,
                                  taper_in=0.22, taper_out=0.22, pressure=0.10))
                k += 1
        s += spacing
    return out


def squiggle(center, w, h, n=7, seed=0, width=4.0):
    """Small scribble (fog puff / motion mark): a zig-zag that closes on itself."""
    rng = np.random.default_rng(seed)
    pts = []
    for i in range(n):
        u = i / (n - 1)
        x = center[0] + (u - 0.5) * w + rng.uniform(-w * 0.09, w * 0.09)
        y = center[1] + math.sin(u * math.pi * 2.1) * h * 0.5 + rng.uniform(-h * 0.14, h * 0.14)
        pts.append((x, y))
    return Stroke(pts, width=width, seed=seed, jitter=1.4, pressure=0.22)


def cloud_pts(center, scale=1.0, seed=95, width=4.2):
    """A little hand-drawn cloud: three bumps over a flat base."""
    cx, cy = center
    s = scale
    pts = []
    pts += list(arc_pts((cx - 36 * s, cy + 4 * s), 17 * s, 14 * s, 175, 345, 8))
    pts += list(arc_pts((cx - 4 * s, cy - 6 * s), 25 * s, 21 * s, 190, 352, 9))
    pts += list(arc_pts((cx + 32 * s, cy + 4 * s), 21 * s, 16 * s, 200, 362, 8))
    pts += [(cx + 50 * s, cy + 16 * s), (cx - 52 * s, cy + 15 * s)]
    return Stroke(pts, width=width, seed=seed, jitter=1.0, taper_in=0.05, taper_out=0.16,
                  pressure=0.2)

