#!/usr/bin/env python3
"""lf_tokens - the long form's tone, measured off the benchmark frames.

The first pilot was drawn in the editorial B grammar (paper ground, coral line,
three jobs of type).  It measured contrast 1.0 and background texture 0.0-0.1,
while the six benchmark frames the sheet dissected (`longform_reference_spec.md`)
measure 3.0-8.9 and 0.5-6.2: a paper page has nothing lit on it, and no tooth.

This file is the benchmark's answer, in three tables:

  PRO    the ink.  One ground `#080F17`, one accent gold `#F8C000`, and two
         neutrals - everything else in a frame is a blend of these.  The cream
         and the red are the Vox Atlas pair (a country body and the power it
         sits inside) and are used only by the map grammar.
  FIELD  the four layers under every frame - 384 px grid, radial lift, vignette,
         film grain - with the values taken from the measured MOTM charts.
  TYPE3  four type steps that must coexist on a frame: 148 serif place name,
         84 figure, 27 label, 15 source line (letter-spaced 0.16 em).

Nothing here draws.  `lf_art` builds the field from FIELD, `lf_type` sets the
steps, `lf_scenes` places them.  Every colour in the film is looked up here.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ED = HERE / "editorial"                 # longform/editorial (tokens.py: the style layer)
if str(ED) not in sys.path:
    sys.path.insert(0, str(ED))

import tokens as T  # noqa: E402  (font paths only - the tone below is this film's)

PLATE_SS = 2                            # plate pixels per screen pixel
FPS = 30
W, H = 1920, 1080

# -------------------------------------------------------------------- ink ---
# role            value            where the number came from
PRO = dict(
    ground=(8, 15, 23),          # #080F17  MOTM chart field
    ground_hi=(12, 21, 31),      # the field's radial lift peak
    grid=(16, 26, 38),           # the 384 px square, +6 luminance
    ink=(240, 240, 248),         # 19:1 on ground
    ink_hi=(255, 255, 255),      # a card's title only
    muted=(157, 161, 172),       # 8:1  - secondary name, tick, source
    muted_deep=(104, 112, 128),  # a greyed bar, a dead card
    gold=(248, 192, 0),          # #F8C000  the one accent
    gold_deep=(216, 160, 0),     # the side of a gold shape
    gold_pale=(255, 214, 92),    # a data line's glow
    card=(17, 22, 31),           # #11161F  label card
    card_edge=(38, 48, 64),
    cream=(246, 232, 212),       # #F6E8D4  Vox: the country the frame is about
    red=(196, 62, 46),           # #C43E2E  Vox: the power around it
    red_edge=(255, 86, 66),
    sea=(15, 15, 17),            # #0F0F11
    land=(42, 43, 47),           # #2A2B2F  unlit land under relief
)

# The accent, as a shape: MOTM's gold bar carries a 64 px bloom at 38 %.
BLOOM = dict(radius=64.0, alpha=0.38)

# ------------------------------------------------------------------ field ---
FIELD = dict(
    grid_pitch=384,          # px between grid rules
    grid_add=7.5,            # luminance the rule adds away from the light
    grid_add_centre=4.0,     # ... and near it (the reference is brightest there)
    glow=(0.55, 0.42, 950.0, 26.0),   # x, y, radius px, added luminance
    vignette=0.22,           # a corner loses 22 %
    grain=1.8,               # sigma, 8 bit luma (has to survive x264)
)

# ------------------------------------------------------------------- type ---
# step      size  track   job
TYPE3 = dict(
    display=dict(size=148, track=0.0, family="serif"),   # a place, a closing line
    figure=dict(size=84, track=0.0, family="sans"),      # the number the frame is about
    label=dict(size=27, track=0.14, family="sans"),      # what is being measured
    tick=dict(size=25, track=0.10, family="sans"),       # a year, a name under a bar
    note=dict(size=21, track=0.06, family="sans"),       # a card's second line
    source=dict(size=15, track=0.16, family="sans"),     # where the number came from
)
CARD = dict(size=31, track=0.0, h=56, pad=26, bar=5)     # MOTM label card

# ------------------------------------------------------------------ slots ---
# Screen px on 1920x1080.  A frame may not put a word outside MARGIN.
SLOT = dict(
    margin=96,
    label=(96, 128),             # baseline of the measure name
    display=(96, 946),           # baseline of the 148 serif place name
    figure=(96, 962),            # baseline of the 84 figure, left
    source=(96, 978),            # baseline of the 15 source line, left
    source_r=(1824, 978),        # same line, flush right
    title=(96, 120),             # a chapter's own headline, 148 serif, if it has one
)

# ----------------------------------------------------------------- camera ---
CAM = dict(
    z_min=1.00,
    z_max=1.62,      # 2x plate: below ~1.6 the sample is still near 1:1
    ease_k=0.75,     # camera_planner.exp_out
    hold_min=0.45,
    zoom_pct_s_max=42.0,
)


def tone() -> dict:
    return PRO
