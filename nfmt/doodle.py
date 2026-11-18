"""Doodle engine — thick pen outlines, flat 2–3 colour fills, boil.

The look is not a filter: every closed shape is a wobbled polygon filled flat and then
outlined with a pen stroke whose width breathes along the arc (fat where the hand slowed,
thin at the ends). Nothing is shaded, feathered or glossed; there is no gradient anywhere
in this module on purpose.

`boil` is the animation convention of hand-drawn cel work: the *same* drawing is redrawn
with slightly different wobble every 3 frames, so the line appears to vibrate. Every
wobble is seeded, so a (shape, boil_phase) pair always renders identically and can be
cached as a sprite.

Coordinates in every builder are logical pixels (the 1080x1920 frame); sprites are drawn
at SS=2 and downsampled once, which is what keeps the edges clean without making them
soft.
"""
import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

from .draw import clamp, ease_out, smooth
from .ink_line import smooth_noise

SS = 2
INK = (18, 18, 18)
SAND = (241, 203, 155)        # dog
SAND_D = (228, 184, 132)      # dog, shadow side patch (still one flat tone family)
WHITE = (255, 255, 255)
ACCENT = (226, 82, 60)        # collar, hearts, the one hot colour
BLUE = (123, 150, 171)        # couch / jeans
PALE = (219, 227, 232)        # door, floor shadow
GREY = (166, 166, 166)


# ---------------------------------------------------------------- geometry
def dense(pts, step=3.2, closed=False):
    P = np.asarray(pts, np.float64)
    if len(P) < 2:
        P = np.vstack([P, P[:1] + 0.01])
    if closed:
        P = np.vstack([P, P[:1]])
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    keep = np.concatenate([[True], seg > 1e-9])
    P = P[keep]
    s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    n = max(3, int(s[-1] / step) + 1)
    u = np.linspace(0.0, s[-1], n)
    out = np.stack([np.interp(u, s, P[:, 0]), np.interp(u, s, P[:, 1])], 1)
    return out


def catmull(ctrl, closed=True, n=12):
    """Smooth a control polygon into a hand-plausible curve (Catmull-Rom)."""
    C = np.asarray(ctrl, np.float64)
    if closed:
        C = np.vstack([C[-1:], C, C[:2]])
    else:
        C = np.vstack([C[:1], C, C[-1:]])
    out = []
    for i in range(1, len(C) - 2):
        p0, p1, p2, p3 = C[i - 1], C[i], C[i + 1], C[i + 2]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    return np.array(out)


def ell(cx, cy, rx, ry, rot=0.0, n=48, a0=0.0, a1=360.0):
    a = np.radians(np.linspace(a0, a1, n))
    x, y = rx * np.cos(a), ry * np.sin(a)
    if rot:
        c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        x, y = c * x - s * y, s * x + c * y
    return np.stack([x + cx, y + cy], 1)


def rrect(x0, y0, x1, y1, r=18, n=8):
    """Rounded rectangle as a control polygon (then catmull'ed by the caller)."""
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    q = [(x1 - r, y0, -90, 0), (x1, y1 - r, 0, 90), (x0 + r, y1, 90, 180), (x0, y0 + r, 180, 270)]
    out = []
    for cx, cy, a0, a1 in q:
        for a in np.linspace(a0, a1, 4):
            out.append((cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))))
    return np.array(out)


def rot_about(pts, center, deg):
    P = np.asarray(pts, np.float64)
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    C = np.asarray(center, np.float64)
    d = P - C
    return np.stack([d[:, 0] * ca - d[:, 1] * sa + C[0],
                     d[:, 0] * sa + d[:, 1] * ca + C[1]], 1)


def wobble(P, seed, amp, closed=False):
    """Push the points along their normal by smooth noise: the boil, and the reason a
    straight edge never reads as a vector line."""
    P = np.asarray(P, np.float64)
    n = len(P)
    if n < 3 or amp <= 0:
        return P
    d = np.gradient(P, axis=0)
    L = np.linalg.norm(d, axis=1)
    L[L < 1e-6] = 1e-6
    nx, ny = -d[:, 1] / L, d[:, 0] / L
    if closed:
        nx[-1], ny[-1] = nx[0], ny[0]
    off = smooth_noise(n, amp, abs(int(seed)), kernel=11)
    return P + np.stack([nx * off, ny * off], 1)


# ---------------------------------------------------------------- sketch canvas
class Sketch:
    """One sprite: flat fills and pen strokes, drawn at SS then downsampled once."""

    def __init__(self, w, h, ss=SS):
        self.w, self.h, self.ss = int(w), int(h), ss
        self.im = Image.new("RGBA", (self.w * ss, self.h * ss), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def shape(self, pts, fill=None, w=13, color=INK, seed=0, closed=True, jitter=1.7,
              taper=(0.0, 0.0), pressure=0.10, smooth=True):
        """Flat fill + pen outline of one closed path (or an open pen line if closed=False).
        smooth=False keeps a straight-sided polygon straight (rects, foreshortened boards):
        a closed Catmull-Rom through four corners bulges outside the box."""
        pts = np.asarray(pts, float)
        P = dense(catmull(pts, closed=closed) if (smooth and len(pts) > 3) else pts, 3.2,
                  closed=closed)
        P = wobble(P, seed, jitter, closed)
        if fill is not None and closed:
            self.d.polygon([(p[0] * self.ss, p[1] * self.ss) for p in P], fill=fill + (255,))
        if w > 0:
            self.stroke_pts(P, w, color, closed=closed, seed=seed + 17, taper=taper,
                            pressure=pressure)

    def stroke_pts(self, P, w, color=INK, closed=False, seed=0, taper=(0.12, 0.18),
                   pressure=0.12):
        n = len(P)
        if n < 2:
            return
        d = np.gradient(P, axis=0)
        L = np.linalg.norm(d, axis=1)
        L[L < 1e-6] = 1e-6
        nx, ny = -d[:, 1] / L, d[:, 0] / L
        if closed:
            nx[-1], ny[-1] = nx[0], ny[0]
        s = np.linspace(0.0, 1.0, n)
        prof = np.ones(n)
        tin, tout = taper
        if not closed:
            if tin > 0:
                prof *= 0.35 + 0.65 * np.clip(s / tin, 0, 1) ** 0.7
            if tout > 0:
                prof *= 0.35 + 0.65 * np.clip((1 - s) / tout, 0, 1) ** 0.8
        prof *= 1.0 + pressure * np.sin(2 * math.pi * (1.15 * s) + (seed % 11) * 0.6)
        W = (w * prof / 2.0)[:, None]
        left = P + np.stack([nx, ny], 1) * W
        right = P - np.stack([nx, ny], 1) * W
        if closed:
            poly = np.vstack([left, right[::-1]])
        else:
            poly = np.vstack([left, right[::-1]])
        self.d.polygon([(p[0] * self.ss, p[1] * self.ss) for p in poly], fill=color + (255,))
        if not closed:
            for p, r in ((P[0], W[0][0]), (P[-1], W[-1][0])):
                self.d.ellipse([((p[0] - r) * self.ss), ((p[1] - r) * self.ss),
                                ((p[0] + r) * self.ss), ((p[1] + r) * self.ss)], fill=color + (255,))

    def line(self, pts, w=11, color=INK, seed=0, jitter=1.3, taper=(0.14, 0.2)):
        P = dense(np.asarray(pts, float), 3.2)
        P = wobble(P, seed, jitter)
        self.stroke_pts(P, w, color, closed=False, seed=seed, taper=taper)

    def dot(self, cx, cy, r, color=INK, seed=0, wob=0.06):
        pts = ell(cx, cy, r, r, n=22)
        if wob:
            pts = wobble(dense(pts, 2.0, closed=True), seed, r * wob, closed=True)
        self.d.polygon([(p[0] * self.ss, p[1] * self.ss) for p in pts], fill=color + (255,))

    def finish(self):
        return self.im.resize((self.w, self.h), Image.LANCZOS)


# ---------------------------------------------------------------- dog
# design box 460 x 470, feet on y=452, head centred at (230, 150)
DBOX = (470, 480)


def _head_features(s, expr, seed, T=0.0, flip=0.0):
    """Face on the head, drawn after the skull so features sit on top."""
    neck = (230, 250)
    def R(pts):
        return rot_about(pts, neck, T) if T else np.asarray(pts, float)

    # muzzle (howling skips it: the open mouth takes the whole jaw)
    if expr != "howl":
        s.shape(R(ell(230, 196, 68, 47)), fill=WHITE, w=10, seed=seed + 3, jitter=1.1)
    # nose
    s.shape(R(ell(230, 180 if expr != "howl" else 168, 25, 18)), fill=INK, w=7,
            seed=seed + 4, jitter=0.8)
    # nose shine
    s.dot(*R([[236, 174]])[0], 5, WHITE, seed=seed + 5)

    eyes = expr
    if eyes in ("howl", "squeeze"):
        for sx in (-1, 1):
            base = (230 + sx * 40, 136)
            pts = [(base[0] - 20, base[1] - 4), (base[0], base[1] + 14), (base[0] + 20, base[1] - 4)]
            s.line(R(catmull(pts, closed=False, n=8)), w=10, seed=seed + 6 + sx)
    elif eyes in ("wide", "panic"):
        for sx in (-1, 1):
            c = (230 + sx * 44, 138)
            s.shape(R(ell(c[0], c[1], 27, 30)), fill=WHITE, w=8, seed=seed + 7 + sx, jitter=0.9)
            s.dot(*R([[c[0] + sx * 4, c[1] + 2]])[0], 9 if eyes == "wide" else 6, INK, seed=seed + 9)
    elif eyes in ("happy", "sad"):
        for sx in (-1, 1):
            c = (230 + sx * 43, 144)
            if eyes == "happy":      # closed, smiling: the lower lid arc
                arc = ell(c[0], c[1], 22, 12, a0=22, a1=158, n=14)
            else:                    # drooping lid
                arc = ell(c[0], c[1], 21, 13, a0=200, a1=340, n=14)
            s.line(R(arc), w=10, seed=seed + 11 + sx)
    else:  # calm / innocent
        for sx in (-1, 1):
            c = (230 + sx * 43, 139)
            s.shape(R(ell(c[0], c[1], 16, 18)), fill=INK, w=4, seed=seed + 13 + sx, jitter=0.6)
            s.dot(*R([[c[0] + 5, c[1] - 6]])[0], 5, WHITE, seed=seed + 14)

    # brows (innocent = one raised)
    if expr == "sad":
        s.line(R([(188, 120), (214, 106)]), w=8, seed=seed + 22)
        s.line(R([(272, 120), (246, 106)]), w=8, seed=seed + 23)
    if expr == "innocent":
        s.line(R([(190, 104), (216, 96)]), w=8, seed=seed + 20)
        s.line(R([(250, 100), (276, 108)]), w=8, seed=seed + 21)

    # mouth
    if expr in ("howl",):
        s.shape(R(ell(230, 228, 31, 30)), fill=INK, w=8, seed=seed + 30, jitter=1.0)
        s.shape(R(ell(230, 243, 15, 11)), fill=ACCENT, w=0, seed=seed + 31)
    elif expr in ("wide", "panic"):
        s.shape(R(ell(230, 222, 15, 20)), fill=INK, w=6, seed=seed + 32, jitter=0.8)
    elif expr in ("happy",):
        pts = [(198, 212), (230, 236), (262, 212)]
        s.line(R(catmull(pts, closed=False, n=10)), w=9, seed=seed + 33)
        s.shape(R(ell(230, 232, 20, 14)), fill=ACCENT, w=0, seed=seed + 34)
    elif expr == "innocent":
        pts = [(206, 217), (230, 213), (254, 218)]
        s.line(R(catmull(pts, closed=False, n=8)), w=8, seed=seed + 35)
    elif expr == "sad":
        pts = [(200, 220), (216, 212), (232, 220), (248, 212), (262, 220)]
        s.line(R(catmull(pts, closed=False, n=8)), w=9, seed=seed + 36)
    else:
        pts = [(204, 214), (230, 226), (256, 214)]
        s.line(R(catmull(pts, closed=False, n=10)), w=9, seed=seed + 37)


def _mirror(pts):
    return [(460 - p[0], p[1]) for p in pts]


def dog(pose="sit", expr="calm", seed=0, tilt=0.0, wag=0.0):
    """One dog sprite (RGBA), three-quarter front view, feet on y=452.

    Three poses only, because each one is drawn for a beat of the story:
    sit (the waiting), howl (the drama), jump (the payoff).
    """
    key = (pose, expr, seed, round(tilt, 1), round(wag, 2))

    @lru_cache(maxsize=256)
    def _build(key):
        pose, expr, seed, tilt, wag = key
        s = Sketch(*DBOX)
        head_c = (230, 252)

        # ---- tail first: it lives behind the body, only its curl shows
        base = (352, 366)
        a = math.radians(-56 + wag * 30.0)
        L = 92
        tip = (base[0] + L * math.cos(a), base[1] + L * math.sin(a))
        mid = (base[0] + 44 * math.cos(a - 0.15), base[1] + 40 * math.sin(a - 0.15))
        outer = (mid[0] + 38 * math.cos(a - 1.2), mid[1] + 38 * math.sin(a - 1.2))
        inner = (mid[0] + 24 * math.cos(a + 1.9), mid[1] + 24 * math.sin(a + 1.9))
        tail = catmull([base, mid, outer, tip, inner], closed=True, n=10)
        s.shape(tail, fill=SAND, w=12, seed=seed + 2, jitter=1.4)

        # ---- body: pear silhouette, flat fill, one thick outline
        body = catmull([(144, 268), (316, 268), (346, 350), (330, 418),
                        (130, 418), (114, 350)], closed=True, n=14)
        s.shape(body, fill=SAND, w=13, seed=seed + 1, jitter=2.2)

        # ---- front legs
        for sx in (-1, 1):
            x = 230 + sx * 58
            if pose == "jump":
                leg = catmull([(x, 384), (x + sx * 10, 416), (x + sx * 30, 432)],
                              closed=False, n=8)
                s.line(leg, w=44, color=INK, seed=seed + 4 + sx, taper=(0.02, 0.10))
                s.line(leg, w=30, color=SAND, seed=seed + 4 + sx, taper=(0.02, 0.10))
                s.shape(ell(x + sx * 34, 440, 22, 12), fill=SAND, w=10, seed=seed + 5 + sx)
            else:
                s.shape(catmull([(x - 25, 336), (x + 25, 336), (x + 23, 440), (x - 23, 440)],
                                closed=True, n=8), fill=SAND, w=12, seed=seed + 6 + sx, jitter=1.2)
                s.shape(ell(x, 447, 32, 13), fill=SAND, w=11, seed=seed + 8 + sx, jitter=1.0)

        # ---- collar: on the neck, so the skull covers its top edge
        band = rot_about(catmull([(152, 250), (230, 272), (308, 250), (304, 272),
                                  (230, 296), (156, 272)], closed=True, n=8), head_c, tilt)
        s.shape(band, fill=ACCENT, w=10, seed=seed + 40, jitter=1.0)
        tag = rot_about(ell(230, 296, 15, 16), head_c, tilt)
        s.shape(tag, fill=ACCENT, w=8, seed=seed + 41, jitter=0.8)

        # ---- ears: hanging bananas beside the skull, drawn behind it
        for sx in (-1, 1):
            if pose == "jump":
                e = [(150, 66), (86, 26), (58, 90), (86, 140), (114, 110), (136, 88)]
            elif pose == "howl":
                e = [(150, 74), (96, 62), (70, 128), (92, 180), (120, 142), (138, 104)]
            else:
                e = [(150, 74), (96, 96), (80, 176), (100, 236), (124, 200), (138, 116)]
            pts = e if sx < 0 else _mirror(e)
            pts = rot_about(pts, head_c, tilt)
            s.shape(catmull(pts, closed=True, n=10), fill=SAND, w=12, seed=seed + 10 + sx,
                    jitter=1.6)
            inner = [(0.62 * p[0] + 0.38 * 230 + (8 if sx < 0 else -8),
                      0.60 * p[1] + 0.40 * 150) for p in pts[1:5]]
            s.line(rot_about(catmull(inner, closed=False, n=8), head_c, 0), w=7,
                   seed=seed + 12 + sx, taper=(0.35, 0.35))

        # ---- skull
        skull = rot_about(ell(230, 152, 104, 97, n=56), head_c, tilt)
        s.shape(skull, fill=SAND, w=13, seed=seed + 14, jitter=2.0)

        # ---- face
        _head_features(s, expr, seed, T=tilt)

        return s.finish()

    return _build(key)


def dog_head(expr="calm", seed=0, tilt=0.0, size=900):
    """Close-up: the same skull at hero size, cropped to head + a little neck."""
    @lru_cache(maxsize=64)
    def _build(expr, seed, tilt, size):
        k = size / 300.0
        s = Sketch(int(360 * k), int(400 * k))
        # scale everything by k via a local helper
        hc = (180 * k, 210 * k)

        def E(cx, cy, rx, ry, rot=0.0, n=48):
            return ell(cx * k, cy * k, rx * k, ry * k, rot, n)

        def R(pts):
            return rot_about(pts, hc, tilt)

        # neck/shoulders
        s.shape(E(180, 320, 134, 104), fill=SAND, w=13 * k, seed=seed + 1, jitter=1.4 * k)
        for sx in (-1, 1):
            ear = catmull([(180 + sx * 62, 96), (180 + sx * 128, 128),
                           (180 + sx * 132, 268), (180 + sx * 84, 236)], closed=True, n=10)
            s.shape(R(np.array([(p[0] * k, p[1] * k) for p in ear])), fill=SAND_D,
                    w=12 * k, seed=seed + 3 + sx, jitter=1.5 * k)
        s.shape(R(E(180, 168, 100, 94, n=56)), fill=SAND, w=13 * k, seed=seed + 7, jitter=1.6 * k)

        # face (same layout as the small dog, scaled)
        def Rk(pts):
            return rot_about(np.asarray(pts, float) * k, hc, tilt)

        if expr != "howl":
            s.shape(Rk(ell(180, 214, 64, 45)), fill=WHITE, w=10 * k, seed=seed + 9, jitter=1.0 * k)
        s.shape(Rk(ell(180, 198 if expr != "howl" else 176, 24, 17)), fill=INK, w=7 * k,
                seed=seed + 10, jitter=0.7 * k)
        s.dot(*Rk([[186, 192 if expr != "howl" else 170]])[0], 5 * k, WHITE, seed=seed + 11)

        if expr in ("howl", "squeeze"):
            for sx in (-1, 1):
                base = (180 + sx * 40, 154)
                pts = [(base[0] - 20, base[1] - 4), (base[0], base[1] + 14), (base[0] + 20, base[1] - 4)]
                s.line(Rk(catmull(pts, closed=False, n=8)), w=10 * k, seed=seed + 12 + sx)
        elif expr in ("wide", "panic"):
            for sx in (-1, 1):
                c = (180 + sx * 42, 156)
                s.shape(Rk(ell(c[0], c[1], 26, 29)), fill=WHITE, w=8 * k, seed=seed + 14 + sx,
                        jitter=0.9 * k)
                s.dot(*Rk([[c[0] + sx * 4, c[1] + 2]])[0], (9 if expr == "wide" else 6) * k,
                      INK, seed=seed + 16)
        elif expr in ("happy", "sad"):
            for sx in (-1, 1):
                c = (180 + sx * 41, 158)
                if expr == "happy":
                    arc = ell(c[0], c[1], 22, 12, a0=22, a1=158, n=14)
                else:
                    arc = ell(c[0], c[1], 21, 13, a0=200, a1=340, n=14)
                s.line(Rk(arc), w=10 * k, seed=seed + 18 + sx)
        else:
            for sx in (-1, 1):
                c = (180 + sx * 41, 157)
                s.shape(Rk(ell(c[0], c[1], 15, 17)), fill=INK, w=4 * k, seed=seed + 20 + sx,
                        jitter=0.6 * k)
                s.dot(*Rk([[c[0] + 5, c[1] - 6]])[0], 5 * k, WHITE, seed=seed + 22)
        if expr == "innocent":
            s.line(Rk([(140, 122), (166, 114)]), w=8 * k, seed=seed + 24)
            s.line(Rk([(200, 118), (226, 126)]), w=8 * k, seed=seed + 25)

        if expr == "howl":
            s.shape(Rk(ell(180, 246, 33, 29)), fill=INK, w=8 * k, seed=seed + 30, jitter=1.0 * k)
            s.shape(Rk(ell(180, 261, 16, 11)), fill=ACCENT, w=0, seed=seed + 31)
        elif expr in ("wide", "panic"):
            s.shape(Rk(ell(180, 242, 14, 19)), fill=INK, w=6 * k, seed=seed + 32, jitter=0.8 * k)
        elif expr == "happy":
            s.line(Rk(catmull([(150, 232), (180, 256), (210, 232)], closed=False, n=10)),
                   w=9 * k, seed=seed + 33)
            s.shape(Rk(ell(180, 252, 19, 13)), fill=ACCENT, w=0, seed=seed + 34)
        elif expr == "innocent":
            s.line(Rk(catmull([(156, 237), (180, 233), (204, 238)], closed=False, n=8)),
                   w=8 * k, seed=seed + 35)
        elif expr == "sad":
            s.line(Rk(catmull([(150, 240), (166, 232), (182, 240), (198, 232), (212, 240)],
                              closed=False, n=8)), w=9 * k, seed=seed + 36)
        else:
            s.line(Rk(catmull([(154, 234), (180, 246), (206, 234)], closed=False, n=10)),
                   w=9 * k, seed=seed + 37)
        return s.finish()

    return _build(expr, seed, round(tilt, 1), size)
