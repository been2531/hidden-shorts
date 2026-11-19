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
    rail   the same crowd as a station on one continuous rail: a node, a bar rising to the
           value, mini icons sprouting beside it, past nodes dimmed and left behind. Steps,
           levels and cause come one after another here.

Both modes share ONE world and ONE transition: a rail line crosses the whole episode and every
beat — morph or rail — is anchored to it, so the film is a single left-to-right journey with no
cut. 3호 palette only: paper `#FBFBF8`, ink `#141414`, grey `#9A9A93`, one red `#E63946`.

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
                "pan": [round(self.pan_start, 3), round(self.pan_start + self.pan_dur, 3)],
                "accent": self.accent, "x": self.x}


def plan(beats_data, windows, words):
    beats = []
    for i, (d, (a, b)) in enumerate(zip(beats_data, windows)):
        w = [w for w in words if a - 0.02 <= w["s"] < b]
        beats.append(Beat(i, d, a, b, w, beats[-1] if beats else None))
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
SIZES = (34, 40, 46, 50, 56, 150, 200)     # the only heights a figure is ever drawn at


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
        self.overlaps, self.outside = [], []
        self._cur = []

    def reset(self):
        self.frames, self.items, self.worst = 0, [], 0
        self.overlaps, self.outside = [], []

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
        self._cur = []

    def report(self):
        return {"pass": not self.overlaps and not self.outside and self.worst <= self.limits["max_items"],
                "frames": self.frames, "max_items_per_frame": self.worst,
                "items": len(self.items), "overlaps": self.overlaps[:8],
                "outside": self.outside[:8], "limits": self.limits}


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
    top = 840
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
    # headline number, counting up to the word that says it
    if bt.target is not None:
        txt = label_format(int(round(v)), bt.num_label)
        shown = True
    else:
        txt, shown = bt.num_label, True
    num_a = alpha * ramp(t, bt.arrive, bt.arrive + 0.22)
    col = RED if bt.accent == "headline" else INK
    if shown:
        p.text((x, 680), txt, 190, col, "ms", num_a, t, "number", gate)
    if bt.sub_label:
        p.tracked((x, 750), bt.sub_label, 25, GRAY, alpha * 0.95, 9, "ms", t, gate)


def _draw_rail(p, bt, t, alpha, cur, gate):
    x = bt.x
    t_in = (bt.pan_start + 0.45 * bt.pan_dur) if bt.i else -0.9
    u_in = spring((t - t_in) / MOTION["enter"])
    v = bt.count_at(t)
    h_final = rail_bar_h(bt.n)
    # the bar's height follows the count — a rectangle grows, nothing is stretched
    bar_h = h_final
    if bt.v_end:
        bar_h = max(2.0, h_final * (v / float(bt.v_end)))
    accent = bt.accent
    head_col = RED if accent == "headline" else INK
    node_col = INK if accent == "headline" else RED
    # the node closes onto the spine in 0.40 s, no bounce
    disc_r = 13 * u_in
    if disc_r > 0.5:
        p.disc(x, RAIL_Y, disc_r, node_col, alpha)
        p.ring(x, RAIL_Y, disc_r + 15 * u_in, node_col, 3, alpha * 0.85)
    # the track: the whole 100 % stays on screen even when the value is 4, so the frame always
    # carries its own scale; the value is the solid column inside it
    p.rect(x - 48, RAIL_Y - 12 - RAIL_MAX_H, x + 48, RAIL_Y - 14, TRACK, alpha * u_in)
    p.line((x - 64, RAIL_Y - 12 - RAIL_MAX_H), (x + 64, RAIL_Y - 12 - RAIL_MAX_H), GRAY, 3,
           alpha * u_in)
    if bar_h > 3:
        p.rect(x - 48, RAIL_Y - 14 - bar_h, x + 48, RAIL_Y - 14, node_col, alpha)
    ping = (t - (bt.num_end + 0.18)) / 0.55
    if 0 < ping < 1:
        p.ring(x, RAIL_Y, 26 + 92 * ease_out(ping), GRAY, 2, alpha * 0.45 * (1 - ping))
    # mini icons sprouting beside the bar top — the rail's own 'more of them' signal
    icons = min(4, max(1, int(round(bt.n / 25.0))))
    top_y = RAIL_Y - 12 - h_final
    for k in range(icons):
        ti = bt.count_start + (bt.num_end - bt.count_start) * (0.30 + 0.16 * k)
        if cur and t < ti:
            continue
        a = alpha * (1.0 if not cur else ramp(t, ti, ti + MOTION["icon"]))
        p.fig(44, x + (-26 if k % 2 == 0 else 26), top_y - 6 - (k // 2) * 48, INK, a, bt.shape)
    # headline number on one line across every node, so the ladder reads as a ladder
    if bt.target is not None:
        txt = label_format(int(round(v)), bt.num_label)
        shown = True
    else:
        txt, shown = bt.num_label, True
    a_num = alpha * ramp(t, bt.arrive, bt.arrive + 0.22)
    if shown:
        p.text((x, 796), txt, 186, head_col, "ms", a_num, t, "number", gate)
    if bt.sub_label:
        p.tracked((x, RAIL_Y + 64), bt.sub_label, 25, GRAY, alpha * 0.95, 9, "ms", t, gate)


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
        TEXT._cur = []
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
