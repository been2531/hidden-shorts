"""SPOT INK (new-format style 2 / B-an): one cream sheet, one ink guy, one red accent.

Episode: "Why you always forget why you walked into a room" - the doorway effect, told
as a deadpan first-person joke in eight beats. Every frame is a pen drawing on the same
piece of paper; the only things that move are the guy, his thought bubble and one card.
"""
import math

from PIL import Image

from . import guy, ink, props
from .ink import ease_back, lerp, seg, smooth

W, H = 1080, 1920
FEET = 1400
S = 2.45                       # character scale (concept A is a 250 px chibi at s=1)
HEAD_TOP = FEET - int(250 * 2.45)   # 788: bubbles hang just above this
FPS = 30

SCES = [
    ("You walk into the kitchen with one job.", 0.30, "s1", 0),
    ("Then you step through that doorway...", 0.10, "s2", 0),
    ("...and your brain resets.", 0.45, "s3", 3),
    ("Purpose: deleted.", 0.40, "s4", 1),
    ("It's called the doorway effect.", 0.30, "s5", 4),
    ("Your brain uses doors as filing cabinets.", 0.25, "s6", 3),
    ("It files the whole last room away.", 0.55, "s7", 6),
    ("You'll remember the second you walk back.", 0.55, "s8", 7),
]


class SpotInk:
    name = "spot_ink"

    def __init__(self):
        self.scenes = [dict(text=t, hold=h, key=k, cue=c) for t, h, k, c in SCES]
        self.pads = dict(lead=0.22, gap=0.36, tail=0.75)
        self.encode = dict(crf=18, preset="medium", noise=0.7)
        self._fns = {"s1": self._s1, "s2": self._s2, "s3": self._s3, "s4": self._s4,
                     "s5": self._s5, "s6": self._s6, "s7": self._s7, "s8": self._s8}

    # ------------------------------------------------------------------ static sheets
    def _signature(self, im):
        ink.marker(im, (742, 1852), "hidden systems", size=40, path=ink.F_NOTE,
                   color=ink.INK_MID, seed=4.0, jitter=1.1)
        ink.marker(im, (1012, 1852), "no. 02", size=34, path=ink.F_NOTE, color=ink.INK_MID,
                   seed=5.0, jitter=0.8)

    def base(self, key):
        im = ink.paper()
        self._signature(im)
        if key in ("s2", "s3"):
            props.door(im, 470, 646, 330, 700)
        elif key == "s4":
            props.door(im, 758, 646, 292, 700)
        elif key in ("s6", "s7"):
            props.cabinet(im, 250, 980, 310, 340, open_=0.0)
        elif key == "s8":
            props.door(im, 96, 646, 330, 700)
            props.fridge(im, 812, 830, 200, 452)
        return im

    # ------------------------------------------------------------------ drawing life
    def _bubble(self, im, cx, cy, rx, ry, pop=1.0, tail=None):
        if pop <= 0.02:
            return
        k = 0.82 + 0.22 * pop
        props.bubble(im, cx, cy, rx * k, ry * k, tail or (cx, cy + ry * 1.25), seed=3.0)

    def _kicker(self, im, text, reveal, color=None, y=330, size=62):
        ink.marker(im, (540, y), text, size=size, path=ink.F_MARKER, reveal=reveal,
                   seed=21.0, color=color or ink.INK, track=2)

    def _walk(self, x0, x1, u, dur, phase0=0.0, stride=150.0):
        p = smooth(min(1.0, max(0.0, u / dur)))
        x = lerp(x0, x1, p)
        return x, guy.walk_pose(phase0 + (x - x0) / stride)

    # ---- S1: walks in with one job
    def _s1(self, im, u, ctx):
        x, pose = self._walk(250, 596, u, 3.4)
        guy.draw_guy(im, x, FEET, pose, S)
        ink.marker(im, (540, 322), "ONE JOB.", size=104, reveal=seg(u, 0.12, 1.05),
                   seed=1.0, color=ink.INK)
        a = seg(u, 0.95, 1.2)
        if a > 0:
            cx, cy = x + 24, 618
            self._bubble(im, cx, cy, 148, 100, pop=ease_back(a), tail=(x + 4, HEAD_TOP - 4))
            props.butter(im, cx, cy - 14, 1.30, rot=-0.11)
            ink.marker(im, (cx + 2, cy + 46), "BUTTER", size=34, path=ink.F_MARKER,
                       color=ink.INK, seed=9.0, jitter=1.2)
        if 1.0 < u < 3.4:
            props.motion_lines(im, x - 112, FEET - 150, n=2, length=42, w=3.4,
                               seed=6.0 + 0.3 * math.sin(u * 5), fade=1.0)

    # ---- S2: through the doorway
    def _s2(self, im, u, ctx):
        x, pose = self._walk(268, 796, u, 2.9, phase0=1.1)
        guy.draw_guy(im, x, FEET, pose, S)
        if x < 762:
            self._bubble(im, x + 20, 616, 152, 102, pop=1.0, tail=(x + 2, HEAD_TOP - 2))
            props.butter(im, x + 20, 612, 1.35, rot=-0.11)

    # ---- S3: and the brain resets
    def _s3(self, im, u, ctx):
        x, wpose = self._walk(796, 848, u, 1.1, phase0=0.4)
        blank = guy.face_of("blank")
        m = seg(u, 0.05, 0.32)
        pose = guy.blend(wpose, blank, m)
        pose["head_dx"] = pose.get("head_dx", 0) + 2.0 * math.sin(u * 2.2) * m
        guy.draw_guy(im, x, FEET, pose, S)
        self._kicker(im, "NEW ROOM.", seg(u, 0.05, 0.7), y=318, size=60)
        tw = ctx.cue_t                      # the word "resets" clears the bubble
        if u < tw:
            cx, cy = x + 16, 614
            self._bubble(im, cx, cy, 152, 102, pop=1.0, tail=(x - 2, HEAD_TOP - 4))
            props.butter(im, cx, cy - 4, 1.35, rot=-0.11)
        else:
            p = seg(u, tw, tw + 0.16)
            cx, cy = x + 16, 608
            self._bubble(im, cx, cy, 156, 106, pop=1.15, tail=(x - 2, HEAD_TOP - 4))
            ink.marker(im, (cx, cy + 2), "?", size=int(150 * (0.6 + 0.4 * p)),
                       path=ink.F_MARKER, color=ink.INK, seed=2.0)

    # ---- S4: purpose, deleted
    def _s4(self, im, u, ctx):
        pose = guy.face_of("blank")
        pose["head_dx"] = 1.2 * math.sin(u * 1.7)
        pose["eye"] = 0.96
        guy.draw_guy(im, 456, FEET, pose, S)
        cx, cy = 456, 586
        self._bubble(im, cx, cy, 186, 124, pop=1.0, tail=(452, HEAD_TOP - 4))
        props.butter(im, cx, cy - 4, 1.25, rot=-0.1)
        td = ctx.cue_t
        p = seg(u, td - 0.05, td + 0.28)
        if p > 0.15:
            ink.scribble(im, (cx - 74, cy - 54, cx + 72, cy + 32), color=ink.RED,
                         w=10, seed=3.0 + 0.2 * math.sin(u), passes=3, spread=0.16)
        if p > 0.7:
            ink.marker(im, (cx - 196, cy + 96), "gone.", size=62, path=ink.F_NOTE,
                       color=ink.RED, seed=7.0, jitter=1.0, reveal=seg(p, 0.7, 1.0))

    # ---- S5: the name of the thing
    def _s5(self, im, u, ctx):
        ink.marker(im, (540, 610), "THE", size=60, path=ink.F_MARKER,
                   reveal=seg(u, 0.02, 0.30), seed=11.0, track=8)
        r2 = seg(u, 0.12, 0.62)
        ink.marker(im, (540, 740), "DOORWAY", size=128, path=ink.F_MARKER, reveal=r2, seed=12.0)
        r3 = seg(u, 0.55, 1.00)
        ink.marker(im, (540, 884), "EFFECT.", size=128, path=ink.F_MARKER, reveal=r3, seed=13.0)
        if r2 > 0.9:
            hw = ink.text_w("DOORWAY", 128, ink.F_MARKER) / 2
            ink.underline(im, 540 - hw, 934, 540 + hw, w=11, seed=2.0)
        hop = seg(u, 0.95, 1.75)
        dx = lerp(300, 720, smooth(hop)) if hop > 0 else 300
        dy = -abs(math.sin(hop * 6.2)) * 16 if hop > 0 else 0
        props.door(im, dx - 66, 1150 + dy, 132, 226, threshold=False, seed=9.0)
        if hop > 0:
            props.motion_lines(im, dx - 80, 1272, n=2, length=44, w=3.6, seed=8.0)
            # two little legs, because a doorway that walks away is funnier than a sliding box
            base_y = 1150 + dy + 222
            lg = ink.Piece(dx - 80, base_y - 14, 160, 96)
            for k, (lx, ph) in enumerate(((-26, 0.0), (26, math.pi))):
                sw = 15 * math.sin(hop * 11 + ph)
                lift = max(0.0, math.sin(hop * 11 + ph)) * 10
                p0 = (dx - 80 + lx, base_y - 14)
                p1 = (dx - 80 + lx + sw, base_y + 46 - lift)
                lg.stroke([p0, p1], 9, seed=71 + k, taper=(0.05, 0.2), wob=0.3)
                foot = ink.ellipse_path(p1[0] + 6, p1[1], 13, 6.0, n=14, seed=71 + k)
                lg.solid(foot)
                lg.outline(foot, 3.2, seed=72 + k, wob=0.3)
            lg.paste(im)

    # ---- S6: filing cabinets
    def _s6(self, im, u, ctx):
        pose = guy.face_of("curious")
        pose["gaze"] = -1.0
        pose["head_tilt"] = -4.0
        pose["head_dx"] = -3.0
        guy.draw_guy(im, 786, FEET, pose, S * 0.98)
        tcb = ctx.cue_t
        p = seg(u, tcb - 0.15, tcb + 0.30)
        if p > 0.2:
            ink.marker(im, (405, 1030), "LAST ROOM", size=36, path=ink.F_MARKER,
                       reveal=seg(p, 0.2, 0.75), seed=5.0, color=ink.INK)
        if p > 0.7:
            props.starburst(im, 250, 1006, 32, n=8, seed=6.0, w=3.2)
        # the room card hovers over the drawer, ready to be filed
        pc = seg(u, tcb + 0.15, tcb + 0.6)
        if pc > 0:
            props.room_card(im, 360, 862 - 16 * pc, 152, 102)

    # ---- S7: it files the room away
    def _s7(self, im, u, ctx):
        pose = guy.face_of("blank")
        pose["gaze"] = -1.0
        guy.draw_guy(im, 786, FEET, pose, S * 0.98)
        ink.marker(im, (405, 1030), "LAST ROOM", size=36, path=ink.F_MARKER, seed=5.0,
                   color=ink.INK)
        ta = ctx.cue_t                       # "away"
        slide = seg(u, ta - 0.30, ta + 0.10)
        y = lerp(862, 1064, slide)
        if slide < 0.985:
            props.room_card(im, 360, y, 152, 102)
        if slide >= 0.75:
            p = seg(slide, 0.75, 1.0)
            props.starburst(im, 250, 1010, 30, n=8, seed=7.0, w=3.4)
            ink.marker(im, (600, 900), "clunk.", size=54, path=ink.F_NOTE, color=ink.INK_MID,
                       reveal=p, seed=8.0, jitter=1.2)

    # ---- S8: the walk back
    def _s8(self, im, u, ctx):
        x, wpose = self._walk(742, 306, u, 2.2, phase0=2.0)
        tp = ctx.cue_t
        m = seg(u, tp - 0.55, tp - 0.15)
        win = guy.face_of("smile")
        pose = guy.blend(wpose, win, m * 0.85)
        pose["lean"] = -2.0
        self._flipped_guy(im, x, pose, S)
        self._kicker(im, "OH.", seg(u, 0.05, 0.55), color=ink.RED, y=318, size=72)
        if u < 2.0:
            props.motion_lines(im, x + 130, FEET - 170, n=2, length=46, w=3.4,
                               seed=9.0 + 0.3 * math.sin(u * 5))
        if u > 0.45:
            cx, cy = x + 30, 610
            a = seg(u, 0.45, 0.72)
            self._bubble(im, cx, cy, 152, 102, pop=ease_back(a), tail=(x + 10, HEAD_TOP - 8))
            props.butter(im, cx, cy - 2, 1.4, rot=0.10)
            if u > tp:
                ink.marker(im, (cx + 176, cy - 18), "!", size=124, path=ink.F_MARKER,
                           color=ink.RED, seed=3.0, jitter=1.0)

    def _flipped_guy(self, im, cx, pose, s):
        guy.draw_guy(im, cx, FEET, pose, s, flip=True)

    # ------------------------------------------------------------------ frames
    def renderer(self, words, windows, total, caps):
        return SpotRenderer(self, words, windows, total, caps)


class Ctx:
    def __init__(self, start, cue_t):
        self.start = start
        self.cue_t = cue_t


class SpotRenderer:
    def __init__(self, fmt, words, windows, total, caps):
        self.fmt, self.words, self.total, self.caps = fmt, words, total, caps
        n = len(fmt.scenes)
        self.starts = [windows[i][0] for i in range(n)]
        self.off, o = [], 0
        for sc in fmt.scenes:
            self.off.append(o)
            o += len(sc["text"].split())
        self.bases = [fmt.base(sc["key"]) for sc in fmt.scenes]

    def idx(self, t):
        i = 0
        for k, s in enumerate(self.starts):
            if t >= s:
                i = k
        return i

    def cue(self, i):
        """Local time of the scene's cue word (falls back to a beat offset)."""
        sc = self.fmt.scenes[i]
        g = self.off[i] + sc["cue"]
        if g < len(self.words):
            return max(0.0, self.words[g]["s"] - self.starts[i])
        return 0.6

    def frames(self):
        n = int(round(self.total * FPS))
        for f in range(n):
            t = f / FPS
            i = self.idx(t)
            im = self.bases[i].copy()
            ctx = Ctx(self.starts[i], self.cue(i))
            u = t - self.starts[i]
            self.fmt._fns[self.fmt.scenes[i]["key"]](im, u, ctx)
            self.caps.draw(im, t)
            yield im.tobytes()

    # ------------------------------------------------------------------ sound map
    def sfx(self, trk, words, windows, total):
        import nfmt.spot.snd as sndkit
        fmt = self.fmt
        # footsteps under every walk
        def steps(t0, t1, x0, x1, dur, gain=-27.0):
            def walk_x(u):
                return lerp(x0, x1, smooth(min(1.0, max(0.0, u / dur))))
            n = 0
            u = 0.0
            while u < min(t1 - t0, dur):
                trk.put(sndkit.step(), t0 + u, gain_db=gain + (3 if n % 2 else 0), label="step")
                u += 0.42
                n += 1
        s1, s2, s3, s4, s5, s6, s7, s8 = self.starts
        steps(s1, s2, 250, 596, 3.4)
        steps(s2, s3, 268, 796, 2.9)
        steps(s3, s3 + 1.1, 796, 848, 1.1, gain=-29)
        steps(s8, s8 + 2.2, 742, 306, 2.2)
        # bubble pops
        trk.put(sndkit.pop(), s1 + 0.95, gain_db=-19, label="bubble")
        trk.put(sndkit.pop(), s8 + 0.45, gain_db=-18, label="bubble")
        # reset chime
        trk.put(sndkit.reset(), s3 + self.cue(2), gain_db=-20, label="reset")
        # red scribble in beat 4
        trk.put(sndkit.scratch(), s4 + self.cue(3), gain_db=-19, label="scribble")
        # title card: dry paper swish
        trk.put(sndkit.whoosh_down(0.5), s5 + 0.05, gain_db=-25, label="paper")
        trk.put(sndkit.whoosh_down(0.4), s5 + self.cue(4) - 0.2, gain_db=-27, label="paper")
        # drawer thunk
        trk.put(sndkit.thump(72, 0.5), s7 + self.cue(6) + 0.12, gain_db=-16, label="drawer")
        # last beat: a small bell
        trk.put(sndkit.tinkle(0.9, n=5), s8 + 0.55, gain_db=-30, label="sparkle")
        # paper tick at every cut, very low: keeps the cuts feeling physical
        for t in self.starts[1:]:
            trk.put(sndkit.paper(), t, gain_db=-30, label="cut")
