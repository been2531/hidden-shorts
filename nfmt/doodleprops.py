"""Set pieces for the doodle story: door, human legs, couch, clock, shoe, and the small
marks a doodle uses to act (hearts, sparks, scent curls, motion arcs, tears, bubbles).

Every piece is built once per (parameter, boil seed) as an RGBA sprite in its own local box
and composited by the format, so the frame loop stays a paste job.
"""
import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

from .doodle import (ACCENT, BLUE, GREY, INK, PALE, SAND, SAND_D, WHITE, Sketch,
                     catmull, ell, rrect, wobble, dense)
from .handtype import font as hfont
from . import config

F_NOTE = config.F_HAND


def _jshape(s, pts, fill, w=12, seed=0, jitter=1.8, closed=True):
    s.shape(pts, fill=fill, w=w, seed=seed, jitter=jitter, closed=closed)


# ---------------------------------------------------------------- door
@lru_cache(maxsize=48)
def door(seed=0, open_amt=0.0, w=380, h=940):
    """A door seen head-on: a ring frame, a board that swings, a knob.
    With open_amt=0 the board fills the frame; at 1 it is edge-on and the doorway is empty
    (transparent), so a figure can be drawn behind it."""
    s = Sketch(w, h)
    fw = 24
    # frame: four bars, so the doorway itself stays see-through
    s.shape(rrect(4, 4, w - 4, fw + 4, r=5), fill=PALE, w=11, seed=seed + 1, jitter=1.8)
    s.shape(rrect(4, h - fw - 4, w - 4, h - 4, r=5), fill=PALE, w=11, seed=seed + 2, jitter=1.8)
    s.shape(rrect(4, 4, fw + 4, h - 4, r=5), fill=PALE, w=11, seed=seed + 3, jitter=1.8)
    s.shape(rrect(w - fw - 4, 4, w - 4, h - 4, r=5), fill=PALE, w=11, seed=seed + 4, jitter=1.8)
    # the board
    a = math.radians(66.0 * min(1.0, max(0.0, open_amt)))
    pw = (w - 2 * fw) * math.cos(a)
    x0 = fw + 4
    x1 = fw + max(20.0, pw)
    off = (w - 2 * fw - pw) * 0.13
    panel = [(x0, fw + 4), (x1, fw + 6 + off), (x1, h - fw - 6 + off * 0.5), (x0, h - fw - 4)]
    s.shape(panel, fill=PALE, w=12, seed=seed + 5, jitter=1.5, smooth=False)
    for i, (y0, y1) in enumerate(((150, 470), (530, 830))):
        if x1 - x0 < 150:
            break
        s.shape([(x0 + 40, y0), (x1 - 32, y0 + off * 0.6), (x1 - 32, y1 + off * 0.4),
                 (x0 + 40, y1)], fill=WHITE, w=9, seed=seed + 7 + i, jitter=1.2, smooth=False)
    if x1 - x0 > 60:
        kx, ky = x1 - 24, 600 + off * 0.5
        s.shape(ell(kx, ky, 15, 15), fill=SAND_D, w=9, seed=seed + 9, jitter=0.7)
        s.line([(kx + 18, ky), (x1 - 6, ky + 4)], w=7, seed=seed + 10, taper=(0.3, 0.3))
    return s.finish()


# ---------------------------------------------------------------- human legs, walking out
@lru_cache(maxsize=64)
def legs(step=0.0, seed=0, w=420, h=760, jeans=BLUE, shoe_col=(40, 40, 46)):
    """Two legs in jeans and shoes, mid-stride. step in -1..1 (front/back split).
    Each leg is a pen stroke drawn twice: ink under, denim over — an outline that behaves
    exactly like the rest of the drawing instead of a second shape to keep in register."""
    s = Sketch(w, h)
    sw = step * 34.0
    for sx, d in ((-1, -1.0), (1, 1.0)):
        hip = (w / 2 + sx * 52, 10)
        knee = (w / 2 + sx * 56 + sw * d, h * 0.50)
        ankle = (w / 2 + sx * 50 + sw * d * 1.4, h - 108)
        pts = catmull([hip, knee, ankle], closed=False, n=12)
        s.line(pts, w=104, color=INK, seed=seed + sx * 5, taper=(0.02, 0.02), jitter=1.4)
        s.line(pts, w=82, color=jeans, seed=seed + sx * 5, taper=(0.02, 0.02), jitter=1.4)
        # shoe
        toe = (ankle[0] + 26 + sx * 12, ankle[1] + 92)
        s.shape(catmull([(ankle[0] - 40, ankle[1] + 10), (ankle[0] + 34, ankle[1] + 4),
                         (toe[0] + 26, toe[1] - 30), (toe[0] + 20, toe[1]),
                         (ankle[0] - 44, toe[1] + 2)], closed=True, n=10), fill=shoe_col,
                w=11, seed=seed + 10 + sx, jitter=1.2)
    return s.finish()


# ---------------------------------------------------------------- couch, post-dog
@lru_cache(maxsize=32)
def couch(seed=0, w=860, h=520):
    """A two-cushion sofa with the seat torn open. Drawn back-to-front so every part keeps
    its own outline: back, cushions, seat, arms, legs, then the hole and its stuffing."""
    s = Sketch(w, h)

    def rr(x0, y0, x1, y1, r=28, fill=BLUE, wd=12, sd=0):
        s.shape(rrect(x0, y0, x1, y1, r=r), fill=fill, w=wd, seed=seed + sd, jitter=1.8)

    rr(64, 34, w - 64, 236, r=34, sd=1)                     # back
    rr(96, 58, 412, 228, r=26, sd=2)                        # left cushion
    rr(w - 412, 58, w - 96, 228, r=26, sd=3)                # right cushion
    rr(104, 232, w - 104, 424, r=24, sd=4)                  # seat
    rr(20, 210, 148, 452, r=42, sd=5)                       # left arm
    rr(w - 148, 210, w - 20, 452, r=42, sd=6)               # right arm
    for x, sd in ((132, 7), (w - 176, 8)):                  # feet
        s.shape(rrect(x, 448, x + 44, 494, r=10), fill=INK, w=9, seed=seed + sd, jitter=1.0)
    # torn opening in the seat
    hole = [(430, 260), (492, 244), (548, 282), (610, 256), (600, 372), (540, 396),
            (470, 386), (424, 344)]
    s.shape(hole, fill=WHITE, w=13, seed=seed + 9, jitter=3.6)
    for i, (cx, cy, r) in enumerate(((456, 302, 44), (548, 402, 48), (612, 318, 34),
                                     (660, 396, 30))):
        s.shape(ell(cx, cy, r, r * 0.88), fill=WHITE, w=10, seed=seed + 11 + i, jitter=3.0)
    s.line([(160, 250), (430, 244)], w=8, seed=seed + 20, taper=(0.2, 0.2))
    return s.finish()


# ---------------------------------------------------------------- wall clock
@lru_cache(maxsize=64)
def clock(r=150, seed=0, rim=INK):
    d = r * 2 + 60
    s = Sketch(d, d)
    c = (d / 2, d / 2)
    s.shape(ell(c[0], c[1], r, r), fill=WHITE, w=13, seed=seed + 1, jitter=1.6)
    for i in range(12):
        a = math.radians(i * 30 - 90)
        r0, r1 = r * 0.78, r * 0.90
        s.line([(c[0] + r0 * math.cos(a), c[1] + r0 * math.sin(a)),
                (c[0] + r1 * math.cos(a), c[1] + r1 * math.sin(a))], w=7, seed=seed + 10 + i,
               taper=(0.2, 0.2))
    s.shape(ell(c[0], c[1], 9, 9), fill=INK, w=6, seed=seed + 30, jitter=0.5)
    return s.finish()


def clock_hand(r=150, ang=0.0, length=0.62, w=13, seed=0, color=INK):
    """One hand as its own sprite (rotated in the cache key), pivoted on the dial centre."""
    @lru_cache(maxsize=128)
    def _b(r, ang, length, w, seed, color):
        d = int((r + 40) * 2)
        s = Sketch(d, d)
        c = d / 2
        L = r * length
        a = math.radians(ang - 90)
        s.line([(c, c), (c + L * math.cos(a), c + L * math.sin(a))], w=w, color=color,
               seed=seed, taper=(0.5, 0.15))
        return s.finish()
    return _b(r, round(ang, 1), length, w, seed, color)


# ---------------------------------------------------------------- shoe
@lru_cache(maxsize=32)
def shoe(seed=0, w=360, h=200):
    """A low sneaker in side view, built from the shapes a person actually doodles:
    a fat sole, a canvas upper, the ankle opening, a tongue and three laces."""
    s = Sketch(w, h)
    # upper (denim, so it belongs to the same person as the jeans)
    s.shape([(40, 150), (48, 96), (66, 74), (120, 64), (168, 60), (232, 82), (292, 116),
             (322, 148), (150, 158)], fill=PALE, w=12, seed=seed + 1, jitter=1.4, smooth=False)
    # sole: white rubber with a pen outline, never a black bar
    s.shape(rrect(22, 146, 338, 184, r=16), fill=WHITE, w=11, seed=seed + 2, jitter=1.1)
    s.line([(40, 166), (320, 170)], w=7, seed=seed + 12, taper=(0.15, 0.15))
    # ankle opening (the hole you put your foot in)
    s.shape(ell(112, 78, 46, 20, rot=-8), fill=WHITE, w=10, seed=seed + 3, jitter=1.0)
    s.shape(ell(112, 78, 30, 11, rot=-8), fill=PALE, w=0, seed=seed + 4)
    # tongue
    s.shape([(160, 88), (196, 96), (188, 132), (154, 122)], fill=PALE, w=9,
            seed=seed + 5, jitter=1.0, smooth=False)
    # laces
    for i in range(3):
        s.line([(206 + i * 18, 96 + i * 10), (180 + i * 18, 118 + i * 10)], w=8,
               seed=seed + 6 + i, taper=(0.3, 0.3))
    # heel seam + toe seam
    s.line([(52, 96), (44, 146)], w=8, seed=seed + 10, taper=(0.25, 0.25))
    s.line([(268, 106), (306, 144)], w=8, seed=seed + 11, taper=(0.3, 0.3))
    return s.finish()


# ---------------------------------------------------------------- marks
def heart(size=64, seed=0, color=ACCENT):
    @lru_cache(maxsize=32)
    def _b(size, seed, color):
        d = int(size * 1.4)
        s = Sketch(d, d)
        k = size / 64.0
        s.shape(catmull([(d / 2, d / 2 + 26 * k), (d / 2 - 26 * k, d / 2 - 4 * k),
                         (d / 2 - 20 * k, d / 2 - 22 * k), (d / 2, d / 2 - 8 * k),
                         (d / 2 + 20 * k, d / 2 - 22 * k), (d / 2 + 26 * k, d / 2 - 4 * k)],
                        closed=True, n=12), fill=color, w=6, seed=seed, jitter=1.2)
        return s.finish()
    return _b(size, seed, color)


def spark(size=54, seed=0, color=ACCENT):
    @lru_cache(maxsize=32)
    def _b(size, seed, color):
        d = int(size * 1.6)
        s = Sketch(d, d)
        c = d / 2
        s.line([(c, c - size / 2), (c, c + size / 2)], w=10, seed=seed, taper=(0.3, 0.3))
        s.line([(c - size / 2, c), (c + size / 2, c)], w=10, seed=seed + 1, taper=(0.3, 0.3))
        s.line([(c - size / 2.6, c - size / 2.6), (c + size / 2.6, c + size / 2.6)], w=8,
               seed=seed + 2, taper=(0.35, 0.35))
        return s.finish()
    return _b(size, seed, color)


def tear(size=46, seed=0):
    @lru_cache(maxsize=16)
    def _b(size, seed):
        d = int(size * 1.8)
        s = Sketch(d, d)
        c = d / 2
        s.shape([(c, c - size * 0.7), (c + size * 0.42, c + size * 0.2),
                 (c, c + size * 0.55), (c - size * 0.42, c + size * 0.2)], fill=(120, 176, 214),
                w=8, seed=seed, jitter=0.8)
        return s.finish()
    return _b(size, seed)


def arc_marks(n=3, r=90, seed=0, w=60, color=INK):
    """Three speed/howl arcs — the doodle shorthand for noise or motion."""
    @lru_cache(maxsize=64)
    def _b(n, r, seed, w, color):
        s = Sketch(int(w * 2.2), int(r * 2.2))
        cx, cy = w * 1.1, r * 1.1
        for i in range(n):
            rr = r * (0.55 + 0.28 * i)
            s.line(ell(cx, cy, rr, rr, a0=-60, a1=30, n=12), w=10, color=color,
                   seed=seed + i, taper=(0.4, 0.4))
        return s.finish()
    return _b(n, r, seed, w, color)


def bubble(text, size=56, seed=0, color=INK, fill=WHITE, tail=(-1, 1)):
    """A hand-lettered speech bubble."""
    @lru_cache(maxsize=64)
    def _b(text, size, seed, color, fill, tail):
        f = hfont(F_NOTE, size)
        tw = f.getlength(text)
        w = int(tw + size * 1.6)
        h = int(size * 2.5)
        s = Sketch(w + 40, h + 60)
        bx = 20
        s.shape(catmull([(bx + 26, 16), (w + 4, 12), (w + 24, h * 0.55), (w - 10, h - 6),
                         (bx + 40, h), (bx + 6, h * 0.5)], closed=True, n=10), fill=fill,
                w=11, seed=seed, jitter=1.8)
        # tail
        tx = bx + 60 if tail[0] < 0 else w - 60
        s.shape([(tx - 26, h - 6), (tx + 16, h - 10), (tx - 6, h + 44)], fill=fill, w=10,
                seed=seed + 3, jitter=1.2)
        im = s.im
        d = ImageDraw.Draw(im)
        d.text(((bx + 6 + w) * s.ss / 2, h * 0.5 * s.ss), text, font=hfont(F_NOTE, size * s.ss),
               fill=color + (255,), anchor="mm")
        return s.finish()
    return _b(text, size, seed, color, fill, tail)


def scent(n=3, seed=0, color=GREY, h=260, w=120):
    """A curling scent line rising from an object."""
    @lru_cache(maxsize=64)
    def _b(n, seed, color, h, w):
        s = Sketch(w, h)
        for i in range(n):
            x = w * (0.22 + 0.28 * i)
            s.line(catmull([(x, h - 12), (x + 24, h * 0.72), (x - 20, h * 0.46),
                            (x + 12, h * 0.20)], closed=False, n=12),
                   w=13, color=color, seed=seed + i, taper=(0.45, 0.45), jitter=1.2)
        return s.finish()
    return _b(n, seed, color, h, w)


def puff(size=54, seed=0):
    """A tuft of couch stuffing: a lumpy white blob with two short creases."""
    @lru_cache(maxsize=32)
    def _b(size, seed):
        d = int(size * 1.6)
        s = Sketch(d, d)
        c = d / 2
        pts = [(c - size * 0.45, c + size * 0.10), (c - size * 0.30, c - size * 0.32),
               (c + size * 0.04, c - size * 0.40), (c + size * 0.36, c - size * 0.20),
               (c + size * 0.46, c + size * 0.14), (c + size * 0.10, c + size * 0.36),
               (c - size * 0.22, c + size * 0.32)]
        s.shape(catmull(pts, closed=True, n=10), fill=WHITE, w=9, seed=seed, jitter=2.4)
        s.line([(c - size * 0.10, c - size * 0.06), (c + size * 0.06, c + size * 0.10)],
               w=6, seed=seed + 1, taper=(0.4, 0.4))
        return s.finish()
    return _b(size, seed)
