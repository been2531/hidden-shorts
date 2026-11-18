"""Style 5 — NAME THAT INFRASTRUCTURE / Practical Engineering quiz family.

"WHY DO BRIDGES HAVE METAL TEETH?" — one real photograph of a finger-joint expansion joint,
three choices, a three-second countdown ring, an answer stamp, two lines of principle.

Beats: hook (question + annotated photo) -> 3 choices -> countdown -> answer stamp ->
principle -> the gap closes. No presenter, no footage, no glow.
"""
import sys

from PIL import Image, ImageDraw

from . import page as P
from .captions_quiz import QuizCaptions
from .config import (BAR_H, BAR_Y0, EX_SIZE, F_B, F_M, F_SB, H, INK, INK2, L1_BASE, L2_BASE, M,
                     PAGE, PH, PHOTO, PW, PX, PY, Q_BASE1, Q_LEAD, Q_SIZE, RED, RIGHT,
                     ROW_GAP, ROW_H, ROW_Y0, W, WHITE)
from .photo import PhotoPanel

from nfmt import snd  # noqa: E402

PHOTO_SRC = PHOTO

OPTIONS = ["Speed bumps", "Expansion joints", "Rain drains"]
ANSWER = 1
LETTERS = "ABC"
OPT_TX = 128          # text left edge for an option row


class Quiz:
    key = "quiz_pe"
    captions_cls = QuizCaptions
    scenes = [
        {"text": "You've driven over these steel teeth a thousand times."},
        {"text": "So what are they actually for?"},
        {"text": "Have a guess.", "hold": 0.85},
        {"text": "Expansion joints."},
        {"text": "A hundred metres of steel deck grows about a centimetre for every ten degrees Celsius."},
        {"text": "So the deck is cut into pieces, and these fingers slide across the gap."},
        {"text": "Take the gap away, and the concrete has to take that force. It cracks.", "hold": 0.30},
    ]
    pads = {"lead": 0.25, "gap": 0.38, "tail": 0.55}
    dur_range = (19.0, 26.5)
    encode = {"crf": 18, "preset": "medium", "noise": 0.6}
    out_name = "hs_style5_quiz.mp4"
    style_gate = None
    voice = "en-US-AndrewMultilingualNeural"
    rate = "+3%"     # slower read: the quiz asks the viewer to pick before the answer lands

    # ------------------------------------------------------------------ timeline
    def _cue(self, i, frag, after=0.0):
        a, b = self.windows[i]
        for w in self.words:
            if a - 0.08 <= w["s"] <= b + 0.60 and w["w"].lower().strip(".,?!") == frag.lower():
                return w["s"] + after
        return a + after

    def timeline(self, words, windows, total):
        self.words, self.windows, self.total = words, windows, total
        a = [w[0] for w in windows]
        c = self._cue
        tl = dict(
            total=total, a=a, b=[w[1] for w in windows],
            t_kick=-0.40,      # the card is fully set on frame 0 — the first frame is the hook
            t_q1=-0.40,
            t_q2=-0.40,
            t_teeth=c(0, "teeth", -0.12),
            t_opt=c(1, "what", -0.10),
            t_ans=c(3, "expansion", -0.06),
            t_arrow=c(4, "deck", -0.06),
            t_l1=c(4, "centimetre", -0.14),
            t_l2=c(5, "fingers", -0.10),
            t_close=c(6, "take", 0.10),
            t_x=c(6, "cracks", -0.22),
        )
        tl["t_cd"] = tl["t_opt"] + 0.46
        tl["t_stamp"] = tl["t_ans"] + 0.12
        tl["t_push0"] = c(4, "hundred", -0.50)
        tl["t_push1"] = tl["t_l2"] + 0.60
        self.tl = tl
        return tl

    # ------------------------------------------------------------------ sfx
    def sfx(self, trk, words, windows, total):
        tl = self.timeline(words, windows, total)
        trk.put(snd.tick(2100, 0.04, seed=41), 0.02, -34, "card set")
        trk.put(snd.tick(2450, 0.05, seed=44), tl["t_teeth"] + 0.06, -30, "teeth mark")
        for i in range(3):
            trk.put(snd.tick(1180 + 120 * i, 0.045, seed=50 + i), tl["t_opt"] + 0.10 + 0.13 * i, -31,
                    f"option {LETTERS[i]}")
        span = max(1.2, tl["t_ans"] - tl["t_cd"])
        for k in range(3):
            trk.put(snd.tick(1150 + 260 * k, 0.05, seed=60 + k), tl["t_cd"] + span * k / 3.0, -28,
                    f"count {3 - k}")
        trk.put(snd.slam(0.7), tl["t_ans"] + 0.02, -27, "answer stamp")
        trk.put(snd.bell(784, 1.1), tl["t_stamp"] + 0.02, -31, "answer chime")
        trk.put(snd.ping(1568, 0.5), tl["t_stamp"] + 0.06, -33, "chime 2")
        trk.put(snd.whoosh_up(0.26, seed=8), tl["t_arrow"], -38, "arrow in")
        trk.put(snd.whoosh_up(0.22, seed=9), tl["t_l1"] - 0.02, -38, "line 1")
        trk.put(snd.whoosh_up(0.22, seed=10), tl["t_l2"] - 0.02, -38, "line 2")
        trk.put(snd.thump(52, 0.55), tl["t_close"] + 0.04, -33, "gap closes")
        trk.put(snd.crack(0.4, seed=12), tl["t_x"] + 0.04, -30, "cracks")

    # ------------------------------------------------------------------ renderer
    def renderer(self, words, windows, total, caps):
        self.timeline(words, windows, total)
        return Renderer(self, caps)


class Renderer:
    def __init__(self, fmt, caps):
        self.f, self.caps, self.tl = fmt, caps, fmt.tl
        self.nf = int(round(fmt.total * 30))
        self.bg = Image.new("RGB", (W, H), PAGE)
        self.photo = PhotoPanel(PHOTO_SRC)
        self._pz = None
        self._pimg = None
        self.kick = P.tracked("NAME THAT INFRASTRUCTURE", 21, INK2, 4.0)
        self.q = [P.Line([("Why do bridges have", INK)], Q_SIZE),
                  P.Line([("metal teeth?", INK)], Q_SIZE)]
        self.opt = [P.Line([(t, INK)], 44, F_SB) for t in OPTIONS]
        self.exp = [
            P.Line([("Steel grows with heat: ", INK), ("12 mm", RED), (" per 100 m, every 10 °C.", INK)],
                   EX_SIZE, F_M),
            P.Line([("The fingers slide over each other, so the deck can move.", INK)], EX_SIZE, F_M),
        ]
        self.stamp = self._stamp()

    # ---------------------------------------------------------------- sprites
    def _stamp(self):
        w, h, ss = 250, 72, 3
        im = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rectangle([3 * ss, 3 * ss, (w - 3) * ss, (h - 3) * ss], outline=RED + (255,), width=5 * ss)
        f = P.font(F_B, 30 * ss)
        txt = "CORRECT"
        tw = sum(f.getlength(c) for c in txt) + 3.0 * ss * (len(txt) - 1)
        x = (w * ss - tw) / 2
        for c in txt:
            d.text((x, h * ss * 0.71), c, font=f, fill=RED + (255,), anchor="ls")
            x += f.getlength(c) + 3.0 * ss
        return im.resize((w, h), Image.LANCZOS).rotate(-7, resample=Image.BICUBIC, expand=True)

    # ---------------------------------------------------------------- photo layer
    def _pframe(self, z):
        key = round(z, 3)
        if key != self._pz:
            self._pz, self._pimg = key, self.photo.frame(z)
        return self._pimg

    def _panel(self, t):
        tl = self.tl
        z = 1.0 + 0.06 * P.ease_in_out(P.seg(t, tl["t_push0"], tl["t_push1"]))
        img = self._pframe(z)
        lay = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
        mp = lambda x, y: self.photo.map_pt(x, y, z)[:2]

        # hook: a marker ring round the teeth
        u = P.ease_out(P.seg(t, tl["t_teeth"], tl["t_teeth"] + 0.5))
        if u > 0:
            cx, cy = mp(432, 252)
            P.ellipse_arc(lay, cx, cy, 176 * z, 132 * z, -104, -104 + 386 * u, RED, width=6)

        # the gap: a dimension mark across one slot between two fingers, later squeezed shut
        ua = P.ease_out(P.seg(t, tl["t_arrow"], tl["t_arrow"] + 0.34))
        if ua > 0:
            shrink = 1.0 - 0.60 * P.ease_in_out(P.seg(t, tl["t_close"], tl["t_close"] + 0.55))
            gx, y0, y1 = 356.0, 154.0, 248.0
            mid = (y0 + y1) / 2
            half = (y1 - y0) / 2 * ua * shrink
            a = mp(gx, mid - half)
            b = mp(gx, mid + half)
            if abs(b[1] - a[1]) > 3:
                P.line_aa(lay, [a, b], RED, width=7)
                P.triangle_aa(lay, [(a[0], a[1] - 4), (a[0] - 15, a[1] + 19), (a[0] + 15, a[1] + 19)], RED)
                P.triangle_aa(lay, [(b[0], b[1] + 4), (b[0] - 15, b[1] - 19), (b[0] + 15, b[1] - 19)], RED)

        # no gap: crossed out
        ux = P.seg(t, tl["t_x"], tl["t_x"] + 0.30)
        if ux > 0:
            cx, cy = mp(356, 200)
            for dx, dy, uu in ((-26, -26, ux), (26, -26, P.clamp(ux * 2 - 1))):
                if uu > 0:
                    P.line_aa(lay, [(cx - dx, cy - dy), (cx + dx * uu, cy + dy * uu)], RED, width=7)

        out = img.convert("RGB")
        out.paste(lay.convert("RGB"), (0, 0), lay)
        return out

    # ---------------------------------------------------------------- countdown badge
    def _badge(self, im, t):
        tl = self.tl
        if t < tl["t_opt"] - 0.04 or t > tl["t_ans"] + 0.22:
            return
        cx, cy = PX + 880, PY + 74
        pop = P.ease_out(P.seg(t, tl["t_opt"], tl["t_opt"] + 0.16), 2)
        r = 52 * (0.86 + 0.14 * pop)
        span = max(0.8, tl["t_ans"] - tl["t_cd"])
        el = P.clamp((t - tl["t_cd"]) / span)
        gone = 1.0 - P.seg(t, tl["t_ans"], tl["t_ans"] + 0.18)
        if gone <= 0.01:
            return
        a = int(255 * pop * gone)
        P.circle_disc(im, cx, cy, r, WHITE, alpha=255)
        if el > 0.02:
            P.arc(im, cx, cy, r - 7, 0, max(10.0, 360 * el), RED, width=7)
            n = max(1, 3 - int(el * 3))
        else:
            P.arc(im, cx, cy, r - 7, 0, 360.0, (206, 201, 191), width=4)
            n = 3
        P.arc(im, cx, cy, r, 0, 360.0, INK, width=2)
        d = ImageDraw.Draw(im, "RGBA")
        d.text((cx, cy + 1), str(n), font=P.font(F_B, int(36 * (0.86 + 0.14 * pop))),
               fill=INK + (a,), anchor="mm")

    # ---------------------------------------------------------------- rows / answer bar
    def _row(self, im, i, top, text_prog=1.0, badge_prog=1.0, alpha=1.0, bar=0.0, strike=0.0,
             hair=True):
        d = ImageDraw.Draw(im, "RGBA")
        a = alpha
        bx, by, bs = M, int(top + 9), 46
        if hair and bar < 0.5:
            P.hline(im, M, RIGHT, int(top + ROW_H + 6), INK, width=1, alpha=int(60 * a))
        fillu = min(1.0, bar * 2.4)          # the ink lands before the words turn white
        white = P.clamp((bar - 0.42) / 0.34)
        if bar > 0:
            d.rectangle([M, top, RIGHT, top + BAR_H], fill=INK + (int(255 * fillu * a),))
        if badge_prog > 0:
            bcol = P.lerp_color(INK, RED, min(1.0, bar * 1.6))
            ba = int(255 * badge_prog * a)
            d.rectangle([bx, by, bx + bs, by + bs], fill=bcol + (ba,))
            d.text((bx + bs / 2 + 1, by + bs / 2 + 1), LETTERS[i], font=P.font(F_B, 25),
                   fill=WHITE + (ba,), anchor="mm")
        if text_prog > 0:
            if white < 0.995:
                self.opt[i].paste(im, OPT_TX - 6, top + 45, prog=text_prog, soft=18,
                                  alpha=a * (1 - white))
            if white > 0.005:
                d.text((OPT_TX, top + 45), OPTIONS[i], font=P.font(F_SB, 44),
                       fill=WHITE + (int(255 * white * a),), anchor="ls")
        if strike > 0:
            d.rectangle([OPT_TX, top + 28, OPT_TX + (self.opt[i].w - 12) * strike, top + 31],
                        fill=INK + (int(170 * a),))
        if bar > 0.55:
            k = (bar - 0.55) / 0.45
            P.line_aa(im, [(RIGHT - 6, top + 24), (RIGHT - 20, top + 38), (RIGHT - 48, top + 8)],
                      WHITE, width=6, alpha=int(255 * k * a))

    def _rows(self, im, t):
        tl = self.tl
        ans = tl["t_ans"]
        first = P.ease_out(P.seg(t, tl["t_opt"], tl["t_opt"] + 0.20))
        if first > 0:
            P.hline(im, M, RIGHT, ROW_Y0 - 14, INK, width=2,
                    alpha=int(200 * first * (1 - P.seg(t, ans, ans + 0.26))))
        for i in range(3):
            top = ROW_Y0 + i * ROW_GAP
            appear = tl["t_opt"] + 0.10 + 0.13 * i
            if t < appear - 0.05:
                continue
            tp = P.ease_out(P.seg(t, appear, appear + 0.20))
            bp = P.ease_out(P.seg(t, appear - 0.04, appear + 0.14))
            if i == ANSWER:
                if t < ans:
                    self._row(im, i, top, tp, bp)
                else:
                    u = P.ease_in_out(P.seg(t, ans, ans + 0.26))
                    self._row(im, i, top + (ROW_Y0 - top) * u, 1.0, 1.0, bar=u, hair=False)
            else:
                drop = P.seg(t, ans + 0.22, ans + 0.54)
                if drop >= 0.995:
                    continue
                strike = P.seg(t, ans + 0.10, ans + 0.26)
                self._row(im, i, top, 1.0, 1.0, alpha=1.0 - 0.9 * drop, strike=strike)

    # ---------------------------------------------------------------- frame
    def frame(self, t):
        tl = self.tl
        im = self.bg.copy()
        im.paste(self._panel(t), (PX, PY))
        d = ImageDraw.Draw(im, "RGBA")
        d.rectangle([PX - 2, PY - 2, PX + PW + 1, PY + PH + 1], outline=INK + (255,), width=2)

        self._badge(im, t)

        # the answer stamp, slammed onto the empty asphalt in the lower right of the photo
        u = P.seg(t, tl["t_stamp"], tl["t_stamp"] + 0.13)
        if u > 0:
            s = 1.5 - 0.5 * P.back_out(u) if u < 1 else 1.0
            w = max(1, int(self.stamp.width * s))
            h = max(1, int(self.stamp.height * s))
            st = self.stamp.resize((w, h), Image.LANCZOS)
            st.putalpha(st.getchannel("A").point(lambda v: int(v * min(1.0, u * 1.6))))
            im.paste(st.convert("RGB"), (int(PX + 796 - w / 2), int(PY + 430 - h / 2)), st)

        # masthead
        self.kick.paste(im, M - 6, 222, prog=P.ease_out(P.seg(t, tl["t_kick"], tl["t_kick"] + 0.22)))
        P.hline(im, M, RIGHT, 248, INK, width=2, alpha=int(230 * P.seg(t, tl["t_kick"], tl["t_kick"] + 0.3)))

        # question
        self.q[0].paste(im, M - 6, Q_BASE1, prog=P.ease_out(P.seg(t, tl["t_q1"], tl["t_q1"] + 0.30)))
        self.q[1].paste(im, M - 6, Q_BASE1 + Q_LEAD,
                        prog=P.ease_out(P.seg(t, tl["t_q2"], tl["t_q2"] + 0.30)))

        # choices, then the answer
        self._rows(im, t)

        # principle lines
        if t >= tl["t_l1"] - 0.02:
            self.exp[0].paste(im, M - 6, L1_BASE, prog=P.ease_out(P.seg(t, tl["t_l1"], tl["t_l1"] + 0.34)))
            P.hline(im, M, M + 34, L1_BASE - 34, RED, width=2)
        if t >= tl["t_l2"] - 0.02:
            self.exp[1].paste(im, M - 6, L2_BASE, prog=P.ease_out(P.seg(t, tl["t_l2"], tl["t_l2"] + 0.34)))

        self.caps.draw(im, t)
        return im

    def frames(self):
        for i in range(self.nf):
            yield self.frame(i / 30.0).tobytes()
