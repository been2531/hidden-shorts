"""Drawing helpers for the 1080x1920 format probes: cached fonts, anti-aliased
sprites (pre-rendered at 4x and downsampled once), gradients, text, glows, shake."""
import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .config import W, H

SS = 4  # sprite supersample


@lru_cache(maxsize=64)
def font(path, size, wght=None):
    f = ImageFont.truetype(path, int(size))
    if wght is not None:
        try:
            f.set_variation_by_axes([wght])
        except Exception:
            pass
    return f


def fit_size(text, path, size, max_w, wght=None, lo=20):
    s = int(size)
    while s > lo and font(path, s, wght).getlength(text) > max_w:
        s -= 2
    return s


def text(d, xy, s, fnt, fill, anchor="mm", stroke_w=0, stroke_fill=(0, 0, 0), spacing=0):
    d.text(xy, s, font=fnt, fill=fill, anchor=anchor, stroke_width=stroke_w, stroke_fill=stroke_fill,
           spacing=spacing) if spacing == 0 else d.multiline_text(
        xy, s, font=fnt, fill=fill, anchor=anchor, align="center", spacing=spacing, stroke_width=stroke_w,
        stroke_fill=stroke_fill)


# ---------------------------------------------------------------- easing
def tracked(d, xy, s, fnt, fill, tracking=6, anchor="mm", stroke_w=0):
    """Letter-spaced label (kickers).
    anchor m*: x is the centre; l*: x is the left edge."""
    widths = [fnt.getlength(c) for c in s]
    total = sum(widths) + tracking * (len(s) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else xy[0]
    y = xy[1]
    for c, w in zip(s, widths):
        d.text((x, y), c, font=fnt, fill=fill, anchor="l" + anchor[1], stroke_width=stroke_w,
               stroke_fill=(0, 0, 0))
        x += w + tracking
    return total


def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def ease_out(x, p=3):
    return 1 - (1 - clamp(x)) ** p


def ease_in(x, p=3):
    return clamp(x) ** p


def back_out(x, s=1.70158):
    x = clamp(x) - 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


def seg(t, t0, t1):
    """0..1 progress inside [t0,t1] (clamped)."""
    if t1 <= t0:
        return 1.0 if t >= t1 else 0.0
    return clamp((t - t0) / (t1 - t0))


def lerp(a, b, x):
    return a + (b - a) * x


def mix_color(c1, c2, x):
    x = clamp(x)
    return tuple(int(round(lerp(c1[i], c2[i], x))) for i in range(3))


# ---------------------------------------------------------------- backgrounds
def vgrad(stops, w=W, h=H):
    """stops: [(pos0..1, (r,g,b)), ...] -> RGB numpy array (h,w,3)."""
    ys = np.linspace(0, 1, h, dtype=np.float32)
    out = np.zeros((h, 3), np.float32)
    stops = sorted(stops, key=lambda s: s[0])
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]
        p1, c1 = stops[i + 1]
        m = (ys >= p0) & (ys <= p1)
        u = (ys[m] - p0) / max(1e-6, p1 - p0)
        for k in range(3):
            out[m, k] = lerp(c0[k], c1[k], u) * 1.0 + 0 * u
    out[ys < stops[0][0]] = stops[0][1]
    out[ys > stops[-1][0]] = stops[-1][1]
    return np.repeat(out[:, None, :], w, axis=1).astype(np.float32)


def vignette(arr, strength=0.45, power=2.2):
    h, w = arr.shape[:2]
    yy = (np.linspace(-1, 1, h, dtype=np.float32) ** 2)[:, None]
    xx = (np.linspace(-1, 1, w, dtype=np.float32) ** 2)[None, :]
    r = (yy + xx) ** (power / 2)
    mask = 1 - strength * np.clip(r, 0, 1)
    return arr * mask[:, :, None]


def grains(seed=7):
    rng = np.random.default_rng(seed)
    return rng.normal(0, 1.6, (H, W, 1)).astype(np.float32)


def to_image(arr):
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


# ---------------------------------------------------------------- sprites (cached)
def _down(im):
    return im.resize((im.width // SS, im.height // SS), Image.LANCZOS)


@lru_cache(maxsize=128)
def glow_disc(r, color, soft=0.55):
    """Soft radial glow sprite, RGBA (2.6*r square)."""
    R = max(3, int(r * 2.6))
    n = R * 2
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    d = np.sqrt((xx - n / 2) ** 2 + (yy - n / 2) ** 2) / (n / 2)
    a = np.clip(1 - d, 0, 1) ** (2.0 / soft)
    rgb = np.ones((n, n, 3), np.float32) * np.array(color, np.float32)
    out = np.dstack([rgb, a * 255]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


@lru_cache(maxsize=256)
def ball_sprite(r, color=(228, 234, 240), light=(150, 90, 40)):
    r = int(r)
    n = r * 2 + 2
    im = Image.new("RGBA", (n * SS, n * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx = cy = n * SS / 2
    d.ellipse([cx - r * SS, cy - r * SS, cx + r * SS, cy + r * SS], fill=color + (255,))
    # rim shading: darker lower-right crescent
    for k in range(3):
        rr = r * SS * (1 - 0.12 * (k + 1))
        d.ellipse([cx - rr + k * 2, cy - rr + k * 2, cx + rr + k * 3, cy + rr + k * 3], fill=None,
                  outline=(120, 130, 145, 90), width=max(1, SS // 2))
    d.ellipse([cx - r * SS * 0.62, cy - r * SS * 0.66, cx - r * SS * 0.1, cy - r * SS * 0.12],
              fill=(255, 255, 255, 210))
    return _down(im)


@lru_cache(maxsize=64)
def _ant_mask(px):
    """Ant silhouette (side view, facing right) rendered at 4x, returns L mask."""
    px = int(px)
    w, h = px * SS, int(px * 0.78) * SS
    im = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(im)
    cy = h * 0.5

    def el(cx, cyy, rx, ry):
        d.ellipse([cx - rx, cyy - ry, cx + rx, cyy + ry], fill=255)

    # legs first so they merge into the body
    lu, ll = max(2, int(w * 0.036)), max(2, int(w * 0.028))
    for hx in (0.47, 0.53, 0.59):
        for sign in (-1, 1):
            hip = (w * hx, cy + sign * w * 0.045)
            knee = (w * (hx + 0.048), cy + sign * w * 0.155)
            foot = (w * (hx + 0.115), cy + sign * w * 0.235)
            d.line([hip, knee], fill=255, width=lu)
            d.line([knee, foot], fill=255, width=ll)
    # antennae
    for sign in (-1, 1):
        d.line([(w * 0.80, cy + sign * w * 0.035), (w * 0.90, cy + sign * w * 0.11)], fill=255, width=ll)
        d.line([(w * 0.90, cy + sign * w * 0.11), (w * 0.94, cy + sign * w * 0.21)], fill=255, width=max(2, ll - 1))
    # gaster -> waist -> thorax -> head
    el(w * 0.20, cy, w * 0.155, w * 0.135)
    d.line([(w * 0.33, cy), (w * 0.46, cy)], fill=255, width=int(w * 0.065))
    el(w * 0.53, cy, w * 0.105, w * 0.095)
    d.line([(w * 0.61, cy), (w * 0.65, cy)], fill=255, width=int(w * 0.055))
    el(w * 0.73, cy, w * 0.105, w * 0.10)
    d.line([(w * 0.82, cy - h * 0.012), (w * 0.88, cy - h * 0.05)], fill=255, width=int(w * 0.025))
    d.line([(w * 0.82, cy + h * 0.012), (w * 0.88, cy + h * 0.05)], fill=255, width=int(w * 0.025))
    return _down(im)


def ant(px, color):
    m = _ant_mask(px)
    sp = Image.new("RGBA", m.size, color + (0,))
    sp.putalpha(m)
    return sp


@lru_cache(maxsize=1024)
def ant_rot(px, color, k):
    """Ant sprite rotated in 45-degree steps (k=0..7) - pre-rendered so per-frame cost is a paste."""
    return ant(px, color).rotate(k * 45, resample=Image.BICUBIC, expand=True)


@lru_cache(maxsize=64)
def _elephant_mask(px):
    """Elephant silhouette (side view, facing left) at 4x -> L mask."""
    px = int(px)
    w, h = px * SS, int(px * 0.66) * SS
    im = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(im)

    def el(cx, cy, rx, ry):
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=255)

    # tail, legs behind the body
    d.line([(w * 0.90, h * 0.34), (w * 0.975, h * 0.58)], fill=255, width=int(w * 0.024))
    d.line([(w * 0.975, h * 0.58), (w * 0.965, h * 0.66)], fill=255, width=int(w * 0.032))
    for x0, wd in ((0.26, 0.115), (0.385, 0.105), (0.62, 0.115), (0.75, 0.105)):
        d.rounded_rectangle([w * x0, h * 0.50, w * (x0 + wd), h * 0.90], radius=int(w * 0.030), fill=255)
        d.rounded_rectangle([w * (x0 - 0.010), h * 0.86, w * (x0 + wd + 0.010), h * 0.955],
                            radius=int(w * 0.026), fill=255)
    # body, rump
    el(w * 0.56, h * 0.42, w * 0.29, h * 0.245)
    el(w * 0.79, h * 0.45, w * 0.15, h * 0.205)
    el(w * 0.74, h * 0.30, w * 0.20, h * 0.13)
    # head + forehead + ear
    el(w * 0.225, h * 0.35, w * 0.130, h * 0.145)
    el(w * 0.165, h * 0.255, w * 0.085, h * 0.080)
    el(w * 0.305, h * 0.415, w * 0.105, h * 0.170)
    # trunk: smooth tapering polygon along a curve
    import math as _m
    cl = [(0.150, 0.40), (0.112, 0.50), (0.092, 0.60), (0.086, 0.70), (0.098, 0.80), (0.132, 0.875), (0.180, 0.895)]
    rad = [0.074, 0.064, 0.056, 0.048, 0.040, 0.032, 0.026]
    left, right = [], []
    for i, ((x, y), r) in enumerate(zip(cl, rad)):
        j = min(i + 1, len(cl) - 1)
        k = max(i - 1, 0)
        dx, dy = (cl[j][0] - cl[k][0]) * w, (cl[j][1] - cl[k][1]) * h
        L = _m.hypot(dx, dy) or 1.0
        nx, ny = -dy / L, dx / L
        left.append(((x * w) + nx * r * w, (y * h) + ny * r * w))
        right.append(((x * w) - nx * r * w, (y * h) - ny * r * w))
    d.polygon(left + right[::-1], fill=255)
    el(w * 0.182, h * 0.892, w * 0.026, w * 0.026)
    # tusk
    d.line([(w * 0.115, h * 0.575), (w * 0.040, h * 0.685)], fill=255, width=int(w * 0.020))
    return _down(im)


def elephant(px, color):
    m = _elephant_mask(px)
    sp = Image.new("RGBA", m.size, color + (0,))
    sp.putalpha(m)
    return sp


def tint(sprite, color):
    """Recolour a mask-like RGBA sprite."""
    sp = Image.new("RGBA", sprite.size, color + (0,))
    sp.putalpha(sprite.getchannel("A"))
    return sp


# ---------------------------------------------------------------- geometry helpers
def rounded(d, box, r, fill=None, outline=None, width=1):
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)


def aa_polygon(im, pts, fill, outline=None, width=1):
    """Draw an anti-aliased polygon onto an RGB image (supersampled tile)."""
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    x0, y0 = int(min(xs)) - 3, int(min(ys)) - 3
    x1, y1 = int(max(xs)) + 3, int(max(ys)) + 3
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(im.width, x1), min(im.height, y1)
    if x1 <= x0 or y1 <= y0:
        return
    tile = Image.new("L", ((x1 - x0) * 2, (y1 - y0) * 2), 0)
    td = ImageDraw.Draw(tile)
    loc = [((p[0] - x0) * 2, (p[1] - y0) * 2) for p in pts]
    td.polygon(loc, fill=255)
    tile = tile.resize((x1 - x0, y1 - y0), Image.LANCZOS)
    patch = Image.new("RGB", (x1 - x0, y1 - y0), fill)
    im.paste(patch, (x0, y0), tile)
    if outline:
        otile = Image.new("L", ((x1 - x0) * 2, (y1 - y0) * 2), 0)
        ImageDraw.Draw(otile).polygon(loc, outline=255, width=int(width * 2))
        otile = otile.resize((x1 - x0, y1 - y0), Image.LANCZOS)
        im.paste(Image.new("RGB", (x1 - x0, y1 - y0), outline), (x0, y0), otile)


def aa_polygon_rgba(im, pts, color, alpha=255):
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    x0, y0 = max(0, int(min(xs)) - 3), max(0, int(min(ys)) - 3)
    x1, y1 = min(im.width, int(max(xs)) + 3), min(im.height, int(max(ys)) + 3)
    if x1 <= x0 or y1 <= y0:
        return
    tile = Image.new("L", ((x1 - x0) * 2, (y1 - y0) * 2), 0)
    ImageDraw.Draw(tile).polygon([((p[0] - x0) * 2, (p[1] - y0) * 2) for p in pts], fill=alpha)
    tile = tile.resize((x1 - x0, y1 - y0), Image.LANCZOS)
    im.paste(Image.new("RGBA", (x1 - x0, y1 - y0), color + (255,)), (x0, y0), tile)


def aa_line(im, pts, color, width=3):
    tile_pts = pts
    xs = [p[0] for p in tile_pts]; ys = [p[1] for p in tile_pts]
    x0, y0 = max(0, int(min(xs)) - 4), max(0, int(min(ys)) - 4)
    x1, y1 = min(im.width, int(max(xs)) + 4), min(im.height, int(max(ys)) + 4)
    if x1 <= x0 or y1 <= y0:
        return
    tile = Image.new("L", ((x1 - x0) * 2, (y1 - y0) * 2), 0)
    ImageDraw.Draw(tile).line([((p[0] - x0) * 2, (p[1] - y0) * 2) for p in pts], fill=255,
                              width=int(width * 2), joint="curve")
    tile = tile.resize((x1 - x0, y1 - y0), Image.LANCZOS)
    im.paste(Image.new("RGB", (x1 - x0, y1 - y0), color), (x0, y0), tile)


def glow(im, center, r, color, alpha=120):
    g = glow_disc(int(r), color)
    a = g.getchannel("A").point(lambda v: int(v * alpha / 255))
    g.putalpha(a)
    im.paste(g, (int(center[0] - g.width / 2), int(center[1] - g.height / 2)), g)


def shake(im, dx, dy):
    if abs(dx) < 0.5 and abs(dy) < 0.5:
        return im
    dx, dy = int(round(dx)), int(round(dy))
    out = Image.new(im.mode, im.size, (0, 0, 0))
    out.paste(im, (dx, dy))
    return out


def scrim(im, y0, y1, color=(6, 9, 12), top=0, bottom=190):
    """Vertical falloff panel for caption legibility."""
    h = int(y1 - y0)
    if h <= 0:
        return
    a = np.zeros((h, 1), np.float32)
    a[:] = np.linspace(top, bottom, h)[:, None]
    mask = np.repeat(a, im.width, axis=1)
    layer = Image.fromarray(np.dstack([np.zeros((h, im.width, 3), np.uint8) + np.array(color, np.uint8),
                                       mask.astype(np.uint8)]), "RGBA")
    im.alpha_composite(layer, (0, int(y0)))
