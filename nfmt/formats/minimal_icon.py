"""Probe 3 — 순백 미니멀 JSON 엔진 (Sprouts / Tapakapa 계열).

Off-white canvas, ink line figures, exactly one accent (red). The art direction never
changes between presets: `#FBFBF8` paper, `#141414` ink, `#9A9A93` grey, one red
`#E63946`, Poppins ExtraBold / Bold, no neon, no glow, no photo, no dark box.

What changed in v2 is where the composition comes from: a story JSON now decides both the
narration and, beat by beat, which preset draws the frame.

    python3 -m nfmt.build minimal_icon                     # The Bystander Effect (built in)
    python3 -m nfmt.build minimal_icon --story episodes/hs_v3_csat.json

Presets (`beats[].scene`):

    figure_row    one row of identical witnesses — count / emphasis / step-forward / join,
                  with up to two big numbers and a citation. Spans the whole episode
                  (it is one continuous choreography, not one beat).
    grid_100      a field of figures — 10×10 for a rate, 4×7 for one exam room; N of them
                  snap red (`marked`), or one red figure hops seat to seat (`flicker`) until a
                  `lock` cue stops it and the ending takes over: the room empties (`cull`),
                  he is left alone in the middle of the paper and the camera pushes in on him
                  (`isolate_zoom`), or a ring squeezes onto him (`lock_ring`).
                  A big number lands on its word.
    bar_compare   thin proportional bars with the value and its label; one emphasis figure
                  top-right (a total, a multiple, a year count).
    split_vs      top/bottom contrast, dashed divider and "VS"; a big number per half.

Spacing rules the presets enforce so a frame reads in a fifth of a second: whatever stands
for a number is counted exactly (`figures: 2` draws two people), and one canvas element
means one thing.

Text on the canvas is a number and a 1-3 word label — never a sentence. The explanation is
the `edge-tts` voice plus the 1-3 word caption at the bottom; `TextBudget` measures every
string the canvas draws and the build log carries its verdict (`text_qc`).

Every timing is derived from the edge-tts WordBoundary clock that the repo already uses, so
a beat lands on the word that names it. `nfmt/SCHEMA_MINIMAL_ICON.md` is the authoring
contract (the Grok bot writes JSON only).
"""
import json
import math
import random
import sys

from PIL import Image, ImageDraw

from .. import draw as D
from .. import snd
from ..config import H, HS_REPO, W
from .. import config

sys.path.insert(0, str(HS_REPO))
from amp.captions import DANGLING_ENDS, chunk as amp_chunk  # noqa: E402

BG = (251, 251, 248)      # #FBFBF8 warm off-white
INK = (20, 20, 20)        # #141414
GRAY = (154, 154, 147)    # #9A9A93 secondary
RED = (230, 57, 70)       # #E63946 — the only accent
HAIR = (224, 224, 218)    # hairlines / empty ring track

F_TITLE = config.F_PILL
F_LABEL = config.F_LABEL

PRESETS = ("figure_row", "grid_100", "bar_compare", "split_vs")

# canvas text budget: a number or a short label, a handful of them per frame
TEXT_LIMITS = {"max_items": 12, "max_words": 4, "max_chars": 30}

# The 3호 episode standard (measured, not invented): the 20 reference channels sit at a
# 30-56 s median and the 3호 line is built to land there too — 35-50 s in 5-7 beats, so the
# 기승전결 has room for a turn instead of a single number. Anything under `warn_below` still
# renders (short tests and the built-in demo exist) but carries `short_duration_warn` in the
# build log, so a sub-25 s cut cannot quietly pass as a finished episode.
STANDARD_SEC = {"min": 35.0, "max": 50.0, "warn_below": 25.0, "beats": (5, 7)}

CAP_BOTTOM = 1560
CAP_SIZE = 58

DEFAULT_PADS = {"lead": 0.30, "gap": 0.42, "tail": 0.85}
DEFAULT_ENCODE = {"crf": 18, "preset": "medium", "noise": 0.9}


# --------------------------------------------------------------------------- story
# The built-in episode: the 68-second Bystander probe, now expressed as data. Rendered
# frames are identical to the v1 renderer (same cues, same numbers, same geometry).
DEFAULT_STORY = {
    "version": 2,
    "id": "bystander",
    "legacy_demo": True,          # the 17 s v1 regression: exempt from the 35-50 s standard
    "out_name": "hs_style3_minimal_icon.mp4",
    "dur_range": [15.0, 22.0],
    "pads": dict(DEFAULT_PADS),
    "encode": dict(DEFAULT_ENCODE),
    "title": ["The Bystander", "Effect"],
    "cite": "DARLEY & LATANÉ, 1968",
    "row": {"count": 10, "pitch": 76, "height": 222, "feet": 1130, "center": 540,
            "emphasis": 4, "join": [2, 3, 5, 6], "rest": [0, 1, 7, 8, 9]},
    "victim": {"x": 540, "y": 1282, "length": 300},
    "numbers": [{"text": "85%", "label": "ALONE", "color": "ink"},
                {"text": "31%", "label": "4 OTHERS PRESENT", "color": "red"}],
    "cues": {
        "in":     {"beat": 0, "offset": -0.85},
        "victim": {"beat": 0, "offset": -0.50},
        "impact": {"at": "collapses", "offset": -0.02},
        "push":   {"beat": 1, "offset": -0.05},
        "pulse":  {"at": "moves", "offset": -0.10},
        "out":    {"beat": 2, "offset": -0.30},
        "one":    {"beat": 2, "offset": -0.10},
        "n1":     {"at": "eighty", "offset": 0.02},
        "n2":     {"at": "four", "offset": 0.02},
        "swap":   {"at": "thirty", "offset": 0.02},
        "back":   {"beat": 4, "offset": 0.22},
        "cite":   {"beat": 4, "offset": 0.95},
        "last":   {"at": "quieter", "offset": -0.05},
    },
    "beats": [
        {"scene": "figure_row", "text": "A man collapses in a crowded street."},
        {"scene": "figure_row", "text": "Ten people see him. Nobody moves."},
        {"scene": "figure_row", "text": "Alone, eighty five percent would help."},
        {"scene": "figure_row", "text": "With four others watching, thirty one."},
        {"scene": "figure_row", "text": "Psychologists call it diffusion of responsibility."},
        {"scene": "figure_row",
         "text": "The crowd doesn't make you safer. It makes you quieter."},
    ],
}

CUE_HELP = ("cues are {beat: N, offset: s} or {at: 'word', offset: s}; "
            "'at' finds the word in the whole track (optionally in_beat: N)")


def _err(msg):
    raise SystemExit(f"minimal_icon story: {msg}")


def load_story(src):
    """None -> built-in Bystander; dict -> used as is; str/Path -> JSON file."""
    if src is None:
        story = json.loads(json.dumps(DEFAULT_STORY))
    elif isinstance(src, dict):
        story = json.loads(json.dumps(src))
    else:
        try:
            story = json.loads(open(str(src), encoding="utf-8").read())
        except FileNotFoundError:
            _err(f"story file not found: {src}")
        except json.JSONDecodeError as e:
            _err(f"{src} is not valid JSON ({e})")
    validate_story(story)
    return story


def validate_story(s):
    """Fail loudly and in English: the Grok bot authors these files, not a person."""
    if not isinstance(s, dict):
        _err("the file must be a JSON object")
    beats = s.get("beats")
    if not isinstance(beats, list) or not beats:
        _err("`beats` must be a non-empty list")
    if len(beats) > 14:
        _err("at most 14 beats (a 3호 episode is 5-7 beats over 35-50 s)")
    for i, b in enumerate(beats):
        where = f"beats[{i}]"
        if not isinstance(b, dict):
            _err(f"{where} must be an object")
        if not str(b.get("text", "")).strip():
            _err(f"{where}.text is the narration line and cannot be empty")
        sc = b.setdefault("scene", "figure_row")
        if sc not in PRESETS:
            _err(f"{where}.scene {sc!r} is not one of {list(PRESETS)}")
        if sc == "grid_100":
            b.setdefault("count", 100)
            b.setdefault("cols", 10)
            if int(b["count"]) > int(b["cols"]) * 20:
                _err(f"{where}: grid count {b['count']} is too large")
            if int(b.get("marked", 0)) > int(b["count"]):
                _err(f"{where}: marked {b.get('marked')} > count {b['count']}")
        if sc == "grid_100" and b.get("flicker") and b.get("marked"):
            _err(f"{where}: flicker and marked are exclusive — a hopping figure is not a count")
        z = b.get("isolate_zoom")
        if z is not None:
            if not isinstance(z, dict):
                _err(f"{where}.isolate_zoom must be an object like {{\"to\": 1.9, \"dur\": 1.1}}")
            if float(z.get("to", 1.9)) < 1.0:
                _err(f"{where}.isolate_zoom.to must be >= 1.0 (a push-in, not a pull-back)")
        if sc == "bar_compare":
            rows = b.get("rows")
            if not isinstance(rows, list) or not 1 <= len(rows) <= 6:
                _err(f"{where}.rows must list 1-6 bars")
            for j, r in enumerate(rows):
                if not isinstance(r, dict) or not str(r.get("label", "")).strip():
                    _err(f"{where}.rows[{j}].label is required")
                try:
                    r["value"] = float(r.get("value"))
                except (TypeError, ValueError):
                    _err(f"{where}.rows[{j}].value must be a number")
        if sc == "split_vs":
            for half in ("top", "bottom"):
                h = b.get(half)
                if not isinstance(h, dict) or not str(h.get("number", "")).strip():
                    _err(f"{where}.{half}.number is required for split_vs")
    for field, txt in canvas_strings(s):
        short = " ".join(str(txt).split())
        if len(short.split()) > TEXT_LIMITS["max_words"] or len(short) > TEXT_LIMITS["max_chars"]:
            _err(f"{field} {txt!r} is longer than a canvas label "
                 f"({TEXT_LIMITS['max_words']} words / {TEXT_LIMITS['max_chars']} chars) — "
                 "the sentence belongs in `text` (the voice), not on the canvas")
    if not any(b["scene"] == "figure_row" for b in beats):
        s.setdefault("cues", {})
        for k in ("title", "numbers", "row", "victim", "cite"):
            s.pop(k, None)
    if s.get("legacy_demo"):
        return s                        # the built-in 17 s regression keeps its old contract

    # Stage 1 gate: a beat is only written on top of a source list. A story without it is
    # refused before a single TTS call, so an episode cannot be invented from a topic alone.
    src = s.get("research_sources")
    if not isinstance(src, list) or len(src) < 2:
        _err("`research_sources` is required — at least two {url, fact} entries from Stage 1 "
             "(official/primary sources) before a beat is written; "
             "see nfmt/PIPELINE_MINIMAL_ICON.md")
    for i, e in enumerate(src):
        if not isinstance(e, dict):
            _err(f"research_sources[{i}] must be an object with url and fact")
        if not str(e.get("url", "")).startswith("http"):
            _err(f"research_sources[{i}].url must be the source page (http...)")
        if len(str(e.get("fact", "")).strip()) < 20:
            _err(f"research_sources[{i}].fact must state the verified fact, not a topic word")
    return s


def story_notes(s):
    """Soft findings about a story: logged as build warnings, never a refusal."""
    if s.get("legacy_demo"):
        return []
    out = []
    lo, hi = STANDARD_SEC["beats"]
    beats = s.get("beats") or []
    if not lo <= len(beats) <= hi:
        out.append(f"standard: {len(beats)} beats — a 3호 episode runs {lo}-{hi} beats over "
                   f"{STANDARD_SEC['min']:.0f}-{STANDARD_SEC['max']:.0f} s")
    if not isinstance(s.get("angles"), list) or not s.get("angles"):
        out.append("stage1: `angles` is empty — list the methods/angles the beats cover")
    dr = s.get("dur_range") or []
    if len(dr) == 2 and float(dr[0]) < STANDARD_SEC["min"]:
        out.append(f"standard: dur_range {list(dr)} opens below the "
                   f"{STANDARD_SEC['min']:.0f} s floor")
    return out


def canvas_strings(story):
    """Every label the canvas will draw. A beat's `text` is spoken, not drawn, so it is not
    here; the captions are the subtitle layer and are not here either."""
    out = []
    for line in story.get("title") or []:
        out.append(("title", line))
    if story.get("cite"):
        out.append(("cite", story["cite"]))
    for i, b in enumerate(story.get("beats") or []):
        for k in ("kicker", "sub", "emphasis", "emphasis_sub", "divider_label"):
            if b.get(k):
                out.append((f"beats[{i}].{k}", b[k]))
        for j, nb in enumerate(b.get("numbers") or []):
            out.append((f"beats[{i}].numbers[{j}].text", nb.get("text")))
            if nb.get("label"):
                out.append((f"beats[{i}].numbers[{j}].label", nb["label"]))
        for j, r in enumerate(b.get("rows") or []):
            out.append((f"beats[{i}].rows[{j}].label", r.get("label")))
            if r.get("note"):
                out.append((f"beats[{i}].rows[{j}].note", r["note"]))
        for half in ("top", "bottom"):
            h = b.get(half) or {}
            for k in ("kicker", "label", "number"):
                if h.get(k):
                    out.append((f"beats[{i}].{half}.{k}", h[k]))
    return out


# --------------------------------------------------------------------------- text budget
class TextBudget:
    """How much text is allowed on the canvas, measured on the frames that are actually drawn.

    A minimal-icon frame carries a big number and a 1-3 word label; the sentence lives in the
    voice and the bottom caption. This ledger is fed by the drawing helpers (`text_on`,
    `text_tile`), so it counts what reached the pixels rather than what the JSON promised.
    `InkCaptions.draw` is not wired to it: the caption is the subtitle layer, not canvas art.
    """

    def __init__(self, limits=None):
        self.limits = dict(limits or TEXT_LIMITS)
        self.reset()

    def reset(self):
        self.frames = 0
        self.items = []
        self.t = 0.0
        self.worst_items = 0
        self.worst_frame = None
        self.longest = ""
        self.overlong = []
        self.heavy = []

    def add(self, s):
        s = " ".join(str(s).split())
        if not s:
            return
        self.items.append(s)
        if len(s) > len(self.longest):
            self.longest = s
        if (len(s.split()) > self.limits["max_words"]
                or len(s) > self.limits["max_chars"]):
            self.overlong.append(s)

    def begin_frame(self, t):
        self.items = []
        self.t = float(t)

    def end_frame(self):
        self.frames += 1
        if len(self.items) > self.worst_items:
            self.worst_items, self.worst_frame = len(self.items), round(self.t, 2)
        if len(self.items) > self.limits["max_items"]:
            self.heavy.append(round(self.t, 2))

    def report(self):
        return {"pass": not self.overlong and not self.heavy,
                "frames": self.frames,
                "worst_items": self.worst_items,
                "worst_frame_s": self.worst_frame,
                "longest": self.longest,
                "overlong": sorted(set(self.overlong))[:8],
                "heavy_frames_s": self.heavy[:8],
                "limits": dict(self.limits)}


TEXT = TextBudget()


# --------------------------------------------------------------------------- text helpers
def text_on(im, xy, s, fnt, color, tracking=0, anchor="ls", alpha=255):
    """Text with a REAL alpha fade.

    PIL writes a 4-tuple fill's alpha into the glyph's antialiased edge only, so drawing a
    fading label straight onto the canvas leaves a hollow outline instead of a faint label.
    Render the glyphs into a transparent tile at full opacity, scale that tile's alpha, and
    composite: same glyph positions, correct fade.
    """
    if alpha <= 0 or s is None or s == "":
        return
    s = str(s)
    TEXT.add(s)
    tw = tracked_w(fnt, s, tracking)
    padx, pady = 8, 8
    w = int(tw) + 2 * padx + 2
    h = int(fnt.size * 1.6) + 2 * pady
    tile = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    td = ImageDraw.Draw(tile)
    if anchor[0] == "m":
        ax, ay = w / 2.0, h / 2.0
    elif anchor[0] == "r":
        ax, ay = padx + tw, pady + fnt.size
    else:
        ax, ay = padx, pady + fnt.size
    fill = color + (255,)
    if tracking:
        if anchor[0] == "m":
            D.tracked(td, (w / 2.0, h / 2.0), s, fnt, fill, tracking=tracking, anchor="mm")
        else:
            D.tracked(td, (padx, pady + fnt.size), s, fnt, fill, tracking=tracking, anchor="ls")
    else:
        td.text((ax, ay), s, font=fnt, fill=fill, anchor=anchor)
    if alpha < 255:
        tile.putalpha(tile.getchannel("A").point(lambda v: int(v * alpha / 255)))
    im.alpha_composite(tile, (int(xy[0] - ax), int(xy[1] - ay)))


def kicker(im, xy, text, size=30, color=GRAY, tracking=8, anchor="ls", alpha=255, max_w=888):
    """Tracked small label. Right anchors are honoured (`anchor[0] == 'r'`), and the text
    shrinks instead of running off the 1080 frame."""
    if not text:
        return 0.0
    s = str(text).upper()
    f = D.font(F_LABEL, size)
    total = tracked_w(f, s, tracking)
    while size > 14 and total > max_w:
        size -= 1
        f = D.font(F_LABEL, size)
        total = tracked_w(f, s, tracking)
    x = xy[0]
    if anchor[0] == "r":
        x = xy[0]
    elif anchor[0] == "m":
        x = xy[0]
    return text_on(im, (x, xy[1]), s, f, color, tracking=tracking, anchor=anchor, alpha=int(alpha))


def tracked_w(fnt, s, tracking=0):
    """Width exactly as D.tracked draws it (per-character, not getlength)."""
    return sum(fnt.getlength(c) for c in s) + tracking * max(0, len(s) - 1)


def text_tile(text, fnt, color, tracking=0, pad=48, anchor="ls"):
    """Pre-rendered RGBA tile plus the point its `anchor` occupies inside the tile.
    Anchors: ls (left baseline), rs (right baseline), mm (centre)."""
    s = str(text)
    TEXT.add(s)
    tw = tracked_w(fnt, s, tracking)
    w = int(tw) + 2 * pad
    if anchor[0] == "m":
        h = int(fnt.size * 1.5) + 2 * pad
        at, origin = (w / 2.0, h / 2.0), (w / 2.0, h / 2.0)
        draw_anchor = "mm"
    else:
        h = int(fnt.size * 1.9) + 2 * pad
        at = (pad, pad + fnt.size)
        origin = (pad + (tw if anchor[0] == "r" else 0), pad + fnt.size)
        draw_anchor = "ls"
    tile = Image.new("RGBA", (max(2, w), max(2, h)), (0, 0, 0, 0))
    td = ImageDraw.Draw(tile)
    fill = color + (255,)
    if tracking:
        D.tracked(td, (at[0] if draw_anchor != "ls" else at[0], at[1]), s, fnt, fill,
                  tracking=tracking, anchor=draw_anchor)
    else:
        td.text(at, s, font=fnt, fill=fill, anchor=draw_anchor)
    return tile, origin[0], origin[1]


def paste_tile(im, tile, ox, oy, x, y, scale=1.0, alpha=255):
    """Composite a tile so its left-baseline origin lands on (x, y)."""
    if alpha <= 0:
        return
    t = tile
    if abs(scale - 1.0) > 0.001:
        t = t.resize((max(1, int(t.width * scale)), max(1, int(t.height * scale))),
                     Image.LANCZOS)
    if alpha < 255:
        t = t.copy()
        t.putalpha(t.getchannel("A").point(lambda v: int(v * alpha / 255)))
    im.alpha_composite(t, (int(x - ox * (t.width / tile.width)),
                           int(y - oy * (t.height / tile.height))))


def dashed_line(d, p0, p1, color, width=3, dash=14, gap=10, alpha=255):
    (x0, y0), (x1, y1) = p0, p1
    L = math.hypot(x1 - x0, y1 - y0)
    n = max(1, int(L // (dash + gap)))
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    for i in range(n):
        a = i * (dash + gap)
        b = min(a + dash, L)
        d.line([(x0 + ux * a, y0 + uy * a), (x0 + ux * b, y0 + uy * b)],
               fill=color + (int(alpha),), width=width)


def arrow_head(d, tip, direction, color, size=16, width=3, alpha=255):
    a = math.atan2(direction[1], direction[0])
    for s in (+1, -1):
        b = a + s * math.radians(150)
        d.line([tip, (tip[0] + size * math.cos(b), tip[1] + size * math.sin(b))],
               fill=color + (int(alpha),), width=width)


# --------------------------------------------------------------------------- figure sprite
@D.lru_cache(maxsize=512)
def _fig(height, color, filled, ss=3):
    """One witness. 100x300 design box, stroke 9 → line-icon look (Sprouts), or a solid
    silhouette when `filled` (the one red person who cannot move)."""
    h = max(8, int(round(height)))
    w = max(4, int(round(h * 100 / 300)))
    im = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    k = h * ss / 300.0
    cx = w * ss / 2.0

    def S(v):
        return v * k

    lw = max(2, int(round(9 * k)))
    col = color + (255,)

    def seg(p0, p1, wd):
        d.line([p0, p1], fill=col, width=int(round(wd)))
        r = wd / 2.0
        for p in (p0, p1):                      # round caps
            d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=col)

    head = [cx - S(27), S(6), cx + S(27), S(60)]
    body = [cx - S(24), S(66), cx + S(24), S(196)]
    arms = ((cx - S(21), S(88), cx - S(33), S(150)), (cx + S(21), S(88), cx + S(33), S(150)))
    legs = ((cx - S(10), S(196), cx - S(14), S(292)), (cx + S(10), S(196), cx + S(14), S(292)))
    if filled:
        d.ellipse(head, fill=col)
        d.rounded_rectangle(body, radius=S(12), fill=col)
        for x0, y0, x1, y1 in arms:
            seg((x0, y0), (x1, y1), S(9))
        for x0, y0, x1, y1 in legs:
            seg((x0, y0), (x1, y1), S(11))
    else:
        d.ellipse(head, outline=col, width=lw)
        d.rounded_rectangle(body, radius=S(12), outline=col, width=lw)
        for x0, y0, x1, y1 in arms:
            seg((x0, y0), (x1, y1), lw)
        for x0, y0, x1, y1 in legs:
            seg((x0, y0), (x1, y1), lw)
    return im.resize((w, h), Image.LANCZOS)


@D.lru_cache(maxsize=64)
def _victim(length, ss=3):
    """The same body, collapsed: head left, torso flat, one arm up, legs bent.
    Solid red — the one thing on the canvas that is filled, not drawn."""
    L = max(12, int(round(length)))
    w, h = L, max(6, int(round(L * 100 / 300)))
    im = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    k = w * ss / 300.0
    col = RED + (255,)

    def S(v):
        return v * k

    def seg(p0, p1, wd):
        d.line([p0, p1], fill=col, width=int(round(wd)))
        r = wd / 2.0
        for p in (p0, p1):
            d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=col)

    d.ellipse([S(8), S(24), S(60), S(76)], fill=col)
    d.rounded_rectangle([S(56), S(26), S(178), S(74)], radius=S(15), fill=col)
    seg((S(78), S(34)), (S(104), S(8)), S(10))
    seg((S(172), S(40)), (S(232), S(30)), S(12))
    seg((S(232), S(30)), (S(288), S(44)), S(10))
    seg((S(172), S(60)), (S(236), S(70)), S(12))
    seg((S(236), S(70)), (S(290), S(74)), S(10))
    return im.resize((w, h), Image.LANCZOS)


def put_fig(im, height, color, filled, x, feet, alpha=1.0, scale=1.0):
    sp = _fig(height, color, filled)
    if scale != 1.0:
        sp = sp.resize((max(1, int(sp.width * scale)), max(1, int(sp.height * scale))),
                       Image.LANCZOS)
    if alpha < 1.0:
        sp = sp.copy()
        sp.putalpha(sp.getchannel("A").point(lambda v: int(v * alpha)))
    im.alpha_composite(sp, (int(x - sp.width / 2), int(feet - sp.height)))


# --------------------------------------------------------------------------- captions (ink)
class InkCaptions:
    """1-3 word chunks from the repo contract (`amp.captions.chunk`), drawn in ink.
    No stroke and no box: the background is paper, so contrast comes from colour, not shadow."""

    SIZE = CAP_SIZE
    STROKE = 0

    def __init__(self, words, total, max_w=900, cuts=None):
        self.words = [dict(w) for w in words]
        self.total = total
        self.max_w = max_w
        fits = lambda txt: D.font(F_TITLE, self.SIZE).getlength(txt) <= max_w
        self.chunks = self._balance(amp_chunk(self.words, max_words=3, max_chars=20, fits=fits), fits)
        self.chunks = self._split_at_cuts(self.chunks, cuts or [])
        widest = max((self._w(c) for c in self.chunks), default=0.0)
        self.top = CAP_BOTTOM - int(self.SIZE * 0.74)
        self.safe = {"ok": self.top >= 300 and CAP_BOTTOM <= 1632 and widest <= max_w,
                     "min_y": int(self.top), "max_y": int(CAP_BOTTOM), "widest_px": int(widest),
                     "bottom_margin_px": 1920 - CAP_BOTTOM,
                     "bottom_margin_pct": round((1920 - CAP_BOTTOM) / 19.2, 1)}

    def _w(self, ch):
        return D.font(F_TITLE, self.SIZE).getlength(self._txt(ch))

    @staticmethod
    def _txt(ch):
        return " ".join(w["w"].upper() for w in ch)

    def _balance(self, chunks, fits):
        out = [list(c) for c in chunks]
        for i in range(len(out) - 1):
            while len(out[i]) > 1 and out[i][-1]["w"].lower().strip(".,?!") in DANGLING_ENDS:
                if not fits(self._txt(out[i + 1] + [out[i][-1]])):
                    break
                out[i + 1].insert(0, out[i].pop())
        final = []
        for c in out:
            if len(c) > 1 and not fits(self._txt(c)):
                final.append([c[0]])
                final.append(c[1:])
            else:
                final.append(c)
        return [c for c in final if c]

    def _split_at_cuts(self, chunks, cuts):
        """A caption never straddles a hard scene cut: the last word before the cut ends the
        chunk, the first word after it starts the next one."""
        if not cuts:
            return chunks
        out = []
        for c in chunks:
            cur = []
            for w in c:
                if cur and any(cur[-1]["s"] < cut <= w["s"] for cut in cuts):
                    out.append(cur)
                    cur = []
                cur.append(w)
            if cur:
                out.append(cur)
        return [c for c in out if c]

    def report(self):
        return {"events": len(self.chunks), "chunks": len(self.chunks), "overflow": [],
                "words": len(self.words), "script_words": len(self.words), "safe_zone": self.safe}

    def active(self, t):
        for w in self.words:
            if w["s"] - 0.02 <= t <= w["e"] + 0.02:
                return w
        return None

    def chunk_at(self, t):
        for i, ch in enumerate(self.chunks):
            a = ch[0]["s"]
            b = self.chunks[i + 1][0]["s"] if i + 1 < len(self.chunks) else self.total
            if a - 0.02 <= t < b:
                return i, ch
        return None, None

    def draw(self, im, t):
        i, ch = self.chunk_at(t)
        if not ch:
            return
        act = self.active(t)
        d = ImageDraw.Draw(im)
        f = D.font(F_TITLE, self.SIZE)
        space = f.getlength(" ")
        parts = [(w, f.getlength(w["w"].upper())) for w in ch]
        tw = sum(p[1] for p in parts) + space * (len(parts) - 1)
        x = 540 - tw / 2
        base = CAP_BOTTOM + (1 - D.ease_out(D.seg(t, ch[0]["s"], ch[0]["s"] + 0.10))) * 14
        for w, wpx in parts:
            on = act is not None and w is act
            col = RED if on else INK
            d.text((x, base), w["w"].upper(), font=f, fill=col, anchor="ls")
            x += wpx + space


# --------------------------------------------------------------------------- beats
class Beat:
    __slots__ = ("i", "data", "a", "b", "words", "audio_end")

    def __init__(self, i, data, a, b, words):
        self.i, self.data, self.a, self.b = i, data, a, b
        self.words = words
        self.audio_end = max([w["e"] for w in words], default=a)

    @property
    def scene(self):
        return self.data["scene"]

    def p(self, key, default=None):
        return self.data.get(key, default)

    def cue(self, name, default=None):
        """Time of `name` inside this beat, else `default` (or the beat start).
        A beat's own cue is {offset: s} from the beat start, or {at: 'word'}."""
        spec = (self.data.get("cues") or {}).get(name)
        if spec is None:
            return self.a if default is None else default
        off = float(spec.get("offset", 0.0) or 0.0)
        if "at" in spec:
            return self.word_time(spec["at"], off)
        return self.a + off

    def word_time(self, word, offset=0.0):
        w = str(word).lower().strip(".,?!")
        for x in self.words:
            if x["w"].lower().strip(".,?!") == w:
                return x["s"] + offset
        return self.a + offset


def _resolve_spec(spec, beats, words, fallback=0.0):
    """{beat: N, offset: s} | {at: 'word', offset: s, in_beat: N} -> absolute seconds."""
    off = float(spec.get("offset", 0.0) or 0.0)
    if "beat" in spec:
        try:
            base = beats[int(spec["beat"])].a
        except (IndexError, ValueError):
            base = fallback
        return base + off
    if "at" in spec:
        lo, hi = -1e9, 1e9
        if "in_beat" in spec:
            try:
                b = beats[int(spec["in_beat"])]
                lo, hi = b.a - 0.02, b.b + 0.02
            except (IndexError, ValueError):
                pass
        want = str(spec["at"]).lower().strip(".,?!")
        for w in words:
            if lo <= w["s"] <= hi and w["w"].lower().strip(".,?!") == want:
                return w["s"] + off
        return fallback + off
    return fallback + off


class _Preset:
    key = ""
    suppress_caption = False

    def __init__(self, r):
        self.r = r

    # per-beat sfx hook (figure_row overrides the whole-episode routine)
    def sfx(self, trk, beat):
        pass


# --------------------------------------------------------------------------- figure_row
class FigureRow(_Preset):
    """The v1 composition, with its choreography moved into the story's `cues`."""
    key = "figure_row"

    def __init__(self, r):
        super().__init__(r)
        s = r.story
        row = s.get("row") or {}
        self.n = int(row.get("count", 10))
        self.pitch = float(row.get("pitch", 76))
        self.h = float(row.get("height", 222))
        self.feet = float(row.get("feet", 1130))
        self.cx = float(row.get("center", 540))
        self.emp = int(row.get("emphasis", self.n // 2))
        mid = (self.n - 1) / 2.0
        self.join = list(row.get("join") or [i for i in range(self.n) if i != self.emp][:4])
        self.rest = list(row.get("rest") or [i for i in range(self.n)
                                            if i != self.emp and i not in self.join])
        vic = s.get("victim") or {}
        self.vx = float(vic.get("x", 540))
        self.vy = float(vic.get("y", 1282))
        self.vlen = float(vic.get("length", 300))
        self.numbers = (s.get("numbers") or [])[:2]
        self.title = s.get("title") or []
        self.cite = s.get("cite")
        self.mid = mid

        c = r.cue
        self.tl = dict(
            t_in=c.get("in", -0.85), t_vic=c.get("victim", -0.50),
            t_impact=c.get("impact", 0.5), t_push=c.get("push", 2.3),
            t_pulse=c.get("pulse", 3.4), t_out=c.get("out", 4.6),
            t_one=c.get("one", 4.8), t_85=c.get("n1", 5.5),
            t_four=c.get("n2", 7.6), t_31=c.get("swap", 8.6),
            t_back=c.get("back", 10.2), t_cite=c.get("cite", 11.0),
            t_last=c.get("last", 15.2))
        self.reset()

    def reset(self):
        nums = []
        for k, nb in enumerate(self.numbers):
            f = D.font(F_TITLE, 232)
            contact = nb.get("text", "")
            lab = str(nb.get("label", "")).upper()
            nums.append({"tile": text_tile(contact, f, INK if nb.get("color", "ink") == "ink" else RED,
                                           tracking=-10, pad=60, anchor="mm"),
                         "label": lab})
        self._nums = nums

    # ---- camera (slow push-in on the witness row / red figure only)
    def _cam(self, t):
        tl = self.tl
        u = D.smooth(D.seg(t, tl["t_push"], tl["t_push"] + 2.6))
        return 1.0 + 0.05 * u

    def _tx(self, x, y, s):
        return 540 + (x - 540) * s, 1110 + (y - 1110) * s

    def _row_x(self, i):
        return self.cx + (i - self.mid) * self.pitch

    def _crowd(self, t):
        """Identical witnesses in one row. The count is the story:
        N (nobody moves) -> one steps forward -> the four join, he steps back -> N again."""
        tl = self.tl
        keeper = self.emp
        fwd = (D.ease_out(D.seg(t, tl["t_one"], tl["t_one"] + 0.50))
               * (1 - D.ease_out(D.seg(t, tl["t_four"] - 0.15, tl["t_four"] + 0.25))))
        out = []
        for i in range(self.n):
            row = self._row_x(i)
            a = D.ease_out(D.seg(t, tl["t_in"] + i * 0.055, tl["t_in"] + i * 0.055 + 0.16))
            x, feet, h = row, self.feet, self.h * (1 + 0.05 * fwd if i == keeper else 1.0)
            if i != keeper:                      # the crowd walks off (keeper stays)
                t_off = tl["t_out"] + abs(i - keeper) * 0.045
                u = D.ease_out(D.seg(t, t_off, t_off + 0.30))
                a *= 1 - u
                x += (34 if i > keeper else -34) * u
            if i in self.join:
                d = abs(i - keeper) * 0.06
                k = D.ease_out(D.seg(t, tl["t_four"] + d, tl["t_four"] + d + 0.30))
                if k > 0:
                    a = max(a, k)
                    x = D.lerp(x + (60 if i > keeper else -60), row, k)
            if i in self.rest:
                d = abs(i - keeper) * 0.04
                k = D.ease_out(D.seg(t, tl["t_back"] + d, tl["t_back"] + d + 0.45))
                if k > 0:
                    a = max(a, k)
                    x = D.lerp(x, row, k)      # walk back onto the exact row slot
            if i == keeper:                      # steps to the fallen man, then back into the row
                x = D.lerp(row, 336, fwd)
                feet = D.lerp(self.feet, 1222, fwd)
            out.append((x, feet, min(1.0, a)))
        return out

    def draw(self, im, d, t, beat=None):
        tl = self.tl
        s = self._cam(t)

        # ---------------- witness row (one gesture: ticks in / leaves / returns)
        for i, (x, feet0, a) in enumerate(self._crowd(t)):
            if a <= 0.01:
                continue
            h = self.h * s * (1.05 if (i == self.emp and feet0 > self.feet + 1) else 1.0)
            sp = _fig(h, INK, False)
            px, feet = self._tx(x, feet0, s)
            settle = 1.06 - 0.06 * a                       # tiny pop while entering
            if settle > 1.001:
                sp = sp.resize((int(sp.width * settle), int(sp.height * settle)), Image.LANCZOS)
            sp = sp.copy()
            sp.putalpha(sp.getchannel("A").point(lambda v: int(v * a)))
            im.alpha_composite(sp, (int(px - sp.width / 2), int(feet - sp.height)))

        # ---------------- the red figure
        av = D.ease_out(D.seg(t, tl["t_vic"], tl["t_vic"] + 0.13))
        if av > 0:
            vic = _victim(self.vlen * s)
            vy = self.vy + (1 - av) * 26
            vx, vy = self._tx(self.vx, vy, s)
            vsp = vic.copy()
            vsp.putalpha(vsp.getchannel("A").point(lambda v: int(v * av)))
            im.alpha_composite(vsp, (int(vx - vsp.width / 2), int(vy - vsp.height / 2)))

            # flat rings: still here, still nobody moving
            for t0 in (tl["t_impact"], tl["t_pulse"], tl["t_pulse"] + 0.72, tl["t_last"]):
                u = D.seg(t, t0, t0 + 1.05)
                if 0 < u < 1:
                    r = 46 + 118 * u
                    a = int(210 * (1 - u) ** 1.5)
                    rx, ry = self._tx(self.vx, self.vy, s)
                    d.ellipse([rx - r * s, ry - r * s * 0.55, rx + r * s, ry + r * s * 0.55],
                              outline=RED + (a,), width=3)

        self._title(d, t)
        self._numbers(im, t)
        self._cite(im, t)

    # ---------------------------------------------------------------- type
    def _title(self, d, t):
        if not self.title:
            return
        ts = D.fit_size(self.title[0], F_TITLE, 112, 900)
        f = D.font(F_TITLE, ts)
        x = 88
        for line in self.title:
            TEXT.add(line)
        D.tracked(d, (x, 312), self.title[0], f, INK, tracking=-3, anchor="ls")
        if len(self.title) > 1:
            w2 = D.tracked(d, (x, 424), self.title[1], f, INK, tracking=-3, anchor="ls")
            d.text((x + w2 + 4, 424), ".", font=f, fill=RED, anchor="ls")

    def _numbers(self, im, t):
        tl = self.tl
        if not self._nums:
            return
        n1 = self._nums[0]
        out = D.ease_out(D.seg(t, tl["t_31"], tl["t_31"] + 0.16)) if len(self._nums) > 1 else 0.0
        if out < 1:
            a85 = int(255 * (1 - out) * D.ease_out(D.seg(t, tl["t_85"], tl["t_85"] + 0.18)))
            if a85 > 0:
                self._num(im, n1, 645, 1 - 0.06 * out, a85)
        if len(self._nums) > 1 and out > 0:
            pop = 1.0 + 0.06 * (1 - D.back_out(D.seg(t, tl["t_31"], tl["t_31"] + 0.22)))
            self._num(im, self._nums[1], 645, pop, int(255 * out))

        # labels: the first sits alone, the second names the crowd
        d = ImageDraw.Draw(im)
        a1 = int(255 * D.ease_out(D.seg(t, tl["t_85"] + 0.10, tl["t_85"] + 0.24))
                 * (1 - D.smooth(D.seg(t, tl["t_four"] - 0.05, tl["t_four"] + 0.12))))
        if a1 > 0 and n1["label"]:
            text_on(im, (540, 788), n1["label"], D.font(F_LABEL, 34), GRAY, tracking=9,
                    anchor="mm", alpha=a1)
        if len(self._nums) > 1:
            a2 = int(255 * D.ease_out(D.seg(t, tl["t_31"], tl["t_31"] + 0.16)))
            if a2 > 0 and self._nums[1]["label"]:
                text_on(im, (540, 788), self._nums[1]["label"], D.font(F_LABEL, 34), GRAY,
                        tracking=9, anchor="mm", alpha=a2)

    def _num(self, im, n, cy, scale, alpha):
        tile, ox, oy = n["tile"]
        paste_tile(im, tile, ox, oy, 540, cy, scale, alpha)

    def _cite(self, im, t):
        if not self.cite:
            return
        a = D.ease_out(D.seg(t, self.tl["t_cite"], self.tl["t_cite"] + 0.3))
        if a <= 0:
            return
        text_on(im, (540, 1424), self.cite.upper(), D.font(F_LABEL, 25), GRAY, tracking=6,
                anchor="mm", alpha=int(230 * a))

    # ---------------------------------------------------------------- sfx (whole episode)
    def episode_sfx(self, trk, total):
        tl = self.tl
        trk.put(snd.thump(52, 0.45, click=0.25, seed=61), tl["t_impact"], -17, "fall")
        trk.put(snd.pulse(0.26, 58), tl["t_pulse"], -21, "beat1")
        trk.put(snd.pulse(0.26, 58), tl["t_pulse"] + 0.72, -24, "beat2")
        trk.put(snd.whoosh_down(0.55), tl["t_out"], -23, "out")
        trk.put(snd.tick(1800, 0.07, seed=71), tl["t_one"], -21, "one")
        trk.put(snd.ping(1040, 0.5, seed=81), tl["t_85"], -17, "85")
        for i in range(4):
            trk.put(snd.tick(2400, 0.05, seed=90 + i), tl["t_four"] + i * 0.07, -24, f"o{i}")
        trk.put(snd.thump(46, 0.7, click=0.45, seed=101), tl["t_31"], -15, "31")
        trk.put(snd.whoosh_up(0.6), tl["t_back"], -26, "back")
        trk.put(snd.pulse(0.26, 58), tl["t_last"], -22, "last-beat")
        trk.put(snd.bell(720, 1.4), self.r.fmt.beats[-1].a + 0.30, -24, "bell")
        trk.put(snd.tick(1500, 0.06, seed=111), max(tl["t_cite"], total - 1.10), -28, "close")


# --------------------------------------------------------------------------- grid_100
class Grid100(_Preset):
    """A field of figures on a grid — 10×10 for a rate, 4×7 for one exam room.

    `marked` fills N of them red. `flicker` instead moves one red figure from seat to seat:
    "one of them may be hiding AI" without ever saying which one. Nothing is left on the seat
    he leaves — no afterimage, no faded red — so every frame holds exactly one red figure.

    Add a `lock` cue and the hop stops there; the ending is a JSON choice. `cull` throws the
    other figures out one by one and (with `center`) leaves the one alone in the middle of the
    paper, `isolate_zoom` then pushes the camera in on him without touching the kicker or the
    caption, `lock_ring` squeezes a ring onto him while the room recedes. Each finishes on
    paper and one solid red figure, so the cut back to the opening classroom reads as a loop.
    """
    key = "grid_100"

    def __init__(self, r):
        super().__init__(r)
        self._cache = {}

    def _layout(self, beat):
        n = int(beat.p("count", 100))
        cols = int(beat.p("cols", 10))
        rows = int(math.ceil(n / cols))
        pitch = float(beat.p("pitch", 78))
        row_pitch = float(beat.p("row_pitch", 72))
        cell = float(beat.p("cell", 64))
        y0 = float(beat.p("y0", 790))
        x0 = float(beat.p("x0", 540))
        pos = []
        for j in range(rows):
            for i in range(cols):
                k = j * cols + i
                if k >= n:
                    break
                x = x0 + (i - (cols - 1) / 2.0) * pitch
                feet = y0 + j * row_pitch
                pos.append((x, feet, cell))
        return pos

    def _marked(self, beat):
        n = int(beat.p("count", 100))
        cols = int(beat.p("cols", 10))
        rows = int(math.ceil(n / float(cols)))
        marked = beat.p("marked", 0)
        if isinstance(marked, list):
            return [int(x) for x in marked if 0 <= int(x) < n]
        k = int(marked)
        cells = beat.p("cells") or [1, 8, 15, 22, 29, 36, 43, 50, 57, 64, 71, 78, 85, 92]
        order = [j * cols + i for j in range(rows) for i in cells if j * cols + i < n]
        return order[:k]

    def _flicker(self, beat):
        """(seats to hop, seconds per hop, start, lock) — deterministic, so a re-render is the
        same film. `lock` is None when the beat never stops the figure."""
        f = beat.p("flicker") or {}
        n = int(beat.p("count", 100))
        steps = max(2, int(f.get("steps", 7)))
        every = float(f.get("every", 0.28))
        shuffled = list(range(n))
        random.Random(int(f.get("seed", 7))).shuffle(shuffled)
        order = shuffled[:steps]
        t0 = beat.cue("flicker", beat.a + 0.55)
        lock = beat.cue("lock") if "lock" in (beat.data.get("cues") or {}) else None
        return order, every, t0, lock

    def _lock_ring(self, beat, u):
        """Ring geometry at progress u (0 = wide, 1 = closed): a slow, even squeeze."""
        spec = beat.p("lock_ring") or {}
        r0 = float(spec.get("from", 268))
        r1 = float(spec.get("to", 54))
        k = D.smooth(min(1.0, max(0.0, u)))
        return r0 + (r1 - r0) * k

    def _cull(self, beat, n, keep, lock, t):
        """The 27 others go out one by one: {seat: (alpha, scale)} plus the time the room empties.

        `cull` is what the *caught* ending uses: the classroom does not fade, it is emptied,
        so the last frame is paper and one red figure. Order is seeded, so a re-render is the
        same film.
        """
        spec = beat.p("cull") or {}
        others = [i for i in range(n) if i != keep]
        order = list(others)
        random.Random(int(spec.get("seed", 5))).shuffle(order)
        dur = max(0.05, float(spec.get("dur", 0.17)))
        st = float(spec.get("stagger", 0.013))
        shrink = float(spec.get("shrink", 0.30))
        state, t_end = {}, lock
        for j, k in enumerate(order):
            a = D.ease_out(D.seg(t, lock + j * st, lock + j * st + dur))
            state[k] = (1.0 - a, 1.0 - shrink * a)
            t_end = max(t_end, lock + j * st + dur)
        return state, t_end

    def _isolate_zoom(self, beat, t, t_start, h_ref, feet):
        """A smooth push-in on the one left alone — `isolate_zoom` in the JSON.

        The multiplier is applied to the figure's *drawn height*, so the sprite is rasterised
        at its final size (3× oversampled, then LANCZOS) and the pen line stays crisp instead
        of being stretched from a bitmap. `top` is the highest the head may reach: `to` is
        clamped against it, so a story can never zoom the character into the kicker or the
        caption. The push starts on the `zoom` cue when one is written, otherwise once the
        room has emptied and he has arrived in the middle of the paper.
        """
        spec = beat.p("isolate_zoom")
        if not spec:
            return 1.0
        spec = spec if isinstance(spec, dict) else {}
        f0 = float(spec.get("from", 1.0))
        to = max(f0, float(spec.get("to", 1.9)))
        top = float(spec.get("top", 360))
        if h_ref > 0:
            to = min(to, max(f0, (feet - top) / h_ref))
        dur = max(0.15, float(spec.get("dur", 1.1)))
        t0 = beat.cue("zoom", t_start) + float(spec.get("delay", 0.0))
        u = D.smooth(D.seg(t, t0, t0 + dur))
        return f0 + (to - f0) * u


    def draw(self, im, d, t, beat):
        pos = self._layout(beat)
        marked = set() if beat.p("flicker") else set(self._marked(beat))
        cell = pos[0][2] if pos else 64

        a_in = D.ease_out(D.seg(t, beat.a - 0.30, beat.a + 0.20))
        tr = beat.cue("reveal", beat.a + 0.55)
        sub_t = beat.cue("sub", tr + 0.35)

        ring = beat.p("lock_ring") or {}
        cull = beat.p("cull") or {}
        plan = self._flicker(beat) if beat.p("flicker") else None
        lock = plan[3] if plan else None
        caught = lock is not None and t >= lock

        # `lock_ring` ending: the room recedes as the ring squeezes
        rdur = max(0.2, float(ring.get("dur", 1.15)))
        ku = D.smooth(min(1.0, max(0.0, (t - lock) / rdur))) if caught and ring else 0.0
        field_a = a_in * (1.0 - float(ring.get("dim", 0.0)) * ku)

        kicker(im, (96, 246), beat.p("kicker", ""), alpha=int(255 * a_in))

        # where the one ends up: his seat, or the middle of the empty frame after `cull`
        hidx, seat = None, None
        if plan is not None:
            order, every, t0, _lock = plan
            t_eff = t if lock is None else min(t, lock)
            hidx = min(max(0, int((t_eff - t0) // every)), len(order) - 1)
            if order[hidx] < len(pos):
                seat = pos[order[hidx]]
        alive, t_cull_end = ({}, lock or 0.0)
        if cull and caught and seat is not None:
            # with a `center` slide the red one leaves his seat, so the seat's own ink figure
            # has to go too — otherwise an empty student stands next to him
            keep = -1 if cull.get("center") else order[hidx]
            alive, t_cull_end = self._cull(beat, len(pos), keep, lock, t)

        # the field of people — all of them present, so frame 0 is already a poster. `cull`
        # empties the room around the one; `lock_ring.dim` only makes it recede.
        for k, (x, feet, h) in enumerate(pos):
            a, sc = alive.get(k, (1.0, 1.0))
            a *= field_a
            if a <= 0.012:
                continue
            put_fig(im, h * sc, INK, False, x, feet, alpha=a)

        # the marked ones fill red, one after another (0.035 s stagger). The red silhouette
        # is drawn a touch larger than the ink line so it covers the pen stroke underneath.
        mark_a = []
        for k in sorted(marked):
            if k >= len(pos):
                continue
            tt = tr + 0.035 * len(mark_a)
            u = D.ease_out(D.seg(t, tt, tt + 0.16))
            if u <= 0:
                continue
            x, feet, h = pos[k]
            put_fig(im, h * (1.26 - 0.18 * u), RED, True, x, feet, alpha=u)
            mark_a.append(k)

        # one red figure that will not stay put: it hops seat to seat and leaves nothing behind —
        # until the `lock` cue, when it stops, the room empties and the camera comes in on him
        if plan is not None and seat is not None:
            order, every, t0, _lock = plan
            idx = hidx
            # No trail: the previous seat is left as clean ink. Only the seat he is on right now
            # is red (plus its ring below), so at any moment the frame holds exactly one red figure.

            x, feet, h = seat
            u = D.ease_out(D.seg(t, t0 + idx * every, t0 + idx * every + 0.16))
            h *= 1.12 - 0.12 * u          # a short snap into the seat, nothing left behind
            t_settled = t_cull_end
            if cull and caught:
                c = cull.get("center") or {}
                cx = float(c.get("x", 540))
                cy = float(c.get("y", 1240))
                sc = float(c.get("scale", 3.8))
                slide = float(cull.get("slide", 0.5))
                s = D.smooth(D.seg(t, t_cull_end, t_cull_end + slide))
                x, feet = D.lerp(x, cx, s), D.lerp(feet, cy, s)
                h *= 1.0 + (sc - 1.0) * s
                t_settled = t_cull_end + slide
            # the ending push-in: the figure is redrawn larger, so the line stays crisp
            h *= self._isolate_zoom(beat, t, t_settled, h, feet)
            put_fig(im, h, RED, True, x, feet, alpha=1.0)
            if caught and ring:
                r = self._lock_ring(beat, (t - lock) / rdur)
                lw = int(ring.get("width", 3))
                a = int(255 * float(ring.get("alpha", 1.0)))
                cyy = feet - h * 0.46
                d.ellipse([x - r, cyy - r * 1.42, x + r, cyy + r * 1.42],
                          outline=RED + (a,), width=lw)
            elif not caught:
                rx, ry = h * 0.40, h * 0.58 * (0.86 + 0.14 * u)
                lw = max(2, int(3 * h / 100))
                cyy = feet - h * 0.46
                d.ellipse([x - rx, cyy - ry, x + rx, cyy + ry], outline=RED + (255,), width=lw)

        # a ring marks the single red cell (only when it is genuinely one)
        if len(marked) == 1 and mark_a:
            k = mark_a[0]
            x, feet, h = pos[k]
            u = D.ease_out(D.seg(t, tr, tr + 0.30))
            r = 47 * (0.7 + 0.3 * u)
            d.ellipse([x - r, feet - h / 2 - r, x + r, feet - h / 2 + r],
                      outline=RED + (int(255 * u),), width=3)

        # the number lands on its word, then the label
        num = beat.p("number")
        if num is not None:
            u = max(0.0, min(1.0, D.back_out(D.seg(t, tr - 0.04, tr + 0.24))))
            if u > 1e-3:          # back_out(0) returns a float epsilon; never draw before the cue
                f = D.font(F_TITLE, int(beat.p("number_size", 250)))
                tile, ox, oy = text_tile(str(num), f, RED, tracking=-10, pad=70)
                paste_tile(im, tile, ox, oy, 88, 560, 1.06 - 0.06 * u)   # full red from frame one
        sub = beat.p("sub")
        if sub:
            a = D.ease_out(D.seg(t, sub_t, sub_t + 0.26))
            kicker(im, (96, 630), sub, size=int(beat.p("sub_size", 30)),
                   tracking=5, alpha=int(255 * a))

    def sfx(self, trk, beat):
        tr = beat.cue("reveal", beat.a + 0.55)
        if beat.p("flicker"):
            order, every, t0, lock = self._flicker(beat)
            for i in range(len(order)):
                tt = t0 + i * every
                if lock is not None and tt >= lock:
                    break
                trk.put(snd.tick(1300 + 90 * (i % 4), 0.04, seed=200 + i), tt, -30, f"hop{i}")
            if lock is not None:
                trk.put(snd.thump(48, 0.75, click=0.35, seed=211), lock, -18, "lock")
                dur = max(0.2, float((beat.p("lock_ring") or {}).get("dur", 1.15)))
                trk.put(snd.whoosh_down(max(0.4, dur)), lock + 0.05, -27, "ring")
                cull = beat.p("cull") or {}
                if cull:                 # the room empties, then the camera comes in
                    _, t_cull_end = self._cull(beat, int(beat.p("count", 100)), -1, lock, lock)
                    slide = float(cull.get("slide", 0.5)) if cull.get("center") else 0.0
                    trk.put(snd.puff(0.5, seed=217), lock + 0.08, -26, "cull")
                    z = beat.p("isolate_zoom") or {}
                    z = z if isinstance(z, dict) else {}
                    zdur = max(0.2, float(z.get("dur", 1.1)))
                    tz = beat.cue("zoom", t_cull_end + slide) + float(z.get("delay", 0.0))
                    trk.put(snd.whoosh_up(min(0.9, zdur)), tz, -30, "zoom")
                    trk.put(snd.ping(660, 0.5, seed=219), tz + zdur * 0.9, -32, "settle")
            return
        m = self._marked(beat)
        for i, k in enumerate(sorted(m)[:8]):
            trk.put(snd.tick(1500 + 130 * i, 0.05, seed=120 + i), tr + 0.035 * i, -26, f"mark{i}")
        trk.put(snd.thump(50, 0.5, click=0.30, seed=131), tr, -18, "number")
        if beat.p("sub"):
            trk.put(snd.ping(1180, 0.45, seed=132), beat.cue("sub", tr + 0.35), -28, "label")


# --------------------------------------------------------------------------- bar_compare
class BarCompare(_Preset):
    """Thin proportional bars: value at the left, its label under it, one emphasis top-right."""
    key = "bar_compare"

    AX = 380            # bar axis x
    BAR_MAX = 590       # widest bar -> ends at the 984 margin
    ROWS = (700, 890, 1080)
    BAR_H = 16

    def draw(self, im, d, t, beat):
        kicker(im, (96, 250), beat.p("kicker", ""))
        emp = beat.p("emphasis")
        if emp:
            tr = beat.cue("emphasis", beat.a + 0.35)
            u = max(0.0, min(1.0, D.back_out(D.seg(t, tr - 0.05, tr + 0.22))))
            if u > 1e-3:          # back_out(0) returns a float epsilon; never draw before the cue
                f = D.font(F_TITLE, int(beat.p("emphasis_size", 110)))
                tile, ox, oy = text_tile(str(emp), f, RED, tracking=-4, pad=40, anchor="rs")
                paste_tile(im, tile, ox, oy, 984, 268, 1.05 - 0.05 * u)  # full red from frame one
            sub = beat.p("emphasis_sub")
            if sub:
                a = D.ease_out(D.seg(t, tr + 0.20, tr + 0.45))
                kicker(im, (984, 320), sub, size=24, tracking=5, anchor="rs", alpha=int(255 * a))

        rows = beat.p("rows") or []
        vmax = max([abs(float(r["value"])) for r in rows] + [1e-9])
        ax = self.AX
        # Poster rule: the axis and every row's value + label are on screen from the cut, so a
        # cut into this preset is never a blank frame. Only the bar widths wait for their cue
        # (they grow into the number that is already there).
        a0 = D.ease_out(D.seg(t, beat.a - 0.06, beat.a + 0.18))
        d.line([(ax, 640), (ax, 1180)], fill=HAIR + (int(255 * a0),), width=2)
        fv = D.font(F_TITLE, 72)

        # Rows are centred in the bar field: 3 rows keep the fixed slots (700/890/1080), 1-2 sit
        # around the middle instead of hanging at the top, and 4-6 spread evenly over the span so
        # a 4th bar can never land on the 3rd one.
        n_rows = len(rows)
        span = self.ROWS[-1] - self.ROWS[0]
        pitch_y = span / (max(3, n_rows) - 1)
        mid_y = (self.ROWS[0] + self.ROWS[-1]) / 2.0
        ys = [mid_y + (i - (n_rows - 1) / 2.0) * pitch_y for i in range(n_rows)]
        for i, r in enumerate(rows):
            cy = ys[i]
            tt = beat.cue(f"bar{i}", beat.a + 0.18 + 0.13 * i)
            u = D.ease_out(D.seg(t, tt, tt + 0.42))
            col = RED if str(r.get("color", "")).lower() == "red" else INK
            if a0 > 0:
                d.text((320, cy + 26), str(r["label"]), font=fv, fill=col + (int(255 * a0),),
                       anchor="rs")
                note = r.get("note")
                if note:
                    kicker(im, (320, cy + 62), note, size=23, tracking=4, anchor="rs",
                           alpha=int(230 * a0), max_w=224)   # never crosses the x=96 margin
            if u <= 0:
                continue
            wbar = self.BAR_MAX * abs(float(r["value"])) / vmax * u
            d.rectangle([ax + 10, cy - 8, ax + 10 + max(2, wbar), cy + 8],
                        fill=col + (int(255 * min(1.0, 0.35 + 0.65 * u)),))

    def sfx(self, trk, beat):
        for i in range(len(beat.p("rows") or [])):
            trk.put(snd.tick(1300 + 140 * i, 0.05, seed=150 + i),
                    beat.cue(f"bar{i}", beat.a + 0.18 + 0.13 * i), -27, f"bar{i}")
        if beat.p("emphasis"):
            trk.put(snd.thump(54, 0.5, click=0.3, seed=160), beat.cue("emphasis", beat.a + 0.35),
                    -19, "emphasis")


# --------------------------------------------------------------------------- split_vs
class SplitVs(_Preset):
    """Top half against bottom half, and how the two halves relate is a JSON choice.

    `relation: "compare"` (default) is the quiet version: two numbers, a small VS on the
    divider, nothing else moves. `relation: "oppose"` is the confrontation: a big VS in the
    divider gap and thin dashed lines climbing from the lower group onto the one above, so
    who is hunting whom is legible before the beat's first word. Both work for any topic —
    the preset only knows "a group here, a group there".
    """
    key = "split_vs"

    # y budget: 240..820 top half · 832 divider · 910..1450 bottom half · caption 1517
    TOP_Y, BOT_Y, DIV_Y = 240, 910, 832
    NUM_DY, LAB_DY, FIG_DY = 200, 256, 530
    VS_SIZE = {"compare": 26, "oppose": 72}

    def _rel(self, beat):
        rel = str(beat.p("relation", "compare")).lower()
        return rel if rel in self.VS_SIZE else "compare"

    def _half(self, im, d, t, spec, y, cue, num_cue=None):
        """Draw one half; return the little figures it placed as (x, feet, height, red)."""
        placed = []
        u = D.ease_out(D.seg(t, cue, cue + 0.24))
        if u <= 0:
            return placed
        kicker(im, (96, y), spec.get("kicker", ""), size=30, tracking=8, alpha=int(255 * u))
        nu = D.ease_out(D.seg(t, cue if num_cue is None else num_cue,
                              (cue if num_cue is None else num_cue) + 0.24))
        if nu > 0:
            f = D.font(F_TITLE, int(spec.get("number_size", 180)))
            col = RED if str(spec.get("color", "ink")).lower() == "red" else INK
            tile, ox, oy = text_tile(str(spec["number"]), f, col, tracking=-10, pad=60)
            paste_tile(im, tile, ox, oy, 88, y + self.NUM_DY, 1.04 - 0.04 * nu)  # full red
        if spec.get("label"):
            kicker(im, (96, y + self.LAB_DY), spec["label"], size=26, tracking=6,
                   alpha=int(255 * u))

        figs = int(spec.get("figures", 0))
        nred = int(spec.get("red", 0))
        if figs:
            h = float(spec.get("fig_height", 190))
            feet = y + self.FIG_DY
            pitch = float(spec.get("pitch", 96))
            x0 = float(spec.get("x0", 540))
            for k in range(figs):
                x = x0 + (k - (figs - 1) / 2.0) * pitch
                red = k < nred
                put_fig(im, h, RED if red else INK, red, x, feet, alpha=u)
                placed.append((x, feet, h, red))
        return placed

    def _chase_spec(self, beat):
        """The arrow layer is on for `relation: oppose` unless `chase: false`; its geometry is
        overridable field by field when the beat passes an object."""
        c = beat.p("chase")
        if c is False or (c is None and self._rel(beat) != "oppose"):
            return None
        return c if isinstance(c, dict) else {}

    def _chase(self, d, t, beat, top, bottom):
        """Thin dashed lines from each lower figure up onto the red one above: the hunt."""
        spec = self._chase_spec(beat)
        targets = [f for f in top if f[3]] or top
        hunters = [f for f in bottom if not f[3]] or bottom
        if spec is None or not targets or not hunters:
            return
        col = RED if str(spec.get("color", "ink")).lower() == "red" else INK
        t0 = beat.cue("chase", beat.a + 0.30)
        u = D.ease_out(D.seg(t, t0, t0 + float(spec.get("draw", 0.42))))
        if u <= 0:
            return
        width = int(spec.get("width", 2))
        tx0, tfeet, th, _ = targets[0]
        ty = tfeet - float(spec.get("gap", 26))
        step = float(spec.get("spread", 140))
        for i, (x, feet, h, _red) in enumerate(hunters):
            sx, sy = x, feet - h + 12
            tx = tx0 + (i - (len(hunters) - 1) / 2.0) * step
            ex, ey = sx + (tx - sx) * u, sy + (ty - sy) * u
            dashed_line(d, (sx, sy), (ex, ey), col, width=width, dash=10, gap=9,
                        alpha=int(225 * u))
            if u > 0.86:                      # head at the top pointing at the red one
                arrow_head(d, (ex, ey), (tx - sx, ty - sy), col,
                           size=int(spec.get("head", 13)), width=width,
                           alpha=int(225 * min(1.0, (u - 0.86) / 0.10)))

    def draw(self, im, d, t, beat):
        top, bot = beat.p("top") or {}, beat.p("bottom") or {}
        t_top = beat.cue("top", beat.a - 0.20)
        t_bot = beat.cue("bottom", beat.a + 0.35)
        top_figs = self._half(im, d, t, top, self.TOP_Y, t_top, beat.cue("top_number", t_top))
        bot_figs = self._half(im, d, t, bot, self.BOT_Y, t_bot, beat.cue("bottom_number", t_bot))
        self._chase(d, t, beat, top_figs, bot_figs)

        t_div = beat.cue("divider", t_bot - 0.04)
        u = D.ease_out(D.seg(t, t_div, t_div + 0.35))
        if u > 0:
            y = self.DIV_Y
            label = str(beat.p("divider_label", "VS")).upper()
            size = int(beat.p("vs_size", self.VS_SIZE[self._rel(beat)]))
            f = D.font(F_TITLE, size)
            tw = tracked_w(f, label, -2 if size > 40 else 4)
            gap = tw / 2.0 + 44
            dashed_line(d, (96, y), (540 - gap, y), GRAY, width=2, dash=14, gap=12,
                        alpha=int(200 * u))
            dashed_line(d, (540 + gap, y), (984, y), GRAY, width=2, dash=14, gap=12,
                        alpha=int(200 * u))
            text_on(im, (540, y), label, f, INK, tracking=-2 if size > 40 else 4,
                    anchor="mm", alpha=int(255 * u))

    def sfx(self, trk, beat):
        trk.put(snd.whoosh_down(0.5), beat.cue("top", beat.a - 0.20), -28, "top-in")
        trk.put(snd.thump(56, 0.45, click=0.3, seed=170), beat.cue("bottom", beat.a + 0.60),
                -20, "bottom")
        if beat.p("chase") is not False and self._rel(beat) == "oppose":
            trk.put(snd.whoosh_up(0.45), beat.cue("chase", beat.a + 0.30), -29, "chase")


PRESET_CLASSES = {c.key: c for c in (FigureRow, Grid100, BarCompare, SplitVs)}


# --------------------------------------------------------------------------- renderer
class Renderer:
    def __init__(self, fmt, caps):
        self.fmt, self.caps = fmt, caps
        self.story, self.beats, self.cue = fmt.story, fmt.beats, fmt.cue
        self.total = fmt.total
        self.nf = int(round(fmt.total * 30))
        self.bg = Image.new("RGB", (W, H), BG)
        self.presets = {}
        for b in self.beats:
            if b.scene not in self.presets:
                self.presets[b.scene] = PRESET_CLASSES[b.scene](self)
        for p in self.presets.values():
            if hasattr(p, "reset"):
                p.reset()

    def beat_at(self, t):
        cur = self.beats[0]
        for b in self.beats:
            if t >= b.a - 1e-6:
                cur = b
            else:
                break
        return cur

    def frame(self, t):
        im = self.bg.copy().convert("RGBA")
        d = ImageDraw.Draw(im)
        TEXT.begin_frame(t)
        beat = self.beat_at(t)
        preset = self.presets[beat.scene]
        preset.draw(im, d, t, beat)
        if not preset.suppress_caption:
            self.caps.draw(im, t)
        TEXT.end_frame()
        # Text and labels that fade are composited through tiles (text_on) before this, so
        # flattened colour is already correct; sprites/tiles blend into the paper exactly.
        return im.convert("RGB")

    def frames(self):
        TEXT.reset()
        for i in range(self.nf):
            yield self.frame(i / 30.0).tobytes()
        self.text_qc = TEXT.report()


# --------------------------------------------------------------------------- format
class MinimalIcon:
    key = "minimal_icon"
    style_gate = "paper"
    captions_cls = InkCaptions
    caption_cls = InkCaptions

    def __init__(self, story=None):
        self.story = load_story(story)
        s = self.story
        self.legacy = bool(s.get("legacy_demo"))
        self.story_warnings = story_notes(s)
        self.id = s.get("id") or "minimal_icon"
        self.run_id = None if self.id == "bystander" else f"minimal_icon_{self.id}"
        self.pads = dict(DEFAULT_PADS, **(s.get("pads") or {}))
        self.encode = dict(DEFAULT_ENCODE, **(s.get("encode") or {}))
        self.dur_range = tuple(s.get("dur_range") or (15.0, 22.0))
        self.out_name = s.get("out_name") or (f"hs_style4_{self.id}.mp4" if self.id != "bystander"
                                              else "hs_style3_minimal_icon.mp4")
        self.voice = s.get("voice")
        self.rate = s.get("rate")
        self.beats, self.cue, self.words, self.windows, self.total = [], {}, [], [], 0.0

    def load_story(self, path):
        self.__init__(path)

    def timing_warnings(self, total):
        """Measured duration against the 3호 standard — reported in `build_log.json`."""
        if self.legacy:
            return []
        if float(total) < STANDARD_SEC["warn_below"]:
            return [f"short_duration_warn: {float(total):.1f} s is under the "
                    f"{STANDARD_SEC['warn_below']:.0f} s floor (3호 standard "
                    f"{STANDARD_SEC['min']:.0f}-{STANDARD_SEC['max']:.0f} s, "
                    f"{STANDARD_SEC['beats'][0]}-{STANDARD_SEC['beats'][1]} beats)"]
        return []

    # ---------------------------------------------------------------- scenes
    @property
    def scenes(self):
        out = []
        for b in self.story["beats"]:
            d = {"text": b["text"]}
            hold = float(b.get("hold") or 0.0)
            if hold > 0:
                d["hold"] = round(hold, 3)
            out.append(d)
        return out

    # ---------------------------------------------------------------- timeline
    def timeline(self, words, windows, total):
        self.words, self.windows, self.total = words, windows, total
        self.beats = []
        for i, data in enumerate(self.story["beats"]):
            a, b = windows[i]
            bw = [w for w in words if a - 0.02 <= w["s"] < b]
            self.beats.append(Beat(i, data, a, b, bw))
        self.cue = {}
        for name, spec in (self.story.get("cues") or {}).items():
            self.cue[name] = _resolve_spec(spec, self.beats, words, fallback=self.beats[0].a)
        beat_cues = {}
        for b in self.beats:
            for name, spec in (b.data.get("cues") or {}).items():
                beat_cues[(b.i, name)] = _resolve_spec(spec, self.beats, words, fallback=b.a)
        self.beat_cues = beat_cues
        return self.cue

    # ---------------------------------------------------------------- sfx
    def sfx(self, trk, words, windows, total):
        self.timeline(words, windows, total)
        r = Renderer(self, None)
        for key, preset in r.presets.items():
            if key == "figure_row":
                preset.episode_sfx(trk, total)          # one continuous choreography
            else:
                for b in self.beats:
                    if b.scene == key:
                        preset.sfx(trk, b)

    def renderer(self, words, windows, total, caps):
        self.timeline(words, windows, total)
        return Renderer(self, caps)
