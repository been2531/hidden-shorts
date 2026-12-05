"""Silhouettes for the SPEED race, drawn as vectors and supersampled down.

Every racer is authored in real proportions in its own axis (metres for the machines, a
normalised box for the animals) and rendered heading RIGHT on one shared baseline, so the four
lanes can be compared without a caption telling the viewer what is bigger.

Motion comes from articulation, not from swapping stills: the cheetah's legs and tail are
rotated ribbons computed every frame, the snail's foot ripples and its tentacles sway, and the
rocket's five engine bells carry a live exhaust plume.

Shapes are built from `ribbon()` — a single closed outline offset along a spline — because a
union of capsules leaves beads at every joint. Grooves (the snail's spiral, panel lines) are
cut out of the alpha instead of painted, so a sprite still works over any background.
"""
from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import config

SS = 3          # supersample factor for shapes

# ------------------------------------------------------------------ type
_FC = {}


def font(kind, size):
    key = (kind, int(size))
    if key in _FC:
        return _FC[key]
    path = {"hero": config.F_HERO, "body": config.F_BODY, "mono": config.F_MONO}[kind]
    f = ImageFont.truetype(path, int(size))
    _FC[key] = f
    return f


def text(d, xy, s, f, fill, anchor="ls", tracking=0.0):
    """Left-baseline text by default; `tracking` = extra px between characters."""
    if not tracking:
        d.text(xy, s, font=f, fill=fill, anchor=anchor)
        return
    total = sum(d.textlength(ch, font=f) + tracking for ch in s) - tracking
    x, y = xy
    if anchor[0] == "m":
        x -= total / 2
    elif anchor[0] == "r":
        x -= total
    for ch in s:
        d.text((x, y), ch, font=f, fill=fill, anchor="l" + anchor[1])
        x += d.textlength(ch, font=f) + tracking


def tw(d, s, f, tracking=0.0):
    if not tracking:
        return d.textlength(s, font=f)
    return sum(d.textlength(ch, font=f) + tracking for ch in s) - tracking


# ------------------------------------------------------------------ geometry
def catmull(points, closed=False, samples=12):
    pts = list(points)
    if closed:
        pts = [pts[-1]] + pts + [pts[0], pts[1]]
    else:
        pts = [pts[0]] + pts + [pts[-1]]
    out = []
    for i in range(len(pts) - 3):
        p0, p1, p2, p3 = pts[i], pts[i + 1], pts[i + 2], pts[i + 3]
        for j in range(samples):
            t = j / samples
            t2, t3 = t * t, t * t * t
            out.append((
                0.5 * (2 * p1[0] + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                       + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3),
                0.5 * (2 * p1[1] + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                       + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)))
    out.append(pts[-2])
    return out


def ribbon(points, widths, samples=14, closed=False):
    """One closed outline: the spline through `points`, offset left and right by `widths`."""
    dense = catmull(points, samples=samples)
    n = len(dense)
    # resample widths by arc length
    seg = [0.0]
    for i in range(1, n):
        seg.append(seg[-1] + math.hypot(dense[i][0] - dense[i - 1][0], dense[i][1] - dense[i - 1][1]))
    tot = seg[-1] or 1e-6
    m = len(widths)
    left, right = [], []
    for i in range(n):
        t = seg[i] / tot
        k = min(m - 2, max(0, int(t * (m - 1))))
        ft = t * (m - 1) - k
        w = (widths[k] * (1 - ft) + widths[k + 1] * ft) / 2
        i0, i1 = max(0, i - 1), min(n - 1, i + 1)
        dx, dy = dense[i1][0] - dense[i0][0], dense[i1][1] - dense[i0][1]
        L = math.hypot(dx, dy) or 1e-6
        nx, ny = -dy / L, dx / L
        left.append((dense[i][0] + nx * w, dense[i][1] + ny * w))
        right.append((dense[i][0] - nx * w, dense[i][1] - ny * w))
    poly = left + right[::-1]
    return poly


def rot(poly, deg, origin):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    ox, oy = origin
    return [(ox + (x - ox) * ca - (y - oy) * sa, oy + (x - ox) * sa + (y - oy) * ca) for x, y in poly]


def disc(cx, cy, r, steps=72, ry=None, a0=0.0, a1=2 * math.pi):
    ry = r if ry is None else ry
    return [(cx + math.cos(a) * r, cy + math.sin(a) * ry)
            for a in np.linspace(a0, a1, steps)]


def capsule(p0, p1, r0, r1=None, steps=9):
    r1 = r0 if r1 is None else r1
    (x0, y0), (x1, y1) = p0, p1
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1e-6
    nx, ny = -dy / L, dx / L
    a0, a1 = math.atan2(ny, nx), math.atan2(-ny, -nx)
    return ([(x0 + nx * r0, y0 + ny * r0), (x1 + nx * r1, y1 + ny * r1)]
            + [(x1 + math.cos(a) * r1, y1 + math.sin(a) * r1) for a in np.linspace(a0, a1, steps)]
            + [(x1 - nx * r1, y1 - ny * r1), (x0 - nx * r0, y0 - ny * r0)]
            + [(x0 + math.cos(a) * r0, y0 + math.sin(a) * r0) for a in np.linspace(a1, a0, steps)])


# ------------------------------------------------------------------ render
def render(groups, target_w, erase=None, pad=0.01, ss=SS):
    """groups: [(polys, (r,g,b,a))] -> RGBA sprite. `erase`: polylines cut out of the alpha."""
    polys_all = [(p, c) for polys, c in groups for p in polys]
    xs = [x for p, _ in polys_all for x, y in p]
    ys = [y for p, _ in polys_all for x, y in p]
    x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
    bw, bh = max(1e-6, x1 - x0), max(1e-6, y1 - y0)
    Wp = target_w * (1 + 2 * pad)
    S = Wp * ss / bw
    Wpix, Hpix = max(1, int(round(Wp * ss))), max(1, int(round((bh + 2 * pad * bw) * S)))
    ox = (Wpix - bw * S) / 2 - x0 * S
    oy = (Hpix - bh * S) / 2 - y0 * S
    out = Image.new("RGBA", (Wpix, Hpix), (0, 0, 0, 0))
    for polys, color in groups:
        m = Image.new("L", (Wpix, Hpix), 0)
        dd = ImageDraw.Draw(m)
        for p in polys:
            dd.polygon([(x * S + ox, y * S + oy) for x, y in p], fill=255)
        layer = Image.new("RGBA", (Wpix, Hpix), tuple(color[:3]) + (0,))
        layer.putalpha(m.point(lambda v: v * (color[3] if len(color) > 3 else 255) // 255))
        out.alpha_composite(layer)
    if erase:
        cut = Image.new("L", (Wpix, Hpix), 0)
        dd = ImageDraw.Draw(cut)
        for poly, wpx in erase:
            dd.line([(x * S + ox, y * S + oy) for x, y in poly], fill=255,
                    width=max(1, int(round(wpx * S))), joint="curve")
        a = out.split()[3]
        a = Image.composite(Image.new("L", a.size, 0), a, cut)
        out.putalpha(a)
    return out.resize((max(1, int(round(Wp * 1))), max(1, int(round(Wp * Hpix / Wpix)))), Image.LANCZOS)


def recolor(img, color):
    out = Image.new("RGBA", img.size, tuple(color[:3]) + (0,))
    a = img.split()[3]
    if len(color) > 3:
        a = a.point(lambda v: int(v * color[3] / 255))
    out.putalpha(a)
    return out


def blur(img, r):
    return img.filter(ImageFilter.GaussianBlur(r))


# ------------------------------------------------------------------ SNAIL
def snail(phase=0.0, color=None):
    """Garden snail heading right. Shell dominates; the foot ripples with `phase`."""
    c = color or config.WHITE
    sw = math.sin(phase * 2 * math.pi) * 0.012
    foot = ribbon([(0.030, 0.815), (0.200, 0.805), (0.420, 0.800), (0.640, 0.802),
                   (0.780, 0.792), (0.858, 0.762)],
                  [0.060, 0.105, 0.115, 0.112, 0.100, 0.070], samples=12)
    head = ribbon([(0.788, 0.762), (0.818, 0.712), (0.838, 0.672), (0.848, 0.640)],
                  [0.115, 0.130, 0.120, 0.092], samples=10)
    t1p = [(0.846, 0.646), (0.874 + sw, 0.588), (0.896 + sw, 0.548)]
    t2p = [(0.812, 0.650), (0.812 + sw * 1.4, 0.596), (0.818 + sw * 1.4, 0.562)]
    t1 = ribbon(t1p, [0.032, 0.026, 0.021], samples=6)
    t2 = ribbon(t2p, [0.028, 0.023, 0.018], samples=6)
    eye1 = disc(t1p[-1][0], t1p[-1][1], 0.024)
    eye2 = disc(t2p[-1][0], t2p[-1][1], 0.019)
    shell = disc(0.424, 0.512, 0.272, ry=0.258)
    body = [foot, head, t1, t2, eye1, eye2, shell]
    # spiral groove, cut out of the alpha
    spiral = []
    for i in range(60):
        th = 0.30 + i / 59 * 3.45 * math.pi
        r = 0.238 * (1 - i / 80)
        spiral.append((0.424 + math.cos(th) * r, 0.512 + math.sin(th) * r * 0.95))
    # mouth: a short slit under the head, so the front end reads as a head
    return [(body, c)], [(spiral, 0.015)]


def snail_sprite(w, phase=0.0, color=None):
    groups, erase = snail(phase, color)
    return render(groups, w, erase=erase)


# ------------------------------------------------------------------ CHEETAH
def cheetah(phase=0.0, color=None):
    """Extended gallop heading right; legs and tail are rotated ribbons."""
    c = color or config.WHITE
    p = phase * 2 * math.pi

    def leg(root, a_fem, a_tib, a_met, L1, L2, L3, w0, w1, w2):
        r = math.radians
        k = (root[0] + math.cos(r(a_fem)) * L1, root[1] + math.sin(r(a_fem)) * L1)
        a = (k[0] + math.cos(r(a_tib)) * L2, k[1] + math.sin(r(a_tib)) * L2)
        f = (a[0] + math.cos(r(a_met)) * L3, a[1] + math.sin(r(a_met)) * L3)
        shaft = ribbon([root, k, a, f], [w0, w1, w2, w2 * 0.55], samples=10)
        paw = [capsule((f[0] - 0.004, f[1] + 0.002), (f[0] + 0.020, f[1] + 0.004), w2 * 0.62, w2 * 0.45)]
        return [shaft] + paw

    torso = ribbon([(0.300, 0.300), (0.400, 0.278), (0.505, 0.282), (0.588, 0.306)],
                   [0.140, 0.124, 0.120, 0.136], samples=12)
    chest = disc(0.588, 0.316, 0.078, ry=0.074)
    rump = disc(0.296, 0.302, 0.078, ry=0.072)
    neck = ribbon([(0.600, 0.300), (0.668, 0.286), (0.724, 0.276)], [0.110, 0.078, 0.058], samples=8)
    head = ribbon([(0.722, 0.274), (0.770, 0.262), (0.812, 0.268)],
                  [0.070, 0.074, 0.052], samples=8)
    muzzle = ribbon([(0.806, 0.270), (0.856, 0.284)], [0.048, 0.026], samples=4)
    ear = [capsule((0.748, 0.250), (0.758, 0.224), 0.020, 0.009)]

    f1 = math.sin(p)
    f2 = math.sin(p + 2.6)
    legs = []
    # front legs drop from the shoulder, forearms reaching forward
    a = 66 - 24 * f1
    legs += leg((0.582, 0.350), a, a + 26, a + 40, 0.120, 0.165, 0.125, 0.062, 0.040, 0.024)
    a = 82 + 20 * f1
    legs += leg((0.566, 0.358), a, a + 42, a + 64, 0.115, 0.160, 0.120, 0.054, 0.034, 0.021)
    # hind legs drive backward from the hip
    a = 136 - 24 * f2
    legs += leg((0.292, 0.326), a, a - 22, a - 6, 0.145, 0.190, 0.140, 0.072, 0.044, 0.026)
    a = 116 + 24 * f2
    legs += leg((0.310, 0.336), a, a + 30, a + 56, 0.140, 0.180, 0.135, 0.062, 0.038, 0.023)
    tail = ribbon([(0.262, 0.278), (0.176, 0.256 + 0.026 * math.sin(p)),
                   (0.094, 0.270 + 0.036 * math.sin(p + 0.9)),
                   (0.028, 0.316 + 0.046 * math.sin(p + 1.8))],
                  [0.044, 0.036, 0.028, 0.019], samples=10)
    return [([torso, chest, rump, neck, head, muzzle] + ear + [tail] + legs, c)]


# ------------------------------------------------------------------ F-22
def f22(color=None):
    """F-22 Raptor, side profile heading right.

    Straight-line geometry for the airframe (a spline turns a fin into a leaf and the jet stops
    reading as a fighter); only the radome and the canopy are curved.
    """
    c = color or config.WHITE
    L = 18.9

    def M(pts):
        return [(1 - x / L, y / L) for x, y in pts]

    def R(pts):
        return M(pts)

    # airframe: sharp nose -> straight spine -> stepped belly -> nozzle
    fuselage = M([
        (0.00, 1.20), (0.90, 1.04), (2.00, 0.92), (3.10, 0.84), (4.60, 0.80),
        (6.20, 0.80), (8.00, 0.82), (10.00, 0.84), (12.00, 0.86), (14.00, 0.88),
        (16.00, 0.90), (17.60, 0.94), (18.55, 1.00), (18.55, 1.62),
        (17.60, 1.66), (16.00, 1.72), (13.50, 1.82), (11.00, 1.92),
        (8.40, 2.02), (6.90, 2.04), (6.60, 1.86), (4.60, 1.92), (3.10, 1.78),
        (1.60, 1.52), (0.60, 1.34),
    ])
    nose = catmull(M([(3.10, 0.84), (1.60, 0.92), (0.55, 1.06), (0.06, 1.20),
                      (0.55, 1.34), (1.60, 1.52), (3.10, 1.78)]), samples=6)
    canopy = M([
        (2.95, 0.86), (3.35, 0.56), (3.95, 0.40), (4.20, 0.20), (4.95, 0.14),
        (5.65, 0.26), (6.05, 0.50), (6.20, 0.80),
    ])
    # vertical tails: sharp trapezoids, canted and raked
    ftail = M([(15.55, 0.90), (16.10, -0.05), (16.72, -1.05), (16.95, -1.00),
               (16.90, -0.15), (16.55, 0.92)])
    vtail = M([(13.60, 0.86), (14.05, -0.20), (14.80, -2.30), (15.45, -2.38),
               (15.62, -1.35), (15.40, -0.10), (15.25, 0.88)])
    # stabilators reach past the nozzles
    stab = M([(14.90, 1.58), (16.60, 1.50), (18.20, 1.52), (18.95, 1.62),
              (18.45, 1.80), (15.90, 1.86), (14.85, 1.76)])
    intake = M([(4.30, 1.02), (6.20, 1.00), (6.30, 1.92), (4.55, 1.88)])
    noz1 = M([(18.25, 1.02), (18.92, 1.02), (18.92, 1.28), (18.25, 1.30)])
    noz2 = M([(18.25, 1.36), (18.92, 1.36), (18.92, 1.62), (18.25, 1.60)])
    groups = [([ftail], (max(0, c[0] - 70), max(0, c[1] - 70), max(0, c[2] - 65), 255)),
              ([fuselage, canopy, vtail, stab, intake, noz1, noz2], c)]
    chine = M([(0.35, 1.21), (3.0, 1.02), (6.6, 1.00), (10.0, 1.05), (14.0, 1.10), (18.1, 1.18)])
    erase = [(chine, 0.0018)]
    return groups, erase


# ------------------------------------------------------------------ SATURN V (horizontal)
L_SAT = 110.6      # metres: escape-tower tip to engine bells
D_SAT = 10.1       # metres: first-stage diameter


def saturnv(color=None, band=None):
    """Saturn V on its side, nose right. Authoring axis = metres from the base plane.

    Side view, so the base shows the two bells a camera on the ground would see, not all five.
    """
    c = color or config.CREAM
    bnd = band or (13, 17, 23, 255)
    r = D_SAT / 2
    d = D_SAT

    def plate(x0, x1, hw0, hw1=None):
        hw1 = hw0 if hw1 is None else hw1
        return [(x0, r - hw0), (x1, r - hw1), (x1, r + hw1), (x0, r + hw0)]

    body = []
    # S-IC 0..42.1, S-II 42.1..67.1 (10.1 m), S-IVB 67.1..85.1 (6.6 m)
    body.append(plate(2.2, 42.1, r))
    body.append(plate(42.1, 67.1, r))
    body.append(plate(67.1, 85.1, 3.3))
    # SLA frustum 6.6 -> 3.9 m, service module, command module cone
    body.append(plate(85.1, 92.8, 3.3, 1.95))
    body.append(plate(92.8, 99.6, 1.95))
    body.append(plate(99.6, 103.4, 1.95, 1.55))
    body.append(catmull([(103.4, r - 1.55), (104.5, r - 1.15), (105.0, r - 0.6),
                         (105.2, r), (105.0, r + 0.6), (104.5, r + 1.15), (103.4, r + 1.55)],
                        closed=True, samples=6))
    # launch escape tower: truss + motor
    body.append(plate(105.2, 109.4, 0.30))
    body.append(plate(108.0, 109.4, 0.52))
    body.append(catmull([(109.4, r - 0.52), (110.6, r), (109.4, r + 0.52)], closed=True, samples=4))
    # fins: plates on the base, 3.4 m out
    body.append([(6.4, d - 0.4), (1.6, d - 0.4), (1.6, d + 3.2), (4.0, d + 3.2), (6.4, d - 2.4)])
    body.append([(6.4, 0.4), (4.0, -3.2), (1.6, -3.2), (1.6, 0.4), (6.4, 2.4)])
    # base plane + bells (side view: one full bell, one behind it)
    body.append(plate(1.6, 2.2, r))
    bell = [(2.6, r - 1.25), (2.6, r + 1.25), (0.75, r + 1.95), (0.55, r + 2.15),
            (0.55, r - 1.20), (0.75, r - 1.45)]
    body.append(bell)
    far_bell = [(2.4, r - 3.55), (2.4, r - 1.55), (1.0, r - 0.80), (0.85, r - 1.10),
                (0.85, r - 3.35), (1.0, r - 3.60)]
    far = (max(0, c[0] - 60), max(0, c[1] - 55), max(0, c[2] - 45), 255)
    dark = [plate(38.6, 42.1, r), plate(42.1, 43.5, r),
            plate(67.1, 68.6, 3.3), plate(92.8, 93.9, 1.95)]
    shade_bands = [[(2.2, r + r * 0.30), (42.1, r + r * 0.30), (42.1, r + r), (2.2, r + r)],
                   [(42.1, r + r * 0.30), (67.1, r + r * 0.30), (67.1, r + r), (42.1, r + r)]]
    sh = (max(0, c[0] - 24), max(0, c[1] - 22), max(0, c[2] - 16), 255)
    lines = [([(42.1, r - r), (42.1, r + r)], 0.09),
             ([(67.1, r - 3.3), (67.1, r + 3.3)], 0.09),
             ([(85.1, r - 3.3), (85.1, r + 3.3)], 0.09)]
    groups = [([far_bell], far), (body, c), (dark, bnd), (shade_bands, sh)]
    return groups, lines


def flame(k, t, color=None):
    """Exhaust plume polygons for engine `k` at time `t` (seconds), in metres (leftward)."""
    c = color or (255, 255, 255, 255)
    rng = np.random.default_rng(1000 + k)
    jitter = 0.85 + 0.30 * math.sin(t * 61 + k * 1.7) + 0.12 * math.sin(t * 143 + k)
    L = 9.0 * jitter
    return [(0.0, -1.05 * jitter), (-L * 0.35, -1.5 * jitter), (-L, -0.4 * jitter),
            (-L * 0.92, 0.0), (-L, 0.4 * jitter), (-L * 0.35, 1.5 * jitter),
            (0.0, 1.05 * jitter)]


# ------------------------------------------------------------------ sprite cache
_SPR = {}


def sprite(name, w, **kw):
    key = (name, int(w), tuple(sorted((k, round(v, 3) if isinstance(v, float) else v) for k, v in kw.items())))
    if key in _SPR:
        return _SPR[key]
    if name == "snail":
        img = snail_sprite(w, kw.get("phase", 0.0), kw.get("color"))
    elif name == "cheetah":
        img = render(cheetah(kw.get("phase", 0.0), kw.get("color")), w)
    elif name == "f22":
        g, e = f22(kw.get("color"))
        img = render(g, w, erase=e)
    elif name == "saturnv":
        g, e = saturnv(kw.get("color"), kw.get("band"))
        img = render(g, w, erase=e)
    else:
        raise KeyError(name)
    if len(_SPR) > 400:
        _SPR.clear()
    _SPR[key] = img
    return img


if __name__ == "__main__":
    rows = [("snail", 170, {"phase": 0.1}), ("cheetah", 500, {"phase": 0.25}),
            ("f22", 760, {}), ("saturnv", 1000, {})]
    im = Image.new("RGBA", (1080, 1560), (8, 11, 15, 255))
    y = 150
    for name, w, kw in rows:
        s = sprite(name, w, **kw)
        im.alpha_composite(s, (60, y))
        ImageDraw.Draw(im).text((60, y + s.size[1] + 16), f"{name} {s.size}", font=font("mono", 22),
                                fill=(200, 220, 235, 255))
        y += s.size[1] + 90
    im.convert("RGB").save("/workspace/tmp_speed/art_strip.png")
    print("ok")
