#!/usr/bin/env python3
"""lf_pro - the benchmark's type and data devices, at broadcast weight.

What the pilot had was editorial type: a thin grotesk at 27 px on a flat field.
What PolyMatter has, measured off the four frames in `browser/polymatter_now_*`,
is different in three ways, and each is a device in this module:

  weight    the display face is set at 800 with a hairline stroke, so a word can
            carry a frame on its own; the small face is 400-500, and the
            difference is the hierarchy (no boxes, no rules).
  shadow    every glyph carries a two-layer shadow - a tight 2 px contact and a
            7 px soft drop at 55 % - which is what keeps type legible on a
            satellite that has roads, water and cloud under it.
  data      a ranking is two columns and a pitch, with the subject row in gold;
            a chart is a title with one word in the accent colour, a grey
            subtitle, rules at the labelled values only, mirrored axis labels,
            and a line heavy enough to read as a drawn stroke.

    python3 lf_pro.py            # renders a probe sheet to tmp/pro_type.png
"""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import lf_tokens as LT

HERE = Path(__file__).resolve().parent
FB = LT.T.GEO / "fonts"
FONT = {
    "400": FB / "Inter-400.ttf",
    "500": FB / "Inter-500.ttf",
    "600": FB / "Inter-600.ttf",
    "700": FB / "Inter-700.ttf",
    "800": FB / "Inter-800.ttf",
}
W, H = LT.W, LT.H

# --------------------------------------------------------------- the ink ---
GOLD = (246, 180, 14)          # measured off the subject row in the 105 s frame
GOLD_PALE = (255, 214, 92)
WHITE = (255, 255, 255)
INK = (242, 243, 246)
SUB = (158, 164, 172)          # a subtitle, an axis tick
SUB_DEEP = (108, 116, 128)
AXIS = (206, 220, 228)         # the mirrored axis labels: white at ~78 %
ORANGE = (242, 131, 0)         # the benchmark's first chart colour
BLUE = (28, 86, 240)           # its second
SHADOW = (0, 0, 0)

_FONTS: dict = {}
_SPRITES: dict = {}


def _has_hangul(s: str) -> bool:
    return any(0xAC00 <= ord(c) <= 0xD7A3 or 0x3130 <= ord(c) <= 0x318F for c in s)


def _font_for(s: str, weight: str) -> Path:
    """Korean text gets a Korean face or an error - never Latin boxes."""
    if _has_hangul(s):
        from engine import fonts
        return fonts.hangul()
    return FONT.get(weight, FONT["400"])


def _font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    key = (str(path), size)
    if key not in _FONTS:
        _FONTS[key] = ImageFont.truetype(str(path), size)
    return _FONTS[key]


@dataclass
class Spr:
    img: Image.Image
    dx: int
    dy: int
    w: int = 0
    h: int = 0

    def __post_init__(self):
        self.w, self.h = self.img.size


def _render(s: str, size: int, color, weight: str, track: float, stroke: float,
            alpha: float) -> Spr:
    f = _font(_font_for(s, weight), size)
    tr = track * size
    adv = sum(f.getlength(ch) for ch in s) + tr * max(0, len(s) - 1)
    pad = int(8 + stroke * 2)
    asc, desc = f.getmetrics()
    w = int(math.ceil(adv)) + 2 * pad
    h = asc + desc + 2 * pad
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    x = pad
    a = int(round(255 * alpha))
    for ch in s:
        if ch != " ":
            d.text((x, pad + asc), ch, font=f, fill=tuple(color) + (a,),
                   anchor="ls", stroke_width=int(round(stroke)),
                   stroke_fill=tuple(color) + (a,))
        x += f.getlength(ch) + tr
    bb = lay.getbbox()
    if bb is None:
        return Spr(lay, -pad, -(pad + asc))
    return Spr(lay, -pad, -(pad + asc))


def sprite(s: str, size: int, color, weight="800", track=0.0, stroke=0.0,
           alpha=1.0) -> Spr:
    a = max(0.0, min(1.0, alpha))
    key = (s, size, tuple(color), weight, round(track, 4), round(stroke, 2),
           int(a * 30))
    sp = _SPRITES.get(key)
    if sp is None:
        sp = _render(s, size, color, weight, track, stroke, int(a * 30) / 30)
        _SPRITES[key] = sp
    return sp


def tw(s: str, size: int, weight="800", track=0.0) -> float:
    f = _font(_font_for(s, weight), size)
    return sum(f.getlength(ch) for ch in s) + track * size * max(0, len(s) - 1)


# ------------------------------------------------------------- the putter ---
def put(frame: Image.Image, s: str, xy, *, size, color=WHITE, weight="800",
        track=0.0, stroke=0.0, anchor="ls", alpha=1.0,
        shadow=(3.2, 7.0, 0.55), shadow2=(1.6, 2.2, 0.45), tag="") -> tuple:
    """Draw one run of type with the benchmark's two-layer shadow.

    `shadow`  (dy, blur, alpha) - the soft drop that sits under the word
    `shadow2` a tight contact shadow that keeps the edge against bright ground
    """
    if not s or alpha <= 0.002:
        return (0, 0, 0, 0)
    sp = sprite(s, size, color, weight, track, stroke, alpha)
    x, y = xy
    if anchor[0] == "m":
        x -= tw(s, size, weight, track) / 2
    elif anchor[0] == "r":
        x -= tw(s, size, weight, track)
    px, py = int(round(x)) + sp.dx, int(round(y)) + sp.dy
    mask = sp.img.split()[3]
    for dy, blur, a in ((shadow2 or (0, 0, 0)), shadow or (0, 0, 0)):
        if a <= 0:
            continue
        m = mask.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * a))
        sh = Image.new("RGB", sp.img.size, SHADOW)
        frame.paste(sh, (px, py + int(round(dy))), m)
    frame.paste(sp.img, (px, py), sp.img)
    return (px, py, px + sp.w, py + sp.h)


# ---------------------------------------------------------------- ranking ---
def rank_table(frame: Image.Image, rows, *, x_name=520, x_value=1852, y0=330,
               pitch=70, size=54, hi=3, hi_color=GOLD, color=WHITE,
               title=None, title_size=38, title_color=(246, 248, 252), track=-0.012):
    """PolyMatter's ranking: name flush left, value flush right, one gold row.

    `rows` is a list of (name, value); `hi` is the index of the subject.
    """
    if title:
        put(frame, title, (x_value, y0 - 58), size=title_size, color=title_color,
            weight="600", anchor="rs", track=0.0, stroke=0.0,
            shadow=(2.5, 5.0, 0.5), shadow2=(1.2, 1.6, 0.4))
    for i, (name, value) in enumerate(rows):
        col = hi_color if i == hi else color
        y = y0 + i * pitch
        put(frame, name, (x_name, y), size=size, color=col, weight="800", track=track,
            stroke=0.6)
        put(frame, value, (x_value, y), size=size, color=col, weight="800", track=track,
            stroke=0.6, anchor="rs")
    return x_name, x_value, y0 + len(rows) * pitch


# ------------------------------------------------------------------ chart ---
def hline(frame: Image.Image, x0, x1, y, color=(255, 255, 255), alpha=0.34, width=1.6):
    lay = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    ImageDraw.Draw(lay).rectangle([int(x0), int(y), int(x1), int(round(y + width))],
                                  fill=tuple(color) + (int(255 * alpha),))
    frame.paste(Image.alpha_composite(frame.convert("RGBA"), lay).convert("RGB"), (0, 0))


def thick_line(frame: Image.Image, pts, color, width=12.0, *, glow=0.0,
               shadow=(6.0, 0.55)) -> None:
    """The benchmark's data stroke: a drop shadow, an optional bleed, the line."""
    lay = frame.convert("RGBA")
    if shadow:
        dy, a = shadow
        sh = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).line([(x, y + dy) for x, y in pts],
                                fill=(0, 0, 0, int(255 * a)),
                                width=int(width + 5), joint="curve")
        lay = Image.alpha_composite(lay, sh.filter(ImageFilter.GaussianBlur(width * 0.55)))
    if glow:
        gl = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        ImageDraw.Draw(gl).line(pts, fill=tuple(color) + (int(255 * glow * 0.5),),
                                width=int(width * 2.6), joint="curve")
        lay = Image.alpha_composite(lay, gl.filter(ImageFilter.GaussianBlur(width * 1.1)))
    core = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    ImageDraw.Draw(core).line(pts, fill=tuple(color) + (255,), width=int(round(width)),
                              joint="curve")
    # round caps, so a thick stroke does not end in a square
    d = ImageDraw.Draw(core)
    for x, y in (pts[0], pts[-1]):
        d.ellipse([x - width / 2, y - width / 2, x + width / 2, y + width / 2],
                  fill=tuple(color) + (255,))
    lay = Image.alpha_composite(lay, core)
    frame.paste(lay.convert("RGB"), (0, 0))


def chart_title(frame: Image.Image, parts, cx, y, *, size=52, track=-0.018,
                stroke=0.8):
    """A title whose subject word is the accent colour: [(word, colour), ...]."""
    total = sum(tw(t, size, "800", track) + (size * 0.28 if i else 0)
                for i, (t, _) in enumerate(parts))
    x = cx - total / 2
    for i, (text, color) in enumerate(parts):
        put(frame, text, (x, y), size=size, color=color, weight="800", track=track,
            stroke=stroke)
        x += tw(text, size, "800", track) + (size * 0.28 if i < len(parts) - 1 else 0)
    return x


def panel(frame: Image.Image, *, box, ticks, years, series, title_parts=None,
          title_y=None, subtitle=None, subtitle_y=None, axis_size=30, year_size=30,
          grid_alpha=0.32, label_size=34, label_weight="800", y_fmt=lambda v: v,
          mirror=True, x_side=28):
    """One PolyMatter chart panel: rules at ticks, axis labels both sides."""
    x0, y0, x1, y1 = box
    if title_parts:
        chart_title(frame, title_parts, (x0 + x1) / 2, title_y if title_y else y0 - 96)
    if subtitle:
        put(frame, subtitle, ((x0 + x1) / 2, subtitle_y or (title_y or y0 - 96) + 44),
            size=32, color=SUB, weight="400", anchor="ms", stroke=0.0,
            shadow=(2.4, 5.0, 0.45), shadow2=(1.2, 1.6, 0.35))
    vmax = max(v for _, vals, *_ in series for v in vals) if series else 1
    for t in ticks:
        y = y1 - (t / ticks[-1]) * (y1 - y0)
        hline(frame, x0, x1, y, alpha=grid_alpha)
        put(frame, y_fmt(t), (x0 - x_side, y + axis_size * 0.36), size=axis_size,
            color=AXIS, weight="500", anchor="rs", stroke=0.0,
            shadow=(2.0, 4.5, 0.45), shadow2=(1.0, 1.4, 0.3))
        if mirror:
            put(frame, y_fmt(t), (x1 + x_side, y + axis_size * 0.36), size=axis_size,
                color=AXIS, weight="500", anchor="ls", stroke=0.0,
                shadow=(2.0, 4.5, 0.45), shadow2=(1.0, 1.4, 0.3))
    for yr in years:
        pass
    return (x0, x1, y0, y1)


def year_axis(frame, box, years, y, *, size=30, color=AXIS, color_map=None):
    x0, y0, x1, y1 = box
    for yr in years:
        x = x0 + (yr - years[0]) / (years[-1] - years[0]) * (x1 - x0)
        put(frame, str(yr), (x, y), size=size, color=color, weight="500", anchor="ms",
            stroke=0.0, shadow=(2.0, 4.5, 0.45), shadow2=(1.0, 1.4, 0.3))


def series_label(frame, text, xy, *, color=WHITE, size=40, weight="800", anchor="ms",
                 stroke=0.5):
    put(frame, text, xy, size=size, color=color, weight=weight, anchor=anchor,
        track=-0.01, stroke=stroke, shadow=(3.0, 6.0, 0.55), shadow2=(1.5, 2.0, 0.4))


def callout_arrow(frame: Image.Image, start, end, color=ORANGE, width=5.0, curve=0.35):
    """The little hand-drawn arrow the benchmark uses to point at a line."""
    (x0, y0), (x1, y1) = start, end
    pts = []
    for i in range(24):
        u = i / 23
        x = x0 + (x1 - x0) * u
        y = y0 + (y1 - y0) * u + math.sin(u * math.pi) * curve * (x1 - x0) * 0.18
        pts.append((x, y))
    thick_line(frame, pts, color, width, shadow=(4.0, 0.45), glow=0.0)
    # the head
    ang = math.atan2(pts[-1][1] - pts[-3][1], pts[-1][0] - pts[-3][0])
    lay = frame.convert("RGBA")
    d = ImageDraw.Draw(lay)
    for da in (math.radians(148), math.radians(-148)):
        d.line([pts[-1], (pts[-1][0] + width * 3.4 * math.cos(ang + da),
                          pts[-1][1] + width * 3.4 * math.sin(ang + da))],
               fill=tuple(color) + (255,), width=int(width))
    frame.paste(lay.convert("RGB"), (0, 0))


def scrim(frame: Image.Image, box, strength=0.55, feather=140) -> Image.Image:
    """A soft dark panel behind a table: the reference darkens, never boxes."""
    x0, y0, x1, y1 = box
    m = Image.new("L", frame.size, 0)
    d = ImageDraw.Draw(m)
    d.rectangle([x0, y0, x1, y1], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(feather))
    a = np.asarray(frame, np.float32)
    k = (np.asarray(m, np.float32) / 255.0 * strength)[:, :, None]
    return Image.fromarray(np.clip(a * (1 - k), 0, 255).astype(np.uint8))


def grade(img: Image.Image, *, gain=1.0, gamma=1.0, tint=(1, 1, 1), sat=1.0,
          lift=0.0) -> Image.Image:
    a = np.asarray(img.convert("RGB"), np.float32) / 255.0
    lum = a @ np.array([0.299, 0.587, 0.114], np.float32)
    a = a * sat + lum[:, :, None] * (1 - sat)
    a = np.clip(a, 0, 1) ** gamma * gain + lift * (1 - a) ** 3
    a = a * np.array(tint, np.float32)
    return Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8))
