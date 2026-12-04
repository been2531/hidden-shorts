"""H2 — THE NUMBER RANKING REVEAL: ten entries, one screen each, counted down 10 -> 1.

The @histriphy structure (`Worlds Biggest Economies in 2075`, 5.21 M views, 12,641 comments)
without its satellite map: the rank, the country and the number fill the frame one at a time,
2-3 s of breath each, and the last screen of the episode is the whole table — the recap that
answers "who is #1" and gives the next click a reason.

    python3 -m nfmt.build hs_h2_gdp2075
    python3 -m nfmt.build rank_reveal                 # the default episode (2075 GDP)

Why a format of its own and not a `morph_rail` device: a ranking is ONE stable board that fills
in ten steps, while morph_rail is a camera travelling across five to seven stations. Everything
else is the house's: the cream drafting sheet and its five tones, Poppins display faces,
`nfmt.engine` (edge-tts WordBoundary = the caption clock), `amp.audio` / `amp.sfx` (the -14.5
LUFS master) and `amp.qa` (the 14 checks) — nothing here re-implements audio or QA.

## One screen (what the frame is made of)

    masthead     "THE TEN BIGGEST / ECONOMIES · 2075" tracked 30 px, the citation top right
    rank         #10 ... #1, Poppins ExtraBold 152 px, the "#" at 40 % — red only on #1
    name         the country, fitted to the 888 px column (96 -> 64 px)
    number       the value at 250 px, tabular figures, counting up as it lands
    unit         "TRILLION USD · 2021 PRICES" tracked 26 px, grey — one fixed line per episode
    bar          a 12 px rule from 96 to 984: the sheet's TRACK, filled to value / #1
    captions     the quiet caption at the foot of the sheet (inactive grey, active ink)

The opening screen is the poster: "TOP 10" over the subject over the year, laid out on the same
bands as an entry, so the countdown rolls out of it instead of cutting.

## Motion (no cuts, no morphs)

The entry block ROLLS: rank, name and number sit in their own clip bands, and the outgoing entry
leaves through the top of its band while the incoming rises from below (0.42 s, one move). The
number counts 0 -> value in 0.55 s, eased out, so it settles exactly as the roll lands, and the
bar fills on the same clock. Every 10 -> 9 -> ... -> 1 step is one continuous motion that starts
0.16 s before the voice says the rank. Nothing is stretched or morphed — the reel turns.

## The recap

The outro scene replaces the block with the whole table (ten rows, 98 px, a full-width 5 px bar
each) and one annotation computed from the spec's own values (the top three's share of the ten).
It is the episode's cover frame and its loop point.

## Data

One `publish/<episode>.json` per episode: title / cite plus a `spec` block with the masthead, the
poster, the unit, the intro and outro lines and ten rows (`rank`, `name`, `value`, `display`,
`say`). Nothing about the picture is authored in Python, so a new ranking is a JSON file.
`validate_spec` refuses a table whose values do not descend with the ranks, a name that cannot be
set at 64 px inside the column, or a row without its spoken line.
"""
from __future__ import annotations

import json
import sys
from functools import lru_cache

from PIL import Image, ImageDraw

from .. import config
from .. import draw as D
from .. import snd
# The house colour law lives in nfmt/palette.py (owner 2026-11-19) — imported, not copied, so the sheet
# stays one cream in every format the channel ships.
from ..palette import INK, MATTE, MID, PAPER, RED, TRACK

sys.path.insert(0, str(config.REPO2))
from amp.captions import DANGLING_ENDS, chunk as amp_chunk  # noqa: E402

W, H, FPS = config.W, config.H, config.FPS

F_NUM = config.F_PILL       # Poppins ExtraBold — ranks, names, numbers
F_LAB = config.F_LABEL      # Poppins Bold      — tracked labels and captions

M_L, M_R = 96, 984          # the column: every element starts at 96 and ends at 984
BAR_Y, BAR_H = 1380, 12

# ---- the entry block's clip bands (y0, y1) and the baseline inside each --------------------
RANK_BAND, RANK_BASE, RANK_SIZE = (388, 618), 600, 152
NAME_BAND, NAME_BASE = (632, 784), 748
VALUE_BAND, VALUE_BASE, VALUE_SIZE = (812, 1172), 1118, 250
UNIT_BASE = 1212

ROLL_S = 0.42               # one roll, band height per roll
COUNT_S = 0.55              # 0 -> value, eased out
RAFT = 0.04                 # one frame of lead, so the picture is there when the word lands

# ---- the recap table ----------------------------------------------------------------------
REC_Y0, REC_ROW = 356, 98
REC_RANK_R, REC_NAME_X = M_L + 60, M_L + 76
REC_NAME_SIZE, REC_VAL_SIZE, REC_RANK_SIZE = 44, 44, 34
REC_NOTE_Y = 1390

RANK_GREY = (104, 104, 100)   # the rank's own grey: darker than a label, lighter than the subject
CAP_BOTTOM = 1560


# ------------------------------------------------------------------ tabular figures
@lru_cache(maxsize=64)
def _digit_adv(path, size):
    """One advance for every digit — the tabular cell. Poppins' figures are already even, but
    measuring them once makes the column true for any face we swap in later."""
    f = D.font(path, size)
    return max(f.getlength(c) for c in "0123456789")


def tab_width(s, path, size):
    """Width of `s` with every digit in one cell (a comma and a full stop are narrow)."""
    adv = _digit_adv(path, size)
    f = D.font(path, size)
    w = 0.0
    for ch in s:
        if ch.isdigit():
            w += adv
        elif ch == ",":
            w += adv * 0.30
        elif ch == ".":
            w += adv * 0.28
        elif ch == " ":
            w += adv * 0.45
        else:
            w += f.getlength(ch)
    return w


def tab_ink_right(s, path, size):
    """Where the last digit's INK ends inside the tabular cell — so a suffix set after a number is
    set after the digit it follows, not after the cell's empty side bearing."""
    if not s or not s[-1].isdigit():
        return tab_width(s, path, size)
    adv = _digit_adv(path, size)
    w = tab_width(s, path, size)
    box = D.font(path, size).getbbox(s[-1])
    return w - adv / 2.0 + (box[2] - box[0]) / 2.0


def tab_text(td, x, base, s, path, size, fill, anchor="ls"):
    """Draw `s` with tabular figures, each digit centred in its cell; `rs` right-aligns on x.
    Returns the drawn width, so a caller can place a suffix after it."""
    adv = _digit_adv(path, size)
    f = D.font(path, size)
    w_all = tab_width(s, path, size)
    cx = x - w_all if anchor[0] == "r" else x
    for ch in s:
        if ch.isdigit():
            td.text((cx + adv / 2, base), ch, font=f, fill=fill, anchor="ms")
            cx += adv
        elif ch in ".,":
            w = adv * (0.30 if ch == "," else 0.28)
            td.text((cx + w / 2, base), ch, font=f, fill=fill, anchor="ms")
            cx += w
        else:
            td.text((cx, base), ch, font=f, fill=fill, anchor="ls")
            cx += f.getlength(ch)
    return w_all


def tracked_right(d, x_right, y, s, path, size, fill, tracking):
    """A tracked label whose RIGHT edge is x_right — `D.tracked` anchors left or centre only."""
    f = D.font(path, size)
    w = sum(f.getlength(c) for c in s) + tracking * (len(s) - 1)
    D.tracked(d, (x_right - w, y), s, f, fill, tracking=tracking, anchor="ls")
    return w


# ------------------------------------------------------------------ spec
class SpecError(ValueError):
    pass


DEFAULT_EPISODE = "hs_h2_gdp2075"


def load_publish(stem):
    p = config.REPO2 / "publish" / f"{stem}.json"
    if not p.is_file():
        raise SpecError(f"no episode file {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def decimals_of(display):
    return len(str(display).split(".")[1]) if "." in str(display) else 0


def validate_spec(spec, where="spec"):
    """Refuse a table the canvas cannot say honestly; every message carries the range and why."""
    rows = spec.get("rows") or []
    if not (5 <= len(rows) <= 12):
        raise SpecError(f"{where}.rows has {len(rows)} entries — a countdown is 5-12")
    for k in ("unit", "intro", "outro"):
        if not str(spec.get(k) or "").strip():
            raise SpecError(f"{where}.{k} is empty — every episode names its unit and speaks")
    prev = None
    for i, r in enumerate(rows):
        for k in ("rank", "name", "value", "display", "say"):
            if k not in r:
                raise SpecError(f"{where}.rows[{i}] is missing {k!r}")
        if r["rank"] != i + 1:
            raise SpecError(f"{where}.rows[{i}].rank {r['rank']} — rows are written 1..{len(rows)} "
                            f"in rank order")
        name = str(r["name"]).strip()
        if not name or len(name) > 24 or len(name.split()) > 3:
            raise SpecError(f"{where}.rows[{i}].name {r['name']!r} is not a canvas name "
                            f"(3 words / 24 chars)")
        if not isinstance(r["value"], (int, float)) or not r["value"] > 0:
            raise SpecError(f"{where}.rows[{i}].value {r['value']!r} must be a positive number")
        if prev is not None and float(r["value"]) > prev + 1e-9:
            raise SpecError(f"{where}.rows[{i}] is rank {r['rank']} at {r['value']} — above the "
                            f"entry ranked {r['rank'] - 1} ({prev}); a countdown descends")
        prev = float(r["value"])
        dis = str(r["display"])
        if not dis.replace(",", "").replace(".", "").isdigit():
            raise SpecError(f"{where}.rows[{i}].display {dis!r} is not a number as printed")
        size = D.fit_size(name.upper(), F_NUM, 96, M_R - M_L, lo=64)
        if D.font(F_NUM, size).getlength(name.upper()) > M_R - M_L:
            raise SpecError(f"{where}.rows[{i}].name {name!r} does not set at 64 px inside the "
                            f"{M_R - M_L} px column — shorten it")
        if len(str(r["say"]).split()) < 3:
            raise SpecError(f"{where}.rows[{i}].say {r['say']!r} is shorter than a spoken line")
    uf = D.font(F_LAB, 26)
    unit_w = sum(uf.getlength(c) + 5.0 for c in str(spec["unit"]).upper())
    if unit_w > M_R - M_L:
        raise SpecError(f"{where}.unit {spec['unit']!r} is {int(unit_w)} px tracked — over the column")
    lines = spec.get("masthead") or ["THE TEN BIGGEST"]
    if isinstance(lines, str):
        lines = [lines]
    if len(lines) > 3:
        raise SpecError(f"{where}.masthead has {len(lines)} lines — the slate holds 3")
    hf = D.font(F_LAB, 30)
    for line in lines:
        w = sum(hf.getlength(c) + 7.0 for c in str(line).upper())
        if w > 640:
            raise SpecError(f"{where}.masthead line {line!r} is {int(w)} px — over 640, where the "
                            f"citation sits on the same row")
    return spec


# ------------------------------------------------------------------ captions
class RailCaptions:
    """1-3 word chunks at the foot of the sheet: the words not yet said in grey, the word being
    said in ink. No red — the #1's rank is the screen's one red point and captions do not compete."""

    SIZE = 46

    def __init__(self, words, total, cuts=None, max_w=900):
        self.words = [dict(w) for w in words]
        self.total = total
        fits = lambda txt: D.font(F_LAB, self.SIZE).getlength(txt) <= max_w
        chunks = amp_chunk(self.words, max_words=3, max_chars=22, fits=fits)
        self.chunks = self._balance(chunks, fits)
        widest = max((self._w(c) for c in self.chunks), default=0.0)
        top = CAP_BOTTOM - int(self.SIZE * 0.74)
        self.safe = {"ok": top >= 300 and CAP_BOTTOM <= 1632 and widest <= max_w,
                     "min_y": int(top), "max_y": int(CAP_BOTTOM), "widest_px": int(widest),
                     "bottom_margin_px": H - CAP_BOTTOM,
                     "bottom_margin_pct": round((H - CAP_BOTTOM) / 19.2, 1)}

    def _w(self, ch):
        return D.font(F_LAB, self.SIZE).getlength(self._txt(ch))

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
        """The chunk being said. It ends 0.45 s after its last word, not at the next chunk: the
        countdown cuts to the next country on the line boundary, and a chunk held across the gap
        would still read "7.6." while the screen already says GERMANY."""
        for i, ch in enumerate(self.chunks):
            a = ch[0]["s"]
            nxt = self.chunks[i + 1][0]["s"] if i + 1 < len(self.chunks) else self.total
            b = min(nxt, ch[-1]["e"] + 0.45)
            if a - 0.02 <= t < b:
                return i, ch
        return None, None

    def draw(self, im, t):
        i, ch = self.chunk_at(t)
        if not ch:
            return
        act = self.active(t)
        d = ImageDraw.Draw(im)
        f = D.font(F_LAB, self.SIZE)
        space = f.getlength(" ")
        parts = [(w, f.getlength(w["w"].upper())) for w in ch]
        tw = sum(p[1] for p in parts) + space * (len(parts) - 1)
        x = 540 - tw / 2
        base = CAP_BOTTOM + (1 - D.ease_out(D.seg(t, ch[0]["s"], ch[0]["s"] + 0.10))) * 12
        for w, wpx in parts:
            on = act is not None and w is act
            d.text((x, base), w["w"].upper(), font=f, fill=INK if on else MID, anchor="ls")
            x += wpx + space


# ------------------------------------------------------------------ format
class RankReveal:
    key = "rank_reveal"
    out_name = "hs_h2_rank_reveal.mp4"
    dur_range = (24.0, 40.0)
    style_gate = "paper"
    style_frames = 15

    # the countdown is a fast read: 0.26 s between beats, and the voice at +15 % (measured
    # 2026-12-04: 2.9 s per beat instead of 3.7 s at the +8 % house default)
    rate = "+15%"
    pads = {"lead": 0.32, "gap": 0.26, "tail": 0.55}
    encode = {"crf": 18, "preset": "medium", "noise": 0.85}
    captions_cls = RailCaptions
    caption_cls = RailCaptions

    def __init__(self):
        self.load_spec(load_publish(DEFAULT_EPISODE))

    # ---------------------------------------------------------------- data
    def load_spec(self, meta):
        """`meta` is a publish/<id>.json document: title / cite plus the `spec` block holding the
        table, the poster, the unit and the two spoken bookends."""
        spec = validate_spec(meta.get("spec") or {}, where=str(meta.get("id") or "spec"))
        self.meta, self.spec = meta, spec
        self.episode_id = str(meta.get("id") or DEFAULT_EPISODE)
        self.rows = spec["rows"]
        self.n = len(self.rows)
        self.max_value = max(float(r["value"]) for r in self.rows)
        self.thousands = bool(spec.get("thousands"))
        self.suffix = str(spec.get("suffix") or "")
        self.title = [str(x) for x in (spec.get("masthead") or ["THE TEN BIGGEST"])][:3]
        self.cite = str(meta.get("cite") or spec.get("cite") or "")
        self.unit = str(spec["unit"]).upper()
        self.poster = {"kicker": str(spec.get("kicker") or f"TOP {self.n}"),
                       "name": str(spec.get("poster_name") or spec["masthead"][-1]),
                       "value": str(spec.get("poster_value") or "")}
        self.annot = self._annotation()
        self.scenes, self.reveal = self._scenes()
        return self

    def _scenes(self):
        """One narration line per screen: poster, ten entries (10 -> 1), outro. `reveal` carries the
        row each entry speaks for, so the renderer never re-derives the order."""
        scenes = [{"text": self.spec["intro"], "hold": float(self.spec.get("intro_hold", 0.05))}]
        reveal = []
        for r in sorted(self.rows, key=lambda x: -x["rank"]):
            scenes.append({"text": r["say"], "hold": float(self.spec.get("row_hold", 0.0))})
            reveal.append(r)
        scenes.append({"text": self.spec["outro"], "hold": float(self.spec.get("outro_hold", 0.45))})
        return scenes, reveal

    def value_str(self, row, u=1.0):
        """The number as printed, or mid-count when u < 1 (the row's own decimals are kept)."""
        v = float(row["value"]) * max(0.0, min(1.0, u))
        dec = decimals_of(row["display"])
        return f"{v:,.{dec}f}" if self.thousands else f"{v:.{dec}f}"

    def _annotation(self):
        by_rank = sorted(self.rows, key=lambda x: x["rank"])
        top = sum(float(r["value"]) for r in by_rank[:3])
        share = 100.0 * top / sum(float(r["value"]) for r in self.rows)
        return f"THE TOP THREE ARE {round(share):.0f}% OF THE TEN"

    def annotation(self):
        return self.annot

    # ---------------------------------------------------------------- clock
    def clock(self, windows, total, words=None):
        """The stack of screens: the poster (scene 0), then one screen per entry (scene 1..n). A
        screen's roll starts RAFT before its line; a row's number settles on the word that says it."""
        words = words or []
        stack = []
        a0, b0 = windows[0] if windows else (0.0, 2.0)
        stack.append({"kind": "poster", "rank": None, "row": None, "t0": -1.0, "t1": b0,
                      "win": (a0, b0), "t_land": a0 + 0.60, "name": self.poster["name"],
                      "display": self.poster["value"], "suffix": ""})
        for k, row in enumerate(self.reveal):
            if 1 + k >= len(windows):
                break
            a, b = windows[1 + k]
            stack.append({"kind": "row", "rank": row["rank"], "row": row, "t0": max(0.0, a - RAFT),
                          "t1": b, "win": (a, b), "t_land": self._land(row, a, b, words),
                          "name": str(row["name"]).upper(), "display": str(row["display"]),
                          "suffix": self.suffix})
        return {"stack": stack, "t_recap": max(0.0, windows[-1][0] - 0.30),
                "t_total": total, "windows": windows}

    @staticmethod
    def _land(row, a, b, words):
        """When the number has counted to its value: the start of the spoken number + 0.22 s. Found
        by walking to the last word of the country name and one word further."""
        if not words:
            return a + 0.80
        last = str(row["name"]).split()[-1].lower().strip(".,")
        inside = [w for w in words if a - 0.30 <= w["s"] <= b + 0.05]
        for i, w in enumerate(inside):
            if w["w"].lower().strip(".,") == last and i + 1 < len(inside):
                return min(b - 0.10, inside[i + 1]["s"] + 0.22)
        return a + 0.80

    # ---------------------------------------------------------------- sfx
    def sfx(self, trk, words, windows, total):
        tl = self.clock(windows, total, words)
        trk.put(snd.pen_scratch(0.34, seed=3), 0.12, -30, "rule")
        trk.put(snd.paper_tap(0.10, seed=8), 0.44, -30, "poster")
        for i, e in enumerate(tl["stack"][1:]):
            g = -20 if e["rank"] > 1 else -15
            trk.put(snd.tick(2000, 0.05, seed=31 + i), e["t0"] + 0.10, -24, f"roll{e['rank']}")
            trk.put(snd.thump(52, 0.34, click=0.22, seed=51 + i), e["t_land"] - 0.04, g,
                    f"land{e['rank']}")
            if e["rank"] == 1:
                trk.put(snd.bell(620, 1.5), e["t_land"] + 0.08, -22, "bell1")
        rec = tl["t_recap"]
        for k in range(self.n):
            trk.put(snd.tick(1480 + 40 * k, 0.04, seed=71 + k), rec + 0.12 + k * 0.055, -30, f"rec{k}")
        trk.put(snd.pulse(0.30, 58), rec + 0.10, -27, "recap-under")
        trk.put(snd.bell(700, 1.3), rec + 1.05, -30, "close")

    # ---------------------------------------------------------------- renderer
    def renderer(self, words, windows, total, caps):
        return Renderer(self, caps, self.clock(windows, total, words))

    def still(self, t, words=None, windows=None, total=None):
        """One frame at `t` without a render pass — the sheet tool and the tests use this."""
        words = words or []
        if windows is None:
            windows = [[0.0, 2.2]] + [[2.2 + i * 2.4, 4.6 + i * 2.4] for i in range(self.n)]
            windows.append([2.2 + self.n * 2.4, 6.8 + self.n * 2.4])
        total = total or windows[-1][1]
        r = Renderer(self, RailCaptions(words, total), self.clock(windows, total, words))
        return r.frame(t)


# ------------------------------------------------------------------ renderer
class Renderer:
    def __init__(self, fmt, caps, tl):
        self.f, self.caps, self.tl = fmt, caps, tl
        self.nf = int(round(tl["t_total"] * FPS))
        self.paper = Image.new("RGB", (W, H), PAPER)
        self.motion = {"diffs": []}

    # ---- the sheet ---------------------------------------------------------
    def _masthead(self, im, t):
        d = ImageDraw.Draw(im)
        for k, line in enumerate(self.f.title):
            D.tracked(d, (M_L, 178 + k * 44), line.upper(), D.font(F_LAB, 30),
                      INK + (232,), tracking=7, anchor="ls")
        if self.f.cite:
            tracked_right(d, M_R, 190, self.f.cite.upper(), F_LAB, 19, MID + (200,), 4)
        # the rule under the masthead — print on the page at frame 0, the hook is the poster
        d.line([(M_L, 272), (M_R, 272)], fill=INK + (110,), width=2)

    # ---- the stack ---------------------------------------------------------
    def _state(self, t):
        """(current screen, its index, rise, count progress). Beats are CUT, not dissolved: the new
        screen is on the paper the instant its line starts, and what moves is the screen itself —
        it settles 26 px up into place while the number counts to its value. A crossfade would put
        two country names on top of each other for a quarter of a second; a cut on the beat does
        not, and it is how the reference channel changes country."""
        cur, idx = None, -1
        for i, e in enumerate(self.tl["stack"]):
            if t >= e["t0"]:
                cur, idx = e, i
            else:
                break
        if cur is None:
            return None, -1, 0.0, 0.0
        rise = 26.0 * (1.0 - D.ease_out(D.seg(t, cur["t0"], cur["t0"] + 0.16), 3))
        c = 1.0 if cur["kind"] == "poster" else \
            D.ease_out(D.seg(t, cur["t0"] + 0.06, cur["t0"] + 0.06 + COUNT_S), 2.2)
        return cur, idx, rise, c

    def _screen(self, im, e, c, dy=0.0):
        """One screen, drawn straight onto the sheet: rank, name, number and bar at their fixed
        places, shifted by `dy` while the screen settles. No layer, no alpha — a frame is one pass
        of text, which keeps a 33 s render near a minute on two cores."""
        self._rank_line(im, e, RANK_BASE + dy)
        self._name_line(im, e, NAME_BASE + dy)
        self._value_line(im, e, VALUE_BASE + dy, c)
        if e["kind"] == "row":
            w = (M_R - M_L) * float(e["row"]["value"]) / self.f.max_value * c
            if w > 1:
                ImageDraw.Draw(im).rectangle([M_L, BAR_Y, M_L + w, BAR_Y + BAR_H], fill=INK)

    def _rank_line(self, im, e, base):
        d = ImageDraw.Draw(im)
        if e["kind"] == "poster":
            # a label, not a headline: the same tracked caps as the masthead
            if self.f.poster["kicker"]:
                D.tracked(d, (M_L, base - 6), self.f.poster["kicker"].upper(), D.font(F_LAB, 44),
                          MID, tracking=12, anchor="ls")
            return
        col = RED if e["rank"] == 1 else RANK_GREY
        small = int(RANK_SIZE * 0.62)
        hash_w = D.font(F_NUM, small).getlength("#")
        d.text((M_L, base - 8), "#", font=D.font(F_NUM, small), fill=col, anchor="ls")
        tab_text(d, M_L + hash_w + 8, base, str(e["rank"]), F_NUM, RANK_SIZE, col)

    def _name_line(self, im, e, base):
        name = e["name"]
        size = D.fit_size(name, F_NUM, 96, M_R - M_L, lo=64)
        ImageDraw.Draw(im).text((M_L, base), name, font=D.font(F_NUM, size), fill=INK, anchor="ls")

    def _value_line(self, im, e, base, c):
        d = ImageDraw.Draw(im)
        if e["kind"] == "poster":
            s = e["display"]
            if s:
                size = D.fit_size(s, F_NUM, VALUE_SIZE, M_R - M_L, lo=120)
                tab_text(d, M_L, base, s, F_NUM, size, INK)
            return
        s = self.f.value_str(e["row"], c)
        tab_text(d, M_L, base, s, F_NUM, VALUE_SIZE, INK)
        if e["suffix"]:
            ink = tab_ink_right(self.f.value_str(e["row"], 1.0), F_NUM, VALUE_SIZE)
            d.text((M_L + ink + 24, base), e["suffix"], font=D.font(F_NUM, int(VALUE_SIZE * 0.42)),
                   fill=MID, anchor="ls")

    def _unit_line(self, im):
        D.tracked(ImageDraw.Draw(im), (M_L, UNIT_BASE), self.f.unit, D.font(F_LAB, 26),
                  MID, tracking=5, anchor="ls")

    def _entry(self, im, t):
        ImageDraw.Draw(im).rectangle([M_L, BAR_Y, M_R, BAR_Y + BAR_H], fill=TRACK + (255,))
        cur, _idx, rise, c = self._state(t)
        if cur is not None:
            self._screen(im, cur, c, dy=rise)
        self._unit_line(im)

    # ---- the recap ---------------------------------------------------------
    def _recap(self, im, t):
        d = ImageDraw.Draw(im)
        t0 = self.tl["t_recap"]
        for i, row in enumerate(sorted(self.f.rows, key=lambda r: r["rank"])):
            a = D.ease_out(D.seg(t, t0 + 0.02 + i * 0.05, t0 + 0.02 + i * 0.05 + 0.26))
            if a <= 0:
                continue
            y = REC_Y0 + i * REC_ROW
            col = RED if row["rank"] == 1 else MID
            tab_text(d, REC_RANK_R, y + 58, str(row["rank"]), F_NUM, REC_RANK_SIZE, col + (int(255 * a),),
                     anchor="rs")
            name = str(row["name"]).upper()
            size = D.fit_size(name, F_NUM, REC_NAME_SIZE, 520, lo=30)
            d.text((REC_NAME_X - (1 - a) * 16, y + 58), name, font=D.font(F_NUM, size),
                   fill=INK + (int(255 * a),), anchor="ls")
            tab_text(d, M_R, y + 58, str(row["display"]), F_NUM, REC_VAL_SIZE, INK + (int(255 * a),),
                     anchor="rs")
            # the row's bar is the chart: a full-width track with the value's share filled
            d.rectangle([REC_NAME_X, y + 84, M_R, y + 89], fill=MATTE + (int(255 * a),))
            w = (M_R - REC_NAME_X) * float(row["value"]) / self.f.max_value * a
            if w > 0.5:
                d.rectangle([REC_NAME_X, y + 84, REC_NAME_X + w, y + 89], fill=INK + (int(255 * a),))
        # one annotation, computed from the same numbers the table prints
        a = D.ease_out(D.seg(t, t0 + 0.95, t0 + 1.35))
        if a > 0:
            D.tracked(d, (M_L, REC_NOTE_Y), self.f.annot, D.font(F_LAB, 24),
                      INK + (int(215 * a),), tracking=6, anchor="ls")
            D.tracked(d, (M_L, REC_NOTE_Y + 44), self.f.unit, D.font(F_LAB, 21),
                      MID + (int(205 * a),), tracking=5, anchor="ls")

    # ---- frame -------------------------------------------------------------
    def frame(self, t):
        im = self.paper.copy()
        self._masthead(im, t)
        if t < self.tl["t_recap"]:
            self._entry(im, t)
        else:
            self._recap(im, t)
        self.caps.draw(im, t)
        return im

    def frames(self):
        import numpy as np
        prev, still, stills = None, 0.0, []
        for i in range(self.nf):
            t = i / FPS
            im = self.frame(t)
            yield im.tobytes()
            if i % 6 == 3:
                a = np.asarray(im.convert("L").resize((135, 240)), dtype=np.int16)
                if prev is not None:
                    diff = float(np.abs(a - prev).mean())
                    self.motion["diffs"].append([round(t, 2), round(diff, 2)])
                    if diff < 0.08:
                        still += 6 / FPS
                    else:
                        if still > 0:
                            stills.append([round(t, 2), round(still, 2)])
                        still = 0.0
                prev = a
        self.motion["longest_still_s"] = round(max([s[1] for s in stills], default=0.0), 2)
        self.motion["stills"] = stills[:6]

    # ---- still gate --------------------------------------------------------
    def layout_report(self):
        """Every printed line's box, measured: nothing may cross the column, overlap another line
        or leave the safe area. Called by the still sheet and the unit test."""
        problems, boxes = [], []
        for e in self.tl["stack"]:
            if e["kind"] == "poster":
                continue
            row = e["row"]
            name = str(row["name"]).upper()
            nsize = D.fit_size(name, F_NUM, 96, M_R - M_L, lo=64)
            box = {
                "rank": row["rank"],
                "rank": [M_L, RANK_BASE - int(RANK_SIZE * 0.74),
                         M_L + 18 + tab_width(str(row["rank"]), F_NUM, RANK_SIZE), RANK_BASE],
                "name": [M_L, NAME_BASE - int(nsize * 0.76),
                         M_L + int(D.font(F_NUM, nsize).getlength(name)), NAME_BASE],
                "value": [M_L, VALUE_BASE - int(VALUE_SIZE * 0.74),
                          M_L + int(tab_ink_right(self.f.value_str(row, 1.0), F_NUM, VALUE_SIZE)),
                          VALUE_BASE],
            }
            boxes.append(box)
            for a, b in (("rank", "name"), ("name", "value"), ("rank", "value")):
                if _hit(box[a], box[b]):
                    problems.append([row["rank"], f"{a} over {b}", box[a], box[b]])
            for k in ("rank", "name", "value"):
                x0, y0, x1, y1 = box[k]
                if x0 < 60 or x1 > 1000 or y0 < 300 or y1 > CAP_BOTTOM - 60:
                    problems.append([row["rank"], f"{k} outside the column", box[k]])
        return {"pass": not problems, "problems": problems, "n": len(boxes)}


def _hit(a, b, pad=3):
    return not (a[2] + pad < b[0] or b[2] + pad < a[0] or a[3] < b[1] or b[3] < a[1])
