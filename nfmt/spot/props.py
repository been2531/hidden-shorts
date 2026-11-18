"""Props for the SPOT INK format: everything is one more pen doodle on the same sheet.

Each prop is a few strokes, a cream fill and at most a halftone patch. Proportions are
drawn at 1080x1920 scale; callers pass a box and get the drawing pasted in place.
"""
import math

from . import ink
from .ink import Piece, ellipse_path, snoise, lerp, rrect_path

W, H = 1080, 1920


def _pc(x, y, w, h, pad=24):
    return Piece(x - pad, y - pad, w + pad * 2, h + pad * 2)


def door(im, x, y, w, h, leaf=0.0, threshold=True, seed=3.0):
    """A front-on doorway with the leaf swung open toward the viewer's right."""
    pc = _pc(x, y, w, h, pad=40)
    ox, oy = pc.x, pc.y
    fr = 17
    outer = [(x - ox, y - oy), (x + w - ox, y - oy), (x + w - ox, y + h - oy), (x - ox, y + h - oy)]
    inner = [(x + fr - ox, y + fr - oy), (x + w - fr - ox, y + fr - oy),
             (x + w - fr - ox, y + h - oy), (x + fr - ox, y + h - oy)]
    pc.solid([(x + fr - ox, y + fr - oy), (x + w - fr - ox, y + fr - oy),
              (x + w - fr - ox, y + h - oy), (x + fr - ox, y + h - oy)])
    pc.outline(outer, 5.0, seed=seed, wob=0.45)
    pc.outline(inner, 4.6, seed=seed + 1.7, wob=0.4)
    # frame shading: a printed grey down the inner jamb
    pc.dots([(x + fr - ox, y + fr - oy), (x + fr + 22 - ox, y + fr - oy),
             (x + fr + 22 - ox, y + h - oy), (x + fr - ox, y + h - oy)], cov=0.4)

    if leaf > 0.01:
        # leaf hinged on the left jamb, swinging into the room: a trapezoid that gets
        # shorter and higher as it opens, so it reads as perspective without any shading
        hx, hy = x + fr - ox, y + fr - oy
        ix, iy = x + w - fr - ox, y + fr - oy
        k = leaf
        fx = lerp(ix, hx + (ix - hx) * 0.62, 0) if False else lerp(ix, ix - (ix - hx) * 0.30, k)
        shrink = 0.10 * k
        quad = [(hx, hy), (fx, hy + (h - 2 * fr) * shrink * 0.5),
                (fx, hy + (h - 2 * fr) * (1 - shrink * 0.5)), (hx, hy + (h - 2 * fr))]
        pc.solid(quad)
        pc.outline(quad, 5.0, seed=seed + 5, wob=0.4)
        pc.dots([(lerp(hx, fx, 0.55), lerp(hy, hy + (h - 2 * fr) * shrink * 0.5, 0.55)),
                 (fx, hy + (h - 2 * fr) * shrink * 0.5),
                 (fx, hy + (h - 2 * fr) * (1 - shrink * 0.5)),
                 (lerp(hx, fx, 0.55), hy + (h - 2 * fr) * 0.97)], cov=0.34)
        kx = lerp(fx, hx, 0.10)
        ky = hy + (h - 2 * fr) * 0.55
        kn = ellipse_path(kx, ky, 11, 11, n=14, wob=0.05, seed=seed + 9)
        pc.solid(kn)
        pc.outline(kn, 3.4, seed=seed + 9)

    if threshold:
        pc.stroke([(x - ox - 16, y + h - oy), (x - ox + 26, y + h - oy + 6)],
                  4.0, seed=seed + 11, taper=(0.3, 0.35), wob=0.3)
        pc.stroke([(x + w - ox - 30, y + h - oy + 4), (x + w - ox + 14, y + h - oy - 2)],
                  4.0, seed=seed + 12, taper=(0.3, 0.35), wob=0.3)
    pc.paste(im)


def fridge(im, x, y, w, h, seed=5.0):
    pc = _pc(x, y, w, h, pad=30)
    ox, oy = pc.x, pc.y
    body = [(x - ox + 6, y - oy + 8), (x + w - ox - 6, y - oy), (x + w - ox, y + h - oy - 6),
            (x + w - ox - 10, y + h - oy), (x - ox, y + h - oy - 4), (x - ox + 2, y - oy + 26)]
    pc.solid(body)
    pc.outline(body, 5.2, seed=seed, wob=0.5)
    # freezer split
    sy = y + h * 0.30
    pc.stroke([(x - ox + 3, sy - oy), (x + w - ox - 4, sy - oy - 6)], 4.2, seed=seed + 2, taper=(0.15, 0.15), wob=0.35)
    # handles
    for y0, y1, sd in ((sy - oy + 22, sy - oy + 92, seed + 3), (sy - oy + 118, sy - oy + 250, seed + 4)):
        bar = rrect_path(x + w - ox - 30, (y0 + y1) / 2, 13, y1 - y0, 6)
        pc.solid(bar)
        pc.outline(bar, 3.6, seed=sd, wob=0.35)
    # printed shade down the near edge
    pc.dots([(x + w - ox - 16, y - oy + 20), (x + w - ox - 2, y - oy + 18),
             (x + w - ox - 4, y + h - oy - 14), (x + w - ox - 18, y + h - oy - 12)], cov=0.5)
    # magnet + a shopping list, so it reads as "kitchen"
    pc.solid(ellipse_path(x - ox + 42, y - oy + 56, 9, 9, n=12, seed=seed + 6))
    pc.stroke([(x - ox + 74, y - oy + 40), (x - ox + 120, y - oy + 38)], 2.6, seed=seed + 7,
              taper=(0.3, 0.3), wob=0.2)
    pc.stroke([(x - ox + 74, y - oy + 56), (x - ox + 112, y - oy + 55)], 2.6, seed=seed + 8,
              taper=(0.3, 0.3), wob=0.2)
    pc.paste(im)


def cabinet(im, x, y, w, h, open_=0.0, seed=7.0):
    """Two-drawer filing cabinet; `open_` 0..1 slides the top drawer out to the left."""
    pc = _pc(x, y, w, h, pad=260)
    ox, oy = pc.x, pc.y
    body = [(x - ox, y - oy), (x + w - ox, y - oy + 6), (x + w - ox - 4, y + h - oy),
            (x - ox + 4, y + h - oy - 6)]
    pc.solid(body)
    pc.outline(body, 5.2, seed=seed, wob=0.5)
    dh = (h - 40) / 2
    for k in range(2):
        yy = y + 20 + k * dh - oy
        pc.stroke([(x - ox + 8, yy + dh - 6), (x + w - ox - 8, yy + dh)], 4.0, seed=seed + 3 + k,
                  taper=(0.15, 0.15), wob=0.3)
        # handle: a bar, not a dash
        bar = rrect_path(x - ox + w * 0.5, yy + dh * 0.66, w * 0.34, 13, 6)
        pc.solid(bar)
        pc.outline(bar, 3.4, seed=seed + 5 + k, wob=0.3)
    if open_ > 0.01:
        dw = w * 0.92
        dx = x - ox - dw * open_
        dy = y + 16 - oy
        face = [(dx, dy), (dx + dw, dy + 4), (dx + dw, dy + dh - 10), (dx, dy + dh - 6)]
        pc.solid(face)
        pc.outline(face, 4.4, seed=seed + 9, wob=0.4)
        pc.dots([(dx + 4, dy + 4), (dx + dw * 0.4, dy + 6), (dx + dw * 0.4, dy + dh - 12), (dx + 4, dy + dh - 10)],
                cov=0.45)
        pc.stroke([(dx + dw * 0.40, dy + dh * 0.66), (dx + dw * 0.74, dy + dh * 0.66)], 7.0,
                  seed=seed + 11, taper=(0.2, 0.2), wob=0.25)
    pc.paste(im)


def room_card(im, x, y, w, h, seed=12.0):
    """A little card with a doorway on it: the room the brain is filing away."""
    pc = _pc(x, y, w, h, pad=18)
    ox, oy = pc.x, pc.y
    card = [(x - ox + 3, y - oy), (x + w - ox, y - oy + 4), (x + w - ox - 2, y + h - oy),
            (x - ox, y + h - oy - 5)]
    pc.solid(card)
    pc.outline(card, 4.4, seed=seed, wob=0.4)
    dw, dh = w * 0.42, h * 0.66
    dx, dy = x - ox + (w - dw) / 2, y - oy + (h - dh) / 2 + 3
    mini = [(dx, dy), (dx + dw, dy+0), (dx + dw, dy + dh), (dx, dy + dh)]
    pc.outline(mini, 3.0, seed=seed + 2, wob=0.25)
    pc.outline([(dx + 6, dy + 6), (dx + dw - 6, dy + 6), (dx + dw - 6, dy + dh - 4), (dx + 6, dy + dh - 4)],
               2.2, seed=seed + 3, wob=0.2)
    pc.paste(im)


def bubble(im, cx, cy, rx, ry, tail, seed=3.0, bump=9):
    """Thought cloud outline + two trailing puffs toward `tail`=(x,y)."""
    pc = _pc(cx - rx, cy - ry, rx * 2, ry * 2, pad=40)
    ox, oy = pc.x, pc.y
    pts = []
    n = 64
    for i in range(n):
        a = 2 * math.pi * i / n
        k = 1 + 0.055 * math.sin(bump * a + seed) + 0.02 * snoise(i / n * 4, seed)
        pts.append((cx - ox + rx * k * math.cos(a), cy - oy + ry * k * math.sin(a)))
    pc.solid(pts)
    pc.outline(pts, 5.0, seed=seed, wob=0.45)
    for k, f in enumerate((0.55, 0.28)):
        t = 0.18 + k * 0.2
        bx = lerp(cx, tail[0], t)
        by = lerp(cy + ry * 0.7, tail[1], t)
        r = (13, 9)[k]
        pc.solid(ellipse_path(bx - ox, by - oy, r, r * 1.05, n=14, wob=0.06, seed=seed + k))
        pc.outline(ellipse_path(bx - ox, by - oy, r, r * 1.05, n=14, wob=0.06, seed=seed + k),
                   3.8, seed=seed + k)
    pc.paste(im)


def butter(im, cx, cy, s=1.0, rot=0.0, seed=4.0):
    """A stick of butter: the whole errand in one doodle."""
    pc = _pc(cx - 60 * s, cy - 40 * s, 120 * s, 80 * s, pad=24)
    ox, oy = pc.x, pc.y
    pts = [(px - ox, py - oy) for px, py in rrect_path(cx, cy, 96 * s, 52 * s, 9 * s, rot=rot)]
    pc.solid(pts)
    pc.outline(pts, 4.8 * s, seed=seed, wob=0.4)
    # wrapper band
    cr, sr = math.cos(rot), math.sin(rot)
    for dx in (-14 * s, 12 * s):
        p0 = (cx - ox + (dx * cr - (-30 * s) * sr), cy - oy + (dx * sr + (-30 * s) * cr))
        p1 = (cx - ox + (dx * cr - (30 * s) * sr), cy - oy + (dx * sr + (30 * s) * cr))
        pc.stroke([p0, p1], 3.2 * s, seed=seed + dx, taper=(0.2, 0.2), wob=0.3)
    pc.paste(im)


def starburst(im, cx, cy, r, n=9, inner=0.55, seed=5.0, w=4.2):
    pc = _pc(cx - r, cy - r, r * 2, r * 2, pad=16)
    ox, oy = pc.x, pc.y
    for i in range(n):
        a = 2 * math.pi * i / n + 0.2
        p0 = (cx - ox + r * 0.72 * math.cos(a), cy - oy + r * 0.72 * math.sin(a))
        p1 = (cx - ox + r * (0.72 + 0.34 * inner) * math.cos(a), cy - oy + r * (0.72 + 0.34 * inner) * math.sin(a))
        pc.stroke([p0, p1], w, seed=seed + i, taper=(0.2, 0.45), wob=0.2)
    pc.paste(im)


def motion_lines(im, x, y, n=3, spread=26, length=54, w=4.0, seed=6.0, fade=1.0):
    """Short dashes behind a moving figure."""
    pc = _pc(x - length - 20, y - spread * n, length + 40, spread * n * 2, pad=10)
    ox, oy = pc.x, pc.y
    for i in range(n):
        yy = y - oy + (i - (n - 1) / 2) * spread
        L = length * (0.6 + 0.4 * math.sin(i * 2.1 + seed)) * fade
        pc.stroke([(x - ox, yy), (x - ox - L, yy + 3 * snoise(i, seed))], w,
                  seed=seed + i, taper=(0.15, 0.4), wob=0.3)
    pc.paste(im)
