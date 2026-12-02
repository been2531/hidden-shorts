#!/usr/bin/env python3
"""tokens - the editorial style layer: ONE grammar, TWO grounds.

The v6/deep films drew their tone from objects: amber plates, hard shadows,
5 px cut borders, flag fills, near-black grounds. That is what reads as "AI
made this": high-chroma fills, boxes around everything, six labels per frame.
This module throws all of it out and keeps only what a printed data page has:

  * a flat ground (no gradient, no grain, no glow),
  * ONE hue for the subject of the frame (coral) and ONE cool grey for the
    country it is measured against - two colours, never more,
  * 1.5 px hairlines: a silhouette edge, an axis, a tick. No boxes, no frames,
    no cards, no badges,
  * three type sizes doing three jobs - a measure label, a figure, a caption -
    each in a slot that never moves from cut to cut,
  * whitespace as the material: the picture may not touch the label, the
    figure may not touch the picture, nothing touches the frame edge.

The two grounds are the A/B the film has to choose between:

  A  DARK SLATE        ground #11151C   warm off-white ink   coral #E2684F
  B  EDITORIAL PAPER   ground #F4F1EA   near-black ink       brick #B5432E

Both palettes answer the same question ("does the accent carry the subject at
44 % of the frame area without glaring?"), so only the ground/ink pair and the
two accent luminances change. Everything else - slots, sizes, tracking, stroke
widths, the 1:42 dot pitch - is shared, which is the whole point of a fair A/B.

Porting into `work/geo_data_card/v3/split/` (stage.py / chrome.py):

    stage.SLATE     <- TONES["A"]["ground"]
    stage.AMBER     <- TONES["A"]["accent"]          (coral replaces amber)
    vw.AMBER_HI     <- TONES["A"]["accent"]          (no second accent exists)
    stage.GRAY      <- TONES["A"]["muted"]
    cut borders     <- 0                             (deleted, not resized)
    map plate fill  <- TONES[t]["subject_fill"] / plate edge subject_edge
    header keyword  <- still ONE line, but at SLOT["label"], 28 px, tracking
                       0.20 em, left-aligned - no rules, no cut index
    number banner   <- deleted; the figure lives at SLOT["figure"] only
"""
from __future__ import annotations

from pathlib import Path

HERE = Path(__file__).resolve().parent
GEO = HERE.parent                          # longform/  (the package root in this repo)
FONT_DIR = GEO / "fonts"                   # Inter 400-800, OFL (see fonts/README.md)
F_DISPLAY = FONT_DIR / "Inter-800.ttf"     # figures only
F_TEXT = FONT_DIR / "Inter-600.ttf"        # labels, names, captions

# --------------------------------------------------------------- grounds ---
# role            A · dark slate            B · editorial paper
TONES = {
    "A": dict(
        code="A",
        name="DARK SLATE",
        hex_ground="#11151C",
        ground=(17, 21, 28),
        ink=(242, 238, 230),        # 15.4:1 on ground
        muted=(143, 151, 160),      # 6.6:1  - measure label, secondary name
        accent=(226, 104, 79),      # 5.6:1  - the subject, its figure, its line
        accent_deep=(198, 84, 62),  # accent at plate width, outline only
        subject_fill=(45, 54, 66),  # the other country, filled
        subject_edge=(138, 150, 162),  # 5.4:1 - its 1.5 px edge, its line
        hair=(70, 78, 90),          # 1.5 px axis / baseline
        sheet_label=(236, 232, 223),
    ),
    "B": dict(
        code="B",
        name="EDITORIAL PAPER",
        hex_ground="#F4F1EA",
        ground=(244, 241, 234),
        ink=(20, 24, 29),           # 16.1:1 on paper
        muted=(94, 99, 104),        # 5.6:1
        accent=(181, 67, 46),       # 4.9:1
        accent_deep=(140, 51, 35),
        subject_fill=(214, 211, 202),   # cool grey, paper weight
        subject_edge=(124, 131, 136),   # 3.6:1 edge
        hair=(176, 172, 163),
        sheet_label=(26, 28, 31),
    ),
}
SUBJECT = "PHL"        # coral = the country the frame is about
COUNTER = "LBY"        # cool grey = the country it is measured against

# ------------------------------------------------------------------ type ---
# one entry per job; a cut may not invent a size
TYPE = dict(
    label=dict(size=28, track=0.20),    # LAND AREA / RAINFALL: measure name
    name=dict(size=27, track=0.16),     # LIBYA / PHILIPPINES: direct label
    figure=dict(size=330, track=0.00),  # 5.9x
    caption=dict(size=46, track=0.005), # one sentence
    tick=dict(size=25, track=0.06),     # 1960 / 2024
)

# ------------------------------------------------------------------ slots ---
# 9:16 shorts. Everything is measured from these; nothing floats.
PORTRAIT = dict(
    W=1080, H=1920,
    margin=96,
    label=(96, 132),            # baseline of the measure name (ink top 112)
    picture=(96, 300, 984, 1236),   # x0, y0, x1, y1 the drawing may use
    figure_baseline=(96, 1548),     # left edge, baseline
    caption_baseline=(96, 1772),    # left edge, baseline
    caption_max_w=888,
)

# 16:9 long form: one focus, the right margin is type only.
WIDE = dict(
    W=1920, H=1080,
    margin=96,
    label=(1400, 320),              # the measure name opens the type column
    picture=(96, 150, 1344, 900),   # the map owns 65 % of the canvas width
    figure_baseline=(1400, 612),    # right column, baseline
    line_baseline=(1400, 736),      # the one line under the figure
    line_max_w=424,
    caption_max_w=424,
)

# ---------------------------------------------------------------- strokes ---
STROKE = dict(
    edge=1.5,       # silhouette outline, px at 1080 wide
    hair=1.5,       # axis / baseline
    data=4.0,       # a data line has to survive a phone screen
    tick=14.0,      # axis tick length
)
DOT = dict(pitch=112, r=44)     # the 1:42 matrix, px at 1080 wide


def tone(code: str = "A") -> dict:
    return TONES[code.upper()]


def hexrgb(code: str) -> dict:
    """The same tokens as #rrggbb strings, for the README and the sheet legend."""
    t = tone(code)
    return {k: "#%02X%02X%02X" % v for k, v in t.items() if isinstance(v, tuple) and len(v) == 3}
