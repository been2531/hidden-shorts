#!/usr/bin/env python3
"""motion_layers - the shared moving parts every scene template draws with.

The v2 film baked its overlays into the plate, so a road network was either
there or not and a pin appeared on the cut.  The five things this module owns
are the ones that make a frame read as *happening*:

  camera     `crop_zoom` / `sat_to_screen` - a plate crop at a time t, and the
             projection that keeps a lon/lat glued to the ground under it.
  routes     `draw_routes` - a road network revealed along its own arc length
             (`draw_progress`), shadow + gold bleed + core, one tile per frame.
  pins       `draw_pins` - a sequential pop-in: each pin scales past 1 and
             settles, its ring expands once, its centre dot lands last.
  numbers    `count_value` / `fmt_count` - a figure that counts up on an
             ease-out curve and stops exactly on the printed value.
  contrast   `scrim_stack` / `plate_tile` - the static multiplier stack and the
             soft backplate that keep type >= 4.5:1 on whatever ground it lands.

Nothing here knows an episode.  Everything takes numbers and returns pixels.
"""
from __future__ import annotations

import math

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import lf_tokens as LT
from engine.typography import (GOLD, band, plate_tile, radial, scrim_map)  # noqa: F401

W, H = LT.W, LT.H


# ------------------------------------------------------------------- timing ---
def clamp01(u: float) -> float:
    return 0.0 if u < 0 else (1.0 if u > 1 else u)


def ease(u: float) -> float:
    u = clamp01(u)
    return u * u * (3 - 2 * u)


def ease_out(u: float) -> float:
    """Fast start, long settle - the curve a counter and a pin pop both use."""
    u = clamp01(u)
    return 1 - (1 - u) ** 3


def ease_out_back(u: float, k: float = 1.32) -> float:
    """Pin pop: overshoots 1, then settles on it."""
    u = clamp01(u)
    v = u - 1
    return 1 + v * v * ((k + 1) * v + k)


def fade(t: float, t_in: float, dur: float = 0.45) -> float:
    if t < t_in:
        return 0.0
    return float(min(1.0, (t - t_in) / max(1e-6, dur)))


# ------------------------------------------------------------------- camera ---
def crop_zoom(src: Image.Image, z: float, cx: float = 0.5, cy: float = 0.5,
              size=(W, H)) -> np.ndarray:
    """Crop a window of the plate at zoom z around (cx, cy) and fit the screen."""
    w, h = src.size
    tw, th = size
    cw, ch = w / max(1e-6, z), h / max(1e-6, z)
    x0 = min(max(0.0, cx * w - cw / 2), w - cw)
    y0 = min(max(0.0, cy * h - ch / 2), h - ch)
    a = np.asarray(src.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))))
    interp = cv2.INTER_AREA if cw / tw > 1.6 else cv2.INTER_LINEAR
    return cv2.resize(a, (tw, th), interpolation=interp)


def page_to_screen(px: float, py: float, plate_size, z: float, cx: float, cy: float):
    """A page point (1x plate coords) -> screen px for a `crop_zoom` crop."""
    w, h = plate_size
    cw, ch = w / z, h / z
    x0 = min(max(0.0, cx * w - cw / 2), w - cw)
    y0 = min(max(0.0, cy * h - ch / 2), h - ch)
    return (px * 2 - x0) * (W / cw), (py * 2 - y0) * (H / ch)


def sat_to_screen(plate, z: float, cx: float, cy: float, lon: float, lat: float):
    """lon/lat -> screen px for a SatPlate crop made with `crop_zoom`."""
    from lf_sat import SatPlate  # noqa: F401  (typing only)
    px, py = plate.to_page(lon, lat)
    return page_to_screen(px, py, plate.plate.size, z, cx, cy)


# -------------------------------------------------------------------- scrim ---
_STACK: dict = {}


def stack(*maps):
    out = None
    for m in maps:
        if m is None:
            continue
        out = m if out is None else out * m
    return out


def apply_mult(arr: np.ndarray, mult) -> np.ndarray:
    """One fixed-point multiply: a scene's whole static scrim stack in one pass."""
    if mult is None:
        return arr
    key = id(mult)
    hit = _STACK.get(key)
    if hit is None or hit[0] is not mult:
        m = mult
        if m.ndim == 2:
            m = m[:, :, None]
        if m.shape[2] == 1:
            m = np.repeat(m, 3, axis=2)
        hit = (mult, np.ascontiguousarray(np.clip(m * 255.0, 0, 255).astype(np.uint8)))
        _STACK[key] = hit
    return cv2.multiply(arr, hit[1], scale=1.0 / 255.0)


def bottom_gradient(y0: float, strength: float, p: float = 1.35) -> np.ndarray:
    yy = np.arange(H, dtype=np.float32)[:, None]
    t = np.clip((yy - y0) / (H - y0), 0, 1) ** p
    return np.broadcast_to((1.0 - strength * t)[:, :, None], (H, W, 1)).copy()


def vignette(sigma_px: float = 0.0) -> np.ndarray:
    """A plain corner vignette (independent of the plate), as a multiplier."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
    return (1.0 - 0.30 * np.clip(r - 0.35, 0, 1) ** 1.4)[:, :, None].astype(np.float32)


# ------------------------------------------------------------------- routes ---
def path_lengths(pts) -> list:
    out = [0.0]
    for i in range(1, len(pts)):
        dx = pts[i][0] - pts[i - 1][0]
        dy = pts[i][1] - pts[i - 1][1]
        out.append(out[-1] + math.hypot(dx, dy))
    return out


def polyline_at(pts, frac: float):
    """The first `frac` of a polyline, cut mid-segment, plus the head point."""
    frac = clamp01(frac)
    if len(pts) < 2 or frac <= 0:
        return [], None
    lens = path_lengths(pts)
    total = lens[-1]
    if total <= 0:
        return [], None
    want = total * frac
    out = [pts[0]]
    for i in range(1, len(pts)):
        if lens[i] <= want:
            out.append(pts[i])
            continue
        seg = lens[i] - lens[i - 1]
        r = (want - lens[i - 1]) / max(1e-6, seg)
        hx = pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * r
        hy = pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * r
        out.append((hx, hy))
        return out, (hx, hy)
    return out, tuple(out[-1]) if len(out) > 1 else None


def draw_progress(pts, frac: float):
    """`polyline_at` under the name the brief uses."""
    return polyline_at(pts, frac)


def _route_tile(size, polylines, color=(252, 196, 40), core=5.0, glow=2.4,
                shadow=0.55, heads=()):
    """Shadow + bleed + core for every revealed polyline, in one RGBA tile."""
    sh = Image.new("L", size, 0)
    gl = Image.new("L", size, 0)
    co = Image.new("L", size, 0)
    ds, dg, dc = ImageDraw.Draw(sh), ImageDraw.Draw(gl), ImageDraw.Draw(co)
    for pts, weight in polylines:
        if len(pts) < 2:
            continue
        w = max(0.55, float(weight))
        ds.line(pts, fill=225, width=max(2, int(core * w * 3.0)), joint="curve")
        dg.line(pts, fill=210, width=max(2, int(core * w + glow * 3.2)), joint="curve")
        dc.line(pts, fill=255, width=max(1, int(round(core * w))), joint="curve")
    sh = sh.filter(ImageFilter.GaussianBlur(core * 1.1))
    gl = gl.filter(ImageFilter.GaussianBlur(core * 1.5))
    tile = Image.new("RGBA", size, (0, 0, 0, 0))
    black = Image.new("RGBA", size, (0, 0, 0, int(255 * shadow)))
    tile = Image.composite(black, tile, sh)
    bleed = Image.new("RGBA", size, tuple(color) + (int(255 * 0.32),))
    tile = Image.composite(bleed, tile, gl)
    core_img = Image.new("RGBA", size, tuple(color) + (255,))
    tile = Image.composite(core_img, tile, co)
    d = ImageDraw.Draw(tile)
    for x, y in heads:
        d.ellipse([x - core * 0.9, y - core * 0.9, x + core * 0.9, y + core * 0.9],
                  fill=(255, 240, 200, 235))
    return tile


def draw_routes(img: Image.Image, routes, frac: float, *, color=(252, 196, 40),
                core=5.0, glow=2.4, shadow=0.55, head=True) -> Image.Image:
    """Reveal a whole road network along its arc length, in one composite.

    routes  [(screen points, weight), ...]; weight scales the stroke width.
    """
    if frac <= 0 or not routes:
        return img
    polys, heads = [], []
    for pts, weight in routes:
        seg, hd = polyline_at(pts, frac)
        if len(seg) >= 2:
            polys.append((seg, weight))
            if head and hd is not None:
                heads.append(hd)
    if not polys:
        return img
    vx = [p[0] for seg, _w in polys for p in seg]
    vy = [p[1] for seg, _w in polys for p in seg]
    pad = int(core * 5 + 16)
    x0 = max(0, int(min(vx)) - pad)
    y0 = max(0, int(min(vy)) - pad)
    x1 = min(W, int(max(vx)) + pad)
    y1 = min(H, int(max(vy)) + pad)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return img
    size = (x1 - x0, y1 - y0)
    local = [([(x - x0, y - y0) for x, y in seg], w) for seg, w in polys]
    lh = [(x - x0, y - y0) for x, y in heads]
    tile = _route_tile(size, local, color=color, core=core, glow=glow,
                       shadow=shadow, heads=lh)
    img.paste(tile.convert("RGB"), (x0, y0), tile)
    return img


class RoadLayer:
    """A road network revealed along its own length - built once, drawn per frame.

    v2 baked the network into the plate, so it was simply *there* on the cut.
    Projecting and stroking 500 ways every frame is too slow for a 90 s film, so
    this layer is drawn once as a **completion-time map** (tau): every road pixel
    remembers when its road reaches it.  A frame masks that map at the current
    progress and composites the network in one pass.

    Roads start staggered (golden-ratio spread) and finish together, which reads
    as a network lighting up rather than one line crawling across the city.
    The map is 1.25x page: the camera crops it exactly like a plate, and the
    per-frame work stays at half output resolution until the final composite.
    """

    SS = 1.25

    def __init__(self, ways_page, *, core=5.0, glow=2.6, spread=0.22, span=0.72):
        self.core, self.glow = float(core), float(glow)
        size = (int(W * self.SS), int(H * self.SS))
        self.size = size
        sc = self.SS
        tau = Image.new("L", size, 0)
        shape = Image.new("L", size, 0)
        glw = Image.new("L", size, 0)
        dt, ds, dg = ImageDraw.Draw(tau), ImageDraw.Draw(shape), ImageDraw.Draw(glw)
        for i, pts in enumerate(ways_page):
            if len(pts) < 2:
                continue
            p2 = [(x * sc, y * sc) for x, y in pts]
            lens = path_lengths(p2)
            total = max(1e-6, lens[-1])
            delay = ((i * 0.6180339887) % 1.0) * spread
            for k in range(1, len(p2)):
                tv = min(1.0, delay + span * (lens[k] / total))
                dt.line([p2[k - 1], p2[k]], fill=int(tv * 254) + 1,
                        width=max(3, int(core * sc) + 3))
                ds.line([p2[k - 1], p2[k]], fill=255, width=max(1, int(core * sc)))
                dg.line([p2[k - 1], p2[k]], fill=255,
                        width=max(2, int((core + glow) * sc)))
        self.tau = tau
        self.shape = shape
        self.glow_map = glw.filter(ImageFilter.GaussianBlur(core * sc * 1.2))
        self.half = (W // 2, H // 2)

    def frame(self, img, z, cx, cy, frac, color=(252, 196, 40),
              glow_k=0.42, head=True):
        if frac <= 0:
            return img
        cut = 255.0 * min(1.0, frac)
        tz = crop_zoom(self.tau, z, cx, cy, size=self.half).astype(np.float32)
        sz = crop_zoom(self.shape, z, cx, cy, size=self.half).astype(np.float32)
        gz = crop_zoom(self.glow_map, z, cx, cy, size=self.half).astype(np.float32)
        vis = (tz > 0) & (tz <= cut)
        core = (sz / 255.0) * vis
        glow = (gz / 255.0) * vis * glow_k
        alpha = core + glow * (1 - core)
        a = cv2.resize(alpha, (W, H), interpolation=cv2.INTER_LINEAR)[:, :, None]
        arr = np.asarray(img, np.float32)
        col = np.array(color, np.float32)
        arr = arr + (col - arr) * a
        if head:
            band = (np.abs(tz - cut) <= 9) & (tz > 0)
            h = cv2.resize((sz / 255.0) * band, (W, H), interpolation=cv2.INTER_LINEAR)
            h = h[:, :, None] * 0.55
            arr = arr + (np.array((255, 240, 190), np.float32) - arr) * h
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


# --------------------------------------------------------------------- pins ---
def draw_pins(img: Image.Image, pins, t: float, t0: float = 0.0, stagger: float = 0.32,
              pop: float = 0.34, draw_label=None) -> list:
    """Sequential pin pop-in.  pins: dicts with x, y, role ('gold'|'dim'), i.

    Returns the pins whose pop has started (for a callout that follows the last).
    """
    started = []
    for i, p in enumerate(pins):
        t_in = t0 + i * stagger
        if t < t_in:
            continue
        u = (t - t_in) / max(1e-6, pop)
        s = ease_out_back(u, 1.35) if u < 1 else 1.0
        a = clamp01(u * 1.6)
        started.append(dict(p, s=s, a=a))
    if not started:
        return started
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for p in started:
        x, y = p["x"], p["y"]
        if not (-60 < x < W + 60 and -60 < y < H + 60):
            continue
        r = (19.0 if p.get("role") == "gold" else 11.0) * max(0.05, p["s"])
        a = p["a"]
        ring_u = clamp01(((p.get("u", 0.0)) if "u" in p else 0.0))
        d.ellipse([x - r * 1.9, y - r * 1.9, x + r * 1.9, y + r * 1.9],
                  outline=(250, 198, 44, int(60 * a)), width=max(2, int(6 * p["s"])))
        d.ellipse([x - r - 3, y - r - 3, x + r + 3, y + r + 3],
                  outline=(8, 12, 18, int(190 * a)), width=max(2, int(5 * p["s"])))
        d.ellipse([x - r, y - r, x + r, y + r], fill=(12, 19, 27, int(238 * a)),
                  outline=(250, 198, 44, int(255 * a)), width=max(2, int(4 * p["s"])))
        d.ellipse([x - 4 * p["s"], y - 4 * p["s"], x + 4 * p["s"], y + 4 * p["s"]],
                  fill=(245, 248, 252, int(255 * a)))
    return started


def draw_pin_rings(img: Image.Image, pins, t: float, t0: float, stagger: float,
                   dur: float = 1.1) -> Image.Image:
    """One expanding ring per pin (the pop's echo), composited as a group."""
    rings = []
    for i, (x, y, r) in enumerate(pins):
        t_in = t0 + i * stagger
        u = (t - t_in) / max(1e-6, dur)
        if 0 <= u <= 1:
            rings.append((x, y, r, u))
    if not rings:
        return img
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for x, y, r, u in rings:
        rr = r * (1.0 + 1.7 * ease_out(u))
        a = int(120 * (1 - u) ** 1.6)
        d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=(250, 198, 44, a),
                  width=max(1, int(4 * (1 - u) + 1)))
    return Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")


def callout(img: Image.Image, x: float, y: float, text: str, *, alpha: float,
            dx: float = 54, dy: float = 34, put=None, color=(255, 214, 92),
            size: int = 22) -> None:
    """A leader line from a pin to one label: the reference's 'this place' mark."""
    if alpha <= 0.01 or put is None:
        return
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    a = int(210 * alpha)
    ex, ey = x + dx, y + dy
    d.line([(x + (14 if dx > 0 else -14), y + (8 if dy > 0 else -8)), (ex, ey)],
           fill=(250, 198, 44, a), width=2)
    d.ellipse([ex - 3, ey - 3, ex + 3, ey + 3], fill=(250, 198, 44, a))
    img.paste(Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB"))
    if alpha > 0.05:
        from engine.typography import tw
        w = tw(text, size, "700", 0.12)
        tx = ex + (10 if dx > 0 else -10 - w)
        plate_tile(img, (tx - 9, ey - size * 1.15, tx + w + 9, ey + size * 0.3),
                   strength=0.6 * alpha, feather=10)
    put(img, text, (ex + (10 if dx > 0 else -10), ey - 4), size=size, color=color,
        weight="700", track=0.12, anchor="ls" if dx > 0 else "rs", alpha=alpha)


# ------------------------------------------------------------------ numbers ---
def count_value(t: float, t0: float, dur: float, value: float) -> float:
    """The value a counter shows at t: 0 until t0, ease-out, exactly `value` at end."""
    if t <= t0:
        return 0.0
    if dur <= 0:
        return float(value)
    return float(value) * ease_out((t - t0) / dur)


def fmt_int(v: float) -> str:
    return f"{int(round(v)):,}"


def fmt_usd(v: float) -> str:
    return f"${int(round(v)):,}"


def fmt_x(v: float) -> str:
    s = f"{v:.1f}".rstrip("0").rstrip(".")
    return f"{s}×"


def count_text(t: float, t0: float, dur: float, value, fmt=fmt_int) -> str:
    return fmt(count_value(t, t0, dur, value))


# ---------------------------------------------------------------- static art ---
def scrim_stack(*, vignette_radius=1300.0, vignette_strength=0.24,
                bottom=None, bands=(), boxes=(), radials=()) -> np.ndarray:
    """The multiplier every scene folds its darkening into (built once)."""
    maps = [radial(radius=vignette_radius, strength=vignette_strength)[:, :, None]]
    if bottom is not None:
        y0, strength, p = bottom
        maps.append(bottom_gradient(y0, strength, p))
    for x0, x1, strength, feather in bands:
        maps.append(band(x0, x1, strength=strength, feather=feather)[:, :, None])
    for box, strength, feather in boxes:
        maps.append(scrim_map([box], strength=strength, feather=feather)[:, :, None])
    for cx, cy, radius, strength in radials:
        maps.append(radial(radius=float(radius), strength=float(strength),
                           cx=float(cx), cy=float(cy))[:, :, None])
    return stack(*maps)


def blend_ground(base: np.ndarray, ground: np.ndarray | None, k: float) -> np.ndarray:
    """A textured ground under an ink field: k=0 ink only, k=1 the plate."""
    if ground is None or k <= 0:
        return base
    return np.clip(base * (1 - k) + ground * k, 0, 255)
