"""2025+ Tesla Model Y 'Juniper' exterior as explicit smooth meshes (own geometry, NO logo/text), traced from Tesla's official
side-profile press photo (Jan 2025) and checked against the official 3/4 front + 3/4 rear photos (tools/compare_modely.py).
Frame: metres, nose -x, ground z = 0, wheelbase centre x = 0 (WB 2.89), driver side = -y; L 4.79, W 1.92 (no mirrors).
One unified outer section per x (rocker -> haunch -> side crease -> shoulder -> window line -> side glass -> roof) skinned with
monotone-cubic (PCHIP) profiles and Catmull-Rom sections at high subdivision, so body and glass share the exact same surface:
  body  = painted shell (greenhouse cut flat at the window line between cowl and C-pillar; hood/hatch keep their crown)
  glass = black glass greenhouse + glass roof + rear window, 4 mm proud of the same surface (continuous fastback, no step)
Details: crisp thin full-width front light bar on the hood leading edge, low black intake, ducktail spoiler lip with the
full-width rear light bar on the curve beneath it, black diffuser, mirrors, flush handles, door seams, black arch trims and
rockers, fender camera; 19in aero wheels.  build() -> dict(body=(geo, sub), glass=geo, wheels=[(pos, rot, geo, sub)])."""
import math
from asm_kit import tube

XF, XR = -1.445, 1.445
WR = 0.356                     # 255/45 R19 -> OD 0.712 m
TRK = 0.852
L2 = 2.395
HS = 1.0                       # true photo heights (crossover stance)
PX = [(48, -L2), (232, XF), (960, XR), (1155, L2)]
GROUND_PX, ZS = 505, 237.6
def px2x(p):
    for (a, xa), (b, xb) in zip(PX, PX[1:]):
        if p <= b or b == PX[-1][0]: return xa + (xb - xa) * (p - a) / (b - a)
def pz(y): z = (GROUND_PX - y) / ZS; return 0.30 + (z - 0.30) * HS if z > 0.30 else z
def prof(pts): return [(px2x(a), pz(b)) for a, b in pts]
def pchip(pts):
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]; n = len(xs)
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]; d = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    m = [0.0] * n; m[0], m[-1] = d[0], d[-1]
    for i in range(1, n - 1):
        if d[i - 1] * d[i] <= 0: m[i] = 0.0
        else:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]; m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    def f(x):
        if x <= xs[0]: return ys[0]
        if x >= xs[-1]: return ys[-1]
        i = max(0, min(n - 2, next(k for k in range(n - 1) if xs[k + 1] >= x)))
        t = (x - xs[i]) / h[i]; t2, t3 = t * t, t * t * t
        return (2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * h[i] * m[i] + (-2 * t3 + 3 * t2) * ys[i + 1] + (t3 - t2) * h[i] * m[i + 1]
    return f
# side profile (px in the official 1200x628 side photo)
ztop = pchip(prof([(48, 392), (51, 350), (56, 330), (63, 318), (80, 306), (110, 296), (150, 281), (200, 265), (250, 254), (300, 245), (328, 238),
                   (350, 227), (390, 201), (440, 171), (490, 147), (540, 132), (600, 123), (650, 119), (700, 118), (760, 120), (820, 126), (880, 134),
                   (940, 146), (1000, 162), (1050, 181), (1095, 199), (1122, 211), (1134, 216), (1139, 220), (1142, 232), (1145, 252), (1149, 280), (1152, 310), (1154, 333), (1155, 350)]))
zbot = pchip(prof([(48, 396), (51, 428), (58, 442), (72, 450), (110, 457), (160, 460), (300, 461), (900, 461), (1050, 458), (1100, 452), (1125, 444),
                   (1138, 433), (1146, 420), (1151, 404), (1154, 384), (1155, 366)]))
BELT = pchip(prof([(322, 241), (400, 244), (470, 245), (560, 241), (650, 236), (750, 228), (850, 215), (900, 207), (930, 197), (965, 183), (1005, 167), (1030, 160)]))
X_COWL, X_Q = px2x(326), px2x(1003)
hw = pchip([(-L2, 0.25), (-2.385, 0.50), (-2.36, 0.66), (-2.32, 0.745), (-2.26, 0.825), (-2.18, 0.882), (-2.05, 0.925), (-1.85, 0.948), (-1.5, 0.957),
            (-1.0, 0.957), (-0.2, 0.950), (0.8, 0.954), (1.45, 0.962), (1.75, 0.955), (1.9, 0.945), (2.05, 0.925), (2.15, 0.897), (2.25, 0.855), (2.30, 0.82),
            (2.34, 0.775), (2.37, 0.725), (L2, 0.66)])
SHL = pchip(prof([(322, 241), (470, 245), (650, 237), (780, 228), (860, 226), (930, 229), (1000, 234), (1060, 239), (1100, 242), (1130, 246), (1150, 250)]))
def crown(x): return min(0.07, 0.25 * (ztop(x) - zbot(x)))
def zshoulder(x):
    """shoulder line (top of the painted side / haunch); greenhouse + hatch rise above it."""
    zt = ztop(x)
    if x <= X_COWL: return zt - crown(x)
    return min(SHL(x), zt - crown(x))
def zwin(x):
    """window line (lower edge of the side glass); equals the shoulder except at the C-pillar where it sweeps up to the roof."""
    zt = ztop(x); zs = zshoulder(x)
    if cabin(x): return max(zs, min(BELT(x), zt - crown(x)))
    return zs if x <= X_COWL else zt - 0.004
def zbelt(x): return zshoulder(x)
ARCH_R = 0.425
def arch(x):
    for xw in (XF, XR):
        d = abs(x - xw)
        if d < ARCH_R: return WR + math.sqrt(ARCH_R * ARCH_R - d * d)
    return None
def catmull(cp, segs):
    out = []
    for i in range(len(cp) - 1):
        p0 = cp[max(0, i - 1)]; p1 = cp[i]; p2 = cp[i + 1]; p3 = cp[min(len(cp) - 1, i + 2)]
        for k in range(segs[i]):
            t = k / segs[i]; t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2 + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in (0, 1)))
    out.append(cp[-1]); return out
SEG = [4, 5, 4, 6, 4, 3, 5, 3, 6, 6, 6, 6]          # 13 control points -> 12 segments
GL0 = sum(SEG[:8])                                  # index of the window-line point (P8) in the sampled half section
def full_half(x):
    """unified outer half section, bottom centre -> side -> roof centre (y >= 0)."""
    w, zb, zt = hw(x), zbot(x), ztop(x); zs = zshoulder(x); zw = max(zs, min(zwin(x), zt - 0.004)); H = zt - zb
    zcr = zs - min(0.13, 0.28 * (zs - zb))                         # side crease / character line
    zmx = zb + 0.47 * (zcr - zb)                                   # widest point (haunch)
    h = zt - zs; k = min(1.0, h / 0.30)
    wr = (w - 0.22) + (0.60 - (w - 0.22)) * k                      # roof edge (hood/hatch crown when h is small)
    tt = max(0.0, min(1.0, (x - 1.95) / 0.40)); tt = tt * tt * (3 - 2 * tt)   # tail: sides curve in (rounded, bulging tail)
    ys = w - 0.105 - 0.13 * tt                                     # shoulder top (side tucks in above the haunch)
    def gl(f, bow=0.010):                                          # point on the greenhouse side (shoulder -> roof edge), slightly bowed out
        return (ys + (wr - ys) * f + bow * k * math.sin(math.pi * f), zs + (zt - 0.045 * k - zs) * f)
    fw = 0.0 if h < 1e-4 else max(0.0, min(0.92, (zw - zs) / max(1e-4, (zt - 0.045 * k - zs))))
    p8 = gl(fw); p9 = gl(fw + (1 - fw) * 0.5)
    kb = 0.0 if x < 1.8 else 0.45 * max(0.0, min(1.0, (zb - 0.30) / 0.25))   # tail: curved section bottom -> rear face convex in plan
    kb = max(0.0, min(kb, 0.30 * (zcr - zb) - 0.02))
    cp = [(0.0, zb), (0.55 * w, zb + 0.30 * kb), (w - 0.12 - 0.08 * tt, zb + 0.006 + 0.85 * kb), (w - 0.055 - 0.03 * tt, zb + max(min(0.09, 0.3 * H), 0.95 * kb + 0.03)), (w, max(zmx, zb + 1.05 * kb + 0.06)), (w - 0.018 - 0.03 * tt, zcr - min(0.035, 0.1 * H)),
          (w - 0.038 - 0.07 * tt, zcr + 0.004), (ys, zs - 0.002), (p8[0], p8[1] + 0.003), p9, (wr, zt - 0.045 * k - 0.004),
          (0.55 * wr, zt - 0.005), (0.0, zt)]
    a = arch(x)
    if a is not None:
        lim = zcr - 0.03
        cp = [(y, max(z, min(a, lim))) if (1 < i <= 4 and z < a) else (y, z) for i, (y, z) in enumerate(cp)]
    return catmull(cp, SEG)
def cabin(x): return X_COWL < x < X_Q
def body_half(x):
    pts = full_half(x)
    if not cabin(x): return pts
    zc = pts[GL0][1]
    return pts[:GL0 + 1] + [(y, zc) for y, z in pts[GL0 + 1:]]
def offset(half, d):
    out = []
    for i, (y, z) in enumerate(half):
        a = half[max(0, i - 1)]; b = half[min(len(half) - 1, i + 1)]; ty, tz = b[0] - a[0], b[1] - a[1]; l = math.hypot(ty, tz) or 1
        out.append((y + d * tz / l, z - d * ty / l))
    return out
def ring(half, x):
    return [(x, y, z) for y, z in half] + [(x, -y, z) for y, z in reversed(half[1:-1])]
def skin(xs, half_fn, closed_ring=True, caps=True):
    rings = [ring(half_fn(x), x) if closed_ring else [(x, y, z) for y, z in half_fn(x)] for x in xs]
    n = len(rings[0]); V = [[round(v, 4) for v in p] for r in rings for p in r]; F = []
    m = n if closed_ring else n - 1
    for i in range(len(rings) - 1):
        for k in range(m):
            a, b = i * n + k, i * n + (k + 1) % n; c, d = a + n, b + n
            F += [[a, b, c], [b, d, c]]
    if caps:
        for i, flip in ((0, True), (len(rings) - 1, False)):
            base = len(V); r = rings[i]; cz = sum(p[2] for p in r) / n
            V += [[round(v, 4) for v in p] for p in r] + [[round(r[0][0], 4), 0.0, round(cz, 4)]]
            for k in range(n):
                a, b = base + k, base + (k + 1) % n
                F.append([base + n, b, a] if flip else [base + n, a, b])
    return V, F
def xs_dense(x0, x1, n):
    xs = [x0 + (x1 - x0) * (0.5 - 0.5 * math.cos(math.pi * k / n)) for k in range(n + 1)]       # denser at the ends (nose / tail)
    extra = [xw + s * ARCH_R * f for xw in (XF, XR) for s in (-1, 1) for f in (0.995, 0.97)]
    return sorted(set(round(x, 4) for x in xs + [e for e in extra if x0 < e < x1]))
def width_at(x, z, fn=None):
    half = (fn or body_half)(x); best = 0.0
    for (y0, z0), (y1, z1) in zip(half, half[1:]):
        if (z0 - z) * (z1 - z) <= 0 and z0 != z1: best = max(best, y0 + (y1 - y0) * (z - z0) / (z1 - z0))
    return best
_SEC = {}
def _sec(x):
    k = round(x, 4)
    if k not in _SEC: _SEC[k] = body_half(k)
    return _SEC[k]
def _inside(half, y, z):
    poly = half + [(0.0, half[-1][1]), (0.0, half[0][1])]; c = False
    for (y0, z0), (y1, z1) in zip(poly, poly[1:] + poly[:1]):
        if (z0 > z) != (z1 > z) and y < y0 + (y1 - y0) * (z - z0) / (z1 - z0): c = not c
    return c
def end_contour(z, front=True, n=41, inset=0.0, ymax_frac=0.985, depth=0.7):
    """surface points of the nose (front) / tail (rear) at height z: for each y, the first x (scanning in from the end) inside the body."""
    st = 0.002; xs = [(-L2 + st * k) if front else (L2 - st * k) for k in range(int(depth / st) + 1)]
    wmax = max(width_at(x, z) for x in xs[::25]) * ymax_frac; pts = []
    if depth < 0.7: wmax = max(width_at(x, z) for x in xs[::5]) * ymax_frac
    for j in range(n):
        y = -wmax + 2 * wmax * j / (n - 1)
        for x in xs:
            if _inside(_sec(x), abs(y), z):
                pts.append([round(x + (-inset if front else inset), 4), round(y, 4), round(z, 4)]); break
    return pts
def proud(pts, d, front):
    """offset contour points outward in plan (normal of the polyline)."""
    out = []
    for i, p in enumerate(pts):
        a = pts[max(0, i - 1)]; b = pts[min(len(pts) - 1, i + 1)]; tx, ty = b[0] - a[0], b[1] - a[1]; l = math.hypot(tx, ty) or 1
        nx, ny = ty / l, -tx / l
        if (nx > 0) == front: nx, ny = -nx, -ny
        out.append([round(p[0] + d * nx, 4), round(p[1] + d * ny, 4), p[2]])
    return out
def band(z0, z1, front, ymax_frac=0.985, n=61, d=0.006, rows=None, wrap=0.7):
    """strip on the nose/tail surface between heights z0..z1 (several contour rows so it hugs curved faces)."""
    rows = rows or max(2, int(abs(z1 - z0) / 0.03) + 2)
    R = []
    for r in range(rows):
        z = z0 + (z1 - z0) * r / (rows - 1); R.append(proud(end_contour(z, front, n, 0, ymax_frac, depth=wrap), d, front))
    m = min(len(q) for q in R); V = [p for q in R for p in q[:m]]; F = []
    for r in range(rows - 1):
        for k in range(m - 1):
            a, b = r * m + k, (r + 1) * m + k; F += [[a, a + 1, b], [a + 1, b + 1, b]]
    return dict(type="poly", verts=V, faces=F)
def glass_mesh():
    xs = [x for x in xs_dense(X_COWL + 0.004, X_Q - 0.004, 120)]
    def gh(x):
        p = offset(full_half(x), 0.004)[GL0:]
        return [(0.0, p[0][1] - 0.02)] + [(p[0][0], p[0][1] - 0.02)] + p
    V, F = skin(xs, gh)
    # rear window (hatch glass): roof part of the same section behind the C-pillar, 4 mm proud, up to the spoiler lip
    xr = xs_dense(X_Q - 0.06, px2x(1118), 50)
    RS = sum(SEG[:9]) + 2
    def rw(x):
        p = offset(full_half(x), 0.004)[RS:]
        return [(-y, z) for y, z in p] + list(reversed(p[:-1]))      # -edge .. centre .. +edge (open strip)
    V2, F2 = skin(xr, rw, closed_ring=False, caps=False)
    o = len(V); V += V2; F += [[a + o, b + o, c + o] for a, b, c in F2]
    return dict(type="poly", verts=V, faces=F)
def build(PAINT, GLASS, BLACK, WHITE_L, RED_L, TIRE, RIM, RIMD):
    V, F = skin(xs_dense(-L2, L2, 300), body_half)
    sub = []
    # front: crisp thin light bar right on the hood leading edge + headlamp ends; low black intake
    zl = ztop(px2x(63)) - 0.016
    sub.append(dict(geo=band(zl - 0.007, zl + 0.007, True, 0.95, d=0.006), **dict(WHITE_L, emitStrength=3.0)))
    for s in (-1, 1):
        pts = [p for p in proud(end_contour(zl, True, 81, 0, 0.955), 0.008, True) if s * p[1] > 0.60]
        sub.append(dict(geo=tube(pts, 0.012, 8), **dict(WHITE_L, emitStrength=3.0)))
    sub.append(dict(geo=band(0.27, 0.37, True, 0.56, d=0.007), side="double", **BLACK))
    # rear: ducktail spoiler lip along the top edge of the tail; full-width light bar on the curve under it; black diffuser
    zr = pz(244)                                                   # rear light bar height, on the curve just under the ducktail lip
    sub.append(dict(geo=band(zr - 0.05, zr + 0.04, False, 0.995, d=0.006, wrap=0.22), color=[0.02, 0.006, 0.007], metal=0.0, rough=0.55, side="double"))   # dark lamp band
    sub.append(dict(geo=band(zr - 0.016, zr + 0.016, False, 0.99, d=0.011, wrap=0.22), side="double", **dict(RED_L, emitStrength=1.8)))
    sub.append(dict(geo=band(0.22, 0.52, False, 0.90, d=0.010), side="double", **BLACK))
    # side: mirrors, flush handles, door seams, black rockers, arch trims, wheel-well liners, fender camera
    xm = px2x(392); zm = zbelt(xm) + 0.075
    for s in (-1, 1):
        wy = hw(xm) - 0.15
        sub += [dict(geo=dict(type="box", size=[0.20, 0.17, 0.10], bevel=0.045), pos=[xm + 0.05, s * (wy + 0.17), zm + 0.02], rot=[0, 0, s * -8], **PAINT),
                dict(geo=dict(type="box", size=[0.12, 0.10, 0.05], bevel=0.02), pos=[xm, s * (wy + 0.06), zm - 0.02], **BLACK)]
        for px, pzz in ((615, 276), (868, 266)):
            x = px2x(px); z = pz(pzz); sub.append(dict(geo=dict(type="box", size=[0.19, 0.012, 0.02], bevel=0.005), pos=[x, s * (width_at(x, z) + 0.001), z], **BLACK))
        for px in (352, 655, 905):
            x = px2x(px); z0, z1 = zbot(x) + 0.08, zbelt(x) - 0.02; zz = [z0 + (z1 - z0) * k / 14 for k in range(15)]
            sub.append(dict(geo=tube([[round(x + (0.06 * (k / 14) ** 2 if px == 905 else 0), 4), round(s * (width_at(x + (0.06 * (k / 14) ** 2 if px == 905 else 0), z) + 0.001), 4), round(z, 4)]
                                      for k, z in enumerate(zz)], 0.004, 6), color=[0.10, 0.012, 0.014], rough=0.6))
        x0, x1 = XF + ARCH_R + 0.03, XR - ARCH_R - 0.03
        sub.append(dict(geo=dict(type="box", size=[x1 - x0, 0.03, 0.09], bevel=0.012), pos=[(x0 + x1) / 2, s * (hw(0) - 0.035), zbot(0) + 0.045], **BLACK))
        for xw in (XF, XR):
            pts = []
            for k in range(41):
                a = math.pi * k / 40; x = xw - ARCH_R * math.cos(a); z = WR + ARCH_R * math.sin(a) + 0.008
                pts.append([round(x, 4), round(s * (width_at(x, min(z, 0.9)) - 0.004), 4), round(z, 4)])
            sub.append(dict(geo=tube(pts, 0.013, 8), **BLACK))
            sub.append(dict(geo=dict(type="cyl", r=ARCH_R - 0.01, h=0.02, seg=48), pos=[xw, s * 0.62, WR], rot=[90, 0, 0], color=[0.02, 0.02, 0.022], rough=0.9))
        xc = px2x(318); zc = pz(232)
        sub.append(dict(geo=dict(type="box", size=[0.08, 0.02, 0.03], bevel=0.008), pos=[xc, s * (width_at(xc, zc) + 0.002), zc], **BLACK))
    wheels = []
    def blade(th0, H):
        V, F = [], []; N = 10
        for k in range(N + 1):
            t = k / N; r = 0.052 + 0.188 * t; th = th0 + 0.62 * t; ha = 0.105 - 0.055 * t; z = H + 0.004 + 0.012 * (1 - t) ** 1.5
            for a in (th - ha, th + ha): V.append([round(r * math.cos(a), 4), round(r * math.sin(a), 4), round(z, 4)])
        for k in range(N): a = 2 * k; F += [[a, a + 2, a + 1], [a + 1, a + 2, a + 3]]
        return dict(type="poly", verts=V, faces=F)
    FACE = dict(color=[0.05, 0.052, 0.056], metal=0.5, rough=0.35)
    BLADE = dict(color=[0.19, 0.195, 0.205], metal=0.65, rough=0.28)
    for i, (x, s) in enumerate(((XF, -1), (XF, 1), (XR, -1), (XR, 1))):
        H = 0.255
        rsub = [dict(geo=dict(type="cyl", r=0.242, h=0.02, seg=72), pos=[0, 0, H - 0.016], **FACE),
                dict(geo=dict(type="torus", r=0.238, tube=0.012), pos=[0, 0, H - 0.004], **BLADE),
                dict(geo=dict(type="cyl", r=0.05, h=0.026, seg=32), pos=[0, 0, H - 0.008], **BLADE)]
        rsub += [dict(geo=blade(2 * math.pi * k / 14, H), side="double", **BLADE) for k in range(14)]
        wheels.append(((x, s * (TRK - H / 2), WR), (-90 * s, 0, 0), dict(type="cyl", r=WR, h=H, seg=72), rsub))
    return dict(body=(dict(type="poly", verts=V, faces=F), sub), glass=(glass_mesh(), pillars()), wheels=wheels)
def pillars():
    """matte black B and C pillars on the glass (window line -> roof edge), both sides; subs of the glass part."""
    out = []; RS = sum(SEG[:10]); MAT = dict(color=[0.012, 0.012, 0.014], metal=0.0, rough=0.75)
    for px, wd in ((585, 0.075), (768, 0.06)):
        xc = px2x(px)
        for s in (-1, 1):
            V, F = [], []
            xs = [xc - wd / 2, xc + wd / 2]
            for x in xs:
                pts = offset(full_half(x), 0.008)[GL0:RS + 1]
                V += [[round(x, 4), round(s * y, 4), round(z, 4)] for y, z in pts]
            n = len(V) // 2
            for k in range(n - 1): F += [[k, k + 1, n + k], [k + 1, n + k + 1, n + k]]
            out.append(dict(geo=dict(type="poly", verts=V, faces=F), side="double", **MAT))
    return out
