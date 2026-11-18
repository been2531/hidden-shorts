"""Probe 3 — 순백 미니멀 JSON 엔진 (Sprouts / Tapakapa 계열).

Off-white canvas, ink line figures, exactly one accent (red). The art direction never
changes between presets: `#FBFBF8` paper, `#141414` ink, `#9A9A93` grey, one red
`#E63946`, Poppins ExtraBold / Bold, no neon, no glow, no photo, no dark box.

What changed in v2 is where the composition comes from: a story JSON now decides both the
narration and, beat by beat, which of five presets draws the frame.

    python3 -m nfmt.build minimal_icon                     # The Bystander Effect (built in)
    python3 -m nfmt.build minimal_icon --story episodes/hs_v3_csat.json

Presets (`beats[].scene`):

    figure_row    one row of identical witnesses — count / emphasis / step-forward / join,
                  with up to two big numbers and a citation. Spans the whole episode
                  (it is one continuous choreography, not one beat).
    grid_100      10×10 mini figures; N of them snap red; a big number lands on its word.
    quiz_minimal  question in the caption slot + three borderless choices + 3 s countdown
                  ring top-right + a red answer snap (underline + tick).
    bar_compare   thin proportional bars with the value and its label; one emphasis figure
                  top-right (a total, a multiple, a year count).
    split_vs      top/bottom contrast, dashed divider and "VS"; a big number per half.

Every timing is derived from the edge-tts WordBoundary clock that the repo already uses, so
a beat lands on the word that names it. `nfmt/SCHEMA_MINIMAL_ICON.md` is the authoring
contract (the Grok bot writes JSON only).
"""
import json
import math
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

PRESETS = ("figure_row", "grid_100", "quiz_minimal", "bar_compare", "split_vs")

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
        _err("at most 14 beats (keep the episode 15-40 s)")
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
        if sc == "quiz_minimal":
            ch = b.get("choices")
            if not isinstance(ch, list) or not 2 <= len(ch) <= 3:
                _err(f"{where}.choices must list 2 or 3 options")
            for j, c in enumerate(ch):
                if isinstance(c, str):
                    ch[j] = {"text": c}
                if len(str(ch[j].get("text", "")).strip()) == 0:
                    _err(f"{where}.choices[{j}].text is empty")
            if int(b.get("answer", 0)) >= len(ch):
                _err(f"{where}.answer {b.get('answer')} is out of range")
            if float(b.get("countdown", 3.0)) > 6.0:
                _err(f"{where}.countdown above 6 s stalls the video")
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
    if not any(b["scene"] == "figure_row" for b in beats):
        s.setdefault("cues", {})
        for k in ("title", "numbers", "row", "victim", "cite"):
            s.pop(k, None)
    return s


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


def wrap(text, fnt, max_w):
    lines, cur = [], ""
    for word in str(text).split():
        trial = (cur + " " + word).strip()
        if fnt.getlength(trial) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def fit_wrap(text, path, size, max_w, max_lines, lo=40):
    """Largest face <= size whose wrapped block is at most max_lines lines (min `lo`)."""
    s = int(size)
    while s > lo:
        lines = wrap(text, D.font(path, s), max_w)
        if len(lines) <= max_lines:
            return s, lines
        s -= 2
    return lo, wrap(text, D.font(path, lo), max_w)


def tracked_w(fnt, s, tracking=0):
    """Width exactly as D.tracked draws it (per-character, not getlength)."""
    return sum(fnt.getlength(c) for c in s) + tracking * max(0, len(s) - 1)


def text_tile(text, fnt, color, tracking=0, pad=48, anchor="ls"):
    """Pre-rendered RGBA tile plus the point its `anchor` occupies inside the tile.
    Anchors: ls (left baseline), rs (right baseline), mm (centre)."""
    s = str(text)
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

    def __init__(self, words, total, max_w=900):
        self.words = [dict(w) for w in words]
        self.total = total
        self.max_w = max_w
        fits = lambda txt: D.font(F_TITLE, self.SIZE).getlength(txt) <= max_w
        self.chunks = self._balance(amp_chunk(self.words, max_words=3, max_chars=20, fits=fits), fits)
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
    """10×10 mini figures, N of them red: '28 in every 100' as a field of people."""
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

    def draw(self, im, d, t, beat):
        pos = self._layout(beat)
        marked = set(self._marked(beat))
        cell = pos[0][2] if pos else 64

        a_in = D.ease_out(D.seg(t, beat.a - 0.30, beat.a + 0.20))
        tr = beat.cue("reveal", beat.a + 0.55)
        sub_t = beat.cue("sub", tr + 0.35)

        kicker(im, (96, 246), beat.p("kicker", ""), alpha=int(255 * a_in))

        # the field of people — all 100 present, so frame 0 is already a poster
        for k, (x, feet, h) in enumerate(pos):
            put_fig(im, h, INK, False, x, feet, alpha=a_in)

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
            u = D.back_out(D.seg(t, tr - 0.04, tr + 0.24))
            if u > 0:
                f = D.font(F_TITLE, int(beat.p("number_size", 250)))
                tile, ox, oy = text_tile(str(num), f, RED, tracking=-10, pad=70)
                paste_tile(im, tile, ox, oy, 88, 560, 1.06 - 0.06 * u, int(255 * min(1.0, u)))
        sub = beat.p("sub")
        if sub:
            a = D.ease_out(D.seg(t, sub_t, sub_t + 0.26))
            kicker(im, (96, 630), sub, size=int(beat.p("sub_size", 30)),
                   tracking=5, alpha=int(255 * a))

    def sfx(self, trk, beat):
        tr = beat.cue("reveal", beat.a + 0.55)
        m = self._marked(beat)
        for i, k in enumerate(sorted(m)[:8]):
            trk.put(snd.tick(1500 + 130 * i, 0.05, seed=120 + i), tr + 0.035 * i, -26, f"mark{i}")
        trk.put(snd.thump(50, 0.5, click=0.30, seed=131), tr, -18, "number")
        if beat.p("sub"):
            trk.put(snd.ping(1180, 0.45, seed=132), beat.cue("sub", tr + 0.35), -28, "label")


# --------------------------------------------------------------------------- quiz_minimal
class QuizMinimal(_Preset):
    """Question in the caption slot + three borderless choices + 3 s ring + red snap."""
    key = "quiz_minimal"
    suppress_caption = True

    Q_X = 92
    Q_MAX_W = 900
    Q_SIZE = 86
    Q_BASE = 470
    Q_LEAD = 100
    RING = (944, 262, 54)
    ROW_Y0 = 880
    ROW_STEP = 190

    def __init__(self, r):
        super().__init__(r)
        self._cache = {}

    def _q(self, beat):
        key = id(beat)
        if key not in self._cache:
            size, lines = fit_wrap(beat.data["text"], F_TITLE, int(beat.p("question_size", self.Q_SIZE)),
                                   self.Q_MAX_W, 3, lo=54)
            self._cache[key] = (size, lines)
        return self._cache[key]

    def _timing(self, beat):
        """Countdown window: starts when the question finishes, always ends inside the beat."""
        cd = float(beat.p("countdown", 3.0))
        end = beat.b - 0.18
        t0 = beat.cue("count", beat.audio_end + 0.15)
        if t0 > end - 0.7:
            t0 = max(beat.a, end - 0.7)
        return t0, max(t0 + 0.6, min(t0 + cd, end))

    def _words_xy(self, beat, size, lines):
        """Word -> (x, baseline) for the karaoke highlight."""
        f = D.font(F_TITLE, size)
        out = []
        k = 0
        for li, line in enumerate(lines):
            x = self.Q_X
            base = self.Q_BASE + li * self.Q_LEAD
            for w in line.split():
                out.append((k, w, x, base, f.getlength(w)))
                x += f.getlength(w) + f.getlength(" ")
                k += 1
        return out

    def draw(self, im, d, t, beat):
        size, lines = self._q(beat)
        fq = D.font(F_TITLE, size)
        kicker(im, (96, 250), beat.p("kicker", "QUIZ"))

        # ---- question: the narration is the question, so it replaces the caption
        act = None
        for w in beat.words:
            if w["s"] - 0.02 <= t <= w["e"] + 0.02:
                act = w["w"].lower().strip(".,?!")
                break
        for k, w, x, base, wd in self._words_xy(beat, size, lines):
            on = act is not None and w.lower().strip(".,?!") == act
            d.text((x, base), w, font=fq, fill=(RED if on else INK), anchor="ls")

        # ---- three borderless choices: thin circle + letter + text
        ch = beat.p("choices") or []
        ans_i = int(beat.p("answer", 0))
        t_opt = beat.cue("options", beat.a + 0.25)
        t0, t_ans = self._timing(beat)
        fo = D.font(F_LABEL, 64)
        fl = D.font(F_TITLE, 44)
        for i, c in enumerate(ch):
            u = D.ease_out(D.seg(t, t_opt + 0.12 * i, t_opt + 0.12 * i + 0.22))
            if u <= 0:
                continue
            cy = self.ROW_Y0 + i * self.ROW_STEP
            cx, rr = 158, 54
            dy = (1 - u) * 12
            correct = i == ans_i and t >= t_ans
            if correct:
                pop = 1.0 + 0.10 * (1 - D.back_out(D.seg(t, t_ans, t_ans + 0.22)))
                d.ellipse([cx - rr * pop, cy - rr * pop + dy, cx + rr * pop, cy + rr * pop + dy],
                          fill=RED + (255,))
                text_on(im, (cx, cy + 3 + dy), c.get("letter", "ABC"[i]), fl, BG,
                        anchor="mm")
                col = RED
            else:
                d.ellipse([cx - rr, cy - rr + dy, cx + rr, cy + rr + dy],
                          outline=INK + (int(255 * u),), width=4)
                text_on(im, (cx, cy + 3 + dy), c.get("letter", "ABC"[i]), fl, INK,
                        anchor="mm", alpha=int(255 * u))
                col = INK
            size_o, _ = fit_wrap(c["text"], F_TITLE, 58, 620, 1, lo=38)
            fo = D.font(F_TITLE, size_o)
            txt = c["text"]
            text_on(im, (272, cy + 4 + dy), txt, fo, col, anchor="lm", alpha=int(255 * u))
            if correct:
                tw = fo.getlength(txt)
                d.line([(272, cy + 52), (272 + tw, cy + 52)], fill=RED + (255,), width=5)
                tx = 272 + tw + 34
                d.line([(tx, cy - 6), (tx + 16, cy + 14)], fill=RED + (255,), width=7)
                d.line([(tx + 16, cy + 14), (tx + 46, cy - 30)], fill=RED + (255,), width=7)

        # ---- countdown ring, top right
        if t0 - 0.25 <= t < t_ans:
            cxx, cyy, r = self.RING
            d.arc([cxx - r, cyy - r, cxx + r, cyy + r], 0, 360, fill=HAIR + (255,), width=4)
            span = max(0.8, t_ans - t0)
            u = D.clamp((t - t0) / span)
            if u > 0:
                d.arc([cxx - r, cyy - r, cxx + r, cyy + r], -90, -90 + 360 * (1 - u),
                      fill=RED + (255,), width=4)
            left = max(0, int(round((1 - u) * span if t >= t0 else span)))
            if t >= t0 - 0.25 and left > 0:
                d.text((cxx, cyy + 2), str(left), font=D.font(F_TITLE, 54), fill=INK + (255,),
                       anchor="mm")
        elif t < t0 - 0.25:
            cxx, cyy, r = self.RING
            kicker(im, (cxx, cyy - 12), beat.p("ring_label", ""), size=22, tracking=6,
                   anchor="mm")

    def sfx(self, trk, beat):
        t_opt = beat.cue("options", beat.a + 0.25)
        for i in range(len(beat.p("choices") or [])):
            trk.put(snd.tick(1250 + 180 * i, 0.05, seed=140 + i), t_opt + 0.12 * i, -28, f"opt{i}")
        t0, t_ans = self._timing(beat)
        span = max(0.8, t_ans - t0)
        for k in range(3):
            trk.put(snd.tick(1150 + 260 * k, 0.05, seed=60 + k), t0 + span * k / 3.0, -26,
                    f"count{k}")
        trk.put(snd.slam(0.7), t_ans + 0.02, -25, "answer")
        trk.put(snd.bell(784, 1.1), t_ans + 0.10, -30, "chime")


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
            u = D.back_out(D.seg(t, tr - 0.05, tr + 0.22))
            if u > 0:
                f = D.font(F_TITLE, int(beat.p("emphasis_size", 110)))
                tile, ox, oy = text_tile(str(emp), f, RED, tracking=-4, pad=40, anchor="rs")
                paste_tile(im, tile, ox, oy, 984, 268, 1.05 - 0.05 * u, int(255 * min(1, u)))
            sub = beat.p("emphasis_sub")
            if sub:
                a = D.ease_out(D.seg(t, tr + 0.20, tr + 0.45))
                kicker(im, (984, 320), sub, size=24, tracking=5, anchor="rs", alpha=int(255 * a))

        rows = beat.p("rows") or []
        vmax = max([abs(float(r["value"])) for r in rows] + [1e-9])
        ax = self.AX
        d.line([(ax, 640), (ax, 1180)], fill=HAIR + (255,), width=2)
        fv = D.font(F_TITLE, 72)

        for i, r in enumerate(rows):
            cy = self.ROWS[min(i, len(self.ROWS) - 1)]
            tt = beat.cue(f"bar{i}", beat.a + 0.18 + 0.13 * i)
            u = D.ease_out(D.seg(t, tt, tt + 0.42))
            if u <= 0:
                continue
            wbar = self.BAR_MAX * abs(float(r["value"])) / vmax * u
            col = RED if str(r.get("color", "")).lower() == "red" else INK
            d.text((320, cy + 26), str(r["label"]), font=fv, fill=col + (255,), anchor="rs")
            note = r.get("note")
            if note:
                kicker(im, (320, cy + 62), note, size=23, tracking=4, anchor="rs",
                       alpha=int(230 * u), max_w=224)   # never crosses the x=96 margin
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
    """Top half vs bottom half, dashed divider, a big number and a small field of people each."""
    key = "split_vs"

    # y budget: 240..820 top half · 850 divider · 910..1450 bottom half · caption 1517
    TOP_Y, BOT_Y, DIV_Y = 240, 910, 852
    NUM_DY, LAB_DY, FIG_DY = 200, 256, 530

    def _half(self, im, d, t, spec, y, cue, num_cue=None):
        u = D.ease_out(D.seg(t, cue, cue + 0.24))
        if u <= 0:
            return
        kicker(im, (96, y), spec.get("kicker", ""), size=30, tracking=8, alpha=int(255 * u))
        nu = D.ease_out(D.seg(t, cue if num_cue is None else num_cue,
                              (cue if num_cue is None else num_cue) + 0.24))
        if nu > 0:
            f = D.font(F_TITLE, int(spec.get("number_size", 180)))
            col = RED if str(spec.get("color", "ink")).lower() == "red" else INK
            tile, ox, oy = text_tile(str(spec["number"]), f, col, tracking=-10, pad=60)
            paste_tile(im, tile, ox, oy, 88, y + self.NUM_DY, 1.04 - 0.04 * nu, int(255 * nu))
        if spec.get("label"):
            kicker(im, (96, y + self.LAB_DY), spec["label"], size=26, tracking=6,
                   alpha=int(255 * u))

        figs = int(spec.get("figures", 0))
        nred = int(spec.get("red", 0))
        if figs:
            h = float(spec.get("fig_height", 190))
            feet = y + self.FIG_DY
            pitch = float(spec.get("pitch", 96))
            for k in range(figs):
                x = 540 + (k - (figs - 1) / 2.0) * pitch
                red = k < nred
                put_fig(im, h, RED if red else INK, red, x, feet, alpha=u)

    def draw(self, im, d, t, beat):
        top, bot = beat.p("top") or {}, beat.p("bottom") or {}
        t_top = beat.cue("top", beat.a - 0.20)
        t_bot = beat.cue("bottom", beat.a + 0.35)
        self._half(im, d, t, top, self.TOP_Y, t_top, beat.cue("top_number", t_top))
        self._half(im, d, t, bot, self.BOT_Y, t_bot, beat.cue("bottom_number", t_bot))

        t_div = beat.cue("divider", t_bot - 0.04)
        u = D.ease_out(D.seg(t, t_div, t_div + 0.35))
        if u > 0:
            y = self.DIV_Y
            dashed_line(d, (96, y), (470, y), GRAY, width=2, dash=14, gap=12, alpha=int(200 * u))
            dashed_line(d, (610, y), (984, y), GRAY, width=2, dash=14, gap=12, alpha=int(200 * u))
            kicker(im, (540, y + 8), beat.p("divider_label", "VS"), size=20, tracking=4,
                   anchor="ms", alpha=int(220 * u))

    def sfx(self, trk, beat):
        trk.put(snd.whoosh_down(0.5), beat.cue("top", beat.a - 0.20), -28, "top-in")
        trk.put(snd.thump(56, 0.45, click=0.3, seed=170), beat.cue("bottom", beat.a + 0.60),
                -20, "bottom")


PRESET_CLASSES = {c.key: c for c in (FigureRow, Grid100, QuizMinimal, BarCompare, SplitVs)}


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
        beat = self.beat_at(t)
        preset = self.presets[beat.scene]
        preset.draw(im, d, t, beat)
        if not preset.suppress_caption:
            self.caps.draw(im, t)
        # Text and labels that fade are composited through tiles (text_on) before this, so
        # flattened colour is already correct; sprites/tiles blend into the paper exactly.
        return im.convert("RGB")

    def frames(self):
        for i in range(self.nf):
            yield self.frame(i / 30.0).tobytes()


# --------------------------------------------------------------------------- format
class MinimalIcon:
    key = "minimal_icon"
    style_gate = "paper"
    captions_cls = InkCaptions
    caption_cls = InkCaptions

    def __init__(self, story=None):
        self.story = load_story(story)
        s = self.story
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

    # ---------------------------------------------------------------- scenes
    @property
    def scenes(self):
        out = []
        for b in self.story["beats"]:
            d = {"text": b["text"]}
            hold = float(b.get("hold") or 0.0)
            if b["scene"] == "quiz_minimal":
                cd = float(b.get("countdown", 3.0))
                hold = max(hold, cd + 0.95 - self.pads["gap"] / 2.0)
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
