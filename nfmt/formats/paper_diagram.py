"""F2 — PAPER DIAGRAM (MinutePhysics / MinuteEarth family) for @HiddenSystemsX.

One page, one mechanism, pen and ink. "Why is there a tiny hole in the airplane window?"
Top-view cross-section of the wall: three panes, the bleed hole in the middle one, cabin
pressure pushing out. Everything is revealed like a hand drawing it, then only two things
move (air grains through the hole, the pressure arrows breathing).

Style contract (EXPRESSION_STYLES_REPORT.md F2 + QC gates):
  paper ground >= 35% of the frame · <= 4 colours · sat_hi <= 0.03 · soft <= 0.05
  no glow, no glass panel, no HUD gauge, no dark stage.
"""
import math

from PIL import ImageDraw

from .. import handtype as HT
from .. import ink_line as I
from .. import paper_ground as PG
from .. import snd
from ..captions_paper import PaperCaptions
from ..config import FPS

# ------------------------------------------------------------------ palette (4)
INK = (30, 37, 50)            # pen ink, dark navy-black
INK2 = (92, 101, 116)         # same pen, lighter pressure (labels, hatching)
RED = (176, 60, 48)           # one marker accent
PAPER = PG.PAPER

# ------------------------------------------------------------------ geometry
WALL_T = (104, 372, 976, 474)
WALL_B = (104, 1146, 976, 1248)
PX = {"outer": 352.0, "mid": 532.0, "inner": 722.0}
PHALF = {"outer": 9.0, "mid": 9.0, "inner": 7.0}
PANE_Y = (474.0, 1146.0)
HOLE = (532.0, 786.0, 18.0)
CIRCLE_R = 60.0
ARROW_Y = (706.0, 1014.0)
CAP_BOTTOM = 1530


def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def seg(t, t0, t1):
    if t1 <= t0:
        return 1.0 if t >= t1 else 0.0
    return clamp((t - t0) / (t1 - t0))


def ease_out(x, p=3):
    return 1 - (1 - clamp(x)) ** p


class PaperDiagram:
    key = "paper_diagram"
    out_name = "hs_style1_paper_diagram.mp4"
    style_gate = "paper"
    captions_cls = PaperCaptions
    scenes = [
        {"text": "See that tiny hole in the airplane window?"},
        {"text": "Three panes of glass.", "hold": 0.10},
        {"text": "At cruise, eight pounds per square inch pushes out."},
        {"text": "That's a bleed hole. It feeds the middle gap.", "hold": 0.10},
        {"text": "So only the outer pane carries the load."},
        {"text": "It also keeps the glass from fogging.", "hold": 0.08},
        {"text": "One hole. Three panes. No fog.", "hold": 0.35},
    ]
    pads = {"lead": 0.30, "gap": 0.30, "tail": 0.70}
    dur_range = (15.0, 22.0)
    encode = {"crf": 19, "preset": "medium", "noise": 0.0}

    # ------------------------------------------------------------------ timeline
    def _cue(self, i, frag, after=0.0):
        a, b = self.windows[i]
        for w in self.words:
            if a - 0.08 <= w["s"] <= b + 0.45 and w["w"].lower().strip(".,?!") == frag.lower():
                return w["s"] + after
        return a + after

    def timeline(self, words, windows, total):
        self.words, self.windows, self.total = words, windows, total
        a = [w[0] for w in windows]
        b = [w[1] for w in windows]
        tl = dict(
            total=total, a=a, b=b,
            t_open=max(0.02, a[0] - 0.26),
            t_dots=a[0] + 0.30,
            t_circle=self._cue(0, "hole", 0.02),
            t_panes=self._cue(1, "three", -0.05),
            t_arrows=self._cue(2, "eight", -0.40),
            t_psi=self._cue(2, "pound", -0.15),
            t_name=self._cue(3, "bleed", -0.05),
            t_flow=self._cue(3, "feeds", -0.10),
            t_load=self._cue(4, "outer", -0.05),
            t_loadnote=self._cue(4, "load", 0.05),
            t_fog=self._cue(5, "fogging", -0.12),
            t_final=self._cue(6, "fog", 0.10),
        )
        tl["t_leader"] = tl["t_name"] - 0.10
        self.tl = tl
        return tl

    # ------------------------------------------------------------------ sfx
    def sfx(self, trk, words, windows, total):
        tl = self.timeline(words, windows, total)
        t0 = tl["t_open"]
        trk.put(snd.pen_scratch(0.30, seed=1), t0 + 0.02, -25, "pen: frames")
        trk.put(snd.paper_tap(), t0 + 0.02, -30, "tap")
        trk.put(snd.pen_scratch(0.24, seed=2), t0 + 0.30, -27, "pen: frames")
        trk.put(snd.pen_scratch(0.26, seed=3), t0 + 0.42, -26, "pen: panes")
        trk.put(snd.pen_scratch(0.18, seed=4), tl["t_circle"] - 0.02, -23, "pen: circle")
        trk.put(snd.paper_tap(), tl["t_circle"] + 0.14, -32, "tap 2")
        for i in range(3):
            trk.put(snd.pen_scratch(0.12, seed=10 + i), tl["t_panes"] + 0.05 + 0.16 * i, -30,
                    "pen: label")
        trk.put(snd.whoosh_down(0.55, seed=6), tl["t_arrows"] - 0.05, -27, "pressure in")
        trk.put(snd.pen_scratch(0.30, seed=7), tl["t_arrows"] + 0.05, -27, "pen: arrows")
        trk.put(snd.pen_scratch(0.16, seed=8), tl["t_psi"], -27, "pen: 8 psi")
        trk.put(snd.pen_scratch(0.22, seed=9), tl["t_leader"], -25, "pen: leader")
        trk.put(snd.pen_scratch(0.20, seed=12), tl["t_name"] + 0.10, -25, "pen: name")
        for i in range(5):
            trk.put(snd.tick(1500 + 240 * i, 0.03, seed=30 + i), tl["t_flow"] + 0.16 + 0.22 * i,
                    -31, "bleed")
        trk.put(snd.pen_scratch(0.34, seed=13), tl["t_load"] - 0.02, -23, "pen: overstroke")
        trk.put(snd.thump(74, 0.42), tl["t_load"] + 0.02, -34, "load")
        trk.put(snd.pen_scratch(0.14, seed=14), tl["t_loadnote"], -28, "pen: note")
        trk.put(snd.puff(0.45), tl["t_fog"] + 0.06, -31, "fog puff")
        trk.put(snd.pen_scratch(0.16, seed=15), tl["t_fog"] + 0.10, -28, "pen: fog")
        trk.put(snd.pen_scratch(0.13, seed=16), tl["t_fog"] + 0.34, -27, "pen: slash")
        trk.put(snd.pen_scratch(0.20, seed=17), tl["t_final"] - 0.03, -25, "pen: final circle")
        trk.put(snd.tick(2600, 0.03, seed=40), tl["t_final"] + 0.20, -30, "final")

    # ------------------------------------------------------------------ renderer
    def renderer(self, words, windows, total, caps):
        self.timeline(words, windows, total)
        return Renderer(self, caps)


# ---------------------------------------------------------------------- grains
class Grain:
    """Air grains. Three static sets breathe in place; the lane set squeezes through."""

    def __init__(self, seed=5):
        import numpy as np
        rng = np.random.default_rng(seed)
        self.cabin = [(rng.uniform(730, 958), rng.uniform(492, 1128), rng.uniform(2.2, 4.2),
                       rng.uniform(0, 6.28), rng.uniform(0.5, 1.1)) for _ in range(19)]
        self.out = [(rng.uniform(118, 330), rng.uniform(492, 1128), rng.uniform(1.8, 3.0),
                     rng.uniform(0, 6.28), rng.uniform(0.3, 0.8)) for _ in range(8)]
        self.gap2 = [(rng.uniform(556, 704), rng.uniform(492, 1128), rng.uniform(2.0, 3.4),
                      rng.uniform(0, 6.28), rng.uniform(0.4, 0.9)) for _ in range(5)]
        self.gap1 = [(rng.uniform(376, 508), rng.uniform(492, 1128), rng.uniform(2.0, 3.4),
                      rng.uniform(0, 6.28), rng.uniform(0.4, 0.9)) for _ in range(4)]
        self.lane = [(rng.uniform(-30, 30), rng.uniform(0.0, 1.0), rng.uniform(0, 6.28))
                     for _ in range(7)]


class Renderer:
    def __init__(self, fmt, caps):
        self.f, self.caps, self.tl = fmt, caps, fmt.tl
        self.nf = int(round(fmt.total * FPS))
        self.bg = PG.paper()
        self.grain = Grain()
        self._build()

    # ---------------------------------------------------------------- assets
    def _build(self):
        # frame / wall: hatched stock, drawn as an outline plus one pass of hatching
        self.slab = []
        for box, sd in ((WALL_T, 100), (WALL_B, 200)):
            outer = I.Stroke(I.cut_rect_pts(box, amp=5.0, bow=2.5), width=5.4, seed=sd, jitter=1.7,
                             closed=True, taper_in=0.02, taper_out=0.02)
            self.slab.append([outer] + I.hatch_rect(box, 48, 27, 2.5, seed=sd + 1, inset=6))
        # panes (two edges each; the middle one is split by the hole)
        y0, y1 = PANE_Y
        hx, hy, hr = HOLE
        self.plate = {}
        for name, x in PX.items():
            h = PHALF[name]
            self.plate[name] = [I.Stroke([(x - h, y0), (x - h, y1)], width=5.6, seed=int(x), jitter=1.2),
                                I.Stroke([(x + h, y0), (x + h, y1)], width=5.6, seed=int(x) + 7, jitter=1.2)]
        hm = PHALF["mid"]
        self.plate["mid"] = [
            I.Stroke([(PX["mid"] - hm, y0), (PX["mid"] - hm, hy - hr - 5)], width=5.6, seed=531, jitter=1.1),
            I.Stroke([(PX["mid"] + hm, y0), (PX["mid"] + hm, hy - hr - 5)], width=5.6, seed=537, jitter=1.1),
            I.Stroke([(PX["mid"] - hm, hy + hr + 5), (PX["mid"] - hm, y1)], width=5.6, seed=532, jitter=1.1),
            I.Stroke([(PX["mid"] + hm, hy + hr + 5), (PX["mid"] + hm, y1)], width=5.6, seed=538, jitter=1.1),
        ]
        self.hole_ring = I.circle((hx, hy), hr, start=-95, sweep=372, wobble=1.3, seed=61, width=5.2)
        # marker circles around the hole (the hook, then the closing beat)
        self.ring1 = I.circle((hx, hy), CIRCLE_R, start=-104, sweep=380, wobble=3.4, squash=0.94,
                              seed=62, width=8.0)
        self.ring2 = I.circle((hx, hy), CIRCLE_R + 10, start=46, sweep=352, wobble=4.6, squash=0.96,
                              seed=63, width=5.4)
        # leader from the name down to the hole
        self.leader = I.Stroke(I.bez((646, 232), (668, 520), (584, 748), 32), width=5.2, seed=70,
                               jitter=1.1, taper_out=0.26)
        self.leader_head = I.arrow((612, 690), (578, 742), head=24, spread=18, seed=71, width=5.2)[1:]
        # pressure arrows
        self.arrows = [I.arrow((952, y), (762, y), head=32, spread=27, seed=80 + i, width=6.2,
                               curve=-5.0 if i == 0 else 5.0)
                       for i, y in enumerate(ARROW_Y)]
        # the pane that carries the load, gone over a second time in heavier ink
        self.over = [I.Stroke([(PX["outer"] - 9, y0 + 6), (PX["outer"] - 9, y1 - 6)], width=10.4, seed=91,
                              jitter=1.8, taper_in=0.04, taper_out=0.04, pressure=0.2),
                     I.Stroke([(PX["outer"] + 9, y0 + 6), (PX["outer"] + 9, y1 - 6)], width=10.4, seed=92,
                              jitter=1.8, taper_in=0.04, taper_out=0.04, pressure=0.2)]
        # fog: a puff that never forms, crossed out (marginal doodle, like a notebook)
        self.fog = [I.cloud_pts((878, 1362), 1.12, seed=95, width=4.6)]
        self.fog_slash = I.Stroke([(800, 1310), (962, 1420)], width=6.4, seed=97, jitter=0.9,
                                  taper_in=0.05, taper_out=0.12, pressure=0.22)

        # type
        self.lb_out = HT.Tracked("OUTSIDE", size=27, color=INK, tracking=10)
        self.lb_cab = HT.Tracked("CABIN", size=27, color=INK, tracking=10)
        self.n_out = HT.Note("35,000 ft", size=74, color=INK, seed=1)
        self.n_cab = HT.Note("8,000 ft", size=74, color=INK, seed=2)
        self.lb_hole = HT.Note("bleed hole", size=90, color=RED, seed=3, rot=2.6)
        self.n_psi = HT.Note("8 psi", size=94, color=INK, seed=4)
        self.lb_panes = {k: HT.Tracked(v, size=32, color=INK2, tracking=9)
                         for k, v in (("outer", "OUTER"), ("mid", "MIDDLE"), ("inner", "INNER"))}
        self.n_load = HT.Note("carries it all", size=56, color=RED, seed=6)
        self.load_under = I.Stroke([(282, 1332), (424, 1328)], width=5.2, seed=99, jitter=1.0,
                                   taper_in=0.05, taper_out=0.22)

    # ---------------------------------------------------------------- grains
    def _draw_grains(self, im, t):
        tl = self.tl
        d = ImageDraw.Draw(im, "RGBA")
        u = seg(t, tl["t_dots"], tl["t_dots"] + 0.32)
        if u <= 0:
            return
        a0 = 215 * u
        for (x, y, r, ph, sp) in self.grain.out:
            xx = x + math.sin(t * 0.55 + ph) * 3.0 * sp
            yy = y + math.cos(t * 0.42 + ph) * 2.2 * sp
            d.ellipse([xx - r, yy - r, xx + r, yy + r], fill=INK + (int(a0 * 0.5),))
        for (x, y, r, ph, sp) in self.grain.cabin:
            xx = x + math.sin(t * 0.8 + ph) * 4.2 * sp
            yy = y + math.cos(t * 0.62 + ph) * 3.2 * sp
            d.ellipse([xx - r, yy - r, xx + r, yy + r], fill=INK + (int(a0),))
        for (x, y, r, ph, sp) in self.grain.gap2:
            xx = x + math.sin(t * 0.7 + ph) * 3.0 * sp
            yy = y + math.cos(t * 0.5 + ph) * 2.6 * sp
            d.ellipse([xx - r, yy - r, xx + r, yy + r], fill=INK + (int(a0 * 0.8),))
        u1 = seg(t, tl["t_flow"] + 0.5, tl["t_flow"] + 1.7)
        for (x, y, r, ph, sp) in self.grain.gap1:
            xx = x + math.sin(t * 0.7 + ph) * 3.0 * sp
            yy = y + math.cos(t * 0.5 + ph) * 2.6 * sp
            d.ellipse([xx - r, yy - r, xx + r, yy + r], fill=INK + (int(a0 * 0.85 * u1),))
        # bleed stream: middle gap -> through the hole -> outer gap
        tf = tl["t_flow"]
        if tf > 0 and t >= tf - 0.18:
            hx, hy, _ = HOLE
            for (dy, off, ph) in self.grain.lane:
                p = ((t - tf) / 2.1 + off) % 1.0
                x = 700 - 320 * p
                squeeze = 1.0 if (x > hx + 30 or x < hx - 30) else 0.15
                y = hy + dy * squeeze + math.sin(t * 3.0 + ph) * 1.4 * squeeze
                fade = min(1.0, min(p / 0.10, (1 - p) / 0.18))
                a = int(220 * clamp(fade) * seg(t, tf - 0.18, tf + 0.28))
                if a > 3:
                    r = 3.2
                    d.ellipse([x - r, y - r, x + r, y + r], fill=INK + (a,))

    # ---------------------------------------------------------------- frame
    def frame(self, t):
        tl = self.tl
        im = self.bg.copy()
        t0 = tl["t_open"]

        # 1. the section, drawn the way it was drawn on the page
        for grp, delay, dur in ((self.slab[1], 0.00, 0.34), (self.slab[0], 0.30, 0.34),
                                (self.plate["outer"], 0.18, 0.28),
                                (self.plate["mid"], 0.28, 0.32),
                                (self.plate["inner"], 0.38, 0.28)):
            self._group(im, grp, t, t0 + delay, dur, INK, stagger=0.55)
        self.hole_ring.draw(im, INK, seg(t, t0 + 0.58, t0 + 0.76))

        # 2. air
        self._draw_grains(im, t)

        # 3. pressure arrows
        u_arr = seg(t, tl["t_arrows"], tl["t_arrows"] + 0.55)
        for grp in self.arrows:
            for i, s in enumerate(grp):
                s.draw(im, INK, clamp(u_arr * 1.35 - i * 0.18))

        # 4. marker circle on the hole (hook), and the closing pass
        self.ring1.draw(im, RED, ease_out(seg(t, tl["t_circle"], tl["t_circle"] + 0.40)))
        self.ring2.draw(im, RED, seg(t, tl["t_final"], tl["t_final"] + 0.34))

        # 5. the load
        u_load = seg(t, tl["t_load"], tl["t_load"] + 0.50)
        for s in self.over:
            s.draw(im, INK, u_load)
        self.load_under.draw(im, RED, seg(t, tl["t_load"], tl["t_load"] + 0.30))
        self.n_load.draw(im, (352, 1398), seg(t, tl["t_loadnote"], tl["t_loadnote"] + 0.55), anchor="mm")

        # 6. the name
        u_lead = seg(t, tl["t_leader"], tl["t_leader"] + 0.32)
        self.leader.draw(im, INK, u_lead)
        for s in self.leader_head:
            s.draw(im, INK, clamp(u_lead * 1.6 - 0.6))
        self.lb_hole.draw(im, (620, 196), seg(t, tl["t_name"], tl["t_name"] + 0.52), anchor="mm")

        # 7. fog
        u_fog = seg(t, tl["t_fog"], tl["t_fog"] + 0.42)
        for i, s in enumerate(self.fog):
            s.draw(im, INK, clamp(u_fog * 1.4 - i * 0.4))
        self.fog_slash.draw(im, RED, seg(t, tl["t_fog"] + 0.38, tl["t_fog"] + 0.60))

        # 8. labels
        u_side = seg(t, t0 + 0.64, t0 + 0.98)
        self.lb_out.draw(im, (232, 262), u_side, anchor="ms")
        self.n_out.draw(im, (232, 346), u_side, anchor="mm")
        self.lb_cab.draw(im, (858, 262), u_side, anchor="ms")
        self.n_cab.draw(im, (858, 346), u_side, anchor="mm")
        self.n_psi.draw(im, (862, 906), seg(t, tl["t_psi"], tl["t_psi"] + 0.45), anchor="mm")
        u_pl = seg(t, tl["t_panes"], tl["t_panes"] + 0.55)
        for i, k in enumerate(("outer", "mid", "inner")):
            self.lb_panes[k].draw(im, (PX[k], 1306), clamp(u_pl * 1.6 - i * 0.28), anchor="ms")

        # 9. captions
        self.caps.draw(im, t, bottom=CAP_BOTTOM)
        return im.convert("RGB")

    def _group(self, im, strokes, t, t0, dur, color, stagger=0.5):
        n = max(1, len(strokes))
        prog = seg(t, t0, t0 + dur)
        if prog <= 0:
            return
        for i, s in enumerate(strokes):
            off = stagger * (i / max(1, n - 1))
            s.draw(im, color, clamp(prog * (1 + stagger) - off))

    def frames(self):
        for i in range(self.nf):
            yield self.frame(i / FPS).tobytes()
