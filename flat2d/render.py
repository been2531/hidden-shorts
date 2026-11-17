"""Supersampled PIL renderer for the locked "HS Signal" 2D look.

Per frame: blueprint ground (world-locked grid) -> parts by z (gradient
fills, screen-space hatch on cut faces, ONE screen-space line weight) ->
flow particles -> pings; glow items go to a 1x layer that is blurred and
screen-blended. Drawing happens at ``ss`` x and is box-reduced (subpixel
anti-aliasing). A signature scan wipe composites the pre-wipe state below
a cyan scan line. Output: JPEG frames for overlay_qc.compose.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from .scene import Scene, _hex, mix_rgb

ROOT = Path(__file__).resolve().parents[1]
STYLE_PATH = ROOT / "brand" / "hs2d_signature.json"


def load_style(path: Path | None = None) -> dict:
    return json.loads(Path(path or STYLE_PATH).read_text())


def _c(style, name):
    v = style.get(name, name)
    if isinstance(v, list):
        v = v[0]
    return _hex(v) if isinstance(v, str) and v.startswith("#") else _hex(name)


class Renderer:
    def __init__(self, scene: Scene, style: dict, W: int, H: int, ss: int = 3, line_scale: float = 1.0,
                 pings=None, opening_real=None):
        self.sc, self.st, self.W, self.H, self.ss = scene, style, W, H, int(ss)
        self.k = W / 1080.0                       # px per 1080-px
        self.line_scale = line_scale
        self.SW, self.SH = W * self.ss, H * self.ss
        self.pings = pings or []
        self.ground = self._ground()
        g = np.random.default_rng(11).normal(0, style.get("grain", 0), (H, W, 1))
        self.grain = g.astype(np.float32)          # static paper grain (not temporal noise)
        self.real = None
        from . import real_open
        if real_open.ready(opening_real):
            ph = Image.open(ROOT / opening_real["media"]).convert("RGB")
            pw, phh = ph.size
            x0, y0, x1, y1 = [int(round(v)) for v in (opening_real.get("crop") or [0, 0, pw, phh])]
            m = Image.new("L", ph.size, 0)
            ImageDraw.Draw(m).rectangle([x0, y0, x1 - 1, y1 - 1], fill=255)
            if opening_real.get("flip"):
                ph, m = ph.transpose(Image.FLIP_LEFT_RIGHT), m.transpose(Image.FLIP_LEFT_RIGHT)
            self.real = (opening_real, ph, m.filter(ImageFilter.GaussianBlur(2)), pw)

    # -- helpers ---------------------------------------------------------
    def lw(self, px):
        return max(1, int(round(px * self.k * self.line_scale * self.ss)))

    def _ground(self):
        a = np.array(_hex(self.st["ground"]), np.float32)
        b = np.array(_hex(self.st.get("ground_center", self.st["ground"])), np.float32)
        y, x = np.mgrid[0:self.H, 0:self.W].astype(np.float32)
        r = np.sqrt(((x - self.W / 2) / (self.W * 0.55)) ** 2 + ((y - self.H * 0.45) / (self.H * 0.42)) ** 2)
        w = np.clip(1 - r, 0, 1) ** 1.6
        img = a + (b - a) * w[..., None]
        return img  # float32, 1x

    def xf(self, pose):
        cx, cy, z = pose
        s = z * self.W / self.sc.world[0] * self.ss
        return s, cx, cy

    def P(self, pts, T):
        s, cx, cy = T
        return [((x - cx) * s + self.SW / 2, (y - cy) * s + self.SH / 2) for x, y in pts]

    def _grad_paste(self, img, polys, cols, alpha):
        """Fill polygons with a vertical two-tone gradient (top -> bottom)."""
        xs = [p[0] for poly in polys for p in poly]
        ys = [p[1] for poly in polys for p in poly]
        x0, y0 = max(0, int(min(xs)) - 1), max(0, int(min(ys)) - 1)
        x1, y1 = min(self.SW, int(max(xs)) + 2), min(self.SH, int(max(ys)) + 2)
        if x1 <= x0 or y1 <= y0:
            return None
        m = Image.new("L", (x1 - x0, y1 - y0), 0)
        d = ImageDraw.Draw(m)
        for poly in polys:
            if len(poly) >= 3:
                d.polygon([(x - x0, y - y0) for x, y in poly], fill=int(255 * alpha))
        top, bot = np.array(cols[0], np.float32), np.array(cols[1], np.float32)
        u = np.linspace(0, 1, y1 - y0, dtype=np.float32)[:, None, None]
        g = (top + (bot - top) * u).repeat(x1 - x0, 1).clip(0, 255).astype(np.uint8)
        img.paste(Image.fromarray(g, "RGB"), (x0, y0), m)
        return (x0, y0, x1, y1, m)

    def _hatch(self, img, crop, T):
        x0, y0, x1, y1, m = crop
        h = self.st["hatch"]
        sp = h["spacing_px"] * self.k * self.ss
        s, cx, cy = T
        ox, oy = (0 - cx) * s + self.SW / 2, (0 - cy) * s + self.SH / 2   # world origin on screen
        L = Image.new("L", m.size, 0)
        d = ImageDraw.Draw(L)
        w = self.lw(h["px"]) if h["px"] else 1
        c0 = (x0 + y0) - (ox + oy)
        k0 = math.floor(c0 / sp) - 1
        span = (x1 - x0) + (y1 - y0)
        k = k0
        while (k * sp + ox + oy) - (x0 + y0) < span + sp:
            c = k * sp + ox + oy - (x0 + y0)          # x + y = c in crop coords
            d.line([(c, 0), (c - (y1 - y0), y1 - y0)], fill=255, width=w)
            k += 1
        L = ImageChops.multiply(L, m.point(lambda v: 255 if v > 0 else 0))
        L = L.point(lambda v: int(v * h["alpha"]))
        img.paste(Image.new("RGB", m.size, _hex(self.st["line"])), (x0, y0), L)

    # -- one state -------------------------------------------------------
    def draw_state(self, vars_, flow_d, T, t, glow: ImageDraw.ImageDraw, hide=()):
        st = self.st
        img = Image.fromarray(np.zeros((self.SH, self.SW, 3), np.uint8))  # transparent stand-in
        mask_img = Image.new("L", (self.SW, self.SH), 0)
        d = ImageDraw.Draw(img, "RGBA")
        md = ImageDraw.Draw(mask_img)
        lw_out, lw_in = self.lw(st["line_px"]), self.lw(st["inner_line_px"])
        line = _hex(st["line"])
        gk = 1.0 / self.ss
        for it in self.sc.items(vars_, hide=hide):
            sty, op = it["style"], it["opacity"]
            polys = [(self.P(g, T), c) for g, c in it["geo"]]
            closed = [p for p, c in polys if c and len(p) >= 3]
            for p in closed:
                md.polygon(p, fill=255)
            if it["stroke"]:
                sk = it["stroke"]
                col = _c(st, sk.get("color", "line"))
                if it["color"]:
                    col = mix_rgb(_c(st, it["color"][0]), _c(st, it["color"][1]), it["color"][2])
                s = T[0]
                wpx = max(self.lw(1.2), int(round(sk.get("w", 4) * s)))
                for p, c in polys:
                    pts = p + ([p[0]] if c else [])
                    d.line(pts, fill=col + (int(255 * op),), width=wpx, joint="curve")
                    for q in (pts[0], pts[-1]):
                        r = wpx / 2
                        d.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], fill=col + (int(255 * op),))
                    md.line(pts, fill=255, width=wpx)
                    if it["glow"]:
                        gg = it.get("glow_gain", 1.0)
                        glow.line([(x * gk, y * gk) for x, y in pts], fill=col + (min(255, int(200 * op * gg)),),
                                  width=max(2, int(wpx * gk * 1.6 * gg)), joint="curve")
                continue
            if sty == "cut":
                crop = self._grad_paste(img, closed, [_hex(c) for c in st["cut_fill"]], op)
                if crop:
                    self._hatch(img, crop, T)
                edge_w = lw_out
            elif sty == "cavity":
                self._grad_paste(img, closed, [_hex(st["cavity"])] * 2, op)
                edge_w = lw_in
            elif sty == "vessel":
                self._grad_paste(img, closed, [_hex(st["vessel_fill"])] * 2, op)
                edge_w = lw_out
            elif sty == "fluid":
                if it["color"]:
                    base = mix_rgb(_c(st, it["color"][0]), _c(st, it["color"][1]), it["color"][2])
                else:
                    base = _c(st, it["fluid"] or "fuel")
                top = mix_rgb(base, (255, 255, 255), 0.18)
                bot = mix_rgb(base, (0, 0, 0), 0.35)
                self._grad_paste(img, closed, [top, bot], op)
                if it.get("surface") and it.get("level") is not None and closed:
                    self._surface(d, md, glow, closed, it, base, T, t, op)
                if it["glow"]:
                    for p in closed:
                        glow.polygon([(x * gk, y * gk) for x, y in p], fill=base + (int(70 * op),))
                if it.get("head") is not None:
                    (hx, hy), = self.P([it["head"]], T)
                    r = 5.5 * self.k * self.ss
                    core = mix_rgb(base, (255, 255, 255), 0.6)
                    d.ellipse([hx - r, hy - r, hx + r, hy + r], fill=core + (255,))
                    md.ellipse([hx - r, hy - r, hx + r, hy + r], fill=255)
                    R2 = r * 2.6 * gk
                    glow.ellipse([hx * gk - R2, hy * gk - R2, hx * gk + R2, hy * gk + R2], fill=base + (255,))
                continue
            elif sty == "key":
                self._grad_paste(img, closed, [_hex(c) for c in st["key_fill"]], op)
                edge_w = lw_in
            elif sty == "rubber":
                self._grad_paste(img, closed, [_hex(c) for c in st["rubber_fill"]], op)
                edge_w = lw_in
            elif sty == "line":
                edge_w = lw_in
            else:  # metal
                self._grad_paste(img, closed, [_hex(c) for c in st["metal_fill"]], op)
                edge_w = lw_in
            ecol = _hex(st["key"]) if sty == "key" else line
            if sty == "key":
                ecol = mix_rgb(ecol, (255, 255, 255), 0.35)
            for p, c in polys:
                pts = p + ([p[0]] if c else [])
                d.line(pts, fill=ecol + (int(255 * op),), width=edge_w, joint="curve")
                if it["glow"]:
                    gg = it.get("glow_gain", 1.0)     # per-part (asset) bloom strength, formula rules.glow
                    glow.line([(x * gk, y * gk) for x, y in pts], fill=_hex(st["key"]) + (min(255, int(220 * op * gg)),),
                              width=max(2, int(edge_w * gk * 2.2 * gg)), joint="curve")
        # flows
        pr = st["particle_px"] * self.k * self.ss
        for f in self.sc.flows:
            col = _c(st, f.get("color", "fuel"))
            core = mix_rgb(col, (255, 255, 255), 0.5)
            ln = float(f.get("streak", 2.6))
            for pos, tan, a in self.sc.flow_points(f, flow_d.get(f["id"], 0.0), vars_):
                (x, y), = self.P([pos], T)
                size = pr * float(f.get("size", 1.0))
                dx, dy = tan[0] * size * ln / 2, tan[1] * size * ln / 2
                al = int(255 * a)
                d.line([(x - dx, y - dy), (x + dx, y + dy)], fill=core + (al,), width=max(1, int(size)))
                for q in ((x - dx, y - dy), (x + dx, y + dy)):
                    d.ellipse([q[0] - size / 2, q[1] - size / 2, q[0] + size / 2, q[1] + size / 2], fill=core + (al,))
                glow.line([((x - dx) * gk, (y - dy) * gk), ((x + dx) * gk, (y + dy) * gk)], fill=col + (al,),
                          width=max(2, int(size * gk * 2.4)))
        return img, mask_img

    def _surface(self, d, md, glow, closed, it, base, T, t, op):
        """Live liquid surface (HS Signal): two-harmonic wave, a soft lit band
        under it, drifting shine dashes and impact ripples where a stream lands."""
        gk = 1.0 / self.ss
        xs = [x for poly in closed for x, _ in poly]
        x0, x1 = min(xs), max(xs)
        _, ly = self.P([(0, it["level"])], T)[0]
        u = self.k * self.ss
        s_ = T[0]
        def wy(x):
            return ly + (math.sin(x / (16 * u) + t * 6.0) * 1.6 + math.sin(x / (7 * u) - t * 9.5) * 0.7) * u
        seg = np.linspace(x0, x1, 80)
        wav = [(x, wy(x)) for x in seg]
        hi = mix_rgb(base, (255, 255, 255), 0.6)
        band = mix_rgb(base, (255, 255, 255), 0.28)
        lw_in = self.lw(self.st["inner_line_px"])
        # lit band just under the surface (meniscus glow)
        d.polygon(wav + [(x1, ly + 9 * u), (x0, ly + 9 * u)], fill=band + (int(110 * op),))
        d.line(wav, fill=hi + (int(255 * op),), width=lw_in, joint="curve")
        glow.line([(x * gk, y * gk) for x, y in wav], fill=base + (int(230 * op),), width=max(2, int(lw_in * gk * 2)))
        # drifting shine dashes
        span = x1 - x0
        for j in range(5):
            ph = ((t * 0.09 + j * 0.211) % 1.0)
            cx = x0 + span * (0.06 + 0.88 * ph)
            ln = (10 + 6 * (j % 2)) * u
            a = int(200 * op * math.sin(math.pi * ph))
            pts = [(cx - ln, wy(cx - ln) + 3 * u), (cx + ln, wy(cx + ln) + 3 * u)]
            d.line(pts, fill=(255, 250, 230, a), width=max(1, lw_in // 2 + 1))
            glow.line([(x * gk, y * gk) for x, y in pts], fill=hi + (a,), width=max(2, int(lw_in * gk * 1.5)))
        # impact ripples where the stream lands
        imp = it.get("impact")
        if imp and it.get("impact_on", 0) > 0.3:
            (ix, _), = self.P([(imp["x"], 0)], T)
            for j in range(3):
                ph = (t * 1.6 + j / 3.0) % 1.0
                rx, ry = (4 + 26 * ph) * u, (1.2 + 5 * ph) * u
                a = int(220 * op * (1 - ph) * min(1.0, it["impact_on"]))
                cy = wy(ix)
                d.ellipse([ix - rx, cy - ry, ix + rx, cy + ry], outline=hi + (a,), width=max(1, lw_in // 2 + 1))
                glow.ellipse([(ix - rx) * gk, (cy - ry) * gk, (ix + rx) * gk, (cy + ry) * gk], outline=base + (a,),
                             width=max(2, int(lw_in * gk)))

    def draw_pings(self, d, glow, T, t):
        st = self.st
        gk = 1.0 / self.ss
        for pg in self.pings:
            u = (t - pg["t"]) / float(self.st["ping"]["dur_s"])
            if 0 <= u <= 1:
                (x, y), = self.P([pg["at"]], T)
                r = (8 + self.st["ping"]["r_px"] * u) * self.k * self.ss
                col = _c(st, pg.get("color", "key"))
                al = int(255 * (1 - u) ** 1.5)
                d.ellipse([x - r, y - r, x + r, y + r], outline=col + (al,), width=self.lw(self.st["ping"]["px"]))
                glow.ellipse([(x - r) * gk, (y - r) * gk, (x + r) * gk, (y + r) * gk], outline=col + (al,),
                             width=max(2, int(self.lw(self.st["ping"]["px"]) * gk * 2)))

    def _lens_mask(self, lens):
        cx, cy, r = lens[0] * self.SW, lens[1] * self.SH, lens[2] * self.SH
        key = (round(cx), round(cy), round(r))
        cache = self.__dict__.setdefault("_lm", {})
        if key not in cache:
            if len(cache) > 6:
                cache.clear()
            y, x = np.ogrid[0:self.SH, 0:self.SW]
            d = np.sqrt((x - cx) ** 2 + (y - cy) ** 2).astype(np.float32)
            feather = 1.5 * self.ss
            m = np.clip((r - d) / feather + 0.5, 0, 1)
            cache[key] = Image.fromarray((m * 255).astype(np.uint8), "L")
        return cache[key]

    def _lens_ring(self, base, glow, lens):
        cx, cy, r = lens[0] * self.SW, lens[1] * self.SH, lens[2] * self.SH
        al = int(255 * lens[3])
        d = ImageDraw.Draw(base, "RGBA")
        w = self.lw(self.st["inner_line_px"])
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=_hex(self.st["line"]) + (int(al * 0.9),), width=w)
        gk = 1.0 / self.ss
        col = _hex(self.st["scan"]["color"])
        glow.ellipse([(cx - r) * gk, (cy - r) * gk, (cx + r) * gk, (cy + r) * gk], outline=col + (int(al * 0.55),),
                     width=max(2, int(w * gk * 2)))

    def _grid(self, img, T):
        """World-locked blueprint grid. Drawn into ONE coverage mask (crossings
        never double up) and blended once, so the ground stays within the
        background tolerance of the bg-missing gate (sum diff <= 40)."""
        g = self.st["grid"]
        m = Image.new("L", img.size, 0)
        d = ImageDraw.Draw(m)
        s, cx, cy = T
        w = self.lw(g["px"])
        sp = g["spacing"]
        x0w = cx - self.SW / 2 / s; x1w = cx + self.SW / 2 / s
        y0w = cy - self.SH / 2 / s; y1w = cy + self.SH / 2 / s
        px_sp = sp * s / self.ss
        step = sp * (2 if px_sp < 9 * self.k else 1)    # never denser than ~9 px: no moire
        majors = []
        for axis, a0, a1 in (("x", x0w, x1w), ("y", y0w, y1w)):
            k = math.floor(a0 / step)
            while k * step <= a1:
                v = k * step
                major = (round(v / sp) % g["major_every"]) == 0
                al = int(255 * (g["major_alpha"] if major else g["minor_alpha"]))
                if axis == "x":
                    X = (v - cx) * s + self.SW / 2
                    seg = [(X, 0), (X, self.SH)]
                else:
                    Y = (v - cy) * s + self.SH / 2
                    seg = [(0, Y), (self.SW, Y)]
                if major:
                    majors.append((seg, al))
                else:
                    d.line(seg, fill=al, width=w)
                k += 1
        for seg, al in majors:          # majors last: max coverage, no sum
            d.line(seg, fill=al, width=w)
        img.paste(Image.new("RGB", img.size, _hex(g["color"])), (0, 0), m)

    def _real_upscaled(self, ph, mag):
        """Light, principled upscale for a photo shown above native size.
        A bicubic affine at >1.25x magnification smears the photo's edges over
        `mag` px, so the photo is first resampled ONCE with Lanczos to the
        on-screen scale (cap 3x), then given a mild unsharp mask whose radius
        follows the magnification (restores ~the native edge acutance, no
        halos: threshold 2, 60%).  Below 1.25x it is used as is."""
        if mag <= 1.25:
            return ph, 1.0
        k = round(min(3.0, mag) * 4) / 4          # quantised: one resample per episode, not per frame
        cache = getattr(self, "_real_up", None)
        if cache and cache[0] == k:
            return cache[1], k
        up = ph.resize((int(ph.width * k), int(ph.height * k)), Image.LANCZOS)
        up = up.filter(ImageFilter.UnsharpMask(radius=0.6 * k, percent=60, threshold=2))
        self._real_up = (k, up)
        self.real_upscale = {"mag": round(mag, 2), "k": k, "method": "lanczos+unsharp(r=0.6k,60%,t2)"}
        return up, k

    def outline_layer(self, frame, alpha=1.0):
        """Ivory strokes of the housing silhouette parts (+ the hand line) at
        output size, RGBA - drawn over the opening photo before the peel."""
        T = self.xf(frame["pose"])
        img = Image.new("RGBA", (self.SW, self.SH), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        col = _hex(self.st["line"])
        wpx = self.lw(self.st["line_px"])
        v = dict(frame["vars"])
        v["hand"] = 1.0
        op = self.real[0]
        # only parts registered to the photo (traced housing + the hand), never
        # the schematic-only parts that have no counterpart in the photo
        keep = set(op.get("outline_parts") or op.get("edge_fit_key") or ()) | {"hand"}
        for it in self.sc.items(v, hide=tuple(frame.get("hide") or ())):
            if it["id"] not in keep:
                continue
            for g, c in it["geo"]:
                pts = self.P(g, T)
                if len(pts) < 2:
                    continue
                d.line(pts + ([pts[0]] if c else []), fill=col + (int(255 * alpha),), width=wpx, joint="curve")
        return img.reduce(self.ss)

    def _real_layer(self, arr, frame, lens):
        """Real opening: registered photo inside the stage lens, peeled away
        top -> bottom by the teal scan line (2D above the line, photo below)."""
        from . import real_open
        op, ph, pm, pw = self.real
        W, H = self.W, self.H
        co = real_open.inverse_affine(op, pw, frame["pose"], W, H, self.sc.world[0])
        phu, k = self._real_upscaled(ph, 1.0 / math.hypot(co[0], co[3]))
        img = np.asarray(phu.transform((W, H), Image.AFFINE, tuple(c * k for c in co), resample=Image.BICUBIC),
                         np.float32)
        m = np.asarray(pm.transform((W, H), Image.AFFINE, co, resample=Image.BILINEAR), np.float32) / 255.0
        if lens:
            lm = np.asarray(self._lens_mask((lens[0], lens[1], lens[2], 0)).reduce(self.ss), np.float32) / 255.0
            m = m * lm
            ly0, ly1 = max(0.0, lens[1] - lens[2]) * H, min(1.0, lens[1] + lens[2]) * H
        else:
            ly0, ly1 = 0.0, float(H)
        w = float(frame["real"])
        # feathered peel edge (opening_real.feather, fraction of H): the photo
        # dissolves across a soft band instead of a hard line, so the per-frame
        # visual change stays low (formula rules.transition max_frame_change)
        F = max(3.0, float(op.get("feather", 0.0)) * H)
        sy = ly0 - F - 4 + (ly1 - ly0 + F + 8) * w
        rows = np.clip((np.arange(H, dtype=np.float32) - sy) / F, 0, 1)[:, None]
        rows = rows * rows * (3 - 2 * rows)
        sy = sy + 0.5 * F           # the scan line rides the middle of the band
        m = (m * rows)[..., None]
        out = arr * (1 - m) + img * m
        # Registered 2D outline drawn ON the photo just before / during the
        # peel (opening_real.outline_lead_s): the viewer sees the drawing
        # lock onto the real object, so nothing pops when the photo goes.
        lead = float(op.get("outline_lead_s", 0.0))
        if lead > 0:
            t, t1 = float(frame["t"]), float(op.get("t1", 1.0))
            a_ol = min(1.0, max(0.0, (t - (t1 - lead)) / lead)) if t < t1 + 2.0 else min(1.0, w / 0.35)
            if a_ol > 0.01:
                ol = self.outline_layer(frame, alpha=a_ol)
                oa = (np.asarray(ol.getchannel("A"), np.float32) / 255.0)[..., None] * m
                oc = np.asarray(ol.convert("RGB"), np.float32)
                out = out * (1 - oa) + oc * oa
        pre = float(op.get("anticipation_s", 0.0))
        t_, t1_ = float(frame["t"]), float(op.get("t1", 1.0))
        glint = w <= 0 and pre > 0 and t1_ - pre <= t_ < t1_       # scan line lights up in place, then moves
        if 0 < w < 1 or glint:
            col = np.array(_hex(self.st["scan"]["color"]), np.float32)
            fade = max(math.sin(math.pi * w), 0.35) if not glint else 0.35 * (t_ - (t1_ - pre)) / pre
            if w > 0 and pre > 0 and t_ < t1_ + 0.5:
                fade = max(fade, 0.35)
            d = np.abs(np.arange(H, dtype=np.float32) - sy)[:, None, None]
            core = np.clip(1.5 - d / max(1.0, self.lw(self.st["scan"]["px"]) / self.ss), 0, 1)
            halo = np.exp(-(d / (14 * self.k * 2)) ** 2) * 0.55
            inl = (np.asarray(self._lens_mask((lens[0], lens[1], lens[2] + 0.012, 0)).reduce(self.ss), np.float32)
                   / 255.0)[..., None] if lens else 1.0
            a = np.clip(core + halo, 0, 1) * fade * inl
            hot = col + (255 - col) * 0.6 * core
            out = out * (1 - a) + hot * a
        return out

    def render(self, frame: dict) -> Image.Image:
        T = self.xf(frame["pose"])
        t = frame["t"]
        gk = 1.0 / self.ss
        base = Image.fromarray(np.repeat(np.repeat(self.ground.clip(0, 255).astype(np.uint8), self.ss, 0), self.ss, 1))
        self._grid(base, T)
        glow = Image.new("RGB", (self.W, self.H), (0, 0, 0))
        gd = ImageDraw.Draw(glow, "RGBA")
        layer, mask = self.draw_state(frame["vars"], frame["flow_d"], T, t, gd, hide=tuple(frame.get("hide") or ()))
        if frame.get("scan") is not None and frame.get("vars_prev") is not None:
            glow_a = Image.new("RGB", (self.W, self.H), (0, 0, 0))
            la, ma = self.draw_state(frame["vars_prev"], frame["flow_d"], T, t, ImageDraw.Draw(glow_a, "RGBA"),
                                     hide=tuple(frame.get("hide") or ()))
            pb = frame.get("product_box") or [0, 0, 1, 1]
            sy = (pb[1] - 0.02 + (pb[3] - pb[1] + 0.04) * frame["scan"]) * self.SH
            rows = (np.arange(self.SH, dtype=np.float32)[:, None] - sy) / (3 * self.ss)
            wsel = np.clip(0.5 - rows, 0, 1)               # 1 above the scan line = new state
            wsel_img = Image.fromarray((wsel * 255).astype(np.uint8).repeat(self.SW, 1), "L")
            layer = Image.composite(layer, la, wsel_img)
            mask = Image.composite(mask, ma, wsel_img)
            g_rows = Image.fromarray((wsel[::self.ss] * 255).astype(np.uint8).repeat(self.W, 1), "L")
            glow = Image.composite(glow, glow_a, g_rows)
            gd = ImageDraw.Draw(glow, "RGBA")
            sc = self.st["scan"]
            col = _hex(sc["color"])
            x0 = max(0.0, pb[0] - 0.01) * self.SW
            x1 = min(1.0, pb[2] + 0.01) * self.SW
            fade = math.sin(math.pi * min(1.0, max(0.0, frame["scan"])))
            al = int(255 * fade)
            gd.line([(x0 * gk, sy * gk), (x1 * gk, sy * gk)], fill=col + (al,), width=max(2, int(self.lw(sc["px"]) * gk * 3)))
            scan_line = (x0, x1, sy, col, al)
        else:
            scan_line = None
        lens = frame.get("lens")
        if lens:
            mask = ImageChops.multiply(mask, self._lens_mask(lens))
        base.paste(layer, (0, 0), mask)
        if lens and lens[3] > 0.01:
            self._lens_ring(base, gd, lens)
        if scan_line:
            x0, x1, sy, col, al = scan_line
            ImageDraw.Draw(base, "RGBA").line([(x0, sy), (x1, sy)], fill=mix_rgb(col, (255, 255, 255), 0.6) + (al,),
                                              width=self.lw(self.st["scan"]["px"]))
        self.draw_pings(ImageDraw.Draw(base, "RGBA"), gd, T, t)
        if lens:   # glow lives inside the lens too (nothing leaks onto the ground)
            lm = self._lens_mask((lens[0], lens[1], lens[2] + 0.012, 0)).reduce(self.ss)
            glow = ImageChops.multiply(glow, Image.merge("RGB", (lm, lm, lm)))
        out = base.reduce(self.ss)
        rad = self.st["glow_px"] * self.k
        gl = glow.filter(ImageFilter.GaussianBlur(rad))
        gl2 = glow.filter(ImageFilter.GaussianBlur(rad * 0.35))
        arr = np.asarray(out, np.float32)
        ga = (np.asarray(gl, np.float32) * self.st["glow_strength"] + np.asarray(gl2, np.float32) * 0.45) / 255.0
        arr = 255 - (255 - arr) * (1 - np.clip(ga, 0, 1))      # screen blend
        if self.real is not None and frame.get("real") is not None:
            arr = self._real_layer(arr, frame, lens)
        arr = arr + self.grain
        return Image.fromarray(arr.clip(0, 255).astype(np.uint8), "RGB")


def render_frames(scene: Scene, style: dict, plan: dict, out_dir: Path, ss=3, line_scale=1.0, pings=None,
                  quality=95, only=None, probe=(), opening_real=None) -> dict:
    """Render JPEG frames; ``probe`` frame indices get the aliasing measure on
    the exact pixels before JPEG (no codec ringing in the metric)."""
    from .gates import aa_ratio
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    R = Renderer(scene, style, plan["width"], plan["height"], ss=ss, line_scale=line_scale, pings=pings,
                 opening_real=opening_real)
    import time
    t0 = time.time()
    idx = only if only is not None else range(plan["n"])
    aa = {}
    real_f0 = None
    for i in idx:
        im = R.render(plan["frames"][i])
        if i in probe:
            aa[i] = round(aa_ratio(im), 4)
        if i == 0 and R.real is not None:
            # pixel proof that frame 0 IS the real shot: differs from the 2D-only render
            f2 = {k: v for k, v in plan["frames"][0].items() if k != "real"}
            d = np.abs(np.asarray(im, np.float32) - np.asarray(R.render(f2), np.float32)).mean()
            real_f0 = round(float(d), 2)
        im.save(out_dir / f"{i + 1:04d}.jpg", quality=quality, subsampling=0)
    n = len(list(idx)) if only is not None else plan["n"]
    return {"ok": True, "frames": n, "wall_s": round(time.time() - t0, 1),
            "s_per_frame": round((time.time() - t0) / max(1, n), 3), "aa": aa, "real_f0_diff": real_f0}
