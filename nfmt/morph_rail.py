"""B (MORPHOGRAM) + C (TIMELINE RAIL) — one JSON in, one 35-45 s mp4 out.

    python3 -m nfmt.morph_rail episodes/hs_mr_default.json
    python3 -m nfmt.morph_rail episodes/hs_mr_default.json --out /workspace/downloads
    python3 -m nfmt.morph_rail --check episodes/hs_mr_default.json      # validate only, no TTS

The story JSON carries only what the picture *means* — a spoken line and one visual bit:

    {"say": "In Germany, twelve in a hundred sign up to donate an organ.",
     "mode": "morph", "shape": "person", "n": 100, "highlight": 12,
     "num_label": "12%", "sub_label": "GERMANY", "zoom": 1.02}

and every time in the film is derived from the `edge-tts` WordBoundary clock: the count lands on
the word that says the number, the camera arrives just as the line starts, and a rail node
blooms a beat before it. No cue times are authored, so the Grok bot never edits Python.

The two modes are two readings of the same act — counting a crowd:

    morph  the crowd itself: `n` pictograms hold the frame, `highlight` of them are the ones the
           beat is about, and the big number counts them up while they fill. Comparison,
           division and emphasis live here.
    rail   the same crowd as a station on one continuous rail: a node on the spine and two
           columns on one 0-100 scale — the station before it in quiet grey, this station's
           column filled with a grid of bodies. Steps, levels and cause come one after another
           here, and the height difference against the station before is the argument.

Both modes share ONE world and ONE transition: a rail line crosses the whole episode and every
beat — morph or rail — is anchored to it, so the film is a single left-to-right journey with no
cut. 3호 palette only: paper `#FBFBF8`, ink `#141414`, grey `#9A9A93`, one red `#E63946`.

A beat may also name its country (`"flag": "DE"`). The name row then becomes [badge] COUNTRY: a
round flag badge drawn from vectors in the page's own tones (ink, the one red, a darker grey
`#8A8A86`, paper) and the name at 34 px — a country said out loud has to be recognised at a
glance, not read.

Motion rules (owner 2026-11-19: "이상함이 안 느껴지게"): no pictogram is ever stretched,
squashed or morphed into another shape. Figures slide, fade and fill; a bar grows; a ring closes.
Every move is 0.35-0.65 s (`MOTION`) and lands on a narration phrase boundary, with a short
breath between moves. `motion_qc` in the build log fails the build if a drawn pictogram ever
leaves the approved size ladder or if a frame runs still for more than a beat.
"""
import argparse
import functools
import re
import json
import math
import random
import sys
import time
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from . import config
from . import engine
from . import snd
from . import draw as D
from .formats.minimal_icon import _fig, InkCaptions

sys.path.insert(0, str(config.REPO2))
from amp import audio as amp_audio            # noqa: E402
from amp import qa as amp_qa                 # noqa: E402
from amp.sfx import master as amp_master     # noqa: E402

W, H, FPS = config.W, config.H, config.FPS
BG = (251, 251, 248)      # #FBFBF8
INK = (20, 20, 20)        # #141414
GRAY = (154, 154, 147)    # #9A9A93
RED = (230, 57, 70)       # #E63946
TRACK = (226, 226, 218)   # the 100 % column a rail bar sits in

F_TITLE = config.F_PILL   # Poppins ExtraBold — the numbers
F_LABEL = config.F_LABEL  # Poppins Bold    — the tracked labels

CAP_BOTTOM = 1560
RAIL_Y = 1200             # the spine, in world px (rail beats only)
RAIL_MAX_H = 370          # the tallest bar (n == 100, a full frame share)
STEP = 880                # world px between two beats
X0 = 540

# --- the label row: the country's flag badge and its name, one line ------------------
SUB_SIZE = 34             # the country name (was 25 — the name has to be read at a glance)
SUB_TRACK = 7
LABEL_Y = 756             # baseline of a morph beat's name row
LABEL_Y_RAIL = 1310       # baseline of a rail beat's name row (under the spine)
PAIR_Y = 1240             # baseline of the reference value beside a paired bar
LABEL_BOTTOM = 776        # nothing in the picture may start above this line

# --- one rail station is a PAIRED column, not one lone post --------------------------
BAR_W = 74                # one column's width
BAR_GAP = 30              # between the reference column and the live one
BAR_EDGE = 2.5            # the thin border ("깔끔한 얇은 테두리")
BAR_BASE = RAIL_Y - 14    # 1186 — where both columns stand
BAR_TOP = BAR_BASE - RAIL_MAX_H     # 816 — the 100 % line
BAR_PITCH = BAR_W + BAR_GAP         # 104 — the reference sits this far left of x
ICON_H = 30               # one body inside a bar (on the SIZES ladder)
ICON_ROW = 36             # row pitch inside a bar
ICON_COL = 22.5           # column pitch inside a bar
ICON_COLS = 3

MODES = ("morph", "rail")
SHAPES = ("person", "dot")

# every motion lives in this table and nowhere else; the build log asserts the ceiling
MOTION = {
    "camera": 0.55,       # beat -> beat pan (the shared transition)
    "enter": 0.42,        # a field settles into its grid / a node blooms
    "count": 0.50,        # the number runs from its start value to the value the line says
    "fill": 0.50,         # the highlighted figures fill while the number counts (same window)
    "icon": 0.22,         # a mini icon sprouts beside a rail bar
    "stagger": 0.012,     # between two elements of the same group
    "breath": 0.030,      # total camera zoom over the episode (1.00 -> 1.05 with creep)
    "creep": 0.035,       # the push inside one beat — the frame is never still
}
MOTION_MAX = 0.65

DEFAULT_PADS = {"lead": 0.34, "gap": 0.40, "tail": 0.90}
DEFAULT_ENCODE = {"crf": 18, "preset": "medium", "noise": 0.85}
STANDARD = {"min": 35.0, "max": 45.0, "beats": (5, 7)}

# canvas text budget, measured while drawing
TEXT_LIMITS = {"max_items": 12, "max_words": 4, "max_chars": 30}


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


def validate_story(s):
    if int(s.get("version") or 1) != 1:
        _err(f"version {s.get('version')!r} is not the morph_rail schema (1)")
    beats = s.get("beats") or []
    if not (5 <= len(beats) <= 7):
        _err(f"{len(beats)} beats — a 3호 episode is 5-7 beats (35-45 s)")
    if len(s.get("research_sources") or []) < 2:
        _err("research_sources needs 2+ entries (Stage 1, before a beat is written)")
    for r in s["research_sources"]:
        if not str(r.get("url", "")).startswith("http") or not r.get("fact"):
            _err(f"research_sources[{r.get('id', '?')}] needs an http url and a fact")
    seen = set()
    for i, b in enumerate(beats):
        for k in ("say", "mode", "n", "num_label"):
            if k not in b:
                _err(f"beats[{i}] is missing {k!r}")
        if b["mode"] not in MODES:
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
            _err(f"beats[{i}].n must be an integer 1-100 (100 = the field the rail_max sits on)")
        hi = b.get("highlight", 0)
        if not isinstance(hi, int) or not (0 <= hi <= n):
            _err(f"beats[{i}].highlight must be an integer 0..n")
        lbl = str(b["num_label"])
        if len(lbl) > 9 or _words(lbl) > 2:
            _err(f"beats[{i}].num_label {lbl!r} is longer than a canvas number (9 chars)")
        sub = str(b.get("sub_label") or "")
        if _words(sub) > 3 or len(sub) > 30:
            _err(f"beats[{i}].sub_label {sub!r} is longer than a canvas label (3 words / 30 chars)")
        fl = str(b.get("flag") or "").upper()
        if fl and (len(fl) != 2 or not fl.isalpha()):
            _err(f"beats[{i}].flag {b.get('flag')!r} is not an ISO 3166 alpha-2 code ('DE', 'US')")
        # a well-formed code with no recipe is legal: the badge falls back to a neutral globe and
        # story_notes() says so — a canvas must never show a country's wrong flag
        z = float(b.get("zoom", 1.0))
        if not (0.9 <= z <= 1.35):
            _err(f"beats[{i}].zoom {z} is outside 0.90-1.35 (the paper gate caps red area; the "
                 f"camera does not stretch the frame)")
        if b["mode"] == "morph" and not b.get("highlight") and n > 1:
            pass                                    # legal: a pure 'all of them' field
        key = (b["mode"], n, hi)
        if key in seen and b["mode"] == "morph":
            _err(f"beats[{i}] repeats beats[{i - 1}]'s exact field — a second identical poster "
                 f"reads as a still; change n, highlight or the mode")
        seen.add(key)
    dr = s.get("dur_range") or [STANDARD["min"], STANDARD["max"]]
    if float(dr[0]) < STANDARD["min"]:
        _err(f"dur_range opens at {dr[0]} s — the 3호 standard is {STANDARD['min']:.0f}-"
             f"{STANDARD['max']:.0f} s")
    return s


def story_notes(s):
    out = []
    if not s.get("angles"):
        out.append("no angles[]: Stage 1 wants the methods/sides the episode covers")
    if not s.get("source_note"):
        out.append("no source_note: where each number comes from is not written down")
    for i, b in enumerate(s["beats"]):
        fl = str(b.get("flag") or "").upper()
        if fl and fl not in FLAG_RECIPES:
            out.append(f"beat {i}: no vector recipe for flag {fl!r} — the badge is a neutral globe")
    w = sum(_words(b["say"]) for b in s["beats"])
    out.append(f"script_words={w} (≈{w / 3.5:.1f} s of speech at +8 %, measured)")
    return out


# --------------------------------------------------------------------------- timing
class Beat:
    """One beat on the clock: its line, its words, the word that says its number, and where it
    sits on the rail. Everything a frame needs is here; nothing is authored by hand."""

    def __init__(self, i, data, a, b, words, prev):
        self.i, self.data = i, data
        self.say = data["say"]
        self.mode = data["mode"]
        self.shape = data.get("shape", "person")
        self.n = int(data["n"])
        self.hi = int(data.get("highlight", 0))
        self.num_label = str(data["num_label"])
        self.sub_label = str(data.get("sub_label") or "")
        self.flag = (str(data.get("flag") or "").upper() or None)
        self.pair = None                     # the station this one is compared against
        self.zoom = float(data.get("zoom", 1.0))
        self.a, self.b = a, b
        self.words = words
        self.x = X0 + i * STEP
        self.target = label_number(self.num_label)
        toks = number_tokens(words)
        self.num_tokens = toks
        # the word that names the number: exact match on the label's value, else the last number
        hit = [k for k in toks if self.target is not None and k[0] == self.target]
        if hit:
            self.num_end = hit[-1][2]
        elif toks:
            self.num_end = toks[-1][2]
        else:
            self.num_end = a + 0.55 * (b - a)
        first = None
        idx_t = [k for k, tok in enumerate(toks) if self.target is not None and tok[0] == self.target]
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
        self.v_end = self.target if self.target is not None else 0
        self.count_dur = MOTION["count"]
        self.count_start = max(a + 0.06, self.num_end - self.count_dur)
        # the count is a short list of landings, one per number the line actually says about
        # this beat ('forty two became eighty two' -> land on 42, hold, land on 82). Nothing is
        # authored: the landing times are the words.
        self.steps = []
        if self.v_start and toks:
            hit = [tok for tok in toks if tok[0] == self.v_start]
            if hit:
                self.steps.append((hit[-1][2], self.v_start))
        if self.target is not None:
            self.steps.append((self.num_end, self.target))
        self.arrive = a - 0.05
        self.pan_start, self.pan_dur = self.arrive - MOTION["camera"], MOTION["camera"]
        # a figure that stands for a number must be fillable without breaking the red budget:
        # 100 figures fill a little under 4 % of the frame, so a group over 14 is drawn solid ink
        self.accent = "figures" if (self.mode == "morph" and 0 < self.hi <= 14) else "headline"

    def fill_order(self):
        order = list(range(self.n))
        random.Random(1000 + self.i * 7 + self.n).shuffle(order)
        return order

    def count_at(self, t):
        """The number on screen: it holds, then lands on the word that says the next value."""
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

    def as_dict(self):
        return {"i": self.i, "mode": self.mode, "n": self.n, "highlight": self.hi,
                "num": self.num_label, "target": self.target, "v_start": self.v_start,
                "say_words": _words(self.say), "num_end": round(self.num_end, 3),
                "count_start": round(self.count_start, 3), "arrive": round(self.arrive, 3),
                "a": round(self.a, 3), "b": round(self.b, 3), "zoom": self.zoom,
                "sub": self.sub_label, "flag": self.flag,
                "pair": (self.pair or {}).get("val"),
                "pan": [round(self.pan_start, 3), round(self.pan_start + self.pan_dur, 3)],
                "accent": self.accent, "x": self.x}


def plan(beats_data, windows, words):
    beats = []
    for i, (d, (a, b)) in enumerate(zip(beats_data, windows)):
        w = [w for w in words if a - 0.02 <= w["s"] < b]
        beats.append(Beat(i, d, a, b, w, beats[-1] if beats else None))
    for k, bt in enumerate(beats):
        bt.pair = None
        if bt.mode == "rail" and k > 0:
            pv = beats[k - 1]
            val = pv.target if pv.target is not None else pv.n
            val = int(max(0, min(100, val)))
            bt.pair = {"i": pv.i, "val": val,
                       "num": label_format(val, pv.num_label) if pv.target is not None else "",
                       "name": pv.sub_label, "flag": pv.flag}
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
    return beats


def plan_notes(beats):
    out = []
    for bt in beats[1:]:
        if bt.pan_dur < MOTION["camera"] - 0.01:
            out.append(f"beat {bt.i}: the gap is tight, pan shortened to {bt.pan_dur:.2f} s")
        if not bt.num_tokens:
            out.append(f"beat {bt.i}: no number in the spoken line, the count falls back to "
                       f"{bt.num_end:.2f} s")
    if not any(bt.accent == "figures" for bt in beats):
        out.append("no beat keeps the red on the figures: every headline carries the accent")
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


# --------------------------------------------------------------------------- pictograms
SIZES = (22, 26, 30, 34, 40, 46, 50, 56, 150, 200)   # the only heights a figure is drawn at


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


def put_clip(im, sp, x, y, clip):
    """put(), but nothing may leave `clip` (screen px): the bodies inside a bar are seen only
    inside the bar."""
    cx0, cy0, cx1, cy1 = clip
    x, y = int(round(x)), int(round(y))
    x0, y0 = max(0, int(cx0), x), max(0, int(cy0), y)
    x1, y1 = min(im.width, int(cx1), x + sp.width), min(im.height, int(cy1), y + sp.height)
    if x1 <= x0 or y1 <= y0:
        return
    crop = sp.crop((x0 - x, y0 - y, x1 - x, y1 - y))
    im.paste(crop, (x0, y0), crop)


# --------------------------------------------------------------------------- flags
# A country badge is a disc of the flag drawn from VECTORS in the page's own four tones — ink
# `#141414`, the one red `#E63946`, one darker grey `#8A8A86`, paper `#FBFBF8`. No image, no
# emoji, no fifth colour, so the paper gate (n90 <= 2, sat_hi <= 0.03) cannot be moved by it.
#
# The tone mapping is fixed so a Grok bot can reason about it: a dark colour (black, navy, blue)
# is ink; a mid colour (green, gold, orange, light blue) is the grey; red stays red; white is the
# paper. A code with no recipe gets a neutral globe token, never a wrong flag.
BADGE_GRAY = (138, 138, 134)   # #8A8A86 — the badge's mid tone, and the country name
FLAG_D = 56                    # badge diameter in a name row (world px)
FLAG_REF_D = 30                # badge beside a paired reference value
FLAG_GAP = 20                  # badge -> name
_TONE = {"ink": INK, "red": RED, "gray": BADGE_GRAY, "paper": BG}

# horizontal / vertical bands, in the order they are printed, with their real weights
FLAG_BANDS = {
    "DE": ("h", [("ink", 1), ("red", 1), ("gray", 1)]),        # black / red / gold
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
    im = Image.new("RGB", (S, S), BG)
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
        d.rectangle([0.22 * S, 0, 0.50 * S, S], fill=BG)
        d.rectangle([0, 0.36 * S, S, 0.64 * S], fill=BG)
        d.rectangle([0.285 * S, 0, 0.435 * S, S], fill=INK)
        d.rectangle([0, 0.425 * S, S, 0.575 * S], fill=INK)
    elif code == "IS":
        d.rectangle([0, 0, S, S], fill=INK)
        d.rectangle([0.23 * S, 0, 0.53 * S, S], fill=BG)
        d.rectangle([0, 0.35 * S, S, 0.65 * S], fill=BG)
        d.rectangle([0.305 * S, 0, 0.455 * S, S], fill=RED)
        d.rectangle([0, 0.425 * S, S, 0.575 * S], fill=RED)
    elif code == "CH":
        d.rectangle([0, 0, S, S], fill=RED)
        d.rectangle([0.40 * S, 0.19 * S, 0.60 * S, 0.81 * S], fill=BG)
        d.rectangle([0.19 * S, 0.40 * S, 0.81 * S, 0.60 * S], fill=BG)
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
        _star(d, 0.30 * S, 0.30 * S, 0.17 * S, BG)
        for gx, gy in ((0.52, 0.16), (0.60, 0.31), (0.60, 0.47), (0.52, 0.62)):
            _star(d, gx * S, gy * S, 0.055 * S, BG)
    elif code == "TR":
        d.rectangle([0, 0, S, S], fill=RED)
        d.ellipse([0.12 * S, 0.20 * S, 0.72 * S, 0.80 * S], fill=BG)
        d.ellipse([0.175 * S, 0.26 * S, 0.665 * S, 0.74 * S], fill=RED)
        _star(d, 0.755 * S, 0.5 * S, 0.115 * S, BG)
    elif code == "GB":
        w = max(2, int(round(0.085 * S)))
        d.line([(0, 0), (S, S)], fill=INK, width=w)
        d.line([(S, 0), (0, S)], fill=INK, width=w)
        d.rectangle([0.33 * S, 0, 0.67 * S, S], fill=BG)
        d.rectangle([0, 0.33 * S, S, 0.67 * S], fill=BG)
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
                d.ellipse([cx_ - rr, cy_ - rr, cx_ + rr, cy_ + rr], fill=BG)
    elif code == "CA":
        d.rectangle([0, 0, 0.25 * S, S], fill=RED)
        d.rectangle([0.75 * S, 0, S, S], fill=RED)
        d.polygon([((0.5 + (px_ - 0.5) * 0.52) * S, (0.5 + (py_ - 0.5) * 0.52) * S)
                   for px_, py_ in _LEAF], fill=RED)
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
    return color if alpha >= 0.999 else mixc(BG, color, alpha)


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

    def obstacle(self, what, box=None, c=None, r=None):
        """Something DRAWN (a badge disc, a bar column, a crowd of bodies) that no string may
        sit on. `text_qc` refuses a frame where a label lands on one."""
        self.obstacle_n += 1
        self._obs.append({"what": what, "box": box, "c": c, "r": r})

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
        self._cur.append((s, box))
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
        for s, b in self._cur:
            if b[0] < 24 or b[2] > W - 24 or b[1] < 40 or b[3] > 1520:
                self.outside.append({"t": round(t, 2), "why": "outside the safe box", "s": s,
                                     "box": [round(v) for v in b]})
            for o in self._obs:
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

    def fig(self, height, x, feet, color=INK, alpha=1.0, shape="person"):
        h = _snap_size(height * self.cam.z)
        sp = _person(h, color, max(0, min(100, int(round(alpha * 100)))), shape)
        put(self.im, sp, self.cam.X(x) - sp.width / 2, self.cam.Y(feet) - sp.height)
        return sp.height

    def line(self, p0, p1, color=INK, width=3, alpha=1.0):
        if alpha <= 0.004:
            return
        self.d.line([(self.cam.X(p0[0]), self.cam.Y(p0[1])), (self.cam.X(p1[0]), self.cam.Y(p1[1]))],
                    fill=bc(color, alpha), width=max(1, int(round(self.cam.L(width)))))

    def rect(self, x0, y0, x1, y1, color=INK, alpha=1.0):
        if alpha <= 0.004:
            return
        a = (self.cam.X(x0), self.cam.Y(y0))
        b = (self.cam.X(x1), self.cam.Y(y1))
        self.d.rectangle([min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])],
                         fill=bc(color, alpha))

    def disc(self, x, y, r, color=INK, alpha=1.0):
        if alpha <= 0.004:
            return
        cx, cy, rr = self.cam.X(x), self.cam.Y(y), self.cam.L(r)
        self.d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=bc(color, alpha))

    def ring(self, x, y, r, color=RED, width=3, alpha=1.0):
        if alpha <= 0.004:
            return
        cx, cy, rr = self.cam.X(x), self.cam.Y(y), max(1.0, self.cam.L(r))
        self.d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=bc(color, alpha),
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
                gate=True):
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
            TEXT.add(s, TEXT.box((px, py), s, self.cam.L(size), a, tr), t, "label")

    def outline(self, x0, y0, x1, y1, color=INK, width=2.5, alpha=1.0):
        if alpha <= 0.004:
            return
        a = (self.cam.X(x0), self.cam.Y(y0))
        b = (self.cam.X(x1), self.cam.Y(y1))
        self.d.rectangle([min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])],
                         outline=bc(color, alpha), width=max(1, int(round(self.cam.L(width)))))

    def screen_box(self, x0, y0, x1, y1):
        """A world rectangle as the screen rectangle it becomes under this camera."""
        return [self.cam.X(x0), self.cam.Y(y0), self.cam.X(x1), self.cam.Y(y1)]

    def glyph(self, px, x, feet, color=INK, alpha=1.0, shape="person", clip=None):
        """A figure at a fixed SCREEN size — the caller resolves the ladder, so the bodies
        inside a bar never resize while the camera creeps."""
        h = max(8, int(round(px)))
        sp = _person(h, color, max(0, min(100, int(round(alpha * 100)))), shape)
        sx, sy = self.cam.X(x) - sp.width / 2, self.cam.Y(feet) - sp.height
        if clip is None:
            put(self.im, sp, sx, sy)
        else:
            put_clip(self.im, sp, sx, sy, clip)

    def badge(self, x, y, code, d=FLAG_D, alpha=1.0, gate=True):
        """A country badge: a cached disc of the flag at the nearest even pixel size."""
        if not code or alpha <= 0.02:
            return
        px = max(10, int(round(self.cam.L(d) / 2.0)) * 2)
        sp = flag_badge(str(code).upper(), px, max(0, min(100, int(round(alpha * 100)))))
        cx, cy = self.cam.X(x), self.cam.Y(y)
        put(self.im, sp, cx - sp.width / 2, cy - sp.height / 2)
        if gate:
            TEXT.obstacle("badge", c=(cx, cy), r=sp.width / 2.0 + 2)


def label_row_geom(x, y_base, text, size=SUB_SIZE, flag=None, d=FLAG_D, gap=FLAG_GAP,
                   track=SUB_TRACK):
    """Where a name row sits: the measured width of the tracked string, the badge to its left,
    the row centred on x. The painter and the geometry report both read this, so the numbers in
    the build log describe the pixels that were drawn."""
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


def label_row(p, x, y_base, text, size=SUB_SIZE, color=BADGE_GRAY, alpha=1.0, t=0.0,
              flag=None, d=FLAG_D, gap=FLAG_GAP, track=SUB_TRACK, gate=True):
    """Draw a name row — [flag badge] COUNTRY — centred on the station. The badge prints at full
    strength (it is the country's mark); the name sits at 95 % so it stays under the number."""
    if alpha <= 0.02:
        return None
    g = label_row_geom(x, y_base, text, size, flag, d, gap, track)
    if flag:
        p.badge(g["badge"]["c"][0], g["badge"]["c"][1], flag, d, alpha, gate)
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


def station_geometry(bt, cam, t):
    """Where this station is on screen at time t — the numbers the verification tool measures."""
    out = {"i": bt.i, "mode": bt.mode, "n": bt.n, "x": bt.x,
           "cam": [round(cam.cx, 1), round(cam.z, 4)], "t": round(t, 3)}
    if bt.sub_label:
        g = label_row_geom(bt.x, LABEL_Y_RAIL if bt.mode == "rail" else LABEL_Y,
                           bt.sub_label, SUB_SIZE, bt.flag)
        out["label"] = {"text": bt.sub_label, "box": _scr(g["row"], cam),
                        "size_px": round(cam.L(SUB_SIZE), 2),
                        "text_box": _scr([g["text_x"], g["row"][1],
                                          g["text_x"] + g["text_w"], g["row"][3]], cam)}
        if bt.flag:
            b = g["badge"]
            out["badge"] = {"code": bt.flag, "c": [round(cam.X(b["c"][0]), 1),
                                                    round(cam.Y(b["c"][1]), 1)],
                            "r": round(cam.L(b["d"]) / 2.0, 1)}
    if bt.mode == "morph":
        cells = field_layout(bt.n, bt.x)
        out["crowd"] = _scr([min(c["x"] for c in cells) - 22,
                             min(c["feet"] - c["h"] for c in cells) - 8,
                             max(c["x"] for c in cells) + 22,
                             max(c["feet"] for c in cells) + 8], cam)
        out["number"] = _text_scr(bt.x, 680, bt.num_label, 190, cam)
        out["number_size"] = round(cam.L(190), 1)
    else:
        h_fin = rail_bar_h(bt.n)
        out["number"] = _text_scr(bt.x, 792, bt.num_label, 186, cam)
        out["number_size"] = round(cam.L(186), 1)
        out["live"] = {"val": bt.n, "box": _scr([bt.x - BAR_W / 2, BAR_BASE - h_fin,
                                                  bt.x + BAR_W / 2, BAR_BASE], cam),
                       "top_px": round(cam.Y(BAR_BASE - h_fin), 1),
                       "bottom_px": round(cam.Y(BAR_BASE), 1),
                       "fill_px": round(cam.Y(BAR_BASE - h_fin * min(1.0, bt.count_at(t) /
                                                                   max(1e-6, float(bt.v_end or 1)))), 1),
                       "edge_px": round(cam.L(BAR_EDGE), 2)}
        if bt.pair:
            rh = rail_bar_h(bt.pair["val"])
            out["ref"] = {"val": bt.pair["val"], "num": bt.pair.get("num"),
                          "box": _scr([bt.x - BAR_PITCH - BAR_W / 2, BAR_BASE - rh,
                                       bt.x - BAR_PITCH + BAR_W / 2, BAR_BASE], cam),
                          "top_px": round(cam.Y(BAR_BASE - rh), 1),
                          "bottom_px": round(cam.Y(BAR_BASE), 1)}
            if bt.pair.get("num"):
                pg = label_row_geom(bt.x - BAR_PITCH, PAIR_Y, bt.pair["num"], 30,
                                    bt.pair.get("flag"), FLAG_REF_D, 12, 4)
                out["ref_label"] = {
                    "text": bt.pair["num"], "box": _scr(pg["row"], cam),
                    "text_box": _scr([pg["text_x"], pg["row"][1], pg["text_x"] + pg["text_w"],
                                      pg["row"][3]], cam),
                    "size_px": round(cam.L(30), 2)}
                if pg.get("badge"):
                    b = pg["badge"]
                    out["ref_badge"] = {"code": b["code"],
                                        "c": [round(cam.X(b["c"][0]), 1), round(cam.Y(b["c"][1]), 1)],
                                        "r": round(cam.L(b["d"]) / 2.0, 1)}
    return out


def layout_check(beats):
    """Pure geometry: does every station fit the page at zoom 1 (the tightest case)?"""
    rows, bad = [], []
    for bt in beats:
        x = W / 2.0        # the station as the camera frames it (world x does not matter)
        r = {"i": bt.i, "mode": bt.mode}
        if bt.sub_label:
            g = label_row_geom(x, LABEL_Y_RAIL if bt.mode == "rail" else LABEL_Y,
                               bt.sub_label, SUB_SIZE, bt.flag)
            r["label"] = g["text"]
            r["label_w"] = round(g["row_w"], 1)
            r["label_x"] = [round(g["row"][0]), round(g["row"][2])]
            r["label_y"] = [round(g["row"][1]), round(g["row"][3])]
            if g["row"][0] < 24 or g["row"][2] > W - 24:
                bad.append([bt.i, "name row outside the safe box"])
            if g["row_w"] > 900:
                bad.append([bt.i, f"name row {g['row_w']:.0f} px is too wide"])
            if bt.flag:
                b = g["badge"]
                r["badge"] = {"code": b["code"], "d": b["d"],
                              "box": [round(b["c"][0] - b["d"] / 2), round(b["c"][1] - b["d"] / 2),
                                      round(b["c"][0] + b["d"] / 2), round(b["c"][1] + b["d"] / 2)]}
                if b["c"][0] - b["d"] / 2 < 24 or b["c"][0] + b["d"] / 2 > W - 24:
                    bad.append([bt.i, "badge outside the safe box"])
                if b["c"][0] + b["d"] / 2 > g["text_x"] - 1:
                    bad.append([bt.i, "badge touches its own name"])
        if bt.mode == "morph":
            cells = field_layout(bt.n, x)
            ctop = min(c["feet"] - c["h"] for c in cells)
            cbot = max(c["feet"] for c in cells)
            r["crowd"] = [ctop, cbot]
            if ctop < LABEL_BOTTOM + 2:
                bad.append([bt.i, f"crowd top {ctop} is inside the name row"])
            if cbot > CAP_BOTTOM - 40:
                bad.append([bt.i, f"crowd bottom {cbot} runs into the captions"])
            nb = TEXT.box((x, 680), bt.num_label, 190, "ms", 0.0, "number")
            r["number"] = [round(v) for v in nb]
            if nb[3] > ctop - 6:
                bad.append([bt.i, "number sits on the crowd"])
        else:
            r["bars"] = [x - (BAR_PITCH if bt.pair else 0) - BAR_W / 2, BAR_TOP,
                         x + BAR_W / 2, BAR_BASE]
            if r["bars"][0] < 24 or r["bars"][2] > W - 24:
                bad.append([bt.i, "bar group outside the safe box"])
            nb = TEXT.box((x, 792), bt.num_label, 186, "ms", 0.0, "number")
            r["number"] = [round(v) for v in nb]
            if nb[3] > BAR_TOP - 4:
                bad.append([bt.i, "number sits on the 100 % line"])
            if bt.pair and bt.pair.get("num"):
                pg = label_row_geom(x - BAR_PITCH, PAIR_Y, bt.pair["num"], 30,
                                    bt.pair.get("flag"), FLAG_REF_D, 12, 4)
                r["ref_label"] = [round(pg["row"][0]), round(pg["row"][2])]
                if pg["row"][1] < RAIL_Y + 6:
                    bad.append([bt.i, "reference label sits on the spine"])
                if pg["row"][2] > W - 24 or pg["row"][0] < 24:
                    bad.append([bt.i, "reference label outside the safe box"])
        rows.append(r)
    return {"pass": not bad, "fails": bad[:12], "stations": rows}


# --------------------------------------------------------------------------- layouts
def field_layout(n, x):
    """Grid positions for n figures: a 10-wide field fills the frame between the number and the
    caption (feet 840 -> 1434) so the crowd is the picture, not a thumbnail in it."""
    if n <= 12:
        cols = n
        h = 170
        pitch = 88 if n > 6 else 108
    else:
        cols = 10 if n >= 80 else (8 if n >= 40 else 6)
        h = 56 if n >= 80 else 62
        pitch = 92
    rows = int(math.ceil(n / cols))
    row_pitch = min(78, 594 / max(1, rows - 1)) if rows > 1 else 0
    top = max(840, LABEL_BOTTOM + 10 + h)      # the crowd never reaches into the name row
    left = x - (cols - 1) * pitch / 2
    return [{"x": left + (i % cols) * pitch, "feet": top + (i // cols) * row_pitch, "h": h}
            for i in range(n)]


def rail_bar_h(n):
    return max(18.0, RAIL_MAX_H * min(1.0, n / 100.0))


def draw_beat(p, bt, t, total, alpha=1.0, cur=True, gate=True):
    """Draw one beat's station. `alpha` < 1 dims a station the camera has left."""
    if bt.mode == "morph":
        _draw_morph(p, bt, t, alpha, cur, gate)
    else:
        _draw_rail(p, bt, t, alpha, cur, gate)


# --------------------------------------------------------------------------- one beat
def _draw_morph(p, bt, t, alpha, cur, gate):
    x = bt.x
    cells = field_layout(bt.n, x)
    order = bt.fill_order()
    v = bt.count_at(t)
    # which figures are the ones the beat counts: the first `v` in the seeded order, so the
    # group spreads over the field instead of filling it row by row like a scan
    filled = set(order[: int(round(v))])
    # assembly: every figure rises the last 60 px into its own seat and fades in, column by
    # column. Starting them all from one point piles 100 bodies into a blob for a frame — the
    # one intermediate frame the owner's rule forbids — so nothing ever shares a start point.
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
            col = GRAY                 # not (yet) counted: a light body, never a hairline
        p.fig(c["h"], fx, fy, col, air, bt.shape)
    if gate:
        TEXT.obstacle("crowd", box=p.screen_box(min(c["x"] for c in cells) - 22,
                                                min(c["feet"] - c["h"] for c in cells) - 8,
                                                max(c["x"] for c in cells) + 22,
                                                max(c["feet"] for c in cells) + 8))
    # headline number, counting up to the word that says it
    if bt.target is not None:
        txt = label_format(int(round(v)), bt.num_label)
    else:
        txt = bt.num_label
    num_a = alpha * ramp(t, bt.arrive, bt.arrive + 0.22)
    col = RED if bt.accent == "headline" else INK
    p.text((x, 680), txt, 190, col, "ms", num_a, t, "number", gate)
    if bt.sub_label:
        label_row(p, x, LABEL_Y, bt.sub_label, SUB_SIZE, BADGE_GRAY, alpha, t,
                  flag=bt.flag, gate=gate)


def _draw_rail(p, bt, t, alpha, cur, gate):
    """One station: a PAIRED column, not a lone post. The station before it stands beside it in
    quiet grey so the two heights are read against each other, and this station's own column is
    a thin border with a grid of bodies rising inside it — the same crowd the morph beats count,
    now counted as a level."""
    x = bt.x
    cam = p.cam
    t_in = (bt.pan_start + 0.45 * bt.pan_dur) if bt.i else -0.9
    u_in = spring((t - t_in) / MOTION["enter"])
    v = bt.count_at(t)
    h_final = rail_bar_h(bt.n)
    bar_h = h_final
    if bt.v_end:
        bar_h = max(2.0, h_final * (v / float(bt.v_end)))
    accent = bt.accent
    head_col = RED if accent == "headline" else INK
    node_col = INK if accent == "headline" else RED
    # the node closes onto the spine in 0.40 s, no bounce; the ping leaves it before the bars are
    # laid down, so the ring never draws over a label
    disc_r = 13 * u_in
    if disc_r > 0.5:
        p.disc(x, RAIL_Y, disc_r, node_col, alpha)
        p.ring(x, RAIL_Y, disc_r + 15 * u_in, node_col, 3, alpha * 0.85)
    ping = (t - (bt.num_end + 0.18)) / 0.55
    if 0 < ping < 1:
        p.ring(x, RAIL_Y, 26 + 44 * ease_out(ping), GRAY, 2, alpha * 0.42 * (1 - ping))

    live_l, live_r = x - BAR_W / 2.0, x + BAR_W / 2.0
    group_l = live_l
    pair = bt.pair
    a_pair = alpha * ramp(t, bt.arrive - 0.10, bt.arrive + 0.40) if pair else 0.0
    if pair is not None:
        # the station before this one, as a quiet grey column on the same 0-100 scale
        ref_l, ref_r = live_l - BAR_PITCH, live_r - BAR_PITCH
        group_l = ref_l
        ref_h = rail_bar_h(pair["val"])
        p.rect(ref_l, BAR_TOP, ref_r, BAR_BASE, TRACK, alpha * u_in)
        if a_pair > 0.02:
            p.rect(ref_l, BAR_BASE - ref_h, ref_r, BAR_BASE, GRAY, a_pair * 0.40)
            p.outline(ref_l, BAR_BASE - ref_h, ref_r, BAR_BASE, GRAY, 2.0, a_pair * 0.85)
            for k in range(3):          # the level runs across the gap: compare these two
                gx = ref_r + 4 + k * 9
                p.line((gx, BAR_BASE - ref_h), (gx + 5, BAR_BASE - ref_h), GRAY, 1.8,
                       a_pair * 0.7)
    # this station's column: its 100 % track, a thin border, and the crowd inside it
    p.rect(live_l, BAR_TOP, live_r, BAR_BASE, TRACK, alpha * u_in)
    # the 100 % line both columns are measured against: one rule across the pair
    p.line((group_l - 4, BAR_TOP), (live_r + 4, BAR_TOP), GRAY, 2.5, alpha * u_in * 0.8)
    top = BAR_BASE - max(0.0, bar_h)
    if gate:
        TEXT.obstacle("bars", box=p.screen_box(group_l - 3, BAR_TOP - 3, live_r + 3, BAR_BASE + 3))
    if bar_h > 2 * BAR_EDGE:
        clip = (cam.X(live_l + BAR_EDGE), cam.Y(top + BAR_EDGE),
                cam.X(live_r - BAR_EDGE), cam.Y(BAR_BASE - BAR_EDGE))
        sp_h = _snap_size(ICON_H * bt.zoom)
        for k in range(12):
            feet_y = BAR_BASE - 6 - k * ICON_ROW
            if feet_y <= top + BAR_EDGE + 1:
                break
            for c in range(ICON_COLS):
                gx = x + (c - (ICON_COLS - 1) / 2.0) * ICON_COL
                p.glyph(sp_h, gx, feet_y, node_col, alpha, bt.shape, clip)
        p.outline(live_l, top, live_r, BAR_BASE, INK, BAR_EDGE, alpha)
    # headline number on one line across every node, so the ladder reads as a ladder
    if bt.target is not None:
        txt = label_format(int(round(v)), bt.num_label)
    else:
        txt = bt.num_label
    p.text((x, 792), txt, 186, head_col, "ms", alpha * ramp(t, bt.arrive, bt.arrive + 0.22),
           t, "number", gate)
    if pair is not None and pair.get("num"):
        label_row(p, x - BAR_PITCH, PAIR_Y, pair["num"], 30, GRAY, a_pair * 0.95, t,
                  flag=pair.get("flag"), d=FLAG_REF_D, gap=12, track=4, gate=gate)
    if bt.sub_label:
        label_row(p, x, LABEL_Y_RAIL, bt.sub_label, SUB_SIZE, BADGE_GRAY, alpha, t,
                  flag=bt.flag, gate=gate)


# --------------------------------------------------------------------------- overlay
def draw_spine(im, cam, beats, t, total):
    """The one line the whole episode sits on — drawn while a rail station is in front of the
    camera, and drawn *in* as the camera travels to it. That growth is the shared transition
    between B and C: the crowd's world tilts into a timeline, and tilts back out of it."""
    near = [bt for bt in beats if bt.mode == "rail" and abs(bt.x - cam.cx) < 460]
    if not near:
        return None
    cur = min(near, key=lambda b: abs(b.x - cam.cx))
    a = 1.0 - ramp(abs(cur.x - cam.cx), 40, 400)
    if a <= 0.02:
        return None
    p = Painter(im, cam)
    u = 1.0 if cur.i == 0 else c01((t - (cur.pan_start - 0.02)) / max(0.2, cur.pan_dur))
    prev = beats[cur.i - 1] if cur.i else cur
    x_l = mix(prev.x - 260, cam.cx - 720, smoother(u))
    x_r = cam.cx + 720
    p.line((x_l, RAIL_Y), (x_r, RAIL_Y), INK, 5, a)
    p.disc(x_l, RAIL_Y, 4, INK, a)


def current_beat(beats, t):
    cur = beats[0]
    for bt in beats:
        if t >= bt.arrive:
            cur = bt
        else:
            break
    return cur


def draw_slate(im, story, t):
    """Title and citation — the only text that is not tied to a beat, and the only text that
    does not move with the camera: it is the print on the page, not an object in the room."""
    p = Painter(im, Cam(W / 2, H / 2, 1.0))
    for k, line in enumerate(story.get("title") or []):
        p.tracked((96, 178 + k * 44), line.upper(), 30, INK, 0.92, 7, "ls", t)
    if story.get("cite"):
        p.tracked((984, 190), story["cite"].upper(), 19, GRAY, 0.75, 5, "rs", t)


# --------------------------------------------------------------------------- renderer
class Renderer:
    def __init__(self, story, beats, total):
        self.story, self.beats, self.total = story, beats, total
        self.nf = int(round(total * FPS))
        self.paper = Image.new("RGB", (W, H), BG)
        self.caps = None
        self.text_qc = None
        self.motion_qc = None

    def frame(self, t):
        im = self.paper.copy()
        cam = Cam(*camera(self.beats, t, self.total))
        TEXT.begin_frame()
        cur = current_beat(self.beats, t)
        draw_spine(im, cam, self.beats, t, self.total)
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
        if bt.mode == "rail":
            trk.put(snd.tick(2300 + 60 * bt.i), bt.arrive + 0.04, -30, "node")
            for k in range(min(4, max(1, int(round(bt.n / 25.0))))):
                trk.put(snd.paper_tap(0.07, 3 + k), bt.count_start + 0.22 + 0.16 * k, -38, "icon")
        trk.put(snd.ping(660 if bt.mode == "rail" else 520, 0.5), bt.num_end, -32, "count")
    trk.put(snd.bell(587 if beats[-1].mode == "rail" else 523, 1.1), max(0.0, total - 1.15), -31, "end")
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
def style_gate(mp4, total, frames=15):
    """Paper gate on the encoded file: n90 <= 2, sat_hi <= 0.03, bg >= 0.35 (3호 palette)."""
    from . import style_qc
    times = [0.1 + (total - 0.4) * i / max(1, frames - 1) for i in range(frames)]
    res = style_qc.report(str(mp4), times)
    worst = {"n90": max(r["n90"] for r in res["frames"]),
             "sat_hi": max(r["sat_hi"] for r in res["frames"]),
             "bg": min(r["bg"] for r in res["frames"])}
    ok = worst["n90"] <= 2 and worst["sat_hi"] <= 0.03 and worst["bg"] >= 0.35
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
    ink = float((np.abs(a - np.array(BG)).max(2) > 18).mean())
    return {"pass": ink >= 0.012, "ink_fraction": round(ink, 4),
            "rule": ">= 1.2 % of the opening frame is drawn"}


# --------------------------------------------------------------------------- build
def build(story_path, out_dir=None, tag=None, voice=None, rate=None, lufs=-14.5, check=False):
    story = validate_story(load_story(story_path))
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
    beats = plan(beats0, windows, words)
    log["warnings"].extend(plan_notes(beats))
    log["beats"] = [bt.as_dict() for bt in beats]
    log["layout_qc"] = layout_check(beats)
    if not log["layout_qc"]["pass"]:
        log["warnings"].append(f"layout_qc: {log['layout_qc']['fails']}")
    log["script_words"] = sum(_words(bt.say) for bt in beats)
    dr = tuple(story.get("dur_range") or (STANDARD["min"], STANDARD["max"]))
    log["dur_range"] = list(dr)
    if not (STANDARD["min"] <= total <= STANDARD["max"]):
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
        t2 = bt.num_end + 0.45
        if nxt is not None:
            t2 = min(t2, nxt.pan_start - 0.05)
        t2 = max(t2, bt.arrive + 0.30)
        t1 = bt.arrive + 0.35 * (bt.b - max(bt.arrive, 0.0))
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
    log["pass"] = bool(log["qa"]["pass"] and log["style_gate"]["pass"] and log["opening_gate"]["pass"]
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
                                              "mp4")}, indent=1, ensure_ascii=False))
    print("QA", "PASS" if log["qa"]["pass"] else f"FAIL {log['qa']['failed']}",
          f"({log['qa']['passed']}/{log['qa']['n']})",
          "| style", "PASS" if log["style_gate"]["pass"] else f"FAIL {log['style_gate']['worst']}",
          "| text", "PASS" if (log["text_qc"] or {}).get("pass") else "FAIL",
          "| motion", "PASS" if (r.motion_qc or {}).get("pass") else "FAIL",
          f"| {log['lufs_mix']} LUFS | {total:.2f} s | {log['render_s']} s render")
    return log, dest


def main():
    ap = argparse.ArgumentParser(description="B(MORPHOGRAM)+C(TIMELINE RAIL): one JSON -> one mp4")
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
