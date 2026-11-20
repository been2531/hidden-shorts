"""B(MORPHOGRAM)+C(TIMELINE RAIL) → the 3호 DRAFTING BOARD: one JSON in, one 35-45 s mp4 out.

    python3 -m nfmt.morph_rail episodes/hs_mr_default.json
    python3 -m nfmt.morph_rail episodes/hs_mr_default.json --out /workspace/downloads
    python3 -m nfmt.morph_rail --check episodes/hs_mr_default.json      # validate only, no TTS

The story JSON carries only what the picture *means* — a spoken line, one number, and the name of
the visual device that shows it:

    {"say": "In Germany, twelve in a hundred sign up to donate an organ.",
     "device": "country_silhouette", "n": 100, "num_label": "12%",
     "sub_label": "GERMANY", "flag": "DE"}

and every time in the film is derived from the `edge-tts` WordBoundary clock: the count lands on
the word that says the number, the camera arrives just as the line starts, and the device's art
grows with the count. No cue times are authored, so the Grok bot never edits Python.

## The world (owner 2026-11-19)

Cream drafting paper (`#F6F3EB`) under a faint micro grid — a 25 px minor cell with a 100 px major
cell at 4.5 / 7 % contrast — laid in WORLD coordinates, so it flows with the camera and the pan
itself reads as travel across one sheet. One continuous rail runs across that sheet at y=1430 with
a node under every station: the film is a single left-to-right journey, never a cut.

## The colour law (OBJECT X-RAY, owner 2026-11-19)

    paper   #F6F3EB     the sheet
    matte   #DEDED6     anything that is only the comparison / the background of the picture
    mid     #8A8A86     a comparison's line and its label
    ink     #141414     the element the sentence is about — the one line that matters
    red     #E63946     ONE point per screen, never a field of it

Everything that is not the point of the sentence is a matte grey silhouette; the point is an ink
line, and the one red mark is the pin, the number or a hairline ring. That is what holds the paper
gate (`sat_hi <= 0.03`, `n90 <= 3`).

## The thirteen devices (100 % JSON, all drawn from numbers)

    grid_100            a hundred bodies; `highlight` of them are the ones the beat counts
    country_silhouette  the country's own one-line outline (`nfmt/assets/country_shapes.json`,
                        built from Natural Earth 1:10m), a red pin at the capital; `link_to`
                        adds a second country and a thin red dashed flow to it
    hbar_compare        two or three full-width horizontal bars on a 100 % rule
    scale_balance       a thin ink beam that tips toward the heavier side
    bubble_pack         area-proportional circles (radius ∝ sqrt of the share)
    arc_gauge           a half-circle scale: ticks, the previous reading as a matte arc, a needle
                        that rides the count and stops on one red point (`gauge` block)
    trend_line          a time axis with year ticks and a polyline drawn along it to one red end
                        point, the number above it the same end value (`trend` block)

The five drawing devices (owner-approved 2026-11-19, parameter contract in `dev`):

    xray_slice          a whole drawn by the pen, a red dashed kerf, the `part` cap lifted out
    loupe_zoom          a field of `field_n` items, a compass ring that finds one, a lens that
                        clears the paper and draws the magnified detail inside it
    block_stack         a reference block beside a tower that lands floor by floor
    branch_ripple       one red point, dotted branches to `branch**levels` nodes, edge ripples
    tilt_balance        a beam that answers two weights with its tilt

And the sixth, `sketch_prop` (`nfmt/sketch_prop.py`): the sentence's own subject, drawn by the
pen from a list of stroke primitives. `dev.prims` is any subject at all; the three staged presets
are `map_to_subject` (country silhouette + red pin, a dashed wire to the subject),
`blueprint_assemble` (envelope -> parts -> the red bottleneck -> dimensions) and `scale_metaphor`
(one ground, one scale, the comparisons in order). Stroke windows are on the same sentence clock,
and the pen's hand (0.9 px wander, 1.4-3.6 px overshoot) is a brush parameter, so the JSON stays
exact.

Each of them is a pure function of `u` = 0 -> 1 across ONE spoken sentence (first word to last
word + a breath), so every stage is a fraction of the sentence and any wording length works; the
camera does not have to move, because the drawing is the motion. The number is still the engine's
word-clocked count, except `block_stack`, which counts its own landed floors (`dev.floors` = `n`).

## The opening hook (owner 2026-11-19)

With `opening: {"hook": true, "by": 0.20}` (the default) the first beat is a poster: at 0.00 s its
art is already drawn and its number is already the value the line names, so the first frame is the
scroll-stopper instead of an outline waiting for a number. `hook_gate` measures the delivered file
inside that window.

`opening: {"hook": "sketch", "by": 0.20}` keeps the poster's NUMBER (the line's value, complete at
0.00 s) but leaves the art to be drawn across the opening sentence: the first frame carries the
number, the name row, the rail and a first stroke of the pen, and the outline, the pin and the
dashed flow arrive while the line is spoken. That is for a first beat of five or more seconds, where
a finished poster would sit still. `sketch_gate` measures the delivered file: the number is there
at 0.02 s, and the art ink keeps growing from the first fifth of a second to the middle of the
line and is complete before it ends.

Motion rules (owner 2026-11-19: "이상함이 안 느껴지게"): no pictogram is ever stretched, squashed
or morphed into another shape. Figures slide, fade and fill, a bar grows, a bubble grows, a beam
tips, an outline is drawn by the pen. Every move is 0.35-0.55 s (`MOTION`) and lands on a
narration phrase boundary, with a short breath between moves. `motion_qc` in the build log fails
the build if a drawn pictogram ever leaves the approved size ladder or if a frame runs still for
more than a beat.
"""
import argparse
import functools
import re
import json
import math
import random
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from . import config
from . import engine
from . import snd
from . import sketch_prop as SK
from . import draw as D
from .formats.minimal_icon import _fig, InkCaptions

sys.path.insert(0, str(config.REPO2))
from amp import audio as amp_audio            # noqa: E402
from amp import qa as amp_qa                 # noqa: E402
from amp.sfx import master as amp_master     # noqa: E402

W, H, FPS = config.W, config.H, config.FPS

# --- the sheet and its five tones (see the colour law in the docstring) ----------------------
PAPER = (246, 243, 235)   # #F6F3EB  cream drafting paper
INK = (20, 20, 20)        # #141414  the sentence's own element
MATTE = (222, 222, 214)   # #DEDED6  the comparison / the flat silhouette
MID = (138, 138, 134)     # #8A8A86  a comparison's line and its label
RED = (230, 57, 70)       # #E63946  one point per screen
TRACK = (240, 237, 230)   # the empty part of a comparison bar — the sheet, one shade down
BG = PAPER                # back-compat name (badges, gates, sheets import it)
GRAY = MID                # back-compat name

F_TITLE = config.F_PILL   # Poppins ExtraBold — the numbers
F_LABEL = config.F_LABEL  # Poppins Bold    — the tracked labels

# --- the sheet's layout contract (world px at zoom 1) ---------------------------------------
CAP_BOTTOM = 1560
RAIL_Y = 1430             # the one line the whole episode sits on
NUM_Y = 700               # baseline of every beat's big number
LABEL_Y = 782             # baseline of a beat's name row
ART_TOP = 832             # nothing in the art may start above this line (grid / map / bars)
ART_BOTTOM = 1352         # nor below it (the rail is at 1430, captions at 1560)
STEP = 880                # world px between two stations
X0 = 540

# --- the micro grid: minor cell / major cell, contrast measured against the paper ------------
GRID_MINOR = 25
GRID_MAJOR = 100
GRID_MINOR_C = (235, 232, 224)     # 5.0 % of ink in paper
GRID_MAJOR_C = (230, 227, 220)     # 7.0 %

# --- name row -------------------------------------------------------------------------------
SUB_SIZE = 34
SUB_TRACK = 7
LABEL_BOTTOM = LABEL_Y + 8         # 790 — nothing drawn above this inside the art band
FLAG_D = 56                        # badge diameter in a name row
FLAG_GAP = 20

# --- hbar_compare ---------------------------------------------------------------------------
BAR_X0, BAR_X1 = 96, 984
BAR_H = 70
BAR_LABEL_H = 44
BAR_ROW_GAP = 36

# --- scale_balance --------------------------------------------------------------------------
PIVOT_Y = 1050
BEAM_HALF = 350
TILT_MAX = 8.0

# --- bubble_pack ----------------------------------------------------------------------------
BUBBLE_R = 182
BUBBLE_KEY_C = (660, 1010)

# --- arc_gauge ------------------------------------------------------------------------------
# a half circle over the art band: centre y such that the arc top clears ART_TOP and its two
# ends (left/right) sit above the rail with room for the end labels
GAUGE_R = 300
GAUGE_CY = 1164
GAUGE_TICK_MAJOR = 24
GAUGE_TICK_MINOR = 11
GAUGE_END_LABEL_R = 70

# --- trend_line -----------------------------------------------------------------------------
TREND_DX0, TREND_DX1 = -400, 400        # the axis, relative to the station's centre
TREND_TOP = 874                         # the tallest knot may not rise above this
TREND_AXIS_Y = 1252                     # the time axis
TREND_TICK = 9                          # a year tick under the axis
TREND_LABEL_DY = 44                     # a year label's baseline below the axis

# --- year_span -------------------------------------------------------------------------------
# a ruler, not a dial: years run left to right, and every interval on it is as long as it is
SPAN_DX0, SPAN_DX1 = -430, 430      # the ruler, relative to the station's centre
SPAN_AXIS_Y = 1176                  # the ruler's own baseline
SPAN_TICK = 16                      # a one-year tick under the ruler (a major one is longer)
SPAN_LABEL_DY = 46                  # a year print's baseline below the ruler
SPAN_ROW_Y = (1080.0, 992.0, 904.0)  # the bar of row 0 (nearest the ruler), row 1, row 2
SPAN_BAR_H = 30.0
SPAN_ROW_NAME_DY = 22.0             # a span's name sits this far above its own bar

# --- country_silhouette link (geo_flow) -----------------------------------------------------
LINK_GAP = 42          # the arrow lands in the whitespace this far in front of the country
LINK_WIDTH = 3.2
LINK_DASH, LINK_OFF = 13.0, 11.0
LINK_HEAD = 22.0

# --- xray_slice -----------------------------------------------------------------------------
XRAY_R = 224.0         # the disc's radius; the cap's arc is solved from its area, never eyeballed

# --- loupe_zoom -----------------------------------------------------------------------------
LOUPE_LENS = (96.0, 170.0)      # lens radius range
LOUPE_PITCH = (34.0, 62.0)      # seat pitch range (auto-squeezed to the band)

# --- block_stack ----------------------------------------------------------------------------
STACK_GROUND = 1346.0
STACK_BLOCK = (34.0, 96.0)      # block height range (auto-fits `floors` into the band)
STACK_LAND = (0.10, 0.58)       # u window in which the floors land, one at a time

# --- branch_ripple --------------------------------------------------------------------------
BRANCH_YS = (900.0, 1030.0, 1160.0, 1290.0)     # root, level 1, 2, 3

# --- tilt_balance ---------------------------------------------------------------------------
TILT_HALF = 330.0      # half the beam
TILT_MAX_D = 11.5      # the beam never tilts further than this (degrees)

# --- sketch_prop ----------------------------------------------------------------------------
# the map of `map_to_subject`: the country fitted into this box, left of the subject
MAP_CX, MAP_CY = -292.0, 1035.0
MAP_W, MAP_H = 380.0, 226.0
SKETCH_LABEL_GAP = 3.0     # a label may not come closer than this to a stroke (px)
SKETCH_MAX_PRIMS = 400

# --- the drawing clock (owner, 2026-11-20: no blank paper, no drawing cut off at the beat) ---
HOLD_TAIL = 0.85       # dev_u reaches 1.0 at least this long before the beat ends (the camera
                       # starts its 0.55 s pan at b-0.60, so a finished drawing is seen still for
                       # ~0.25 s and then travels out of frame instead of being cut mid-stroke)
MIN_DRAW = 0.80        # ... and a drawing is never shorter than this inside its own beat
ENTRY_LEAD = 0.32      # the pen starts this long before the camera lands (during the pan)
ENTRY_SHARE = 0.12     # ... and this much of that sentence's drawing is on paper at t_rel = 0
READ_HOLD = 0.50       # the number that lands last stays readable this long before the next

# --- opening hook ---------------------------------------------------------------------------
HOOK_BY = 0.20         # silhouette + number on screen from 0.00 s, complete by 0.20 s

MODES = ("morph", "rail")                     # legacy names, kept so old stories still build
# a device demo is not a 3호 episode: 2-4 stations and 10-30 s, so a new device can be shown on
# its own before a 35-45 s episode carries it
DEMO = {"beats": (2, 4), "dur": (10.0, 30.0)}
DEVICES = ("grid_100", "country_silhouette", "hbar_compare", "scale_balance", "bubble_pack",
           "arc_gauge", "trend_line", "year_span", "xray_slice", "loupe_zoom", "block_stack",
           "branch_ripple", "tilt_balance", "sketch_prop")
# the six drawing devices: geometry comes from a `dev` block, the drawing from `dev_u(t)`
DRAW_DEVICES = ("xray_slice", "loupe_zoom", "block_stack", "branch_ripple", "tilt_balance",
                "sketch_prop")
MODE_DEVICE = {"morph": "grid_100", "rail": "hbar_compare"}
SHAPES = ("person", "dot")

# every motion lives in this table and nowhere else; the build log asserts the ceiling
MOTION = {
    "camera": 0.55,       # beat -> beat pan (the shared transition)
    "enter": 0.42,        # a field settles into its grid / a node blooms
    "count": 0.50,        # the number runs from its start value to the value the line says
    "fill": 0.50,         # the highlighted figures fill while the number counts (same window)
    "art": 0.50,          # a bar grows, a bubble grows, a beam tips (same window as the count)
    "draw": 0.55,         # the pen draws a country's outline
    "icon": 0.22,         # a mini icon sprouts beside a rail bar
    "stagger": 0.012,     # between two elements of the same group
    "breath": 0.030,      # total camera zoom over the episode (1.00 -> 1.05 with creep)
    "creep": 0.035,       # the push inside one beat — the frame is never still
}
MOTION_MAX = 0.65
# how long a canvas number takes to appear once its count begins (no number before it counts)
NUMBER_IN = 0.06

DEFAULT_PADS = {"lead": 0.34, "gap": 0.40, "tail": 0.90}
DEFAULT_ENCODE = {"crf": 18, "preset": "medium", "noise": 0.85}
STANDARD = {"min": 35.0, "max": 45.0, "beats": (5, 7)}

# canvas text budget, measured while drawing
TEXT_LIMITS = {"max_items": 12, "max_words": 4, "max_chars": 30}

# the only heights a figure is ever drawn at
SIZES = (22, 26, 30, 34, 40, 46, 50, 56, 150, 200)


# --------------------------------------------------------------------------- easing
def c01(x):
    return 0.0 if x < 0 else (1.0 if x > 1 else x)


def smoother(x):
    """Quintic — zero velocity and zero acceleration at both ends: a move that starts and
    stops without a jerk, which is what keeps a 0.5 s pan from looking mechanical."""
    x = c01(x)
    return x * x * x * (x * (x * 6 - 15) + 10)


def spring(x, k=9.0):
    """Critically damped settle: fast off the mark, no overshoot (a figure never bounces past
    its seat, so two seats never briefly overlap)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    v = 1.0 - (1.0 + k * x) * math.exp(-k * x)
    return v / (1.0 - (1.0 + k) * math.exp(-k))


def ease_out(x, p=3):
    return 1.0 - (1.0 - c01(x)) ** p


def mix(a, b, u):
    return a + (b - a) * u


def mixc(c0, c1, u):
    return tuple(int(round(mix(c0[i], c1[i], u))) for i in range(3))


def ramp(t, a, b):
    return smoother((t - a) / max(1e-6, b - a))


# --------------------------------------------------------------------------- numbers
_ONES = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen".split())}
_TENS = {w: 10 * (i + 2) for i, w in enumerate(
    "twenty thirty forty fifty sixty seventy eighty ninety".split())}
_SCALES = {"hundred": 100, "thousand": 1000}


def _clean(tok):
    return tok.lower().strip(".,!?;:()\"'").replace("%", "")


def number_tokens(words):
    """[(value, start_s, end_s)] for every number spoken in a line.

    Handles digits ("12", "161") and the way Andrew reads them ("twelve", "ninety nine",
    "a hundred and sixty one"). This is the only link between the JSON and the clock: the beat
    does not carry a cue time, it carries a number, and the clock supplies when it is said.
    """
    out, i, n = [], 0, len(words)
    while i < n:
        cur, val, j = _clean(words[i]["w"]), None, i
        if cur.isdigit():
            val = int(cur)
        elif cur in _ONES:
            val = _ONES[cur]
        elif cur in _TENS:
            val = _TENS[cur]
            if i + 1 < n and _clean(words[i + 1]["w"]) in _ONES and 0 < _ONES[_clean(words[i + 1]["w"])] < 10:
                val += _ONES[_clean(words[i + 1]["w"])]
                j = i + 1
        elif cur == "a" and i + 1 < n and _clean(words[i + 1]["w"]) == "hundred":
            val, j = 100, i + 1
        if val is not None:
            k = j + 1
            while k < n and _clean(words[k]["w"]) in ("hundred", "thousand"):
                val *= _SCALES[_clean(words[k]["w"])]
                k += 1
            # "three hundred and forty five" is one number: after a hundred the tens and the
            # ones still belong to it (and "a hundred and one" is 101, not 100)
            if val >= 100:
                if k < n and _clean(words[k]["w"]) == "and":
                    k += 1
                if k < n and _clean(words[k]["w"]) in _TENS:
                    val += _TENS[_clean(words[k]["w"])]
                    j = k
                    k += 1
                    if val % 100 >= 20 and k < n and _clean(words[k]["w"]) in _ONES \
                            and 0 < _ONES[_clean(words[k]["w"])] < 10:
                        val += _ONES[_clean(words[k]["w"])]
                        j = k
                        k += 1
                elif k < n and _clean(words[k]["w"]) in _ONES \
                        and 0 < _ONES[_clean(words[k]["w"])] < 10:
                    val += _ONES[_clean(words[k]["w"])]
                    j = k
                    k += 1
            out.append((val, words[i]["s"], words[j]["e"], j))
            i = k
        else:
            i += 1
    return out


def label_number(label):
    """The number a canvas label shows ('12%' -> 12, '45,000' -> 45000). None if it has none."""
    digits = "".join(ch for ch in str(label) if ch.isdigit() or ch == ",")
    digits = digits.replace(",", "")
    return int(digits) if digits else None


_NUM_RE = re.compile(r"([+-]?)(\d[\d,]*(?:\.\d+)?)")


def label_value(label):
    """The value a canvas label names, decimals kept ('+1.5°C' -> 1.5, '4 KG' -> 4.0)."""
    m = _NUM_RE.search(str(label).replace("\u2212", "-"))
    return float(m.group(2).replace(",", "")) if m else None


def label_parts(label):
    """(prefix, suffix, sign, decimals, grouped) around the number a label draws."""
    s = str(label)
    m = _NUM_RE.search(s)
    if not m:
        return s, "", "", 0, False
    body = m.group(2)
    return (s[:m.start()], s[m.end():], m.group(1),
            len(body.split(".")[1]) if "." in body else 0, "," in body)


def label_fmt(value, label):
    """A running value written the way the label is written — decimals, sign, grouping and
    prefix/suffix all come from the label, so '+1.5°C' counts as '+0.8°C' and never '1°C'."""
    pre, suf, sign, dec, grp = label_parts(label)
    if dec:
        num = f"{value:,.{dec}f}" if grp else f"{value:.{dec}f}"
    else:
        num = f"{int(round(value)):,}" if grp else f"{int(round(value))}"
    if sign == "+" and value >= 0:
        num = "+" + num
    elif sign == "-" and value < 0:
        num = "-" + num.lstrip("-")
    return pre + num + suf


def label_format(value, label):
    """Format the running count the way the label is written ('12%' -> '7%')."""
    s = str(label)
    iv = None
    for k, ch in enumerate(s):
        if ch.isdigit():
            iv = k
            break
    if iv is None:
        return s
    pre = s[:iv]
    suf = ""
    for k in range(iv, len(s)):
        if not (s[k].isdigit() or s[k] == ","):
            suf = s[k:]
            break
    grp = "," in s[iv:iv + 8]
    return f"{pre}{value:,}{suf}" if grp else f"{pre}{int(value)}{suf}"


# --------------------------------------------------------------------------- story
def _err(msg):
    raise SystemExit(f"morph_rail story: {msg}")


def _words(s):
    return len(str(s).split())


def load_story(src):
    if isinstance(src, dict):
        return src
    s = json.loads(Path(src).read_text())
    s["_path"] = str(src)
    return s


def beat_device(b):
    d = b.get("device")
    if d:
        return d
    return MODE_DEVICE.get(b.get("mode") or "morph", "grid_100")


def _rows_of(b):
    """The comparison rows a device may carry: [{label, val, flag}] (1-2 entries)."""
    out = []
    for r in (b.get("rows") or b.get("versus") and [b["versus"]] or []):
        out.append({"label": str(r.get("label") or ""), "val": int(r.get("val", 0)),
                    "flag": (str(r.get("flag") or "").upper() or None)})
    return out


def _gauge_of(b):
    """The gauge's own numbers: its range, where the needle starts, and where it lands.

    `value` defaults to the number the label shows, so the canvas never names a value the
    needle does not point at; `prev` is the value the beat before left behind — it is drawn as
    a matte arc, so the move is visible rather than implied.
    """
    g = dict(b.get("gauge") or {})
    vmin = float(g.get("min", 0.0))
    vmax = float(g.get("max", 100.0))
    val = g.get("value", label_value(b.get("num_label")))
    val = float(val if val is not None else vmin)
    prev = float(g.get("prev", vmin))
    major = float(g.get("major") or 0.0)
    minor = float(g.get("minor") or 0.0)
    if major <= 0:
        major = (vmax - vmin) / 6.0
    if minor <= 0:
        minor = major / 4.0
    return {"min": vmin, "max": vmax, "value": val, "prev": prev,
            "major": major, "minor": minor}


def _trend_of(b):
    """A time series: (year, value) knots, the vertical scale, and the years that get a tick.

    `points` is the whole series when the story has it; otherwise it runs from `start` to `end`
    on `ease` (1 = straight, >1 = the later years carry the rise), which is what most
    "it keeps going up" beats need without authoring five numbers.
    """
    t = dict(b.get("trend") or {})
    pts = t.get("points") or []
    if pts:
        points = sorted(((float(p[0]), float(p[1])) for p in pts), key=lambda p: p[0])
    else:
        y0 = float(t.get("start_year", 2000))
        y1 = float(t.get("end_year", 2025))
        start = float(t.get("start", 0.0))
        end = t.get("end", label_value(b.get("num_label")))
        end = float(end if end is not None else start)
        knots = max(2, min(6, int(t.get("knots", 5))))
        ease = float(t.get("ease", 1.8))
        points = []
        for k in range(knots):
            u = k / float(knots - 1)
            points.append((y0 + (y1 - y0) * u, start + (end - start) * (u ** ease)))
    vals = [p[1] for p in points]
    vmin = float(t.get("min", 0.0))
    vmax = float(t.get("max", max(vals) * 1.08))
    if vmax <= vmin:
        vmax = vmin + 1.0
    return {"points": points, "min": vmin, "max": vmax,
            "start": points[0][1], "end": points[-1][1],
            "years": [float(y) for y in (t.get("years") or [p[0] for p in points])]}


def _span_of(b):
    """A year span: the ruler it is read on, and the intervals laid along it.

    `rows` is `[{label, from, to}]` — each row is one interval, drawn at the length it really is
    against the same ruler. The row whose `to` equals the number the label names is this beat's
    own (ink, with the one red cap); the rest are the comparison (matte). One ruler serves a
    forecast range, a build time, a payback, a lifespan — the device is the comparison, never a
    dial forced onto a period.
    """
    s = dict(b.get("span") or {})
    lo = float(s.get("min", 0.0))
    hi = float(s.get("max", 20.0))
    major = float(s.get("major") or max(1.0, round((hi - lo) / 4.0)))
    minor = float(s.get("minor") or max(1.0, round(major / 5.0)))
    lab = label_value(b.get("num_label"))
    rows = []
    for r in (s.get("rows") or []):
        rows.append({"label": str(r.get("label") or ""), "from": float(r.get("from", lo)),
                     "to": float(r.get("to", lo)),
                     "key": bool(lab is not None and abs(float(r.get("to", lo)) - float(lab)) < 1e-6)})
    key = [r for r in rows if r["key"]]
    return {"min": lo, "max": hi, "major": major, "minor": minor, "rows": rows,
            "value": (float(lab) if lab is not None else hi),
            "start": (key[0]["from"] if key else lo)}


def _links_of(b):
    """The dashed flow a silhouette beat may carry: one or two countries it feeds.

    JSON is `link_to` (or its alias `geo_flow`) — a country code, an optional name, an optional
    landing shape. Nothing about the curve is authored: the engine fits both silhouettes into
    the band and lands the arrow in the whitespace in front of the destination.
    """
    src = b.get("link_to")
    if src is None:
        src = b.get("geo_flow")
    if not src:
        return []
    items = src if isinstance(src, list) else [src]
    out = []
    for it in items:
        if not isinstance(it, dict):
            continue
        out.append({"flag": str(it.get("flag") or "").upper() or None,
                    "label": str(it.get("label") or ""),
                    "pin": it.get("pin"),
                    "curve": float(it.get("curve", 0.34)),
                    "gap": float(it.get("gap", LINK_GAP))})
    return out[:1]


def _dev_of(b):
    """The parameters of one of the five drawing devices, defaults filled.

    The demo this set was approved on (`work/hs_mr_5ideas/DEVICES_SPEC.md`) draws each device from
    a parameter dict; here the dict is the beat's optional `dev` block, so the same geometry serves
    8 of 100, 3 of 40 or 1 of 9 without a new function. Ranges are checked in `validate_story`
    before a frame is drawn; this reader only fills what the story left out.
    """
    dev = b.get("device")
    p = dict(b.get("dev") or {})
    n = int(b.get("n") or 0)
    if dev == "xray_slice":
        return {"part": float(p.get("part", n or 8)), "of": float(p.get("of", 100)),
                "shape": str(p.get("shape") or "disc")}
    if dev == "loupe_zoom":
        return {"field_n": int(p.get("field_n", 100)), "cols": int(p.get("cols", 10)),
                "pitch": float(p.get("pitch", 50.0)),
                "field_shape": str(p.get("field_shape") or "person"),
                "highlight_idx": int(p.get("highlight_idx", 0)),
                "lens_r": float(p.get("lens_r", 150.0)),
                "zoom_shape": str(p.get("zoom_shape") or p.get("field_shape") or "person")}
    if dev == "block_stack":
        return {"floors": int(p.get("floors", n)), "ref_floors": int(p.get("ref_floors", 1)),
                "block_w": float(p.get("block_w", 150.0)), "gap": float(p.get("gap", 5.0))}
    if dev == "branch_ripple":
        return {"branch": int(p.get("branch", 3)), "levels": int(p.get("levels", 2))}
    if dev == "tilt_balance":
        return {"left_val": float(p.get("left_val", 1.0)),
                "right_val": float(p.get("right_val", max(2.0, float(n or 12)))),
                "left_label": str(p.get("left_label") or ""),
                "right_label": str(p.get("right_label") or "")}
    if dev == "sketch_prop":
        # the preset reads its own parameters; a `prims` list is a subject no preset knows,
        # and it goes to the same renderer
        if p.get("prims") is not None:
            return {"preset": "custom", "prims": list(p["prims"])}
        out = dict(p)
        out["preset"] = str(p.get("preset") or "blueprint_assemble")
        if out["preset"] == "blueprint_assemble":
            out["w_m"] = float(p.get("w_m", 27.0))
            out["h_m"] = float(p.get("h_m", 12.0))
        elif out["preset"] == "scale_metaphor":
            out["gap_m"] = float(p.get("gap_m", 2.4))
            out["items"] = [{"kind": str(it.get("kind") or "box"),
                             "m": float(it.get("m") or 10.0),
                             "w_m": float(it.get("w_m") or SK.ITEM_W.get(
                                 str(it.get("kind") or "box"), 12.0)),
                             "label": str(it.get("label") or "")} for it in (p.get("items") or [])]
        elif out["preset"] == "map_to_subject":
            out["flag"] = str(p.get("flag") or b.get("flag") or "").upper()
        return out
    return None


def _num_in_label(label):
    v = label_value(label)
    return None if v is None else float(v)


def _validate_dev(i, b, dev):
    """Refuse a `dev` block the geometry cannot draw, with the range in the message.

    Nothing here is clamped silently: a writer that asks for 60 of 100 wants a cap of 50 and must
    be told, because a silently halved cap is a canvas that says something the story did not.
    """
    p = b.get("dev")
    if p is None:
        p = {}
    if not isinstance(p, dict):
        _err(f"beats[{i}].dev must be an object of {dev} parameters")
    P = _dev_of(b)
    lab = _num_in_label(b.get("num_label"))
    if dev == "xray_slice":
        if P["shape"] != "disc":
            _err(f"beats[{i}].dev.shape {P['shape']!r} is not supported — xray_slice draws a disc")
        if not (2 <= P["of"] <= 1000):
            _err(f"beats[{i}].dev.of {P['of']:g} is outside 2-1000 (the whole the cut is taken from)")
        if not (0.5 <= P["part"] <= P["of"] / 2.0):
            _err(f"beats[{i}].dev.part {P['part']:g} must be 0.5 to half of of ({P['of'] / 2.0:g}) "
                 f"— the lifted piece is the smaller cap")
        if lab is not None and b.get("num_label", "").strip().endswith("%"):
            share = 100.0 * P["part"] / P["of"]
            if abs(share - lab) > 1.0:
                _err(f"beats[{i}] says {b['num_label']!r} but the cap is {share:.1f} % of the disc "
                     f"— the cut and the number are one share")
    elif dev == "loupe_zoom":
        if not (4 <= P["field_n"] <= 400):
            _err(f"beats[{i}].dev.field_n {P['field_n']} is outside 4-400")
        if not (2 <= P["cols"] <= 20):
            _err(f"beats[{i}].dev.cols {P['cols']} is outside 2-20")
        if not (LOUPE_PITCH[0] <= P["pitch"] <= LOUPE_PITCH[1]):
            _err(f"beats[{i}].dev.pitch {P['pitch']:g} px is outside {LOUPE_PITCH[0]:g}-"
                 f"{LOUPE_PITCH[1]:g} (the seat pitch of a readable field)")
        if not (0 <= P["highlight_idx"] < P["field_n"]):
            _err(f"beats[{i}].dev.highlight_idx {P['highlight_idx']} is outside 0.."
                 f"{P['field_n'] - 1}")
        if not (LOUPE_LENS[0] <= P["lens_r"] <= LOUPE_LENS[1]):
            _err(f"beats[{i}].dev.lens_r {P['lens_r']:g} is outside {LOUPE_LENS[0]:g}-"
                 f"{LOUPE_LENS[1]:g} (it has to fit between the name row and the rail)")
        for k in ("field_shape", "zoom_shape"):
            if P[k] not in SHAPES:
                _err(f"beats[{i}].dev.{k} {P[k]!r} is not one of {list(SHAPES)}")
    elif dev == "block_stack":
        if not (2 <= P["floors"] <= 12):
            _err(f"beats[{i}].dev.floors {P['floors']} is outside 2-12 (a tower taller than 12 "
                 f"floors stops reading as floors)")
        if P["floors"] != int(b["n"]):
            _err(f"beats[{i}] is a stack of {P['floors']} floors but n is {b['n']} — the stack "
                 f"counts its own floors, so n, dev.floors and the number are one count")
        if not (1 <= P["ref_floors"] <= 3):
            _err(f"beats[{i}].dev.ref_floors {P['ref_floors']} is outside 1-3")
        if not (90 <= P["block_w"] <= 220):
            _err(f"beats[{i}].dev.block_w {P['block_w']:g} is outside 90-220 px")
        if not (0 <= P["gap"] <= 14):
            _err(f"beats[{i}].dev.gap {P['gap']:g} px is outside 0-14")
        if lab is not None and abs(lab - P["floors"]) > 0.001:
            _err(f"beats[{i}] says {b['num_label']!r} but the stack has {P['floors']} floors — the "
                 f"number is the floors")
    elif dev == "branch_ripple":
        if not (2 <= P["branch"] <= 4):
            _err(f"beats[{i}].dev.branch {P['branch']} is outside 2-4")
        if not (1 <= P["levels"] <= 3):
            _err(f"beats[{i}].dev.levels {P['levels']} is outside 1-3")
        nodes = P["branch"] ** P["levels"]
        if nodes > 100:
            _err(f"beats[{i}] draws {nodes} nodes — a branch of {P['branch']} over {P['levels']} "
                 f"levels has to stay at or under 100")
        if lab is not None and abs(lab - nodes) > 0.001:
            _err(f"beats[{i}] says {b['num_label']!r} but the ripple ends on {nodes} nodes "
                 f"({P['branch']}^{P['levels']}) — the number is the node count")
    elif dev == "tilt_balance":
        if not (P["left_val"] >= 0.1):
            _err(f"beats[{i}].dev.left_val {P['left_val']:g} must be at least 0.1")
        if not (P["right_val"] >= P["left_val"] * 1.2):
            _err(f"beats[{i}].dev.right_val {P['right_val']:g} must exceed left_val by at least "
                 f"1.2x ({P['left_val'] * 1.2:g}) — a beam that barely moves reads as level")
        for k in ("left_label", "right_label"):
            if _words(P[k]) > 3 or len(P[k]) > 30:
                _err(f"beats[{i}].dev.{k} {P[k]!r} is longer than a canvas label (3 words / 30)")
    elif dev == "sketch_prop":
        _validate_sketch(i, b, P)
    return P


def _validate_sketch(i, b, P):
    """A sketch_prop is refused before a frame is drawn if the page cannot hold it.

    The preset's own numbers, the primitives' schema, the art band, the safe box, the label
    budget, label-on-label and label-on-stroke — all measured from the build, not from an eye.
    """
    pre = P["preset"]
    if pre not in SK.PRESETS and pre != "custom":
        _err(f"beats[{i}].dev.preset {pre!r} is not one of {list(SK.PRESETS)} "
             f"(or give dev.prims for a subject no preset knows)")
    if pre == "custom":
        prims = P.get("prims") or []
        if not isinstance(prims, list) or not (3 <= len(prims) <= SKETCH_MAX_PRIMS):
            _err(f"beats[{i}].dev.prims needs 3-{SKETCH_MAX_PRIMS} stroke objects "
                 f"(got {len(prims) if isinstance(prims, list) else type(prims).__name__})")
        for k, pr in enumerate(prims):
            if not isinstance(pr, dict) or pr.get("k") not in SK.KINDS + SK.HELPERS:
                _err(f"beats[{i}].dev.prims[{k}].k {pr.get('k') if isinstance(pr, dict) else pr!r} "
                     f"is not one of {list(SK.KINDS + SK.HELPERS)}")
            try:
                t0, t1 = float(pr.get("t0", 0.0)), float(pr.get("t1", 1.0))
            except (TypeError, ValueError):
                _err(f"beats[{i}].dev.prims[{k}] has a non-numeric t0/t1")
            if not (0.0 <= t0 < t1 <= 1.0):
                _err(f"beats[{i}].dev.prims[{k}] window {t0:g}..{t1:g} is not inside 0 <= t0 < "
                     f"t1 <= 1 (the sentence's own clock)")
            if pr["k"] == "text":
                s = str(pr.get("s") or "")
                lo, hi = SK.TEXT_LIMITS["size"]
                if _words(s) > SK.TEXT_LIMITS["max_words"] or len(s) > SK.TEXT_LIMITS["max_chars"]:
                    _err(f"beats[{i}].dev.prims[{k}] label {s!r} is longer than a canvas label "
                         f"(3 words / 30 chars)")
                if not (lo <= float(pr.get("size", 26)) <= hi):
                    _err(f"beats[{i}].dev.prims[{k}] label size {pr.get('size')} is outside "
                         f"{lo}-{hi} px")
        prims = SK.expand(prims)
    elif pre == "blueprint_assemble":
        if not (18.0 <= P["w_m"] <= 36.0):
            _err(f"beats[{i}].dev.w_m {P['w_m']:g} is outside 18-36 m (a hall narrower than that "
                 f"is a room, wider is no longer one building)")
        if not (5.0 <= P["h_m"] <= 18.0):
            _err(f"beats[{i}].dev.h_m {P['h_m']:g} is outside 5-18 m")
        prims = SK.preset_prims(pre, P)
    elif pre == "scale_metaphor":
        items = P.get("items") or []
        if not (2 <= len(items) <= 5):
            _err(f"beats[{i}].dev.items holds {len(items)} subjects — a scale line compares 2-5")
        for k, it in enumerate(items):
            if it["kind"] not in SK.ITEM_KINDS:
                _err(f"beats[{i}].dev.items[{k}].kind {it['kind']!r} is not one of "
                     f"{list(SK.ITEM_KINDS)}")
            if not (1.0 <= it["m"] <= 60.0):
                _err(f"beats[{i}].dev.items[{k}].m {it['m']:g} is outside 1-60 m")
            if not (0.3 <= it["w_m"] <= 60.0):
                _err(f"beats[{i}].dev.items[{k}].w_m {it['w_m']:g} is outside 0.3-60 m")
            if _words(it["label"]) > 2 or len(it["label"]) > 22:
                _err(f"beats[{i}].dev.items[{k}].label {it['label']!r} is longer than 2 words / 22")
        lab = _num_in_label(b.get("num_label"))
        if lab is not None and not any(abs(lab - it["m"]) <= 0.6 for it in items):
            _err(f"beats[{i}] says {b['num_label']!r} but no subject on its scale is {lab:g} m "
                 f"— the number is one of the heights")
        prims = SK.preset_prims(pre, P)
    else:                                        # map_to_subject
        fl = str(P.get("flag") or b.get("flag") or "").upper()
        if not fl or len(fl) != 2 or not fl.isalpha():
            _err(f"beats[{i}] is a map_to_subject without an ISO 3166 alpha-2 flag — the map "
                 f"needs the country it draws")
        if fl not in country_shapes():
            _err(f"beats[{i}] map_to_subject flag {fl!r} has no silhouette in "
                 f"nfmt/assets/country_shapes.json")
        a = country_art(fl, MAP_CX, MAP_CY, MAP_W, MAP_H, b.get("pin"))
        if not a:
            _err(f"beats[{i}] map_to_subject could not fit {fl!r} into the map box")
        rings, pin_xy, mbox = a
        prims = SK.preset_prims(pre, P, rings=rings, pin=pin_xy)
    L = SK.layout(prims)
    bx = L["box"]
    if bx[0] < -520 or bx[2] > 520:
        _err(f"beats[{i}] sketch_prop is {bx[2] - bx[0]:.0f} px wide — it has to stay inside the "
             f"frame (|x| <= 520)")
    if bx[1] < ART_TOP - 20 or bx[3] > ART_BOTTOM + 8:
        _err(f"beats[{i}] sketch_prop runs y {bx[1]:.0f}..{bx[3]:.0f}, outside the art band "
             f"{ART_TOP:.0f}-{ART_BOTTOM:.0f}")
    for tx in L["texts"]:
        box = tx["box"]
        if box[0] < -514 or box[2] > 514 or box[1] < LABEL_BOTTOM + 2 or box[3] > ART_BOTTOM + 1:
            _err(f"beats[{i}] sketch label {tx['s']!r} leaves the safe box "
                 f"({box[0]:.0f},{box[1]:.0f},{box[2]:.0f},{box[3]:.0f})")
    ov = SK.text_overlaps(L["texts"])
    if ov:
        _err(f"beats[{i}] sketch labels overlap: {ov[:2]}")
    on = [r for r in SK.clearance(prims) if r["gap"] < SKETCH_LABEL_GAP]
    if on:
        _err(f"beats[{i}] sketch labels sit on a stroke (gap < {SKETCH_LABEL_GAP:g} px): {on[:2]}")
    return P


def validate_story(s):
    if int(s.get("version") or 1) != 1:
        _err(f"version {s.get('version')!r} is not the morph_rail schema (1)")
    demo = str(s.get("kind") or "") == "device_demo"
    beats = s.get("beats") or []
    lo, hi = DEMO["beats"] if demo else STANDARD["beats"]
    if not (lo <= len(beats) <= hi):
        if demo:
            _err(f"{len(beats)} beats — a device demo is {lo}-{hi} stations (10-30 s)")
        _err(f"{len(beats)} beats — a 3호 episode is {lo}-{hi} beats (35-45 s)")
    if len(s.get("research_sources") or []) < 2:
        _err("research_sources needs 2+ entries (Stage 1, before a beat is written)")
    for r in s["research_sources"]:
        if not str(r.get("url", "")).startswith("http") or not r.get("fact"):
            _err(f"research_sources[{r.get('id', '?')}] needs an http url and a fact")
    seen = set()
    for i, b in enumerate(beats):
        for k in ("say", "n", "num_label"):
            if k not in b:
                _err(f"beats[{i}] is missing {k!r}")
        if not b.get("device") and not b.get("mode"):
            _err(f"beats[{i}] needs a device (one of {list(DEVICES)})")
        dev = beat_device(b)
        if dev not in DEVICES:
            _err(f"beats[{i}].device {dev!r} is not one of {list(DEVICES)}")
        if b.get("mode") and b["mode"] not in MODES:
            _err(f"beats[{i}].mode {b['mode']!r} is not one of {list(MODES)}")
        shp = b.get("shape", "person")
        if shp not in SHAPES:
            _err(f"beats[{i}].shape {shp!r} is not one of {list(SHAPES)}")
        if not str(b["say"]).strip():
            _err(f"beats[{i}].say is empty")
        if _words(b["say"]) < 4:
            _err(f"beats[{i}].say is {_words(b['say'])} words — the voice needs a sentence")
        n = b["n"]
        if not isinstance(n, int) or not (1 <= n <= 100):
            _err(f"beats[{i}].n must be an integer 1-100 (100 = the full share)")
        hi = b.get("highlight", 0)
        if not isinstance(hi, int) or not (0 <= hi <= n):
            _err(f"beats[{i}].highlight must be an integer 0..n")
        lbl = str(b["num_label"])
        if len(lbl) > 9 or _words(lbl) > 2:
            _err(f"beats[{i}].num_label {lbl!r} is longer than a canvas number (9 chars)")
        sub = str(b.get("sub_label") or "")
        if _words(sub) > 3 or len(sub) > 30:
            _err(f"beats[{i}].sub_label {sub!r} is longer than a canvas label (3 words / 30 chars)")
        if dev in DRAW_DEVICES:
            _validate_dev(i, b, dev)
        elif b.get("dev"):
            _err(f"beats[{i}].dev belongs to the five drawing devices ({', '.join(DRAW_DEVICES)}), "
                 f"not to {dev}")
        fl = str(b.get("flag") or "").upper()
        if fl and (len(fl) != 2 or not fl.isalpha()):
            _err(f"beats[{i}].flag {b.get('flag')!r} is not an ISO 3166 alpha-2 code ('DE', 'US')")
        if dev == "country_silhouette":
            if not fl:
                _err(f"beats[{i}] is a country_silhouette without a flag — the device needs a "
                     f"country to draw ('DE')")
            if fl not in country_shapes():
                _err(f"beats[{i}].flag {fl!r} has no silhouette in nfmt/assets/country_shapes.json "
                     f"— run tools/build_country_shapes.py for the country list")
            pin = b.get("pin")
            if pin is not None and (not isinstance(pin, (list, tuple)) or len(pin) != 2):
                _err(f"beats[{i}].pin must be [lon, lat] in degrees")
        if dev == "arc_gauge":
            g = b.get("gauge")
            if not isinstance(g, dict):
                _err(f"beats[{i}] is an arc_gauge without a gauge block — it needs "
                     f"{{\"min\", \"max\", \"prev\"}} (see SCHEMA_MORPH_RAIL.md)")
            lo, hi = float(g.get("min", 0.0)), float(g.get("max", 100.0))
            if not hi > lo:
                _err(f"beats[{i}].gauge needs max > min (got {lo}..{hi})")
            val = g.get("value", label_value(b["num_label"]))
            if val is None:
                _err(f"beats[{i}] gauge has no value and num_label {b['num_label']!r} names none")
            if not (lo <= float(val) <= hi):
                _err(f"beats[{i}].gauge value {val} is outside its own {lo}..{hi} scale")
            prev = float(g.get("prev", lo))
            if not (lo <= prev <= hi):
                _err(f"beats[{i}].gauge prev {prev} is outside its own {lo}..{hi} scale")
            major = float(g.get("major") or (hi - lo) / 6.0)
            minor = float(g.get("minor") or major / 4.0)
            if minor <= 0 or major <= 0 or minor > major:
                _err(f"beats[{i}].gauge ticks must be positive, minor <= major")
            if not (2 <= (hi - lo) / major <= 13):
                _err(f"beats[{i}].gauge draws {(hi - lo) / major:.0f} major ticks — a half circle "
                     f"holds 2-13 (widen major)")
        if dev == "trend_line":
            t = b.get("trend")
            if not isinstance(t, dict):
                _err(f"beats[{i}] is a trend_line without a trend block — it needs "
                     f"{{\"start_year\", \"end_year\", \"start\", \"end\"}}")
            pts = t.get("points") or []
            if pts:
                if not (2 <= len(pts) <= 6):
                    _err(f"beats[{i}].trend.points holds {len(pts)} knots — 2-6")
                yrs = [float(p[0]) for p in pts]
                if yrs != sorted(yrs) or len(set(yrs)) != len(yrs):
                    _err(f"beats[{i}].trend.points years must strictly increase")
            else:
                if not (float(t.get("end_year", 0)) > float(t.get("start_year", 0))):
                    _err(f"beats[{i}].trend needs end_year > start_year")
            tr = _trend_of(b)
            lab = label_value(b["num_label"])
            if lab is None:
                _err(f"beats[{i}].num_label {b['num_label']!r} names no number")
            if abs(float(lab) - tr["end"]) > 0.6:
                _err(f"beats[{i}] says {b['num_label']!r} but the trend ends at {tr['end']:g} — "
                     f"the end point and the number are one value")
            if any(not (tr["min"] <= v <= tr["max"]) for v in [p[1] for p in tr["points"]]):
                _err(f"beats[{i}].trend values are outside its own {tr['min']:g}..{tr['max']:g} scale")
            if not (2 <= len(tr["years"]) <= 7):
                _err(f"beats[{i}].trend draws {len(tr['years'])} year labels — 2-7")
        if dev == "year_span":
            sp = b.get("span")
            if not isinstance(sp, dict):
                _err(f"beats[{i}] is a year_span without a span block — it needs "
                     f'{{"min", "max", "rows": [{{"label", "from", "to"}}]}} '
                     f"(see SCHEMA_MORPH_RAIL.md)")
            lo, hi = float(sp.get("min", 0.0)), float(sp.get("max", 20.0))
            if not hi > lo:
                _err(f"beats[{i}].span needs max > min (got {lo}..{hi})")
            rows = sp.get("rows")
            if not isinstance(rows, list) or not (2 <= len(rows) <= 3):
                _err(f"beats[{i}].span.rows holds "
                     f"{len(rows) if isinstance(rows, list) else type(rows).__name__} spans — "
                     f"one ruler compares 2-3 (a single interval measures nothing)")
            for k, r in enumerate(rows):
                if not isinstance(r, dict):
                    _err(f"beats[{i}].span.rows[{k}] is not an object")
                f0, t0 = float(r.get("from", lo)), float(r.get("to", lo))
                if not (t0 > f0):
                    _err(f"beats[{i}].span.rows[{k}] ends at {t0:g} before it starts ({f0:g})")
                if not (lo <= f0 and t0 <= hi):
                    _err(f"beats[{i}].span.rows[{k}] {f0:g}..{t0:g} is outside the ruler "
                         f"{lo:g}..{hi:g}")
                nm = str(r.get("label") or "")
                if _words(nm) > 2 or len(nm) > 22:
                    _err(f"beats[{i}].span.rows[{k}].label {nm!r} is longer than 2 words / 22")
            lab = label_value(b["num_label"])
            if lab is None:
                _err(f"beats[{i}].num_label {b['num_label']!r} names no number")
            ends = [r for r in rows if abs(float(r.get("to", lo)) - float(lab)) < 1e-6]
            if len(ends) != 1:
                _err(f"beats[{i}] says {b['num_label']!r} but {len(ends)} spans end at {lab:g} — "
                     f"exactly one interval must end on the number the canvas names")
            major = float(sp.get("major") or max(1.0, round((hi - lo) / 4.0)))
            minor = float(sp.get("minor") or max(1.0, round(major / 5.0)))
            if minor <= 0 or major <= 0 or minor > major:
                _err(f"beats[{i}].span ticks must be positive, minor <= major")
            if (hi - lo) / minor > 20:
                _err(f"beats[{i}].span draws {(hi - lo) / minor:.0f} ticks on one ruler — a "
                     f"frame holds 20 (widen minor)")
            if not (2 <= (hi - lo) / major <= 8):
                _err(f"beats[{i}].span draws {(hi - lo) / major:.0f} year prints — a ruler "
                     f"holds 2-8 (widen major)")
        if b.get("span") is not None and dev != "year_span":
            _err(f"beats[{i}].span belongs to year_span, not to {dev}")
        links = _links_of(b)
        if (b.get("link_to") or b.get("geo_flow")) and dev != "country_silhouette":
            _err(f"beats[{i}] carries link_to but is a {dev} — a dashed flow needs a country "
                 f"silhouette to leave from")
        if links and not isinstance(b.get("link_to") or b.get("geo_flow"), (dict, list)):
            _err(f"beats[{i}].link_to must be an object or a list of objects")
        if (isinstance(b.get("link_to") or b.get("geo_flow"), list)
                and len(b.get("link_to") or b.get("geo_flow")) > 1):
            _err(f"beats[{i}].link_to holds more than one flow — one silhouette leaves for one "
                 f"destination per beat (give the second flow its own beat)")
        for l in links:
            if not l["flag"] or len(l["flag"]) != 2 or not l["flag"].isalpha():
                _err(f"beats[{i}].link_to needs an ISO 3166 alpha-2 flag to draw ('JP')")
            if l["flag"] not in country_shapes():
                _err(f"beats[{i}].link_to flag {l['flag']!r} has no silhouette")
            if l["flag"] == fl:
                _err(f"beats[{i}].link_to points at its own country — the flow needs two")
            if _words(l["label"]) > 3 or len(l["label"]) > 30:
                _err(f"beats[{i}].link_to label {l['label']!r} is longer than 3 words / 30 chars")
            if not (0.0 <= l["curve"] <= 0.8):
                _err(f"beats[{i}].link_to curve {l['curve']} is outside 0.0-0.8")
            if not (18.0 <= l["gap"] <= 90.0):
                _err(f"beats[{i}].link_to gap {l['gap']} px is outside 18-90")
            pn = l["pin"]
            if pn is not None and (not isinstance(pn, (list, tuple)) or len(pn) != 2):
                _err(f"beats[{i}].link_to pin must be [lon, lat]")
        rows = _rows_of(b)
        if len(rows) > 2:
            _err(f"beats[{i}] carries {len(rows)} comparison rows — a 100 % bar panel holds 3 "
                 f"counts, so at most 2 besides this beat's own")
        for r in rows:
            if not (0 <= r["val"] <= 100):
                _err(f"beats[{i}] comparison row {r['label']!r} value {r['val']} is outside 0-100")
            if len(r["label"].split()) > 2 or len(r["label"]) > 22:
                _err(f"beats[{i}] comparison row label {r['label']!r} is longer than 2 words / 22 "
                     f"characters")
            if r["flag"] and (len(r["flag"]) != 2 or not r["flag"].isalpha()):
                _err(f"beats[{i}] comparison row flag {r['flag']!r} is not an alpha-2 code")
        # a well-formed code with no recipe is legal: the badge falls back to a neutral globe and
        # story_notes() says so — a canvas must never show a country's wrong flag
        z = float(b.get("zoom", 1.0))
        if not (0.9 <= z <= 1.35):
            _err(f"beats[{i}].zoom {z} is outside 0.90-1.35 (the paper gate caps red area; the "
                 f"camera does not stretch the frame)")
        key = (dev, n, hi)
        if key in seen and dev == "grid_100":
            _err(f"beats[{i}] repeats the exact field of an earlier beat — a second identical "
                 f"poster reads as a still; change n, highlight or the device")
        seen.add(key)
    dr = s.get("dur_range") or [STANDARD["min"], STANDARD["max"]]
    if demo:
        if not (DEMO["dur"][0] <= float(dr[0]) <= float(dr[1]) <= DEMO["dur"][1]):
            _err(f"dur_range {dr[0]}-{dr[1]} s — a device demo runs "
                 f"{DEMO['dur'][0]:.0f}-{DEMO['dur'][1]:.0f} s")
    elif float(dr[0]) < STANDARD["min"]:
        _err(f"dur_range opens at {dr[0]} s — the 3호 standard is {STANDARD['min']:.0f}-"
             f"{STANDARD['max']:.0f} s")
    op = s.get("opening")
    if op is not None:
        if not isinstance(op, dict):
            _err("opening must be an object: {\"hook\": true, \"by\": 0.20}")
        if str(op.get("hook", True)).lower() not in ("true", "false", "sketch"):
            _err(f"opening.hook {op.get('hook')!r} is not true, false or 'sketch'")
        by = float(op.get("by", HOOK_BY))
        if not (0.05 <= by <= 0.35):
            _err(f"opening.by {by} s is outside 0.05-0.35 (the hook lands inside the first "
                 f"fifth of a second)")
    return s


def story_notes(s):
    out = []
    if not s.get("angles"):
        out.append("no angles[]: Stage 1 wants the methods/sides the episode covers")
    if not s.get("source_note"):
        out.append("no source_note: where each number comes from is not written down")
    used = []
    for i, b in enumerate(s["beats"]):
        fl = str(b.get("flag") or "").upper()
        if fl and fl not in FLAG_RECIPES:
            out.append(f"beat {i}: no vector recipe for flag {fl!r} — the badge is a neutral globe")
        used.append(beat_device(b))
    out.append("devices=" + ",".join(used))
    op = s.get("opening") or {}
    if op.get("hook", True):
        kind = "sketch (number at 0.00 s, art drawn on the line)" if \
            str(op.get("hook")).lower() == "sketch" else "poster (art + number)"
        out.append(f"opening: beat 0 is a {kind}, complete by "
                   f"{float(op.get('by', HOOK_BY)):.2f} s")
    for i, b in enumerate(s["beats"]):
        for l in _links_of(b):
            out.append(f"beat {i}: dashed flow -> {l['flag']}" +
                       (f" ({l['label']})" if l["label"] else ""))
        if beat_device(b) in DRAW_DEVICES:
            P = _dev_of(b)
            shown = {k: v for k, v in P.items() if k != "prims"}
            if "prims" in P:
                shown["prims"] = len(P["prims"])
            out.append(f"beat {i}: {beat_device(b)} " +
                       " ".join(f"{k}={v}" for k, v in shown.items() if v not in ("", None)))
        if beat_device(b) == "year_span":
            S = _span_of(b)
            out.append(f"beat {i}: year_span {S['min']:g}-{S['max']:g} " +
                       ", ".join(f"{r['label'] or '-'} {r['from']:g}-{r['to']:g}"
                                 + (" (own)" if r["key"] else "") for r in S["rows"]))
    w = sum(_words(b["say"]) for b in s["beats"])
    out.append(f"script_words={w} (≈{w / 3.5:.1f} s of speech at +8 %, measured)")
    return out


# --------------------------------------------------------------------------- timing
class Beat:
    """One beat on the clock: its line, its words, the word that says its number, the device it
    is drawn with, and the comparison it carries. Everything a frame needs is here."""

    def __init__(self, i, data, a, b, words, prev):
        self.i, self.data = i, data
        self.say = data["say"]
        self.device = beat_device(data)
        self.mode = data.get("mode") or ("rail" if self.device in ("hbar_compare",) else "morph")
        self.shape = data.get("shape", "person")
        self.n = int(data["n"])
        self.hi = int(data.get("highlight", 0))
        self.num_label = str(data["num_label"])
        self.sub_label = str(data.get("sub_label") or "")
        self.flag = (str(data.get("flag") or "").upper() or None)
        self.pin = data.get("pin")
        self.rows_data = _rows_of(data)
        self.pair = None                     # the station this one is compared against
        self.comp = []                       # resolved comparison rows (other than this beat)
        self.gauge = _gauge_of(data) if self.device == "arc_gauge" else None
        self.trend = _trend_of(data) if self.device == "trend_line" else None
        self.span = _span_of(data) if self.device == "year_span" else None
        self.links = _links_of(data) if self.device == "country_silhouette" else []
        self.dev = _dev_of(data) if self.device in DRAW_DEVICES else None
        self._sk = None                      # sketch_prop's primitives, built once per beat
        self.hook = False                    # beat 0 of a story with opening.hook
        self.sketch = False                  # ... with hook == "sketch": number now, art drawn
        self.zoom = float(data.get("zoom", 1.0))
        self.a, self.b = a, b
        self.words = words
        if self.dev is not None:
            # The drawing's own clock, and the two rules the owner gave it (2026-11-20):
            #  * it starts before the camera lands (ENTRY_LEAD), so the station the pan arrives at
            #    already has its first strokes on the sheet — no 0.5-1.0 s of bare paper;
            #  * it is finished HOLD_TAIL before the beat ends, so the complete drawing (and the
            #    number on it) is read for half a second instead of being cut off by the pan.
            arrive = a - 0.05
            last = (words[-1]["e"] + 0.38) if words else b
            self.u0 = min((words[0]["s"] - 0.06) if words else a, arrive - ENTRY_LEAD)
            self.u1 = min(b, max(self.u0 + MIN_DRAW, min(last, b - HOLD_TAIL)))
            self.u1 = max(self.u0 + 0.40, self.u1)      # a very short beat keeps a moving pen
        self.x = X0 + i * STEP
        self.target = (self.gauge["value"] if self.gauge else
                       (self.trend["end"] if self.trend else
                        (self.span["value"] if self.span else label_number(self.num_label))))
        toks = number_tokens(words)
        self.num_tokens = toks
        # the word that names the number: exact match on the label's value, else the last number
        hit = [k for k in toks if self.target is not None and abs(k[0] - self.target) < 1e-6]
        if not hit and self.target is not None and self.device in ("arc_gauge", "trend_line",
                                                                  "year_span"):
            # a gauge and a time series own their precision: '3.6 KG' is spoken as 'almost four',
            # and the landing is the nearest spoken number, never the year in 'since 2001'
            near = [k for k in toks if abs(k[0] - self.target) <= max(0.6, 0.08 * abs(self.target))]
            hit = near[:1]
        if hit:
            self.num_end = hit[-1][2]
        elif toks:
            self.num_end = toks[-1][2]
        else:
            self.num_end = a + 0.55 * (b - a)
        first = None
        idx_t = [k for k, tok in enumerate(toks) if self.target is not None
                 and abs(tok[0] - self.target) < 1e-6]
        if idx_t:
            # a 'from' number only counts inside the same clause: "In one lab, forty two..."
            # starts at zero, not at the 'one' in 'one lab'
            cut = 0
            for k in range(toks[idx_t[-1]][3]):
                if re.search(r"[.,!?;:]$", words[k]["w"]):
                    cut = k + 1
            before = [tok[0] for tok in toks[:idx_t[-1]] if tok[0] < self.target and tok[3] >= cut]
            first = before[-1] if before else None
        # a line that says two numbers counts from the first to the second ('forty two became
        # eighty two'). With one number, the same field carries its value over from the beat
        # before (12 in Germany -> 99 in Austria is one hundred people changing their minds),
        # but it never counts backwards on its own: a fall has to be said out loud.
        self.v_start = first if first is not None else 0
        if first is None and prev is not None and prev.n == self.n and self.target is not None \
                and 0 < prev.v_end < self.target:
            self.v_start = prev.v_end
        # a gauge and a time series already know where they start: the previous reading is in
        # the JSON (gauge.prev / trend.start), so the needle and the number move from there and
        # a spoken 'from' never overrides the device's own baseline
        if self.gauge:
            self.v_start = self.gauge["prev"]
        elif self.trend:
            self.v_start = self.trend["start"]
        elif self.span:
            self.v_start = self.span["start"]      # the near end of this beat's own span
        self.v_end = self.target if self.target is not None else 0
        self.count_dur = MOTION["count"]
        self.count_start = max(a + 0.06, self.num_end - self.count_dur)
        # the count is a short list of landings, one per number the line actually says about
        # this beat ('forty two became eighty two' -> land on 42, hold, land on 82). Nothing is
        # authored: the landing times are the words. A gauge or a trend lands on one value, the
        # one the canvas names; the word that says it is the landing.
        self.steps = []
        if self.gauge or self.trend or self.span:
            if self.target is not None:
                self.steps.append((self.num_end, self.target))
        elif self.v_start and toks:
            hit = [tok for tok in toks if tok[0] == self.v_start]
            if hit:
                self.steps.append((hit[-1][2], self.v_start))
        if not (self.gauge or self.trend or self.span) and self.target is not None:
            self.steps.append((self.num_end, self.target))
        self.arrive = a - 0.05
        # A number is not a value until it counts. A station arrives before its line says the
        # number, so drawing it at arrival left the frame reading "0%" for up to a second and a
        # half (owner, 2026-11-19: "the 0% waits before the count"). The number is now drawn from
        # the count's own start; a value carried over from the beat before is the argument of the
        # comparison, so that one is on screen as soon as the station is.
        self.num_in = self.arrive if self.v_start else (self.count_start + 0.05)
        if self.device == "block_stack" and self.dev is not None:
            # the tower's first landing is the number's first unit, not the word that says the last
            span = max(0.4, self.u1 - self.u0)
            first = STACK_LAND[0] + (STACK_LAND[1] - STACK_LAND[0]) / float(self.dev["floors"])
            self.num_in = self.u0 + span * first
        elif self.device in DRAW_DEVICES and self.v_start:
            # a carried value (no count from zero) would stand alone on an empty sheet before the
            # device is drawn: hold it until the drawing has its skeleton
            self.num_in = max(self.num_in, self.u0 + 0.18 * max(0.4, self.u1 - self.u0))
        self.pan_start, self.pan_dur = self.arrive - MOTION["camera"], MOTION["camera"]
        # a figure that stands for a number must be fillable without breaking the red budget:
        # 100 figures fill a little under 4 % of the frame, so a group over 14 is drawn solid ink
        if self.device in ("arc_gauge", "trend_line", "year_span"):
            self.accent = "device"           # the device's own red point carries the emphasis
        elif self.device in DRAW_DEVICES:
            self.accent = "device"           # the kerf / compass / measure / root / dot is the red
        elif self.device == "grid_100" and 0 < self.hi <= 14:
            self.accent = "figures"
        else:
            self.accent = "headline"

    def fill_order(self):
        order = list(range(self.n))
        random.Random(1000 + self.i * 7 + self.n).shuffle(order)
        return order

    # --- the five drawing devices -------------------------------------------------------------
    def sketch_p(self, t):
        """0 -> 1 across the opening line: the poster's number is already spoken, the drawing
        catches up with it (opening.hook == "sketch"). Nothing is authored: the span is the beat's
        own line, minus a breath at the end so the drawing is finished as the sentence is. Linear
        on purpose — a pen lays a line down at one speed, and an eased start would leave the first
        half second of the film without a moving stroke."""
        if not self.sketch:
            return 1.0
        span = max(0.8, self.b - 0.60)
        return c01(t / span)

    def arrive_u(self, t):
        """How settled a station's own frame is: its scale, axis, rings or beam arrives DURING the
        pan, so the camera never lands on a bare sheet (measured: the art band carries ink at
        t_rel = 0, where before it took 0.5-1.0 s to show anything)."""
        if self.i == 0:
            return spring((t - (self.arrive - MOTION["enter"])) / MOTION["enter"])
        t_in = self.pan_start + 0.45 * self.pan_dur
        return spring((t - t_in) / MOTION["enter"])

    def entry_u(self, t):
        """The head start the pen gets from the camera itself: from the middle of the pan to the
        landing, so that the first strokes are already on the sheet at t_rel = 0.

        It is capped at ENTRY_SHARE of the sentence, which is what keeps it a head start and not a
        second clock: the sentence's own clock passes it within the first fifth of the line and
        carries the drawing on. Measured on the delivered file, a station's art band went from
        0.2-0.5 % of ink at the landing (bare paper) to well over 1 % with it in place.
        """
        if self.dev is None or self.i == 0 or not self.pan_dur:
            return 0.0
        t_in = self.pan_start + 0.45 * self.pan_dur
        return ENTRY_SHARE * spring((t - t_in) / max(0.16, MOTION["enter"] * 0.80))

    def dev_u(self, t):
        """0 -> 1 across the beat's own sentence (the demo's clock, no authored cue times).

        The pen is at work from ENTRY_LEAD before the camera lands (so no station opens on a bare
        sheet) and reaches 1.0 HOLD_TAIL before the beat ends (so the finished drawing is read,
        not cut off). Both are properties of the clock, so every drawing device inherits them.
        """
        if self.dev is None:
            return 1.0
        if self.sketch:
            return self.sketch_p(t)
        if self.hook:
            return 1.0
        u = c01((t - self.u0) / max(0.4, self.u1 - self.u0))
        return max(u, self.entry_u(t))

    def art_end(self):
        """When this beat's own drawing is finished — the build samples the delivered file here
        (a sketch beat draws until the end of its line, not until the count lands)."""
        if self.sketch:
            return max(self.arrive + 0.80, self.b - 0.60)
        return self.num_end

    def stack_landed(self, t):
        """How many floors of a block_stack have landed: the number and the tower are one count."""
        if self.dev is None:
            return 0
        n = int(self.dev["floors"])
        u = self.dev_u(t)
        k = 0
        for f in range(n):
            if u >= STACK_LAND[0] + (STACK_LAND[1] - STACK_LAND[0]) * (f + 1) / n:
                k = f + 1
        return k

    def count_at(self, t):
        """The number on screen: it holds, then lands on the word that says the next value.

        A block_stack is the one device whose number is its own structure: the floors land one by
        one and the number counts them, so the tower and the number can never disagree.
        """
        if self.device == "block_stack":
            return float(self.stack_landed(t))
        if self.target is None or not self.steps:
            return 0
        v = self.v_start
        for land, val in self.steps:
            if t >= land:
                v = val
                continue
            if t >= land - self.count_dur:
                p = spring((t - (land - self.count_dur)) / self.count_dur)
                return v + (val - v) * p
            break
        return v

    def art_u(self, t, land=None):
        """0 -> 1 over `MOTION["art"]`, ending on the word that lands the count."""
        land = self.num_end if land is None else land
        return spring((t - (land - MOTION["art"])) / MOTION["art"])

    def prog(self, t, land=None):
        """The device's own move: a poster opens finished, a sketch opens with its number only and
        draws on the line, everything else lands on the word."""
        if self.sketch:
            return self.sketch_p(t)
        return 1.0 if self.hook else self.art_u(t, land)

    @property
    def own_val(self):
        return self.target if self.target is not None else self.n

    def as_dict(self):
        return {"i": self.i, "device": self.device, "mode": self.mode, "n": self.n,
                "highlight": self.hi, "num": self.num_label, "target": self.target,
                "v_start": self.v_start, "say_words": _words(self.say),
                "num_end": round(self.num_end, 3), "count_start": round(self.count_start, 3),
                "arrive": round(self.arrive, 3), "a": round(self.a, 3), "b": round(self.b, 3),
                "zoom": self.zoom, "sub": self.sub_label, "flag": self.flag,
                "hook": self.hook, "links": [l["flag"] for l in self.links],
                "u0": (round(self.u0, 3) if self.dev is not None else None),
                "u1": (round(self.u1, 3) if self.dev is not None else None),
                "pair": (self.pair or {}).get("val"),
                "comp": [c["val"] for c in self.comp],
                "pan": [round(self.pan_start, 3), round(self.pan_start + self.pan_dur, 3)],
                "accent": self.accent, "x": self.x}


def read_hold_needs(beats):
    """How much longer each beat's own window has to be for its number to be readable before the
    next station arrives. The build gives that air to the line and re-plans; nothing in the JSON
    has to say it, and no number is ever yanked away by a pan."""
    return [max(0.0, READ_HOLD - (bt.b - bt.num_end)) for bt in beats]


def plan(beats_data, windows, words, opening=None):
    beats = []
    for i, (d, (a, b)) in enumerate(zip(beats_data, windows)):
        w = [w for w in words if a - 0.02 <= w["s"] < b]
        beats.append(Beat(i, d, a, b, w, beats[-1] if beats else None))
    for k, bt in enumerate(beats):
        bt.pair = None
        pv = beats[k - 1] if k > 0 else None
        if pv is not None:
            val = pv.target if pv.target is not None else pv.n
            val = int(max(0, min(100, val)))
            bt.pair = {"i": pv.i, "val": val,
                       "num": label_format(val, pv.num_label) if pv.target is not None else "",
                       "name": pv.sub_label, "flag": pv.flag}
        # the comparison a device draws beside its own number: what the JSON says, else the
        # station before it (the beat-to-beat contrast is the episode's argument)
        comp = [dict(r) for r in bt.rows_data]
        if not comp and bt.pair is not None and bt.device in ("hbar_compare", "scale_balance",
                                                              "bubble_pack"):
            comp = [{"label": bt.pair["name"] or "", "val": bt.pair["val"],
                     "flag": bt.pair["flag"]}]
        bt.comp = comp
    # the pan for beat k ends when its line starts; if the gap is tighter than one move, the
    # move shrinks (down to 0.32 s) and the build log says so
    for k, bt in enumerate(beats):
        if k == 0:
            bt.pan_start, bt.pan_dur = -1.0, MOTION["camera"]
            continue
        # the pan is one move: it starts as soon as the previous number has landed (or a hair
        # before) and ends as the new line starts, so the cut between two stations is never a
        # cut. A tight gap shortens the move, never stretches it.
        start = max(beats[k - 1].num_end - 0.15, bt.arrive - MOTION["camera"])
        start = min(start, bt.arrive - 0.32)
        bt.pan_start = start
        bt.pan_dur = max(0.32, bt.arrive - start)
    # the opening hook (owner 2026-11-19): the first frame is the poster — the beat's art is
    # already drawn and its number is already the value the line names, inside 0.2 s. Nothing on
    # it has to arrive, so no frame reads as an empty sheet with a number still missing.
    # `"sketch"` keeps the number and the station and draws the art across the opening line, for a
    # first beat long enough that a finished poster would sit still (owner 2026-11-19).
    hook = True if opening is None else opening.get("hook", True)
    if hook and beats:
        b0 = beats[0]
        b0.hook = True
        b0.sketch = (str(hook).lower() == "sketch")
        b0.arrive = min(b0.arrive, -max(MOTION["enter"], MOTION["draw"]))
        b0.num_in = b0.arrive
        b0.count_start = b0.arrive
        b0.steps = [(b0.arrive, b0.v_end)] if b0.target is not None else []
        b0.v_start = b0.v_end
        b0.pan_start, b0.pan_dur = -1.0, MOTION["camera"]
    return beats


def plan_notes(beats):
    out = []
    for bt in beats[1:]:
        if bt.pan_dur < MOTION["camera"] - 0.01:
            out.append(f"beat {bt.i}: the gap is tight, pan shortened to {bt.pan_dur:.2f} s")
        if not bt.num_tokens:
            out.append(f"beat {bt.i}: no number in the spoken line, the count falls back to "
                       f"{bt.num_end:.2f} s")
        if bt.b - bt.num_end < READ_HOLD - 0.02:
            out.append(f"beat {bt.i}: the number lands {bt.b - bt.num_end:.2f} s before the beat "
                       f"ends (the build adds the air it needs)")
        if bt.dev is not None and not bt.hook and bt.b - bt.u1 < HOLD_TAIL - 0.02:
            out.append(f"beat {bt.i}: the drawing has {bt.b - bt.u1:.2f} s of hold (HOLD_TAIL is "
                       f"{HOLD_TAIL:.2f} s) — the beat is shorter than its own clock")
    if not any(bt.accent == "figures" for bt in beats):
        out.append("no beat keeps the red on the figures: every headline carries the accent")
    if beats and beats[0].hook:
        if beats[0].sketch:
            out.append("opening hook (sketch): beat 0 opens with its number at 0.00 s and draws "
                       "its art across the first line")
        else:
            out.append("opening hook: beat 0 is a poster at 0.00 s (art drawn, number at value)")
    return out


# --------------------------------------------------------------------------- camera
def _creep(bt, t):
    """A beat never sits still: a 3.5 % push over its own length (the paper breathes, the frame
    keeps moving without anything on it moving)."""
    span = max(0.6, bt.b - bt.arrive)
    return bt.zoom * (1.0 + MOTION["creep"] * smoother((t - bt.arrive) / span))


def camera(beats, t, total):
    k = 0
    for i, bt in enumerate(beats):
        if t >= bt.pan_start:
            k = i
    bt = beats[k]
    prev = beats[k - 1] if k > 0 else bt
    if t < bt.arrive and k > 0:
        u = smoother((t - bt.pan_start) / max(1e-6, bt.pan_dur))
        x = mix(prev.x, bt.x, u)
        z = mix(_creep(prev, t), bt.zoom, u)
    else:
        x, z = bt.x, _creep(bt, t)
    dx = 4.0 * math.sin(2 * math.pi * t / 4.3)
    dy = 2.6 * math.sin(2 * math.pi * t / 3.4 + 0.6)
    z *= 1.0 + MOTION["breath"] * (t / max(0.1, total)) + 0.0035 * math.sin(2 * math.pi * t / 5.1)
    return x + dx, 960 + dy, z


class Cam:
    __slots__ = ("cx", "cy", "z")

    def __init__(self, cx, cy, z):
        self.cx, self.cy, self.z = cx, cy, z

    def X(self, wx):
        return (wx - self.cx) * self.z + W / 2

    def Y(self, wy):
        return (wy - self.cy) * self.z + H / 2

    def L(self, v):
        return v * self.z


def bc(color, alpha):
    """Flat blend toward the paper — no alpha compositing, so a dimmed label never fogs."""
    return color if alpha >= 0.999 else mixc(PAPER, color, alpha)


# --------------------------------------------------------------------------- pictograms
@functools.lru_cache(maxsize=512)
def _person(height, color, air=100, shape="person"):
    """One body. A bust (head + shoulders) rather than the full-limb figure: at the 40-58 px a
    100-person field needs, limbs collapse into a smear, and the owner's rule is that nothing on
    screen may look odd. The bust keeps a person readable at any size, and it is always solid —
    a field shows its state by colour, never by a hairline stroke that turns to mush."""
    h = max(8, int(round(height)))
    if shape == "dot":
        r = max(3, int(round(h * 0.10)))
        im = Image.new("RGBA", (2 * r + 2, 2 * r + 2), (0, 0, 0, 0))
        ImageDraw.Draw(im).ellipse([1, 1, 2 * r, 2 * r], fill=color + (255,))
        sp = im
    else:
        w = max(6, int(round(h * 0.62)))
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        col = color + (255,)
        hr = h * 0.155
        d.ellipse([w / 2 - hr, h * 0.04, w / 2 + hr, h * 0.04 + 2 * hr], fill=col)
        top, bot = h * 0.40, h * 1.0
        tw, bw = w * 0.62, w
        d.polygon([(w / 2 - tw / 2, top + h * 0.07), (w / 2 + tw / 2, top + h * 0.07),
                   (w / 2 + bw / 2, bot), (w / 2 - bw / 2, bot)], fill=col)
        d.ellipse([w / 2 - tw / 2, top, w / 2 + tw / 2, top + h * 0.16], fill=col)
        sp = im
    if air < 100:
        sp = sp.copy()
        sp.putalpha(sp.getchannel("A").point(lambda v: int(v * air / 100)))
    return sp


def _snap_size(h):
    """Never draw a figure at a height off the ladder: a resampled pictogram is the 'stretched'
    look the owner vetoed, so a size is either one of SIZES or its nearest one."""
    return min(SIZES, key=lambda s: abs(s - h))


def put(im, sp, x, y):
    x, y = int(round(x)), int(round(y))
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(im.width, x + sp.width), min(im.height, y + sp.height)
    if x1 <= x0 or y1 <= y0:
        return
    crop = sp.crop((x0 - x, y0 - y, x1 - x, y1 - y))
    im.paste(crop, (x0, y0), crop)


# --------------------------------------------------------------------------- flags
# A country badge is a disc of the flag drawn from VECTORS in the sheet's own tones — ink
# `#141414`, the one red `#E63946`, the mid grey `#8A8A86`, paper `#F6F3EB`. No image, no emoji,
# no fifth colour, so the paper gate cannot be moved by it.
BADGE_GRAY = MID
FLAG_D = 56
FLAG_REF_D = 30
FLAG_GAP = 20
_TONE = {"ink": INK, "red": RED, "gray": BADGE_GRAY, "paper": PAPER}

# horizontal / vertical bands, in the order they are printed, with their real weights
FLAG_BANDS = {
    "DE": ("h", [("ink", 1), ("red", 1), ("gray", 1)]),        # black / red / gold
    "IN": ("h", [("gray", 1), ("paper", 1), ("gray", 1)]),     # saffron / white / green (+ chakra)
    "AT": ("h", [("red", 1), ("paper", 1), ("red", 1)]),
    "NL": ("h", [("red", 1), ("paper", 1), ("ink", 1)]),
    "RU": ("h", [("paper", 1), ("ink", 1), ("red", 1)]),
    "HU": ("h", [("red", 1), ("paper", 1), ("gray", 1)]),
    "BG": ("h", [("paper", 1), ("gray", 1), ("red", 1)]),
    "ES": ("h", [("red", 1), ("gray", 2), ("red", 1)]),
    "PL": ("h", [("paper", 1), ("red", 1)]),
    "ID": ("h", [("red", 1), ("paper", 1)]),
    "FR": ("v", [("ink", 1), ("paper", 1), ("red", 1)]),
    "IT": ("v", [("gray", 1), ("paper", 1), ("red", 1)]),
    "BE": ("v", [("ink", 1), ("gray", 1), ("red", 1)]),
    "NG": ("v", [("gray", 1), ("paper", 1), ("gray", 1)]),
    "PE": ("v", [("red", 1), ("paper", 1), ("red", 1)]),
    "MX": ("v", [("gray", 1), ("paper", 1), ("red", 1)]),      # green / white / red
    "CO": ("h", [("gray", 2), ("ink", 1), ("red", 1)]),        # yellow / blue / red
    "CL": ("h", [("paper", 1), ("red", 1)]),                   # white over red (canton implied)
    "IE": ("v", [("gray", 1), ("paper", 1), ("gray", 1)]),     # green / white / orange
}

# field, cross, x of the vertical bar, bar width — the Nordic cross
FLAG_NORDIC = {
    "DK": ("red", "paper", 0.36, 0.20),
    "SE": ("ink", "paper", 0.36, 0.20),
    "FI": ("paper", "ink", 0.36, 0.22),
}

FLAG_RECIPES = (set(FLAG_BANDS) | set(FLAG_NORDIC) |
                {"NO", "IS", "CH", "JP", "KR", "CN", "TR", "GB", "US", "CA"})

# a maple leaf, roughly — the shape a 56 px disc can carry
_LEAF = [(0.500, 0.060), (0.565, 0.240), (0.665, 0.175), (0.645, 0.345), (0.800, 0.310),
         (0.735, 0.440), (0.885, 0.520), (0.700, 0.600), (0.755, 0.755), (0.575, 0.705),
         (0.565, 0.900), (0.435, 0.900), (0.425, 0.705), (0.245, 0.755), (0.300, 0.600),
         (0.115, 0.520), (0.265, 0.440), (0.200, 0.310), (0.355, 0.345), (0.335, 0.175),
         (0.435, 0.240)]


def _star(d, cx, cy, r, fill, points=5, inner=0.40, rot=-90.0):
    pts = []
    for k in range(points * 2):
        a = math.radians(rot + k * 180.0 / points)
        rr = r if k % 2 == 0 else r * inner
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=fill)


def _flag_art(code, S):
    """The flag itself, drawn into an S x S square; the disc mask is applied afterwards."""
    im = Image.new("RGB", (S, S), PAPER)
    d = ImageDraw.Draw(im)
    if code is None or code not in FLAG_RECIPES:
        # no recipe: a neutral globe, so a canvas never shows a country's wrong flag
        cx = cy = S / 2
        w = max(2, int(round(S / 40)))
        for rx in (0.33, 0.18):
            d.ellipse([cx - rx * S, cy - 0.33 * S, cx + rx * S, cy + 0.33 * S],
                      outline=BADGE_GRAY, width=w)
        d.line([(cx - 0.35 * S, cy), (cx + 0.35 * S, cy)], fill=BADGE_GRAY, width=w)
        return im
    if code in FLAG_BANDS:
        axis, bands = FLAG_BANDS[code]
        tot = float(sum(w for _, w in bands))
        p0 = 0.0
        for tone, w in bands:
            a, b = p0 / tot * S, (p0 + w) / tot * S
            p0 += w
            if axis == "h":
                d.rectangle([0, a, S, b], fill=_TONE[tone])
            else:
                d.rectangle([a, 0, b, S], fill=_TONE[tone])
    elif code in FLAG_NORDIC:
        field, cross, ox, bw = FLAG_NORDIC[code]
        d.rectangle([0, 0, S, S], fill=_TONE[field])
        d.rectangle([(ox - bw / 2) * S, 0, (ox + bw / 2) * S, S], fill=_TONE[cross])
        d.rectangle([0, (0.5 - bw / 2) * S, S, (0.5 + bw / 2) * S], fill=_TONE[cross])
    elif code == "NO":
        d.rectangle([0, 0, S, S], fill=RED)
        d.rectangle([0.22 * S, 0, 0.50 * S, S], fill=PAPER)
        d.rectangle([0, 0.36 * S, S, 0.64 * S], fill=PAPER)
        d.rectangle([0.285 * S, 0, 0.435 * S, S], fill=INK)
        d.rectangle([0, 0.425 * S, S, 0.575 * S], fill=INK)
    elif code == "IS":
        d.rectangle([0, 0, S, S], fill=INK)
        d.rectangle([0.23 * S, 0, 0.53 * S, S], fill=PAPER)
        d.rectangle([0, 0.35 * S, S, 0.65 * S], fill=PAPER)
        d.rectangle([0.305 * S, 0, 0.455 * S, S], fill=RED)
        d.rectangle([0, 0.425 * S, S, 0.575 * S], fill=RED)
    elif code == "CH":
        d.rectangle([0, 0, S, S], fill=RED)
        d.rectangle([0.40 * S, 0.19 * S, 0.60 * S, 0.81 * S], fill=PAPER)
        d.rectangle([0.19 * S, 0.40 * S, 0.81 * S, 0.60 * S], fill=PAPER)
    elif code == "JP":
        d.ellipse([0.20 * S, 0.20 * S, 0.80 * S, 0.80 * S], fill=RED)
    elif code == "KR":
        cx = cy = 0.5 * S
        r = 0.30 * S
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=RED)
        d.pieslice([cx - r, cy - r, cx + r, cy + r], 0, 180, fill=INK)      # lower half
        d.ellipse([cx - r, cy - r / 2, cx, cy + r / 2], fill=INK)           # the S curve
        d.ellipse([cx, cy - r / 2, cx + r, cy + r / 2], fill=RED)
        for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            gx, gy = cx + sx * 0.305 * S, cy + sy * 0.305 * S
            for k in range(3):
                y0 = gy + (k - 1) * 0.052 * S
                d.rectangle([gx - 0.10 * S, y0 - 0.008 * S, gx + 0.10 * S, y0 + 0.008 * S], fill=INK)
    elif code == "CN":
        d.rectangle([0, 0, S, S], fill=RED)
        _star(d, 0.30 * S, 0.30 * S, 0.17 * S, PAPER)
        for gx, gy in ((0.52, 0.16), (0.60, 0.31), (0.60, 0.47), (0.52, 0.62)):
            _star(d, gx * S, gy * S, 0.055 * S, PAPER)
    elif code == "TR":
        d.rectangle([0, 0, S, S], fill=RED)
        d.ellipse([0.12 * S, 0.20 * S, 0.72 * S, 0.80 * S], fill=PAPER)
        d.ellipse([0.175 * S, 0.26 * S, 0.665 * S, 0.74 * S], fill=RED)
        _star(d, 0.755 * S, 0.5 * S, 0.115 * S, PAPER)
    elif code == "GB":
        w = max(2, int(round(0.085 * S)))
        d.line([(0, 0), (S, S)], fill=INK, width=w)
        d.line([(S, 0), (0, S)], fill=INK, width=w)
        d.rectangle([0.33 * S, 0, 0.67 * S, S], fill=PAPER)
        d.rectangle([0, 0.33 * S, S, 0.67 * S], fill=PAPER)
        d.rectangle([0.405 * S, 0, 0.595 * S, S], fill=RED)
        d.rectangle([0, 0.405 * S, S, 0.595 * S], fill=RED)
    elif code == "US":
        stripes = 7
        for k in range(0, stripes, 2):
            d.rectangle([0, k * S / stripes, S, (k + 1) * S / stripes], fill=INK)
        cw = ch = 0.46 * S
        d.rectangle([0, 0, cw, ch], fill=BADGE_GRAY)
        for r in range(3):
            for c in range(3):
                cx_, cy_ = cw * (0.20 + 0.30 * c), ch * (0.22 + 0.28 * r)
                rr = 0.030 * S
                d.ellipse([cx_ - rr, cy_ - rr, cx_ + rr, cy_ + rr], fill=PAPER)
    elif code == "CA":
        d.rectangle([0, 0, 0.25 * S, S], fill=RED)
        d.rectangle([0.75 * S, 0, S, S], fill=RED)
        d.polygon([((0.5 + (px_ - 0.5) * 0.52) * S, (0.5 + (py_ - 0.5) * 0.52) * S)
                   for px_, py_ in _LEAF], fill=RED)
    if code == "IN":
        # the chakra: one ink ring on the white band, the only mark the tone bands cannot carry
        cx = cy = 0.5 * S
        r = 0.115 * S
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=INK, width=max(1, int(round(S / 60))))
    return im


@functools.lru_cache(maxsize=384)
def flag_badge(code, px, air=100):
    """A round country badge at `px` screen pixels: the flag art clipped to a disc, with a hair
    of paper and an ink rim so even a paper-field flag reads as a token."""
    px = max(10, int(px))
    ss = 4 if px <= 96 else 2
    S = px * ss
    art = _flag_art(code, S)
    R = S / 2.0 - 2.0 * ss
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).ellipse([S / 2 - R, S / 2 - R, S / 2 + R, S / 2 + R], fill=255)
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    im.paste(art, (0, 0), mask)
    ImageDraw.Draw(im).ellipse([S / 2 - R - ss, S / 2 - R - ss, S / 2 + R + ss, S / 2 + R + ss],
                               outline=INK + (255,), width=max(2, int(round(1.2 * ss))))
    im = im.resize((px, px), Image.LANCZOS)
    if air < 100:
        im.putalpha(im.getchannel("A").point(lambda v: int(v * air / 100)))
    return im


# --------------------------------------------------------------------------- countries
_SHAPES = None


def country_shapes():
    """The silhouette asset — built once, read by validate_story and the device."""
    global _SHAPES
    if _SHAPES is None:
        p = config.PKG / "assets" / "country_shapes.json"
        _SHAPES = json.loads(p.read_text()) if p.exists() else {}
    return _SHAPES


def _chaikin(pts, it=1):
    """One corner-cutting pass: the asset's simplified rings meet at hard angles, and a pen
    outline drawn from them shows every angle. This is the smoothing of a hand line, not a
    reshape — the silhouette stays recognisably the country."""
    for _ in range(it):
        out = []
        for i in range(len(pts)):
            p, q = pts[i], pts[(i + 1) % len(pts)]
            out.append((0.75 * p[0] + 0.25 * q[0], 0.75 * p[1] + 0.25 * q[1]))
            out.append((0.25 * p[0] + 0.75 * q[0], 0.25 * p[1] + 0.75 * q[1]))
        pts = out
    return pts


def country_art(code, cx, cy, max_w, max_h, pin=None):
    """The country's rings in world px, fitted into max_w × max_h around (cx, cy).

    The fit uses the LARGEST landmass only, and every ring whose centre sits within the frame is
    kept — so Denmark keeps its islands, Japan keeps its chain, and the United States does not
    shrink to fit Alaska into the picture.
    Returns (rings, pin_xy, box) or None when the asset has no such country.
    """
    d = country_shapes().get(str(code).upper())
    if not d or not d.get("rings"):
        return None
    main = d["rings"][0]
    xs = [p[0] / 100.0 for p in main]
    ys = [p[1] / 100.0 for p in main]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    lat_mid = (y0 + y1) / 2.0
    kx = max(0.15, math.cos(math.radians(lat_mid)))
    w, h = (x1 - x0) * kx, (y1 - y0)
    s = min(max_w / max(w, 1e-3), max_h / max(h, 1e-3))
    cxm, cym = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    rings, boxes = [], []
    for r in d["rings"]:
        rx = [p[0] / 100.0 for p in r]
        ry = [p[1] / 100.0 for p in r]
        rcx, rcy = (min(rx) + max(rx)) / 2.0, (min(ry) + max(ry)) / 2.0
        if abs((rcx - cxm) * kx) > w / 2.0 + 0.45 * w or abs(rcy - cym) > h / 2.0 + 0.45 * h:
            continue                                   # an exclave on the other side of the world
            # (the margin is a neighbour's reach, not a continent's: Alaska is out, islands in)
        pts = [((px / 100.0 - cxm) * kx * s + cx, (cym - py / 100.0) * s + cy) for px, py in r]
        if len(pts) >= 4 and s < 220:
            pts = _chaikin(pts, 1)
        rings.append(pts)
        boxes.append([min(p[0] for p in pts), min(p[1] for p in pts),
                      max(p[0] for p in pts), max(p[1] for p in pts)])
    if not rings:
        return None
    p = pin or d.get("pin")
    px, py = (p[0] / 100.0, p[1] / 100.0) if p else (cxm, cym)

    def T(pt):
        return ((pt[0] - cxm) * kx * s + cx, (cym - pt[1]) * s + cy)

    pxy = T((px, py))
    box = [min(b[0] for b in boxes), min(b[1] for b in boxes),
           max(b[2] for b in boxes), max(b[3] for b in boxes)]
    # an island can reach past the mainland's box (Bornholm, the Faeroes): fit the UNION box to
    # the band and centre it, so the whole silhouette sits inside and fills what it can
    w, h = max(1e-6, box[2] - box[0]), max(1e-6, box[3] - box[1])
    k = min(max_w / w, max_h / h)
    bx, by = (box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0

    def F(x, y):
        return (cx + (x - bx) * k, cy + (y - by) * k)

    rings = [[F(x, y) for x, y in r] for r in rings]
    pxy = F(pxy[0], pxy[1])
    box = [cx - w * k / 2.0, cy - h * k / 2.0, cx + w * k / 2.0, cy + h * k / 2.0]
    return rings, pxy, box


# --------------------------------------------------------------------------- text bookkeeping
class TextBudget:
    """Measures every string a frame draws and every box it claims, so the build can refuse
    overlapping labels and report the canvas text load (`text_qc`)."""

    def __init__(self, limits=None):
        self.limits = limits or TEXT_LIMITS
        self.frames, self.items, self.worst = 0, [], 0
        self.overlaps, self.outside, self.hits = [], [], []
        self.obstacle_n = 0
        self._cur, self._obs = [], []

    def reset(self):
        self.frames, self.items, self.worst = 0, [], 0
        self.overlaps, self.outside, self.hits = [], [], []
        self.obstacle_n = 0
        self._cur, self._obs = [], []

    def begin_frame(self):
        self._cur, self._obs = [], []

    def obstacle(self, what, box=None, c=None, r=None, allow=()):
        """Something DRAWN (a badge disc, a bar, a bubble, a crowd) that no string may sit on.
        `allow` names the text kinds that belong inside it (a number inside its own bubble)."""
        self.obstacle_n += 1
        self._obs.append({"what": what, "box": box, "c": c, "r": r, "allow": tuple(allow)})

    def box(self, xy, s, size, anchor="ls", tracking=0.0, kind="text"):
        f = D.font(F_LABEL if size < 40 else F_TITLE, max(4, int(round(size))))
        w = f.getlength(s) + tracking * max(0, len(s) - 1)
        h = size * (0.80 if kind == "number" else 1.16)
        x, y = xy
        if anchor[0] == "m":
            x -= w / 2
        elif anchor[0] == "r":
            x -= w
        if anchor[1] == "s":
            y -= size * (0.72 if kind == "number" else 0.80)
        elif anchor[1] == "m":
            y -= h / 2
        return [x, y, x + w, y + h]

    def add(self, s, box, t, kind="text"):
        s = str(s)
        if not s.strip():
            return
        n_words = len(s.split())
        self.items.append({"t": round(t, 2), "s": s, "words": n_words, "chars": len(s), "kind": kind})
        self._cur.append((s, box, kind))
        if n_words > self.limits["max_words"] or len(s) > self.limits["max_chars"]:
            self.outside.append({"t": round(t, 2), "why": "too long", "s": s})

    def end_frame(self, t):
        self.frames += 1
        self.worst = max(self.worst, len(self._cur))
        for k in range(len(self._cur)):
            for j in range(k + 1, len(self._cur)):
                if _overlap(self._cur[k][1], self._cur[j][1]):
                    self.overlaps.append({"t": round(t, 2), "a": self._cur[k][0],
                                          "b": self._cur[j][0]})
        for s, b, kind in self._cur:
            if b[0] < 20 or b[2] > W - 20 or b[1] < 36 or b[3] > 1524:
                self.outside.append({"t": round(t, 2), "why": "outside the safe box", "s": s,
                                     "box": [round(v) for v in b]})
            for o in self._obs:
                if kind in o["allow"]:
                    continue
                if _on_graphic(b, o):
                    self.hits.append({"t": round(t, 2), "s": s, "on": o["what"]})
        self._cur, self._obs = [], []

    def report(self):
        return {"pass": (not self.overlaps and not self.outside and not self.hits
                          and self.worst <= self.limits["max_items"]),
                "frames": self.frames, "max_items_per_frame": self.worst,
                "items": len(self.items), "obstacles": self.obstacle_n,
                "overlaps": self.overlaps[:8], "outside": self.outside[:8],
                "text_on_graphics": self.hits[:8], "limits": self.limits}


def _on_graphic(box, o, pad=3.0):
    """Does a text box touch a drawn object? Rect vs rect, or rect vs disc (real distance, so a
    label may sit in the corner of a badge's bounding box without being on it)."""
    if o.get("box"):
        return _overlap(box, o["box"], pad)
    if o.get("c"):
        cx, cy = o["c"]
        r = o.get("r") or 0.0
        nx = min(max(cx, box[0]), box[2])
        ny = min(max(cy, box[1]), box[3])
        return math.hypot(cx - nx, cy - ny) < r + pad
    return False


def _overlap(a, b, pad=2.0):
    return not (a[2] + pad <= b[0] or b[2] + pad <= a[0] or a[3] + pad <= b[1] or b[3] + pad <= a[1])


TEXT = TextBudget()


# --------------------------------------------------------------------------- painting
class Painter:
    def __init__(self, im, cam):
        self.im, self.cam = im, cam
        self.d = ImageDraw.Draw(im)

    def T(self, pt):
        return (self.cam.X(pt[0]), self.cam.Y(pt[1]))

    def fig(self, height, x, feet, color=INK, alpha=1.0, shape="person"):
        h = _snap_size(height * self.cam.z)
        sp = _person(h, color, max(0, min(100, int(round(alpha * 100)))), shape)
        put(self.im, sp, self.cam.X(x) - sp.width / 2, self.cam.Y(feet) - sp.height)
        return sp.height

    def line(self, p0, p1, color=INK, width=3, alpha=1.0):
        if alpha <= 0.004:
            return
        self.d.line([self.T(p0), self.T(p1)], fill=bc(color, alpha),
                    width=max(1, int(round(self.cam.L(width)))))

    def path(self, pts, color=INK, width=3, alpha=1.0, close=False):
        if alpha <= 0.004 or len(pts) < 2:
            return
        seq = [self.T(p) for p in pts] + ([self.T(pts[0])] if close else [])
        self.d.line(seq, fill=bc(color, alpha), width=max(1, int(round(self.cam.L(width)))),
                    joint="curve")

    def polygon(self, pts, color=MATTE, alpha=1.0):
        if alpha <= 0.004 or len(pts) < 3:
            return
        self.d.polygon([self.T(p) for p in pts], fill=bc(color, alpha))

    def rect(self, x0, y0, x1, y1, color=INK, alpha=1.0):
        if alpha <= 0.004:
            return
        a = self.T((x0, y0))
        b = self.T((x1, y1))
        self.d.rectangle([min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])],
                         fill=bc(color, alpha))

    def disc(self, x, y, r, color=INK, alpha=1.0):
        if alpha <= 0.004:
            return
        cx, cy, rr = self.cam.X(x), self.cam.Y(y), self.cam.L(r)
        self.d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=bc(color, alpha))

    def ring(self, x, y, r, color=RED, width=3, alpha=1.0, fill=None):
        if alpha <= 0.004:
            return
        cx, cy, rr = self.cam.X(x), self.cam.Y(y), max(1.0, self.cam.L(r))
        self.d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr],
                       fill=(bc(fill, alpha) if fill else None),
                       outline=bc(color, alpha), width=max(1, int(round(self.cam.L(width)))))

    def arc(self, x, y, r, a0, a1, color=INK, width=3, alpha=1.0):
        """A circular arc in world units; PIL angles (0 = east, clockwise, y down)."""
        if alpha <= 0.004:
            return
        cx, cy, rr = self.cam.X(x), self.cam.Y(y), max(1.0, self.cam.L(r))
        self.d.arc([cx - rr, cy - rr, cx + rr, cy + rr], a0, a1, fill=bc(color, alpha),
                   width=max(1, int(round(self.cam.L(width)))))

    def text(self, xy, s, size, color=INK, anchor="ms", alpha=1.0, t=0.0, kind="text",
             gate=True):
        if alpha <= 0.004:
            return
        f = D.font(F_TITLE if size >= 40 else F_LABEL, max(4, int(round(self.cam.L(size)))))
        px, py = self.cam.X(xy[0]), self.cam.Y(xy[1])
        self.d.text((px, py), s, font=f, fill=bc(color, alpha), anchor=anchor)
        if gate:
            TEXT.add(s, TEXT.box((px, py), s, self.cam.L(size), anchor, 0.0, kind), t, kind)

    def tracked(self, xy, s, size=26, color=GRAY, alpha=1.0, tracking=9, anchor="ms", t=0.0,
                gate=True, kind="label"):
        if alpha <= 0.004:
            return
        f = D.font(F_LABEL, max(4, int(round(self.cam.L(size)))))
        px, py = self.cam.X(xy[0]), self.cam.Y(xy[1])
        tr = self.cam.L(tracking)
        a = anchor
        if a[0] == "r":                     # D.tracked centres or left-aligns; right-align here
            total = sum(f.getlength(c) for c in s) + tr * max(0, len(s) - 1)
            px, a = px - total, "l" + a[1]
        D.tracked(self.d, (px, py), s, f, bc(color, alpha), tracking=tr, anchor=a)
        if gate:
            TEXT.add(s, TEXT.box((px, py), s, self.cam.L(size), a, tr), t, kind)

    def outline(self, x0, y0, x1, y1, color=INK, width=2.5, alpha=1.0):
        if alpha <= 0.004:
            return
        a = self.T((x0, y0))
        b = self.T((x1, y1))
        self.d.rectangle([min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])],
                         outline=bc(color, alpha), width=max(1, int(round(self.cam.L(width)))))

    def screen_box(self, x0, y0, x1, y1):
        """A world rectangle as the screen rectangle it becomes under this camera."""
        return [self.cam.X(x0), self.cam.Y(y0), self.cam.X(x1), self.cam.Y(y1)]

    def glyph(self, px, x, feet, color=INK, alpha=1.0, shape="person"):
        h = max(8, int(round(px)))
        sp = _person(h, color, max(0, min(100, int(round(alpha * 100)))), shape)
        put(self.im, sp, self.cam.X(x) - sp.width / 2, self.cam.Y(feet) - sp.height)

    def badge(self, x, y, code, d=FLAG_D, alpha=1.0, gate=True, obstacle=True):
        """A country badge: a cached disc of the flag at the nearest even pixel size."""
        if not code or alpha <= 0.02:
            return
        px = max(10, int(round(self.cam.L(d) / 2.0)) * 2)
        sp = flag_badge(str(code).upper(), px, max(0, min(100, int(round(alpha * 100)))))
        cx, cy = self.cam.X(x), self.cam.Y(y)
        put(self.im, sp, cx - sp.width / 2, cy - sp.height / 2)
        if gate and obstacle:
            TEXT.obstacle("badge", c=(cx, cy), r=sp.width / 2.0 + 2)


def label_row_geom(x, y_base, text, size=SUB_SIZE, flag=None, d=FLAG_D, gap=FLAG_GAP,
                   track=SUB_TRACK):
    """Where a name row sits: the measured width of the tracked string, the badge to its left,
    the row centred on x."""
    f = D.font(F_LABEL, max(4, int(round(size))))
    tw = f.getlength(text) + track * max(0, len(text) - 1)
    row_w = tw + ((d + gap) if flag else 0.0)
    left = x - row_w / 2.0
    g = {"text": text, "size": size, "x": x, "y": y_base, "text_w": round(tw, 1),
         "row_w": round(row_w, 1), "text_x": left,
         "row": [left, y_base - size * 0.80, left + row_w, y_base + size * 0.20]}
    if flag:
        g["text_x"] = left + d + gap
        g["badge"] = {"c": [left + d / 2.0, y_base - size * 0.34], "d": d, "code": flag}
    return g


def label_row(p, x, y_base, text, size=SUB_SIZE, color=MID, alpha=1.0, t=0.0,
              flag=None, d=FLAG_D, gap=FLAG_GAP, track=SUB_TRACK, gate=True, obstacle=True):
    """Draw a name row — [flag badge] COUNTRY — centred on x."""
    if alpha <= 0.02 or not text:
        return None
    g = label_row_geom(x, y_base, text, size, flag, d, gap, track)
    if flag:
        p.badge(g["badge"]["c"][0], g["badge"]["c"][1], flag, d, alpha, gate, obstacle)
    p.tracked((g["text_x"], y_base), text, size, color, alpha * 0.95, track, "ls", t, gate)
    return g


# --------------------------------------------------------------------------- geometry
# The layout is declared, not just drawn: `layout_check` proves each station fits (before a
# frame is rendered) and `station_geometry` describes the exact boxes on screen, so the encoded
# mp4 can be checked against numbers instead of against an eye.
def _scr(box, cam):
    x0, y0, x1, y1 = box
    return [round(cam.X(x0), 1), round(cam.Y(y0), 1), round(cam.X(x1), 1), round(cam.Y(y1), 1)]


def _text_scr(x, y_base, s, size, cam, anchor="ms", kind="number"):
    return [round(v, 1) for v in TEXT.box((cam.X(x), cam.Y(y_base)), s, cam.L(size), anchor,
                                          0.0, kind)]


# ---------------------------------------------------------------- grid_100
def field_layout(n, x):
    """Grid positions for n figures: a 10-wide field fills the art band between the name row and
    the rail, and a small field is centred in it rather than hanging under the name."""
    if n <= 12:
        cols = n
        h = 170
        pitch = 88 if n > 6 else 108
    else:
        cols = 10 if n >= 80 else (8 if n >= 40 else 6)
        h = 46 if n >= 80 else (54 if n >= 40 else 58)
        pitch = 90 if n >= 80 else 92
    rows = int(math.ceil(n / cols))
    band_top = 820 if n >= 80 else ART_TOP
    row_pitch = min(78, (ART_BOTTOM - band_top - h) / max(1, rows - 1)) if rows > 1 else 0
    band = (rows - 1) * row_pitch + h
    top = band_top + max(0.0, (ART_BOTTOM - band_top - band) / 2.0)
    top = max(top, LABEL_BOTTOM + 8)
    left = x - (cols - 1) * pitch / 2
    return [{"x": left + (i % cols) * pitch, "feet": top + h + (i // cols) * row_pitch, "h": h}
            for i in range(n)]


def crowd_box(cells):
    return [min(c["x"] for c in cells) - 24, min(c["feet"] - c["h"] for c in cells) - 8,
            max(c["x"] for c in cells) + 24, max(c["feet"] for c in cells) + 8]


# ---------------------------------------------------------------- hbar_compare
HBAR_X0, HBAR_X1 = BAR_X0, BAR_X1


def hbar_rows(bt):
    """(label, val, flag, is_key) — the comparison rows first, this beat's own row last."""
    rows = [(c["label"], c["val"], c["flag"], False) for c in bt.comp]
    rows.append((bt.sub_label, bt.own_val, bt.flag, True))
    return rows[:3]


def hbar_layout(bt, x=None):
    """Two or three full-width bars on the station's own centre: screen x 96-984 became world
    x-444 .. x+444. A row is its name above a bar that grows from the left edge to its share."""
    x = bt.x if x is None else x
    x0, x1 = x + (HBAR_X0 - W / 2.0), x + (HBAR_X1 - W / 2.0)
    rows = hbar_rows(bt)
    pitch = BAR_H + BAR_LABEL_H + BAR_ROW_GAP
    block = len(rows) * pitch - BAR_ROW_GAP
    top = ART_TOP + max(0.0, (ART_BOTTOM - ART_TOP - block) / 2.0)
    out = []
    for k, (label, val, flag, key) in enumerate(rows):
        y = top + k * pitch                       # baseline of the row's name
        out.append({"label": label, "val": val, "flag": flag, "key": key,
                    "label_y": y, "bar": [x0, y + 16, x1, y + 16 + BAR_H],
                    "w": (x1 - x0) * max(0.0, min(100, val)) / 100.0})
    return out


def balance_layout(bt, x=None):
    """Where the beam ends up: heavier side lower, at most TILT_MAX, the own side on the right."""
    rows = hbar_rows(bt)
    x = bt.x if x is None else x
    own = rows[-1]
    other = rows[0] if len(rows) > 1 else ("", 0, None, False)
    o, v = own[1], other[1]
    span = max(1, max(o, v))
    a = math.radians(TILT_MAX) * max(-1.0, min(1.0, (o - v) / float(span) * 1.6))
    px, py, half = x, PIVOT_Y, BEAM_HALF
    lx, ly = px - half * math.cos(a), py - half * math.sin(a)
    rx, ry = px + half * math.cos(a), py + half * math.sin(a)
    return {"angle": a, "pivot": (px, py), "left": (lx, ly), "right": (rx, ry),
            "own": own, "other": other, "rows": rows}


# ---------------------------------------------------------------- bubble_pack
def bubble_layout(bt, x=None):
    rows = hbar_rows(bt)
    x = bt.x if x is None else x
    own = rows[-1]
    others = rows[:-1]
    vmax = max([r[1] for r in rows] + [1])
    key_r = BUBBLE_R
    key_c = (x + 118, BUBBLE_KEY_C[1])
    out = [{"label": own[0], "val": own[1], "flag": own[2], "key": True,
            "c": key_c, "r": key_r * math.sqrt(max(0.0, own[1]) / vmax)}]
    for k, (label, val, flag, _) in enumerate(others):
        r = key_r * math.sqrt(max(0.0, val) / vmax)
        cx, cy = x - 250 - 40 * k, BUBBLE_KEY_C[1] + 130 + 30 * k
        out.append({"label": label, "val": val, "flag": flag, "key": False, "c": (cx, cy),
                    "r": r})
    # keep the smaller bubbles clear of the big one
    for i in range(1, len(out)):
        b, k = out[i], out[0]
        dx, dy = b["c"][0] - k["c"][0], b["c"][1] - k["c"][1]
        need = b["r"] + k["r"] + 26
        d = math.hypot(dx, dy)
        if d < need and d > 1e-6:
            b["c"] = (k["c"][0] + dx / d * need, k["c"][1] + dy / d * need)
    return out


# ---------------------------------------------------------------- arc_gauge
def gauge_layout(bt, x=None):
    """The half circle: its scale, every tick, and where the needle starts and lands.

    Angles are PIL's (0 = east, clockwise, y down): a half circle over the art band runs from
    180 (left) over the top to 360 (right), so `min` sits at the left end and `max` at the right.
    """
    g = bt.gauge
    x = bt.x if x is None else x
    cx, cy, R = x, float(GAUGE_CY), float(GAUGE_R)
    lo, hi = g["min"], g["max"]
    span = max(1e-9, hi - lo)

    def ang(v):
        return 180.0 + 180.0 * (float(v) - lo) / span

    def pt(v, r):
        a = math.radians(ang(v))
        return (cx + r * math.cos(a), cy + r * math.sin(a))

    ticks = []
    steps = int(round(span / g["minor"]))
    for k in range(steps + 1):
        v = lo + k * g["minor"]
        q = (v - lo) / g["major"]
        major = abs(q - round(q)) < 1e-6
        ticks.append({"v": v, "a": ang(v), "major": major,
                      "r1": R + (GAUGE_TICK_MAJOR if major else GAUGE_TICK_MINOR)})
    labels = [{"role": "lo", "v": lo, "text": label_fmt(lo, bt.num_label),
               "pt": pt(lo, R + GAUGE_END_LABEL_R), "size": 30},
              {"role": "hi", "v": hi, "text": label_fmt(hi, bt.num_label),
               "pt": pt(hi, R + GAUGE_END_LABEL_R), "size": 30}]
    prev, val = g["prev"], g["value"]
    if min(abs(prev - lo), abs(prev - hi)) > 0.10 * span:
        labels.append({"role": "prev", "v": prev, "text": label_fmt(prev, bt.num_label),
                       "pt": pt(prev, R + 40), "size": 26})
    box = [cx - R - 30, cy - R - GAUGE_TICK_MAJOR - 8, cx + R + 30, cy + 40]
    for lab in labels:                     # end labels sit outside the circle: widen the box
        w = 0.62 * lab["size"] * max(1, len(lab["text"]))
        box[0] = min(box[0], lab["pt"][0] - w / 2)
        box[2] = max(box[2], lab["pt"][0] + w / 2)
        box[3] = max(box[3], lab["pt"][1] + lab["size"] * 0.5)
    return {"c": (cx, cy), "r": R, "lo": lo, "hi": hi, "value": val, "prev": prev,
            "angle": ang(val), "prev_angle": ang(prev), "ticks": ticks, "labels": labels,
            "pt": pt, "box": box}


# ---------------------------------------------------------------- trend_line
def trend_layout(bt, x=None):
    """The time axis, its year ticks, and the polyline drawn along it (world px)."""
    t = bt.trend
    x = bt.x if x is None else x
    x0, x1 = x + TREND_DX0, x + TREND_DX1
    years = [p[0] for p in t["points"]]
    y0, y1 = years[0], years[-1]
    spanx = max(1e-9, y1 - y0)
    lo, hi = t["min"], t["max"]
    spanv = max(1e-9, hi - lo)

    def X(yr):
        return x0 + (float(yr) - y0) / spanx * (x1 - x0)

    def Y(v):
        return TREND_AXIS_Y - (float(v) - lo) / spanv * (TREND_AXIS_Y - TREND_TOP)

    pts = [(X(yr), Y(v)) for yr, v in t["points"]]
    ticks = [{"year": yr, "x": X(yr)} for yr in t["years"]]
    start_text = label_fmt(t["start"], bt.num_label)
    # the start value sits just above the line's first stretch — the line rises under it, so the
    # anchor is measured against the highest the line gets inside the label's own width
    lw = D.font(F_LABEL, 30).getlength(start_text)
    lx = pts[0][0] + 10
    seg = [y for x, y in (pts[0],) + tuple(_poly_point(pts, i / 240.0) for i in range(241))
           if lx - 2 <= x <= lx + lw + 2]
    lab_y = min(seg or [pts[0][1]]) - 26
    if lab_y - 24 < ART_TOP + 2:
        lab_y = (min(seg or [pts[0][1]])) + 56
    return {"axis": [(x0, TREND_AXIS_Y), (x1, TREND_AXIS_Y)], "points": pts,
            "ticks": ticks, "start": pts[0], "end": pts[-1],
            "start_text": start_text, "start_pt": (lx, lab_y),
            "box": [x0 - 8, TREND_TOP - 34, x1 + 8, TREND_AXIS_Y + TREND_LABEL_DY + 12]}


def span_layout(bt, x=None):
    """The year ruler, its ticks, and every interval laid on it at its real length.

    One scale for the whole canvas: `X(year)` maps a value to the ruler, so a 10-year span and a
    2-year span are 5x apart on the page, not merely labelled that way. The rows arrive nearest
    the ruler first, which puts this beat's own span against the ticks it is read with.
    """
    S = bt.span
    x = bt.x if x is None else x
    x0, x1 = x + SPAN_DX0, x + SPAN_DX1
    lo, hi = S["min"], S["max"]
    total = max(1e-9, hi - lo)

    def X(v):
        return x0 + (float(v) - lo) / total * (x1 - x0)

    steps = int(round(total / S["minor"]))
    ticks = []
    for k in range(steps + 1):
        v = lo + k * S["minor"]
        q = (v - lo) / S["major"]
        ticks.append({"v": v, "x": X(v), "pos": (v - lo) / total,
                      "major": abs(q - round(q)) < 1e-6})
    labels = [{"v": t["v"], "x": t["x"], "pos": t["pos"],
               "text": f"{int(round(t['v']))}"} for t in ticks if t["major"]]
    rows = []
    for k, r in enumerate(S["rows"]):
        y0 = float(SPAN_ROW_Y[min(k, len(SPAN_ROW_Y) - 1)])
        rows.append({"label": r["label"], "from": r["from"], "to": r["to"], "key": r["key"],
                     "x0": X(r["from"]), "x1": X(r["to"]), "y0": y0, "y1": y0 + SPAN_BAR_H,
                     "name_pt": (X(r["from"]), y0 - SPAN_ROW_NAME_DY)})
    top = min(r["y0"] for r in rows) - SPAN_ROW_NAME_DY - 26
    return {"x0": x0, "x1": x1, "lo": lo, "hi": hi, "ay": SPAN_AXIS_Y, "X": X,
            "ticks": ticks, "labels": labels, "rows": rows,
            "value": S["value"], "start": S["start"],
            "box": [x0 - 12, top - 6, x1 + 12, SPAN_AXIS_Y + SPAN_LABEL_DY + 10]}


# ---------------------------------------------------------------- country_silhouette + link
def link_layout(bt, x=None):
    """Two silhouettes and the dashed flow between them.

    The source keeps the left half of the band, the destination the right, and the arrow leaves
    the source's right edge and lands `gap` px in front of the destination — in whitespace, not
    on the drawing. The curve is a quadratic; its bulge is pushed to the emptier side of the
    chord and clamped so the whole stroke stays inside the art band.
    """
    if not bt.links:
        return None
    l = bt.links[0]
    x = bt.x if x is None else x
    cy = (ART_TOP + ART_BOTTOM) / 2.0
    src = country_art(bt.flag, x - 232, cy + 10, 400, 420, bt.pin)
    dst = country_art(l["flag"], x + 292, cy - 6, 300, 300, l["pin"])
    if not src or not dst:
        return None
    srings, (spx, spy), sbox = src
    drings, (dpx, dpy), dbox = dst
    sh = max(1e-6, sbox[3] - sbox[1])
    dh = max(1e-6, dbox[3] - dbox[1])
    sx = sbox[2] + 6.0
    sy = min(max(spy, sbox[1] + 0.22 * sh), sbox[3] - 0.22 * sh)
    ex = dbox[0] - l["gap"]
    eyc = dpy if l["pin"] else (dbox[1] + dbox[3]) / 2.0
    ey = min(max(eyc, dbox[1] + 0.28 * dh), dbox[3] - 0.28 * dh)
    dx, dy = ex - sx, ey - sy
    dist = math.hypot(dx, dy)
    if dist < 12:
        return None
    nx, ny = -dy / dist, dx / dist
    if ny > 0:
        nx, ny = -nx, -ny                    # bulge upward: the emptier side of a rising flow
    bulge = l["curve"] * dist
    mx, my = (sx + ex) / 2.0, (sy + ey) / 2.0
    ctrl = (mx + nx * bulge, my + ny * bulge)
    # the control point cannot put the stroke above the band (the curve's top is 0.5*ctrl + 0.25
    # of each end) or outside the station's own band. The band is expressed around the station's
    # centre: clamping to 40..W-40 was clamping WORLD x to a SCREEN width, so every flow after
    # station 0 was dragged thousands of pixels to the left of the frame (found in ep02, 2026-11-19)
    need = (ART_TOP + 12 - 0.25 * (sy + ey)) / 0.5
    ctrl = (min(max(ctrl[0], x - 470.0), x + 470.0), max(ctrl[1], need))
    pts = []
    for i in range(25):
        u = i / 24.0
        a, b, c = (1 - u) ** 2, 2 * (1 - u) * u, u * u
        pts.append((a * sx + b * ctrl[0] + c * ex, a * sy + b * ctrl[1] + c * ey))
    lab_h = 52 if l["label"] else 0
    box = [min(sbox[0], dbox[0], min(p[0] for p in pts)), ART_TOP,
           max(sbox[2], dbox[2], max(p[0] for p in pts)), max(sbox[3], dbox[3]) + lab_h]
    return {"src": {"rings": srings, "pin": (spx, spy), "box": sbox},
            "dst": {"rings": drings, "pin": (dpx, dpy) if l["pin"] else None, "box": dbox},
            "start": (sx, sy), "end": (ex, ey), "ctrl": ctrl, "pts": pts,
            "label": l["label"], "flag": l["flag"], "gap": l["gap"], "box": box}


# ---------------------------------------------------------------- per-device art & number
# The five drawing devices (owner-approved set): every number below is derived from the beat's
# `dev` block, never authored in the story, so the same code draws 8 of 100, 3 of 40 and 1 of 9.
def _arc_pts(cx, cy, r, a0, a1, n=140):
    return [(cx + r * math.cos(a0 + (a1 - a0) * k / n),
             cy + r * math.sin(a0 + (a1 - a0) * k / n)) for k in range(n + 1)]


def _seg(u, a, b):
    """Eased 0-1 progress of `u` through the stage window [a, b] of one sentence."""
    return smoother((u - a) / max(1e-6, b - a))


def _cap_angle(f):
    """Central angle of a circular cap whose area is `f` of the disc: f = (theta - sin theta)/2pi."""
    f = min(max(float(f), 0.006), 0.5)
    lo, hi = 1e-4, 2 * math.pi - 1e-4
    for _ in range(80):
        mid = (lo + hi) / 2.0
        if (mid - math.sin(mid)) / (2 * math.pi) < f:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def xray_layout(bt, x=None):
    """A disc with its cap: the cap's area is `part / of` of the disc, solved from the chord."""
    x = bt.x if x is None else x
    P = bt.dev
    R = XRAY_R
    cx, cy = x - 88.0, 1100.0
    share = max(0.006, min(0.5, float(P["part"]) / max(1e-9, float(P["of"]))))
    half = _cap_angle(share) / 2.0
    depth = R * (1.0 - math.cos(half))
    chx = cx + R * math.cos(half)
    return {"c": (cx, cy), "R": R, "half": half, "depth": depth,
            "body": _arc_pts(cx, cy, R, half, 2 * math.pi - half, 150),
            "cap": _arc_pts(cx, cy, R, -half, half, 40),
            "c_top": (chx, cy - R * math.sin(half)),
            "c_bot": (chx, cy + R * math.sin(half)),
            "slide": depth + 15.0,
            "box": [cx - R - 8, cy - R - 8, cx + R + depth + 24, cy + R + 8]}


def loupe_layout(bt, x=None):
    """A field on its seats, the found item, and the lens that clears the paper around it."""
    x = bt.x if x is None else x
    P = bt.dev
    n, cols = int(P["field_n"]), int(P["cols"])
    rows = int(math.ceil(n / float(cols)))
    pitch = float(P["pitch"])
    fit = min((ART_BOTTOM - ART_TOP - 40) / max(1.0, (rows - 1) * pitch),
              (980.0 - 100.0) / max(1.0, (cols - 1) * pitch), 1.0)
    pitch *= fit
    lr = float(P["lens_r"])
    w, hh = (cols - 1) * pitch, (rows - 1) * pitch
    x0 = x - w / 2.0
    y0 = (ART_TOP + ART_BOTTOM) / 2.0 - hh / 2.0
    hi = int(P["highlight_idx"])
    row, col = divmod(hi, cols)
    hx, hy = x0 + col * pitch, y0 + row * pitch
    # the lens is the device's own frame: it has to sit between the name row and the rail
    shift = 0.0
    if hy - lr < LABEL_BOTTOM + 8:
        shift = (LABEL_BOTTOM + 8) - (hy - lr)
    elif hy + lr > ART_BOTTOM - 8:
        shift = (ART_BOTTOM - 8) - (hy + lr)
    y0 += shift
    hy += shift
    box = [min(x0 - 22, hx - lr - 6), min(y0 - 20, hy - lr - 6),
           max(x0 + w + 22, hx + lr + 6), max(y0 + hh + 22, hy + lr + 6)]
    return {"pitch": pitch, "cols": cols, "rows": rows, "n": n, "x0": x0, "y0": y0,
            "hx": hx, "hy": hy, "lens_r": lr, "idx": hi,
            "field_shape": P["field_shape"], "zoom_shape": P["zoom_shape"], "box": box}


def stack_layout(bt, x=None):
    """A reference block on the left and a tower on the right, both standing on one ground line."""
    x = bt.x if x is None else x
    P = bt.dev
    n, ref = int(P["floors"]), int(P["ref_floors"])
    bw, gap = float(P["block_w"]), float(P["gap"])
    bh = (STACK_GROUND - 6 - ART_TOP - 4 - (n - 1) * gap) / float(n)
    bh = max(STACK_BLOCK[0], min(STACK_BLOCK[1], bh))
    sx, rx = x + 222.0, x - 240.0
    top = STACK_GROUND - n * bh - (n - 1) * gap
    rtop = STACK_GROUND - ref * bh - (ref - 1) * gap
    return {"ground": STACK_GROUND, "sx": sx, "rx": rx, "bw": bw, "bh": bh, "gap": gap,
            "floors": n, "ref": ref, "top": top, "ref_top": rtop,
            "box": [rx - bw / 2 - 4, min(top, rtop) - 4, sx + bw / 2 + 4, STACK_GROUND + 6]}


def branch_layout(bt, x=None):
    """One root, then `branch` children per node down to `levels`, each level a row."""
    x = bt.x if x is None else x
    P = bt.dev
    B, L = int(P["branch"]), int(P["levels"])
    root = (float(x), BRANCH_YS[0])
    lvl = [[root]]
    for d in range(1, L + 1):
        cnt = B ** d
        spread = 470.0 if d == 1 else 820.0
        lvl.append([(x + (j - (cnt - 1) / 2.0) * (spread / max(1, cnt - 1)), BRANCH_YS[d])
                    for j in range(cnt)])
    xs = [p[0] for row in lvl for p in row]
    box = [min(xs) - 50, 878.0, max(xs) + 50, BRANCH_YS[L] + 50]
    return {"root": root, "levels": lvl, "branch": B, "depth": L,
            "nodes": B ** L, "box": box}


def _tilt_weight(v, vmax):
    """A weight's height: proportional to the cube root of its value, so 1 against 100 reads."""
    return 34.0 + 62.0 * (max(0.0, float(v)) / max(1e-9, float(vmax))) ** 0.35


def tilt_layout(bt, x=None):
    """A beam on a stand, one pan under each end, tilting to the heavier side."""
    x = bt.x if x is None else x
    P = bt.dev
    lv, rv = float(P["left_val"]), float(P["right_val"])
    deg = TILT_MAX_D * (rv - lv) / max(1e-6, rv + lv)
    ang = math.radians(deg)
    px, py, half = float(x), 1000.0, TILT_HALF
    lx, ly = px - half * math.cos(ang), py - half * math.sin(ang)
    rx, ry = px + half * math.cos(ang), py + half * math.sin(ang)
    hl = _tilt_weight(lv, max(lv, rv))
    hr = _tilt_weight(rv, max(lv, rv))
    box = [px - half - 86, min(ly, ry) - 66, px + half + 86, 1292.0]
    return {"pivot": (px, py), "half": half, "left": (lx, ly), "right": (rx, ry),
            "deg": deg, "hl": hl, "hr": hr, "box": box,
            "left_val": lv, "right_val": rv,
            "left_label": P["left_label"], "right_label": P["right_label"]}


def _dev_layout(bt, x=None):
    if bt.device == "xray_slice":
        return xray_layout(bt, x)
    if bt.device == "loupe_zoom":
        return loupe_layout(bt, x)
    if bt.device == "block_stack":
        return stack_layout(bt, x)
    if bt.device == "branch_ripple":
        return branch_layout(bt, x)
    if bt.device == "tilt_balance":
        return tilt_layout(bt, x)
    if bt.device == "sketch_prop":
        return sketch_layout(bt, x)
    return None


def sketch_layout(bt, x=None):
    """The subject's primitives, built once per beat and only shifted for another station x.

    The map preset asks the engine's own `country_art` for the silhouette, so `sketch_prop` and
    `country_silhouette` draw the same asset — the map is never a redrawn approximation.
    """
    x = bt.x if x is None else x
    P = bt.dev
    if getattr(bt, "_sk", None) is None:
        if P["preset"] == "custom":
            prims = SK.expand(list(P["prims"]))
        elif P["preset"] == "map_to_subject":
            a = country_art(P["flag"], MAP_CX, MAP_CY, MAP_W, MAP_H, bt.pin)
            if not a:
                prims = []
            else:
                rings, pin_xy, _ = a
                prims = SK.expand(SK.preset_prims("map_to_subject", P, rings, pin_xy))
        else:
            prims = SK.expand(SK.preset_prims(P["preset"], P))
        bt._sk = SK.layout(prims)
    L = bt._sk
    # the primitives are in the station frame (0 = the station's own centre), so a station at x
    # is the drawing at 0 shifted by x — the same shift `SK.draw(ox=x)` applies to the strokes
    bx = L["box"]
    return {"preset": P["preset"], "prims": L["prims"],
            "box": [bx[0] + x, bx[1], bx[2] + x, bx[3]],
            "texts": [{"s": tx["s"],
                       "box": [tx["box"][0] + x, tx["box"][1],
                               tx["box"][2] + x, tx["box"][3]]} for tx in L["texts"]]}


def art_top(bt):
    if bt.device == "scale_balance":
        return 660
    if bt.device == "bubble_pack":
        return 600
    return ART_TOP


def number_slot(bt):
    """(x, y_base, size) of the number this beat is about — where the eye must land first."""
    if bt.device in DRAW_DEVICES:
        return (bt.x, NUM_Y, 186)
    if bt.device == "scale_balance":
        L = balance_layout(bt)
        return (L["right"][0], L["right"][1] - 96, 112)
    if bt.device == "bubble_pack":
        B = bubble_layout(bt)[0]
        return (B["c"][0], B["c"][1] + 26, max(34, min(84, int(B["r"] * 0.50))))
    if bt.device in ("arc_gauge", "trend_line", "year_span"):
        return (bt.x, NUM_Y, 172)
    if bt.device == "country_silhouette":
        return (bt.x, NUM_Y, 170)
    return (bt.x, NUM_Y, 180 if bt.device == "hbar_compare" else 186)


def _solo_label_geo(x, y_base, text, size, cam, anchor="ms", kind="label"):
    """A single centred/tracked string's box, in the same shape the name rows use."""
    f = D.font(F_LABEL if size < 40 else F_TITLE, max(4, int(round(size))))
    w = f.getlength(text)
    x0 = x - (w if anchor[0] == "r" else (w / 2.0 if anchor[0] == "m" else 0.0))
    row = [x0, y_base - size * 0.80, x0 + w, y_base + size * 0.20]
    box = _text_scr(x, y_base, text, size, cam, anchor, kind)
    return {"text": text, "size": size, "x": x, "y": y_base, "text_w": round(w, 1),
            "row_w": round(w, 1), "text_x": x0, "row": row, "box": box,
            "text_box": box, "size_px": round(cam.L(size), 2), "badge": None}


def station_geometry(bt, cam, t):
    """Where this station is on screen at time t — the numbers the verification tool measures."""
    out = {"i": bt.i, "device": bt.device, "mode": bt.mode, "n": bt.n, "x": bt.x,
           "cam": [round(cam.cx, 1), round(cam.z, 4)], "t": round(t, 3),
           "number_size": round(cam.L(number_slot(bt)[2]), 1)}
    nx, ny, _ = number_slot(bt)
    # the build log only declares a number where the film actually draws one: before the count
    # starts the canvas carries none, so the verifier must not measure a box that is empty by design
    out["number"] = (_text_scr(nx, ny, label_format(int(round(bt.count_at(t))), bt.num_label)
                              if bt.target is not None else bt.num_label, number_slot(bt)[2], cam)
                     if (t >= bt.num_in + NUMBER_IN and
                         not (bt.v_start == 0 and bt.target is not None and
                              int(round(bt.count_at(t))) < 1)) else None)

    labels = []
    if bt.device == "grid_100":
        if bt.sub_label:
            g = label_row_geom(bt.x, LABEL_Y, bt.sub_label, SUB_SIZE, bt.flag)
            labels.append(("main", g))
        out["art"] = _scr(crowd_box(field_layout(bt.n, bt.x)), cam)
    elif bt.device == "country_silhouette":
        if bt.links:
            L = link_layout(bt)
            if L:
                out["art"] = _scr(L["box"], cam)
                out["silhouette"] = _scr(L["src"]["box"], cam)
                out["destination"] = _scr(L["dst"]["box"], cam)
                out["flow"] = {"start": [round(cam.X(L["start"][0]), 1),
                                          round(cam.Y(L["start"][1]), 1)],
                               "end": [round(cam.X(L["end"][0]), 1),
                                       round(cam.Y(L["end"][1]), 1)],
                               "pts": [[round(cam.X(q[0]), 1), round(cam.Y(q[1]), 1)]
                                       for q in L["pts"]],
                               "gap_px": round(cam.L(L["gap"]), 1),
                               "progress": round(bt.prog(t), 3)}
                out["pin"] = [round(cam.X(L["src"]["pin"][0]), 1),
                              round(cam.Y(L["src"]["pin"][1]), 1)]
                if L["label"]:
                    dcx = (L["dst"]["box"][0] + L["dst"]["box"][2]) / 2.0
                    g = label_row_geom(dcx, L["dst"]["box"][3] + 40, L["label"], 26,
                                       L["flag"], 40, 12, 5)
                    labels.append(("destination", g))
            if bt.sub_label:
                g = label_row_geom(bt.x, LABEL_Y, bt.sub_label, SUB_SIZE, bt.flag)
                labels.append(("main", g))
        else:
            a = country_art(bt.flag, bt.x, (ART_TOP + ART_BOTTOM) / 2.0, 820,
                            ART_BOTTOM - ART_TOP, bt.pin)
            if a:
                rings, pxy, box = a
                out["art"] = _scr(box, cam)
                out["pin"] = [round(cam.X(pxy[0]), 1), round(cam.Y(pxy[1]), 1)]
            if bt.sub_label:
                g = label_row_geom(bt.x, LABEL_Y, bt.sub_label, SUB_SIZE, bt.flag)
                labels.append(("main", g))
    elif bt.device == "arc_gauge":
        L = gauge_layout(bt)
        out["art"] = _scr(L["box"], cam)
        v = bt.count_at(t)

        def gp(val, r):
            p0 = L["pt"](val, r)
            return [round(cam.X(p0[0]), 1), round(cam.Y(p0[1]), 1)]

        out["gauge"] = {"c": [round(cam.X(L["c"][0]), 1), round(cam.Y(L["c"][1]), 1)],
                        "r": round(cam.L(L["r"]), 1),
                        "lo": L["lo"], "hi": L["hi"], "value": L["value"],
                        "prev": L["prev"], "now": round(float(v), 3),
                        "angle": round(L["angle"], 2), "prev_angle": round(L["prev_angle"], 2),
                        "needle": [round(cam.X(L["c"][0]), 1), round(cam.Y(L["c"][1]), 1)]
                                  + gp(v, L["r"] - 34),
                        "dot": gp(L["value"], L["r"]), "ticks": len(L["ticks"])}
        for lab in L["labels"]:
            labels.append(("gauge_" + lab["role"],
                           _solo_label_geo(lab["pt"][0], lab["pt"][1], lab["text"], lab["size"], cam)))
        if bt.sub_label:
            g = label_row_geom(bt.x, LABEL_Y, bt.sub_label, SUB_SIZE, bt.flag)
            labels.append(("main", g))
    elif bt.device == "year_span":
        L = span_layout(bt)
        out["art"] = _scr(L["box"], cam)
        caps = [(round(cam.X(L["X"](max(r["from"], min(r["to"], bt.count_at(t))))), 1),
                 round(cam.Y(r["y1"] + 11), 1)) for r in L["rows"] if r["key"]]
        out["span"] = {"axis": [[round(cam.X(L["x0"]), 1), round(cam.Y(L["ay"]), 1)],
                                [round(cam.X(L["x1"]), 1), round(cam.Y(L["ay"]), 1)]],
                        "lo": L["lo"], "hi": L["hi"], "value": L["value"],
                        "now": round(float(bt.count_at(t)), 3),
                        "progress": round(bt.prog(t), 3), "ticks": len(L["ticks"]),
                        "cap": caps[0] if caps else None,
                        "rows": [{"label": r["label"], "from": r["from"], "to": r["to"],
                                  "key": r["key"], "w_px": round(cam.L(r["x1"] - r["x0"]), 1),
                                  # the ink a key span carries at THIS time: it grows with the count
                                  "w_now": round(cam.L((L["X"](max(r["from"], min(r["to"], bt.count_at(t))))
                                                        - r["x0"]) if r["key"] else (r["x1"] - r["x0"])), 1),
                                  "box": _scr([r["x0"], r["y0"], r["x1"], r["y1"]], cam)}
                                 for r in L["rows"]]}
        for k, lab in enumerate(L["labels"]):
            labels.append((f"year{k}", _solo_label_geo(lab["x"], L["ay"] + SPAN_LABEL_DY,
                                                       lab["text"], 26, cam)))
        for r in L["rows"]:
            if r["label"]:
                labels.append((("key" if r["key"] else "span") + str(int(r["from"])),
                               _solo_label_geo(r["name_pt"][0], r["name_pt"][1],
                                               r["label"].upper(), 24, cam, "ls")))
        if bt.sub_label:
            g = label_row_geom(bt.x, LABEL_Y, bt.sub_label, SUB_SIZE, bt.flag)
            labels.append(("main", g))
    elif bt.device == "trend_line":
        L = trend_layout(bt)
        out["art"] = _scr(L["box"], cam)
        out["trend"] = {"axis": [[round(cam.X(a), 1), round(cam.Y(b), 1)] for a, b in L["axis"]],
                        "points": [[round(cam.X(x), 1), round(cam.Y(y), 1)] for x, y in L["points"]],
                        "start": [round(cam.X(L["start"][0]), 1),
                                  round(cam.Y(L["start"][1]), 1)],
                        "end": [round(cam.X(L["end"][0]), 1), round(cam.Y(L["end"][1]), 1)],
                        "years": [int(round(tk["year"])) for tk in L["ticks"]],
                        "progress": round(bt.prog(t), 3)}
        for k, tk in enumerate(L["ticks"]):
            labels.append((f"year{k}", _solo_label_geo(tk["x"], TREND_AXIS_Y + TREND_LABEL_DY,
                                                       f"{int(round(tk['year']))}", 26, cam)))
        labels.append(("start", _solo_label_geo(L["start_pt"][0], L["start_pt"][1],
                                                L["start_text"], 30, cam, "ls", "value")))
        if bt.sub_label:
            g = label_row_geom(bt.x, LABEL_Y, bt.sub_label, SUB_SIZE, bt.flag)
            labels.append(("main", g))
    elif bt.device in DRAW_DEVICES:
        L = _dev_layout(bt)
        out["art"] = _scr(L["box"], cam)
        out["draw"] = {"device": bt.device, "u": round(bt.dev_u(t), 3), "hook": bool(bt.hook)}
        if bt.device == "sketch_prop":
            # the drawing declares its own parts: how many strokes are on paper at THIS time,
            # and the box of every label, so a verifier can measure the ink it claims
            u = bt.dev_u(t)
            out["sketch"] = {"preset": L["preset"], "u": round(u, 3),
                             "prims": len(L["prims"]), "drawn": SK.drawn(L["prims"], u),
                             "texts": [{"s": tx["s"], "box": _scr(tx["box"], cam)}
                                       for tx in L["texts"]]}
        elif bt.device == "xray_slice":
            out["xray"] = {"c": [round(cam.X(L["c"][0]), 1), round(cam.Y(L["c"][1]), 1)],
                           "r": round(cam.L(L["R"]), 1),
                           "kerf": [[round(cam.X(L["c_top"][0]), 1), round(cam.Y(L["c_top"][1]), 1)],
                                    [round(cam.X(L["c_bot"][0]), 1), round(cam.Y(L["c_bot"][1]), 1)]],
                           "share": round(float(bt.dev["part"]) / float(bt.dev["of"]), 4)}
        elif bt.device == "loupe_zoom":
            out["lens"] = {"c": [round(cam.X(L["hx"]), 1), round(cam.Y(L["hy"]), 1)],
                           "r": round(cam.L(L["lens_r"]), 1), "field": L["n"],
                           "idx": L["idx"], "pitch": round(cam.L(L["pitch"]), 1),
                           "rows": L["rows"], "cols": L["cols"]}
        elif bt.device == "block_stack":
            out["stack"] = {"floors": int(bt.stack_landed(t)), "of": L["floors"],
                            "ref": L["ref"], "ground": round(cam.Y(L["ground"]), 1),
                            "top": round(cam.Y(L["top"]), 1),
                            "block": round(cam.L(L["bh"]), 1)}
        elif bt.device == "branch_ripple":
            out["branch"] = {"nodes": L["nodes"], "branch": L["branch"],
                             "levels": L["depth"],
                             "root": [round(cam.X(L["root"][0]), 1), round(cam.Y(L["root"][1]), 1)]}
        elif bt.device == "tilt_balance":
            # the beam the frame carries at THIS time: it tilts as the weights drop, so the
            # declared line is the drawn line, not the settled one
            u = bt.dev_u(t)
            a = math.radians(L["deg"]) * (-0.26 * _seg(u, 0.20, 0.34) + _seg(u, 0.44, 0.66))
            ex_l = L["pivot"][0] - L["half"] * math.cos(a)
            ey_l = L["pivot"][1] - L["half"] * math.sin(a)
            ex_r = L["pivot"][0] + L["half"] * math.cos(a)
            ey_r = L["pivot"][1] + L["half"] * math.sin(a)
            out["beam"] = [[round(cam.X(ex_l), 1), round(cam.Y(ey_l), 1)],
                           [round(cam.X(ex_r), 1), round(cam.Y(ey_r), 1)]]
            out["tilt"] = {"deg": round(L["deg"], 2), "left": L["left_val"],
                           "right": L["right_val"]}
        if bt.sub_label:
            g = label_row_geom(bt.x, LABEL_Y, bt.sub_label, SUB_SIZE, bt.flag)
            labels.append(("main", g))
            out["labels"] = [{"role": role, "text": g["text"], "box": _scr(g["row"], cam),
                              "text_box": _scr([g["text_x"], g["row"][1],
                                                g["text_x"] + g["text_w"], g["row"][3]], cam),
                              "size_px": round(cam.L(g["size"]), 2),
                              "badge": ({"code": g["badge"]["code"],
                                         "c": [round(cam.X(g["badge"]["c"][0]), 1),
                                               round(cam.Y(g["badge"]["c"][1]), 1)],
                                         "r": round(cam.L(g["badge"]["d"]) / 2.0, 1)}
                                        if g.get("badge") else None)}
                             for role, g in labels]
            out["label"] = out["labels"][0]
            if out["label"].get("badge"):
                out["badge"] = out["label"]["badge"]
    elif bt.device == "hbar_compare":
        rows = hbar_layout(bt)
        out["art"] = _scr([rows[0]["bar"][0], rows[0]["bar"][1] - BAR_LABEL_H - 6,
                           rows[0]["bar"][2], rows[-1]["bar"][3] + 44], cam)
        out["rows"] = [{"label": r["label"], "val": r["val"], "key": r["key"],
                        "box": _scr(r["bar"], cam),
                        # this beat's bar grows with its count, so the log declares the length
                        # that is drawn at THIS time — otherwise a sample taken before the count
                        # lands would call a half-grown bar a failed bar
                        "w_px": round(cam.L(r["w"] * (min(1.0, (bt.count_at(t) /
                                                                 max(1e-6, float(bt.v_end or 1))))
                                                      if r["key"] else 1.0)), 1)} for r in rows]
        for k, r in enumerate(rows):
            if r["label"]:
                gw = label_row_geom(0, 0, r["label"], 30, r["flag"], FLAG_REF_D, 12, 4)["row_w"]
                labels.append(("row%d" % k, label_row_geom(r["bar"][0] + 8 + gw / 2.0,
                                                           r["label_y"], r["label"], 30,
                                                           r["flag"], FLAG_REF_D, 12, 4)))
    elif bt.device == "scale_balance":
        L = balance_layout(bt)
        (lx, ly), (rx, ry) = L["left"], L["right"]
        out["art"] = _scr([lx - 96, ly - 70, rx + 96, max(ly, ry) + 185], cam)
        out["beam"] = [[round(cam.X(lx), 1), round(cam.Y(ly), 1)],
                       [round(cam.X(rx), 1), round(cam.Y(ry), 1)]]
        out["sides"] = [{"key": False, "val": L["other"][1], "end": [round(cam.X(lx), 1),
                                                                     round(cam.Y(ly), 1)]},
                        {"key": True, "val": L["own"][1], "end": [round(cam.X(rx), 1),
                                                                   round(cam.Y(ry), 1)]}]
        if L["other"][0]:
            labels.append(("other", label_row_geom(lx, ly + 150, L["other"][0], 26,
                                                   L["other"][2], 34, 10, 5)))
        if L["own"][0]:
            labels.append(("main", label_row_geom(rx, ry + 150, L["own"][0], 26,
                                                  L["own"][2], 34, 10, 5)))
    elif bt.device == "bubble_pack":
        B = bubble_layout(bt)
        out["art"] = _scr([min(b["c"][0] - b["r"] for b in B), min(b["c"][1] - b["r"] for b in B),
                           max(b["c"][0] + b["r"] for b in B), max(b["c"][1] + b["r"] for b in B)],
                          cam)
        out["bubbles"] = [{"val": b["val"], "key": b["key"], "c": [round(cam.X(b["c"][0]), 1),
                                                                   round(cam.Y(b["c"][1]), 1)],
                           "r": round(cam.L(b["r"]), 1)} for b in B]
        for b in B:
            if b["label"]:
                labels.append(("key" if b["key"] else "other",
                               label_row_geom(b["c"][0], b["c"][1] + b["r"] + 46, b["label"], 28,
                                              b["flag"], 40, 12, 5)))
        if labels:
            out["labels"] = [{"role": role, "text": g["text"], "box": _scr(g["row"], cam),
                              "text_box": _scr([g["text_x"], g["row"][1], g["text_x"] + g["text_w"],
                                                g["row"][3]], cam),
                              "size_px": round(cam.L(g["size"]), 2),
                              "badge": ({"code": g["badge"]["code"],
                                         "c": [round(cam.X(g["badge"]["c"][0]), 1),
                                               round(cam.Y(g["badge"]["c"][1]), 1)],
                                         "r": round(cam.L(g["badge"]["d"]) / 2.0, 1)}
                                        if g.get("badge") else None)}
                             for role, g in labels]
            out["label"] = out["labels"][0]               # back-compat single label
            if out["label"].get("badge"):
                out["badge"] = out["label"]["badge"]
    return out


def _pt_in_box(p, box, pad=0.0):
    return (box[0] - pad <= p[0] <= box[2] + pad) and (box[1] - pad <= p[1] <= box[3] + pad)


def _pt_box_dist(p, box):
    nx = min(max(p[0], box[0]), box[2])
    ny = min(max(p[1], box[1]), box[3])
    return math.hypot(p[0] - nx, p[1] - ny)


def _poly_point(pts, u):
    """A point at fraction `u` of a polyline's own length."""
    if not pts:
        return (0.0, 0.0)
    if len(pts) == 1:
        return pts[0]
    segs = [(a, b, math.hypot(b[0] - a[0], b[1] - a[1])) for a, b in zip(pts, pts[1:])]
    total = sum(s[2] for s in segs)
    left = c01(u) * total
    for a, b, d in segs:
        if left <= d:
            k = left / max(1e-9, d)
            return (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)
        left -= d
    return pts[-1]


def _box_poly_gap(box, pts, n=240):
    """Smallest distance between a text box and a polyline (0 when it crosses or touches)."""
    return min(_pt_box_dist(_poly_point(pts, i / n), box) for i in range(n + 1))


def layout_check(beats):
    """Pure geometry: does every station fit the page at zoom 1 (the tightest case)?"""
    rows, bad = [], []
    for bt in beats:
        x = W / 2.0        # the station as the camera frames it (world x does not matter)
        r = {"i": bt.i, "device": bt.device}
        nx, ny, ns = number_slot(bt)
        nb = TEXT.box((x + (nx - bt.x), ny), bt.num_label, ns, "ms", 0.0, "number")
        r["number"] = [round(v) for v in nb]
        if nb[0] < 20 or nb[2] > W - 20:
            bad.append([bt.i, "number outside the safe box"])
        if nb[1] < 240:
            bad.append([bt.i, f"number top {nb[1]:.0f} runs into the title"])
        if bt.device == "grid_100":
            cells = field_layout(bt.n, x)
            ctop = min(c["feet"] - c["h"] for c in cells)
            cbot = max(c["feet"] for c in cells)
            r["art"] = [round(ctop), round(cbot)]
            if ctop < LABEL_BOTTOM + 6:
                bad.append([bt.i, f"crowd top {ctop:.0f} is inside the name row"])
            if cbot > ART_BOTTOM + 2:
                bad.append([bt.i, f"crowd bottom {cbot:.0f} runs into the rail"])
            if nb[3] > ctop - 4:
                bad.append([bt.i, "number sits on the crowd"])
        elif bt.device == "country_silhouette":
            if bt.links:
                L = link_layout(bt, x)
                if not L:
                    bad.append([bt.i, "no silhouette or no destination to draw"])
                else:
                    sb, db = L["src"]["box"], L["dst"]["box"]
                    r["art"] = [round(v) for v in L["box"]]
                    for nm, box in (("source", sb), ("destination", db)):
                        if box[0] < 22 or box[2] > W - 22 or box[1] < LABEL_BOTTOM + 4 \
                                or box[3] > ART_BOTTOM + 0.5:
                            bad.append([bt.i, f"the {nm} silhouette is outside the art band"])
                    if _overlap(sb, db, 4):
                        bad.append([bt.i, "the two silhouettes overlap"])
                    end = L["end"]
                    if not (db[0] - end[0] >= L["gap"] - 1.0):
                        bad.append([bt.i, "the arrow does not land in the gap before the destination"])
                    if _pt_in_box(end, db, -6) or _pt_in_box(end, sb, -6):
                        bad.append([bt.i, "the arrow lands on a silhouette"])
                    ys = [q[1] for q in L["pts"]]
                    xs = [q[0] for q in L["pts"]]
                    if min(ys) < ART_TOP + 4 or max(ys) > ART_BOTTOM - 4 \
                            or min(xs) < 24 or max(xs) > W - 24:
                        bad.append([bt.i, "the flow leaves the art band"])
                    if nb[3] > min(sb[1], db[1]) - 4:
                        bad.append([bt.i, "number sits on the silhouettes"])
                    if L["label"]:
                        gb = label_row_geom((db[0] + db[2]) / 2.0, db[3] + 40, L["label"], 26,
                                            L["flag"], 40, 12, 5)["row"]
                        if gb[0] < 20 or gb[2] > W - 20 or gb[3] > ART_BOTTOM + 1:
                            bad.append([bt.i, "the destination label runs out of the art band"])
                        if _box_poly_gap(gb, L["pts"]) < 3:
                            bad.append([bt.i, "the flow runs into the destination label"])
            else:
                a = country_art(bt.flag, x, (ART_TOP + ART_BOTTOM) / 2.0, 820,
                                ART_BOTTOM - ART_TOP, bt.pin)
                if not a:
                    bad.append([bt.i, "no silhouette"])
                else:
                    box = a[2]
                    r["art"] = [round(box[0]), round(box[1]), round(box[2]), round(box[3])]
                    if (box[0] < 26 or box[2] > W - 26 or box[1] < LABEL_BOTTOM + 4
                            or box[3] > ART_BOTTOM + 0.5):
                        bad.append([bt.i, "silhouette outside the art band"])
                    if nb[3] > box[1] - 4:
                        bad.append([bt.i, "number sits on the silhouette"])
        elif bt.device == "arc_gauge":
            L = gauge_layout(bt, x)
            r["art"] = [round(v) for v in L["box"]]
            if r["art"][0] < 20 or r["art"][2] > W - 20:
                bad.append([bt.i, "the gauge runs outside the frame"])
            if r["art"][1] < LABEL_BOTTOM + 4 or r["art"][3] > ART_BOTTOM + 1:
                bad.append([bt.i, "the gauge is outside the art band"])
            if nb[3] > L["box"][1] - 4:
                bad.append([bt.i, "number sits on the gauge"])
            boxes = []
            for lab in L["labels"]:
                b = TEXT.box(lab["pt"], lab["text"], lab["size"], "ms", 0.0, "label")
                boxes.append((lab["role"], b))
                if b[0] < 20 or b[2] > W - 20 or b[1] < LABEL_BOTTOM + 2:
                    bad.append([bt.i, f"gauge label {lab['role']} leaves the safe box"])
            for i2 in range(len(boxes)):
                for j2 in range(i2 + 1, len(boxes)):
                    if _overlap(boxes[i2][1], boxes[j2][1], 3):
                        bad.append([bt.i, f"gauge labels {boxes[i2][0]}/{boxes[j2][0]} overlap"])
            r["labels"] = [lab["role"] for lab in L["labels"]]
        elif bt.device == "trend_line":
            L = trend_layout(bt, x)
            r["art"] = [round(v) for v in L["box"]]
            if r["art"][0] < 20 or r["art"][2] > W - 20:
                bad.append([bt.i, "the trend runs outside the frame"])
            if r["art"][1] < LABEL_BOTTOM + 4 or r["art"][3] > ART_BOTTOM + 1:
                bad.append([bt.i, "the trend is outside the art band"])
            if nb[3] > L["box"][1] - 4:
                bad.append([bt.i, "number sits on the trend"])
            boxes = []
            for tk in L["ticks"]:
                b = TEXT.box((tk["x"], TREND_AXIS_Y + TREND_LABEL_DY),
                             f"{int(round(tk['year']))}", 26, "ms", 3.0, "label")
                boxes.append((int(round(tk["year"])), b))
                if b[0] < 20 or b[2] > W - 20 or b[3] > ART_BOTTOM:
                    bad.append([bt.i, f"year {int(round(tk['year']))} leaves the art band"])
            for i2 in range(len(boxes)):
                for j2 in range(i2 + 1, len(boxes)):
                    if _overlap(boxes[i2][1], boxes[j2][1], 4):
                        bad.append([bt.i, f"year labels {boxes[i2][0]}/{boxes[j2][0]} overlap"])
            sb = TEXT.box(L["start_pt"], L["start_text"], 30, "ls", 0.0, "value")
            if sb[0] < 20 or sb[3] > ART_BOTTOM:
                bad.append([bt.i, "the start value leaves the art band"])
            if _box_poly_gap(sb, L["points"]) < 6:
                bad.append([bt.i, "the start value sits on the line"])
        elif bt.device == "year_span":
            L = span_layout(bt, x)
            r["art"] = [round(v) for v in L["box"]]
            if r["art"][0] < 20 or r["art"][2] > W - 20:
                bad.append([bt.i, "the ruler runs outside the frame"])
            if r["art"][1] < LABEL_BOTTOM + 4 or r["art"][3] > ART_BOTTOM + 1:
                bad.append([bt.i, "the ruler is outside the art band"])
            if nb[3] > L["box"][1] - 4:
                bad.append([bt.i, "number sits on the ruler"])
            boxes = []
            for lab in L["labels"]:
                b = TEXT.box((lab["x"], L["ay"] + SPAN_LABEL_DY), lab["text"], 26, "ms", 3.0,
                             "label")
                boxes.append((lab["text"], b))
                if b[0] < 20 or b[2] > W - 20 or b[3] > ART_BOTTOM:
                    bad.append([bt.i, f"year {lab['text']} leaves the art band"])
            for row in L["rows"]:
                if not row["label"]:
                    continue
                b = TEXT.box(row["name_pt"], row["label"].upper(), 24, "ls", 5.0, "label")
                boxes.append((row["label"], b))
                if b[0] < 20 or b[2] > W - 20 or b[1] < LABEL_BOTTOM + 2:
                    bad.append([bt.i, f"span name {row['label']!r} leaves the safe box"])
                if b[3] > row["y0"] + 1:
                    bad.append([bt.i, f"span name {row['label']!r} sits on its own bar"])
            for i2 in range(len(boxes)):
                for j2 in range(i2 + 1, len(boxes)):
                    if _overlap(boxes[i2][1], boxes[j2][1], 3):
                        bad.append([bt.i, f"ruler labels {boxes[i2][0]}/{boxes[j2][0]} overlap"])
            r["span_rows"] = [{k2: row[k2] for k2 in ("label", "from", "to", "key")}
                              for row in L["rows"]]
        elif bt.device == "hbar_compare":
            rows_h = hbar_layout(bt, x)
            r["art"] = [round(rows_h[0]["bar"][1]), round(rows_h[-1]["bar"][3])]
            if rows_h[-1]["bar"][3] > ART_BOTTOM:
                bad.append([bt.i, "bars run into the rail"])
            if nb[3] > rows_h[0]["label_y"] - BAR_LABEL_H:
                bad.append([bt.i, "number sits on the bars"])
            for row in rows_h:
                if row["label"] and row["w"] < 10 and row["val"] > 0:
                    bad.append([bt.i, f"bar for {row['label']} is under 10 px wide"])
        elif bt.device == "scale_balance":
            L = balance_layout(bt, x)
            (lx, ly), (rx, ry) = L["left"], L["right"]
            r["art"] = [round(min(lx, rx) - 120), round(min(ly, ry) - 130),
                        round(max(lx, rx) + 120), round(max(ly, ry) + 170)]
            if r["art"][0] < 20 or r["art"][2] > W - 20:
                bad.append([bt.i, "the balance runs outside the frame"])
            if r["art"][3] > ART_BOTTOM:
                bad.append([bt.i, "the balance runs into the rail"])
            if nb[1] < 240:
                bad.append([bt.i, "the number sits under the title"])
        elif bt.device == "bubble_pack":
            B = bubble_layout(bt, x)
            r["art"] = [round(min(b["c"][0] - b["r"] for b in B)),
                        round(min(b["c"][1] - b["r"] for b in B)),
                        round(max(b["c"][0] + b["r"] for b in B)),
                        round(max(b["c"][1] + b["r"] for b in B))]
            if r["art"][0] < 20 or r["art"][2] > W - 20:
                bad.append([bt.i, "a bubble runs outside the frame"])
            if r["art"][3] + 60 > ART_BOTTOM:
                bad.append([bt.i, "the bubbles run into the rail"])
            keyb = B[0]
            kb = TEXT.box((keyb["c"][0], keyb["c"][1] + 26), bt.num_label,
                          max(34, min(96, int(keyb["r"] * 0.50))), "mm", 0.0, "number")
            if kb[0] < keyb["c"][0] - keyb["r"] or kb[2] > keyb["c"][0] + keyb["r"]:
                bad.append([bt.i, "the number is wider than its bubble"])
        elif bt.device in DRAW_DEVICES:
            L = _dev_layout(bt, x)
            r["art"] = [round(v) for v in L["box"]]
            if L["box"][0] < 16 or L["box"][2] > W - 16:
                bad.append([bt.i, "the drawing runs outside the frame"])
            if L["box"][1] < LABEL_BOTTOM + 4:
                bad.append([bt.i, f"the drawing top {L['box'][1]:.0f} is inside the name row"])
            if L["box"][3] > ART_BOTTOM + 1:
                bad.append([bt.i, f"the drawing bottom {L['box'][3]:.0f} runs into the rail"])
            if nb[3] > L["box"][1] - 4:
                bad.append([bt.i, "number sits on the drawing"])
            if bt.device == "xray_slice":
                if L["c"][1] + L["R"] > ART_BOTTOM or L["c"][1] - L["R"] < ART_TOP:
                    bad.append([bt.i, "the disc leaves the art band"])
                if L["c"][0] + L["R"] + L["slide"] > W - 16:
                    bad.append([bt.i, "the lifted cap runs out of the frame"])
            elif bt.device == "loupe_zoom":
                if L["hy"] - L["lens_r"] < LABEL_BOTTOM + 4:
                    bad.append([bt.i, "the lens ring touches the name row"])
                if L["hy"] + L["lens_r"] > ART_BOTTOM - 4:
                    bad.append([bt.i, "the lens ring reaches the rail"])
                if L["y0"] - 20 < ART_TOP - 2 or L["y0"] + (L["rows"] - 1) * L["pitch"] + 24 > ART_BOTTOM:
                    bad.append([bt.i, "the field leaves the art band"])
            elif bt.device == "block_stack":
                if L["top"] < ART_TOP:
                    bad.append([bt.i, "the tower is taller than the art band"])
                if L["rx"] - L["bw"] / 2 < 24 or L["sx"] + L["bw"] / 2 > W - 24:
                    bad.append([bt.i, "the stack runs out of the frame"])
                if int(bt.stack_landed(bt.b)) != int(bt.n):
                    bad.append([bt.i, "the tower does not finish at n floors"])
            elif bt.device == "branch_ripple":
                if L["box"][0] < 24 or L["box"][2] > W - 24:
                    bad.append([bt.i, "the ripple runs out of the frame"])
                if L["box"][3] > ART_BOTTOM:
                    bad.append([bt.i, "the leaves run into the rail"])
            elif bt.device == "tilt_balance":
                if L["box"][0] < 24 or L["box"][2] > W - 24:
                    bad.append([bt.i, "the beam runs out of the frame"])
                if abs(L["deg"]) > TILT_MAX_D + 1e-6:
                    bad.append([bt.i, "the beam tilts past 11.5 degrees"])
            elif bt.device == "sketch_prop":
                if L["box"][0] < 16 or L["box"][2] > W - 16:
                    bad.append([bt.i, "the drawing leaves the frame"])
                for tx in L["texts"]:
                    b = tx["box"]
                    if b[0] < 26 or b[2] > W - 26 or b[1] < LABEL_BOTTOM + 2:
                        bad.append([bt.i, f"sketch label {tx['s']!r} leaves the safe box"])
                if SK.text_overlaps([{"s": tx["s"], "box": tx["box"]} for tx in L["texts"]]):
                    bad.append([bt.i, "two sketch labels overlap"])
                if not L["prims"]:
                    bad.append([bt.i, "the sketch has no strokes"])
                elif min(pr["t0"] for pr in L["prims"]) > 0.06:
                    bad.append([bt.i, "the pen does not start on the station's first frame"])
        if bt.sub_label and bt.device not in ("scale_balance", "bubble_pack"):
            g = label_row_geom(x, LABEL_Y, bt.sub_label, SUB_SIZE, bt.flag)
            r["label"] = g["text"]
            r["label_w"] = round(g["row_w"], 1)
            if g["row"][0] < 20 or g["row"][2] > W - 20:
                bad.append([bt.i, "name row outside the safe box"])
            if g["row_w"] > 900:
                bad.append([bt.i, f"name row {g['row_w']:.0f} px is too wide"])
            if nb[3] > g["row"][1] - 2:
                bad.append([bt.i, "the number sits on the name row"])
        for c in bt.comp:
            if c["label"] and label_row_geom(0, 0, c["label"], 30).get("badge") is None:
                pass
        rows.append(r)
    return {"pass": not bad, "fails": bad[:12], "stations": rows}


# --------------------------------------------------------------------------- devices
def draw_beat(p, bt, t, total, alpha=1.0, cur=True, gate=True):
    if bt.device == "grid_100":
        _draw_grid100(p, bt, t, alpha, cur, gate)
    elif bt.device == "country_silhouette":
        _draw_silhouette(p, bt, t, alpha, cur, gate)
    elif bt.device == "hbar_compare":
        _draw_hbar(p, bt, t, alpha, cur, gate)
    elif bt.device == "scale_balance":
        _draw_balance(p, bt, t, alpha, cur, gate)
    elif bt.device == "bubble_pack":
        _draw_bubble(p, bt, t, alpha, cur, gate)
    elif bt.device == "arc_gauge":
        _draw_gauge(p, bt, t, alpha, cur, gate)
    elif bt.device == "trend_line":
        _draw_trend(p, bt, t, alpha, cur, gate)
    elif bt.device == "year_span":
        _draw_span(p, bt, t, alpha, cur, gate)
    elif bt.device == "xray_slice":
        _draw_xray(p, bt, t, alpha, cur, gate)
    elif bt.device == "loupe_zoom":
        _draw_loupe(p, bt, t, alpha, cur, gate)
    elif bt.device == "block_stack":
        _draw_stack(p, bt, t, alpha, cur, gate)
    elif bt.device == "branch_ripple":
        _draw_branch(p, bt, t, alpha, cur, gate)
    elif bt.device == "tilt_balance":
        _draw_tilt(p, bt, t, alpha, cur, gate)
    elif bt.device == "sketch_prop":
        _draw_sketch(p, bt, t, alpha, cur, gate)


def _draw_number(p, bt, t, alpha, gate, text=None, color=None, x=None, y=None, size=None):
    sx, sy, ss = number_slot(bt)
    if text is not None:
        txt = text
    elif bt.hook:
        txt = bt.num_label                   # the poster's number is already the value
    else:
        txt = (label_fmt(bt.count_at(t), bt.num_label) if bt.target is not None
               else bt.num_label)
    col = color or (RED if bt.accent == "headline" else INK)
    # a count that starts from nothing never shows its zero: the number appears with the first
    # unit of the count, so no frame carries a "0%" nobody asked for
    if not bt.hook and bt.v_start == 0 and bt.target is not None and bt.count_at(t) < 1:
        return
    na = alpha if bt.hook else alpha * ramp(t, bt.num_in, bt.num_in + NUMBER_IN)
    p.text((sx if x is None else x, sy if y is None else y), txt, ss if size is None else size,
           col, "ms", na, t, "number", gate)


def _draw_grid100(p, bt, t, alpha, cur, gate):
    x = bt.x
    cells = field_layout(bt.n, x)
    order = bt.fill_order()
    v = bt.count_at(t)
    # which figures are the ones the beat counts: the first `v` in the seeded order, so the
    # group spreads over the field instead of filling it row by row like a scan
    filled = set(order[: int(round(v))])
    # the field fades in, column by column, as the camera arrives: no pictogram ever moves into
    # place upside-down or half-sized, so no intermediate frame can look broken
    t_in = (bt.pan_start + 0.45 * bt.pan_dur) if bt.i else -0.9
    ink_fill = bt.hi > 14          # a big group fills solid ink: red stays under the paper gate
    # after the number lands the whole field takes one small wave, left to right: a crowd that
    # shifts its weight instead of a poster that switches off. 7 px, no scaling, 0.6 s in all.
    wave_t = t - (bt.num_end + 0.22)
    for i, c in enumerate(cells):
        u = spring((t - t_in - min(0.10, (i % 10) * MOTION["stagger"] * 0.7))
                   / (MOTION["enter"] * 0.7))
        if u <= 0.001:
            continue
        fx, fy = c["x"], c["feet"]
        if 0 < wave_t < 0.62 and cur:
            w = wave_t - (i % 10) * 0.045
            if 0 < w < 0.30:
                fy -= 7.0 * math.sin(math.pi * w / 0.30)
        air = alpha * min(1.0, 0.55 + 0.45 * u)
        if i in filled and bt.hi > 0:
            col = INK if ink_fill else RED
        else:
            col = MATTE                 # not (yet) counted: a flat matte silhouette
        p.fig(c["h"], fx, fy, col, air, bt.shape)
    if gate:
        b = crowd_box(cells)
        TEXT.obstacle("crowd", box=p.screen_box(*b))
    _draw_number(p, bt, t, alpha, gate)
    if bt.sub_label:
        label_row(p, x, LABEL_Y, bt.sub_label, SUB_SIZE, MID, alpha, t, flag=bt.flag, gate=gate)


def _pen(p, rings, prog, color, width, alpha):
    """Draw the rings as one continuous pen stroke, `prog` (0-1) of the total length laid down.

    A country's islands are separate rings, and the pen LIFTS between them: joining them into one
    path drew a straight line across the page from one island to the next (the US/Alaska line,
    owner review 2026-11-19). The stroke keeps one clock, so the outline still draws as one move.
    """
    segs, total = [], 0.0
    for r in rings:
        loop = r + [r[0]]
        for k, (a, b) in enumerate(zip(loop, loop[1:])):
            d = math.hypot(b[0] - a[0], b[1] - a[1])
            if d > 1e-6:
                segs.append((a, b, d, k == 0))
                total += d
    if total <= 0 or prog <= 0:
        return
    left = prog * total
    run = []

    def flush():
        if len(run) >= 2:
            p.path(run, color, width, alpha)

    for a, b, d, starts in segs:
        if left <= 0:
            break
        if starts and run:
            flush()
            run = []
        if d <= left:
            run.append(a)
            left -= d
        else:
            u = left / d
            run.append(a)
            run.append((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u))
            left = 0
    flush()


def _poly_partial(pts, u):
    """The first `u` (0-1) of a polyline's own length, as a polyline."""
    if u <= 0 or len(pts) < 2:
        return []
    if u >= 1:
        return list(pts)
    segs = [(a, b, math.hypot(b[0] - a[0], b[1] - a[1])) for a, b in zip(pts, pts[1:])]
    total = sum(s[2] for s in segs)
    left = u * total
    out = [pts[0]]
    for a, b, d in segs:
        if left >= d:
            out.append(b)
            left -= d
        else:
            k = left / max(1e-9, d)
            out.append((a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k))
            break
    return out


def _dash_poly(p, pts, prog, color=RED, width=LINK_WIDTH, alpha=1.0, dash=None, off=None):
    """A dashed stroke along a polyline, laid down up to `prog` of its length."""
    dash = LINK_DASH if dash is None else dash
    off = LINK_OFF if off is None else off
    if prog <= 0 or len(pts) < 2:
        return
    segs = [(a, b, math.hypot(b[0] - a[0], b[1] - a[1])) for a, b in zip(pts, pts[1:])]
    total = sum(s[2] for s in segs)
    if total <= 1e-6:
        return
    cum = [0.0]
    for _, _, d in segs:
        cum.append(cum[-1] + d)
    limit = min(1.0, prog) * total

    def at(s):
        s = min(max(s, 0.0), total)
        for i, (a, b, d) in enumerate(segs):
            if s <= cum[i + 1]:
                k = (s - cum[i]) / max(1e-9, d)
                return (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)
        return pts[-1]

    k, period = 0, (dash + off)
    while k * period < limit:
        s0 = k * period
        s1 = min(limit, s0 + dash)
        if s1 > s0:
            run = [at(s0)] + [at(c) for c in cum if s0 < c < s1] + [at(s1)]
            if len(run) >= 2:
                p.path(run, color, width, alpha)
        k += 1


def _arrow_head(p, pts, color=RED, alpha=1.0, size=LINK_HEAD):
    """The head of the flow: two short strokes off the landing point, the way the pen ends a line."""
    if len(pts) < 2:
        return
    ex, ey = pts[-1]
    k = len(pts) - 1
    while k > 0 and math.hypot(pts[k][0] - ex, pts[k][1] - ey) < size * 0.8:
        k -= 1
    ax, ay = pts[max(0, k)]
    dx, dy = ex - ax, ey - ay
    d = math.hypot(dx, dy)
    if d < 1e-6:
        return
    ux, uy = dx / d, dy / d
    for sgn in (-1, 1):
        a = math.radians(26.0 * sgn)
        rx = ux * math.cos(a) - uy * math.sin(a)
        ry = ux * math.sin(a) + uy * math.cos(a)
        p.line((ex, ey), (ex - rx * size, ey - ry * size), color, LINK_WIDTH, alpha)


def _draw_silhouette(p, bt, t, alpha, cur, gate):
    if bt.links:
        return _draw_link(p, bt, t, alpha, cur, gate)
    art = country_art(bt.flag, bt.x, (ART_TOP + ART_BOTTOM) / 2.0, 820,
                      ART_BOTTOM - ART_TOP, bt.pin)
    if not art:
        return
    rings, (pinx, piny), box = art
    u = bt.arrive_u(t)
    if bt.sketch:
        # the opening hook's drawing: the number is already the poster, so the pen, the wash and
        # the pin are the motion of the first line (no finished poster sitting still)
        sp = bt.sketch_p(t)
        prog, wash, pinp = _seg(sp, 0.00, 0.88), _seg(sp, 0.30, 0.94), _seg(sp, 0.86, 0.98)
    else:
        prog = smoother((t - bt.arrive) / MOTION["draw"])
        wash = u
        pinp = spring((prog - 0.55) / 0.45)
    for r in rings:
        p.polygon(r, MATTE, alpha * (0.35 + 0.55 * wash))
    _pen(p, rings, prog, INK, 3.4, alpha)
    if gate:
        TEXT.obstacle("silhouette", box=p.screen_box(*box))
    # the pin: the one red mark on a country beat
    if pinp > 0.02:
        pr = 15 * pinp
        p.ring(pinx, piny, pr, RED, 2.6, alpha)
        p.disc(pinx, piny, 4.6, RED, alpha)
        if gate:
            TEXT.obstacle("pin", c=(p.cam.X(pinx), p.cam.Y(piny)), r=p.cam.L(pr) + 4)
    _draw_number(p, bt, t, alpha, gate, color=INK)
    if bt.sub_label:
        label_row(p, bt.x, LABEL_Y, bt.sub_label, SUB_SIZE, MID, alpha, t, flag=bt.flag, gate=gate)


def _draw_link(p, bt, t, alpha, cur, gate):
    """A country silhouette feeding another: two outlines and one thin red dashed flow between
    them, landing in the whitespace in front of the destination (never on a drawing or a word)."""
    L = link_layout(bt)
    if not L:
        return
    s, d = L["src"], L["dst"]
    u = bt.arrive_u(t)
    prog = bt.prog(t)
    if bt.sketch:
        # the opening's stages, across the first line: source outline, pin, destination, flow
        sp, dp, fp = _seg(prog, 0.00, 0.50), _seg(prog, 0.42, 0.74), _seg(prog, 0.60, 1.00)
    else:
        sp, fp = prog, prog
    for r in s["rings"]:
        p.polygon(r, MATTE, alpha * (0.35 + 0.55 * u))
    _pen(p, s["rings"], sp, INK, 3.2, alpha)
    if gate:
        TEXT.obstacle("silhouette", box=p.screen_box(*s["box"]))
    du = 1.0 if bt.hook else smoother((t - bt.arrive - 0.10) / max(0.2, MOTION["draw"]))
    if bt.sketch:
        du = dp
    for r in d["rings"]:
        p.polygon(r, MATTE, alpha * (0.20 + 0.45 * u))
    _pen(p, d["rings"], du, MID, 2.6, alpha * 0.95)
    if gate:
        TEXT.obstacle("silhouette", box=p.screen_box(*d["box"]))
    if sp > 0.55:
        px, py = s["pin"]
        pr = 15 * spring((sp - 0.55) / 0.45)
        p.ring(px, py, pr, RED, 2.6, alpha)
        p.disc(px, py, 4.6, RED, alpha)
        if gate:
            TEXT.obstacle("pin", c=(p.cam.X(px), p.cam.Y(py)), r=p.cam.L(pr) + 4)
    if d.get("pin") and du > 0.9:
        px, py = d["pin"]
        p.ring(px, py, 11, RED, 2.2, alpha)
        p.disc(px, py, 4.0, RED, alpha)
    # the flow: dashes that lay down along the curve as the number lands, then the head
    _dash_poly(p, L["pts"], fp, RED, LINK_WIDTH, alpha)
    if fp > 0.98:
        _arrow_head(p, L["pts"], RED, alpha)
    _draw_number(p, bt, t, alpha, gate, color=INK)
    if bt.sub_label:
        label_row(p, bt.x, LABEL_Y, bt.sub_label, SUB_SIZE, MID, alpha, t, flag=bt.flag, gate=gate)
    if L["label"]:
        dcx = (d["box"][0] + d["box"][2]) / 2.0
        label_row(p, dcx, d["box"][3] + 40, L["label"], 26, MID, alpha * du, t, flag=L["flag"],
                  d=40, gap=12, track=5, gate=gate)


def _draw_gauge(p, bt, t, alpha, cur, gate):
    """A half-circle scale: the previous reading stays as a matte arc, the needle rides the count
    and comes to rest on the one red point of the frame."""
    L = gauge_layout(bt)
    cx, cy, R = L["c"][0], L["c"][1], L["r"]
    u = bt.arrive_u(t)
    a_prev, a_val = L["prev_angle"], L["angle"]
    if abs(a_val - a_prev) > 0.6:
        p.arc(cx, cy, R - 17, min(a_prev, a_val), max(a_prev, a_val), MATTE, 12, alpha * u)
    p.arc(cx, cy, R, 180, 360, INK, 4.0, alpha * u)
    for tk in L["ticks"]:
        a = math.radians(tk["a"])
        p.line((cx + R * math.cos(a), cy + R * math.sin(a)),
               (cx + tk["r1"] * math.cos(a), cy + tk["r1"] * math.sin(a)),
               INK, 3.2 if tk["major"] else 2.0, alpha * u)
    v = bt.count_at(t)
    a = math.radians(180.0 + 180.0 * (float(v) - L["lo"]) / max(1e-9, L["hi"] - L["lo"]))
    p.line((cx, cy), (cx + (R - 34) * math.cos(a), cy + (R - 34) * math.sin(a)),
           INK, 5.0, alpha * u)
    p.disc(cx, cy, 10, INK, alpha * u)
    dot_r = 9.0 * spring((bt.prog(t) - 0.55) / 0.45)
    if dot_r > 0.6:
        dx, dy = L["pt"](L["value"], R)
        p.disc(dx, dy, dot_r, RED, alpha)
        if gate:
            TEXT.obstacle("gauge dot", c=(p.cam.X(dx), p.cam.Y(dy)), r=p.cam.L(dot_r) + 3)
    for lab in L["labels"]:
        p.text(lab["pt"], lab["text"], lab["size"], MID, "ms", alpha * u, t, "label", gate)
    _draw_number(p, bt, t, alpha, gate, color=INK)
    if bt.sub_label:
        label_row(p, bt.x, LABEL_Y, bt.sub_label, SUB_SIZE, MID, alpha, t, flag=bt.flag, gate=gate)


def _draw_trend(p, bt, t, alpha, cur, gate):
    """The time axis with its year ticks, and the polyline drawn along it up to the one red point
    at the end — the number above it is the same value."""
    L = trend_layout(bt)
    u = bt.arrive_u(t)
    prog = bt.prog(t)
    (x0, ay), (x1, _) = L["axis"]
    p.line((x0, ay), (x1, ay), INK, 2.6, alpha * u)
    for tk in L["ticks"]:
        p.line((tk["x"], ay), (tk["x"], ay + TREND_TICK), INK, 2.2, alpha * u)
        p.tracked((tk["x"], ay + TREND_LABEL_DY), f"{int(round(tk['year']))}", 26, MID,
                  alpha * u, 3, "ms", t, gate)
    if gate:
        TEXT.obstacle("trend axis", box=p.screen_box(x0, ay - 2, x1, ay + TREND_TICK + 2))
    # the chart arrives with the station as a matte guide, the way a bar panel does; the ink line
    # then draws along it and lands on the number, so the station is never a bare axis
    p.path(L["points"], MATTE, 3.6, alpha * u * 0.9)
    pts = _poly_partial(L["points"], prog)
    if len(pts) >= 2:
        p.path(pts, INK, 3.6, alpha)
    sx, sy = L["start"]
    p.text(L["start_pt"], L["start_text"], 30, MID, "ls", alpha * u, t, "value", gate)
    if prog > 0.97:
        ex, ey = L["end"]
        p.disc(ex, ey, 9, RED, alpha)
        if gate:
            TEXT.obstacle("trend end", c=(p.cam.X(ex), p.cam.Y(ey)), r=p.cam.L(9) + 3)
    _draw_number(p, bt, t, alpha, gate, color=INK)
    if bt.sub_label:
        label_row(p, bt.x, LABEL_Y, bt.sub_label, SUB_SIZE, MID, alpha, t, flag=bt.flag, gate=gate)


def _draw_span(p, bt, t, alpha, cur, gate):
    """Years on a ruler: the ticks are stamped left to right as the sentence runs, the comparison
    span goes down in matte, this beat's own span in ink, and its far end carries the one red cap
    — the same value the big number lands on.

    The ruler arrives with the station (during the pan, like a bar chart's axis), the scale is
    one scale for both rows, so a 2-year span is visibly a fifth of a 10-year one. The pen's own
    clock runs from the landing to the word that says the number, so the cap closes as the count
    lands: nothing on this canvas is on screen before the sentence has said it.
    """
    L = span_layout(bt)
    x0, x1, ay = L["x0"], L["x1"], L["ay"]
    arrive = getattr(bt, "arrive", 0.0)
    u = 1.0 if bt.hook else c01((t - arrive) / max(0.9, bt.num_end - arrive))
    t_in = (bt.pan_start + 0.45 * bt.pan_dur) if bt.i else (arrive - MOTION["enter"])
    uin = spring((t - t_in) / MOTION["enter"])
    # the ruler itself: on paper as the camera lands, and drawn out to its end within 0.15
    axe = max(_seg(u, 0.00, 0.15), uin)
    if axe > 0.004:
        p.path([(x0, ay), (x0 + (x1 - x0) * axe, ay)], INK, 3.0, alpha)
    if gate:
        TEXT.obstacle("ruler", box=p.screen_box(x0, ay - 5, x1, ay + SPAN_TICK + 6))
    prog = bt.prog(t)
    for tk in L["ticks"]:                      # stamped where the pen has got to
        a = _seg(u, 0.02 + 0.36 * tk["pos"], 0.08 + 0.36 * tk["pos"])
        if a <= 0.01:
            continue
        ln = (SPAN_TICK + (7.0 if tk["major"] else 0.0)) * a
        p.line((tk["x"], ay), (tk["x"], ay + ln), INK, 3.2 if tk["major"] else 2.2, alpha)
    for lab in L["labels"]:                    # the year prints itself with its own major tick
        a = _seg(u, 0.05 + 0.36 * lab["pos"], 0.13 + 0.36 * lab["pos"])
        if a <= 0.01:
            continue
        p.tracked((lab["x"], ay + SPAN_LABEL_DY), lab["text"], 26, MID, alpha * a, 3, "ms", t,
                  gate)
    # the intervals: the comparison goes down in matte, this beat's own span arrives as a hollow
    # guide and its ink catches up with the count (the trend's matte guide + ink line, on a ruler)
    v = bt.count_at(t)
    for k, r in enumerate(L["rows"]):
        if r["key"]:
            ga = _seg(u, 0.34, 0.46)
            if ga > 0.004:
                p.outline(r["x0"], r["y0"], r["x1"], r["y1"], MID, 2.0, alpha * ga * 0.85)
                for xx in (r["x0"], r["x1"]):
                    p.line((xx, r["y0"] - 7), (xx, r["y1"] + 7), MID, 2.2, alpha * ga * 0.85)
            if gate:
                TEXT.obstacle("span guide", box=p.screen_box(r["x0"], r["y0"] - 8, r["x1"],
                                                              r["y1"] + 8))
            end_v = max(r["from"], min(r["to"], v if t >= bt.count_start else r["from"]))
            bx1 = L["X"](end_v)
            if bx1 - r["x0"] >= 1.0:
                p.rect(r["x0"], r["y0"], bx1, r["y1"], INK, alpha)
                p.outline(r["x0"], r["y0"], bx1, r["y1"], INK, 2.4, alpha)
            if r["label"]:
                nm = _seg(u, 0.46, 0.58)
                p.tracked(r["name_pt"], r["label"].upper(), 24, INK, alpha * nm, 5, "ls", t, gate)
            continue
        a0 = 0.16 + 0.05 * k
        g = ease_out(_seg(u, a0, a0 + 0.18), 2)
        bx1 = r["x0"] + (r["x1"] - r["x0"]) * g
        if bx1 - r["x0"] >= 1.0:
            p.rect(r["x0"], r["y0"], bx1, r["y1"], MATTE, alpha * 0.95)
            p.outline(r["x0"], r["y0"], bx1, r["y1"], MID, 2.4, alpha)
            if gate:
                TEXT.obstacle("span bar", box=p.screen_box(r["x0"], r["y0"], r["x1"], r["y1"]))
            for xx in (r["x0"], bx1):
                p.line((xx, r["y0"] - 7), (xx, r["y1"] + 7), MID, 2.6, alpha)
        if r["label"]:
            nm = _seg(u, a0 + 0.10, a0 + 0.22)
            p.tracked(r["name_pt"], r["label"].upper(), 24, MID, alpha * nm, 5, "ls", t, gate)
    # the one red mark: where the count has run to, on the ruler the number is read against
    key = next((r for r in L["rows"] if r["key"]), None)
    if key is not None and prog > 0.96:
        cx = L["X"](max(key["from"], min(key["to"], v)))
        p.line((cx, key["y0"] - 11), (cx, key["y1"] + 11), RED, 4.2, alpha)
        p.disc(cx, key["y1"] + 11, 6.0, RED, alpha)
        if gate:
            TEXT.obstacle("span cap", c=(p.cam.X(cx), p.cam.Y(key["y1"] + 11)),
                          r=p.cam.L(8.0) + 3, allow=("label", "number"))
    _draw_number(p, bt, t, alpha, gate, color=INK)
    if bt.sub_label:
        label_row(p, bt.x, LABEL_Y, bt.sub_label, SUB_SIZE, MID, alpha, t, flag=bt.flag, gate=gate)


def _draw_hbar(p, bt, t, alpha, cur, gate):
    """A bar chart, not a pair of containers: the axis is one hairline, the share is one bar,
    and the value sits at the bar's end. The comparison bar is a matte silhouette with a mid
    cap at its end; this beat's own bar is the ink one."""
    rows = hbar_layout(bt)
    v = bt.count_at(t)
    # The chart arrives while the camera is still travelling — the same rule the crowd follows —
    # so a transition is never an empty sheet of paper. The value labels still wait for arrival
    # (the last ramp below), and text_qc only registers a station's labels once the camera is on
    # it, so nothing is measured off the safe box.
    t_in = bt.pan_start + 0.45 * bt.pan_dur if bt.i else bt.arrive - MOTION["enter"]
    u = spring((t - t_in) / MOTION["enter"])       # the chart arrives with the station
    ts = (bt.num_end - MOTION["art"])
    grew = max(0.0, min(1.0, v / max(1e-6, float(bt.v_end or 1))))
    x0, x1 = rows[0]["bar"][0], rows[0]["bar"][2]
    for r in rows:
        y0, y1 = r["bar"][1], r["bar"][3]
        frac = (grew if r["key"] else u) * (max(0.0, min(100, r["val"])) / 100.0)
        w = (x1 - x0) * frac
        if w >= 1.0:
            p.rect(x0, y0, x0 + w, y1, INK if r["key"] else MATTE, alpha)
            if not r["key"]:
                p.line((x0 + w, y0), (x0 + w, y1), MID, 2.2, alpha)
        if r["label"]:
            gw = label_row_geom(0, 0, r["label"], 30, r["flag"], FLAG_REF_D, 12, 4)["row_w"]
            label_row(p, x0 + 8 + gw / 2.0, r["label_y"], r["label"], 30,
                      INK if r["key"] else MID, alpha * u, t, flag=r["flag"], d=FLAG_REF_D,
                      gap=12, track=4, gate=gate)
        vx, van = x0 + r["w"] + 18, "ls"
        right = p.cam.cx + (W / 2.0 - 24) / p.cam.z        # the safe box, in world px
        if vx + 122 / p.cam.z > right:
            vx, van = x0 + r["w"] - 14, "rs"
        vtxt = (label_format(int(round(v)), f"{r['val']}%") if r["key"]
                else label_format(r["val"], f"{r['val']}%"))
        # a key value is not read before it counts: "0%" at the bar's end was the same empty
        # wait as a 0% headline (owner, 2026-11-19), so it arrives with the count like the number
        v_in = ramp(t, bt.num_in, bt.num_in + NUMBER_IN) if r["key"] else 1.0
        p.text((vx, (y0 + y1) / 2 + 11), vtxt, 46,
               INK if r["key"] else MID, van,
               alpha * u * v_in * ramp(t, bt.arrive, bt.arrive + 0.3), t, "value", gate)
        if gate:
            TEXT.obstacle("bar", box=p.screen_box(x0, y0, x0 + r["w"], y1),
                          allow=("value",))
    # the axis and the 100 % rule both bars are measured against
    p.line((x0, rows[-1]["bar"][3] + 16), (x1, rows[-1]["bar"][3] + 16), MID, 1.6, alpha * u * 0.5)
    p.line((x1, rows[0]["bar"][1] - 10), (x1, rows[-1]["bar"][3] + 10), MID, 2.2,
           alpha * u * 0.9)
    p.tracked((x1, rows[-1]["bar"][3] + 52), "100%", 22, MID, alpha * u * 0.9, 4, "rs", t, gate)
    _draw_number(p, bt, t, alpha, gate)


def _pan(r, end, alpha, color=INK):
    """A balance pan hanging from the beam end: two cords, a rim and a bowl."""
    ex, ey = end
    p = r
    cord, rim, drop = 58, 76, 50
    p.line((ex, ey), (ex - rim * 0.82, ey + cord), color, 2.0, alpha)
    p.line((ex, ey), (ex + rim * 0.82, ey + cord), color, 2.0, alpha)
    p.line((ex - rim, ey + cord), (ex + rim, ey + cord), color, 2.6, alpha)
    p.d.arc([p.cam.X(ex - rim), p.cam.Y(ey + cord - drop / 2),
             p.cam.X(ex + rim), p.cam.Y(ey + cord + drop / 2)],
            0, 180, fill=bc(color, alpha), width=max(1, int(round(p.cam.L(2.8)))))


def _draw_balance(p, bt, t, alpha, cur, gate):
    L = balance_layout(bt)
    a = L["angle"] * bt.art_u(t)
    px, py = L["pivot"]
    half = BEAM_HALF
    lx, ly = px - half * math.cos(a), py - half * math.sin(a)
    rx, ry = px + half * math.cos(a), py + half * math.sin(a)
    u = bt.arrive_u(t)
    # stand
    p.path([(px, py + 2), (px - 96, py + 118)], INK, 3.0, alpha * u)
    p.path([(px, py + 2), (px + 96, py + 118)], INK, 3.0, alpha * u)
    p.line((px - 116, py + 118), (px + 116, py + 118), INK, 4.0, alpha * u)
    # beam and the pans
    p.line((lx, ly), (rx, ry), INK, 5.0, alpha * u)
    p.disc(px, py, 9, INK, alpha * u)
    _pan(p, (lx, ly), alpha * u, INK)
    _pan(p, (rx, ry), alpha * u, INK)
    if gate:
        TEXT.obstacle("pan", box=p.screen_box(lx - 74, ly - 8, lx + 74, ly + 114))
        TEXT.obstacle("pan", box=p.screen_box(rx - 74, ry - 8, rx + 74, ry + 114))
        # the beam is a 5 px line under the values, not a block: its box is coarse, so a
        # value drawn above it is allowed there (the pans and the labels are not)
        TEXT.obstacle("beam", box=p.screen_box(min(lx, rx), min(ly, ry) - 10,
                                               max(lx, rx), max(ly, ry) + 6),
                      allow=("value", "number"))
    # values ride above their own pan: the heavy one is the beat's number
    o = L["other"]
    if o[0]:
        p.text((lx, ly - 104), label_format(o[1], f"{o[1]}%"), 84, MID, "ms", alpha * u, t,
               "value", gate)
        label_row(p, lx, ly + 150, o[0], 26, MID, alpha * u, t, flag=o[2], d=34, gap=10, track=5,
                  gate=gate)
    _draw_number(p, bt, t, alpha, gate, x=rx, y=ry - 96, size=112)
    if L["own"][0]:
        label_row(p, rx, ry + 150, L["own"][0], 26, MID, alpha * u, t, flag=L["own"][2], d=34,
                  gap=10, track=5, gate=gate)


def _draw_bubble(p, bt, t, alpha, cur, gate):
    B = bubble_layout(bt)
    u_in = bt.arrive_u(t)     # the rings arrive with the station
    u = bt.art_u(t)                                      # the key circle grows with the count
    for b in B:
        val = b["val"] * ((0.30 + 0.70 * u) if b["key"] else 1.0)
        r = b["r"] * math.sqrt(max(0.0, val) / max(1e-6, b["val"])) * (1.0 if b["key"] else u_in)
        if r < 1:
            continue
        col = INK if b["key"] else MID
        p.ring(b["c"][0], b["c"][1], r, col, 3.2 if b["key"] else 2.0, alpha * u_in, fill=MATTE)
        if gate:
            TEXT.obstacle("bubble", c=(p.cam.X(b["c"][0]), p.cam.Y(b["c"][1])),
                          r=p.cam.L(r) + 2, allow=("number", "value"))
        inner = r >= 58
        if b["key"]:
            pass                                  # the beat's number is drawn by _draw_number
        elif inner:
            p.text(b["c"], label_format(b["val"], f"{b['val']}%"), max(30, int(r * 0.52)),
                   MID, "mm", alpha, t, "value", gate)
        else:
            p.text((b["c"][0] + r + 14, b["c"][1] + 10), label_format(b["val"], f"{b['val']}%"),
                   40, MID, "ls", alpha * u_in, t, "value", gate)
    # the key bubble's number is drawn by _draw_number (inside it) — draw it now that r is known
    _draw_number(p, bt, t, alpha, gate)
    for b in B:
        if b["label"]:
            label_row(p, b["c"][0], b["c"][1] + b["r"] + 46, b["label"], 28, MID, alpha * u_in,
                      t, flag=b["flag"], d=40, gap=12, track=5, gate=gate)


# ---------------------------------------------------------------- the five drawing devices
def _draw_xray(p, bt, t, alpha, cur, gate):
    """The whole, drawn by the pen; a red dashed kerf on the chord; the cap lifted out.

    The cap's arc is solved from its area, so the share is the drawing: 22 of 100, 3 of 40 and
    1 of 9 cut correctly, and the slide is the cap's own depth, never a constant.
    """
    u, L = bt.dev_u(t), xray_layout(bt)
    body, cap = L["body"], L["cap"]
    sep = (L["depth"] + 11.0) * spring((u - 0.72) / 0.14) if u > 0.72 else 0.0
    if u > 0.88:
        sep += 4.0 * smoother((u - 0.88) / 0.12)
    capp = [(x + sep, y) for x, y in cap]
    pb = _seg(u, 0.00, 0.44)          # the pen is on the paper at the station's first frame
    pc = _seg(u, 0.40, 0.52)
    wash = c01((u - 0.38) / 0.16)          # the fill goes in once the pen has closed the ring
    if wash > 0.01:
        p.polygon(body, MATTE, alpha * wash)
    _pen(p, [body], pb, INK, 3.4, alpha)
    if sep <= 0.6:
        if wash > 0.01:
            p.polygon(cap, MATTE, alpha * wash)
        _pen(p, [cap], pc, INK, 3.4, alpha)
    else:
        p.polygon(capp, INK, alpha)
        p.path(capp, INK, 2.6, alpha, close=True)
    if sep > 0.6:                          # the body's cut edge, inked once the piece is out
        p.line(L["c_top"], L["c_bot"], INK, 3.2, alpha)
    cut = _seg(u, 0.60, 0.70)              # the kerf itself, red, on the cut edge
    if cut > 0:
        _dash_poly(p, [L["c_top"], L["c_bot"]], cut, RED, 3.4, alpha)
    if gate:
        TEXT.obstacle("xray", box=p.screen_box(*L["box"]))
    _draw_number(p, bt, t, alpha, gate)
    if bt.sub_label:
        # the name row fades in with the drawing, so an arriving station is never a bare label
        label_row(p, bt.x, LABEL_Y, bt.sub_label, SUB_SIZE, MID,
                  alpha * _seg(u, 0.02, 0.14), t, flag=bt.flag, gate=gate)


def _draw_loupe(p, bt, t, alpha, cur, gate):
    """The field draws itself, the compass ring finds one, the lens clears the paper, and the
    magnified detail is drawn inside it."""
    u, L = bt.dev_u(t), loupe_layout(bt)
    n, cols, pitch = L["n"], L["cols"], L["pitch"]
    x0, y0 = L["x0"], L["y0"]
    hx, hy, lr, hi = L["hx"], L["hy"], L["lens_r"], L["idx"]
    for k in range(n):                     # a diagonal wave, never a hundred dots at once
        r_, c_ = divmod(k, cols)
        a = alpha * _seg(u, 0.005 * (c_ + r_), 0.09 + 0.005 * (c_ + r_))
        if a <= 0.02:
            continue
        px, py = x0 + c_ * pitch, y0 + r_ * pitch
        key = (k == hi) and u >= 0.24
        if L["field_shape"] == "dot":
            p.disc(px, py, 8.0, INK if key else MATTE, a)
        else:
            p.fig(30, px, py + 15, INK if key else MATTE, a, "person")
    if u >= 0.24:                          # the one the sentence is about
        bl = _seg(u, 0.24, 0.32)
        if L["field_shape"] == "dot":
            p.disc(hx, hy, 8.0 + 2.0 * bl, INK, alpha)
        p.ring(hx, hy, 20 + 30 * _seg(u, 0.26, 0.40), INK, 1.6,
               alpha * (1.0 - _seg(u, 0.28, 0.42)))
    clr = _seg(u, 0.50, 0.62)              # the lens clears the paper inside the ring
    if clr > 0.01:
        m = Image.new("L", (W, H), 0)
        rr = max(1.0, p.cam.L((lr - 2.0) * clr))
        cxs, cys = p.cam.X(hx), p.cam.Y(hy)
        ImageDraw.Draw(m).ellipse([cxs - rr, cys - rr, cxs + rr, cys + rr],
                                  fill=int(round(255 * max(0.0, min(1.0, alpha)))))
        p.im.paste(Image.new("RGB", (W, H), PAPER), (0, 0), m)
    if u >= 0.56:                          # and the magnified one is drawn in it
        fg = _seg(u, 0.56, 0.80)
        if L["zoom_shape"] == "dot":
            p.disc(hx, hy, 60 * (0.6 + 0.4 * fg), INK, alpha * fg)
        else:
            p.fig(200, hx, hy + lr - 16, INK, alpha * fg, "person")
            p.line((hx - 54, hy + lr - 13), (hx + 54, hy + lr - 13), INK, 2.2, alpha * fg * 0.75)
    sw = _seg(u, 0.26, 0.46)               # the compass, one sweep and its leg
    if sw > 0:
        a0 = math.radians(-104)
        pts = _arc_pts(hx, hy, lr, a0, a0 + 2 * math.pi * sw * 1.06, 150)
        p.path(pts, RED, 3.2, alpha)
        if 0.0 < sw < 1.0:
            ex, ey = pts[-1]
            p.line((hx, hy), (ex, ey), RED, 1.4, alpha * 0.45)
    if u > 0.86:
        q = _seg(u, 0.86, 1.0)
        p.ring(hx, hy, lr + 10 + 16 * q, INK, 1.4, alpha * 0.45 * (1 - q))
    if gate:
        TEXT.obstacle("lens", c=(p.cam.X(hx), p.cam.Y(hy)), r=p.cam.L(lr) + 4)
        TEXT.obstacle("field", box=p.screen_box(*L["box"]))
    _draw_number(p, bt, t, alpha, gate)
    if bt.sub_label:
        # the name row fades in with the drawing, so an arriving station is never a bare label
        label_row(p, bt.x, LABEL_Y, bt.sub_label, SUB_SIZE, MID,
                  alpha * _seg(u, 0.02, 0.14), t, flag=bt.flag, gate=gate)


def _draw_stack(p, bt, t, alpha, cur, gate):
    """A reference block beside a tower that lands floor by floor, then a red measure: this
    height is the reference. The number counts the landed floors (block_stack's own count)."""
    u, L = bt.dev_u(t), stack_layout(bt)
    n, ref = L["floors"], L["ref"]
    bw, bh, gap = L["bw"], L["bh"], L["gap"]
    ground, sx, rx = L["ground"], L["sx"], L["rx"]
    # the ground line and the reference block arrive WITH the station (during the pan), the way a
    # bar chart's axis does: a station the camera has just landed on is never a bare sheet with
    # one thin stroke on it. The floors still land one at a time on the line's own clock.
    t_in = bt.pan_start + 0.45 * bt.pan_dur if bt.i else bt.arrive - MOTION["enter"]
    uin = spring((t - t_in) / MOTION["enter"])
    gp = _poly_partial([(rx - bw / 2 - 44, ground), (sx + bw / 2 + 34, ground)],
                       max(_seg(u, 0.00, 0.12), uin))
    if len(gp) >= 2:
        p.path(gp, INK, 3.0, alpha)
    ra = max(_seg(u, 0.00, 0.14), uin)
    for k in range(ref):                   # the base is `ref` blocks of the same size
        if ra <= 0.01:
            break
        y1 = ground - k * (bh + gap) - 2
        y0 = y1 - bh
        p.polygon([(rx - bw / 2, y0), (rx + bw / 2, y0), (rx + bw / 2, y1), (rx - bw / 2, y1)],
                  MATTE, alpha * 0.85 * ra)
        p.outline(rx - bw / 2, y0, rx + bw / 2, y1, MID, 2.4, alpha * ra)
    for k in range(n):
        land = STACK_LAND[0] + (STACK_LAND[1] - STACK_LAND[0]) * (k + 1) / float(n)
        st = land - 0.055
        if u < st:
            break
        dy = -30.0 * (1.0 - spring((u - st) / 0.055))
        y1 = ground - k * (bh + gap) + dy
        y0 = y1 - bh
        p.polygon([(sx - bw / 2, y0), (sx + bw / 2, y0), (sx + bw / 2, y1), (sx - bw / 2, y1)],
                  MATTE, alpha * 0.55)
        p.outline(sx - bw / 2, y0, sx + bw / 2, y1, INK, 2.8, alpha)
    gd = _seg(u, 0.84, 0.94)               # one red measure: this height is the reference
    if gd > 0:
        gy = ground - ref * bh - (ref - 1) * gap
        _dash_poly(p, [(rx + bw / 2 + 12, gy), (sx - bw / 2 - 10, gy)], gd, RED, 2.2, alpha, 9.0, 8.0)
        p.line((rx + bw / 2 + 4, gy - 9), (rx + bw / 2 + 4, gy + 9), RED, 2.2, alpha * gd)
        p.line((sx - bw / 2 - 2, gy - 9), (sx - bw / 2 - 2, gy + 9), RED, 2.2, alpha * gd)
    if gate:
        TEXT.obstacle("stack", box=p.screen_box(*L["box"]))
    _draw_number(p, bt, t, alpha, gate)
    if bt.sub_label:
        # the name row fades in with the drawing, so an arriving station is never a bare label
        label_row(p, bt.x, LABEL_Y, bt.sub_label, SUB_SIZE, MID,
                  alpha * max(_seg(u, 0.02, 0.14), uin), t, flag=bt.flag, gate=gate)


def _draw_branch(p, bt, t, alpha, cur, gate):
    """One red point, then dotted strokes branch out to `branch**levels` nodes, and every leaf
    keeps pushing a hairline ripple out to the edge."""
    u, L = bt.dev_u(t), branch_layout(bt)
    lvl, B = L["levels"], L["branch"]
    root = L["root"]
    rb = _seg(u, 0.00, 0.12)
    if rb > 0.01:
        p.disc(root[0], root[1], 12 * rb, RED, alpha)
        p.ring(root[0], root[1], 20 + 26 * _seg(u, 0.04, 0.22), RED, 1.4,
               alpha * (1 - _seg(u, 0.06, 0.24)))
    for d in range(1, L["depth"] + 1):
        for j, child in enumerate(lvl[d]):
            parent = lvl[d - 1][j // B]
            st = (0.16 + 0.020 * j) if d == 1 else (0.36 + 0.016 * j)
            dur = 0.14 if d == 1 else 0.13
            pr = _seg(u, st, st + dur)
            if pr <= 0:
                continue
            _dash_poly(p, [parent, child], pr, INK, 2.6, alpha * 0.9, 8.0, 7.0)
            if pr > 0.55:
                bl = _seg(u, st + dur * 0.55, st + dur * 1.1)
                p.disc(child[0], child[1], 9 * (0.8 + 0.2 * bl), INK, alpha * bl)
                p.ring(child[0], child[1], 14, INK, 1.6, alpha * bl * 0.7)
    if u > 0.68:
        for j, leaf in enumerate(lvl[L["depth"]]):
            ph = u - 0.68 - 0.02 * (j % 3)
            if ph <= 0:
                continue
            for w in range(int(ph / 0.11) + 1):
                q = (ph - 0.11 * w) / 0.11
                if 0 <= q < 1:
                    p.ring(leaf[0], leaf[1], 14 + 30 * q, INK, 1.2, alpha * 0.32 * (1 - q))
    if gate:
        TEXT.obstacle("ripple", box=p.screen_box(*L["box"]))
    _draw_number(p, bt, t, alpha, gate)
    if bt.sub_label:
        # the name row fades in with the drawing, so an arriving station is never a bare label
        label_row(p, bt.x, LABEL_Y, bt.sub_label, SUB_SIZE, MID,
                  alpha * _seg(u, 0.02, 0.14), t, flag=bt.flag, gate=gate)


def _draw_sketch(p, bt, t, alpha, cur, gate):
    """The subject drawn by the pen: every stroke is one primitive, laid down along its own
    length on the sentence's clock. The name row fades in with the first strokes, so an arriving
    station is never a bare label, and the number is the engine's word-clocked one."""
    u, L = bt.dev_u(t), _dev_layout(bt)
    SK.draw(p, L["prims"], u, alpha, gate, t, ox=bt.x)
    if gate:
        # the pen's own ink is not an obstacle to its own labels (they are drawn inside the
        # drawing on purpose); every string is still checked against every OTHER string and
        # against the name row by the frame budget
        TEXT.obstacle("sketch", box=p.screen_box(*L["box"]),
                      allow=("number", "value", "sketch"))
    _draw_number(p, bt, t, alpha, gate)
    if bt.sub_label:
        # the opening poster is the NUMBER with its name row (SCHEMA section 2), so a sketch beat
        # carries the name row from 0.00 s; every other sketch fades it in with the first strokes
        a = 1.0 if bt.sketch else _seg(u, 0.02, 0.12)
        label_row(p, bt.x, LABEL_Y, bt.sub_label, SUB_SIZE, MID,
                  alpha * a, t, flag=bt.flag, gate=gate)


def _draw_tilt(p, bt, t, alpha, cur, gate):
    """A beam on its stand, both weights drop into their pans, and the beam answers with its tilt;
    a dashed level line shows where it started and one red dot pins the settled heavy end."""
    u, L = bt.dev_u(t), tilt_layout(bt)
    px, py = L["pivot"]
    half, ang = L["half"], math.radians(L["deg"])
    t1 = _seg(u, 0.20, 0.34)
    t2 = _seg(u, 0.44, 0.66)
    a = ang * (-0.26 * t1 + t2)
    ex_l, ey_l = px - half * math.cos(a), py - half * math.sin(a)
    ex_r, ey_r = px + half * math.cos(a), py + half * math.sin(a)
    # the stand, the beam and the pans arrive WITH the station (during the pan), as a bar chart's
    # axis does: the camera never lands on a station whose only mark is a pair of legs. The
    # weights still drop on the line's own clock.
    t_in = bt.pan_start + 0.45 * bt.pan_dur if bt.i else bt.arrive - MOTION["enter"]
    uin = spring((t - t_in) / MOTION["enter"])
    sa = max(_seg(u, 0.00, 0.13), uin)
    sp = _poly_partial([(px, py), (px - 116, 1288)], sa)
    if len(sp) >= 2:
        p.path(sp, INK, 3.2, alpha)
    sp = _poly_partial([(px, py), (px + 116, 1288)], sa)
    if len(sp) >= 2:
        p.path(sp, INK, 3.2, alpha)
    bp = _poly_partial([(px - 150, 1288), (px + 150, 1288)], max(_seg(u, 0.06, 0.17), uin))
    if len(bp) >= 2:
        p.path(bp, INK, 3.6, alpha)
    lv = _seg(u, 0.72, 0.86)               # the level it started from, for the eye to measure
    if lv > 0:
        _dash_poly(p, [(px - 356, py), (px + 356, py)], lv, MID, 1.4, alpha * 0.42, 7.0, 9.0)
    bpp = max(_seg(u, 0.08, 0.20), uin)
    if bpp > 0:
        p.path([(px - half + (ex_l - (px - half)) * bpp, py + (ey_l - py) * bpp),
                (px + half + (ex_r - (px + half)) * bpp, py + (ey_r - py) * bpp)], INK, 5.0, alpha)
    pa = max(_seg(u, 0.14, 0.22), uin)
    if pa > 0.01:
        p.disc(px, py, 9 * pa, INK, alpha)
        for (ex, ey) in ((ex_l, ey_l), (ex_r, ey_r)):
            p.line((ex, ey), (ex - 62, ey + 58), INK, 2.0, alpha * pa)
            p.line((ex, ey), (ex + 62, ey + 58), INK, 2.0, alpha * pa)
            p.line((ex - 76, ey + 58), (ex + 76, ey + 58), INK, 2.6, alpha * pa)
            p.arc(ex, ey + 58 - 25, 76, 0, 180, INK, 2.8, alpha * pa)
    for (ex, ey, h, a0) in ((ex_l, ey_l, L["hl"], 0.16), (ex_r, ey_r, L["hr"], 0.36)):
        wa = _seg(u, a0, a0 + 0.10)
        if wa <= 0.01:
            continue
        dy = -44.0 * (1.0 - spring((u - a0) / 0.10))
        rim = ey + 58 + dy
        w = h * 1.45
        big = h > L["hl"] + 4
        p.polygon([(ex - w / 2, rim - h), (ex + w / 2, rim - h), (ex + w / 2, rim - 2),
                   (ex - w / 2, rim - 2)], INK if big else MATTE, alpha * wa)
        p.outline(ex - w / 2, rim - h, ex + w / 2, rim - 2, INK, 2.6, alpha * wa)
        if not big:
            p.line((ex - w / 2 + 8, rim - h + 12), (ex + w / 2 - 8, rim - h + 12), MID, 1.6,
                   alpha * wa * 0.9)
    rp = _seg(u, 0.64, 0.76)               # the one red point: where the beam settled
    if rp > 0:
        p.disc(ex_r, ey_r + 1, 6.5 * rp, RED, alpha)
        p.ring(ex_r, ey_r + 1, 12 + 10 * rp, RED, 1.2, alpha * 0.6 * (1 - rp))
    for ex, ey, lab, a0 in ((ex_l, ey_l, L["left_label"], 0.22), (ex_r, ey_r, L["right_label"], 0.42)):
        if lab:
            label_row(p, ex, ey + 150, lab, 26, MID, alpha * _seg(u, a0, a0 + 0.10), t,
                      d=34, gap=10, track=5, gate=gate)
    if gate:
        # the beam is a 5 px line and each pan its own small object, so a value may sit above a
        # pan but no label may land on the beam or hang inside a pan
        TEXT.obstacle("beam", box=p.screen_box(min(ex_l, ex_r), min(ey_l, ey_r) - 8,
                                                max(ex_l, ex_r), max(ey_l, ey_r) + 8),
                      allow=("number", "value"))
        for ex, ey in ((ex_l, ey_l), (ex_r, ey_r)):
            TEXT.obstacle("pan", box=p.screen_box(ex - 80, ey - 104, ex + 80, ey + 113),
                          allow=("number", "value"))
    _draw_number(p, bt, t, alpha, gate)
    if bt.sub_label:
        # the name row fades in with the drawing, so an arriving station is never a bare label
        label_row(p, bt.x, LABEL_Y, bt.sub_label, SUB_SIZE, MID,
                  alpha * max(_seg(u, 0.02, 0.14), uin), t, flag=bt.flag, gate=gate)


# --------------------------------------------------------------------------- world paint
def draw_grid(im, cam, t, total):
    """The drafting sheet itself: a 25 px cell with a 100 px major cell, drawn in WORLD
    coordinates under the current camera, so the grid flows when the camera pans."""
    d = ImageDraw.Draw(im)
    z = cam.z
    x_l, x_r = cam.cx - W / 2 / z - GRID_MAJOR, cam.cx + W / 2 / z + GRID_MAJOR
    y_t, y_b = cam.cy - H / 2 / z - GRID_MAJOR, cam.cy + H / 2 / z + GRID_MAJOR
    for step, color in ((GRID_MINOR, GRID_MINOR_C), (GRID_MAJOR, GRID_MAJOR_C)):
        w = 3 if step == GRID_MAJOR else 1
        i0 = int(math.floor(x_l / step))
        i1 = int(math.ceil(x_r / step))
        for i in range(i0, i1 + 1):
            if step == GRID_MINOR and i % (GRID_MAJOR // GRID_MINOR) == 0:
                continue                       # the major line is drawn once, in its own tone
            wx = i * step
            sx = int(round(cam.X(wx)))
            if 0 <= sx <= W:
                d.line([(sx, 0), (sx, H)], fill=color, width=w)
        j0 = int(math.floor(y_t / step))
        j1 = int(math.ceil(y_b / step))
        for j in range(j0, j1 + 1):
            if step == GRID_MINOR and j % (GRID_MAJOR // GRID_MINOR) == 0:
                continue
            wy = j * step
            sy = int(round(cam.Y(wy)))
            if 0 <= sy <= H:
                d.line([(0, sy), (W, sy)], fill=color, width=w)


def draw_rail(im, cam, beats, t, total):
    """The one line the whole episode sits on, with a node under every station — the spine that
    makes the film a single journey instead of seven posters."""
    p = Painter(im, cam)
    x_l = cam.cx - W / 2 / cam.z - 40
    x_r = cam.cx + W / 2 / cam.z + 40
    p.line((x_l, RAIL_Y), (x_r, RAIL_Y), INK, 2.4, 0.55)
    for bt in beats:
        if bt.x < x_l - 40 or bt.x > x_r + 40:
            continue
        near = 1.0 - ramp(abs(bt.x - cam.cx), 60, 420)
        if near <= 0.02:
            continue
        p.disc(bt.x, RAIL_Y, 4.4, INK, 0.75 * near)
        p.ring(bt.x, RAIL_Y, 8.5, INK, 1.8, 0.55 * near)


def current_beat(beats, t):
    cur = beats[0]
    for bt in beats:
        if t >= bt.arrive:
            cur = bt
        else:
            break
    return cur


def draw_slate(im, story, t):
    """Title and citation — the only text that is not tied to a beat, and the only text that does
    not move with the camera: it is the print on the page, not an object in the room."""
    p = Painter(im, Cam(W / 2, H / 2, 1.0))
    for k, line in enumerate(story.get("title") or []):
        p.tracked((96, 178 + k * 44), line.upper(), 30, INK, 0.92, 7, "ls", t)
    if story.get("cite"):
        p.tracked((984, 190), story["cite"].upper(), 19, MID, 0.78, 5, "rs", t)


# --------------------------------------------------------------------------- renderer
class Renderer:
    def __init__(self, story, beats, total):
        self.story, self.beats, self.total = story, beats, total
        self.nf = int(round(total * FPS))
        self.paper = Image.new("RGB", (W, H), PAPER)
        self.caps = None
        self.text_qc = None
        self.motion_qc = None

    def frame(self, t):
        im = self.paper.copy()
        cam = Cam(*camera(self.beats, t, self.total))
        draw_grid(im, cam, t, self.total)
        TEXT.begin_frame()
        draw_rail(im, cam, self.beats, t, self.total)
        for bt in self.beats:
            dx = abs(bt.x - cam.cx)
            if dx > 1150:
                continue
            # a station is lit by how close the camera is: full on arrival, a quarter at the far
            # edge of the move. During a pan both ends stay on screen, so no frame is ever empty.
            alpha = 1.0 - ramp(dx, 40, 780)
            if alpha <= 0.02:
                continue
            draw_beat(Painter(im, cam), bt, t, self.total, alpha, dx < 60, gate=dx < 26)
        draw_slate(im, self.story, t)
        if self.caps is not None:
            self.caps.draw(im, t)
        TEXT.end_frame(t)
        return im

    def frames(self):
        TEXT.reset()
        prev = None
        still = 0.0
        diffs, stills = [], []
        for i in range(self.nf):
            t = i / FPS
            im = self.frame(t)
            yield im.tobytes()
            if i % 6 == 0 and prev is not None:      # 5 samples a second is enough to judge tempo
                a = np.asarray(im, dtype=np.int16)[::8, ::8]
                d = float(np.abs(a - prev).mean())
                diffs.append((round(t, 2), round(d, 3)))
                if d < 0.08:
                    still += 6 / FPS
                else:
                    if still > 0:
                        stills.append((round(t, 2), round(still, 2)))
                    still = 0.0
                prev = a
        self.text_qc = TEXT.report()
        self.motion_qc = {
            "diffs": diffs,
            "longest_still_s": round(max([s[1] for s in stills], default=0.0), 2),
            "stills": stills[:8],
            "motion_max_s": MOTION_MAX,
            "motions": MOTION,
            "size_ladder": list(SIZES),
            "snapped": True,
            "pass": max([s[1] for s in stills], default=0.0) <= 2.2,
        }
        return


# --------------------------------------------------------------------------- audio
def sfx_track(beats, total, work):
    trk = snd.Track(total)
    for bt in beats:
        # a pan has its own air: whoosh under the camera, tick on the node, ping on the number
        if bt.i:
            trk.put(snd.whoosh_up(min(0.5, bt.pan_dur + 0.1), 2 + bt.i), bt.pan_start, -33, "pan")
        if bt.device in ("hbar_compare", "scale_balance"):
            trk.put(snd.tick(2300 + 60 * bt.i), bt.arrive + 0.04, -30, "node")
            for k in range(min(4, max(1, int(round(bt.n / 25.0))))):
                trk.put(snd.paper_tap(0.07, 3 + k), bt.count_start + 0.22 + 0.16 * k, -38, "icon")
        if bt.device == "year_span":
            # a tick as each year print lands, a tap as the comparison span goes down, a heavier
            # one as this beat's own span closes, and the count ping on the red cap
            L = span_layout(bt)
            span = max(0.9, bt.num_end - bt.arrive)
            for lab in L["labels"]:
                trk.put(snd.tick(1750 + 30 * int(lab["v"])), bt.arrive + (0.10 + 0.42 * lab["pos"]) * span,
                        -39, "year")
            for k, rr in enumerate(L["rows"]):
                a0 = 0.46 if rr["key"] else 0.18 + 0.05 * k
                trk.put(snd.paper_tap(0.08, 6 + k), bt.arrive + (a0 + 0.18) * span, -36, "span")
            trk.put(snd.thump(58, 0.22, 0.28, 7), bt.arrive + 0.64 * span, -31, "span key")
        if bt.dev is not None:
            span = max(0.6, bt.u1 - bt.u0)
            if bt.device == "xray_slice":
                trk.put(snd.pen_scratch(min(1.5, span * 0.42), 11), bt.u0 + 0.10 * span, -30, "pen")
                trk.put(snd.crack(0.3, 21), bt.u0 + 0.50 * span, -34, "cut")
                trk.put(snd.paper_tap(0.10, 4), bt.u0 + 0.66 * span, -32, "lift")
            elif bt.device == "loupe_zoom":
                trk.put(snd.pen_scratch(min(1.2, span * 0.34), 12), bt.u0 + 0.08 * span, -33, "field")
                trk.put(snd.tick(2400), bt.u0 + 0.32 * span, -34, "found")
                trk.put(snd.riser(0.42, 900, 2600), bt.u0 + 0.40 * span, -40, "compass")
                trk.put(snd.ping(720, 0.5), bt.u0 + 0.64 * span, -33, "lens")
            elif bt.device == "block_stack":
                n = int(bt.dev["floors"])
                for k in range(n):
                    land = STACK_LAND[0] + (STACK_LAND[1] - STACK_LAND[0]) * (k + 1) / float(n)
                    trk.put(snd.thump(52 + 3 * k, 0.22, 0.25, 3 + k), bt.u0 + land * span,
                            -30 + 0.5 * k, "floor")
            elif bt.device == "branch_ripple":
                trk.put(snd.ping(520, 0.4), bt.u0 + 0.04 * span, -34, "root")
                for k in range(2):
                    trk.put(snd.tick(1900 + 120 * k), bt.u0 + (0.16 + 0.06 * k) * span, -36, "branch")
                trk.put(snd.tinkle(0.8, 9, 31), bt.u0 + 0.72 * span, -34, "ripple")
            elif bt.device == "tilt_balance":
                trk.put(snd.pen_scratch(min(1.0, span * 0.30), 13), bt.u0 + 0.06 * span, -32, "stand")
                trk.put(snd.thump(64, 0.30, 0.35, 9), bt.u0 + 0.48 * span, -30, "weight")
                trk.put(snd.thump(46, 0.45, 0.45, 10), bt.u0 + 0.64 * span, -26, "heavy")
            elif bt.device == "sketch_prop":
                # one pen across the line, a tap where a part lands, a tick on the measure
                trk.put(snd.pen_scratch(min(2.2, span * 0.62), 41 + bt.i), bt.u0 + 0.03 * span,
                        -31, "sketch")
                trk.put(snd.paper_tap(0.08, 5 + bt.i), bt.u0 + 0.42 * span, -36, "part")
                trk.put(snd.paper_tap(0.07, 8 + bt.i), bt.u0 + 0.62 * span, -37, "part")
                trk.put(snd.tick(2100 + 60 * bt.i), bt.u0 + 0.88 * span, -35, "measure")
        trk.put(snd.ping(660 if bt.device != "grid_100" else 520, 0.5), bt.num_end, -32, "count")
    trk.put(snd.bell(587 if beats[-1].device != "grid_100" else 523, 1.1), max(0.0, total - 1.15),
            -31, "end")
    trk.write(work / "fx.wav")
    return len(trk.log)


# --------------------------------------------------------------------------- encode
def encode(frames_iter, wav, out_mp4, crf=18, preset="medium", noise=0.85):
    import subprocess
    cmd = ["nice", "-n", "19", config.ffmpeg(), "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", str(wav), "-filter_complex",
           f"[0:v]noise=alls={noise}:allf=t+u[v];[1:a]anull[a]",
           "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
           "-pix_fmt", "yuv420p", "-r", str(FPS), "-threads", "3",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
           "-movflags", "+faststart", "-shortest", str(out_mp4)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = 0
    for fr in frames_iter:
        p.stdin.write(fr)
        n += 1
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("ffmpeg encode failed")
    return n


# --------------------------------------------------------------------------- gates
STYLE_GATE = {"n90": 3, "sat_hi": 0.03, "bg": 0.35}


def style_gate(mp4, total, frames=15):
    """Paper gate on the encoded file: n90 <= 3, sat_hi <= 0.03, bg >= 0.35 (drafting sheet)."""
    from . import style_qc
    times = [0.1 + (total - 0.4) * i / max(1, frames - 1) for i in range(frames)]
    res = style_qc.report(str(mp4), times)
    worst = {"n90": max(r["n90"] for r in res["frames"]),
             "sat_hi": max(r["sat_hi"] for r in res["frames"]),
             "bg": min(r["bg"] for r in res["frames"])}
    ok = (worst["n90"] <= STYLE_GATE["n90"] and worst["sat_hi"] <= STYLE_GATE["sat_hi"]
          and worst["bg"] >= STYLE_GATE["bg"])
    return {"pass": bool(ok), "worst": worst, "times": times,
            "frames": [{"t": round(t, 2), "n90": r["n90"], "sat_hi": r["sat_hi"], "bg": r["bg"]}
                       for t, r in zip(times, res["frames"])]}


def opening_gate(mp4):
    """The first frame is the poster: something is drawn at 0.00 s, and it is not a blank page."""
    from . import style_qc
    im = style_qc.frame_at(mp4, 0.0)
    if im is None:
        return {"pass": False, "why": "no frame at 0.00 s"}
    a = np.asarray(im.convert("RGB")).astype(np.int16)
    ink = float((np.abs(a - np.array(PAPER)).max(2) > 18).mean())
    return {"pass": ink >= 0.012, "ink_fraction": round(ink, 4),
            "rule": ">= 1.2 % of the opening frame is drawn"}


def _ink_in(a, box, thr=18):
    x0, y0, x1, y1 = [int(v) for v in box]
    x0, x1 = max(0, x0), min(a.shape[1], x1)
    y0, y1 = max(0, y0), min(a.shape[0], y1)
    if x1 <= x0 or y1 <= y0:
        return 0.0
    sub = a[y0:y1, x0:x1]
    return float((np.abs(sub - np.array(PAPER)).max(2) > thr).mean())


def hook_gate(mp4, beats, total, by=HOOK_BY):
    """The 0.2 s hook, measured on the delivered file: at every sample inside the window the
    opening beat's number AND its drawn art are both on screen — not an outline waiting for a
    number, and not a number waiting for an outline."""
    from . import style_qc
    b0 = beats[0] if beats else None
    if b0 is None or not b0.hook:
        return {"pass": True, "skipped": "opening.hook is off"}
    if b0.sketch:
        return {"pass": True, "skipped": "opening.hook is 'sketch' — measured by sketch_gate"}
    rows, ok = [], True
    for tt in (0.02, min(0.10, by * 0.5), float(by)):
        im = style_qc.frame_at(mp4, tt)
        if im is None:
            return {"pass": False, "why": f"no frame at {tt:.2f} s"}
        a = np.asarray(im.convert("RGB")).astype(np.int16)
        cam = Cam(*camera(beats, tt, total))
        g = station_geometry(b0, cam, tt)
        cov_num = _ink_in(a, g["number"]) if g.get("number") else 0.0
        cov_art = _ink_in(a, g["art"]) if g.get("art") else 0.0
        row = {"t": round(tt, 2), "device": b0.device, "number_ink": round(cov_num, 4),
               "art_ink": round(cov_art, 4)}
        row["ok"] = bool(cov_num >= 0.04 and cov_art >= 0.008)
        ok = ok and row["ok"]
        rows.append(row)
    return {"pass": bool(ok), "by": float(by), "samples": rows,
            "rule": "number ink >= 4 % and art ink >= 0.8 % in every sample up to `by`"}


# --------------------------------------------------------------------------- build
def sketch_gate(mp4, beats, total, by=HOOK_BY):
    """The opening when it is a sketch: the number is the poster from the first frame, and the art
    is drawn across the line instead of arriving finished.

    Three things, measured on the delivered file: the opening beat's number carries ink at 0.02,
    0.10 and `by`; the art has a first stroke on paper by `by`; and the art keeps growing — the ink
    inside the art box at the middle of the line is several times what it was at `by`, and the
    drawing is substantially complete before the line ends. A finished poster fails the growth
    test, which is exactly the "7 seconds of still" the sketch exists to remove.
    """
    from . import style_qc
    b0 = beats[0] if beats else None
    if b0 is None or not b0.sketch:
        return {"pass": True, "skipped": "the opening beat is not a sketch"}
    mid = round(max(by + 0.15, 0.55 * b0.b), 2)
    nxt = beats[1] if len(beats) > 1 else None
    end = round(max(mid + 0.15, min(b0.b - 0.90, (nxt.pan_start - 0.06) if nxt else b0.b - 0.90)), 2)
    rows, ok = [], True
    ink = {}
    for tt in (0.02, min(0.10, by * 0.5), float(by), mid, end):
        im = style_qc.frame_at(mp4, tt)
        if im is None:
            return {"pass": False, "why": f"no frame at {tt:.2f} s"}
        a = np.asarray(im.convert("RGB")).astype(np.int16)
        cam = Cam(*camera(beats, tt, total))
        g = station_geometry(b0, cam, tt)
        cov_num = _ink_in(a, g["number"]) if g.get("number") else 0.0
        cov_art = _ink_in(a, g["art"]) if g.get("art") else 0.0
        ink[round(tt, 2)] = (cov_num, cov_art)
        rows.append({"t": round(tt, 2), "device": b0.device, "number_ink": round(cov_num, 4),
                     "art_ink": round(cov_art, 4)})
    num_ok = all(ink[round(t, 2)][0] >= 0.04 for t in (0.02, min(0.10, by * 0.5), float(by)))
    first = ink[round(float(by), 2)][1]
    midink = ink[mid][1]
    endink = ink[end][1]
    draw_ok = first > 0.0005 and midink >= 1.6 * max(first, 1e-4) and midink >= 0.01
    done_ok = endink >= 0.03 and endink >= midink * 0.9
    ok = bool(num_ok and draw_ok and done_ok)
    return {"pass": ok, "by": float(by), "samples": rows,
            "number_at_poster": bool(num_ok), "drawing_grows": bool(draw_ok),
            "drawing_completes": bool(done_ok),
            "rule": "number ink >= 4 % at 0.02/0.10/by; art ink grows >= 1.6x from by to mid "
                    "and is >= 1 % there; art ink >= 3 % before the line ends"}


def geo_sample_times(bt, nxt=None):
    """The two times a station's declared geometry is measured at, on the beat's own clock.

    A drawing device is measured while it is drawing and when it is finished, because its number
    may land on the first word (a fixed offset from `num_end` would sample a station whose
    drawing has not started). A gauge's red point and a trend's ink line, on the other hand, exist
    only after the word that says the number: a line that names its number late is measured after
    that word, never at a midpoint the device never claims to have reached.
    """
    if bt.dev is not None:
        span = max(0.4, bt.u1 - bt.u0)
        t1 = bt.u0 + 0.50 * span
        t2 = min(bt.u1 - 0.02, bt.b - 0.03)
        if nxt is not None:
            t1 = min(t1, nxt.pan_start - 0.05)
            t2 = min(t2, nxt.pan_start - 0.05)
        t1 = max(t1, bt.arrive + 0.30)
        t2 = max(t2, t1 + 0.20)
        return t1, t2
    t2 = bt.art_end() + 0.45
    if nxt is not None:
        t2 = min(t2, nxt.pan_start - 0.05)
    t2 = max(t2, bt.arrive + 0.30)
    t1 = bt.arrive + 0.35 * (bt.b - max(bt.arrive, 0.0))
    if bt.sketch or bt.links:
        # a sketch draws until its line ends, and a dashed flow is one stroke with the count:
        # both are measured once the drawing is complete, not while it is in flight
        t1 = max(bt.arrive + 0.30, min(bt.art_end() + 0.02, t2 - 0.10))
    elif bt.device in ("arc_gauge", "trend_line"):
        t1 = max(t1, min(bt.num_end + 0.20, t2 - 0.20))
    return t1, t2


def build(story_path, out_dir=None, tag=None, voice=None, rate=None, lufs=-14.5, check=False):
    story = validate_story(load_story(story_path))
    demo = str(story.get("kind") or "") == "device_demo"
    sid = story.get("id") or "morph_rail"
    voice = voice or story.get("voice") or engine.DEFAULT_VOICE
    rate = rate or story.get("rate") or engine.DEFAULT_RATE
    run = config.RUNS / f"morph_rail_{sid}"
    work = run / "work"
    work.mkdir(parents=True, exist_ok=True)
    notes = story_notes(story)
    if check:
        print(json.dumps({"id": sid, "beats": len(story["beats"]), "notes": notes}, indent=1,
                         ensure_ascii=False))
        return None

    t_all = time.time()
    log = {"id": sid, "engine": "morph_rail", "story": sid, "warnings": notes,
           "tts_engine": "edge-tts", "tts_voice": voice, "tts_rate": rate, "steps": {},
           "word_timing_source": "edge-tts WordBoundary"}
    # 1. narration (the clock)
    t = time.time()
    beats0 = story["beats"]
    pads = dict(DEFAULT_PADS, **(story.get("pads") or {}))
    scenes = [{"text": b["say"], "hold": float(b.get("hold") or 0.0)} for b in beats0]
    windows, total, words, info, bd_report = engine.narrate(scenes, work, voice, rate, pads=pads)
    log["steps"]["tts"] = round(time.time() - t, 2)
    log["duration_s"] = round(total, 3)
    log["scene_windows"] = [[round(a, 3), round(b, 3)] for a, b in windows]
    log["timed_words"] = len(words)
    log["word_boundary_report"] = bd_report
    log["edge_lines"] = info
    if not all(r["match"] for r in bd_report):
        log["warnings"].append("boundary tokens != script tokens on some lines")

    # 2. the beat plan on that clock (no authored times)
    beats = plan(beats0, windows, words, story.get("opening"))
    # 2b. the number that lands late is not yanked away by the next station: measure every beat's
    # own landing, and give a line the air it needs before re-planning. Only the pads change (the
    # voice is cached), so one pass is exact: the extension moves the beat's end, not its words.
    need = read_hold_needs(beats)
    if max(need) > 0.02:
        scenes = [{"text": b["say"], "hold": float(b.get("hold") or 0.0) + need[k]}
                  for k, b in enumerate(beats0)]
        windows, total, words, info, bd_report = engine.narrate(scenes, work, voice, rate, pads=pads)
        beats = plan(beats0, windows, words, story.get("opening"))
        log["read_hold_added"] = [round(v, 2) for v in need]
        log["warnings"].append(
            "read_hold: " + ", ".join(f"beat {k} +{v:.2f} s" for k, v in enumerate(need) if v > 0.02)
            + f" — the number was read for under {READ_HOLD:.2f} s before the next station")
        log["steps"]["tts"] = round(time.time() - t, 2)
        log["duration_s"] = round(total, 3)
        log["scene_windows"] = [[round(a2, 3), round(b2, 3)] for a2, b2 in windows]
        log["timed_words"] = len(words)
        log["word_boundary_report"] = bd_report
        log["edge_lines"] = info
    log["warnings"].extend(plan_notes(beats))
    log["beats"] = [bt.as_dict() for bt in beats]
    log["layout_qc"] = layout_check(beats)
    if not log["layout_qc"]["pass"]:
        log["warnings"].append(f"layout_qc: {log['layout_qc']['fails']}")
    log["script_words"] = sum(_words(bt.say) for bt in beats)
    dr = tuple(story.get("dur_range") or (STANDARD["min"], STANDARD["max"]))
    log["dur_range"] = list(dr)
    if not demo and not (STANDARD["min"] <= total <= STANDARD["max"]):
        log["warnings"].append(f"duration_warn: {total:.1f} s is outside {dr[0]:.0f}-{dr[1]:.0f} s")
        log["duration_warn"] = f"{total:.1f}s"

    # 3. captions: the repo's ink caption asset, unchanged
    caps = InkCaptions(words, total)
    log["caption_report"] = caps.report()

    # 4. voice chain + sfx + master
    t = time.time()
    lufs_vo = amp_audio.voice_process(work / "vo.wav", work / "vo_proc.wav")
    log["steps"]["voice_fx"] = round(time.time() - t, 2)
    t = time.time()
    log["sfx_events"] = sfx_track(beats, total, work)
    lufs_mix = amp_master(work / "vo_proc.wav", work / "fx.wav", work / "mix.wav", target=lufs)
    log["steps"]["audio"] = round(time.time() - t, 2)
    log["lufs_vo"], log["lufs_mix"] = round(lufs_vo, 2), round(lufs_mix, 2)

    # 5. frames + encode
    r = Renderer(story, beats, total)
    r.caps = caps
    t = time.time()
    mp4 = run / f"morph_rail_{sid}.mp4"
    n = encode(r.frames(), work / "mix.wav", mp4, **(dict(DEFAULT_ENCODE, **(story.get("encode") or {}))))
    log["steps"]["frames+encode"] = round(time.time() - t, 2)
    log["frames"] = n
    log["render_s"] = round(time.time() - t, 2)
    log["s_per_frame"] = round((time.time() - t) / max(1, n), 4)
    log["text_qc"] = r.text_qc
    log["motion_qc"] = r.motion_qc

    # what the frames must carry, at two declared times per station: the verification tool
    # measures the encoded file against these numbers instead of against an eye
    geo = []
    for k, bt in enumerate(beats):
        nxt = beats[k + 1] if k + 1 < len(beats) else None
        t1, t2 = geo_sample_times(bt, nxt)
        for tt in (round(t1, 2), round(t2, 2)):
            cam = Cam(*camera(beats, tt, total))
            geo.append(station_geometry(bt, cam, tt))
    log["geometry"] = geo

    # 6. gates
    t = time.time()
    q = amp_qa.run(mp4, dur_range=dr, caption_report=log["caption_report"])
    log["qa"] = {"pass": q["pass"], "n": len(q["checks"]),
                 "passed": sum(1 for v in q["checks"].values() if v is True),
                 "failed": [k for k, v in q["checks"].items() if v is False],
                 "checks": q["checks"]}
    log["style_gate"] = style_gate(mp4, total)
    log["opening_gate"] = opening_gate(mp4)
    log["hook_gate"] = hook_gate(mp4, beats, total,
                                 by=float((story.get("opening") or {}).get("by", HOOK_BY)))
    log["sketch_gate"] = sketch_gate(mp4, beats, total,
                                     by=float((story.get("opening") or {}).get("by", HOOK_BY)))
    log["pass"] = bool(log["qa"]["pass"] and log["style_gate"]["pass"] and log["opening_gate"]["pass"]
                       and log["hook_gate"]["pass"] and log["sketch_gate"]["pass"]
                       and log["layout_qc"]["pass"]
                       and (log["text_qc"] or {}).get("pass") and (r.motion_qc or {}).get("pass"))
    log["steps"]["gates"] = round(time.time() - t, 2)

    # 7. deliverable
    base = story.get("out_name") or f"hs_morph_rail_{sid}.mp4"
    if tag:
        base = base[:-4] + f"_{tag}.mp4" if base.endswith(".mp4") else base + f"_{tag}.mp4"
    dest_dir = Path(out_dir) if out_dir else config.OUT
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / base
    dest.write_bytes(mp4.read_bytes())
    log["mp4"] = str(dest)
    log["wall_s"] = round(time.time() - t_all, 2)
    (run / "build_log.json").write_text(json.dumps(log, indent=1, ensure_ascii=False))
    print(json.dumps({k: log.get(k) for k in ("id", "duration_s", "frames", "render_s", "wall_s",
                                              "lufs_mix", "text_qc", "style_gate", "opening_gate",
                                              "hook_gate", "mp4")}, indent=1, ensure_ascii=False))
    print("QA", "PASS" if log["qa"]["pass"] else f"FAIL {log['qa']['failed']}",
          f"({log['qa']['passed']}/{log['qa']['n']})",
          "| style", "PASS" if log["style_gate"]["pass"] else f"FAIL {log['style_gate']['worst']}",
          "| text", "PASS" if (log["text_qc"] or {}).get("pass") else "FAIL",
          "| motion", "PASS" if (r.motion_qc or {}).get("pass") else "FAIL",
          f"| {log['lufs_mix']} LUFS | {total:.2f} s | {log['render_s']} s render")
    return log, dest


def main():
    ap = argparse.ArgumentParser(description="B(MORPHOGRAM)+C(TIMELINE RAIL) on a drafting board")
    ap.add_argument("story", nargs="?", default=None, help="story JSON (see SCHEMA_MORPH_RAIL.md)")
    ap.add_argument("--check", action="store_true", help="validate the story only (no TTS, no render)")
    ap.add_argument("--out", default=None, help="output directory (default <repo>/out/nfmt)")
    ap.add_argument("--tag", default=None, help="suffix for the deliverable, e.g. pilot")
    ap.add_argument("--voice", default=None)
    ap.add_argument("--rate", default=None)
    ap.add_argument("--lufs", type=float, default=-14.5)
    a = ap.parse_args()
    if not a.story:
        ap.error("a story JSON is required (see docs/SCHEMA_MORPH_RAIL.md)")
    build(a.story, a.out, a.tag, a.voice, a.rate, a.lufs, a.check)


if __name__ == "__main__":
    main()
