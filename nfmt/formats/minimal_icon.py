"""Probe 3 — 순백 미니멀 아이콘 (Sprouts / Tapakapa 계열).

Off-white canvas, ink line figures, exactly one accent (red). One canvas, one composition:
a row of identical witness figures above a single red figure lying on the ground.
The row's count is the whole story — 10 witnesses (nobody moves) → 1 witness (85% help)
→ 5 witnesses (31%) → 10 again. Numbers snap, nothing counts up, nothing glows.

Typography: Sprouts' condensed heavy grotesque title (Poppins ExtraBold, ink) with one
red full stop; numbers in the same face; labels/citation in tracked Poppins Bold grey.
Captions: ink, in-frame, word-synced, no stroke (light background — no black box, no halo).
"""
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

F_TITLE = config.F_PILL
F_LABEL = config.F_LABEL

TITLE = ("The Bystander", "Effect")
CAP_BOTTOM = 1560

NUM_Y = 645
LABEL_Y = 788
FEET = 1130          # witness row: feet baseline
ROW_H = 222          # witness figure height
PITCH = 76
X0 = 540.0           # row is centred on 540; 10 figures -> 153 .. 927
VIC = (540, 1282)    # red figure lying in front of the row
VIC_LEN = 300
CITE_Y = 1424
NUM_SIZE = 232


# --------------------------------------------------------------------------- figure sprite
@D.lru_cache(maxsize=512)
def _fig(height, color, filled, ss=3):
    """One witness. 100x300 design box, stroke 9 → line-icon look (Sprouts), or solid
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

    # head + torso
    d.ellipse([S(8), S(24), S(60), S(76)], fill=col)
    d.rounded_rectangle([S(56), S(26), S(178), S(74)], radius=S(15), fill=col)
    # one arm thrown out above the body
    seg((S(78), S(34)), (S(104), S(8)), S(10))
    # legs, slightly bent
    seg((S(172), S(40)), (S(232), S(30)), S(12))
    seg((S(232), S(30)), (S(288), S(44)), S(10))
    seg((S(172), S(60)), (S(236), S(70)), S(12))
    seg((S(236), S(70)), (S(290), S(74)), S(10))
    return im.resize((w, h), Image.LANCZOS)


# --------------------------------------------------------------------------- captions (ink)
class InkCaptions:
    """1-3 word chunks from the repo contract (`amp.captions.chunk`), drawn in ink.
    No stroke and no box: the background is paper, so contrast comes from colour, not shadow."""

    SIZE = 58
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


# --------------------------------------------------------------------------- format
class MinimalIcon:
    key = "minimal_icon"
    out_name = "hs_style3_minimal_icon.mp4"
    dur_range = (15.0, 22.0)
    style_gate = "paper"

    scenes = [
        {"text": "A man collapses in a crowded street."},
        {"text": "Ten people see him. Nobody moves."},
        {"text": "Alone, eighty five percent would help."},
        {"text": "With four others watching, thirty one."},
        {"text": "Psychologists call it diffusion of responsibility."},
        {"text": "The crowd doesn't make you safer. It makes you quieter."},
    ]
    captions_cls = InkCaptions
    caption_cls = InkCaptions
    pads = {"lead": 0.30, "gap": 0.42, "tail": 0.85}
    encode = {"crf": 18, "preset": "medium", "noise": 0.9}

    # ---------------------------------------------------------------- cues
    def _cue(self, frag, after=0.0):
        for w in self.words:
            if w["w"].lower().strip(".,?!") == frag.lower():
                return w["s"] + after
        return after

    def timeline(self, words, windows, total):
        self.words, self.windows, self.total = words, windows, total
        (a1, b1), (a2, b2), (a3, b3), (a4, b4), (a5, b5), (a6, b6) = windows[:6]
        tl = dict(
            t_in=-0.85,                     # frame 0 is the poster: the row is already there
            t_vic=-0.50,                    # already down at frame 0
            t_impact=self._cue("collapses", -0.02),   # the ring + thump land on the word
            t_push=a2 - 0.05,               # slow push-in over "ten people see him"
            t_pulse=self._cue("moves", -0.10),
            t_out=a3 - 0.30,                # the crowd leaves
            t_one=a3 - 0.10,                # one witness stays and steps to the fallen man
            t_85=self._cue("eighty", 0.02),
            t_four=self._cue("four", 0.02),
            t_31=self._cue("thirty", 0.02),
            t_back=a5 + 0.22,               # the crowd returns as the mechanism is named
            t_cite=a5 + 0.95,
            t_last=self._cue("quieter", -0.05),
            a5=a5, a6=a6, total=total, w=windows)
        self.tl = tl
        return tl

    # ---------------------------------------------------------------- sfx
    def sfx(self, trk, words, windows, total):
        tl = self.timeline(words, windows, total)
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
        trk.put(snd.bell(720, 1.4), tl["a6"] + 0.30, -24, "bell")
        trk.put(snd.tick(1500, 0.06, seed=111), max(tl["t_cite"], total - 1.10), -28, "close")

    def renderer(self, words, windows, total, caps):
        self.timeline(words, windows, total)
        return Renderer(self, caps)


# --------------------------------------------------------------------------- renderer
class Renderer:
    def __init__(self, fmt, caps):
        self.f, self.caps, self.tl = fmt, caps, fmt.tl
        self.nf = int(round(fmt.total * 30))
        self.bg = Image.new("RGB", (W, H), BG)
        ts = D.fit_size(TITLE[0], F_TITLE, 112, 900)
        self.tsize = ts
        self.nfnt = D.font(F_TITLE, NUM_SIZE)

    # ---- camera (slow push-in on the witness row / red figure only)
    def _cam(self, t):
        tl = self.tl
        u = D.smooth(D.seg(t, tl["t_push"], tl["t_push"] + 2.6))
        return 1.0 + 0.05 * u

    def _tx(self, x, y, s):
        return 540 + (x - 540) * s, 1110 + (y - 1110) * s

    # ---- crowd state per figure index: (x, alpha)
    def _crowd(self, t):
        """Identical witnesses in one row. The count is the story:
        10 (nobody moves) -> 1 steps forward (85%) -> the 4 join, he steps back (31%) -> 10 again."""
        tl = self.tl
        row = [X0 + (i - 4.5) * PITCH for i in range(10)]
        keeper = 4
        join = (2, 3, 5, 6)          # the "four others"
        rest = (0, 1, 7, 8, 9)
        fwd = (D.ease_out(D.seg(t, tl["t_one"], tl["t_one"] + 0.50))
               * (1 - D.ease_out(D.seg(t, tl["t_four"] - 0.15, tl["t_four"] + 0.25))))
        out = []
        for i in range(10):
            a = D.ease_out(D.seg(t, tl["t_in"] + i * 0.055, tl["t_in"] + i * 0.055 + 0.16))
            x, feet, h = row[i], FEET, ROW_H * (1 + 0.05 * fwd if i == keeper else 1.0)
            if i != keeper:                      # the crowd walks off (keeper stays)
                t_off = tl["t_out"] + abs(i - keeper) * 0.045
                u = D.ease_out(D.seg(t, t_off, t_off + 0.30))
                a *= 1 - u
                x += (34 if i > keeper else -34) * u
            if i in join:
                d = abs(i - keeper) * 0.06
                k = D.ease_out(D.seg(t, tl["t_four"] + d, tl["t_four"] + d + 0.30))
                if k > 0:
                    a = max(a, k)
                    x = D.lerp(x + (60 if i > keeper else -60), row[i], k)
            if i in rest:
                d = abs(i - keeper) * 0.04
                k = D.ease_out(D.seg(t, tl["t_back"] + d, tl["t_back"] + d + 0.45))
                if k > 0:
                    a = max(a, k)
                    x = D.lerp(x, row[i], k)      # walk back onto the exact row slot
            if i == keeper:                      # steps to the fallen man, then back into the row
                x = D.lerp(row[i], 336, fwd)
                feet = D.lerp(FEET, 1222, fwd)
            out.append((x, feet, min(1.0, a)))
        return out

    def frame(self, t):
        tl = self.tl
        im = self.bg.copy().convert("RGBA")
        d = ImageDraw.Draw(im)
        s = self._cam(t)

        # ---------------- witness row (one gesture: the row ticks in / leaves / returns)
        for i, (x, feet0, a) in enumerate(self._crowd(t)):
            if a <= 0.01:
                continue
            h = ROW_H * s * (1.05 if (i == 4 and feet0 > FEET + 1) else 1.0)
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
            vic = _victim(VIC_LEN * s)
            vy = VIC[1] + (1 - av) * 26
            vx, vy = self._tx(VIC[0], vy, s)
            vsp = vic.copy()
            vsp.putalpha(vsp.getchannel("A").point(lambda v: int(v * av)))
            im.alpha_composite(vsp, (int(vx - vsp.width / 2), int(vy - vsp.height / 2)))

            # two flat rings: still here, still nobody moving
            for k, t0 in enumerate((tl["t_impact"], tl["t_pulse"], tl["t_pulse"] + 0.72, tl["t_last"])):
                u = D.seg(t, t0, t0 + 1.05)
                if 0 < u < 1:
                    r = 46 + 118 * u
                    a = int(210 * (1 - u) ** 1.5)
                    rx, ry = self._tx(VIC[0], VIC[1], s)
                    d.ellipse([rx - r * s, ry - r * s * 0.55, rx + r * s, ry + r * s * 0.55],
                              outline=RED + (a,), width=3)

        self._title(im, d, t)
        self._number(im, d, t)
        self._cite(im, d, t)
        self.caps.draw(im, t)
        return im.convert("RGB")

    # ---------------------------------------------------------------- type
    def _title(self, im, d, t):
        u = 1.0   # the title is the poster: it is on screen from frame 0
        f = D.font(F_TITLE, self.tsize)
        dy = (1 - u) * 10
        x = 88
        D.tracked(d, (x, 312 + dy), TITLE[0], f, INK, tracking=-3, anchor="ls")
        w2 = D.tracked(d, (x, 424 + dy), TITLE[1], f, INK, tracking=-3, anchor="ls")
        d.text((x + w2 + 4, 424 + dy), ".", font=f, fill=RED, anchor="ls")

    def _number(self, im, d, t):
        tl = self.tl
        # 85% (ink) → 31% (red); label swaps with it
        if t < tl["t_85"] - 0.05:
            return
        f = D.font(F_TITLE, NUM_SIZE)
        out = D.ease_out(D.seg(t, tl["t_31"], tl["t_31"] + 0.16))
        if out < 1:
            a85 = int(255 * (1 - out) * D.ease_out(D.seg(t, tl["t_85"], tl["t_85"] + 0.18)))
            if a85 > 0:
                self._num(im, "85%", f, INK + (a85,), NUM_Y, 1 - 0.06 * out)
        if out > 0:
            pop = 1.0 + 0.06 * (1 - D.back_out(D.seg(t, tl["t_31"], tl["t_31"] + 0.22)))
            self._num(im, "31%", f, RED + (int(255 * out),), NUM_Y, pop)

        # labels
        lab_c, k = "4 OTHERS PRESENT", out
        a_alone = int(255 * D.ease_out(D.seg(t, tl["t_85"] + 0.10, tl["t_85"] + 0.24))
                      * (1 - D.smooth(D.seg(t, tl["t_four"] - 0.05, tl["t_four"] + 0.12))))
        if a_alone > 0:
            D.tracked(d, (540, LABEL_Y), "ALONE", D.font(F_LABEL, 34), GRAY + (a_alone,), tracking=9)
        a_others = int(255 * D.ease_out(D.seg(t, tl["t_31"], tl["t_31"] + 0.16)))
        if a_others > 0:
            D.tracked(d, (540, LABEL_Y), lab_c, D.font(F_LABEL, 34), GRAY + (a_others,), tracking=9)

    def _num(self, im, s, fnt, fill, cy, scale=1.0):
        """Big number with tight tracking, drawn through a sprite so it can scale."""
        w = int(fnt.getlength(s) + 60)
        h = int(300)
        tile = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        td = ImageDraw.Draw(tile)
        D.tracked(td, (w / 2, h / 2), s, fnt, fill, tracking=-10, anchor="mm")
        if abs(scale - 1.0) > 0.001:
            tile = tile.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
        im.alpha_composite(tile, (int(540 - tile.width / 2), int(cy - tile.height / 2)))

    def _cite(self, im, d, t):
        a = D.ease_out(D.seg(t, self.tl["t_cite"], self.tl["t_cite"] + 0.3))
        if a <= 0:
            return
        D.tracked(d, (540, CITE_Y), "DARLEY & LATAN\u00c9, 1968", D.font(F_LABEL, 25),
                  GRAY + (int(230 * a),), tracking=6)

    def frames(self):
        for i in range(self.nf):
            yield self.frame(i / 30.0).tobytes()
