"""The series character — concept A, "marshmallow bean".

A round head with an ink hair-cap, a small pear-shaped bean body, stub arms and two little
legs: a two-head chibi. It is drawn from a flat rig, so every beat of the episode (walk, step
through the doorway, the blank stare, the flinch, the "oh") is a handful of numbers and every
pose interpolates cleanly.

What carries the acting is the head, not the body: eyes that can be round / wide / half /
closed-happy, an `o` or a laugh for the mouth, a hair-cap that never moves, and one red mark
(`!`, `?!`) when the character is startled or has just understood something.

Pose dict keys (all numbers unless noted), the vocabulary the scenes use:
    head_dx, head_dy, head_tilt, lean, bob     head offset / tilt (deg) / body shear / bob, px at s=1
    eye (0..1.2), pupil (0..1), gaze (-1..1)   face
    brow (px), brow_ang (deg)                  brow lift / inner-end drop
    mouth (str), mopen (0..1)                  line | flat | o | smile | smirk | laugh | wobble
    blush (bool), mark (None|"!"|"?!")
    ua1, fa1, ua2, fa2                         arm angles, deg from straight down ("+" = +x)
    fx1, fx2, lift1, lift2                     foot offset / lift, px at s=1
    feet (-1 | 1)                              which way the shoes point
"""
import math

from .ink import Piece, ellipse_path, snoise, _densify

# ---- proportions at s=1 (feet at y=0, up is negative); total height 250 px
HEAD_CY = -180.0
HEAD_RX, HEAD_RY = 78.0, 70.0
HIP_Y = -54.0
HIP_X = 15.0
SHO_Y = -98.0
SHO_X = 31.0
THIGH, SHIN = 22.0, 20.0
UPARM, FOREARM = 22.0, 18.0
ANKLE_Y = -14.0
LW = 4.2                                  # limb outline weight at s=1
H = 250.0                                 # height, for callers that place captions/bubbles

BODY = [(-27, -112), (-31, -104), (-34, -92), (-35, -78), (-33, -64), (-27, -54),
        (-15, -48), (0, -46), (15, -48), (27, -54), (33, -64), (35, -78), (34, -92),
        (31, -104), (27, -112), (0, -116)]
HAIRLINE = [(-0.98, -0.16), (-0.86, -0.34), (-0.64, -0.36), (-0.40, -0.30),
            (-0.16, -0.38), (0.06, -0.31), (0.30, -0.38), (0.54, -0.33),
            (0.76, -0.38), (0.92, -0.30), (0.98, -0.16)]

FACES = {
    "mission": dict(eye=0.80, pupil=0.92, brow=-1.0, brow_ang=13.0, mouth="flat", mopen=0.0),
    "neutral": dict(eye=0.90, pupil=0.95, brow=0.0, brow_ang=2.0, mouth="line", mopen=0.0),
    "curious": dict(eye=0.86, pupil=1.00, brow=3.0, brow_ang=-4.0, mouth="o", mopen=0.16),
    "blank":   dict(eye=1.16, pupil=0.30, brow=1.0, brow_ang=-2.0, mouth="o", mopen=0.30),
    "shock":   dict(eye=1.22, pupil=0.50, brow=7.0, brow_ang=-10.0, mouth="o", mopen=0.95,
                    mark="?!"),
    "smile":   dict(eye=0.30, pupil=1.0, brow=4.0, brow_ang=-4.0, mouth="laugh", mopen=0.55),
    "smirk":   dict(eye=0.74, pupil=0.95, brow=2.0, brow_ang=8.0, mouth="smirk", mopen=0.0,
                    gaze=0.7),
    "tired":   dict(eye=0.46, pupil=0.95, brow=-1.0, brow_ang=2.0, mouth="flat", mopen=0.0),
    "win":     dict(eye=0.16, pupil=1.0, brow=6.0, brow_ang=-6.0, mouth="laugh", mopen=0.95,
                    blush=True, mark="!"),
}


def base_pose():
    return dict(head_dx=0.0, head_dy=0.0, head_tilt=0.0, lean=0.0, bob=0.0,
                eye=0.90, pupil=0.95, gaze=0.0, brow=0.0, brow_ang=2.0,
                mouth="line", mopen=0.0, blush=False, mark=None,
                ua1=-40.0, fa1=10.0, ua2=40.0, fa2=10.0,
                fx1=0.0, fx2=0.0, lift1=0.0, lift2=0.0, feet=1)


def face_of(name):
    p = base_pose()
    p.update(FACES[name])
    return p


def walk_pose(phase, speed=1.0):
    """The shuffle: feet lift alternately (never crossing), body bobs, arms counter-swing."""
    a = 2 * math.pi * phase
    p = face_of("mission")
    p["lift1"] = max(0.0, math.sin(a + 0.5)) * 9.0 * speed
    p["lift2"] = max(0.0, math.sin(a + 0.5 + math.pi)) * 9.0 * speed
    p["fx1"] = 3.4 * math.sin(a) * speed
    p["fx2"] = 3.4 * math.sin(a + math.pi) * speed
    p["bob"] = -2.6 * abs(math.cos(a)) * speed
    p["ua1"] = -40.0 - 17.0 * math.sin(a) * speed
    p["ua2"] = 40.0 + 17.0 * math.sin(a) * speed
    p["fa1"] = 10.0 + 5.0 * math.sin(a)
    p["fa2"] = 10.0 - 5.0 * math.sin(a)
    p["lean"] = 3.0 * speed
    return p


def blend(p0, p1, x):
    p = {}
    for k, v in p0.items():
        w = p1.get(k, v)

        def num(q):
            return isinstance(q, (int, float)) and not isinstance(q, bool)

        p[k] = v + (w - v) * x if (num(v) and num(w)) else (w if x >= 0.5 else v)
    return p


# ------------------------------------------------------------------ local path helpers
def _arc(cx, cy, rx, ry, a0, a1, n=16):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / (n - 1))),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / (n - 1)))) for i in range(n)]


def _smooth_line(pts, subdiv=7):
    """Catmull-Rom through hand-placed points (rounds the hairline)."""
    P = [(float(x), float(y)) for x, y in pts]
    if len(P) < 3:
        return P
    Q = [P[0]] + P + [P[-1]]
    out = []
    for i in range(1, len(Q) - 2):
        p0, p1, p2, p3 = Q[i - 1], Q[i], Q[i + 1], Q[i + 2]
        for k in range(subdiv):
            t = k / subdiv
            t2, t3 = t * t, t * t * t
            out.append((0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
                               (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
                               (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3),
                        0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
                               (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
                               (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)))
    out.append(P[-1])
    return out


def _rot(px, py, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return px * c - py * s, px * s + py * c


def _circ(rx, ry, n=44, wob=0.018, seed=3.0):
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        k = 1 + wob * snoise(i / n * 3.0, seed)
        out.append((math.cos(a) * rx * k, math.sin(a) * ry * k))
    return out


class _Lay:
    """One drawn element on its own canvas, addressed in sheet coordinates.

    `ink.Piece` wants points local to its own box; every layer here is described in absolute
    sheet points and converted on the way in, so pieces never clip their own drawing. The
    mirror (`flip`) is applied at that conversion, which mirrors the whole figure.
    """

    def __init__(self, pts, pad=26, mirror_x=None):
        self.mx = mirror_x
        pts = self.M(pts)
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        self.pc = Piece(min(xs) - pad, min(ys) - pad,
                        max(xs) - min(xs) + 2 * pad, max(ys) - min(ys) + 2 * pad)

    def M(self, pts):
        if self.mx is None:
            return [(float(x), float(y)) for x, y in pts]
        return [(self.mx * 2.0 - x, y) for x, y in pts]

    def L(self, pts):
        px, py = self.pc.x, self.pc.y
        return [(x - px, y - py) for x, y in self.M(pts)]

    def solid(self, pts):
        self.pc.solid(self.L(pts))

    def solid_ink(self, pts):
        self.pc.solid_ink(self.L(pts))

    def stroke(self, pts, w, **kw):
        self.pc.stroke(self.L(pts), w, **kw)

    def outline(self, pts, w, **kw):
        self.pc.outline(self.L(pts), w, **kw)

    def blob(self, x, y, rx, ry, **kw):
        lx, ly = self.L([(x, y)])[0]
        self.pc.blob(lx, ly, rx, ry, **kw)

    def dots_ellipse(self, x, y, rx, ry, cov=0.42):
        lx, ly = self.L([(x, y)])[0]
        self.pc.dots_ellipse(lx, ly, rx, ry, cov=cov)

    def paste(self, im):
        self.pc.paste(im)


# ------------------------------------------------------------------ limbs
def _tube(lay, pts, w0, w1, seed=0.0, lw=LW):
    """Cream limb with two inked edges — the outline is what keeps it out of blob territory."""
    P = _densify(pts, step=2.6)
    n = len(P)
    Lp, Rp, mid = [], [], []
    for i, (x, y) in enumerate(P):
        j0, j1 = max(0, i - 1), min(n - 1, i + 1)
        tx, ty = P[j1][0] - P[j0][0], P[j1][1] - P[j0][1]
        d = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / d, tx / d
        r = (w0 + (w1 - w0) * i / (n - 1)) * 0.5 * (1 + 0.05 * snoise(i * 0.09, seed))
        x2 = x + nx * 0.5 * snoise(i * 0.12, seed + 1)
        y2 = y + ny * 0.5 * snoise(i * 0.12, seed + 1)
        Lp.append((x2 + nx * r, y2 + ny * r))
        Rp.append((x2 - nx * r, y2 - ny * r))
        mid.append((x2, y2))
    lay.solid(Lp + Rp[::-1])
    lay.solid(ellipse_path(mid[-1][0], mid[-1][1], w1 * 0.5, w1 * 0.5, n=16, wob=0.04, seed=seed))
    lay.stroke(Lp, lw, seed=seed, taper=(0.02, 0.10), wob=0.3)
    lay.stroke(Rp, lw, seed=seed + 3.7, taper=(0.02, 0.10), wob=0.3)
    ex, ey = mid[-1]
    base = math.atan2(P[-1][1] - P[-2][1], P[-1][0] - P[-2][0])
    r = w1 * 0.5
    lay.stroke([(ex + r * math.cos(base - math.pi / 2 + math.pi * k / 8),
                 ey + r * math.sin(base - math.pi / 2 + math.pi * k / 8)) for k in range(9)],
               lw, seed=seed + 5, taper=(0.1, 0.1), wob=0.2)
    return mid[-1]


def _two_bone(hip, ankle, l1, l2, side):
    """Knee position for a hip→ankle reach; the knee bows outward, never backwards."""
    hx, hy = hip
    dx, dy = ankle[0] - hx, ankle[1] - hy
    d = max(abs(l1 - l2) + 0.5, min(math.hypot(dx, dy), l1 + l2 - 0.5))
    a = math.atan2(dy, dx)
    cosA = max(-1.0, min(1.0, (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)))
    ka = a + math.acos(cosA) * (1 if side > 0 else -1)
    return (hx + l1 * math.cos(ka), hy + l1 * math.sin(ka))


# ------------------------------------------------------------------ the figure
def draw_guy(im, cx, feet_y, pose, s=1.0, shade=True, flip=False):
    """Draw the character standing with its feet centred at (cx, feet_y)."""
    lean = pose.get("lean", 0.0)
    bob = pose.get("bob", 0.0) * s
    tilt = pose.get("head_tilt", 0.0)
    feet_dir = 1 if pose.get("feet", 1) >= 0 else -1
    mx = cx if flip else None
    lay = lambda pts, pad=26: _Lay(pts, pad=pad, mirror_x=mx)

    def X(x, y):
        """local (feet-origin) -> sheet: the upper body leans as a shear, then mirror."""
        x2 = cx + (x + lean * 0.55 * max(0.0, -(y - HIP_Y)) / 100.0) * s
        return (mx * 2.0 - x2 if flip else x2), feet_y + y * s + bob

    def D(x):
        """A signed horizontal offset that the mirror also has to flip."""
        return -x if flip else x

    # ---- ground shadow (halftone only, prints flat)
    sh = lay([(cx - 60 * s, feet_y - 10 * s), (cx + 60 * s, feet_y + 10 * s)], pad=30 * s)
    sh.dots_ellipse(cx, feet_y - 1 * s, 47 * s, 8.0 * s, cov=0.5)
    sh.paste(im)

    # ---- legs: hip -> ankle with a bent knee; feet stay planted
    hip_l, hip_r = X(-HIP_X, HIP_Y), X(HIP_X, HIP_Y)
    ank = [X(-(HIP_X + 1.0) + D(pose.get("fx1", 0.0)), ANKLE_Y - 3.0 - pose.get("lift1", 0.0) / s),
           X(HIP_X + 1.0 + D(pose.get("fx2", 0.0)), ANKLE_Y - 3.0 - pose.get("lift2", 0.0) / s)]
    # the lift lives in s-scaled units above, so pull the ankle up by the lifted amount
    ank = [(ax, ay - pose["lift%d" % (i + 1)] * s) for i, (ax, ay) in enumerate(ank)]
    # straight stub legs: the concept's legs are two touches of the pen, and a bent knee at
    # this size only reads as crossed lines
    legs = [[hip_l, (hip_l[0] + (ank[0][0] - hip_l[0]) * 0.55, hip_l[1] + (ank[0][1] - hip_l[1]) * 0.55), ank[0]],
            [hip_r, (hip_r[0] + (ank[1][0] - hip_r[0]) * 0.55, hip_r[1] + (ank[1][1] - hip_r[1]) * 0.55), ank[1]]]
    lpc = lay([p for lg in legs for p in lg], pad=30 * s)
    for leg, sd in zip(legs, (11.0, 23.0)):
        _tube(lpc, leg, 21 * s, 19 * s, seed=sd, lw=LW * s)
    lpc.paste(im)
    for k, (a_, sd) in enumerate(zip(ank, (11.0, 23.0))):
        lift = pose.get("lift%d" % (k + 1), 0.0)
        e = ellipse_path(a_[0], a_[1] + 2.0 * s, 16.0 * s, 8.5 * s, n=22, wob=0.04, seed=sd,
                         rot=D(math.radians(-2.0 * feet_dir) - 0.10 * min(1.0, lift / 9.0) * feet_dir))
        # add the extra offsets in the ankle's own (mirrored) frame
        e = [(a_[0] + D(px - a_[0]), a_[1] + 2.0 * s + (py - (a_[1] + 2.0 * s))) for px, py in e]
        sl = lay(e, pad=16 * s)
        sl.solid(e)
        sl.outline(e, LW * s, seed=sd, wob=0.35)
        sl.stroke([(a_[0] + D(-15.0 * s * 0.58), a_[1] + 2.0 * s + 8.0 * s * 0.52),
                   (a_[0] + D(15.0 * s * 0.50), a_[1] + 2.0 * s + 8.0 * s * 0.60)],
                  1.9 * s, seed=sd + 1, taper=(0.35, 0.35), wob=0.12)
        sl.paste(im)

    # ---- arms (behind the body; the hand is painted back on top of it)
    arms, tips = [], []
    for side, ua_k, fa_k in ((-1, "ua1", "fa1"), (1, "ua2", "fa2")):
        sx, sy = X(side * SHO_X, SHO_Y)
        ua = pose.get(ua_k, side * 9.0)
        fa = pose.get(fa_k, 6.0) * -side          # bend mirrored: "+" always folds inward
        kx = sx + D(UPARM * s * math.sin(math.radians(ua)))
        ky = sy + UPARM * s * math.cos(math.radians(ua))
        tx = kx + D(FOREARM * s * math.sin(math.radians(ua + fa)))
        ty = ky + FOREARM * s * math.cos(math.radians(ua + fa))
        arms.append([(sx, sy), (kx, ky), (tx, ty)])
    apc = lay([p for a_ in arms for p in a_], pad=30 * s)
    for arm, sd in zip(arms, (31.0, 43.0)):
        tips.append(_tube(apc, arm, 20 * s, 16 * s, seed=sd, lw=LW * s))
    apc.paste(im)

    # ---- body: a pear-shaped bean, a little wider at the hips
    bpts = [X(x, y) for x, y in BODY]
    bpc = lay(bpts, pad=24 * s)
    bpc.solid(bpts)
    bpc.outline(bpts, 5.0 * s, seed=5.0, wob=0.5)
    bpc.paste(im)
    for tip, sd in zip(tips, (31.0, 43.0)):
        hand = ellipse_path(tip[0], tip[1], 9.6 * s, 10.4 * s, n=20, wob=0.05, seed=sd)
        hp = lay(hand, pad=16 * s)
        hp.solid(hand)
        hp.outline(hand, LW * s, seed=sd, wob=0.35)
        hp.paste(im)

    # ---- head: circle + ink hair-cap + face
    hx, hy = X(pose.get("head_dx", 0.0), HEAD_CY)
    hy += pose.get("head_dy", 0.0) * s
    raw = _circ(HEAD_RX * s, HEAD_RY * s, n=44, seed=3.0)
    if tilt:
        raw = [_rot(px, py, D(tilt)) for px, py in raw]
    head = [(hx + px, hy + py) for px, py in raw]
    hpc = lay(head, pad=30 * s)
    hpc.solid(head)
    hpc.outline(head, 5.6 * s, seed=3.0, wob=0.4)
    _hair(hpc, hx, hy, s, D(tilt), D)
    catch = _face(hpc, hx, hy, s, pose, D(tilt), D)
    hpc.paste(im)
    for x, y, r in catch:                        # catch-lights on top of the pupils
        d = ellipse_path(x, y, r, r, n=12)
        cp = lay(d, pad=8 * s)
        cp.solid(d)
        cp.paste(im)
    _mark(im, pose, hx, hy, s, D)


def _hair(lay, hx, hy, s, tilt=0.0, D=None):
    """Ink hair-cap closed by a wavy hairline (one solid mass, no strands)."""
    D = D or (lambda v: v)
    rx, ry = HEAD_RX * s, HEAD_RY * s
    T = lambda x, y: _rot(x, y, tilt)
    th0 = math.atan2(HAIRLINE[0][1], HAIRLINE[0][0])
    th1 = math.atan2(HAIRLINE[-1][1], HAIRLINE[-1][0])
    while th1 < th0:
        th1 += 2 * math.pi
    outer, n = [], 34
    for k in range(n):
        t = th0 + (th1 - th0) * k / (n - 1)
        rr = 1.010 + 0.012 * math.sin(k * 0.8 + 4.0)
        ox, oy = T(rx * rr * math.cos(t), ry * rr * math.sin(t))
        outer.append((hx + ox, hy + oy - 1.0 * s))
    inner = [(hx + ox, hy + oy) for ox, oy in
             _smooth_line([T(xn * rx, yn * ry) for xn, yn in HAIRLINE])]
    inner[0], inner[-1] = outer[0], outer[-1]      # no straight chord across the temples
    lay.solid_ink(outer + inner[::-1])


def _face(lay, hx, hy, s, p, tilt=0.0, D=None):
    """Eyes, brows, mouth, blush. Returns catch-light discs, painted after the head."""
    D = D or (lambda v: v)
    open_ = p.get("eye", 0.9)
    # a smile settles around 0.30-0.40 once a walk pose blends into it, so the closed-happy
    # band has to reach past 0.4 or the beat ends on a half-lidded stare
    shape = ("happy" if open_ <= 0.44 else "half" if open_ < 0.62 else
             "wide" if open_ >= 1.05 else "round")
    edx = 28.0 * s
    erx = 15.0 * s * (1.10 if shape == "wide" else 1.0)
    ery = 17.5 * s
    cy = hy + 14.0 * s
    pr = 8.4 * s * max(0.16, p.get("pupil", 1.0))
    gaze = p.get("gaze", 0.0)
    catch = []

    def T(x, y):
        ox, oy = _rot(x - hx, y - hy, tilt)
        return hx + ox, hy + oy

    def F(side, dx, dy):
        """Face coordinates: side-aware so a mirrored head still turns the same way."""
        return T(hx + D(side * dx), hy + dy)

    for side, sd in ((-1, 71.0), (1, 83.0)):
        if shape == "happy":
            arc = [(px, cy + ery * 0.30 + py) for px, py in _arc(0, 0, erx * 1.12, ery * 1.0, 200, 340)]
            pc_pts = [(hx + D(side * edx) + D(px), py_) for px, py_ in arc]
            lay.stroke([T(*q) for q in pc_pts], 4.6 * s, seed=sd, taper=(0.22, 0.22), wob=0.35)
            continue
        ry = ery * (1.12 if shape == "wide" else (0.52 if shape == "half" else 1.0))
        eye = [T(hx + D(side * edx) + D(px), cy + py)
               for px, py in ellipse_path(0, 0, erx, ry, n=28, wob=0.03, seed=sd)]
        lay.solid(eye)
        pxx, pyy = T(hx + D(side * edx) + D((gaze * 5.2 - 1.0) * s), cy + 1.0 * s)
        if shape != "half":
            r = pr if shape != "wide" else pr * 0.88
            lay.blob(pxx, pyy, r, r * 1.06, seed=sd + 2)
            if r > 4.2 * s:
                catch.append((pxx - r * 0.34, pyy - r * 0.42, r * 0.30))
        lay.outline(eye, 4.6 * s, seed=sd, wob=0.25)
        if shape == "half":                     # a lid across the flattened eye
            a0 = T(hx + D(side * edx) - erx * 1.02, cy - ry * 0.30)
            a1 = T(hx + D(side * edx) + erx * 1.02, cy - ry * 0.30)
            lay.stroke([a0, ((a0[0] + a1[0]) / 2, (a0[1] + a1[1]) / 2 - 1.6 * s), a1],
                       4.2 * s, seed=sd + 4, taper=(0.25, 0.25), wob=0.25)

    # brows: only when they carry an expression (the hair-cap hides a neutral face)
    if p.get("brow", 0.0) > 1.5 or abs(p.get("brow_ang", 0.0)) > 6.0:
        for side, sd in ((-1, 101.0), (1, 111.0)):
            by = cy - ery * 1.24 - p.get("brow", 0.0) * s
            drop = p.get("brow_ang", 0.0) * 0.28 * s
            inner = T(hx + D(side * (edx - erx * 0.60)), by + 2.2 * s + drop)
            outer = T(hx + D(side * (edx + erx * 0.64)), by - 1.6 * s - drop * 0.55)
            lay.stroke([inner, ((inner[0] + outer[0]) / 2, (inner[1] + outer[1]) / 2 - 1.4 * s),
                        outer], 4.4 * s, seed=sd, taper=(0.18, 0.30), wob=0.35)

    # nose: a two-stroke tick
    lay.stroke([T(hx + 3 * s, cy + 16 * s), T(hx + 6 * s, cy + 22 * s), T(hx + 1 * s, cy + 24 * s)],
               3.2 * s, seed=91, taper=(0.3, 0.3), wob=0.3)

    m, mo = p.get("mouth", "line"), p.get("mopen", 0.0)
    my = cy + 37.0 * s
    mw = 1.15 * s
    M = lambda x, y: T(hx + D(x * mw), my + y * mw)

    if m == "o":
        mx_, myy = M(0, 0)
        o = ellipse_path(mx_, myy, 6.4 * s * (0.72 + 0.42 * mo), 8.0 * s * (0.50 + 0.75 * mo),
                         n=18, wob=0.05, seed=97)
        lay.solid(o)
        lay.outline(o, 3.8 * s, seed=97, wob=0.25)
    elif m == "laugh":
        d = (9.0 + 11.0 * min(1.0, mo)) * s
        top = [M(-11.5 + 23.0 * k / 10, -1.4 * math.sin(math.pi * k / 10)) for k in range(11)]
        bot = [M(-11.5 + 23.0 * k / 10, (d / s - 1.0) * math.sin(math.pi * k / 10))
               for k in range(10, -1, -1)]
        path = top + bot[1:-1]
        lay.solid(path)
        lay.stroke(path, 4.4 * s, seed=93, taper=(0.05, 0.05), wob=0.3, close=True)
    elif m == "smile":
        lay.stroke([M(-11, -1.0), M(-5, 4.0), M(1, 4.6), M(6, 3.6), M(11, -1.6)],
                   4.6 * s, seed=99, taper=(0.2, 0.2), wob=0.3)
    elif m == "smirk":
        lay.stroke([M(-10, 1.0), M(-2, 3.0), M(6, 2.0), M(12, -4.0)],
                   4.6 * s, seed=99, taper=(0.2, 0.2), wob=0.3)
    elif m == "flat":
        lay.stroke([M(-10, 0.5), M(10, 0.0)], 4.4 * s, seed=99, taper=(0.3, 0.3), wob=0.2)
    elif m == "wobble":
        lay.stroke([M(-12 + 24 * k / 8, 2.2 * math.sin(k / 8 * 3.2 * math.pi)) for k in range(9)],
                   4.2 * s, seed=95, taper=(0.25, 0.25), wob=0.25)
    else:
        lay.stroke([M(-9, -0.6), M(-3, 2.6), M(3, 2.4), M(9, -1.2)],
                   4.4 * s, seed=99, taper=(0.28, 0.28), wob=0.3)

    if p.get("blush"):
        for side, sd in ((-1, 131.0), (1, 141.0)):
            bx, by = T(hx + D(side * (edx + erx * 0.64)), cy + ery * 1.16)
            for k in range(3):
                x0 = bx - D(side * (2.0 + k * 4.0) * s)
                lay.stroke([(x0, by - 4.0 * s), (x0 + D(side * 4.0 * s), by + 4.0 * s)],
                           2.4 * s, seed=sd + k, taper=(0.3, 0.3), wob=0.15)
    return catch


def _mark(im, pose, hx, hy, s, D=lambda v: v):
    """One red mark beside the head: `?!` when startled, `!` when it lands."""
    from .ink import RED, marker
    m = pose.get("mark")
    if not m:
        return
    x, y = hx + D(HEAD_RX * s * 1.10), hy - HEAD_RY * s * 0.16
    marker(im, (x + D(10 * s), y), m, size=int(46 * s), color=RED, seed=3.0, jitter=1.1 * s)
