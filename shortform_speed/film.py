"""The film: one continuous 9:16 world, every cut placed on the measured voice clock.

Six beats, no static card swaps — the stage is the same stage all the way through, and what
changes is where the camera is on it:

    B0 HOOK    four racers arrive at the line, the 560,000x counter rolls
    B1 RACE    start lights, one second of racing (each lane's ground scrolls at its real speed)
    B2 SCALE   the four distances drop onto one logarithmic ladder that expands to 10 km
    B3 LENGTH  the rocket measured at 110.6 m, then stacked 22 times for one second of flight
    B4 DRAG    a 100 m drag: three finish, the snail does not
    B5 CLOSE   back on the line, the number lands

Nothing is captioned: the numbers and labels on screen are the only text.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from . import art, config, voice
from .config import W, H

INK, INK2 = config.INK, config.INK2
WHITE, DIM, ICE, HEAT, HEAT2, CREAM = (config.WHITE, config.DIM, config.ICE,
                                       config.HEAT, config.HEAT2, config.CREAM)
M = 64
RAIL, FOOT = 120, 1846

SPEEDS = [("SNAIL", "snail", 0.0012, "1.2 mm/s"),
          ("CHEETAH", "cheetah", 31.0, "31 m/s"),
          ("F-22", "f22", 670.0, "670 m/s"),
          ("SATURN V", "saturnv", 2400.0, "2,400 m/s")]
WIDTHS = [110, 320, 520, 700]        # shared by every beat: a racer never changes size
SCROLL = [3.0, 150.0, 700.0, 1500.0]
COLOR = [WHITE, WHITE, WHITE, CREAM]
LANE_X = M + 140
RATIO = 558333.0
HEADLINE = 560000


# ------------------------------------------------------------------ easing
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def ease(u, p=3):
    u = clamp(u)
    return 1 - (1 - u) ** p


def smooth(u):
    u = clamp(u)
    return u * u * (3 - 2 * u)


def back(u, k=1.7):
    u = clamp(u)
    return 1 + (k + 1) * (u - 1) ** 3 + k * (u - 1) ** 2


def lerp(a, b, u):
    return a + (b - a) * u


def ramp(t, a, b):
    return clamp((t - a) / max(1e-6, b - a))


def fmt(n, dp=0):
    return f"{n:,.{dp}f}" if dp else f"{int(round(n)):,}"


def A(c, a=255):
    return (c[0], c[1], c[2], int(clamp(a, 0, 255)))


# ------------------------------------------------------------------ page furniture
_bg_cache = {}


def bg(top=(9, 13, 18), bot=(3, 5, 8), glow_y=1420, glow=0.55):
    key = (top, bot, glow_y, glow)
    if key in _bg_cache:
        return _bg_cache[key].copy()
    ys = np.linspace(0, 1, H)[:, None]
    cols = np.zeros((H, 3))
    for c in range(3):
        cols[:, c] = np.interp(ys[:, 0], [0.0, 0.55, 1.0], [top[c], 6 if c < 2 else 8, bot[c]])
    base = Image.fromarray(np.repeat(cols[:, None, :], W, axis=1).astype(np.uint8), "RGB").convert("RGBA")
    yy, xx = np.mgrid[0:H, 0:W]
    dd = np.sqrt(((xx - W / 2) / 900) ** 2 + ((yy - glow_y) / 520) ** 2)
    a = np.clip(1 - dd, 0, 1) ** 2.2 * glow
    tint = Image.new("RGBA", (W, H), (30, 46, 62, 255))
    tint.putalpha(Image.fromarray((a * 255).astype(np.uint8), "L"))
    base.alpha_composite(tint)
    _bg_cache[key] = base
    return base.copy()


def grid(img, step=64, alpha=16, y0=470, y1=1800):
    d = ImageDraw.Draw(img, "RGBA")
    yy = y0 + ((y0) % step)
    while yy < y1:
        d.line([(0, yy), (W, yy)], fill=config.GRID + (alpha,), width=1)
        yy += step
    xx = 0
    while xx < W:
        d.line([(xx, y0), (xx, y1)], fill=config.GRID + (int(alpha * 0.75),), width=1)
        xx += step
    return img


def rail(img, d, idx, total=5):
    d.line([(M, RAIL), (W - M, RAIL)], fill=(150, 190, 210, 40), width=1)
    art.text(d, (M, RAIL - 22), "SPEED", art.font("mono", 19), (150, 176, 192, 215), tracking=6)
    art.text(d, (W - M, RAIL - 22), f"{idx:02d} / {total:02d}", art.font("mono", 17),
             (120, 150, 170, 190), anchor="rs", tracking=2)


def footer(img, d, s):
    d.line([(M, FOOT - 46), (W - M, FOOT - 46)], fill=(150, 190, 210, 28), width=1)
    art.text(d, (M, FOOT), s, art.font("mono", 15), (128, 154, 172, 200), tracking=3)
    art.text(d, (W - M, FOOT), "HIDDEN SYSTEMS", art.font("mono", 15),
             (128, 154, 172, 200), anchor="rs", tracking=4)


def paste(img, sp, xy, anchor="lb", alpha=1.0):
    x, y = xy
    if anchor[0] == "m":
        x -= sp.size[0] / 2
    elif anchor[0] == "r":
        x -= sp.size[0]
    if anchor[1] == "m":
        y -= sp.size[1] / 2
    elif anchor[1] == "b":
        y -= sp.size[1]
    if alpha < 1.0:
        sp = sp.copy()
        sp.putalpha(sp.split()[3].point(lambda v: int(v * alpha)))
    img.alpha_composite(sp, (int(x), int(y)))


def label(img, xy, s, size=17, color=(150, 176, 192, 220), tracking=3, anchor="ls", font="mono"):
    art.text(ImageDraw.Draw(img), xy, s, art.font(font, size), color, anchor=anchor, tracking=tracking)


def ghosts(img, sp, xy, color, n=5, dx=26, blur=3.0, a0=70):
    """Motion ghosts behind a sprite: same size, offset back, fading — never stretched."""
    for k in range(n, 0, -1):
        g = sp.filter(ImageFilter.GaussianBlur(blur * (k / n) + 1.0))
        g = art.recolor(g, A(color, a0 * (1 - k / (n + 1)) ** 1.4))
        paste(img, g, (xy[0] - dx * k, xy[1]), "lb")


_grain_bank = []


def _grain_frames(n=8, amount=2.2):
    while len(_grain_bank) < n:
        rng = np.random.default_rng(100 + len(_grain_bank))
        _grain_bank.append(rng.normal(0, amount, (H, W)).astype(np.int16))
    return _grain_bank


def _blit(img, lay, box):
    img.alpha_composite(lay, (int(box[0]), int(box[1])))


def streak(img, y, x0, x1, color, w=2, alpha=110, blur=0):
    """A blurred line, drawn in a cropped layer: blurring a full 1080x1920 frame 18x per frame
    is 90 % of the render cost for a 2 px line."""
    x0, x1 = (x0, x1) if x0 <= x1 else (x1, x0)
    if x1 - x0 < 2:
        return
    if not blur:
        ImageDraw.Draw(img, "RGBA").line([(x0, y), (x1, y)], fill=A(color, alpha), width=w)
        return
    pad = int(blur * 3) + 2
    box = (max(0, int(x0 - pad)), max(0, int(y - pad - w)), min(W, int(x1 + pad)), min(H, int(y + pad + w)))
    if box[2] - box[0] < 2 or box[3] - box[1] < 2:
        return
    lay = Image.new("RGBA", (box[2] - box[0], box[3] - box[1]), (0, 0, 0, 0))
    ImageDraw.Draw(lay).line([(x0 - box[0], y - box[1]), (x1 - box[0], y - box[1])],
                             fill=A(color, alpha), width=w)
    _blit(img, lay.filter(ImageFilter.GaussianBlur(blur)), box)


def plume(img, x, y, t, scale=1.0):
    pad = 40 + int(150 * scale)
    box = (max(0, int(x - pad)), max(0, int(y - pad * 0.5)), min(W, int(x + 30)), min(H, int(y + pad * 0.5)))
    if box[2] - box[0] < 4 or box[3] - box[1] < 4:
        return
    lay = Image.new("RGBA", (box[2] - box[0], box[3] - box[1]), (0, 0, 0, 0))
    dl = ImageDraw.Draw(lay)
    x, y = x - box[0], y - box[1]
    for k in range(3):
        L = (52 + 40 * k) * scale * (0.88 + 0.26 * math.sin(t * 53 + k * 2.1))
        h = (8 + 5 * k) * scale
        col = [(255, 214, 140, 200), (255, 150, 60, 160), (255, 92, 28, 120)][k]
        dl.polygon([(x - 2, y - h), (x - L * 0.45, y - h * 1.6), (x - L, y),
                    (x - L * 0.45, y + h * 1.6), (x - 2, y + h)], fill=col)
    _blit(img, lay.filter(ImageFilter.GaussianBlur(6)), box)


def lane(img, d, i, y, w=None, alpha=1.0):
    d.line([(M, y), (W - M, y)], fill=(150, 190, 210, int(38 * alpha)), width=1)


def halo_text(img, xy, s, kind, size, color, anchor="ls", tracking=0):
    """Text that survives being laid over a plume: a dark pass underneath, then the ink."""
    d = ImageDraw.Draw(img, "RGBA")
    f = art.font(kind, size)
    for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
        art.text(d, (xy[0] + dx, xy[1] + dy), s, f, (5, 7, 10, min(235, color[3])), anchor=anchor,
                 tracking=tracking)
    art.text(d, xy, s, f, color, anchor=anchor, tracking=tracking)


def lane_labels(img, i, y, alpha=1.0, speed_right=False):
    halo_text(img, (M, y - 46), SPEEDS[i][0], "mono", 17, A((206, 222, 234), 235 * alpha), tracking=3)
    if speed_right:
        halo_text(img, (W - M, y - 22), SPEEDS[i][3], "mono", 17, A(HEAT2, 240 * alpha),
                  anchor="rs", tracking=1)
    else:
        halo_text(img, (M, y - 22), SPEEDS[i][3], "mono", 14, A((150, 176, 194), 215 * alpha), tracking=2)


def sprite_of(i, w=None, t=0.0):
    w = WIDTHS[i] if w is None else w
    if i == 0:
        return art.sprite("snail", w, phase=round((t * 0.5 % 1.0) * 24) / 24)
    if i == 1:
        return art.sprite("cheetah", w, phase=round((t * 2.4 % 1.0) * 24) / 24)
    if i == 2:
        return art.sprite("f22", w)
    return art.sprite("saturnv", w)


def startline(img, d, x, y0, y1, u=1.0):
    if u <= 0:
        return
    yb = lerp(y0, y1, ease(u))
    d.line([(x, y0), (x, yb)], fill=(238, 246, 252, 190), width=3)
    d.line([(x - 10, y0), (x + 10, y0)], fill=(238, 246, 252, 120), width=1)


# ------------------------------------------------------------------ beats
class Beat:
    def __init__(self, name, t0, t1):
        self.name, self.t0, self.t1 = name, t0, t1

    def u(self, t):
        return ramp(t, self.t0, self.t1)


def plan(clock):
    st = [l["start"] for l in clock["lines"]]
    total = clock["total"]
    cues = {}
    for k, (li, ph) in {"in": (1, "in"), "mm": (1, "millimetres"), "km": (2, "kilometres"),
                        "len": (3, "twenty"), "every": (3, "every"), "drag": (4, "drag"),
                        "hours": (4, "hours"), "jet": (5, "jet"), "five": (5, "five")}.items():
        try:
            cues[k] = voice.cue(clock, li, ph)
        except KeyError:
            cues[k] = st[li]
    split = cues["km"] - 0.55          # the ladder takes over before the word "kilometres"
    beats = [Beat("hook", 0.0, st[1]), Beat("race", st[1], split),
             Beat("scale", split, st[3]), Beat("length", st[3], st[4]),
             Beat("drag", st[4], st[5]), Beat("close", st[5], total)]
    return beats, cues, total


# ---- B0 HOOK
def draw_hook(img, d, t, b):
    count = ease(ramp(t, 0.12, 1.5), 2.4) * HEADLINE
    hero = ease(ramp(t, 0.02, 0.45))
    ynum = 400 + (1 - hero) * 26
    s = fmt(count)
    f = art.font("hero", 208)
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    dl = ImageDraw.Draw(lay)
    art.text(dl, (M - 4, ynum), s, f, A(WHITE, 255 * hero))
    img.alpha_composite(lay)
    nx = M - 4 + art.tw(d, s, f)
    art.text(d, (nx + 22, ynum - 92), "×", art.font("hero", 116), A(HEAT, 255 * hero))
    d.line([(M, 442), (M + 440 * hero, 442)], fill=A(HEAT, 200 * hero), width=3)
    label(img, (M, 480), "FASTER THAN A GARDEN SNAIL", 23, A(HEAT2, 240 * hero), 5)
    label(img, (M, 512), "EXACT RATIO 558,333x", 16, A((132, 158, 176), 210 * hero), 2)

    ys = [660, 960, 1260, 1560]
    for i, y in enumerate(ys):
        a = ease(ramp(t, 0.34 + 0.10 * i, 0.66 + 0.10 * i))
        if a <= 0.01:
            continue
        lane(img, d, i, y, alpha=a)
        sp = sprite_of(i, t=t)
        slide = (1 - a) * 150
        if i == 3:
            plume(img, LANE_X + slide + 6, y - 8 - sp.size[1] * 0.45, t, 0.9 * a)
        if slide > 2:
            ghosts(img, sp, (LANE_X + slide, y - 8), COLOR[i], 4, 22, 3.0, 60 * a)
        paste(img, sp, (LANE_X + slide, y - 8), "lb", a)
        halo_text(img, (M, y - 46), SPEEDS[i][0], "mono", 17, A((206, 222, 234), 235 * a), tracking=3)
        cnt = ease(ramp(t, 0.40 + 0.10 * i, 0.95 + 0.10 * i), 2.2)
        txt = (f"{SPEEDS[0][2] * 1000 * cnt:,.1f} mm/s" if i == 0
               else f"{SPEEDS[i][2] * cnt:,.0f} m/s")
        halo_text(img, (W - M, y - 22), txt, "mono", 17, A(HEAT2, 240 * a), anchor="rs", tracking=1)
    # one start line: a short tick at the head of every lane, drawn top to bottom
    for i, y in enumerate(ys):
        u = ramp(t, 1.05 + 0.05 * i, 1.25 + 0.05 * i)
        if u > 0:
            d.line([(LANE_X - 30, y - 6), (LANE_X - 30, y - 6 - 96 * ease(u))],
                   fill=A((238, 246, 252), 170), width=2)


# ---- B1 RACE
def draw_race(img, d, t, b, cues):
    t_in = cues.get("in", b.t0)
    pre = ramp(t, b.t0, t_in)
    tau = clamp((t - t_in) / 2.05)          # one second of racing, held long enough to read
    art.text(d, (M, 268), "ONE SECOND", art.font("hero", 84), A(WHITE, 255))
    ts = f"{tau:.2f}"
    f = art.font("mono", 104)
    art.text(d, (M, 402), ts, f, A(HEAT2, 255))
    art.text(d, (M + 14 + art.tw(d, ts, f), 402), "s", art.font("mono", 44), A(DIM, 220))
    d.line([(M, 444), (M + 520, 444)], fill=(150, 190, 210, 45), width=2)
    d.line([(M, 444), (M + 520 * tau, 444)], fill=A(HEAT, 230), width=4)
    # three start lights go out, then green
    for k, cx in enumerate((M + 596, M + 646, M + 696)):
        lit = pre >= (k + 1) / 3.6
        green = tau > 0
        col = (70, 200, 120) if green else (HEAT if lit else (44, 52, 60))
        d.ellipse([cx - 11, 392, cx + 11, 414], fill=A(col, 255 if (lit or green) else 150))

    ys = [680, 960, 1240, 1520]
    for i, y in enumerate(ys):
        lane(img, d, i, y)
        moved = SCROLL[i] * max(0.0, t - t_in)
        sub = 5 if SCROLL[i] > 60 else (3 if SCROLL[i] > 10 else 1)
        for k in range(sub):
            off = (moved + SCROLL[i] * 0.0167 * k / sub) % 90
            x = M - off
            while x < W - M:
                d.line([(x, y + 3), (x, y + 13)], fill=(160, 196, 214, int(80 / sub)), width=1)
                x += 90
        sp = sprite_of(i, t=t)
        bob = 0
        if i == 1 and tau > 0:
            bob = -abs(math.sin(t * 13.0)) * 10
        px = LANE_X
        mid = y - 8 - sp.size[1] / 2
        if tau > 0 and i > 0:
            # motion streak behind the racer, longer for the quick lanes
            L = {1: 210, 2: 470, 3: 640}[i] * min(1.0, tau * 4)
            streak(img, mid, max(M + 4, px - L), px - 6, COLOR[i], 2, 26 + 9 * i, 5 + 2 * i)
            for k in range(3 + i):
                yy = mid + (k - (1 + i / 2)) * 12
                streak(img, yy, max(M + 10, px - L * 0.8), px - 30 - k * 18, COLOR[i], 1,
                       12 + 4 * i, 7)
        if i == 3:
            plume(img, px + 6, mid, t, 1.05)
        paste(img, sp, (px, y - 8 + bob), "lb")
        lane_labels(img, i, y)
        dist = SPEEDS[i][2] * tau
        val, unit = live_dist(dist)
        fv = art.font("mono", 38)
        uw = art.tw(d, unit, art.font("mono", 17))
        art.text(d, (W - M, y - 22), unit, art.font("mono", 17), A((176, 198, 214), 215), anchor="rs")
        art.text(d, (W - M - uw - 12, y - 22), val, fv, A(HEAT2, 250), anchor="rs")

    # the ladder is laid down while the second is already spent
    if tau >= 0.98:
        g = ease(ramp(t, t_in + 2.0, b.t1), 1.6)
        lay_ladder(img, d, g, y=1666, lab=False, alpha=0.85)


def live_dist(dm):
    if dm < 0.01:
        return f"{dm * 1000:,.2f}", "mm"
    if dm < 1:
        return f"{dm * 100:,.1f}", "cm"
    if dm < 1000:
        return f"{dm:,.1f}", "m"
    return f"{dm / 1000:,.2f}", "km"


def lay_ladder(img, d, g, y=1500, lab=True, alpha=1.0):
    x0, x1 = M + 20, W - M - 20
    dec0, dec1 = -3.15, 4.0

    def px(dv):
        return x0 + (math.log10(dv) - dec0) / (dec1 - dec0) * (x1 - x0)

    d.line([(x0, y), (x1, y)], fill=A((150, 190, 210), 55 * alpha), width=1)
    d.line([(x0, y), (x0 + (x1 - x0) * g, y)], fill=A((190, 220, 235), 165 * alpha), width=2)
    ticks = [(0.001, "1 mm"), (0.01, "1 cm"), (0.1, "10 cm"), (1, "1 m"),
             (10, "10 m"), (100, "100 m"), (1000, "1 km"), (10000, "10 km")]
    for k, (dv, txt) in enumerate(ticks):
        if g < k / (len(ticks) - 1) * 0.94:
            continue
        xx = px(dv)
        d.line([(xx, y - 9), (xx, y + 9)], fill=A((190, 220, 235), 150 * alpha), width=1)
        if lab:
            label(img, (xx, y + 30), txt, 14, A((150, 186, 204), 200 * alpha), 1, "ms")
    return px


# ---- B2 SCALE
def draw_scale(img, d, t, b, cues):
    art.text(d, (M, 268), "ONE SECOND", art.font("hero", 84), A(WHITE, 255))
    label(img, (M, 320), "DISTANCE COVERED — LOGARITHMIC", 18, A((150, 176, 192), 220), 5)
    x0 = M + 20
    ay = 1500
    px = lay_ladder(img, d, 1.0, y=ay, lab=True, alpha=1.0)

    rows = [(0, 0.0012, "1.2 mm"), (1, 31.0, "31 m"), (2, 670.0, "670 m"), (3, 2400.0, "2.4 km")]
    for i, dist, lab in rows:
        y = 560 + 210 * i
        drop = ease(ramp(t, b.t0 + 0.30 + 0.20 * i, b.t0 + 0.85 + 0.20 * i), 2)
        xx = px(dist)
        sp = sprite_of(i, int(WIDTHS[i] * 0.52), t=t)
        if drop > 0:
            d.line([(xx, y + 16), (xx, lerp(y + 16, ay, drop))], fill=A(HEAT, 62 * drop), width=1)
        paste(img, sp, (M + 130, y), "lb", 0.95)
        halo_text(img, (M, y - 8), SPEEDS[i][0], "mono", 16, A((190, 212, 226), 220), tracking=3)
        art.text(d, (W - M, y - 16), lab, art.font("mono", 34), A(HEAT2, 240), anchor="rs")
        my = lerp(y + 16, ay, drop)
        d.ellipse([xx - 7, my - 7, xx + 7, my + 7], fill=A(HEAT, 255))
    label(img, (x0, ay + 70), "EACH MARKER IS THE SAME SECOND — 1 mm TO 10 km", 13,
          A((128, 152, 170), 200), 2)


# ---- B3 LENGTH
def draw_length(img, d, t, b, cues):
    t_every = cues.get("every", b.t0 + 1.5)
    art.text(d, (M, 268), "ITS OWN", art.font("hero", 84), A(WHITE, 255))
    art.text(d, (M, 356), "LENGTH", art.font("hero", 84), A(HEAT, 255))
    p1 = ramp(t, b.t0, b.t0 + 0.75)
    p2 = ramp(t, b.t0 + 0.45, t_every - 0.02)   # 22 lengths build under "twenty two ... length"

    # ---- the rocket, measured
    rw = 940
    sp = art.sprite("saturnv", rw)
    rx = M - 10
    ry = 470
    plume(img, rx + 10, ry + sp.size[1] / 2 + 26, t, 1.25)
    paste(img, sp, (rx, ry), "lt")
    # dimension line: grows with the beat, ticks every 10 m
    scale = 940 / 110.6
    dy = ry - 26
    grow = ease(ramp(t, b.t0 + 0.05, b.t0 + 0.85), 1.6)
    d.line([(rx, dy), (rx + 940 * grow, dy)], fill=A((200, 226, 240), 150), width=1)
    d.line([(rx, dy - 8), (rx, dy + 8)], fill=A((200, 226, 240), 180), width=1)
    for mval in range(0, 111, 10):
        xx = rx + mval * scale
        if mval * scale > 940 * grow:
            break
        d.line([(xx, dy - 7), (xx, dy + 7)], fill=A((200, 226, 240), 90), width=1)
        if mval and mval % 20 == 0 and mval < 100:
            label(img, (xx, dy - 14), f"{mval}", 13, A((150, 186, 204), 170), 1, "ms")
    if grow > 0.98:
        art.text(d, (rx + 940, dy - 16), "110.6 m", art.font("mono", 20), A(HEAT2, 240), anchor="rs")

    # ---- one second stacked 22 times
    if p2 > 0:
        sx, sy0, row = M + 20, 700, 40
        label(img, (M, 660), "ONE SECOND OF FLIGHT", 15, A((150, 176, 192), 210), 4)
        got = 0
        for k in range(22):
            a = ease(ramp(p2, 0.02 + k * 0.033, 0.14 + k * 0.033))
            if a <= 0:
                continue
            yy = sy0 + row * k
            d.rectangle([sx, yy, sx + 560, yy + 17], fill=A(CREAM, 245 * a))
            d.rectangle([sx, yy + 6, sx + 548, yy + 11], fill=A((16, 20, 26), 225 * a))
            got += a
        cnt = min(22, int(round(got)))
        art.text(d, (W - M, 1120), f"{cnt}", art.font("hero", 240), A(HEAT2, 255), anchor="rs")
        art.text(d, (W - M, 1188), "× ITS OWN LENGTH", art.font("mono", 18),
                 A((196, 212, 226), 235), anchor="rs", tracking=4)
        label(img, (W - M, 1240), "22 × 110.6 m = 2,433 m", 16, A((156, 180, 196), 210), 2, "rs")
        label(img, (W - M, 1278), "≈ 2.4 km, ROUNDED", 13, A((132, 156, 174), 195), 2, "rs")


# ---- B4 DRAG
def draw_drag(img, d, t, b, cues):
    art.text(d, (M, 268), "100 m DRAG", art.font("hero", 92), A(WHITE, 255))
    label(img, (M, 320), "SAME START · SAME FINISH LINE", 17, A((150, 176, 192), 215), 4)
    x0 = LANE_X
    x1 = W - M - 296
    ys = [620, 910, 1200, 1490]
    times = [("23 H", 0.0), ("3.2 S", 0.95), ("0.15 S", 1.12), ("0.04 S", 1.22)]
    widths = [90, 210, 320, 380]
    for i, y in enumerate(ys):
        d.line([(x0, y), (x1, y)], fill=(150, 190, 210, 55), width=1)
        # checkered finish
        for k in range(0, 104, 8):
            c = (238, 244, 248, 225) if (k // 8) % 2 == 0 else (22, 26, 32, 225)
            d.rectangle([x1 - 6, y - 96 + k, x1 + 6, y - 88 + k], fill=c)
        sp = sprite_of(i, widths[i], t=t)
        uu = clamp((t - b.t0) / max(0.25, times[i][1])) if i else 0.0
        p = uu ** 1.0
        px = lerp(x0 + 10, x1 - widths[i], p)
        if i >= 1 and 0 < p < 1:
            mid = y - 8 - sp.size[1] / 2
            streak(img, mid, x0, px + widths[i] * 0.6, COLOR[i], 2, 60, 5)
            ghosts(img, sp, (px, y - 8), COLOR[i], 2, 22, 3.0, 34)
        if i == 3:
            plume(img, px + 4, y - 8 - sp.size[1] / 2, t, 0.85)
        paste(img, sp, (px, y - 8), "lb")
        lane_labels(img, i, y)
        arrived = (p >= 1) or (i == 0 and t > b.t0 + 0.55)
        if arrived:
            a = 1.0 if i else ease(ramp(t, b.t0 + 0.55, b.t0 + 0.85))
            art.text(d, (W - M, y - 10), times[i][0], art.font("hero", 64), A(HEAT2, 255 * a), anchor="rs")
        else:
            true_s = (0.149, 0.0417)[i - 2] if i >= 2 else 3.23
            live = p * true_s
            fv = art.font("mono", 30)
            txt = f"{live:,.2f}"
            uw = art.tw(d, "s", art.font("mono", 16))
            art.text(d, (W - M, y - 12), "s", art.font("mono", 16), A((140, 162, 180), 190), anchor="rs")
            art.text(d, (W - M - uw - 8, y - 12), txt, fv, A((140, 162, 180), 200), anchor="rs")



# ---- B5 CLOSE
def draw_close(img, d, t, b, cues):
    t_num = cues.get("five", b.t0 + 0.2)
    val = ease(ramp(t, t_num - 0.15, t_num + 1.0), 2.2) * HEADLINE
    s = fmt(val)
    f = art.font("hero", 186)
    art.text(d, (M - 4, 420), s, f, A(WHITE, 255))
    art.text(d, (M - 4 + art.tw(d, s, f) + 8, 420 - 118), "×", art.font("hero", 118), A(HEAT, 255))
    label(img, (M, 458), "F-22 RAPTOR vs GARDEN SNAIL", 17, A((170, 196, 212), 220), 4)
    label(img, (M, 490), "672,000 M OF GROUND IN ONE HOUR", 13, A((120, 146, 164), 0), 2)
    ys = [700, 960, 1220, 1480]
    for i, y in enumerate(ys):
        a = ease(ramp(t, b.t0 + 0.08 * i, b.t0 + 0.26 + 0.08 * i))
        lane(img, d, i, y, alpha=a)
        sp = sprite_of(i, t=t)
        paste(img, sp, (LANE_X, y - 8), "lb", a)
        lane_labels(img, i, y, a)
    s2 = ease(ramp(t, b.t1 - 0.85, b.t1 - 0.35))
    if s2 > 0:
        label(img, (M, 1660), "HIDDEN SYSTEMS", 21, A((226, 236, 244), 230 * s2), 8)
        label(img, (M + 320, 1660), "SPEED / 01", 15, A((140, 164, 182), 190 * s2), 4)


# ------------------------------------------------------------------ film
class Film:
    def __init__(self, clock, ep=None):
        self.clock = clock
        self.beats, self.cues, self.total = plan(clock)

    def beat_at(self, t):
        for b in self.beats:
            if b.t0 <= t < b.t1:
                return b
        return self.beats[-1]

    def frame(self, t):
        b = self.beat_at(t)
        idx = self.beats.index(b) + 1
        img = bg(glow_y=1400 if b.name in ("race", "drag") else 1480)
        grid(img, 64, 14, 560)
        d = ImageDraw.Draw(img, "RGBA")
        rail(img, d, idx, 6)
        if b.name == "hook":
            draw_hook(img, d, t, b)
            footer(img, d, "SAME SECOND · SAME START LINE")
        elif b.name == "race":
            draw_race(img, d, t, b, self.cues)
            footer(img, d, "GROUND SCROLLS AT EACH REAL SPEED")
        elif b.name == "scale":
            draw_scale(img, d, t, b, self.cues)
            footer(img, d, "EVERY RACER ON ONE LADDER")
        elif b.name == "length":
            draw_length(img, d, t, b, self.cues)
            footer(img, d, "110.6 m LONG · 2,400 m EVERY SECOND")
        elif b.name == "drag":
            draw_drag(img, d, t, b, self.cues)
            footer(img, d, "23 HOURS vs 0.04 SECONDS")
        else:
            draw_close(img, d, t, b, self.cues)
            footer(img, d, "670 m/s ÷ 1.2 mm/s")
        if b.name in ("hook", "close"):
            u = b.u(t)
            img = push(img, 1.0 + 0.035 * ease(u, 1.4), 0.5, 0.46)
        return vignette(grain(img.convert("RGB")))

    def frames(self):
        n = int(round(self.total * config.FPS))
        for k in range(n):
            yield np.asarray(self.frame(k / config.FPS), dtype=np.uint8).tobytes()


_gi = [0]


def push(img, s=1.0, cx=0.5, cy=0.5):
    """A slow camera push: crop a shrinking window and blow it back up. Keeps a held frame alive."""
    if s <= 1.001:
        return img
    w, h = int(W / s), int(H / s)
    x = int((W - w) * cx)
    y = int((H - h) * cy)
    return img.crop((x, y, x + w, y + h)).resize((W, H), Image.BICUBIC)


def grain(rgb, amount=2.2):
    bank = _grain_frames()
    g = bank[_gi[0] % len(bank)]
    _gi[0] += 1
    a = np.asarray(rgb, dtype=np.int16)
    a += g[..., None]
    np.clip(a, 0, 255, out=a)
    return Image.fromarray(a.astype(np.uint8), "RGB")


_vig = None


def vignette(rgb, k=0.40):
    global _vig
    if _vig is None:
        yy, xx = np.mgrid[0:H, 0:W]
        dd = np.sqrt(((xx - W / 2) / (W * 0.66)) ** 2 + ((yy - H / 2) / (H * 0.66)) ** 2)
        _vig = np.clip(1 - k * np.clip(dd, 0, 1.5) ** 2.2, 0, 1).astype(np.float32)
    a = np.asarray(rgb, dtype=np.float32) * _vig[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")


if __name__ == "__main__":
    import sys
    clock = json.loads(Path(sys.argv[1]).read_text())
    f = Film(clock)
    times = [float(x) for x in sys.argv[2:]] or [1.0, 2.5, 3.6, 5.0, 7.0, 8.4, 9.6, 11.2, 13.4, 15.2, 17.0, 19.0]
    for tt in times:
        f.frame(tt).save("/workspace/tmp_speed/f_%05.2f.png" % tt)
    print("beats", [(b.name, round(b.t0, 2), round(b.t1, 2)) for b in f.beats], "total", f.total)
    print("cues", {k: round(v, 2) for k, v in f.cues.items()})
