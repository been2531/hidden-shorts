"""Style 6 — 파스텔 플랫 벡터 (Kurzgesagt 계열).

"How big would Earth be if it were a neutron star?" — 19 s, six beats, one idea.

Look contract (see nfmt/vector.py): light cyan sky over a deep indigo arc, chunky pastel
solids with a single crescent terminator, pill labels, 1–3 word captions. No glow, no blur,
no HUD linework. The dark "space field" is not a filter — it is the same indigo arc that
rises out of the bottom of the frame as the planet collapses, so the palette change is the
story beat rather than a scene cut.
"""
import math

import numpy as np
from PIL import Image, ImageDraw

from .. import draw as D
from .. import snd
from .. import vector as V
from ..captions_vec import VecCaptions

PILL_DEEP = (27, 10, 102)
from ..config import FPS, H, W

CX = 540
EARTH_CY, EARTH_R = 855, 392
DOT = (CX, 872)
DOT_R = 30
BAR_CY, BAR_HW, BAR_HH = 812, 452, 52
PITCH_W, PITCH_H = 292, 190
PITCH_Y = 962
SPOON_L = 520
SPOON_LEFT = 540 - SPOON_L * 0.205
SPOON_CY = 1104
BOWL = (SPOON_LEFT + SPOON_L * 0.23, SPOON_CY - SPOON_L * 0.21 + SPOON_L * 0.42 * 0.56)

def _inout(x):
    """Smooth ease-in-out on a 0..1 progress (draw.py ships ease_in/ease_out only)."""
    x = D.clamp(x)
    return x * x * (3 - 2 * x)

BAND_R = 2600
BAND_Y0, BAND_Y1 = 4520.0, 3928.0


def _inout(x):
    """Smooth ease-in-out on a 0..1 progress (draw.py ships ease_in/ease_out only)."""
    x = D.clamp(x)
    return x * x * (3 - 2 * x)


@D.lru_cache(maxsize=2)
def _piston():
    """Hydraulic ram: a long rod leaving the top of the frame and a chunky plate with a
    darker lip on the contact edge (pointing down)."""
    w, h, rod = 720, 182, 760
    ss = 2
    im = Image.new("RGBA", (w * ss, (h + rod) * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([(w / 2 - 78) * ss, 0, (w / 2 + 78) * ss, (rod + 60) * ss],
                        radius=64 * ss, fill=(230, 188, 148, 255))
    d.rounded_rectangle([0, rod * ss, w * ss - 1, (rod + h) * ss - 1], radius=54 * ss,
                        fill=(252, 209, 166, 255))
    d.rounded_rectangle([0, (rod + h * 0.74) * ss, w * ss - 1, (rod + h) * ss - 1], radius=32 * ss,
                        fill=(226, 170, 124, 255))
    return im.resize((w, h + rod), Image.LANCZOS)


@D.lru_cache(maxsize=2)
def _base():
    """The fixed bed the globe is pressed onto: a wide plate, no rod."""
    w, h = 900, 150
    ss = 2
    im = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], radius=48 * ss, fill=(252, 209, 166, 255))
    d.rounded_rectangle([0, 0, w * ss - 1, (h * 0.26) * ss], radius=28 * ss, fill=(226, 170, 124, 255))
    return im.resize((w, h), Image.LANCZOS)


class Kurzgesagt:
    key = "kurzgesagt"
    out_name = "hs_style6_kurzgesagt.mp4"
    dur_range = (15.0, 22.0)
    style_gate = "vec"
    # A/B'd against Andrew on the first six episodes: the soft narration read fits the pastel
    # picture best. One flag switches it back: --voice en-US-AndrewMultilingualNeural
    voice = "en-US-BrianMultilingualNeural"
    rate = "+0%"
    captions_cls = VecCaptions
    pads = {"lead": 0.30, "gap": 0.34, "tail": 0.90}
    encode = {"crf": 18, "preset": "medium", "noise": 0.7}

    scenes = [
        {"text": "This is Earth. 12,742 kilometers wide."},
        {"text": "Squeeze it to neutron-star density."},
        {"text": "Every proton swallows an electron."},
        {"text": "The whole planet fits in 300 meters."},
        {"text": "Three football pitches, end to end."},
        {"text": "One teaspoon weighs a billion tonnes."},
    ]

    # ------------------------------------------------------------------ timeline
    def _cue(self, frag, after=0.0):
        key = "".join(c for c in frag.lower() if c.isalnum())
        for w in self.words:
            if "".join(c for c in w["w"].lower() if c.isalnum()).startswith(key[:8]):
                return w["s"] + after
        return after

    def timeline(self, words, windows, total):
        self.words, self.windows, self.total = words, windows, total
        (a0, _b0), (a1, _b1), (a2, _b2), (a3, _b3), (a4, _b4), (a5, _b5) = windows[:6]
        tl = dict(
            a=[a0, a1, a2, a3, a4, a5], total=total,
            t_pill0=a0 + 0.42,                    # "Earth"
            t_num=max(a0 + 1.5, self._cue("12,742", -0.10)),
            t_sq=a1 + 0.04,                       # slabs start closing on "Squeeze"
            t_close=a1 + 0.50,                    # slabs touch (earth squashed)
            t_imp=max(a1 + 0.95, self._cue("density", -0.46)),   # implosion completes on "density"
            t_a=[a2 + 0.36 + i * 0.62 for i in range(3)],
            t_pill300=a3 + 0.22,
            t_bar=a4 + 0.10,
            t_pitch=[a4 + 0.36 + i * 0.27 for i in range(3)],
            t_pitch_lab=a4 + 1.22,
            t_spoon=a5 + 0.04,
            t_pillT=max(a5 + 1.02, self._cue("billion", -0.06)),
        )
        tl["t_band"] = (tl["t_imp"] - 0.05, tl["t_imp"] + 0.92)
        tl["t_exit"] = tl["t_spoon"] + 0.50
        self.tl = tl
        return tl

    # ------------------------------------------------------------------ sfx
    def sfx(self, trk, words, windows, total):
        tl = self.timeline(words, windows, total)
        trk.bed(snd.drone(total, 51), gain_db=-35, label="room tone")
        for i, t in enumerate((tl["t_pill300"], tl["t_bar"] + 0.5)):
            pass
        trk.put(snd.click(880, 0.06), tl["t_pill0"], -23, "pill0")
        trk.put(snd.tick(2100, 0.05, seed=3), tl["t_num"], -24, "12,742")
        trk.put(snd.whoosh_down(0.55, seed=6), tl["t_sq"], -25, "press in")
        trk.put(snd.thump(74, 0.42, click=0.22, seed=12), tl["t_close"], -20, "slabs touch")
        trk.put(snd.whoosh_down(0.62, seed=9), tl["t_imp"] - 0.30, -19, "collapse")
        trk.put(snd.thump(44, 0.85, click=0.40, seed=15), tl["t_imp"], -12, "implode")
        trk.put(snd.whoosh_up(0.95, seed=21), tl["t_band"][0] + 0.05, -25, "band rises")
        for i, t in enumerate(tl["t_a"]):
            trk.put(snd.tick(2400 - i * 180, 0.06, seed=30 + i), t + 0.52, -21, f"absorb{i}")
            trk.put(snd.pulse(0.22, 50 + i * 4), t + 0.52, -26, f"pulse{i}")
        trk.put(snd.click(760, 0.07), tl["t_pill300"], -22, "300 m")
        trk.put(snd.whoosh_up(0.42, seed=33), tl["t_bar"], -27, "unroll")
        for i, t in enumerate(tl["t_pitch"]):
            trk.put(snd.click(600 + i * 90, 0.07), t, -21, f"pitch{i}")
        trk.put(snd.tick(1500, 0.06, seed=41), tl["t_pitch_lab"], -27, "3x105")
        trk.put(snd.whoosh_down(0.5, seed=44), tl["t_spoon"], -26, "spoon in")
        trk.put(snd.thump(58, 0.5, click=0.18, seed=47), tl["t_spoon"] + 0.34, -22, "spoon lands")
        trk.put(snd.tinkle(1.0, 9, seed=51), tl["t_spoon"] + 0.36, -29, "spoon tinkle")
        trk.put(snd.bell(556, 1.7), tl["t_pillT"], -23, "billion")
        trk.put(snd.pulse(0.3, 46), tl["t_total_close"] if "t_total_close" in tl else total - 1.15, -27, "end beat")
        for i in range(4):
            trk.put(snd.tick(3200 + i * 260, 0.04, seed=60 + i), tl["t_band"][1] + 0.6 + i * 1.1, -33, f"amb{i}")

    def renderer(self, words, windows, total, caps):
        self.timeline(words, windows, total)
        return Renderer(self, caps)


class Renderer:
    def __init__(self, fmt, caps):
        self.f, self.caps, self.tl = fmt, caps, fmt.tl
        self.nf = int(round(fmt.total * FPS))
        self.sky = Image.fromarray(np.clip(V.sky(H, W), 0, 255).astype(np.uint8), "RGB")
        self.sky2 = Image.fromarray(np.clip(V.sky(H, W, V.SKY2_TOP, V.SKY2_BOT), 0, 255)
                                    .astype(np.uint8), "RGB")
        self.band = Image.fromarray(np.clip(V.band_fill(H, W), 0, 255).astype(np.uint8), "RGB")
        self.rim = Image.new("RGB", (W, H), V.BAND_RIM)
        self.stars = V.starfield(56, seed=11)
        self._crest_cache = {}
        self._bandy = None

    # ---------------------------------------------------------------- camera
    def cam(self, t):
        tl = self.tl
        s = 1.0 + 0.040 * D.smooth(D.seg(t, 0, 5.0))
        # w2: lean in on the crushed planet, w3: pull back out
        z = D.smooth(D.seg(t, tl["a"][2] - 0.1, tl["a"][2] + 0.9))
        z *= 1 - D.smooth(D.seg(t, tl["a"][3] - 0.15, tl["a"][3] + 0.85))
        s *= 1.0 + 0.16 * z
        return s, DOT

    def P(self, x, y, s=None):
        s = self.cam(0)[0] if s is None else s
        return x, y

    def _place(self, im, sp, cx, cy, s, alpha=1.0, sx=1.0, sy=1.0):
        if sp is None:
            return
        if abs(sx - 1) > 0.001 or abs(sy - 1) > 0.001:
            sp = sp.resize((max(1, int(sp.width * sx)), max(1, int(sp.height * sy))), Image.LANCZOS)
        if alpha < 0.999:
            sp = sp.copy()
            sp.putalpha(sp.getchannel("A").point(lambda v: int(v * alpha)))
        im.alpha_composite(sp, (int(round(cx - sp.width / 2)), int(round(cy - sp.height / 2))))

    # ---------------------------------------------------------------- ground
    def _band_y(self, t):
        u = D.smooth(D.seg(t, self.tl["t_band"][0], self.tl["t_band"][1]))
        return D.lerp(BAND_Y0, BAND_Y1, u)

    def _background(self, t):
        cy = self._band_y(t)
        u = D.smooth(D.seg(t, self.tl["t_band"][0], self.tl["t_band"][1]))
        base = self.sky if u <= 0.001 else (self.sky2 if u >= 0.999 else Image.blend(self.sky, self.sky2, u))
        # distant bodies: flat, dim, and BEHIND the indigo arc (they are the field, not props)
        if u > 0.01:
            base = base.convert("RGBA")
            for (bx, by, br, col, dk, al) in ((96, 372, 205, (214, 206, 253), (204, 194, 250), 0.40),
                                             (1006, 1104, 124, (215, 207, 253), (205, 195, 250), 0.34)):
                sp = V.sphere(max(6, int(br)), col, dk, None, 0.30, hi=False)
                sp = sp.copy()
                sp.putalpha(sp.getchannel("A").point(lambda v: int(v * u * al)))
                base.alpha_composite(sp, (int(bx - sp.width / 2), int(by - sp.height / 2)))
        if cy >= BAND_Y0 - 1:
            return base.convert("RGBA"), None
        key = round(cy / 4)
        if key not in self._crest_cache:
            crest = V.band_crest(W, cy, BAND_R)
            ys = np.arange(H, dtype=np.float32)[:, None]
            m = (ys >= crest[None, :])
            mask = Image.fromarray((m * 255).astype(np.uint8), "L")
            rimm = Image.fromarray((m & (ys < crest[None, :] + 8) * 255).astype(np.uint8), "L")
            self._crest_cache[key] = (crest, mask, rimm)
        crest, mask, rimm = self._crest_cache[key]
        im = Image.composite(self.band, base, mask)
        im = Image.composite(self.rim, im, rimm)
        return im.convert("RGBA"), crest

    # ---------------------------------------------------------------- earth state
    def _earth(self, t):
        tl = self.tl
        if t < tl["t_sq"]:
            return 1.0, 1.0, 1.0
        close = D.ease_out(D.seg(t, tl["t_sq"], tl["t_close"]))
        sy = 1.0 - 0.095 * close
        sx = 1.0 + 0.055 * close
        imp = D.ease_in(D.seg(t, tl["t_close"], tl["t_imp"]), 2.4)
        k = (1 - imp) ** 1.0
        scale = max(0.075, (1 - 0.02 * close) * (1 - imp) + 0.06 * imp)
        if t >= tl["t_imp"]:
            scale = 0.055 + 0.020 * D.smooth(D.seg(t, tl["t_imp"], tl["t_imp"] + 0.5))
        return scale, sx * k + (1 - k), sy * k + (1 - k)

    # ---------------------------------------------------------------- bar state
    def _bar(self, t):
        """Returns (hw, hh, cx, cy) of the violet body that stands for the crushed planet:
        a dot from the implosion, widened into a 300 m capsule for the pitch comparison, then
        squeezed back into a dot and dropped into the spoon."""
        tl = self.tl
        if t < tl["t_imp"] - 0.02:
            return None
        u = D.ease_out(D.seg(t, tl["t_bar"], tl["t_bar"] + 0.55), 3)
        v = _inout(D.seg(t, tl["t_spoon"], tl["t_spoon"] + 0.62))
        hw = D.lerp(DOT_R, BAR_HW, u)
        hh = D.lerp(DOT_R, BAR_HH, u)
        cx, cy = DOT
        # small settle after the implosion
        g = 1 - D.back_out(min(1.0, D.seg(t, tl["t_imp"], tl["t_imp"] + 0.28)))
        hw *= 1 + 0.35 * max(0.0, g)
        hh *= 1 + 0.35 * max(0.0, g)
        if v > 0:
            hw = D.lerp(hw, DOT_R, v)
            hh = D.lerp(hh, DOT_R, v)
            cx = D.lerp(cx, BOWL[0], v)
            cy = D.lerp(cy, BOWL[1], v)
        return hw, hh, cx, cy

    # ---------------------------------------------------------------- frame
    def frame(self, t):
        tl = self.tl
        s, (fx, fy) = self.cam(t)

        bg, crest = self._background(t)
        im = bg

        def T(x, y):
            return fx + (x - fx) * s, fy + (y - fy) * s

        # ---------------- stars (they appear only where the indigo has passed)
        if crest is not None:
            lay = V.star_layer(W, H, self.stars, crest, alpha=0.55)
            im.alpha_composite(lay)

        # ---------------- earth
        if t < tl["t_imp"] + 0.62:
            sc, sx, sy = self._earth(t)
            bob = 6.0 * math.sin(2 * math.pi * t / 3.4) * (1 - D.seg(t, tl["t_imp"] - 0.3, tl["t_imp"]))
            ex, ey = T(CX, EARTH_CY + bob)
            r = EARTH_R * sc * s
            if r > 2:
                sp = V.earth(max(6, int(round(r))))
                a = 1.0
                if t > tl["t_imp"]:
                    a = max(0.0, 1 - D.seg(t, tl["t_imp"], tl["t_imp"] + 0.28))
                self._place(im, sp, ex, ey, s, alpha=a, sx=sx, sy=sy)

        # ---------------- proton / electron pairs (behind the planet: it swallows them)
        self._atoms(im, t, T, s)

        # ---------------- the crushed planet / capsule
        bar = self._bar(t)
        if bar is not None:
            hw, hh, cx, cy = bar
            bx, by = T(cx, cy)
            puls = 0.0
            for i, ta in enumerate(tl["t_a"]):
                puls = max(puls, 0.06 * (1 - D.smooth(D.seg(t, ta + 0.52, ta + 1.05))))
            hw *= s * (1 + puls)
            hh *= s * (1 + puls)
            self._capsule(im, bx, by, hw, hh)

        # ---------------- press: drawn last of the planet group so the jaws really bite
        if tl["t_sq"] - 0.12 <= t <= tl["t_imp"] + 0.55:
            self._slabs(im, t, T, s)

        # ---------------- pitches
        self._pitches(im, t, T, s)

        # ---------------- spoon
        self._spoon(im, t, T, s)

        # ---------------- type
        self._labels(im, t, s)
        self.caps.draw(im, t)
        return im.convert("RGB")

    # ---------------------------------------------------------------- pieces
    def _slabs(self, im, t, T, s):
        """A hydraulic ram presses the globe down onto a fixed bed."""
        tl = self.tl
        close = _inout(D.seg(t, tl["t_sq"], tl["t_close"]))
        out = _inout(D.seg(t, tl["t_imp"] + 0.10, tl["t_imp"] + 0.52))
        crush = D.ease_in(D.seg(t, tl["t_close"], tl["t_imp"]), 2.0)
        y_top = D.lerp(-260, 512, close) + 330 * crush - 620 * out      # plate underside
        y_bot = D.lerp(2160, 1198, close) - 330 * crush + 620 * out     # bed upper side
        a = 1.0 if t < tl["t_imp"] + 0.30 else max(0.0, 1 - D.seg(t, tl["t_imp"] + 0.30, tl["t_imp"] + 0.52))
        pis, bed = _piston(), _base()
        self._place(im, pis, CX, y_top - pis.height / 2, s, alpha=a)
        self._place(im, bed, CX, y_bot + bed.height / 2, s, alpha=a)

    def _capsule(self, im, cx, cy, hw, hh):
        hw, hh = max(3, hw), max(3, hh)
        w, h = int(hw * 2), int(hh * 2)
        ss = 2
        tile = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
        d = ImageDraw.Draw(tile)
        r = min(hw, hh) * ss
        d.rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], radius=r, fill=V.VIOLET_DARK + (255,))
        # base tone shifted up-left -> flat crescent of shade along the bottom-right
        off = min(hh * 0.34, 16) * ss
        d2 = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
        ImageDraw.Draw(d2).rounded_rectangle([-off * 0.45, -off, w * ss - 1 - off * 0.45, h * ss - 1 - off],
                                             radius=r, fill=V.VIOLET + (255,))
        m = Image.new("L", (w * ss, h * ss), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], radius=r, fill=255)
        d2.putalpha(Image.composite(d2.getchannel("A"), Image.new("L", d2.size, 0), m))
        tile = Image.alpha_composite(tile, d2)
        # one small flat highlight on the lit cap (separate layer: ImageDraw does not blend alpha)
        hr = min(hw, hh) * 0.40
        if hw > 2.2 * hh:
            hr = 0.0
        hl = Image.new("RGBA", tile.size, (0, 0, 0, 0))
        if hr > 0.5:
            ImageDraw.Draw(hl).ellipse([hw * ss - hr * 1.5 * ss, hh * ss - hr * 1.75 * ss,
                                        hw * ss - hr * 0.5 * ss, hh * ss - hr * 1.05 * ss],
                                       fill=V.VIOLET_PALE + (110,))
            tile = Image.alpha_composite(tile, hl)
        tile = tile.resize((w, h), Image.LANCZOS)
        im.alpha_composite(tile, (int(round(cx - w / 2)), int(round(cy - h / 2))))

    def _atoms(self, im, t, T, s):
        tl = self.tl
        starts = [(168, 604), (912, 706), (286, 1244)]
        for i, (ta) in enumerate(tl["t_a"]):
            if t < ta:
                continue
            u = D.seg(t, ta, ta + 0.52)
            if u >= 1:
                continue
            u = _inout(u)
            sx0, sy0 = starts[i]
            dx, dy = DOT[0] - sx0, DOT[1] - sy0
            # a shallow arc into the dot
            px = sx0 + dx * u
            py = sy0 + dy * u - math.sin(math.pi * u) * 46 * (1 if i != 1 else -1)
            a = 1 - D.smooth(D.seg(t, ta + 0.40, ta + 0.52))
            shrink = 1 - 0.45 * D.seg(t, ta + 0.38, ta + 0.52)
            rp = int(34 * s * shrink)
            re = int(14 * s * shrink)
            ang = 2.4 + 5.0 * u
            ex = px + math.cos(ang) * 58 * s
            ey = py + math.sin(ang) * 44 * s
            if re >= 2:
                self._place(im, V.atom(re, "minus"), ex, ey, s, alpha=a * 0.95)
            if rp >= 3:
                self._place(im, V.atom(rp, "plus"), px, py, s, alpha=a)

    def _pitches(self, im, t, T, s):
        tl = self.tl
        out = _inout(D.seg(t, tl["t_spoon"] - 0.04, tl["t_spoon"] + 0.30))
        for i, tp in enumerate(tl["t_pitch"]):
            u = D.back_out(D.seg(t, tp, tp + 0.34), 1.4)
            if u <= 0.001:
                continue
            a = min(1.0, u * 1.4) * (1 - out)
            if a <= 0.01:
                continue
            x = CX + (i - 1) * (PITCH_W + 12)
            y = PITCH_Y + PITCH_H / 2 + (1 - min(1.0, u)) * 54 + out * 220
            px, py = T(x, y)
            sp = V.pitch(int(PITCH_W * s), int(PITCH_H * s))
            self._place(im, sp, px, py, s, alpha=a, sx=1.0, sy=max(0.4, min(1.0, u)))

    def _spoon(self, im, t, T, s):
        tl = self.tl
        u = D.ease_out(D.seg(t, tl["t_spoon"], tl["t_spoon"] + 0.52), 3)
        if u <= 0.001:
            return
        y = SPOON_CY + (1 - u) * 300
        sp = V.teaspoon(int(SPOON_L * s), pile=False)
        px, py = T(SPOON_LEFT + SPOON_L / 2, y)
        self._place(im, sp, px, py, s)
        # the crushed planet, now sitting in the bowl, plus a few flat grains
        v = _inout(D.seg(t, tl["t_spoon"] + 0.30, tl["t_spoon"] + 0.86))
        bx, by = T(BOWL[0], BOWL[1])
        if v > 0:
            r = max(4, int(D.lerp(12, 34, v) * s))
            self._place(im, V.sphere(r, V.VIOLET, V.VIOLET_DARK, V.VIOLET_PALE), bx, by - 6 * s, s)
            rng = np.random.default_rng(5)
            for k in range(3):
                g = D.ease_out(D.seg(t, tl["t_spoon"] + 0.42 + 0.06 * k, tl["t_spoon"] + 0.70 + 0.06 * k))
                if g <= 0:
                    continue
                ang = -2.2 + 3.6 * (k / 2)
                rad = 34 + rng.uniform(-3, 5)
                gx = BOWL[0] + math.cos(ang) * rad
                gy = BOWL[1] - 4 + math.sin(ang) * rad * 0.55
                pgx, pgy = T(gx, gy)
                rr = int((4 + 2 * (k % 3)) * s * g)
                if rr >= 2:
                    self._place(im, V.sphere(rr, V.VIOLET if k % 2 else V.VIOLET_PALE,
                                             V.VIOLET_DARK, None, hi=False), pgx, pgy, s)

    # ---------------------------------------------------------------- type
    def _labels(self, im, t, s):
        tl = self.tl
        # EARTH pill
        u = D.back_out(D.seg(t, 0.0, 0.42), 1.6)
        if 0 < u:
            if t < tl["t_sq"] + 0.18:
                sp = V.pill("Earth", 62, bg=PILL_DEEP)
                yy = 322 - (1 - min(1.0, u)) * 24
                self._place(im, sp, CX, yy, s)
        # 12,742 km (fades before the paddles close over it)
        a = (D.ease_out(D.seg(t, tl["t_num"], tl["t_num"] + 0.26))
             * (1 - D.smooth(D.seg(t, tl["t_sq"] - 0.05, tl["t_sq"] + 0.25))))
        if a > 0.01:
            self._place(im, V.tracked_label("DIAMETER", 40, V.CORAL, 8, int(240 * a)), CX, 1300, s)
        # 300 M (w3) then above the capsule (w4)
        a3 = D.back_out(D.seg(t, tl["t_pill300"], tl["t_pill300"] + 0.32), 1.5)
        if a3 > 0:
            yy = D.lerp(740, 640, D.smooth(D.seg(t, tl["t_bar"], tl["t_bar"] + 0.45)))
            outs = _inout(D.seg(t, tl["t_spoon"], tl["t_spoon"] + 0.34))
            if outs < 1:
                self._place(im, V.pill("300 M", 60, bg=PILL_DEEP), CX, yy - outs * 60, min(1.0, a3) * s,
                            alpha=min(1.0, a3) * (1 - outs))
        # 3 x 105 m
        a4 = D.ease_out(D.seg(t, tl["t_pitch_lab"], tl["t_pitch_lab"] + 0.30))
        outs = _inout(D.seg(t, tl["t_spoon"], tl["t_spoon"] + 0.34))
        if a4 > 0.01 and outs < 1:
            self._place(im, V.tracked_label("3 \u00d7 105 M", 38, V.INK, 7, int(215 * a4 * (1 - outs))),
                        CX, 1240, s)
        # 1 teaspoon (the number itself is carried by the caption, so the pill labels the object)
        a5 = D.back_out(D.seg(t, tl["t_spoon"] + 0.26, tl["t_spoon"] + 0.60), 1.6)
        if a5 > 0:
            self._place(im, V.pill("1 teaspoon", 56, bg=PILL_DEEP), CX, 902, s, alpha=min(1.0, a5))

    def frames(self):
        for i in range(self.nf):
            yield self.frame(i / FPS).tobytes()
