"""Pen-ink look (brand: pen-line engraving on off-white paper, teal accents only).
Post-process on rendered shot frames, so ANY shotlib template / footage gets the look with one storyboard flag:
    "look": "pen"            (top level of storyboard; shots.resolve swaps each shot's frames for pen frames)
Per frame (numpy + OpenCV, CPU):  ink outlines (XDoG on luminance + colour-boundary edges in Lab)
  + cross-hatching by tone (3 screen-space hatch layers, light->dark) + paper grain
  + glow mask (bright cyan/white emissive pixels: fibre pulses, routes, sparks) kept as TEAL ink with soft halo.
Cached per (source shot dir, filter version, size): cache/pen/<shot>_<ver>/. Parallel over frames (AMP_PEN_PROCS, default 3).
CLI: python3 -m amp.pen <src_frames_dir> <out_dir>   |  python3 -m amp.pen --test <img> <out.jpg>"""
import hashlib, json, os, sys, time
from functools import lru_cache
from pathlib import Path
import numpy as np
import cv2

PAPER = np.array([247, 246, 242], np.float32)      # brand paper (RGB)
INK = np.array([28, 30, 34], np.float32)            # near-black ink
TEAL = np.array([30, 150, 156], np.float32)         # brand teal (banner subtitle / cable accents)
PARAMS = {"tone_gamma": 0.85, "lift": 0.18, "h1": 0.34, "h2": 0.55, "h3": 0.75, "spacing": 10, "hatch_ink": 0.7, "stipple": 0.06,
          "edge_k": 1.15, "glow_white": False}
# per-shot override in the storyboard: visual.pen = {"glow_white": true, ...}  (e.g. macro_tunnel: white fibres should glow teal)
VERSION = hashlib.sha1((Path(__file__).read_text()).encode()).hexdigest()[:8]

@lru_cache(maxsize=4)
def _hatch(w, h, sp):
    """Three hatch layers (float 0..1 ink coverage) in screen space + paper grain."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rng = np.random.default_rng(3)
    wob = cv2.GaussianBlur(rng.standard_normal((h, w)).astype(np.float32), (0, 0), 6) * 6   # hand-drawn wobble
    def lines(u, period, width):
        ph = np.mod(u + wob, period); d = np.minimum(ph, period - ph)
        return np.clip(1.0 - (d - width * 0.5) / 0.9, 0, 1)
    l1 = lines(xx + yy, sp * 1.414, 1.1)                 # 45 deg
    l2 = lines(xx - yy, sp * 1.414, 1.1)                 # -45 deg
    l3 = lines(yy * 1.0 + 0.3 * xx, sp * 0.75, 1.0)      # dense near-horizontal
    grain = cv2.GaussianBlur(rng.standard_normal((h, w)).astype(np.float32), (0, 0), 0.8)
    fib = cv2.GaussianBlur(rng.standard_normal((h, w)).astype(np.float32), (0, 0), 14)
    paper = np.clip(1.0 - 0.025 * grain - 0.02 * fib, 0.9, 1.04)
    dots = rng.random((h, w)).astype(np.float32)       # stipple field (static, like printed engraving dots)
    return l1, l2, l3, paper, dots

WC = {"wash": 0.92, "chroma": 0.95, "lift": 0.24, "levels": 5, "pool": 0.35, "line_px": 3, "line_thr": 0.55,
      "hatch_thr": 0.36, "hatch_ink": 0.30, "spacing": 16, "glow_white": False}
# "watercolor" (pen look v2): ink-and-watercolour. Limited-palette wash from the 3D colours (Lab, posterised value, softened chroma)
# multiplied onto paper + edge pooling + static low-frequency paper granulation; bold silhouette ink lines found at half-res
# (thicker, smoother, less flicker); one sparse hatch layer only in deep shadows, inked in a darker tint of the wash
# (much weaker shower-door); teal glow kept. Choose with storyboard "pen_style": "watercolor" (default "ink" = v1).

@lru_cache(maxsize=4)
def _paper_wc(w, h):
    rng = np.random.default_rng(11)
    lo = cv2.GaussianBlur(rng.standard_normal((h, w)).astype(np.float32), (0, 0), 22)
    mid = cv2.GaussianBlur(rng.standard_normal((h, w)).astype(np.float32), (0, 0), 5)
    lo /= lo.std() + 1e-6; mid /= mid.std() + 1e-6
    gran = np.clip(1.0 + 0.06 * lo + 0.022 * mid, 0.8, 1.2)     # pigment density modulation (static, low-freq -> cheap bitrate)
    paper = np.clip(1.0 - 0.012 * mid - 0.012 * lo, 0.95, 1.02)  # paper tone itself: very faint
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    wob = cv2.GaussianBlur(rng.standard_normal((h, w)).astype(np.float32), (0, 0), 8) * 5
    return gran, paper, xx, yy, wob

def stylize_wc(rgb, out_w=None, out_h=None, p=None):
    p = {**WC, **(p or {})}
    W_, H_ = (out_w, out_h) if out_w else (rgb.shape[1], rgb.shape[0])
    hw, hh = W_ // 2, H_ // 2
    sm = cv2.resize(rgb, (hw, hh), interpolation=cv2.INTER_AREA)
    f = sm.astype(np.float32) / 255.0
    # glow (same detector as v1, at half res)
    mx = f.max(2); mn = f.min(2); local = cv2.GaussianBlur(mx, (0, 0), 5)
    cyan = (np.minimum(f[..., 1], f[..., 2]) - f[..., 0])
    glow = np.clip((mx - 0.78) / 0.15, 0, 1) * np.clip((mx - local - 0.04) / 0.12, 0, 1) * np.clip((cyan + 0.15) / 0.2, 0, 1)
    glow = np.maximum(glow, np.clip((mx - 0.9) / 0.08, 0, 1) * np.clip((cyan - 0.05) / 0.1, 0, 1))
    if p["glow_white"]: glow = np.maximum(glow, np.clip((mn - 0.72) / 0.15, 0, 1))
    # flatten colour regions (watercolour shapes)
    flat = cv2.bilateralFilter(sm, 9, 50, 7); flat = cv2.bilateralFilter(flat, 9, 40, 7)
    lab = cv2.cvtColor(flat, cv2.COLOR_RGB2LAB).astype(np.float32)
    L = lab[..., 0] / 255.0; a = lab[..., 1] - 128; b = lab[..., 2] - 128
    n = p["levels"]; q = L * (n - 1); fr = q - np.floor(q)
    Lq = (np.floor(q) + np.clip((fr - 0.5) / 0.25 + 0.5, 0, 1)) / (n - 1)      # soft posterise (steps with smooth edges)
    Lw = p["lift"] + (1 - p["lift"]) * (0.55 * Lq + 0.45 * L)                    # lifted: darkest wash stays mid-dark
    lab_w = np.dstack([Lw * 255, a * p["chroma"] + 128, b * p["chroma"] + 128]).astype(np.float32)
    pig = cv2.cvtColor(np.clip(lab_w, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB).astype(np.float32) / 255.0
    # pigment pooling: darker rims where the wash changes (edge-darkening of real watercolour)
    pb = cv2.GaussianBlur(pig, (0, 0), 4)
    rim = np.clip(np.abs(pig - pb).sum(2) * 3.0, 0, 1)[..., None]
    pig = pig * (1 - p["pool"] * rim)
    # --- ink: bold silhouettes. Lab colour edges + luminance DoG at half res, thresholded, thickened, anti-aliased
    g = cv2.GaussianBlur(lab, (0, 0), 1.0)
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    gm = np.sqrt((gx ** 2 + gy ** 2) @ np.array([1.0, 0.8, 0.8], np.float32))
    e = np.clip((gm / 255.0 - p["line_thr"] * 0.25) / 0.10, 0, 1)
    Ls = g[..., 0] / 255.0
    dog = cv2.GaussianBlur(Ls, (0, 0), 0.8) - cv2.GaussianBlur(Ls, (0, 0), 1.6)
    e = np.maximum(e, np.clip((-dog - 0.012) / 0.02, 0, 1) * 0.8)
    e = e * (1 - np.clip(glow * 1.5, 0, 1))
    k = max(2, int(round(p["line_px"])))                       # kernel at half res -> ~2*line_px px lines at 1080
    sil = np.clip((gm / 255.0 - 0.30) / 0.15, 0, 1)            # strong contrast = object silhouette -> one extra px of weight
    e = np.maximum(cv2.dilate(e, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))),
                   cv2.dilate(sil, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k + 2, k + 2))))
    e = cv2.GaussianBlur(e, (0, 0), 0.8)
    e = np.clip((e - 0.25) / 0.5, 0, 1)
    # --- upsample to output
    up = lambda x: cv2.resize(x, (W_, H_), interpolation=cv2.INTER_CUBIC)
    pig = np.clip(up(pig), 0, 1); e = np.clip(up(e), 0, 1); glow = np.clip(up(glow), 0, 1); Lf = np.clip(up(L), 0, 1)
    gran, paper, xx, yy, wob = _paper_wc(W_, H_)
    paper_rgb = (PAPER / 255.0)[None, None] * paper[..., None]
    dens = np.clip(p["wash"] * gran, 0, 1.2)[..., None]
    wash = paper_rgb * (1 - dens * (1 - pig))                                   # multiply-like pigment on paper
    # --- sparse hatch in deep shadow only, one direction, in a dark tint of the wash (not black)
    sp = p["spacing"]; ph = np.mod(xx + yy + wob, sp * 1.414); d = np.minimum(ph, sp * 1.414 - ph)
    line = np.clip(1.0 - (d - 0.7) / 0.9, 0, 1)
    sh = np.clip((p["hatch_thr"] - Lf) / 0.12, 0, 1)
    hat = (line * sh * p["hatch_ink"])[..., None]
    out = wash * (1 - hat) + (wash * 0.35) * hat
    ink = (INK / 255.0)[None, None]
    out = out * (1 - e[..., None]) + ink * e[..., None]
    halo = cv2.GaussianBlur(glow, (0, 0), 9) * 1.4
    gl_ = np.clip(np.maximum(glow, halo * 0.55), 0, 1)[..., None]
    out = out * (1 - gl_) + (TEAL / 255.0 * 1.15) * gl_
    return np.clip(out * 255, 0, 255).astype(np.uint8)


WC3 = {"wash": 0.95, "chroma": 0.92, "lift": 0.2, "levels": 5, "pool": 0.3, "line_px": 3, "line_thr": 0.55,
       "detail_ink": 0.6, "hatch_thr": 0.3, "hatch_ink": 0.22, "spacing": 16, "glow_white": False, "glow_blob": 0.75, "dilute": 0.35, "glow_cyan": 0.0, "glow_local": 0.045, "glow_core": False}
# "watercolor3" (pen look v3): v2 + (a) hue-preserving wash (RGB ratio, no Lab blue->lavender drift; navy stays navy),
# (b) two line weights: bold black only on silhouettes, interior/detail lines (wave strokes, panel lines) in a dark tint of
# the local wash and thinner, (c) fine static paper tooth instead of the cloudy low-frequency mottle, (d) glow split into thin
# emissive lines (teal ink + halo) and large near-camera blobs (soft teal wash with an ink rim, size clamped),
# (e) neutral bright edges no longer glow (no stray teal outlines), (f) bright speculars/foam kept as clean paper white.

@lru_cache(maxsize=4)
def _paper_wc3(w, h):
    rng = np.random.default_rng(13)
    fine = cv2.GaussianBlur(rng.standard_normal((h, w)).astype(np.float32), (0, 0), 1.1)
    fib = cv2.GaussianBlur(rng.standard_normal((h, w)).astype(np.float32), (0, 0), 3.0)
    lo = cv2.GaussianBlur(rng.standard_normal((h // 8, w // 8)).astype(np.float32), (0, 0), 6)
    fine /= fine.std() + 1e-6; fib /= fib.std() + 1e-6; lo /= lo.std() + 1e-6
    lo = cv2.resize(lo, (w, h), interpolation=cv2.INTER_CUBIC)
    tooth = 0.6 * fine + 0.4 * fib
    gran = np.clip(1.0 + 0.022 * tooth + 0.01 * lo, 0.9, 1.1)     # pigment settles in the paper tooth (fine), almost no clouds
    paper = np.clip(1.0 - 0.008 * tooth, 0.96, 1.02)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    wob = cv2.GaussianBlur(rng.standard_normal((h, w)).astype(np.float32), (0, 0), 8) * 5
    return gran, paper, xx, yy, wob

def stylize_wc3(rgb, out_w=None, out_h=None, p=None):
    p = {**WC3, **(p or {})}
    W_, H_ = (out_w, out_h) if out_w else (rgb.shape[1], rgb.shape[0])
    hw, hh = W_ // 2, H_ // 2
    sm = cv2.resize(rgb, (hw, hh), interpolation=cv2.INTER_AREA)
    f = sm.astype(np.float32) / 255.0
    mx = f.max(2); mn = f.min(2); local = cv2.GaussianBlur(mx, (0, 0), 5)
    cyan = (np.minimum(f[..., 1], f[..., 2]) - f[..., 0])
    lum0 = f @ np.array([0.2126, 0.7152, 0.0722], np.float32); lc = lum0 - cv2.GaussianBlur(lum0, (0, 0), 5)   # luminance local contrast
    # glow: cyan emissive lines brighter than their surroundings (neutral white edges / bright sky excluded), unless glow_white
    loc = np.clip((np.maximum(mx - local, lc) - p["glow_local"]) / 0.08, 0, 1)
    glow = np.clip((mx - 0.72) / 0.15, 0, 1) * loc * np.clip((cyan - p["glow_cyan"]) / 0.12, 0, 1)
    glow = np.maximum(glow, np.clip((mx - 0.85) / 0.1, 0, 1) * np.clip((cyan - 0.15) / 0.1, 0, 1) * np.clip((lc - 0.02) / 0.05, 0, 1))
    if p["glow_white"]: glow = np.maximum(glow, np.clip((mn - 0.72) / 0.15, 0, 1))
    if p["glow_core"]:   # over-exposed white cores of cyan light lines (bloom): white centre, cyan surroundings, thin
        cyl = cv2.GaussianBlur(cyan, (0, 0), 3)
        glow = np.maximum(glow, np.clip((mn - 0.7) / 0.1, 0, 1) * np.clip((cyl - 0.06) / 0.08, 0, 1) * np.clip((lc - 0.05) / 0.08, 0, 1))
    blob = cv2.morphologyEx(glow, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))   # large areas
    thin = np.clip(glow - blob, 0, 1)
    # specular / foam: small, near-white, much brighter than surroundings -> clean paper white
    spec = np.clip((mn - 0.82) / 0.1, 0, 1) * np.clip((mx - local - 0.08) / 0.1, 0, 1) * (1 - glow)
    flat = cv2.bilateralFilter(sm, 9, 50, 7); flat = cv2.bilateralFilter(flat, 9, 40, 7)
    lab = cv2.cvtColor(flat, cv2.COLOR_RGB2LAB).astype(np.float32)
    L = lab[..., 0] / 255.0
    n = p["levels"]; q = L * (n - 1); fr = q - np.floor(q)
    Lq = (np.floor(q) + np.clip((fr - 0.5) / 0.25 + 0.5, 0, 1)) / (n - 1)
    Lw = p["lift"] + (1 - p["lift"]) * (0.55 * Lq + 0.45 * L)
    ff = flat.astype(np.float32) / 255.0
    # hue-preserving value change: scale RGB by the luminance ratio, spill overflow into the other channels (stays the same hue family)
    lum = (0.2126 * ff[..., 0] + 0.7152 * ff[..., 1] + 0.0722 * ff[..., 2])
    r_ = np.minimum(Lw / np.maximum(lum, 0.02), 1.4)[..., None]
    pig = np.clip(ff * r_, 0, 1)
    lp = (0.2126 * pig[..., 0] + 0.7152 * pig[..., 1] + 0.0722 * pig[..., 2])
    pig = np.clip(pig + np.clip(Lw - lp, 0, 1)[..., None] * 0.85, 0, 1)     # still too dark (black/clipped): lift with neutral grey
    add = np.clip(ff + (Lw - lum)[..., None], 0, 1)                         # diluted-pigment version (lift with water, less saturated)
    pig = pig * (1 - p["dilute"]) + add * p["dilute"]
    gray = pig.mean(2, keepdims=True); pig = np.clip(gray + (pig - gray) * p["chroma"], 0, 1)
    pb = cv2.GaussianBlur(pig, (0, 0), 4)
    rim = np.clip(np.abs(pig - pb).sum(2) * 3.0, 0, 1)[..., None]
    pig = pig * (1 - p["pool"] * rim)
    # big glow blobs: soft teal wash (gradient from the 3D brightness), not a flat saturated disc
    tealw = np.array([0.38, 0.8, 0.82], np.float32)[None, None]
    bl = np.clip(cv2.GaussianBlur(blob, (0, 0), 3), 0, 1)[..., None] * p["glow_blob"]
    pig = pig * (1 - bl) + (tealw * (0.75 + 0.25 * f.max(2, keepdims=True))) * bl
    # --- lines
    g = cv2.GaussianBlur(lab, (0, 0), 1.0)
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    gm = np.sqrt((gx ** 2 + gy ** 2) @ np.array([1.0, 0.8, 0.8], np.float32))
    Ls = g[..., 0] / 255.0
    dog = cv2.GaussianBlur(Ls, (0, 0), 0.8) - cv2.GaussianBlur(Ls, (0, 0), 1.6)
    g2 = cv2.GaussianBlur(lab, (0, 0), 2.2)          # silhouettes = boundaries that survive a wide blur (thin strokes do not)
    g2x = cv2.Sobel(g2, cv2.CV_32F, 1, 0, ksize=3); g2y = cv2.Sobel(g2, cv2.CV_32F, 0, 1, ksize=3)
    gm2 = np.sqrt((g2x ** 2 + g2y ** 2) @ np.array([1.0, 0.8, 0.8], np.float32))
    sil = np.clip((gm2 / 255.0 - 0.17) / 0.10, 0, 1)
    # detail lines: dark thin strokes (DoG, single line, not both sides) + medium colour edges that also survive the blur
    det = np.maximum(np.clip((gm / 255.0 - p["line_thr"] * 0.25) / 0.10, 0, 1) * np.clip((gm2 / 255.0 - 0.07) / 0.05, 0, 1),
                     np.clip((-dog - 0.012) / 0.02, 0, 1) * 0.8)
    red = np.clip((f[..., 0] - 0.45) / 0.15, 0, 1) * np.clip((f[..., 0] - np.maximum(f[..., 1], f[..., 2]) - 0.12) / 0.12, 0, 1)
    red = cv2.dilate(red, np.ones((3, 3), np.uint8))       # thin saturated red details (hull stripe) are not inked over
    sup = (1 - np.clip(thin * 1.5, 0, 1)) * (1 - 0.85 * red)
    det = det * sup * (1 - spec); sil = sil * sup
    # blob rim: ink outline around large glow areas
    rimb = np.clip(cv2.dilate(blob, np.ones((3, 3), np.uint8)) - cv2.erode(blob, np.ones((3, 3), np.uint8)), 0, 1)
    k = max(2, int(round(p["line_px"])))
    sil = cv2.dilate(np.maximum(sil, rimb * 0.9), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k + 2, k + 2)))
    det = cv2.dilate(det, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k - 1, k - 1)))
    sil = np.clip((cv2.GaussianBlur(sil, (0, 0), 0.8) - 0.25) / 0.5, 0, 1)
    det = np.clip((cv2.GaussianBlur(det, (0, 0), 0.7) - 0.3) / 0.45, 0, 1)
    up = lambda x: cv2.resize(x, (W_, H_), interpolation=cv2.INTER_CUBIC)
    pig = np.clip(up(pig), 0, 1); sil = np.clip(up(sil), 0, 1); det = np.clip(up(det), 0, 1)
    thin = np.clip(up(thin), 0, 1); spec = np.clip(up(spec), 0, 1); Lf = np.clip(up(L), 0, 1)
    gran, paper, xx, yy, wob = _paper_wc3(W_, H_)
    paper_rgb = (PAPER / 255.0)[None, None] * paper[..., None]
    dens = np.clip(p["wash"] * (gran - 1) * 1.0 + p["wash"], 0, 1.2)[..., None]
    wash = paper_rgb * (1 - dens * (1 - pig))
    sp = p["spacing"]; ph = np.mod(xx + yy + wob, sp * 1.414); d = np.minimum(ph, sp * 1.414 - ph)
    line = np.clip(1.0 - (d - 0.7) / 0.9, 0, 1)
    sh = np.clip((p["hatch_thr"] - Lf) / 0.12, 0, 1)
    hat = (line * sh * p["hatch_ink"])[..., None]
    out = wash * (1 - hat) + (wash * 0.35) * hat
    sp_ = spec[..., None]; out = out * (1 - sp_) + paper_rgb * sp_
    dk = (wash * 0.42 + (INK / 255.0)[None, None] * 0.2)          # detail ink: dark tint of the local wash
    da = (det * p["detail_ink"])[..., None]
    out = out * (1 - da) + dk * da
    ink = (INK / 255.0)[None, None]
    out = out * (1 - sil[..., None]) + ink * sil[..., None]
    halo = cv2.GaussianBlur(thin, (0, 0), 9) * 1.4
    gl_ = np.clip(np.maximum(thin, halo * 0.55), 0, 1)[..., None]
    out = out * (1 - gl_) + (TEAL / 255.0 * 1.15) * gl_
    return np.clip(out * 255, 0, 255).astype(np.uint8)

def stylize(rgb, out_w=None, out_h=None, p=None):
    """rgb uint8 HxWx3 -> pen-look uint8 (out_h x out_w x 3). p["style"] == "watercolor" -> v2 ink + wash."""
    if (p or {}).get("style") == "watercolor3":
        return stylize_wc3(rgb, out_w, out_h, {k: v for k, v in p.items() if k != "style"})
    if (p or {}).get("style") == "watercolor":
        return stylize_wc(rgb, out_w, out_h, {k: v for k, v in p.items() if k != "style"})
    p = {**PARAMS, **(p or {})}
    if out_w and (rgb.shape[1], rgb.shape[0]) != (out_w, out_h):
        rgb = cv2.resize(rgb, (out_w, out_h), interpolation=cv2.INTER_CUBIC)
    h, w = rgb.shape[:2]; f = rgb.astype(np.float32) / 255.0
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    L = lab[..., 0] / 255.0
    # --- glow: bright, cyan-ish or white emissive pixels with higher brightness than surroundings
    mx = f.max(2); mn = f.min(2); local = cv2.GaussianBlur(mx, (0, 0), 9)
    cyan = (np.minimum(f[..., 1], f[..., 2]) - f[..., 0])
    glow = np.clip((mx - 0.78) / 0.15, 0, 1) * np.clip((mx - local - 0.04) / 0.12, 0, 1) * np.clip((cyan + 0.15) / 0.2, 0, 1)
    glow = np.maximum(glow, np.clip((mx - 0.9) / 0.08, 0, 1) * np.clip((cyan - 0.05) / 0.1, 0, 1))
    if p["glow_white"]: glow = np.maximum(glow, np.clip((mn - 0.72) / 0.15, 0, 1))
    halo = cv2.GaussianBlur(glow, (0, 0), 7) * 1.6
    # --- tone -> darkness (lifted so mid-tone water/sky stay mostly paper)
    sm = cv2.bilateralFilter((L * 255).astype(np.uint8), 7, 40, 7).astype(np.float32) / 255.0
    dark = np.clip((1.0 - sm) ** p["tone_gamma"] - p["lift"], 0, 1) / (1 - p["lift"])
    l1, l2, l3, paper, dots = _hatch(w, h, p["spacing"])
    def step(x, t): return np.clip((x - t) / 0.06, 0, 1)
    hatch = np.maximum.reduce([l1 * step(dark, p["h1"]), l2 * step(dark, p["h2"]), l3 * step(dark, p["h3"])]) * p["hatch_ink"]
    stip = (dots < np.clip(dark, 0, p["h1"] + 0.05) * p["stipple"]).astype(np.float32) * 0.8   # light tones: sparse dots
    hatch = np.maximum(hatch, stip)
    # --- outlines: XDoG on luminance + Lab colour edges (sand vs water have similar L but different hue)
    g1 = cv2.GaussianBlur(sm, (0, 0), 1.0); g2 = cv2.GaussianBlur(sm, (0, 0), 1.6)
    dog = g1 - 0.98 * g2
    e_lum = np.clip((-dog - 0.004) / 0.012, 0, 1)
    ab = cv2.GaussianBlur(lab[..., 1:], (0, 0), 1.2)
    gx = cv2.Sobel(ab, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(ab, cv2.CV_32F, 0, 1, ksize=3)
    gl = cv2.Sobel(g1 * 255, cv2.CV_32F, 1, 0, ksize=3) ** 2 + cv2.Sobel(g1 * 255, cv2.CV_32F, 0, 1, ksize=3) ** 2
    gmag = np.sqrt((gx ** 2 + gy ** 2).sum(2) + gl)
    e_col = np.clip((gmag - 60) / 80, 0, 1)
    edges = np.clip(np.maximum(e_lum, e_col) * p["edge_k"], 0, 1)
    edges = cv2.GaussianBlur(cv2.dilate(edges, np.ones((2, 2), np.uint8)), (0, 0), 0.7)
    ink = np.clip(np.maximum(edges, hatch) * (1 - np.clip(halo, 0, 1)), 0, 1)
    out = PAPER[None, None] * paper[..., None]
    out = out * (1 - ink[..., None]) + INK * ink[..., None]
    gl_ = np.clip(np.maximum(glow, halo * 0.55), 0, 1)[..., None]
    out = out * (1 - gl_) + TEAL * gl_
    return np.clip(out, 0, 255).astype(np.uint8)

def _one(args):
    src, dst, w, h, prm = args
    if os.path.exists(dst): return   # resumable after an interrupted run
    rgb = cv2.cvtColor(cv2.imread(src), cv2.COLOR_BGR2RGB)
    cv2.imwrite(dst + ".part.jpg", cv2.cvtColor(stylize(rgb, w, h, prm), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])
    os.replace(dst + ".part.jpg", dst)

def cached(src_dir, cache_root, w=1080, h=1920, params=None, procs=None, cpus=None):
    """Pen frames for a shot frame dir; returns (out_dir, hit, seconds). Key = source dir + filter code version + size + params."""
    src_dir = Path(src_dir); pk = hashlib.sha1(json.dumps(params or {}, sort_keys=True).encode()).hexdigest()[:6]
    out = Path(cache_root) / f"{src_dir.name}_{VERSION}_{pk}_{w}x{h}"
    done = out / "pen.json"
    if done.exists(): return out, True, 0.0
    out.mkdir(parents=True, exist_ok=True); t0 = time.time()
    files = sorted(src_dir.glob("*.jpg")) or sorted(src_dir.glob("*.png"))
    jobs = [(str(f), str(out / (f.stem + ".jpg")), w, h, params or {}) for f in files]
    cpus = cpus if cpus is not None else os.environ.get("AMP_CPUS", "0-2")
    if cpus:   # same 3-core pin as the shot renderer; children inherit it (and nice 19 from make_episode)
        a, _, b = cpus.partition("-"); os.sched_setaffinity(0, set(range(int(a), int(b or a) + 1)))
    procs = int(procs or os.environ.get("AMP_PEN_PROCS", "3"))
    cv2.setNumThreads(1)
    if procs > 1:
        from multiprocessing import get_context
        with get_context("fork").Pool(procs) as pool: list(pool.imap_unordered(_one, jobs, chunksize=4))
    else:
        for j in jobs: _one(j)
    dt = round(time.time() - t0, 2)
    done.write_text(json.dumps({"src": str(src_dir), "frames": len(jobs), "version": VERSION, "params": params or {}, "seconds": dt, "s_per_frame": round(dt / max(1, len(jobs)), 4)}))
    return out, False, dt

if __name__ == "__main__":
    if sys.argv[1] == "--test":
        im = cv2.cvtColor(cv2.imread(sys.argv[2]), cv2.COLOR_BGR2RGB); t = time.time(); o = stylize(im, 1080, 1920)
        print(f"{time.time() - t:.3f}s"); cv2.imwrite(sys.argv[3], cv2.cvtColor(o, cv2.COLOR_RGB2BGR))
    else:
        print(cached(sys.argv[1], Path(sys.argv[2]).parent))
