"""Ink-and-paper drawing primitives for SPOT INK (new-format style 2 / B-an).

The look is a printed pen doodle on a warm cream sheet:
  * flat cream ground with a faint fibre grain (no vignette, no gradient)
  * tapered strokes whose width breathes and whose path wobbles a little,
    drawn at 2x and box-downsampled so the line keeps a soft, inked edge
  * 45-degree halftone dots at a fixed print pitch for shading (never a blur)
  * exactly one ink colour, one mid-ink for the dots and one vermilion accent

Nothing here glows, blurs or fades. Reused from the existing pipeline only:
`nfmt.draw` easing helpers. Everything else is new because the old probes were
all dark-neon; this is the opposite surface.
"""
import math

import numpy as np
from .. import config
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
SS = 2                                  # stroke supersample

PAPER = (250, 247, 239)                 # warm cream
INK = (31, 27, 24)                      # warm near-black
INK_MID = (92, 80, 69)                  # halftone dots
INK_FINE = (128, 116, 103)              # light hatching
RED = (176, 45, 37)                     # single accent

F_MARKER = config.F_MARKER
F_HAND = config.F_HAND
F_NOTE = config.F_NOTE
_FONTS = {}


def font(path, size):
    key = (path, int(round(size)))
    f = _FONTS.get(key)
    if f is None:
        f = ImageFont.truetype(path, max(4, int(round(size))))
        _FONTS[key] = f
    return f


# ------------------------------------------------------------------ noise / easing
def snoise(t, seed=0.0, f=1.0):
    """Cheap smooth deterministic noise in [-1, 1] (sum of incommensurate sines)."""
    p = seed * 12.9898
    return (0.62 * math.sin(6.2832 * (f * 1.00 * t + p))
            + 0.27 * math.sin(6.2832 * (f * 2.31 * t + p * 2.7))
            + 0.11 * math.sin(6.2832 * (f * 4.77 * t + p * 5.1)))


def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def lerp(a, b, x):
    return a + (b - a) * x


def seg(t, t0, t1):
    if t1 <= t0:
        return 1.0 if t >= t1 else 0.0
    return clamp((t - t0) / (t1 - t0))


def ease_out(x, p=3):
    return 1 - (1 - clamp(x)) ** p


def ease_back(x, s=2.1):
    x = clamp(x) - 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


# ------------------------------------------------------------------ paper
def _blur(a, r):
    """Gaussian blur of a float array via PIL (8-bit round trip is fine for texture)."""
    im = Image.fromarray(np.clip(a * 40 + 128, 0, 255).astype(np.uint8), "L")
    out = np.asarray(im.filter(ImageFilter_GaussianBlur(r)), np.float32)
    return (out - 128.0) / 40.0


from PIL import ImageFilter as _IF  # noqa: E402


def ImageFilter_GaussianBlur(r):  # noqa: N802 - tiny shim to keep the call above readable
    return _IF.GaussianBlur(r)


def paper(w=W, h=H, seed=5):
    """Cream sheet: low-amplitude fibre grain + a few specks. Returns PIL RGB."""
    rng = np.random.default_rng(seed)
    fine = _blur(rng.standard_normal((h, w)).astype(np.float32), 0.8)
    fib = _blur(rng.standard_normal((h, w)).astype(np.float32), 11.0)
    tex = fine * 0.9 + fib * 1.5
    arr = np.empty((h, w, 3), np.float32)
    arr[:] = PAPER
    arr += tex[:, :, None]
    # a handful of faint fibres (short light strokes), fixed seed -> stable across the film
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im)
    for _ in range(140):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        L = rng.uniform(6, 26)
        a = rng.uniform(0, math.pi)
        c = int(rng.uniform(-9, 9))
        d.line([(x, y), (x + L * math.cos(a), y + L * math.sin(a))],
               fill=(PAPER[0] + c, PAPER[1] + c, PAPER[2] + c), width=1)
    return im


# ------------------------------------------------------------------ halftone
def halftone_alpha(box, pitch=9.5, ang=45.0, step_px=None):
    """Coverage 0..1 halftone field over an absolute canvas box (print pitch, 45 deg).

    Dots live on a lattice rotated by `ang`, so neighbouring pieces share one screen.
    """
    x0, y0, w, h = box
    if w <= 0 or h <= 0:
        return None
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    a = math.radians(ang)
    u = (xx + x0) * math.cos(a) + (yy + y0) * math.sin(a)
    v = -(xx + x0) * math.sin(a) + (yy + y0) * math.cos(a)
    du = (u % pitch) - pitch / 2
    dv = (v % pitch) - pitch / 2
    d = np.sqrt(du * du + dv * dv)
    r = pitch * 0.46
    # dot edge anti-aliasing, and a slow density breath so the screen never looks digital
    wob = 1.0 + 0.10 * np.sin(0.03 * u + 0.7) * np.sin(0.021 * v + 1.3)
    return np.clip((r * wob - d) * 1.15 + 0.5, 0, 1)


# ------------------------------------------------------------------ stroke geometry
def _densify(pts, step=3.0, close=False):
    P = [(float(x), float(y)) for x, y in pts]
    if close:
        P = P + [P[0]]
    out = []
    for a, b in zip(P[:-1], P[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        d = math.hypot(dx, dy)
        n = max(1, int(d / step))
        for i in range(n):
            out.append((a[0] + dx * i / n, a[1] + dy * i / n))
    out.append(P[-1])
    return out


def ellipse_path(cx, cy, rx, ry, n=30, rot=0.0, wob=0.0, seed=0.0):
    pts = []
    cr, sr = math.cos(rot), math.sin(rot)
    for i in range(n):
        a = 2 * math.pi * i / n
        x, y = rx * math.cos(a), ry * math.sin(a)
        k = 1 + wob * snoise(i / n * 3.0, seed)
        x, y = x * k, y * k
        pts.append((cx + x * cr - y * sr, cy + x * sr + y * cr))
    return pts


def rrect_path(cx, cy, w, h, r, rot=0.0, per=4):
    """Rounded rectangle as a point path (w,h full size, r corner radius)."""
    hw, hh = w / 2, h / 2
    r = min(r, hw, hh)
    pts = []
    corners = ((hw - r, hh - r, 0.0), (-hw + r, hh - r, 90.0),
               (-hw + r, -hh + r, 180.0), (hw - r, -hh + r, 270.0))
    for ccx, ccy, a0 in corners:
        for k in range(per + 1):
            a = math.radians(a0 + 90.0 * k / per)
            pts.append((ccx + r * math.cos(a), ccy + r * math.sin(a)))
    cr, sr = math.cos(rot), math.sin(rot)
    return [(cx + x * cr - y * sr, cy + x * sr + y * cr) for x, y in pts]


def bumpy_circle(cx, cy, r, bumps=11, depth=0.09, seed=0.0, n=None):
    n = n or bumps * 7
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        k = 1 + depth * math.sin(bumps * a + seed) + 0.02 * snoise(i / n * 5, seed)
        pts.append((cx + r * k * math.cos(a), cy + r * k * math.sin(a)))
    return pts


class Piece:
    """One drawn element on its own local canvas, composited onto the frame.

    Order of compositing: cream fill (occludes whatever is behind) -> halftone dots ->
    ink strokes. All coordinates are local pixels at 1x.
    """

    def __init__(self, x, y, w, h, ss=SS):
        self.x, self.y = int(round(x)), int(round(y))
        self.w, self.h = max(1, int(round(w))), max(1, int(round(h)))
        self.ss = ss
        self.ink = Image.new("L", (self.w * ss, self.h * ss), 0)
        self.d = ImageDraw.Draw(self.ink)
        self.fill = None
        self.cov = None
        self.flipx = False

    def _m(self, x):
        """Mirror local x when this piece is drawn facing the other way."""
        return (self.w - x) if self.flipx else x

    def _pts(self, pts):
        return [(self._m(float(px)), float(py)) for px, py in pts]

    # ---- masks
    def _fill_draw(self):
        if self.fill is None:
            self.fill = Image.new("L", (self.w, self.h), 0)
            self._fd = ImageDraw.Draw(self.fill)
        return self._fd

    def _cov_draw(self):
        if self.cov is None:
            self.cov = Image.new("L", (self.w, self.h), 0)
            self._cd = ImageDraw.Draw(self.cov)
        return self._cd

    def solid(self, pts, color=PAPER):
        """Cream fill inside a closed path (occludes the scene behind)."""
        if color != PAPER:
            raise ValueError("only paper fills")
        self._fill_draw().polygon(self._pts(pts), fill=255)

    def solid_ink(self, pts):
        """Filled ink shape (hair mass, shoe sole)."""
        self.d.polygon([(px * self.ss, py * self.ss) for px, py in self._pts(pts)], fill=255)

    def dots(self, pts, cov=0.42):
        d = self._cov_draw()
        v = int(round(255 * clamp(cov)))
        d.polygon(self._pts(pts), fill=v)

    def dots_ellipse(self, cx, cy, rx, ry, cov=0.42):
        cx = self._m(cx)
        self._cov_draw().ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=int(255 * clamp(cov)))

    # ---- strokes
    def stroke(self, pts, w, seed=0.0, taper=(0.35, 0.35), wob=1.0, close=False,
               passes=1, color=None):
        """Tapered hand-wobbled ink stroke. w = width in px (1x)."""
        if color is not None:
            raise ValueError("single-ink piece")
        ss = self.ss
        P = _densify(pts, step=3.2, close=close)
        n = len(P)
        if n < 2:
            return
        for k in range(passes):
            sd = seed + k * 7.31
            ww = w if passes == 1 else w * 0.72
            L, R = [], []
            for i, (x, y) in enumerate(P):
                j0, j1 = max(0, i - 1), min(n - 1, i + 1)
                tx, ty = P[j1][0] - P[j0][0], P[j1][1] - P[j0][1]
                d = math.hypot(tx, ty) or 1.0
                nx, ny = -ty / d, tx / d
                off = wob * snoise(i * 0.11, sd)
                x2, y2 = x + nx * off, y + ny * off
                t = i / (n - 1)
                if close:
                    tp = 1.0
                else:
                    a, b = taper
                    ti = smooth(clamp(t / max(1e-3, a))) if a > 0 else 1.0
                    to = smooth(clamp((1 - t) / max(1e-3, b))) if b > 0 else 1.0
                    tp = min(ti, to)
                r = ww * 0.5 * (0.22 + 0.78 * tp) * (1 + 0.12 * snoise(i * 0.07, sd + 3.1))
                L.append((self._m(x2 + nx * r) * ss, (y2 + ny * r) * ss))
                R.append((self._m(x2 - nx * r) * ss, (y2 - ny * r) * ss))
            self.d.polygon(L + R[::-1], fill=255)
            if not close:
                for (px, py), rr in ((P[0], w * 0.5 * (0.22 + 0.78 * (1 - taper[0] if taper[0] else 1))),
                                     (P[-1], w * 0.5 * (0.22 + 0.78 * (1 - taper[1] if taper[1] else 1)))):
                    pass
                # round caps sized to the tapered ends
                self._cap(P[0], w * 0.5 * 0.3 * (1 + 0.1 * snoise(0.0, sd)))
                self._cap(P[-1], w * 0.5 * 0.3 * (1 + 0.1 * snoise(9.0, sd)))

    def _cap(self, p, r):
        x, y, rr = self._m(p[0]) * self.ss, p[1] * self.ss, max(0.6, r) * self.ss
        self.d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=255)

    def dot_mark(self, x, y, r=2.0):
        self._cap((x, y), r)

    def blob(self, cx, cy, rx, ry, seed=0.0, rot=0.0, wob=0.05):
        """Filled ink blob with a wobbly edge (pupils, knobs, feet)."""
        pts = ellipse_path(cx, cy, rx, ry, n=18, rot=rot, wob=wob, seed=seed)
        self.d.polygon([(self._m(px) * self.ss, py * self.ss) for px, py in pts], fill=255)

    def outline(self, pts, w, seed=0.0, close=True, wob=0.9, passes=1):
        self.stroke(pts, w, seed=seed, taper=(0.02, 0.02), wob=wob, close=close, passes=passes)

    # ---- composite
    def masks(self):
        out = {}
        if self.fill is not None:
            out["fill"] = self.fill
        if self.cov is not None:
            alpha = halftone_alpha((self.x, self.y, self.w, self.h))
            c = np.asarray(self.cov, np.float32) / 255.0
            if alpha is not None:
                out["dots"] = Image.fromarray((c * alpha * 255).astype(np.uint8), "L")
            else:
                out["dots"] = self.cov
        if self.ink.getbbox() is not None:
            out["ink"] = self.ink.reduce(self.ss) if self.ss > 1 else self.ink
        return out

    def paste(self, im, dot=INK_MID):
        m = self.masks()
        if "fill" in m:
            im.paste(Image.new("RGB", (self.w, self.h), PAPER), (self.x, self.y), m["fill"])
        if "dots" in m:
            im.paste(Image.new("RGB", (self.w, self.h), dot), (self.x, self.y), m["dots"])
        if "ink" in m:
            im.paste(Image.new("RGB", (self.w, self.h), INK), (self.x, self.y), m["ink"])


# ------------------------------------------------------------------ text
def marker(im, xy, s, size=96, path=F_MARKER, color=INK, anchor="mm", seed=1.0,
           reveal=1.0, jitter=1.6, track=0.0, rot=0.0):
    """Hand-placed lettering: per-glyph baseline jitter and width breathing.

    `reveal` (0..1) writes the line left to right, like a marker moving.
    """
    f = font(path, size)
    widths = [f.getlength(ch) for ch in s]
    total = sum(widths) + track * (len(s) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else xy[0]
    y0 = xy[1]
    d = ImageDraw.Draw(im)
    cut = reveal * total if reveal < 1 else total + 99
    acc = 0.0
    for i, (ch, wd) in enumerate(zip(s, widths)):
        if acc > cut and ch != " ":
            break
        jy = jitter * snoise(i * 0.7, seed)
        jx = 0.35 * jitter * snoise(i * 1.3, seed + 4)
        sc = 1.0 + 0.02 * snoise(i * 0.9, seed + 9)
        ff = font(path, size * sc)
        if acc + wd * 0.5 <= cut or reveal >= 1:
            d.text((x + jx, y0 + jy), ch, font=ff, fill=color, anchor="l" + anchor[1])
        acc += wd + track
        x += wd + track
    return total


def text_w(s, size=96, path=F_MARKER, track=0.0):
    f = font(path, size)
    return sum(f.getlength(c) for c in s) + track * max(0, len(s) - 1)


def underline(im, x0, y, x1, w=7, color=RED, seed=2.0, lift=0.0):
    pc = Piece(min(x0, x1) - 20, y - 30, abs(x1 - x0) + 40, 60)
    pts = [(x0 + (x1 - x0) * t, y + 1.5 * math.sin(6.2832 * (1.3 * t + seed)) - lift * (1 - t))
           for t in np.linspace(0, 1, 14)]
    pts = [(px - pc.x, py - pc.y) for px, py in pts]
    pc.stroke(pts, w, seed=seed, taper=(0.08, 0.10), wob=0.8, passes=2)
    m = pc.masks().get("ink")
    if m is not None:
        im.paste(Image.new("RGB", (pc.w, pc.h), color), (pc.x, pc.y), m)


def scribble(im, box, color=RED, w=9, seed=3.0, passes=3, spread=0.22):
    """Cross-out scribble inside box=(x0,y0,x1,y1)."""
    x0, y0, x1, y1 = box
    pc = Piece(x0 - 20, y0 - 20, x1 - x0 + 40, y1 - y0 + 40)
    for k in range(passes):
        pts = []
        for i in range(26):
            t = i / 25
            pts.append((x0 + (x1 - x0) * t + 8 * snoise(i * 0.9, seed + k),
                        y0 + (y1 - y0) * (0.5 + spread * math.sin(6.2832 * (1.6 * t + k * 0.33))))
            )
        pc.stroke([(px - pc.x, py - pc.y) for px, py in pts], w * (1 - 0.12 * k),
                  seed=seed + k * 3, taper=(0.1, 0.1), wob=1.2)
    m = pc.masks().get("ink")
    if m is not None:
        im.paste(Image.new("RGB", (pc.w, pc.h), color), (pc.x, pc.y), m)
