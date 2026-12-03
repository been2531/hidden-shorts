#!/usr/bin/env python3
"""thumbnail - the 1280x720 still, drawn from the spec's numbers and its title.

Seven episodes shipped with one thumbnail: a frame of the film's opening cut with
a hook in a band.  In a feed they read as the same video.  The first fix drew
country silhouettes, flags and maps into them - accurate, and far too much: at
320x180 nobody reads a coastline, and every extra label is one more thing that has
to be re-checked when a spec changes.

This is the other end of that.  A still is a post, not a poster:

    one number or one shape          the whole upper field, oversized
    one title, two lines at most     the claim, set big, bottom left
    one accent, one ground           everything else is empty

There is no picture of a country, no flag, no map, no badge, no logo, no caption
and no axis.  Nothing here is downloaded, projected or hashed: a spec carries its
own numbers and the engine draws them, so a new episode needs no asset at all.

    thumbnail_style: {"layout": ..., "ground": "paper"|"dark", "accent": "#..",
                      "title": ["SAME OIL.", "ONE GOT RICH."], ...}

    bars    two rows off one edge, the value at the row's head      (70% / 0%)
    number  one numeral, as large as the frame allows              (4.6x)
    pair    two values on one baseline, the sizes doing the work   ($4K / $2T)
    areas   one square beside its own 1/22nd                      (22x smaller)
    line    the film's own series, one line, its last value        (0.75)
    canal   a stepped profile beside a flat one                    (locks / sea level)

The rules are the ones a 320x180 feed enforces, and they are measured, not
argued: the title never drops below 88 px on 1280 (22 px in the feed), the text
contrast under the type is read off the pixels behind it, and the ink on the
frame is returned with the result so a still that crept back toward clutter is a
number in the log.

A spec with no `thumbnail_style` still gets the frame of the film it always got:

    python -m engine.thumbnail --mp4 ci_out/<id>.mp4 --plan build/<id>/plan.json \\
        --out ci_out/<id>.thumbnail.png

    python -m engine.thumbnail --plans episodes --out-dir ci_out/thumbs \\
        --sheet downloads/week.png --size 320      # the week as a phone feed
"""
from __future__ import annotations

import argparse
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

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
except Exception:                               # pragma: no cover - the CI image has it
    Image = None

TW, TH = 1280, 720
M = 88                          # the one margin: nothing sits closer to an edge
TITLE_FLOOR = 656               # every title baseline lands on this line
TITLE_MAX = 1104                # the title's column: TW - 2M
TITLE_MIN = 88                  # below this a line is 22 px in a 320 px feed
MAX_BYTES = 2 * 1000 * 1000     # YouTube's hard limit for a custom thumbnail
JPEG_QUALITY = 92
STYLES = ("bars", "number", "pair", "areas", "line", "canal")

# --- palette -----------------------------------------------------------------
# Anthropic's paper and ink, Linear's near-black and indigo, one terracotta that
# both of them would use.  A still takes a ground and one accent from here; that
# the seven of them differ is the spec's job, not this file's.
PALETTE = {
    "paper": (250, 249, 245),       # #FAF9F5
    "charcoal": (20, 20, 19),       # #141413
    "terracotta": (217, 119, 87),   # #D97757
    "obsidian": (10, 11, 13),       # #0A0B0D
    "indigo": (94, 106, 210),       # #5E6AD2
    "amber": (245, 197, 66),        # #F5C542
    "sage": (31, 122, 90),          # #1F7A5A
}


def hex_rgb(s, default=None):
    """'#D97757' or [217,119,87] -> (r,g,b); a spec may carry either."""
    if isinstance(s, (list, tuple)) and len(s) == 3:
        return tuple(int(v) for v in s)
    if isinstance(s, str) and s.startswith("#") and len(s) == 7:
        return tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))
    if isinstance(s, str) and s in PALETTE:
        return PALETTE[s]
    return default or PALETTE["terracotta"]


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
    """The 2-4 word hook the spec carries, for the film-frame fallback."""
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


def title_lines(st: dict, plan: dict) -> list[str]:
    """The claim: the spec's own breaks, else its hook cut at the sentences."""
    raw = st.get("title")
    if not raw:
        raw = [p.strip() for p in re.split(r"(?<=[.?!])\s+", hook_of(plan)) if p.strip()]
    return [str(t).strip().upper() for t in raw if str(t).strip()]


def ground_of(st: dict):
    """The field: warm paper or near-black. Two grounds, so seven stills stay one channel."""
    g = st.get("ground", "paper")
    if g == "paper":
        return PALETTE["paper"]
    if g == "dark":
        return PALETTE["obsidian"]
    return hex_rgb(g, PALETTE["paper"])


def ink_of(ground) -> tuple:
    """Type on paper is charcoal; type on a dark field is the paper itself."""
    return PALETTE["charcoal"] if _lum(ground) > 0.4 else PALETTE["paper"]


# --- type --------------------------------------------------------------------
_FONTS: dict = {}


def font(size: int, weight: str = "800"):
    key = (size, weight)
    if key not in _FONTS:
        _FONTS[key] = ImageFont.truetype(str(_fonts.inter(weight)), size)
    return _FONTS[key]


def fit_title(lines: list[str], max_w: int = TITLE_MAX, max_h: int = 236,
              start: int = 132, min_size: int = TITLE_MIN, lh: float = 0.99) -> int:
    """The largest size at which every line fits the column and the block fits the height."""
    probe = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    size = start
    while size > min_size:
        f = font(size)
        widest = max(probe.textlength(l, font=f) for l in lines)
        if widest <= max_w and len(lines) * size * lh <= max_h:
            return size
        size -= 2
    return min_size


def set_title(img, st: dict, plan: dict, ground, ink, acc):
    """The one block of type: bottom-left, one size, one accent line, nothing else.

    An accent is only used where it clears 4.5:1 against the ground actually
    behind it, and if the raw accent does not, one step of the same hue lifted
    toward the type colour is tried before giving up.  Amber on paper clears
    neither, so on that still the accent stays in the bar and the claim is
    charcoal: the colour is not worth a line nobody can read, and the fallback is
    measured rather than picked per episode.
    """
    lines = title_lines(st, plan)
    if not lines:
        return 0, []
    size = fit_title(lines, start=int(st.get("title_size", 132)))
    f = font(size)
    accent_at = int(st.get("accent_line", len(lines) - 1))
    d = ImageDraw.Draw(img)
    spans = []
    top = TITLE_FLOOR - len(lines) * size * 0.99
    for i, line in enumerate(lines):
        baseline = top + (i + 1) * size * 0.99 - size * 0.10
        x = M
        tw = d.textlength(line, font=f)
        # the ground under the line, read before the line goes on it
        box = (int(x), int(max(0, baseline - size * 0.76)),
               int(min(TW, x + max(1, tw))), int(min(TH, baseline)))
        if box[2] > box[0] and box[3] > box[1]:
            gl = img.convert("L").crop(box).resize((1, 1), Image.BOX).getpixel((0, 0)) / 255.0
            bg = (gl * 255,) * 3
        else:
            bg = ground
        col = ink
        if i == accent_at:
            for c in (acc, mix(acc, ink, 0.30)):
                if contrast(c, bg) >= 4.5:
                    col = c
                    break
        d.text((x, baseline), line, font=f, fill=col, anchor="ls")
        spans.append(dict(text=line, x=int(x), y=int(baseline - size * 0.76), w=int(tw),
                          baseline=int(baseline), size=size, color=col, bg=bg))
    return size, spans


def text_contrast(spans) -> float:
    """The worst luminance contrast between a line and the ground behind it."""
    if not spans:
        return 21.0
    return round(min(contrast(s["color"], s["bg"]) for s in spans), 2)


def ink_coverage(img, ground) -> float:
    """Share of the frame that is not ground: the number that says 'clutter' when it climbs."""
    small = img.convert("RGB").resize((160, 90), Image.BOX)
    counts = small.getcolors(maxcolors=160 * 90) or []
    off = sum(n for n, col in counts if max(abs(col[i] - ground[i]) for i in range(3)) > 10)
    return round(off / (160 * 90), 3)


# --- ① bars ------------------------------------------------------------------
def layout_bars(img, st, plan, ground, ink, acc):
    """Two horizontal bars off one edge, the empty one left empty.

    A wide frame stacks bars horizontally; vertical ones had to shrink to leave
    room for their own numbers above them, and a 0 bar has no top to put a number
    on.  So the value is the row's head and the length is the claim.
    """
    vals = st["bars"]
    n = len(vals)
    vmax = float(st.get("vmax") or max(float(b["v"]) for b in vals) or 1.0)
    bh = int(st.get("bar_h", 68))
    gap = int(st.get("bar_gap", 56))
    head = int(st.get("head_w", 250))          # the column the numbers hold
    block = n * bh + (n - 1) * gap              # the rows sit centred in the upper field
    top = int(st.get("top") or (100 + 410 - block) // 2)
    xb = M + head
    xw = TW - M - xb
    winner = int(st.get("accent_bar", 0))
    d = ImageDraw.Draw(img)
    for i, b in enumerate(vals):
        y = top + i * (bh + gap)
        f = font(int(st.get("value_size", 92)))
        d.text((M, y + bh * 0.80), b["label"], font=f, fill=ink, anchor="ls")
        frac = float(b["v"]) / vmax
        if b["v"]:
            d.rectangle([xb, y, xb + max(6, int(xw * frac)), y + bh],
                        fill=acc if i == winner else mix(ink, ground, 0.16))
        # a zero draws nothing: the empty row is the point
    return dict(values=[b["label"] for b in vals])


# --- ② number ----------------------------------------------------------------
def layout_number(img, st, plan, ground, ink, acc):
    """One numeral, as big as the frame allows, and nothing under it."""
    s = str(st["value"])
    size = int(st.get("value_size", 340))
    d = ImageDraw.Draw(img)
    while size > 120 and d.textlength(s, font=font(size)) > TW - 2 * M:
        size -= 8
    baseline = int(st.get("baseline", 380))
    d.text((TW - M, baseline), s, font=font(size), fill=acc, anchor="rs")
    return dict(value=s)


# --- ③ pair ------------------------------------------------------------------
def layout_pair(img, st, plan, ground, ink, acc):
    """Two values on one baseline: the small one and the big one, and the gap between them."""
    big, small = str(st["big"]), str(st["small"])
    d = ImageDraw.Draw(img)
    size = int(st.get("value_size", 300))
    while size > 96 and d.textlength(big, font=font(size)) > TW - 2 * M:
        size -= 8
    small_size = max(int(size * 0.30), 72)
    baseline = int(st.get("baseline", 348))
    d.text((TW - M, baseline), big, font=font(size), fill=acc, anchor="rs")
    d.text((M, baseline), small, font=font(small_size), fill=ink, anchor="ls")
    return dict(big=big, small=small)


# --- ④ areas -----------------------------------------------------------------
def layout_areas(img, st, plan, ground, ink, acc):
    """One square and its 1/22nd, sharing a floor: the ratio is the area, not a caption."""
    ratio = float(st.get("ratio", 22))
    base_y = int(st.get("baseline", 376))
    big = int(st.get("size", 280))
    small = max(14, int(round(big / math.sqrt(ratio))))
    d = ImageDraw.Draw(img)
    gap = int(st.get("gap", 56))
    x = int((TW - (big + gap + small)) / 2)
    d.rectangle([x, base_y - big, x + big, base_y], fill=acc)
    x = x + big + gap
    d.rectangle([x, base_y - small, x + small, base_y], fill=acc)
    return dict(ratio=ratio, sides=[big, small])


# --- ⑤ line ------------------------------------------------------------------
def _holders(node):
    """Every dict in a plan that carries a panel's `series` list, wherever it sits.

    A spec has its scenes under `scenes`; a built plan has the same panels under
    `cuts[i].params`, and the chart the film draws is the same chart.  Walking is
    what lets one spec compose from either.
    """
    if isinstance(node, dict):
        ser = node.get("series")
        if isinstance(ser, list) and ser and isinstance(ser[0], dict) and "values" in ser[0]:
            yield node
        for v in node.values():
            yield from _holders(v)
    elif isinstance(node, list):
        for v in node:
            yield from _holders(v)


def series_of(plan: dict, spec: dict) -> dict | None:
    """The film's own series: the panel with this column, narrowed by `match`.

    A thumbnail may not invent a chart, so the line is the numbers the film itself
    draws (World Bank WDI, in the scene params) - same years, same values.  The
    same column appears in more than one panel of a film (fertility and over-65 are
    both JPN/KOR), so a spec says which one with a word from the panel's own title,
    and a spec that leaves it ambiguous is an error rather than a guess.
    """
    name = str(spec.get("name") or "").upper()
    match = str(spec.get("match") or "").upper()
    cands = []
    for holder in _holders(plan):
        names = {str(x.get("name", "")).upper() for x in holder["series"]}
        if name and name not in names:
            continue
        if match and match not in json.dumps(holder, ensure_ascii=False).upper():
            continue
        cands.append(holder)
    if len(cands) > 1:
        titles = [json.dumps(h.get("title", ""), ensure_ascii=False)[:40] for h in cands]
        raise ValueError(f"line: {len(cands)} panels carry {name or 'that column'} "
                         f"({titles}); name one with `match`")
    return cands[0] if cands else None


def layout_line(img, st, plan, ground, ink, acc):
    """One line, the film's own series, and the number it ends on."""
    spec = st.get("series") or {}
    holder = series_of(plan, spec)
    if not holder:
        raise ValueError(f"line: no series {spec!r} in the plan")
    name = str(spec.get("name") or "").upper()
    rows = {str(x.get("name", "")).upper(): x for x in holder["series"]}
    row = rows.get(name) or holder["series"][0]
    vals = [float(v) for v in row["values"]]
    years = list(row.get("years") or [])
    if len(years) != len(vals):
        years = list(range(len(vals)))
    if spec.get("years"):
        lo, hi = spec["years"]
        keep = [i for i, y in enumerate(years) if lo <= y <= hi]
        years, vals = [years[i] for i in keep], [vals[i] for i in keep]
    vmax = float(st.get("vmax") or max(vals) * 1.08)
    cx0, cy0, cx1, cy1 = st.get("chart_box", [560, 120, TW - M - 14, 392])
    n = len(vals)
    pts = [(cx0 + (cx1 - cx0) * i / max(1, n - 1), cy1 - (cy1 - cy0) * (v / vmax))
           for i, v in enumerate(vals)]
    d = ImageDraw.Draw(img)
    d.line(pts, fill=acc, width=int(st.get("width", 12)), joint="curve")
    x, y = pts[-1]
    d.ellipse([x - 13, y - 13, x + 13, y + 13], fill=acc)
    end = str(st.get("end") or f"{vals[-1]:.2f}".rstrip("0").rstrip("."))
    size = int(st.get("value_size", 180))
    d.text((M, int(st.get("value_baseline", 330))), end, font=font(size), fill=acc, anchor="ls")
    return dict(end=end, points=n)


# --- ⑥ canal ----------------------------------------------------------------
def layout_canal(img, st, plan, ground, ink, acc):
    """Two profiles side by side: one climbs through locks, one is a cut at sea level.

    Drawn as one profile above a rule they read as a chart; drawn as two, each in
    its own column and on one scale, the difference is the picture.
    """
    d = ImageDraw.Draw(img)
    w = int(st.get("width", 11))
    step = int(st.get("step", 40))
    base_y = int(st.get("baseline", 340))
    gap = int(st.get("gap", 72))
    colw = int((TW - 2 * M - gap) / 2)
    span = colw
    x0, x1 = M, M + colw
    prof = [(0.00, 0), (0.22, 0), (0.26, 1), (0.33, 1), (0.37, 2), (0.44, 2),
            (0.48, 3), (0.62, 3), (0.66, 2), (0.73, 2), (0.77, 1), (0.84, 1),
            (0.88, 0), (1.00, 0)]
    d.line([(x0 + span * f, base_y - step * k) for f, k in prof], fill=acc, width=w, joint="curve")
    x2 = x1 + gap
    d.line([(x2, base_y), (x2 + colw, base_y)], fill=mix(acc, ground, 0.42), width=max(6, w - 2))
    if st.get("lift"):
        f = font(int(st.get("lift_size", 68)), "700")
        d.text((x0 + span * 0.55, base_y - step * 3 - 12), str(st["lift"]), font=f,
               fill=acc, anchor="ls")
    return dict(lift=st.get("lift"), blocks=2)


LAYOUTS = {"bars": layout_bars, "number": layout_number, "pair": layout_pair,
           "areas": layout_areas, "line": layout_line, "canal": layout_canal}


# --- the still from the film (the fallback every old spec still gets) --------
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
    ground = ground_of(st)
    ink = ink_of(ground)
    acc = hex_rgb(st.get("accent"), PALETTE["terracotta"])
    img = Image.new("RGB", (TW, TH), ground)
    hero = LAYOUTS[st["layout"]](img, st, plan, ground, ink, acc)
    size, spans = set_title(img, st, plan, ground, ink, acc)
    p = save(img, out)
    return dict(path=str(p), layout=st["layout"], size=[TW, TH],
                title=[s["text"] for s in spans], title_px=size,
                elements=2 if spans else 1,
                text_contrast=text_contrast(spans), ink=ink_coverage(img, ground),
                hero=hero, kb=round(p.stat().st_size / 1000, 1))


def build_for_run(mp4: Path | None, plan: dict, out: Path) -> dict:
    """The 1280x720 still at `<out>`.

    With a `thumbnail_style` the still is drawn from the spec (the film is not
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
                  f"contrast={r['text_contrast']}  ink={r['ink']:.0%}  {r['kb']} KB")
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
