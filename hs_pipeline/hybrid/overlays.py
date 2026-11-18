"""2D overlays drawn ON TOP of real stock footage (house vector language).

  scan_wipe(out, inc, u)   the brand's cyan scan line: rows above the line are
                           the outgoing layer, below it the incoming one, with
                           a soft glow band riding the boundary.
  signal_burst(img, u)     a scope trace: baseline + ticks, a burst envelope
                           that rises with u, expanding wave fronts, mono label.
  note(img, text)          a small ivory mono line at the top (source / honesty).
  vignette(img)            soft edge + bottom fade so burnt captions and the
                           Shorts UI stay legible over a bright photo.

Everything is drawn on a 2x layer and downsampled, so lines stay crisp at
1080x1920 without a supersampled full-frame buffer.
"""
from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from overlay_qc.config import OverlayConfig
from overlay_qc.labels import font

IVORY = (237, 230, 211)
CYAN = (67, 232, 255)
AMBER = (255, 176, 31)
GROUND = (10, 16, 32)


def _hex(c, d=(255, 255, 255)):
    if not c:
        return d
    c = c.lstrip("#")
    try:
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    except Exception:
        return d


def palette(style: dict) -> dict:
    s = style or {}
    return {"line": _hex(s.get("line"), IVORY), "air": _hex(s.get("air"), CYAN),
            "fuel": _hex(s.get("fuel"), AMBER), "ground": _hex(s.get("ground"), GROUND)}


def scan_wipe(a: Image.Image, b: Image.Image, u: float, W: int, H: int, style: dict | None = None) -> Image.Image:
    """u: 0 = all ``a``, 1 = all ``b``; the boundary sweeps top -> bottom."""
    u = min(1.0, max(0.0, u))
    y = int(round(u * H))
    out = a.copy()
    if y > 0:
        out.paste(b.crop((0, 0, W, y)), (0, 0))
    if 0 < y < H:
        col = palette(style)["air"]
        band_h = max(6, int(0.012 * H))
        glow = Image.new("RGBA", (W, band_h * 7), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        for i in range(7):
            al = [118, 96, 74, 54, 36, 22, 12][i]
            yy = band_h * 3 + (i - 3) * band_h
            gd.rectangle([0, yy, W, yy + band_h], fill=col + (al,))
        glow = glow.filter(ImageFilter.GaussianBlur(radius=max(2, int(0.004 * H))))
        out = out.convert("RGBA")
        out.alpha_composite(glow, (0, max(0, y - band_h * 3)))
        d = ImageDraw.Draw(out)
        d.rectangle([0, y - max(1, int(0.0012 * H)), W, y + max(1, int(0.0012 * H))], fill=col + (255,))
        out = out.convert("RGB")
    return out


def _burst_wave(u: float, W: int, n: int = 260) -> list[tuple[float, float]]:
    """Scope trace points (x px, y px relative to the baseline, negative = up)."""
    pts = []
    amp = 0.0
    if u > 0.02:
        amp = min(1.0, (u - 0.02) / 0.35)             # 0.44 s rise
        if u > 0.72:
            amp *= max(0.55, 1.0 - (u - 0.72) / 0.55)  # settles, never flat-lines
    for i in range(n):
        x = i / (n - 1)
        base = 0.06 * math.sin(x * 34 + u * 6)        # idle hum
        spike = math.exp(-((x - 0.5) ** 2) / (2 * 0.011 ** 2))
        spikes = sum(math.exp(-((x - c) ** 2) / (2 * 0.004 ** 2)) * a
                     for c, a in ((0.36, 0.35), (0.64, 0.28)))
        noise = 0.03 * math.sin(x * 210 + u * 21)
        pts.append((x * W, -(base + amp * (spike + spikes) + noise) * W * 0.09))
    return pts


def signal_burst(img: Image.Image, u: float, W: int, H: int, style: dict | None = None,
                 label: str | None = "SIGNAL BURST", cy: float = 0.40, alpha: float = 1.0) -> Image.Image:
    """Scope trace panel over the middle of the stock shot (u drives the burst).

    Drawn in a band panel at 2x (not the whole frame), so a 1080x1920 frame
    costs ~2 ms instead of a full-frame supersample + blur.
    """
    if alpha <= 0:
        return img
    pal = palette(style)
    ss = 2
    y0f, y1f = cy - 0.13, cy + 0.20
    band_h = int((y1f - y0f) * H)
    panel = Image.new("RGBA", (W * ss, band_h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(panel)
    lw = max(2, int(0.0034 * W * ss))
    x0, x1 = 0.09 * W * ss, 0.91 * W * ss
    base_y = (cy - y0f) * H * ss
    span = x1 - x0
    d.line([x0, base_y, x1, base_y], fill=pal["line"] + (70,), width=max(1, lw // 2))
    for i in range(11):
        x = x0 + span * i / 10
        hgt = (0.010 if i % 5 else 0.019) * W * ss
        d.line([x, base_y - hgt, x, base_y + hgt], fill=pal["line"] + (60,), width=max(1, lw // 3))
    pts = [(x0 + (px / W) * span, base_y + py * ss * (W / W) * (H / H)) for px, py in _burst_wave(u, W)]
    glow = Image.new("RGBA", panel.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).line(pts, fill=pal["air"] + (110,), width=lw * 3, joint="curve")
    panel.alpha_composite(glow.filter(ImageFilter.GaussianBlur(radius=0.006 * W * ss)))
    d = ImageDraw.Draw(panel)
    d.line(pts, fill=pal["air"] + (255,), width=lw, joint="curve")
    if u > 0.05:
        cx, cyy = x0 + span * 0.5, base_y
        for k in range(3):
            ph = (u * 1.6 + k / 3.0) % 1.0
            r = ph * 0.26 * W * ss
            a = int(120 * (1 - ph) * min(1.0, (u - 0.05) / 0.2))
            if a > 4:
                d.arc([cx - r, cyy - r, cx + r, cyy + r], start=200, end=340, fill=pal["air"] + (a,),
                      width=max(1, lw // 2))
    panel = panel.resize((W, band_h), Image.LANCZOS)
    if label:
        fpx = int(0.030 * W)
        f = font(fpx, OverlayConfig().font_candidates)
        d2 = ImageDraw.Draw(panel)
        tw = d2.textlength(label, font=f)
        ty = (base_y / ss) + 0.050 * W
        padx, pady = fpx * 0.55, fpx * 0.34
        d2.rounded_rectangle([(W - tw) / 2 - padx, ty - pady, (W + tw) / 2 + padx, ty + fpx * 1.05 + pady],
                             radius=fpx * 0.32, fill=(6, 10, 20, 165))
        d2.text(((W - tw) / 2 + max(1, fpx // 22), ty + max(1, fpx // 22)), label, font=f, fill=(0, 0, 0, 190))
        d2.text(((W - tw) / 2, ty), label, font=f, fill=pal["line"] + (245,))
    if alpha < 1:
        panel.putalpha(panel.getchannel("A").point(lambda v: int(v * alpha)))
    base = img.convert("RGBA")
    base.alpha_composite(panel, (0, int(y0f * H)))
    return base.convert("RGB")


def note(img: Image.Image, text: str, W: int, H: int, style: dict | None = None, y: float = 0.075,
         max_w: float = 0.86) -> Image.Image:
    """Small ivory mono source/honesty line at the top (never in the caption band)."""
    if not text:
        return img
    pal = palette(style)
    base = img.convert("RGBA")
    fpx = int(0.0245 * W)
    cfg = OverlayConfig()
    f = font(fpx, cfg.font_candidates)
    lines, cur = [], ""
    for w in text.split():
        trial = (cur + " " + w).strip()
        if base.width and ImageDraw.Draw(base).textlength(trial, font=f) > max_w * W and cur:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    if cur:
        lines.append(cur)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    yy = y * H
    widest = max(d.textlength(l, font=f) for l in lines)
    d.rounded_rectangle([(W - widest) / 2 - fpx * 0.55, yy - fpx * 0.35,
                         (W + widest) / 2 + fpx * 0.55, yy + fpx * 1.15 + (len(lines) - 1) * fpx * 1.35 + fpx * 0.2],
                        radius=fpx * 0.35, fill=(6, 10, 20, 120))
    for line in lines:
        tw = d.textlength(line, font=f)
        d.text(((W - tw) / 2 + max(1, fpx // 16), yy + max(1, fpx // 16)), line, font=f, fill=(0, 0, 0, 170))
        d.text(((W - tw) / 2, yy), line, font=f, fill=pal["line"] + (225,))
        yy += fpx * 1.35
    base.alpha_composite(lay)
    return base.convert("RGB")


_VIG = {}


def vignette(img: Image.Image, W: int, H: int) -> Image.Image:
    """Edge darkening + bottom fade: bright stock photos must not fight the
    burnt captions or the phone UI."""
    key = (W, H)
    if key in _VIG:
        base = img.convert("RGBA")
        base.alpha_composite(_VIG[key])
        return base.convert("RGB")
    ys = np.arange(H) / H
    xs = np.arange(W) / W
    vy = np.clip((ys - 0.78) / 0.22, 0, 1) ** 1.5 * 0.45
    vt = np.clip((0.10 - ys) / 0.10, 0, 1) ** 1.5 * 0.22
    vx = (np.abs(xs - 0.5) * 2) ** 2.2 * 0.16
    a = np.clip(vy + vt, 0, 0.55)[:, None] + vx[None, :] * 0.5
    rgba = np.zeros((H, W, 4), np.uint8)
    rgba[..., 0], rgba[..., 1], rgba[..., 2] = 6, 10, 20
    rgba[..., 3] = (np.clip(a, 0, 0.6) * 255).astype(np.uint8)
    _VIG[key] = Image.fromarray(rgba, "RGBA")
    base = img.convert("RGBA")
    base.alpha_composite(_VIG[key])
    return base.convert("RGB")
