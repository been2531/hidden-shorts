"""Style 4 — 흰 낙서 스토리 (Ice Cream Sandwich / Domics 계열).

White page, one thick-pen dog, flat 2–3 colour fills, a hard cut and a new pose every beat.
Seven cuts, 18 s: the door shuts → "your dog thinks you died" → the couch is gone →
"dogs don't count hours" → they smell time → five minutes is forever → the door opens.

The acting is the format. Every cut is one readable image (where the dog is, what its face
does), the drawing boils at 10 fps so the line vibrates like cel work, and the only motion
inside a cut is the dog's own (bob, tail, hop) plus what the narration adds (tears, scent,
clock hands, hearts).
"""
import math
import sys

from PIL import Image, ImageDraw

from .. import doodle as DD
from .. import doodleprops as PR
from .. import snd
from ..captions_doodle import DoodleCaptions
from ..config import H, W
from ..handtype import Label
from .. import config

F_HAND = config.F_HAND

INK = DD.INK
ACCENT = DD.ACCENT
GREY = DD.GREY
PALE = DD.PALE
FLOOR = 1400


def _note(text, size=58, seed=0, color=INK, upper=False):
    return Label(text, path=F_HAND, size=size, color=color, seed=seed, rot=2.2, drop=2.0,
                 upper=upper)


class DoodleStory:
    key = "doodle_story"
    out_name = "hs_style4_doodle_story.mp4"
    dur_range = (15.0, 22.0)
    style_gate = "paper"
    captions_cls = DoodleCaptions

    scenes = [
        {"text": "You leave for five minutes."},
        {"text": "Your dog thinks you died."},
        {"text": "He starts the grieving process."},
        {"text": "Five hours later, the couch is gone."},
        {"text": "Dogs don't count hours."},
        {"text": "They smell time. Your scent fades."},
        {"text": "So five minutes feels like forever."},
        {"text": "Then the door opens."},
        {"text": "Best day ever."},
    ]
    pads = {"lead": 0.30, "gap": 0.34, "tail": 0.70}
    encode = {"crf": 18, "preset": "medium", "noise": 0.9}

    # ---------------------------------------------------------------- timeline
    def _cue(self, frag, after=0.0):
        for w in self.words:
            if w["w"].lower().strip(".,?!") == frag.lower():
                return w["s"] + after
        return after

    def timeline(self, words, windows, total):
        self.words, self.windows, self.total = words, windows, total
        n_cut = 8
        cuts = [0.0]
        for i in range(1, n_cut):
            cuts.append(max(cuts[-1] + 0.9, windows[i][0] - 0.02))
        cuts.append(total)
        self.cuts = [(cuts[i], cuts[i + 1], i) for i in range(n_cut)]
        self.tl = {
            "door_click": 0.04,
            "bubble_out": 1.15,
            "howl": self._cue("grieving", -0.30),
            "crack": self._cue("couch", -0.18),
            "x": self._cue("count", 0.04),
            "smell": self._cue("smell", 0.0),
            "fade": self._cue("fades", -0.10),
            "forever": self._cue("feels", -0.10),
            "open": self._cue("opens", -0.05),
            "party": self._cue("best", -0.05),
            "total": total, "cuts": cuts,
        }
        return self.tl

    def cut_at(self, t):
        for t0, t1, i in self.cuts:
            if t < t1 - 1e-6:
                return i, max(0.0, t - t0)
        return 6, max(0.0, t - self.cuts[6][0])

    # ---------------------------------------------------------------- sfx
    def sfx(self, trk, words, windows, total):
        tl = self.timeline(words, windows, total)
        cuts = tl["cuts"]
        trk.put(snd.thump(60, 0.38, click=0.30, seed=3), tl["door_click"], -18, "door-shut")
        trk.put(snd.tick(2100, 0.05, seed=5), tl["door_click"] + 0.10, -26, "click")
        trk.put(snd.riser(0.55, 260, 900), tl["howl"] - 0.10, -27, "howl-up")
        trk.put(snd.bell(520, 1.1), tl["howl"] + 0.42, -26, "howl-bell")
        trk.put(snd.puff(0.40, seed=17), tl["howl"] + 0.80, -28, "breath")
        trk.put(snd.crack(0.34, seed=13), tl["crack"], -20, "tear")
        trk.put(snd.puff(0.34, seed=19), tl["crack"] + 0.22, -25, "fluff")
        trk.put(snd.thump(52, 0.5, click=0.10, seed=61), cuts[3] + 0.10, -20, "couch-beat")
        for i in range(6):
            trk.put(snd.tick(1800 + i * 40, 0.04, seed=70 + i), tl["x"] - 0.62 + i * 0.10, -30,
                    f"tock{i}")
        trk.put(snd.slam(0.55), tl["x"], -17, "x-slam")
        trk.put(snd.pen_scratch(0.30, seed=9), tl["smell"] + 0.10, -25, "sniff")
        trk.put(snd.ping(1180, 0.5, seed=81), tl["fade"] + 0.30, -26, "fade")
        trk.put(snd.pulse(0.26, 58), tl["forever"] + 0.10, -24, "forever-beat")
        trk.put(snd.tick(1400, 0.06, seed=91), cuts[6] + 0.12, -29, "empty")
        trk.put(snd.whoosh_up(0.55), tl["open"], -22, "open")
        trk.put(snd.riser(0.9, 220, 2100), tl["party"] - 0.30, -26, "party-up")
        trk.put(snd.bell(880, 1.2), tl["party"], -20, "yay")
        for i in range(5):
            trk.put(snd.tinkle(0.7, 8, seed=30 + i), tl["party"] + 0.22 + i * 0.17, -28,
                    f"sparkle{i}")
        trk.put(snd.tick(1600, 0.06, seed=111), total - 1.15, -30, "close")

    def renderer(self, words, windows, total, caps):
        self.timeline(words, windows, total)
        return Renderer(self, caps)


class Renderer:
    def __init__(self, fmt, caps):
        self.f, self.caps = fmt, caps
        self.tl = fmt.tl
        self.nf = int(round(fmt.total * 30))
        self.white = Image.new("RGB", (W, H), (255, 255, 255))
        self._sc = {}
        self.boil = 0
        self.floor = self._floor()
        self.notes = {}
        self.cut_fns = [self.cut_a, self.cut_b, self.cut_howl, self.cut_couch, self.cut_clock,
                        self.cut_smell, self.cut_forever, self.cut_party]

    # ---------------------------------------------------------------- helpers
    def _floor(self):
        s = DD.Sketch(W, 40)
        s.line([(40, 22), (400, 18), (760, 24), (1040, 20)], w=8, seed=5, taper=(0.10, 0.10))
        return s.finish()

    def _scaled(self, sp, key, scale):
        k = (key, round(scale, 3))
        out = self._sc.get(k)
        if out is None:
            out = sp.resize((max(2, int(sp.width * scale)), max(2, int(sp.height * scale))),
                            Image.LANCZOS)
            self._sc[k] = out
        return out

    def _dog(self, im, pose, expr, x, feet, scale=1.0, tilt=0.0, seed=0, t=0.0,
             wag_hz=1.7, wag_amp=1.0, alpha=255, bob=4.0, rot=0.0):
        wag = round((0.5 + 0.5 * math.sin(2 * math.pi * wag_hz * t)) * 4) / 4 * wag_amp
        key = ("dog", pose, expr, seed, tilt, wag, self.boil, rot)
        sp = self._scaled(DD.dog(pose, expr, seed + self.boil * 13, tilt, wag), key, scale)
        if rot:
            k2 = (key, "rot")
            sp2 = self._sc.get(k2)
            if sp2 is None:
                sp2 = sp.rotate(rot, resample=Image.BICUBIC, expand=True)
                self._sc[k2] = sp2
            sp = sp2
        dy = bob * math.sin(2 * math.pi * 0.9 * t)
        px, py = int(x - sp.width / 2), int(feet - sp.height + dy)
        if alpha < 254:
            sp = sp.copy()
            sp.putalpha(sp.getchannel("A").point(lambda v: v * alpha // 255))
        im.paste(sp, (px, py), sp)
        return sp

    def _put(self, im, sp, x, y, anchor="lt", alpha=255, scale=1.0, key=None, rot=0):
        if scale != 1.0:
            sp = self._scaled(sp, key or id(sp), scale)
        if rot:
            k = (key or id(sp), "rot", round(rot, 1), scale)
            sp2 = self._sc.get(k)
            if sp2 is None:
                sp2 = sp.rotate(rot, resample=Image.BICUBIC, expand=True)
                self._sc[k] = sp2
            sp = sp2
        if alpha < 254:
            sp = sp.copy()
            sp.putalpha(sp.getchannel("A").point(lambda v: v * alpha // 255))
        if anchor == "lt":
            pos = (int(x), int(y))
        elif anchor == "mt":
            pos = (int(x - sp.width / 2), int(y))
        elif anchor == "mm":
            pos = (int(x - sp.width / 2), int(y - sp.height / 2))
        elif anchor == "mb":
            pos = (int(x - sp.width / 2), int(y - sp.height))
        elif anchor == "lm":
            pos = (int(x), int(y - sp.height / 2))
        else:
            pos = (int(x), int(y))
        im.paste(sp, pos, sp)
        return sp

    def _note(self, im, text, x, y, size=58, seed=0, color=INK, u=1.0, alpha=255, anchor="ls"):
        key = (text, size, seed, color)
        lb = self.notes.get(key)
        if lb is None:
            lb = _note(text, size, seed, color)
            self.notes[key] = lb
        lb.draw(im, (x, y), u=u, anchor=anchor, alpha=alpha)

    # ---------------------------------------------------------------- cuts
    def cut_a(self, im, t, lt):
        """The door has just shut; the person is still walking off; the dog watches."""
        tl = self.tl
        self._put(im, self.floor, 540, FLOOR, "mm")
        self._put(im, PR.door(self.boil, 0.0, 340, 900), 250, FLOOR - 900, "mt")

        # goodbye, still hanging in the air
        a = 255 if lt < tl["bubble_out"] else max(0, int(255 * (1 - (lt - tl["bubble_out"]) / 0.5)))
        if a > 0:
            self._put(im, PR.bubble("bye!", 54, self.boil + 2), 352, 470, "lt", alpha=a,
                      rot=-2 if self.boil % 2 else 1)
        self._dog(im, "sit", "calm", 812, FLOOR + 10, scale=1.26, tilt=13, seed=3, t=t,
                  wag_hz=1.9)
        if lt < 0.45:
            self._put(im, PR.arc_marks(2, 46, self.boil + 1), 430, 980, "mm",
                      alpha=int(200 * (1 - lt / 0.45)))

    def cut_b(self, im, t, lt):
        """Close on the face: gone forever."""
        head = DD.dog_head("wide", seed=11 + self.boil * 7, size=980, tilt=-3)
        self._put(im, head, 540, 762, "mm")
        for i, (x0, y0, t0) in enumerate(((404, 636, 0.0), (678, 636, 0.42))):
            if lt < t0:
                continue
            u = (lt - t0) % 1.5 / 1.5
            self._put(im, PR.tear(34, self.boil + i), x0 + 5 * math.sin(6 * lt), y0 + 210 * u,
                      "mm", alpha=int(240 * (1 - u) ** 0.7))
        self._note(im, "gone forever?", 250, 330, size=74, seed=4, anchor="ms",
                   u=DD.clamp((lt - 0.45) / 0.4), color=ACCENT)

    def cut_howl(self, im, t, lt):
        """He starts the grieving process: full-body howl at the ceiling."""
        tl = self.tl
        self._put(im, self.floor, 540, FLOOR, "mm")
        self._dog(im, "howl", "howl", 470, FLOOR + 10, scale=1.40, tilt=0, seed=21, t=t,
                  wag_hz=0.0, bob=5.0)
        g = DD.clamp((lt - (tl["howl"] - self.f.cuts[2][0])) / 0.30)
        if g > 0:
            self._put(im, PR.arc_marks(3, 96, self.boil + 5), 706, 902, "mm",
                      alpha=int(185 * g), rot=-16)
        self._note(im, "AWWOOOO", 806, 700, size=76, seed=23,
                   u=DD.clamp((lt - 0.15) / 0.45), anchor="ms")

    def cut_couch(self, im, t, lt):
        """Five hours later: the couch is gone."""
        self._put(im, self.floor, 540, FLOOR, "mm")
        self._put(im, PR.couch(self.boil), 628, 596, "mt")
        for i, (px, py, ps) in enumerate(((840, 1418, 46), (930, 1440, 38), (1010, 1428, 30))):
            self._put(im, PR.puff(ps, self.boil + i), px, py, "mm")
        cl = PR.clock(104, self.boil + 1)
        self._put(im, cl, 196, 402, "mm")
        self._put(im, PR.clock_hand(104, 150, 0.5, 12, self.boil + 2), 196, 402, "mm")
        self._put(im, PR.clock_hand(104, 0, 0.40, 11, self.boil + 3), 196, 402, "mm")
        self._note(im, "5 hrs later", 196, 560, size=54, seed=6, anchor="ms")
        self._dog(im, "sit", "innocent", 316, FLOOR + 12, scale=1.20, tilt=-4, seed=9, t=t,
                  wag_hz=2.2, bob=3.0)
        if lt < 0.32:
            self._put(im, PR.arc_marks(2, 60, self.boil), 700, 800, "mm",
                      alpha=int(200 * (1 - lt / 0.32)))

    def cut_clock(self, im, t, lt):
        """Dogs don't count hours — the clock gets crossed out."""
        tl = self.tl
        self._put(im, self.floor, 540, FLOOR, "mm")
        self._dog(im, "sit", "calm", 256, FLOOR + 10, scale=1.22, tilt=8, seed=5, t=t, wag_hz=1.6)
        cl = PR.clock(196, self.boil + 2)
        cx, cy = 772, 872
        self._put(im, cl, cx, cy, "mm")
        x_at = tl["x"] - self.f.cuts[4][0]          # local to this cut
        spin = max(0.0, min(1.0, (x_at - lt) / max(0.001, x_at)))
        ang_m = (lt * 900 * spin + 40) % 360
        ang_h = (lt * 90 * spin + 150) % 360
        self._put(im, PR.clock_hand(196, ang_m, 0.52, 15, 21 + self.boil), cx, cy, "mm")
        self._put(im, PR.clock_hand(196, ang_h, 0.34, 17, 31 + self.boil), cx, cy, "mm")
        p = DD.clamp((lt - x_at) / 0.26)
        if p > 0:
            big, o = 400, 70
            s = DD.Sketch(big + 2 * o, big + 2 * o)
            for k, (p0, p1) in enumerate(((0, 1), (1, 0))):
                q = DD.clamp(p * 2 - k)
                if q <= 0:
                    continue
                a0 = (o, o) if p0 == 0 else (o + big, o)
                a1 = (o + big, o + big) if p1 == 1 else (o, o + big)
                b = (a0[0] + (a1[0] - a0[0]) * q, a0[1] + (a1[1] - a0[1]) * q)
                s.line([a0, b], w=26, color=ACCENT, seed=41 + k, taper=(0.10, 0.18), jitter=2.2)
            self._put(im, s.finish(), cx, cy, "mm")
        if p >= 1:
            self._note(im, "no clock", cx, cy + 282, size=58, seed=8, anchor="ms",
                       u=DD.clamp((lt - x_at - 0.26) / 0.3), color=ACCENT)

    def cut_smell(self, im, t, lt):
        """They smell time: the scent of you is the clock."""
        tl = self.tl
        self._put(im, self.floor, 540, FLOOR, "mm")
        self._put(im, PR.shoe(self.boil), 92, 1244, "lt", scale=1.22, key=("shoe", self.boil))
        # scent, drifting from the shoe toward the dog, thinning as it goes
        for i in range(5):
            x = 402 + i * 96
            y = 1186 - i * 60
            a = int(235 * (1 - i * 0.19) * DD.clamp((lt - 0.05 - i * 0.09) / 0.35))
            if a <= 0:
                continue
            self._put(im, PR.scent(1, self.boil + i, GREY, 210, 96), x, y, "mb", alpha=a,
                      rot=-16 - i * 4)
        self._dog(im, "sit", "happy", 812, FLOOR + 10, scale=1.22, tilt=14, seed=13, t=t,
                  wag_hz=2.4, wag_amp=0.9)
        self._note(im, "strong", 250, 1186, size=62, seed=11, u=DD.clamp(lt / 0.5))
        fade_at = tl["fade"] - self.f.cuts[5][0]   # local to this cut
        self._note(im, "gone", 866, 742, size=62, seed=12, color=GREY,
                   u=DD.clamp((lt - fade_at) / 0.5))
        self._note(im, "smell = clock", 540, 300, size=66, seed=13,
                   u=DD.clamp((lt - 0.3) / 0.45), anchor="ms")

    def cut_forever(self, im, t, lt):
        """Five minutes feels like forever: the page is empty."""
        self._put(im, self.floor, 540, FLOOR, "mm")
        cl = PR.clock(84, self.boil + 4)
        self._put(im, cl, 540, 322, "mm")
        self._put(im, PR.clock_hand(84, (lt * 24) % 360, 0.50, 11, 51 + self.boil), 540, 322, "mm")
        self._dog(im, "sit", "sad", 540, FLOOR + 2, scale=0.62, tilt=0, seed=7, t=t,
                  wag_hz=0.7, bob=2.0)
        self._note(im, ". . .", 646, 1128, size=96, seed=15, color=(120, 120, 120),
                   u=DD.clamp((lt - 0.35) / 0.9))

    def cut_party(self, im, t, lt):
        """Then the door opens: best day ever."""
        tl = self.tl
        self._put(im, self.floor, 540, FLOOR, "mm")
        # the human, standing in the open doorway (behind the board)
        u = DD.clamp((lt - (tl["open"] - self.f.cuts[7][0])) / 0.45)
        self._put(im, PR.door(self.boil, 0.94, 340, 900), 250, FLOOR - 900, "mt")
        if u > 0:
            self._put(im, PR.legs(0.25, self.boil + 3), 366, FLOOR - 626, "mt", scale=0.82,
                      key=("legsG", self.boil), alpha=int(255 * u))
        # a few strokes of light coming through the opening
        if u > 0.4:
            self._put(im, PR.arc_marks(3, 86, self.boil + 2), 470, FLOOR - 360, "mm",
                      alpha=int(150 * (u - 0.4) / 0.6))
        # the dog, airborne
        hop = abs(math.sin(2 * math.pi * 1.15 * lt))
        self._dog(im, "jump", "happy", 726, FLOOR + 4 - 165 * hop, scale=1.30, tilt=-10,
                  seed=17, t=t, wag_hz=4.0, bob=0.0, rot=-7)
        if hop < 0.55:                     # the doodle shadow of a landing
            self._put(im, PR.arc_marks(2, 54, self.boil + 2), 726, FLOOR - 6, "mm",
                      alpha=int(150 * (1 - hop / 0.55)), rot=90)
        for i in range(5):
            u2 = ((lt * 0.62 + i * 0.2) % 1.0)
            self._put(im, PR.heart(58 if i % 2 else 46, self.boil + i),
                      660 + 190 * math.sin(i * 2.1 + 1.0), 1010 - 640 * u2, "mm",
                      alpha=int(255 * (1 - u2) ** 0.35), rot=-14 * u2)
        for i in range(3):
            u3 = ((lt * 0.8 + i * 0.33) % 1.0)
            self._put(im, PR.spark(48, self.boil + i), 380 + 500 * u3, 780 - 300 * u3, "mm",
                      alpha=int(255 * (1 - u3) ** 0.4), rot=30 * i)
        self._note(im, "!!!!", 930, 520, size=88, seed=19, color=ACCENT,
                   u=DD.clamp((lt - 0.1) / 0.3), anchor="ms")

    # ---------------------------------------------------------------- frame
    def frame(self, t):
        i = int(round(t * 30))
        self.boil = (i // 3) % 3
        ci, lt = self.f.cut_at(t)
        im = self.white.copy()
        self.cut_fns[ci](im, t, lt)
        # hard cut with a 4-frame pop: the drawing lands, it does not fade
        u = DD.ease_out(min(1.0, lt / 0.13))
        if u < 0.999:
            s = 1.0 + 0.030 * (1 - u)
            big = im.resize((int(W * s), int(H * s)), Image.BILINEAR)
            x0 = (big.width - W) // 2
            y0 = int((big.height - H) * 0.42)
            im = big.crop((x0, y0, x0 + W, y0 + H))
        self.caps.draw(im, t)
        return im

    def frames(self):
        for i in range(self.nf):
            yield self.frame(i / 30.0).tobytes()
