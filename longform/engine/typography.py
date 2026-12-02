#!/usr/bin/env python3
"""typography - the long form's type, baked once and measured where it lands.

(Was `v2_type`; promoted to the shared engine in v3.  `v2_type.py` re-exports
this module, so the v2 film and its proof script keep working unchanged.)

`lf_pro.put` re-blurs both shadow layers on every call, which is right for a
still and too slow for 2,700 frames.  Here a run of type is baked **once** into
one RGBA sprite (glyph + contact shadow + soft drop, all four edges padded so a
drop is never clipped).  A frame then costs one masked paste per string.

Two things the sheet asked for and this module owns:

  strength   a third, wider shadow tier (`heavy=True`) plus `plate()` - a soft
             dark backplate that follows the type box - for words that land on
             bright ground such as the Sahara in the globe frames.
  evidence   every paste samples the frame *under the glyphs before it draws*
             and records p50/p90 background luminance and the resulting
             contrast, so the gate measures the picture, not the token colour.

    python3 v2_type.py          # probe sheet -> build/v2f/type_probe.png
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import lf_pro as PT
import lf_tokens as LT

HERE = Path(__file__).resolve().parent
W, H = LT.W, LT.H

GOLD = PT.GOLD
WHITE = (255, 255, 255)
INK = (240, 244, 250)
SUB = (204, 212, 222)
SUB_DIM = (150, 158, 170)
ORANGE = PT.ORANGE

# shadow tiers: (dy, blur, alpha).  `soft` is the sheet's 2-layer look, `heavy`
# is what a number needs on sunlit sand: a tight contact, a mid, and a wide soft.
SH_SOFT = ((2.0, 3.0, 0.50), (6.0, 9.0, 0.55))
SH_HEAVY = ((2.0, 2.0, 0.55), (5.0, 7.0, 0.55), (11.0, 22.0, 0.55))
SH_TIGHT = ((1.5, 2.0, 0.45), (4.0, 6.0, 0.45))

_CACHE: dict = {}


def _pad_of(sh) -> tuple:
    px = py = 2
    for dy, blur, _a in sh:
        k = int(math.ceil(blur * 2.2 + abs(dy) + 3))
        px, py = max(px, k), max(py, k)
    return px, py


def baked(s: str, size: int, color, weight: str, track: float, stroke: float,
          shadow, alpha: float = 1.0):
    """One run of type, shadows included, as (RGBA bitmap, dx, dy, glyph box)."""
    key = (s, size, tuple(color), weight, round(track, 4), round(stroke, 2),
           tuple(shadow), round(alpha, 3))
    hit = _CACHE.get(key)
    if hit is not None:
        return hit
    sp = PT.sprite(s, size, color, weight, track, stroke, alpha)
    px, py = _pad_of(shadow)
    cw, ch = sp.w + 2 * px, sp.h + 2 * py
    canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    mask = sp.img.split()[3]
    for dy, blur, a in shadow:
        if a <= 0:
            continue
        m = mask.filter(ImageFilter.GaussianBlur(blur))
        if a < 0.999:
            m = m.point(lambda v, k=a: int(v * k))
        layer = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        black = Image.new("RGBA", sp.img.size, (0, 0, 0, 255))
        layer.paste(black, (px, py + int(round(dy))), m)
        canvas = Image.alpha_composite(canvas, layer)
    glyph = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    glyph.paste(sp.img, (px, py))
    canvas = Image.alpha_composite(canvas, glyph)
    # the glyph's own extent, in canvas coordinates (for the background sample)
    bb = mask.getbbox() or (0, 0, sp.w, sp.h)
    gbox = (px + bb[0], py + bb[1], px + bb[2], py + bb[3])
    out = (canvas, sp.dx - px, sp.dy - py, gbox)
    _CACHE[key] = out
    return out


def tw(s: str, size: int, weight="800", track=0.0) -> float:
    return PT.tw(s, size, weight, track)


def _rel_lum(c) -> float:
    def ch(v):
        v = v / 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(c[0]) + 0.7152 * ch(c[1]) + 0.0722 * ch(c[2])


def contrast_vs(color, lum: float) -> float:
    """Contrast between an ink and a measured background luminance (0-255)."""
    lb = lum / 255.0
    lb = lb / 12.92 if lb <= 0.04045 else ((lb + 0.055) / 1.055) ** 2.4
    la = _rel_lum(color)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def put(frame: Image.Image, s: str, xy, *, size, color=WHITE, weight="800",
        track=0.0, stroke=0.0, anchor="ls", alpha=1.0, shadow=SH_HEAVY,
        tag="type", rec=None, measure=True, track_id=None) -> tuple:
    """Paste one run of type; when `rec` is given, record where and on what."""
    if not s or alpha <= 0.004:
        return (0, 0, 0, 0)
    img, dx, dy, gbox = baked(s, size, color, weight, track, stroke, shadow, 1.0)
    x, y = xy
    if anchor[0] == "m":
        x -= tw(s, size, weight, track) / 2
    elif anchor[0] == "r":
        x -= tw(s, size, weight, track)
    px, py = int(round(x)) + dx, int(round(y)) + dy
    # -- measure the ground the glyphs will sit on -------------------------
    if rec is not None and measure and alpha >= 0.15:
        gx0, gy0 = px + gbox[0], py + gbox[1]
        gx1, gy1 = px + gbox[2], py + gbox[3]
        gx0, gy0 = max(0, gx0), max(0, gy0)
        gx1, gy1 = min(W, gx1), min(H, gy1)
        if gx1 > gx0 and gy1 > gy0:
            sub = np.asarray(frame.crop((gx0, gy0, gx1, gy1)), np.float32)
            lum = sub[..., 0] * 0.2126 + sub[..., 1] * 0.7152 + sub[..., 2] * 0.0722
            p50, p90 = float(np.percentile(lum, 50)), float(np.percentile(lum, 90))
            c50 = contrast_vs(color, p50)
            c90 = contrast_vs(color, p90)
            rec.append(dict(tag=tag, text=s, track=track_id,
                            box=[int(px + gbox[0]), int(py + gbox[1]),
                                 int(px + gbox[2]), int(py + gbox[3])],
                            color=[int(v) for v in color], bg_p50=round(p50, 1),
                            bg_p90=round(p90, 1), contrast=round(min(c50, c90), 2),
                            alpha=round(alpha, 3)))
    mask = img.split()[3]
    if alpha < 0.999:
        mask = mask.point(lambda v: int(v * alpha))
    frame.paste(img.convert("RGB"), (px, py), mask)
    return (px, py, px + img.size[0], py + img.size[1])


def plate(frame: Image.Image, box, strength=0.45, feather=48, radius=0,
          mult=None) -> np.ndarray:
    """A soft dark backplate: the sheet's answer to type on bright ground.

    Returns the multiplier map it used so a scene can fold it into its static
    scrim stack instead of paying for it every frame.
    """
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    if radius:
        d.rounded_rectangle([int(v) for v in box], int(radius), fill=255)
    else:
        d.rectangle([int(v) for v in box], fill=255)
    if feather:
        m = m.filter(ImageFilter.GaussianBlur(feather))
    k = np.asarray(m, np.float32) / 255.0 * strength
    a = np.asarray(frame, np.float32)
    frame.paste(Image.fromarray(np.clip(a * (1 - k)[:, :, None], 0, 255).astype(np.uint8)))
    return (1.0 - k)


def plate_tile(img: Image.Image, box, strength=0.5, feather=26) -> None:
    """`plate` for one label: the blur happens in the label's own tile only."""
    from PIL import ImageDraw as _D
    x0, y0, x1, y1 = [int(v) for v in box]
    pad = int(feather * 3)
    tx0, ty0 = max(0, x0 - pad), max(0, y0 - pad)
    tx1, ty1 = min(W, x1 + pad), min(H, y1 + pad)
    m = Image.new("L", (tx1 - tx0, ty1 - ty0), 0)
    _D.Draw(m).rectangle([x0 - tx0, y0 - ty0, x1 - tx0, y1 - ty0], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(feather))
    k = np.asarray(m, np.float32) / 255.0 * strength
    sub = np.asarray(img.crop((tx0, ty0, tx1, ty1)), np.float32)
    img.paste(Image.fromarray(np.clip(sub * (1 - k)[:, :, None], 0, 255).astype(np.uint8)),
              (tx0, ty0))


def scrim_map(boxes, strength=0.5, feather=140) -> np.ndarray:
    """The same darkening as a reusable multiplier map (1.0 = untouched)."""
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    for box in boxes:
        d.rectangle([int(v) for v in box], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(feather))
    k = np.asarray(m, np.float32) / 255.0 * strength
    return (1.0 - k).astype(np.float32)


def band(x0, x1, strength=0.4, feather=80) -> np.ndarray:
    """A vertical darkening band (the column the mirrored axis numbers stand in)."""
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).rectangle([int(x0), 0, int(x1), H], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(feather))
    k = np.asarray(m, np.float32) / 255.0 * strength
    return (1.0 - k).astype(np.float32)


def radial(radius=1100, strength=0.18, cx=W / 2, cy=H / 2) -> np.ndarray:
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rr = np.sqrt(((xx - cx) / radius) ** 2 + ((yy - cy) / radius) ** 2)
    k = np.clip(1.0 - rr, 0, 1) ** 1.4 * strength
    return (1.0 - k).astype(np.float32)


def blur_bg(img: Image.Image, sigma: float) -> Image.Image:
    """Depth of field for a background plate: the sheet's 'blur up the globe'."""
    if sigma <= 0:
        return img
    return img.filter(ImageFilter.GaussianBlur(sigma))


def alpha_fade(t: float, t_in: float, dur: float = 0.45) -> float:
    if t < t_in:
        return 0.0
    return float(min(1.0, (t - t_in) / max(1e-6, dur)))


def ease(u: float) -> float:
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def probe() -> int:
    out = HERE / "build" / "v2f" / "type_probe.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    frame = Image.new("RGB", (W, H), (26, 30, 34))
    # a bright strip, like sunlit sand, to prove the heavy tier reads on it
    ImageDraw.Draw(frame).rectangle([0, 540, W, 760], fill=(196, 176, 142))
    rec = []
    put(frame, "Ranking on bright ground", (96, 300), size=96, color=WHITE, rec=rec)
    put(frame, "$32,856", (1824, 600), size=84, color=WHITE, anchor="rs", rec=rec)
    put(frame, "$10k", (1824, 700), size=54, color=SUB, weight="600", anchor="rs",
        shadow=SH_SOFT, rec=rec)
    put(frame, "Libya", (520, 600), size=54, color=GOLD, rec=rec)
    frame.save(out)
    print(out, "records", len(rec))
    for r in rec:
        print(f"  {r['tag']:8s} {r['text'][:22]:24s} p50 {r['bg_p50']:6.1f} p90 {r['bg_p90']:6.1f} "
              f"contrast {r['contrast']:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(probe())
