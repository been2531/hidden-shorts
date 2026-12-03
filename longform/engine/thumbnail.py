#!/usr/bin/env python3
"""thumbnail - the 1280x720 still YouTube gets: one subject, one claim, nothing else.

Seven episodes shipped with one thumbnail design, a frame of the film's opening
cut.  In a feed they read as the same video, and the low-contrast still of a dark
map said nothing about which fight the episode is.  The fix is not seven
hand-made pictures - nothing on this channel is drawn by hand.  It is four
compositions, chosen by the spec, that take their subject from Natural Earth and
the locked flags and their numbers from the film's own data:

    ① split_vs      two country silhouettes, flag-filled; `true_scale` draws them
                    on one scale, so "22x smaller" is the picture itself.
    ② cliff_chart   the film's own series, one bold falling line and the number it
                    ends on.
    ③ hero_icon     one object a side as flat vector (a cooling tower against a
                    turbine, a full drop against an empty one).
    ④ map_spotlight a Mercator window of coast with the canal, or the border, as
                    the one light line.

What a still carries is the subject and the claim, and nothing is written small.
No wordmark (the feed prints the channel name under the tile), no value chips
("85 FT", "0 FT"), no unit captions ("BIRTHS PER WOMAN"), no axis labels, no
"VS" badge, no "TO SCALE" plate: at 320x180 a 24 px label is 6 px of grey paste,
and every one of them was another thing to re-check when a spec changed.  The
rules that remain are the ones a feed enforces, and they are measured:

  * the title never sets below 88 px on 1280 (22 px in the feed) and its block is
    fitted, not guessed;
  * the contrast under each line is read from the pixels behind it, and a line
    that cannot reach 4.5:1 falls back to the type colour rather than shipping
    unreadable (returned as `text_contrast`);
  * flat fills, real borders, real coastlines, one accent per still.

A spec with no `thumbnail_style` still gets the frame of the film it always got:

    python -m engine.thumbnail --mp4 ci_out/<id>.mp4 --plan build/<id>/plan.json \\
        --out ci_out/<id>.thumbnail.png

    python -m engine.thumbnail --plans episodes --out-dir ci_out/thumbs \\
        --sheet downloads/week.png --size 320      # the week as a phone feed

The stills are generated from the spec alone - no flag is fetched, the two
geometry files are Natural Earth and pinned in assets.lock.json with the flags.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import engine  # noqa: F401
from engine import ffmpeg as _ff  # noqa: F401  (kept importable for callers)
from engine.render import ffmpeg_exe
from engine import fonts as _fonts
from engine import thumbgeo as GEO

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageChops, ImageFont
except Exception:                               # pragma: no cover - the CI image has it
    Image = None

TW, TH = 1280, 720
MAX_BYTES = 2 * 1000 * 1000     # YouTube's hard limit for a custom thumbnail
JPEG_QUALITY = 92
STYLES = ("split_vs", "cliff_chart", "hero_icon", "map_spotlight")

# --- palette -----------------------------------------------------------------
# Two grounds only, so seven stills still look like one channel. The accent is
# per episode and comes from the spec.
PAPER = (240, 234, 223)
PAPER_DEEP = (222, 212, 196)
INK = (13, 15, 19)
NIGHT = (9, 11, 15)
NIGHT_2 = (17, 21, 28)
WHITE = (247, 249, 252)
GREY = (150, 158, 172)
FLAG_DIR = Path(__file__).resolve().parent.parent / "data" / "flags"
LOCK = Path(__file__).resolve().parent.parent / "assets.lock.json"


# --- colour ------------------------------------------------------------------
def hex_rgb(s, default=(255, 197, 61)):
    """'#FFC53D' or [255,197,61] -> (r,g,b); a spec may carry either."""
    if isinstance(s, (list, tuple)) and len(s) == 3:
        return tuple(int(v) for v in s)
    if isinstance(s, str) and s.startswith("#") and len(s) == 7:
        return tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))
    return default


def _lum(rgb) -> float:
    def ch(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgb[:3]
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a, b) -> float:
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


# --- spec --------------------------------------------------------------------
def episode_data(plan: dict) -> dict:
    return ((plan.get("episode") or {}).get("data") or plan.get("data") or {})


def hook_of(plan: dict) -> str:
    """The 2-4 word hook the spec carries for the thumbnail."""
    return str(episode_data(plan).get("thumbnail_hook") or "").strip()


def style_of(plan: dict) -> dict | None:
    """The composition the spec asks for, as a dict; None keeps the film-frame still."""
    st = episode_data(plan).get("thumbnail_style")
    if not st:
        return None
    if isinstance(st, str):
        st = {"layout": st}
    if st.get("layout") not in STYLES:
        raise ValueError(f"unknown thumbnail_style.layout {st.get('layout')!r} (have {STYLES})")
    return st


def title_lines(st: dict, plan: dict) -> list[dict]:
    """The claim as lines: the spec's own breaks, else its hook cut at the sentences.

    A line is {"t": text, "c": role}; a bare string becomes role `accent` when its
    index is the spec's `accent_line`, else `ink`.
    """
    raw = st.get("lines") or st.get("title")
    if not raw:
        raw = [p.strip() for p in re.split(r"(?<=[.!?])\s+", hook_of(plan)) if p.strip()]
        raw = raw or [hook_of(plan)]
    out = []
    for i, l in enumerate(raw):
        role = "accent" if st.get("accent_line") == i else "ink"
        if isinstance(l, str):
            out.append({"t": l, "c": role})
        else:
            out.append({"t": str(l.get("t", "")), "c": l.get("c", role)})
    return [l for l in out if l["t"].strip()]


def ground_of(st: dict) -> str:
    if st.get("ground"):
        return st["ground"]
    return "paper" if st["layout"] == "split_vs" and not st.get("true_scale") else "night"


# --- primitives --------------------------------------------------------------
def _grain(img, sigma=1.5, alpha=6):
    """A paper tooth, not noise: broad, very low alpha, overlaid once."""
    w, h = img.size
    g = Image.effect_noise((w, h), 26).filter(ImageFilter.GaussianBlur(sigma))
    return Image.blend(img, ImageChops.overlay(img, g.convert("RGB")), alpha / 100.0)


def _vignette(img, strength=0.14):
    w, h = img.size
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).ellipse([-w * 0.28, -h * 0.42, w * 1.28, h * 1.42], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(w * 0.05))
    return Image.composite(img, Image.blend(img, Image.new("RGB", img.size, (0, 0, 0)), strength), m)


def ground(size, tone="paper"):
    """The base field: flat colour, one soft top light, paper tooth, a corner vignette."""
    w, h = size
    if tone == "paper":
        top, bot = mix(PAPER, WHITE, 0.30), PAPER_DEEP
    elif tone == "night":
        top, bot = NIGHT_2, (7, 8, 11)
    else:
        top = bot = hex_rgb(tone, PAPER)
    img = Image.new("RGB", (w, h), top)
    d = ImageDraw.Draw(img)
    for y in range(h):
        d.line([(0, y), (w, y)], fill=mix(top, bot, y / max(1, h - 1)))
    return _vignette(_grain(img), 0.10 if tone == "paper" else 0.22)


_FLAGS: dict = {}
_LOCKED: dict = {}


def flag_img(code: str):
    """A country's flag, checked against the hash in assets.lock.json.

    A flag is a locked input like a plate: a file that no longer hashes to the
    value pinned for it is an error (a changed flag is a decision), not a silent
    substitute.
    """
    code = code.lower()
    if code in _FLAGS:
        return _FLAGS[code]
    p = FLAG_DIR / f"{code}.png"
    if not p.is_file():
        raise FileNotFoundError(f"flag {code!r} not in {FLAG_DIR} (assets.lock.json: flag_{code})")
    if not _LOCKED:
        _LOCKED.update((json.loads(LOCK.read_text()).get("assets") or {}))
    want = (_LOCKED.get(f"flag_{code}") or {}).get("sha256")
    if want:
        got = hashlib.sha256(p.read_bytes()).hexdigest()
        if got != want:
            raise ValueError(f"flag {code}: sha256 {got[:12]} does not match the locked {want[:12]}")
    _FLAGS[code] = Image.open(p).convert("RGB")
    return _FLAGS[code]


def _px_fit(rings, box, scale=None, mercator=False, align_bottom=False):
    """Project `rings` (lon/lat) into `box`; returns (pixel rings, px per degree of latitude).

    Equirectangular with a cos(lat) correction keeps a country's shape when the
    box is a silhouette's; `scale` lets two countries share one (true_scale), and
    `align_bottom` then stands them on the box's floor so the sizes compare.
    """
    lon0, lat0, lon1, lat1 = GEO.bounds(rings)
    latm = math.radians((lat0 + lat1) / 2)
    w = (lon1 - lon0) * math.cos(latm) if not mercator else (lon1 - lon0)
    h = (lat1 - lat0)
    bw, bh = box[2] - box[0], box[3] - box[1]
    if scale is None:
        scale = min(bw / w, bh / h) if w > 0 and h > 0 else 1.0
    cw, ch = w * scale, h * scale
    x0 = box[0] + (bw - cw) / 2
    y0 = box[3] - ch if align_bottom else box[1] + (bh - ch) / 2
    coslat = math.cos(latm) if not mercator else 1.0
    return [[(x0 + (lon - lon0) * coslat * scale, y0 + (lat1 - lat) * scale) for lon, lat in r]
            for r in rings], scale


def _put_shape(img, px_rings, fill, *, shade=0.30, stroke=None, stroke_w=0,
               shadow=(4, 10, 16, 120), flag_fit="stretch"):
    """Fill pixel rings with a colour or a flag, shaded toward the bottom.

    The mask is drawn at 3x and reduced, so a coastline has no staircase; the
    shade keeps a flat flag from looking like a sticker.
    """
    w, h = img.size
    mk = Image.new("L", (w * 3, h * 3), 0)
    d = ImageDraw.Draw(mk)
    for r in px_rings:
        if len(r) >= 3:
            d.polygon([(x * 3, y * 3) for x, y in r], fill=255)
    mk = mk.resize((w, h), Image.LANCZOS)
    ys = [p[1] for r in px_rings for p in r]
    y0, y1 = min(ys), max(ys)
    if isinstance(fill, tuple) and fill and fill[0] == "flag":
        fl = flag_img(fill[1])
        xs = [p[0] for r in px_rings for p in r]
        x0, x1 = min(xs), max(xs)
        bw, bh = max(1, int(x1 - x0)), max(1, int(y1 - y0))
        if flag_fit == "cover":
            # a flag with a canton (Greece) reads as stripes and a cross only if its
            # proportions survive: cover-fit, centred, instead of stretched to the box
            s = max(bw / fl.width, bh / fl.height)
            fl = fl.resize((max(1, int(fl.width * s)), max(1, int(fl.height * s))), Image.LANCZOS)
            layer = Image.new("RGB", (w, h), (0, 0, 0))
            layer.paste(fl, (int(x0 - (fl.width - bw) / 2), int(y0 - (fl.height - bh) / 2)))
        else:
            # A flag clipped to a silhouette is stretched to the shape's box on
            # purpose: cover-fitting a 2:1 flag into a portrait outline shows only its
            # middle third (Ireland became one white band), and stretching keeps every
            # band in the right order and proportion, which is what recognition needs.
            fl = fl.resize((bw, bh), Image.LANCZOS)
            layer = Image.new("RGB", (w, h), (0, 0, 0))
            layer.paste(fl, (int(x0), int(y0)))
        shade = max(shade, 0.32)
    else:
        layer = Image.new("RGB", (w, h), fill)
    sh = Image.new("L", (w, h), 0)
    dsh = ImageDraw.Draw(sh)
    span = max(1.0, y1 - y0)
    for yy in range(max(0, int(y0)), min(h, int(y1) + 1)):
        dsh.line([(0, yy), (w, yy)], fill=int(255 * shade * max(0.0, (yy - y0) / span) ** 1.6))
    layer = Image.composite(Image.new("RGB", (w, h), (0, 0, 0)), layer, sh)
    if shadow:
        dx, dy, blur, alpha = shadow
        sm = mk.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * alpha / 255))
        img.paste(Image.new("RGB", (w, h), (0, 0, 0)), (dx, dy), sm)
    img.paste(layer, (0, 0), mk)
    if stroke and stroke_w:
        edge = mk.filter(ImageFilter.FIND_EDGES).point(lambda v: 255 if v > 30 else 0)
        edge = edge.filter(ImageFilter.MaxFilter(stroke_w * 2 + 1)).filter(ImageFilter.GaussianBlur(0.7))
        img.paste(Image.new("RGB", (w, h), stroke), (0, 0), edge.point(lambda v: int(v * 0.8)))
    return mk


def fit_block(lines, max_w, max_h, start=140, weight="800", lh=0.95, min_size=88):
    """The biggest size at which every line fits the width and the height budget."""
    probe = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    size = start
    while size > min_size:
        fnt = ImageFont.truetype(str(_fonts.inter(weight)), size)
        widest = max(probe.textlength(l["t"], font=fnt) for l in lines)
        if widest <= max_w and len(lines) * size * lh <= max_h:
            return size, fnt
        size -= 2
    return min_size, ImageFont.truetype(str(_fonts.inter(weight)), min_size)


def type_block(img, lines, box, *, align="left", lh=0.95, start=132, weight="800",
               colors=None, shadow=None):
    """The claim: one block, one size, tight leading, colour by role.

    The size is chosen once for the whole block - a 100 px line next to a 60 px
    one reads as two messages - then every line lands on that grid.  The ground
    behind each line is read before the line goes on it, and a role colour that
    cannot reach 4.5:1 there falls back to the block's ink instead of shipping a
    line nobody can read.
    """
    x0, y0, x1, y1 = box
    size, fnt = fit_block(lines, x1 - x0, y1 - y0, start=start, weight=weight, lh=lh)
    d = ImageDraw.Draw(img)
    colors = colors or {}
    ink = colors.get("ink", WHITE)
    y = y0
    spans = []
    gl = img.convert("L")
    for l in lines:
        col = colors.get(l["c"], l["c"] if isinstance(l["c"], tuple) else ink)
        tw = d.textlength(l["t"], font=fnt)
        x = x0 if align == "left" else (x0 + (x1 - x0 - tw) / 2 if align == "center" else x1 - tw)
        bx0, by0 = int(max(0, x)), int(max(0, y))
        bx1, by1 = int(min(img.size[0], x + max(1, tw))), int(min(img.size[1], y + size * 0.74))
        bg = (gl.crop((bx0, by0, bx1, by1)).resize((1, 1), Image.BOX).getpixel((0, 0)) / 255.0
              if bx1 > bx0 and by1 > by0 else 0.0)
        if contrast(col, (bg * 255,) * 3) < 4.5 and contrast(ink, (bg * 255,) * 3) >= 4.5:
            col = ink
        if shadow:
            dx, dy, blur, alpha = shadow
            sm = Image.new("L", img.size, 0)
            ImageDraw.Draw(sm).text((x + dx, y + dy), l["t"], font=fnt, fill=alpha)
            img.paste(Image.new("RGB", img.size, (0, 0, 0)), (0, 0), sm.filter(ImageFilter.GaussianBlur(blur)))
            d = ImageDraw.Draw(img)
        d.text((x, y), l["t"], font=fnt, fill=col)
        spans.append(dict(text=l["t"], x=round(x), y=round(y), w=round(tw), size=size,
                          color=col, bg=bg))
        y += size * lh
    return size, spans


def read_contrast(spans) -> float:
    """The worst luminance contrast between a line and the ground behind it."""
    if not spans:
        return 21.0
    return round(min(contrast(s["color"], (s["bg"] * 255,) * 3) for s in spans), 2)


def bez(p0, p1, p2, n=40):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1])
            for t in (i / n for i in range(n + 1))]


# --- ① split_vs --------------------------------------------------------------
def layout_split_vs(img, st, plan):
    """Two countries, two flags, one floor: the argument as a diagram.

    `sides` is the order (left, right). With `true_scale` both silhouettes are
    projected at one px-per-degree and stood on the box's floor, so the size
    difference is the argument rather than something a caption has to claim.
    There is no frame, no "TO SCALE" plate and no VS badge: the two shapes and
    the one hairline under them are the whole picture.
    """
    w, h = img.size
    acc = hex_rgb(st.get("accent"), (200, 50, 40))
    tone = ground_of(st)
    sides = st["sides"]
    geo = [GEO.land(s["code"], keep_min=float(s.get("keep_min", 0.30)),
                    hard_min=float(s.get("hard_min", 0.004))) for s in sides]
    stroke = mix(PAPER, WHITE, 0.5) if tone == "paper" else (4, 6, 9)

    if len(sides) == 2 and not st.get("true_scale"):
        # the divider stops above the claim: a hairline through the title is noise
        d = ImageDraw.Draw(img)
        d.rectangle([w / 2 - 1, 0, w / 2 + 1, int(h * 0.63)],
                    fill=mix(INK, PAPER, 0.55) if tone == "paper" else (4, 5, 8))

    if st.get("true_scale") and len(sides) == 2:
        a = st.get("main_box", [420, 84, 1232, 452])
        b = st.get("small_box", [78, 240, 372, 452])
        px_a, s = _px_fit(geo[0], a, align_bottom=True)
        px_b, _ = _px_fit(geo[1], b, scale=s, align_bottom=True)
        _put_shape(img, px_b, ("flag", sides[1]["flag"]), shade=0.18, stroke=stroke, stroke_w=3,
                   flag_fit=sides[1].get("flag_fit", "stretch"))
        _put_shape(img, px_a, ("flag", sides[0]["flag"]), stroke=stroke, stroke_w=2,
                   flag_fit=sides[0].get("flag_fit", "stretch"))
        base_y = max(p[1] for r in px_a for p in r)
        ImageDraw.Draw(img).line([(b[0] - 10, base_y + 14), (a[2] + 10, base_y + 14)],
                                 fill=mix(INK, PAPER, 0.62) if tone == "paper" else mix(NIGHT, WHITE, 0.26),
                                 width=2)
    else:
        boxes = st.get("boxes") or ([[40, 70, 600, 470], [680, 70, 1240, 470]] if len(sides) == 2
                                    else [[250, 90, 1030, 452]])
        for side, g, box in zip(sides, geo, boxes):
            px, _ = _px_fit(g, box)
            _put_shape(img, px, ("flag", side["flag"]), stroke=stroke, stroke_w=2,
                       flag_fit=side.get("flag_fit", "stretch"))

    if st.get("stat"):
        _stat(img, st["stat"], st, acc)

    colors = {"ink": INK if tone == "paper" else WHITE, "accent": acc,
              "grey": mix(INK, PAPER, 0.35) if tone == "paper" else GREY}
    size, spans = type_block(img, title_lines(st, plan),
                             st.get("text_box") or [68, int(h * 0.665), w - 68, h - 40],
                             align=st.get("align", "left"), start=int(st.get("type_size", 132)),
                             colors=colors)
    return size, spans


# --- ② cliff_chart -----------------------------------------------------------
def _holders(node, ctx=None):
    """Every dict in a plan that carries a panel's `series` list, with its scene name.

    A spec has its panels under `scenes[i].params`; a built plan has the same
    panels under `cuts[i].params`, where `scene` names the template.  Walking is
    what lets one spec compose from either - the chart the film draws is the same
    chart in both.
    """
    if isinstance(node, dict):
        if isinstance(node.get("scene"), str):
            ctx = node["scene"]
        ser = node.get("series")
        if isinstance(ser, list) and ser and isinstance(ser[0], dict) and "values" in ser[0]:
            yield ctx, node
        for v in node.values():
            yield from _holders(v, ctx)
    elif isinstance(node, list):
        for v in node:
            yield from _holders(v, ctx)


def series_of(plan, names, match=None, scene=None):
    """The film's own series: the panel that carries these column names.

    A thumbnail may not invent a chart, so it plots the numbers the film itself
    draws (World Bank WDI, in the scene params) - same years, same values.  The
    same column names appear more than once in a film (fertility and over-65 are
    both JPN/KOR), so a spec says which one: `series_scene` names the scene and
    `series_match` a word from the panel's own title/unit.  A spec that leaves it
    ambiguous is an error rather than a guess.
    """
    multi = []
    for ctx, holder in _holders(plan):
        if scene and ctx != scene:
            continue
        if not set(names) <= {x["name"] for x in holder["series"]}:
            continue
        if match and match.upper() not in json.dumps(holder, ensure_ascii=False).upper():
            continue
        multi.append(holder)
    if len(multi) > 1:
        titles = [json.dumps(h.get("title", ""), ensure_ascii=False)[:40] for h in multi]
        raise ValueError(f"cliff_chart: {len(multi)} panels carry {names} ({titles}); "
                         f"name one with `series_match`")
    return multi[0] if multi else None


def layout_cliff_chart(img, st, plan):
    """One falling line and the number it ends on.

    The line is the film's own series for the column the spec names, drawn thick
    on a dark field with the last point marked and nothing else: no grid, no axis
    numbers, no unit caption.  At feed size a chart's furniture is grey paste; the
    plunge and the number are the message.
    """
    w, h = img.size
    acc = hex_rgb(st.get("accent"), (255, 80, 66))
    names = st.get("series") or ["KOR"]
    names = [names] if isinstance(names, str) else list(names)
    holder = series_of(plan, names, st.get("series_match"), st.get("series_scene"))
    if not holder:
        raise ValueError(f"cliff_chart: no timeseries with columns {names} in the plan")
    row = {x["name"]: x for x in holder["series"]}[names[0]]
    vals = [float(v) for v in row["values"]]
    years = list(row.get("years") or [])
    if len(years) != len(vals):
        sy = row.get("years")
        if isinstance(sy, list) and len(sy) == len(vals):
            years = list(sy)
        elif len(years) >= 2:
            lo, hi = years[0], years[-1]
            years = [int(round(lo + (hi - lo) * i / max(1, len(vals) - 1))) for i in range(len(vals))]
        else:
            years = list(range(1, len(vals) + 1))
    if st.get("years"):                          # a window of the same series, not a new one
        lo, hi = st["years"]
        keep = [i for i, y in enumerate(years) if lo <= y <= hi]
        years, vals = [years[i] for i in keep], [vals[i] for i in keep]
    vmax = float(st.get("vmax") or max(vals) * 1.10)
    n = len(vals)
    cx0, cy0, cx1, cy1 = st.get("chart_box", [520, 120, 1200, 430])

    pts = [(cx0 + (cx1 - cx0) * i / max(1, n - 1), cy1 - (cy1 - cy0) * (v / vmax))
           for i, v in enumerate(vals)]
    d = ImageDraw.Draw(img)
    width = int(st.get("width", 15))
    # a soft accent bloom under the line, so the fall carries at feed size
    glow = Image.new("L", img.size, 0)
    ImageDraw.Draw(glow).line(pts, fill=110, width=width * 2, joint="curve")
    img.paste(Image.new("RGB", img.size, acc), (0, 0), glow.filter(ImageFilter.GaussianBlur(width * 1.1)))
    d = ImageDraw.Draw(img)
    d.line(pts, fill=acc, width=width, joint="curve")
    x, y = pts[-1]
    d.ellipse([x - width - 4, y - width - 4, x + width + 4, y + width + 4], fill=acc)

    end = str(st.get("end_value") or f"{vals[-1]:.2f}".rstrip("0").rstrip("."))
    vx, vy = st.get("value_xy", [58, 118])
    d.text((vx, vy), end, font=ImageFont.truetype(str(_fonts.inter("800")), int(st.get("value_size", 200))),
           fill=acc)
    return _title(img, st, plan)


# --- ③ hero_icon -------------------------------------------------------------
def _tower(img, box, body, lip, throat=0.70, c=0.426):
    """A cooling tower, to the measured shell of a real one.

    Cardinal Unit Three (Ohio): 423 ft tall, 302 ft across the base, 160 ft at the
    waist, 180 ft at the lip.  That is a hyperbola r(t) = r_throat * sqrt(1 +
    ((t - throat)/c)^2) with the throat at 0.70 of the height, and it is what makes
    the shape read as a power station rather than a vase.
    """
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    cx = (x0 + x1) / 2
    base = 0.50 * w
    r_throat = base / math.sqrt(1 + (throat / c) ** 2)
    left, right = [], []
    steps = 90
    for k in range(steps + 1):
        t = k / steps
        hw = r_throat * math.sqrt(1 + ((t - throat) / c) ** 2)
        yy = y1 - t * h
        left.append((cx - hw, yy))
        right.append((cx + hw, yy))
    pts = left + right[::-1]
    mk = Image.new("L", img.size, 0)
    ImageDraw.Draw(mk).polygon(pts, fill=255)
    layer = Image.new("RGB", img.size, (0, 0, 0))
    dl = ImageDraw.Draw(layer)
    for xx in range(int(cx - base), int(cx + base) + 1):
        f = (xx - (cx - base)) / max(1, 2 * base)
        dl.line([(xx, y0), (xx, y1)],
                fill=mix(mix(body, (0, 0, 0), 0.42), mix(body, (255, 255, 255), 0.22), f ** 1.25))
    img.paste(layer, (0, 0), mk)
    lip_hw = r_throat * math.sqrt(1 + ((1 - throat) / c) ** 2)
    ImageDraw.Draw(img).ellipse([cx - lip_hw * 1.03, y0 - h * 0.012, cx + lip_hw * 1.03, y0 + h * 0.016],
                                fill=lip)
    # the lit edge on the side the light comes from: two hard edges, no bevel
    rim = mk.filter(ImageFilter.FIND_EDGES).point(lambda v: 255 if v > 40 else 0)
    W, H = img.size
    grad = Image.new("L", (W, 1), 0)
    for xx in range(W):
        grad.putpixel((xx, 0), max(0, int(255 * (1 - xx / max(1, cx)))))
    rim = ImageChops.multiply(rim, grad.resize((W, H)))
    img.paste(Image.new("RGB", img.size, mix(body, WHITE, 0.55)), (0, 0),
              rim.filter(ImageFilter.GaussianBlur(1.2)).point(lambda v: int(v * 0.55)))
    return mk


def _drop(d, cx, base, r, fill=None, edge=None, edge_w=4, shade_to=(0, 0, 0)):
    """An oil drop: tip, shoulder bezier, round belly - the shape that reads 'oil'.

    Right shoulder, belly arc and left shoulder are one closed path: the left side
    is appended shoulder-to-tip, so the outline closes at the tip once.
    """
    tip = (cx, base - 2.62 * r)
    right = bez(tip, (cx + 0.40 * r, base - 1.46 * r), (cx + r, base - 0.94 * r), 30)
    arc_r = [(cx + r * math.cos(math.radians(a)), base - 0.94 * r + r * math.sin(math.radians(a)))
             for a in range(0, 181, 5)]
    left = bez((cx - r, base - 0.94 * r), (cx - 0.40 * r, base - 1.46 * r), tip, 30)
    pts = right + arc_r + left
    if fill:
        d.polygon(pts, fill=fill)
    if edge:
        d.line(pts + [pts[0]], fill=edge, width=edge_w, joint="curve")
    return pts


def layout_hero_icon(img, st, plan):
    """One object a side, the whole frame: the object is the sentence.

    Two grounds, two subjects and the claim.  The depth comes from the drawing
    (a near and a far tower, a horizon glow behind each subject, the plume, a
    ground shadow), not from small type: no "NUCLEAR"/"WIND", no "· FUND" caption.
    """
    w, h = img.size
    acc = hex_rgb(st.get("accent"), (255, 197, 61))
    acc2 = hex_rgb(st.get("accent2"), (168, 216, 240))
    hero = st.get("hero", "reactor_vs_turbine")
    split = int(w * st.get("split", 0.5))
    base = int(h * st.get("baseline", 0.65))
    d = ImageDraw.Draw(img)

    lt, lb = hex_rgb(st.get("left_top"), (44, 30, 16)), hex_rgb(st.get("left_bot"), (10, 8, 6))
    rt, rb = hex_rgb(st.get("right_top"), (20, 38, 52)), hex_rgb(st.get("right_bot"), (4, 8, 13))
    for y in range(h):
        d.line([(0, y), (split, y)], fill=mix(lt, lb, (y / h) ** 0.85))
        d.line([(split + 8, y), (w, y)], fill=mix(rt, rb, (y / h) ** 0.85))
    d.rectangle([split, 0, split + 8, h], fill=(5, 6, 8))

    def glow(cx, cy, r, col, a=100):
        g = Image.new("L", (w, h), 0)
        ImageDraw.Draw(g).ellipse([cx - r, cy - r * 0.8, cx + r, cy + r * 0.8], fill=a)
        img.paste(Image.new("RGB", (w, h), col), (0, 0), g.filter(ImageFilter.GaussianBlur(r * 0.5)))

    def floor(cx, r, alpha=150):
        g = Image.new("L", (w, h), 0)
        ImageDraw.Draw(g).ellipse([cx - r, base - r * 0.11, cx + r, base + r * 0.13], fill=alpha)
        img.paste(Image.new("RGB", (w, h), (0, 0, 0)), (0, 0), g.filter(ImageFilter.GaussianBlur(r * 0.18)))

    lcx = split * 0.5
    rcx = split + 8 + (w - split) * 0.5

    if hero == "reactor_vs_turbine":
        glow(lcx, base - 220, 300, (255, 150, 40), 130)
        glow(rcx, base - 240, 300, (110, 180, 235), 110)
        floor(lcx, 220)
        floor(rcx, 190, 130)
        # the plume first, and only inside its own panel: warm steam leaning with
        # the wind, never a grey smudge across the divider
        pl = Image.new("L", (split, h), 0)
        tb = (lcx - 138, base - 360, lcx + 138, base)
        for dx, dy, rr, a in [(0, 4, 50, 120), (26, -40, 56, 96), (58, -92, 62, 62)]:
            ImageDraw.Draw(pl).ellipse([lcx - rr + dx, tb[1] - rr * 0.55 + dy,
                                        lcx + rr + dx, tb[1] + rr * 0.55 + dy], fill=a)
        img.paste(Image.new("RGB", (split, h), (244, 236, 222)), (0, 0),
                  pl.filter(ImageFilter.GaussianBlur(28)))
        # two shells, the far one smaller and darker: a plant, not a single object
        _tower(img, (lcx - 306, base - 250, lcx - 106, base - 4), (120, 106, 86), (128, 114, 94))
        _tower(img, tb, (222, 214, 199), (243, 238, 229))
        d = ImageDraw.Draw(img)
        _turbine(d, rcx + 6, base, 318, 20, (238, 243, 250))
        d.line([(split + 8, base), (w, base)], fill=mix(rt, (255, 255, 255), 0.26), width=2)
        d.line([(0, base), (split, base)], fill=mix(lt, (255, 255, 255), 0.26), width=2)

    elif hero == "oil_split":
        glow(lcx, base - 210, 250, (236, 178, 40), 95)
        glow(rcx, base - 210, 230, (110, 96, 78), 80)
        floor(lcx, 150)
        r = 136
        _drop(d, lcx, base, r, fill=(236, 186, 46), edge=(255, 222, 130), edge_w=4)
        _drop(d, rcx, base, r, fill=None, edge=(170, 158, 138), edge_w=6)
        for side, key, col, inside in (("l", "stat_left", acc, mix((60, 40, 6), (0, 0, 0), 0.35)),
                                       ("r", "stat_right", acc2, (206, 198, 184))):
            v = st.get(key)
            if not v:
                continue
            f = ImageFont.truetype(str(_fonts.inter("800")), int(st.get("stat_size", 96)))
            cx = lcx if side == "l" else rcx
            tw = d.textlength(v, font=f)
            d.text((cx - tw / 2, base - r * 1.02), v, font=f, fill=inside)

    if st.get("stat") and hero != "oil_split":
        _stat(img, st["stat"], st, acc)

    return _title(img, st, plan)


def _turbine(d, cx, base, L, thick, col):
    """A three-blade turbine: a tapered mast, a nacelle, blades as tapered polygons."""
    mast = thick * 1.15
    d.polygon([(cx - mast, base), (cx + mast, base), (cx + mast * 0.46, base - L * 1.02),
               (cx - mast * 0.46, base - L * 1.02)], fill=mix(col, (0, 0, 0), 0.12))
    hub = (cx, base - L * 1.06)
    d.rounded_rectangle([hub[0] - thick * 2.4, hub[1] - thick * 1.3,
                         hub[0] + thick * 2.4, hub[1] + thick * 1.3],
                        radius=thick, fill=mix(col, (0, 0, 0), 0.06))
    for ang in (18, 138, 258):
        a = math.radians(ang - 90)
        tx, ty = hub[0] + math.cos(a) * L, hub[1] + math.sin(a) * L
        nx, ny = -math.sin(a) * thick, math.cos(a) * thick
        mx, my = hub[0] + math.cos(a) * L * 0.40, hub[1] + math.sin(a) * L * 0.40
        d.polygon([(hub[0] + nx, hub[1] + ny), (mx - nx * 0.18, my - ny * 0.18), (tx, ty),
                   (mx + nx * 0.18, my + ny * 0.18), (hub[0] - nx, hub[1] - ny)],
                  fill=col)
    d.ellipse([hub[0] - thick * 1.9, hub[1] - thick * 1.9, hub[0] + thick * 1.9, hub[1] + thick * 1.9],
              fill=mix(col, (255, 255, 255), 0.30))


def _stat(img, s, st, acc):
    """One big number, and nothing under it: the colour is read off what is behind it."""
    size = int(s.get("size", 132))
    f = ImageFont.truetype(str(_fonts.inter("800")), size)
    d = ImageDraw.Draw(img)
    x, y = s.get("xy", [img.size[0] - 64, 40])
    tw = d.textlength(s["big"], font=f)
    box = (int(max(0, x - tw)), int(max(0, y)), int(min(img.size[0], x)), int(min(img.size[1], y + size * 0.76)))
    bg = (0, 0, 0)
    if box[2] > box[0] and box[3] > box[1]:
        gl = img.convert("L").crop(box).resize((1, 1), Image.BOX).getpixel((0, 0)) / 255.0
        bg = (gl * 255,) * 3
    col = hex_rgb(s.get("col"), acc)
    for c in (col, WHITE, INK):
        if contrast(c, bg) >= 4.5:
            col = c
            break
    if contrast(col, bg) < 4.5:                    # last resort on a busy patch: hold it up
        sm = Image.new("L", img.size, 0)
        ImageDraw.Draw(sm).text((x - tw + 3, y + 4), s["big"], font=f, fill=170)
        img.paste(Image.new("RGB", img.size, (0, 0, 0)), (0, 0), sm.filter(ImageFilter.GaussianBlur(14)))
    ImageDraw.Draw(img).text((x - tw, y), s["big"], font=f, fill=col)


# --- ④ map_spotlight ---------------------------------------------------------
def _map_panel(img, box, window, codes, land_fill, sea, *, other=None, route=None,
               route_col=(120, 232, 255), markers=None, rounded=0, coast=None):
    """One coast window: sea, land, and the one light line that is the subject.

    The window is widened (never stretched) to the panel's aspect: a Mercator map
    whose coastlines are squashed to fit a box is a wrong map, not a style.
    """
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    lon0, lat0, lon1, lat1 = window
    m0, m1 = GEO._merc(lat0), GEO._merc(lat1)
    wdeg, hdeg = lon1 - lon0, math.degrees(m1 - m0)
    target = (x1 - x0) / max(1, (y1 - y0))
    if wdeg / hdeg > target:                     # too wide: grow the latitude span
        extra = (wdeg / target - hdeg) / 2
        lat0, lat1 = lat0 - extra, lat1 + extra
    else:                                        # too tall: grow the longitude span
        extra = (hdeg * target - wdeg) / 2
        lon0, lon1 = lon0 - extra, lon1 + extra
    panel = Image.new("RGB", (x1 - x0, y1 - y0), sea)
    dp = ImageDraw.Draw(panel)
    fr = GEO.Frame(lon0, lon1, lat0, lat1, (0, 0, x1 - x0, y1 - y0), True)
    clip = Image.new("L", panel.size, 255)
    if rounded:
        clip = Image.new("L", panel.size, 0)
        ImageDraw.Draw(clip).rounded_rectangle([0, 0, panel.size[0] - 1, panel.size[1] - 1],
                                               radius=rounded, fill=255)
    for code, fill in list(other or []) + [(c, land_fill) for c in codes]:
        for ring in GEO.land(code):
            pts = fr.ring(ring)
            if len(pts) >= 3:
                dp.polygon(pts, fill=fill)
                dp.line(pts + [pts[0]], fill=mix(fill, (0, 0, 0), 0.40) if coast is None else coast, width=2)
    if route:
        pts = [fr.xy(lon, lat) for lon, lat in route]
        glow = Image.new("RGB", panel.size, (0, 0, 0))
        ImageDraw.Draw(glow).line(pts, fill=route_col, width=26, joint="curve")
        panel = ImageChops.add(panel, glow.filter(ImageFilter.GaussianBlur(13)))
        dp = ImageDraw.Draw(panel)
        dp.line(pts, fill=mix(route_col, WHITE, 0.85), width=10, joint="curve")
        for p in (pts[0], pts[-1]):
            dp.ellipse([p[0] - 9, p[1] - 9, p[0] + 9, p[1] + 9], fill=WHITE)
    for mk in markers or []:
        mx, my = fr.xy(mk["lon"], mk["lat"])
        r = mk.get("r", 9)
        col = hex_rgb(mk.get("col"), (255, 92, 76))
        if mk.get("ring"):
            glow = Image.new("RGB", panel.size, (0, 0, 0))
            ImageDraw.Draw(glow).ellipse([mx - r * 4, my - r * 4, mx + r * 4, my + r * 4],
                                         fill=tuple(int(c * 0.5) for c in col))
            panel = ImageChops.add(panel, glow.filter(ImageFilter.GaussianBlur(r * 1.3)))
            dp = ImageDraw.Draw(panel)
            for k in range(2):
                rr = r + 9 + k * 12
                dp.ellipse([mx - rr, my - rr, mx + rr, my + rr], outline=col, width=3)
        dp.ellipse([mx - r, my - r, mx + r, my + r], fill=col, outline=WHITE, width=3)
    img.paste(panel, (x0, y0), clip)
    ImageDraw.Draw(img).rectangle([x0, y0, x1 - 1, y1 - 1], outline=mix(sea, WHITE, 0.18), width=1)
    return fr, (x0, y0)


def layout_map_spotlight(img, st, plan):
    """The place is the subject: a coast window, and the canal or the border as light."""
    w, h = img.size
    acc = hex_rgb(st.get("accent"), (120, 232, 255))
    sea = hex_rgb(st.get("sea"), (9, 27, 34))
    land = hex_rgb(st.get("land"), (208, 192, 163))
    other = [(c, hex_rgb(v)) for c, v in (st.get("other_land") or {}).items()]
    panels = st["panels"]

    if len(panels) == 1:
        p = panels[0]
        _map_panel(img, st.get("map_box", [0, 0, w, int(h * 0.655)]), p["window"],
                   p.get("codes", []), hex_rgb(p.get("land"), land), sea,
                   other=[(c, hex_rgb(v)) for c, v in (p.get("other_land") or {}).items()] or other,
                   route=p.get("route"), route_col=hex_rgb(p.get("route_col"), acc),
                   markers=p.get("markers"), rounded=0)
    else:
        boxes = st.get("boxes") or [[40, 44, 624, 442], [656, 44, 1240, 442]]
        for p, box in zip(panels, boxes):
            _map_panel(img, box, p["window"], p.get("codes", []), hex_rgb(p.get("land"), land), sea,
                       other=[(c, hex_rgb(v)) for c, v in (p.get("other_land") or {}).items()],
                       route=p.get("route"), route_col=hex_rgb(p.get("route_col"), acc),
                       markers=p.get("markers"), rounded=6)

    if st.get("stat"):
        _stat(img, st["stat"], st, acc)

    if st.get("scrim", True):
        sc = Image.new("L", (w, h), 0)
        ImageDraw.Draw(sc).rectangle([0, int(h * 0.60), w, h], fill=st.get("scrim_alpha", 190))
        img.paste(Image.new("RGB", (w, h), (3, 5, 7)), (0, 0), sc.filter(ImageFilter.GaussianBlur(40)))

    return _title(img, st, plan)


# --- the claim, once, on every composition ----------------------------------
def _title(img, st, plan):
    colors = {"ink": WHITE, "accent": hex_rgb(st.get("accent"), (255, 197, 61)), "grey": GREY}
    if ground_of(st) == "paper":
        colors = {"ink": INK, "accent": hex_rgb(st.get("accent"), (200, 50, 40)),
                  "grey": mix(INK, PAPER, 0.35)}
    h = img.size[1]
    return type_block(img, title_lines(st, plan),
                      st.get("text_box") or [68, int(h * 0.665), img.size[0] - 68, h - 38],
                      align=st.get("align", "left"), start=int(st.get("type_size", 132)),
                      colors=colors, shadow=st.get("text_shadow", (2, 3, 12, 150)))


LAYOUTS = {"split_vs": layout_split_vs, "cliff_chart": layout_cliff_chart,
           "hero_icon": layout_hero_icon, "map_spotlight": layout_map_spotlight}


# --- still from the film (the fallback every existing spec still gets) --------
def pick_time(plan: dict) -> float:
    """The frame where the opening cut's type is all up and the plate still moves."""
    cuts = plan.get("cuts") or []
    first = cuts[0] if cuts else None
    if not first:
        return 1.6
    t0, dur = float(first["t0"]), float(first["dur"])
    return round(min(t0 + max(1.35, dur * 0.55), t0 + dur - 0.10), 3)


def grab(mp4: Path, t: float, out: Path) -> Path:
    """One frame from the delivered film, scaled to 1280x720 (the film is 16:9)."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    enc = (["-q:v", "2"] if out.suffix.lower() in (".jpg", ".jpeg") else ["-compression_level", "6"])
    subprocess.run([ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{t:.3f}",
                    "-i", str(mp4), "-frames:v", "1", "-vf", f"scale={TW}:{TH}:flags=lanczos",
                    *enc, str(out)], check=True)
    if not out.is_file() or out.stat().st_size == 0:
        raise RuntimeError(f"no frame at {t:.3f}s in {mp4.name} (ffmpeg wrote nothing)")
    return out


def _layouts(words):
    yield [" ".join(words)]
    for cut in range(1, len(words)):
        yield [" ".join(words[:cut]), " ".join(words[cut:])]


def fit_lines(probe, words, font_, size, avail):
    best = None
    for lines in _layouts(words):
        longest = max(probe.textlength(l, font=font_) for l in lines)
        fit = size if longest <= avail else int(size * avail / longest)
        at_sentence = len(lines) == 1 or lines[0].rstrip()[-1] in ".?!"
        score = (fit, -len(lines), at_sentence)
        if best is None or score > best[0]:
            best = (score, lines, fit)
    return best[1], best[2]


def draw_hook(img, hook: str, *, size: int = 104) -> None:
    """The hook over a full-width bottom band (the still taken from the film)."""
    if not hook:
        return
    from engine import fonts
    w, h = img.size
    font_ = fonts.load(size, "800")
    probe = ImageDraw.Draw(img)
    lines, size = fit_lines(probe, hook.split(), font_, size, w - 2 * 76)
    font_ = fonts.load(size, "800")
    band_h = int(h * 0.54)
    scrim = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(scrim)
    for i in range(band_h):
        y = h - band_h + i
        frac = i / max(1, band_h - 1)
        d.line([(0, y), (w, y)], fill=int(255 * min(1.0, max(0.0, (frac - 0.10) / 0.34))))
    scrim = scrim.filter(ImageFilter.GaussianBlur(8))
    img.paste(Image.new("RGB", (w, h), (3, 6, 10)), (0, 0), scrim)
    d = ImageDraw.Draw(img)
    line_h = int(size * 1.06)
    y = h - 54 - line_h * len(lines)
    for i, line in enumerate(lines):
        col = (248, 192, 0) if i == len(lines) - 1 else (244, 247, 252)
        d.text((78 + 4, y + 4), line, font=font_, fill=(0, 0, 0))
        d.text((78, y), line, font=font_, fill=col)
        y += line_h


# --- compose -----------------------------------------------------------------
def save(img, out: Path) -> Path:
    """Write `img` to `out` in the format its suffix names; PNG over 2 MB becomes a JPEG."""
    p = Path(out)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.suffix.lower() in (".jpg", ".jpeg"):
        img.save(p, quality=JPEG_QUALITY)
    else:
        img.save(p)
        if p.stat().st_size > MAX_BYTES:
            small = p.with_suffix(".jpg")
            img.save(small, quality=JPEG_QUALITY)
            p.unlink(missing_ok=True)
            p = small
    return p


def compose(plan: dict, out: Path, st: dict | None = None) -> dict:
    """The designed 1280x720 still for a spec with `thumbnail_style`."""
    st = st or style_of(plan)
    if Image is None:
        raise RuntimeError("Pillow is needed to compose a thumbnail")
    img = ground((TW, TH), ground_of(st))
    size, spans = LAYOUTS[st["layout"]](img, st, plan)
    p = save(img, out)
    return dict(path=str(p), layout=st["layout"], size=[TW, TH], hook=hook_of(plan) or None,
                title=[s["text"] for s in spans], title_px=size,
                text_contrast=read_contrast(spans), kb=round(p.stat().st_size / 1000, 1))


def build_for_run(mp4: Path | None, plan: dict, out: Path) -> dict:
    """The 1280x720 still at `<out>`.

    With a `thumbnail_style` the still is composed from the spec (the film is not
    needed); without one it is a frame of the opening cut, as the channel shipped
    it before, so an old spec keeps working.
    """
    st = style_of(plan)
    if st:
        return compose(plan, out, st)
    t = pick_time(plan)
    p = grab(mp4, t, out)
    hook = hook_of(plan)
    img = Image.open(p).convert("RGB")
    if img.size != (TW, TH):
        img = img.resize((TW, TH), Image.LANCZOS)
    if hook:
        draw_hook(img, hook)
    p = save(img, p)
    return dict(path=str(p), at=t, size=[TW, TH], hook=hook or None,
                kb=round(p.stat().st_size / 1000, 1))


# --- the week as a feed ------------------------------------------------------
def build_sheet(entries, out: Path, *, size=320, cols=4, bg=(15, 15, 15), title_size=13):
    """Every still at feed size: two tiles that look alike are two videos competing."""
    tile_w, tile_h = size, int(round(size * 9 / 16))
    gap, label_h, margin = 22, 34, 26
    rows = (len(entries) + cols - 1) // cols
    W = margin * 2 + cols * tile_w + (cols - 1) * gap
    H = margin * 2 + rows * (tile_h + label_h) + (rows - 1) * gap
    sheet = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(sheet)
    f = ImageFont.truetype(str(_fonts.inter("500")), title_size)
    for i, (p, title) in enumerate(entries):
        cx = margin + (i % cols) * (tile_w + gap)
        cy = margin + (i // cols) * (tile_h + label_h + gap)
        sheet.paste(Image.open(p).convert("RGB").resize((tile_w, tile_h), Image.LANCZOS), (cx, cy))
        d.text((cx, cy + tile_h + 9), f"{i + 1:02d}  {title[:44]}", font=f, fill=(208, 212, 218))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mp4")
    ap.add_argument("--plan")
    ap.add_argument("--out")
    ap.add_argument("--sheet", help="write a feed contact sheet")
    ap.add_argument("--plans", help="directory of episode specs (with --out-dir)")
    ap.add_argument("--out-dir", help="where the composed stills are written")
    ap.add_argument("--size", type=int, default=320)
    ap.add_argument("--cols", type=int, default=4)
    a = ap.parse_args(argv)

    if a.sheet and a.plans:
        entries = []
        outd = Path(a.out_dir or "ci_out/thumbs")
        for spec in sorted(Path(a.plans).glob("*.json")):
            plan = json.loads(spec.read_text())
            if not style_of(plan):
                continue
            dst = outd / f"{plan.get('id', spec.stem)}.thumbnail.png"
            r = compose(plan, dst)
            entries.append((r["path"], plan.get("title", spec.stem)))
            print(f"  {spec.name}: {r['layout']}  title={r['title_px']}px  "
                  f"contrast={r['text_contrast']}  {r['kb']} KB")
        p = build_sheet(entries, Path(a.sheet), size=a.size, cols=a.cols)
        print(f"sheet {p}  {p.stat().st_size / 1000:.0f} KB")
        return 0

    if not (a.mp4 and a.plan and a.out):
        ap.error("--mp4/--plan/--out, or --sheet with --plans")
    plan = json.loads(Path(a.plan).read_text())
    print(json.dumps(build_for_run(Path(a.mp4), plan, Path(a.out)), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
