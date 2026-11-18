"""Page primitives for style 5: crisp type on a matte sheet, flat rules, AA red marks.

Everything is drawn into 1080x1920 RGB frames except photo annotations, which are built on a
panel-sized RGBA layer and composited over the photograph.
"""
import math

import numpy as np
from PIL import Image, ImageDraw

from .config import F_XB

FONTS = {}


def font(path, size):
    key = (path, int(round(size)))
    if key not in FONTS:
        from PIL import ImageFont
        FONTS[key] = ImageFont.truetype(path, int(round(size)))
    return FONTS[key]


def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def seg(t, t0, t1):
    if t1 <= t0:
        return 1.0 if t >= t1 else 0.0
    return clamp((t - t0) / (t1 - t0))


def ease_out(x, p=3):
    return 1 - (1 - clamp(x)) ** p


def ease_in_out(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def back_out(x, s=1.70158):
    x = clamp(x) - 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


def lerp_color(c1, c2, x):
    x = clamp(x)
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * x)) for i in range(3))


# ------------------------------------------------------------------ type
class Line:
    """A single text line, possibly with inline colour runs, pre-rendered to RGBA.

    Reveal is a left-to-right wipe with a short soft edge, so lines land like set type.
    """

    PAD = 6

    def __init__(self, runs, size, path=F_XB, color=None):
        from .config import INK
        self.size = size
        f = font(path, size)
        runs = [(t, c or color or INK) for t, c in runs]
        self.runs = runs
        widths = [f.getlength(t) for t, _ in runs]
        self.w = int(math.ceil(sum(widths))) + 2 * self.PAD
        self.h = int(size * 1.6)
        self.base = int(size * 1.12)
        im = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        x = float(self.PAD)
        for (t, c), w in zip(runs, widths):
            d.text((x, self.base), t, font=f, fill=c + (255,), anchor="ls")
            x += w
        self.img = im

    def paste(self, im, x, base_y, prog=1.0, soft=26, alpha=1.0):
        if prog <= 0.004:
            return
        w = self.w * clamp(prog)
        y0 = int(base_y - self.base)
        box = (0, 0, max(1, int(math.ceil(w))), self.h)
        cut = self.img.crop(box)
        a = cut.getchannel("A")
        if prog < 0.999 or alpha < 0.999:
            m = np.ones((cut.height, cut.width), np.float32)
            edge = min(soft, cut.width)
            if edge > 1 and prog < 0.999:
                m[:, -edge:] = np.linspace(1, 0, edge, dtype=np.float32)[None, :]
            if alpha < 0.999:
                m *= alpha
            a = Image.fromarray(np.clip(np.asarray(a, np.float32) * m, 0, 255).astype(np.uint8))
        im.paste(cut.convert("RGB"), (int(x), y0), a)

    def width_at(self, prog=1.0):
        return self.w * clamp(prog)


def tracked(s, size, color, tracking, path=None):
    """Letter-spaced label as a Line (each glyph placed separately)."""
    from .config import F_SB
    f = font(path or F_SB, size)
    widths = [f.getlength(c) for c in s]
    total = sum(widths) + tracking * (len(s) - 1)
    w = int(math.ceil(total)) + 12
    h = int(size * 1.7)
    base = int(size * 1.15)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = 6.0
    for c, cw in zip(s, widths):
        d.text((x, base), c, font=f, fill=color + (255,), anchor="ls")
        x += cw + tracking
    ln = Line.__new__(Line)
    ln.size, ln.w, ln.h, ln.base, ln.img, ln.runs = size, w, h, base, im, [(s, color)]
    return ln


# ------------------------------------------------------------------ flat page furniture
def rect(im, box, color, alpha=255):
    d = ImageDraw.Draw(im, "RGBA")
    d.rectangle(box, fill=color + (alpha,))


def hline(im, x0, x1, y, color, width=2, alpha=255):
    d = ImageDraw.Draw(im, "RGBA")
    d.rectangle([x0, y, x1, y + width - 1], fill=color + (alpha,))


def circle_disc(im, cx, cy, r, fill, alpha=255, ss=4):
    """Anti-aliased filled circle."""
    n = int(math.ceil(r * 2)) + 4
    tile = Image.new("L", (n * ss, n * ss), 0)
    ImageDraw.Draw(tile).ellipse([2 * ss, 2 * ss, (n - 2) * ss, (n - 2) * ss], fill=alpha)
    tile = tile.resize((n, n), Image.LANCZOS)
    im.paste(Image.new("RGB", (n, n), fill), (int(cx - n / 2), int(cy - n / 2)), tile)


def arc(im, cx, cy, r, a0, a1, color, width=6, alpha=255, ss=4):
    """Anti-aliased circular arc, angles in degrees clockwise from 12 o'clock."""
    n = int(math.ceil((r + width) * 2)) + 6
    tile = Image.new("L", (n * ss, n * ss), 0)
    d = ImageDraw.Draw(tile)
    box = [3 * ss, 3 * ss, (3 + 2 * r) * ss, (3 + 2 * r) * ss]
    d.arc(box, start=a0 - 90, end=a1 - 90, fill=alpha, width=int(width * ss))
    tile = tile.resize((n, n), Image.LANCZOS)
    im.paste(Image.new("RGB", (n, n), color), (int(cx - 3 - r), int(cy - 3 - r)), tile)


def ellipse_arc(im, cx, cy, rx, ry, a0, a1, color, width=6, alpha=255, ss=4):
    """Anti-aliased elliptical arc (same angle convention as `arc`)."""
    n_x = int(math.ceil((rx + width) * 2)) + 6
    n_y = int(math.ceil((ry + width) * 2)) + 6
    tile = Image.new("L", (n_x * ss, n_y * ss), 0)
    d = ImageDraw.Draw(tile)
    d.arc([3 * ss, 3 * ss, (3 + 2 * rx) * ss, (3 + 2 * ry) * ss],
          start=a0 - 90, end=a1 - 90, fill=alpha, width=int(width * ss))
    tile = tile.resize((n_x, n_y), Image.LANCZOS)
    im.paste(Image.new("RGB", (n_x, n_y), color), (int(cx - 3 - rx), int(cy - 3 - ry)), tile)


def line_aa(im, pts, color, width=4, alpha=255, ss=3):
    """Anti-aliased polyline with round joins."""
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0, y0 = int(min(xs)) - width - 3, int(min(ys)) - width - 3
    x1, y1 = int(max(xs)) + width + 3, int(max(ys)) + width + 3
    x0c, y0c = max(0, x0), max(0, y0)
    x1c, y1c = min(im.width, x1), min(im.height, y1)
    if x1c <= x0c or y1c <= y0c:
        return
    tile = Image.new("L", ((x1c - x0c) * ss, (y1c - y0c) * ss), 0)
    d = ImageDraw.Draw(tile)
    loc = [((p[0] - x0c) * ss, (p[1] - y0c) * ss) for p in pts]
    d.line(loc, fill=alpha, width=int(width * ss), joint="curve")
    for p in (loc[0], loc[-1]):
        rr = width * ss / 2
        d.ellipse([p[0] - rr, p[1] - rr, p[0] + rr, p[1] + rr], fill=alpha)
    tile = tile.resize((x1c - x0c, y1c - y0c), Image.LANCZOS)
    im.paste(Image.new("RGB", (x1c - x0c, y1c - y0c), color), (x0c, y0c), tile)


def triangle_aa(im, pts, color, alpha=255, ss=4):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0, y0 = max(0, int(min(xs)) - 2), max(0, int(min(ys)) - 2)
    x1, y1 = min(im.width, int(max(xs)) + 3), min(im.height, int(max(ys)) + 3)
    if x1 <= x0 or y1 <= y0:
        return
    tile = Image.new("L", ((x1 - x0) * ss, (y1 - y0) * ss), 0)
    ImageDraw.Draw(tile).polygon([((p[0] - x0) * ss, (p[1] - y0) * ss) for p in pts], fill=alpha)
    tile = tile.resize((x1 - x0, y1 - y0), Image.LANCZOS)
    im.paste(Image.new("RGB", (x1 - x0, y1 - y0), color), (x0, y0), tile)
