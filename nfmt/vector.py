"""Flat-vector toolkit for the Kurzgesagt-style probe (style 6).

House rules for this look (the opposite of the earlier HUD/neon prototypes):
  * no glow, no blur, no thin technical lines — every element is a filled shape with a
    rounded silhouette;
  * spheres get exactly TWO flat tones split by a circular terminator (a crescent), plus at
    most one small flat highlight patch — never a smooth gradient ball;
  * all edges are anti-aliased by supersampling once into a cached sprite, so a frame is
    pastes and two numpy masks, nothing else.

Sprite builders are lru_cached by (size, colours): the cast never changes inside a beat.
"""
import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont

from . import draw as D
from . import config

# ------------------------------------------------------------------ palette
SKY_TOP = (208, 244, 251)
SKY_BOT = (166, 230, 241)
SKY2_TOP = (226, 219, 255)      # act 2 field: light lilac, not a dark void
SKY2_BOT = (201, 191, 249)
BAND_TOP = (66, 42, 164)        # the indigo arc that becomes the space field
BAND_BOT = (24, 15, 76)
BAND_RIM = (122, 96, 255)

OCEAN = (44, 108, 214)
OCEAN_DARK = (26, 68, 158)
LAND = (112, 200, 156)
LAND_DARK = (92, 178, 132)
CLOUD = (236, 248, 255)

VIOLET = (128, 92, 255)
VIOLET_DARK = (72, 40, 194)
VIOLET_PALE = (206, 192, 255)

CORAL = (255, 108, 92)
CORAL_DARK = (206, 66, 62)
CYAN = (128, 226, 244)

PILL = (46, 18, 166)
WHITE = (255, 255, 255)
SNOW = (246, 250, 255)
INK = (26, 14, 72)

GREEN = (108, 202, 142)
GREEN_DARK = (74, 168, 112)
SPOON = (222, 228, 242)
SPOON_RIM = (150, 162, 196)
SPOON_SHADOW = (203, 211, 231)

STAR = (126, 106, 208)
STAR_DIM = (162, 146, 226)

F_PILL = config.F_PILL
F_LABEL = config.F_LABEL


def _ss(w, h):
    return 3 if max(w, h) <= 620 else 2


def _mk(w, h, ss, fn):
    """Run fn(draw, k) on a supersampled RGBA tile and return the downsampled sprite."""
    im = Image.new("RGBA", (int(w * ss), int(h * ss)), (0, 0, 0, 0))
    fn(ImageDraw.Draw(im), ss)
    return im.resize((int(round(w)), int(round(h))), Image.LANCZOS)


def ell(d, cx, cy, rx, ry, fill):
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=fill)


# ------------------------------------------------------------------ masks / shading
def _disc_mask(n, ss, cx, cy, r):
    m = Image.new("L", (int(n * ss), int(n * ss)), 0)
    ImageDraw.Draw(m).ellipse([(cx - r) * ss, (cy - r) * ss, (cx + r) * ss, (cy + r) * ss], fill=255)
    return m


@lru_cache(maxsize=64)
def _crescent(r, off=0.30):
    """Mask of the shaded (lower-right) crescent of a disc of radius r."""
    r = int(r)
    n = 2 * r + 4
    ss = _ss(n, n)
    c = n / 2
    m0 = _disc_mask(n, ss, c, c, r)
    m1 = _disc_mask(n, ss, c - off * r, c - off * r, r)
    m0 = m0.resize((n, n), Image.LANCZOS)
    m1 = m1.resize((n, n), Image.LANCZOS)
    return ImageChops.subtract(m0, m1)


@lru_cache(maxsize=256)
def sphere(r, base, dark, light=None, off=0.30, hi=True):
    """Two-tone vector sphere: dark body, base tone disc shifted to the light, one flat
    highlight. `off` is the terminator offset as a fraction of r."""
    r = int(r)
    n = 2 * r + 4
    body = _disc_mask(n, 1, n / 2, n / 2, r).resize((n, n), Image.LANCZOS)
    im = Image.new("RGBA", (n, n), dark + (255,))
    im.putalpha(body)
    # base tone over everything except the crescent (clipped to the disc!)
    base_im = Image.new("RGBA", (n, n), base + (255,))
    base_im.putalpha(ImageChops.multiply(body, _disc_mask(n, 1, n / 2 - off * r, n / 2 - off * r, r)
                                        .resize((n, n), Image.LANCZOS)))
    im = Image.alpha_composite(im, base_im)
    if hi and light is not None:
        hl = _hl_patch(r, light)
        im = Image.alpha_composite(im, hl)
    return im


@lru_cache(maxsize=64)
def _hl_patch(r, color):
    r = int(r)
    n = 2 * r + 4
    hrx, hry = 0.25 * r, 0.13 * r
    tile = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    ell(d, n / 2 - 0.44 * r, n / 2 - 0.46 * r, hrx, hry, color + (105,))
    tile = tile.rotate(-28, center=(n / 2, n / 2), resample=Image.BICUBIC)
    m = _disc_mask(n, 1, n / 2, n / 2, r).resize((n, n), Image.LANCZOS)
    tile.putalpha(ImageChops.multiply(tile.getchannel("A"), m))
    return tile


# ------------------------------------------------------------------ earth
@lru_cache(maxsize=8)
def _land_mask(r):
    """Land from the repo's Natural Earth asset, orthographically projected (see earthmask.py)."""
    from . import earthmask
    return earthmask.ortho_mask(int(r))


@lru_cache(maxsize=8)
def _rim_mask(r, keep=0.95):
    """Disc mask cut slightly inside the limb: kills the raked coastline fringe of the
    projection without drawing a visible border."""
    r = int(r)
    n = 2 * r + 4
    return _disc_mask(n, _ss(n, n), n / 2, n / 2, r * keep).resize((n, n), Image.LANCZOS)


@lru_cache(maxsize=8)
def earth(r, off=0.26):
    """Flat globe: real coastlines, one land tone, a thin crescent shadow. No gradient, no blur."""
    r = int(r)
    n = 2 * r + 4
    body = _disc_mask(n, 1, n / 2, n / 2, r).resize((n, n), Image.LANCZOS)
    im = Image.new("RGBA", (n, n), OCEAN + (255,))
    im.putalpha(body)
    land = Image.new("RGBA", (n, n), LAND + (255,))
    land.putalpha(ImageChops.multiply(ImageChops.multiply(_land_mask(r), body), _rim_mask(r)))
    im = Image.alpha_composite(im, land)
    sh = Image.new("RGBA", (n, n), (10, 28, 88, 70))
    sh.putalpha(ImageChops.multiply(sh.getchannel("A"), _crescent(r, 0.14)))
    im = Image.alpha_composite(im, sh)
    return im


# ------------------------------------------------------------------ labels / icons
@lru_cache(maxsize=128)
def pill(text, size=58, fg=WHITE, bg=PILL, notch=True, padx=46, pady=30, track=1.0):
    f = D.font(F_PILL, size)
    tw = f.getlength(text) + track * max(0, len(text) - 1)
    h = size + pady * 2
    w = tw + padx * 2
    nw, nh = w + 40, h + (46 if notch else 0)

    def fn(d, k):
        x0, y0 = 20 * k, 20 * k
        d.rounded_rectangle([x0, y0, x0 + w * k, y0 + h * k], radius=(h / 2) * k, fill=bg + (255,))
        if notch:
            cx = (x0 + w * k / 2)
            d.polygon([(cx - 20 * k, y0 + h * k - 2), (cx + 20 * k, y0 + h * k - 2),
                       (cx, y0 + h * k + 34 * k)], fill=bg + (255,))
        x = x0 + padx * k
        for ch in text:
            d.text((x, y0 + h * k / 2), ch, font=D.font(F_PILL, int(size * k)), fill=fg + (255,), anchor="lm")
            x += (D.font(F_PILL, int(size * k)).getlength(ch) + track * k)
    return _mk(nw, nh, 2, fn)


@lru_cache(maxsize=128)
def tracked_label(text, size=30, color=INK, track=6, alpha=255):
    f = D.font(F_LABEL, size)
    w = sum(f.getlength(c) for c in text) + track * (len(text) - 1)
    h = size * 1.6

    def fn(d, k):
        x = 0
        for c in text:
            d.text((x, h * k / 2), c, font=D.font(F_LABEL, int(size * k)), fill=color + (alpha,), anchor="lm")
            x += (D.font(F_LABEL, int(size * k)).getlength(c) + track * k)
    return _mk(w + 4, h, 3, fn)


@lru_cache(maxsize=32)
def pitch(w, h, markings=True):
    """A flat football pitch icon; markings are the icon's own detail, not HUD linework."""
    w, h = int(w), int(h)
    r = max(6, int(h * 0.06))

    def fn(d, k):
        W2, H2 = w * k, h * k
        d.rounded_rectangle([0, 0, W2, H2], radius=r * k, fill=GREEN_DARK + (255,))
        inset = max(3, int(h * 0.035)) * k
        d.rounded_rectangle([inset, inset, W2 - inset, H2 - inset], radius=r * 0.8 * k, fill=GREEN + (255,))
        if not markings:
            return
        lw = max(2, int(h * 0.022)) * k
        pad = max(8, int(h * 0.07)) * k
        box = [pad, pad, W2 - pad, H2 - pad]
        d.rounded_rectangle(box, radius=2 * k, outline=(255, 255, 255, 225), width=int(lw))
        d.line([W2 / 2, pad, W2 / 2, H2 - pad], fill=(255, 255, 255, 225), width=int(lw))
        cr = (H2 - 2 * pad) * 0.16
        d.ellipse([W2 / 2 - cr, H2 / 2 - cr, W2 / 2 + cr, H2 / 2 + cr], outline=(255, 255, 255, 225), width=int(lw))
        bw, bh = (W2 - 2 * pad) * 0.16, (H2 - 2 * pad) * 0.44
        d.rectangle([pad, H2 / 2 - bh / 2, pad + bw, H2 / 2 + bh / 2], outline=(255, 255, 255, 225), width=int(lw))
        d.rectangle([W2 - pad - bw, H2 / 2 - bh / 2, W2 - pad, H2 / 2 + bh / 2], outline=(255, 255, 255, 225), width=int(lw))
    return _mk(w, h, _ss(w, h), fn)


@lru_cache(maxsize=32)
def teaspoon(L, pile=True):
    """Flat teaspoon seen from the side: round bowl left, slim handle right, one dark outline."""
    L = int(L)
    w, h = L, int(L * 0.44)

    def fn(d, k):
        hh = h * k
        bowl_rx, bowl_ry = L * 0.185 * k, h * 0.31 * k
        bcx, bcy = L * 0.205 * k, hh * 0.56
        hx0, hx1 = bcx + bowl_rx * 0.55, L * 0.955 * k
        hy0, hy1 = bcy - hh * 0.02, bcy - hh * 0.075
        ow = max(2.0, hh * 0.028)                       # outline width

        def shape(color, grow=0.0):
            wd = max(2, int(hh * 0.115 + grow * 2))
            d.line([hx0, hy0, hx1, hy1], fill=color, width=wd)
            for (x, y, rx, ry) in ((hx1, hy1, hh * 0.058 + grow, hh * 0.058 + grow),
                                   (bcx, bcy, bowl_rx + grow, bowl_ry + grow)):
                d.ellipse([x - rx, y - ry, x + rx, y + ry], fill=color)

        shape(SPOON_RIM + (255,), ow)                    # outline pass
        shape(SPOON + (255,), 0.0)                       # body
        # bowl inside (a flat shade, sitting low so the rim shows at the top)
        d.ellipse([bcx - bowl_rx * 0.66, bcy - bowl_ry * 0.34, bcx + bowl_rx * 0.66, bcy + bowl_ry * 0.62],
                  fill=(203, 211, 231, 255))
        # single highlight along the handle
        d.line([hx0 + hh * 0.12, hy0 - hh * 0.035, hx1 - hh * 0.10, hy1 - hh * 0.035],
               fill=(248, 251, 255, 255), width=max(2, int(hh * 0.030)))
        if pile:
            for (x, y, rr, col) in ((-0.45, -0.16, 0.20, VIOLET), (0.05, -0.26, 0.16, VIOLET_DARK),
                                    (0.40, -0.08, 0.13, VIOLET_PALE)):
                d.ellipse([bcx + x * bowl_rx - rr * bowl_rx, bcy + y * bowl_ry - rr * bowl_rx,
                           bcx + x * bowl_rx + rr * bowl_rx, bcy + y * bowl_ry + rr * bowl_rx],
                          fill=col + (255,))
    return _mk(w, h, _ss(w, h), fn)


@lru_cache(maxsize=32)
def atom(r=64, sign="plus"):
    """Proton (coral, +) or electron (cyan, −) as a flat chip with a terminator crescent."""
    r = int(r)
    body = sphere(r, CORAL, CORAL_DARK, None, 0.32) if sign == "plus" else sphere(r, CYAN, (86, 176, 214), None, 0.32)
    n = body.width
    d = ImageDraw.Draw(body)
    col = WHITE + (235,)
    bar = r * 0.52
    lw = max(3, int(r * 0.15))
    d.line([n / 2 - bar, n / 2, n / 2 + bar, n / 2], fill=col, width=lw)
    if sign == "plus":
        d.line([n / 2, n / 2 - bar, n / 2, n / 2 + bar], fill=col, width=lw)
    return body


# ------------------------------------------------------------------ space field
def starfield(n=54, seed=11):
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        out.append((float(rng.uniform(30, 1050)), float(rng.uniform(60, 1860)),
                    float(rng.uniform(1.6, 4.6)), int(rng.choice([0, 1, 1, 2]))))
    return out


def band_crest(w, cy, R):
    """y of the top edge of a huge circle of radius R centred at (w/2, cy), per column."""
    xs = np.arange(w, dtype=np.float32) - w / 2
    inside = np.abs(xs) < R
    dx = xs[inside]
    ys = np.full(w, 1e9, np.float32)
    ys[inside] = cy - np.sqrt(R * R - dx * dx)
    return ys


def sky(h=1920, w=1080, top=SKY_TOP, bot=SKY_BOT):
    ys = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    top = np.array(top, np.float32)
    bot = np.array(bot, np.float32)
    arr = top[None, :] + (bot - top)[None, :] * ys
    return np.repeat(arr[:, None, :], w, axis=1).astype(np.float32)


def band_fill(h=1920, w=1080):
    ys = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    top = np.array(BAND_TOP, np.float32)
    bot = np.array(BAND_BOT, np.float32)
    arr = top[None, :] + (bot - top)[None, :] * (ys ** 1.25)
    return np.repeat(arr[:, None, :], w, axis=1).astype(np.float32)


def star_layer(w, h, stars, crest, alpha=1.0):
    """RGBA sprite of the star field, masked by how far the indigo crest has passed each star."""
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for (x, y, r, kind) in stars:
        u = min(1.0, max(0.0, (y - crest[int(min(w - 1, max(0, x)))]) / 240.0)) * alpha
        if u <= 0.02:
            continue
        col = (STAR if kind else STAR_DIM) + (int(230 * u),)
        rr = r * (1.0 if kind else 1.25)
        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=col)
    return lay
