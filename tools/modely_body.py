"""2025+ Tesla Model Y 'Juniper' exterior as explicit meshes (own geometry, NO logo/text), traced from Tesla's official
side-profile press photo (Glacier Blue, Jan 2025) and checked against the official 3/4 front + rear photos.
Frame: metres, nose -x, ground z = 0, wheelbase centre x = 0 (WB 2.89), driver side = -y; L 4.79, W 1.92 (no mirrors), H 1.62.
Silhouette: short hood, long fast windshield, roof peak over the B-pillar, sloping fastback roofline into a ducktail lip.
Pieces: body (painted shell, open greenhouse = flat deck at the belt line, wheel arches), glass (black glass greenhouse +
glass roof as one shell), detail subs (full-width thin front light bar + headlamp ends, black lower intake, full-width rear
light bar wrapping the corners, black rear diffuser, rear window, mirrors, flush handles, door seams, black arch trims,
black rockers, fender camera), wheels (19in aero, 10 curved spokes).
build() -> dict(body=(geo, sub), glass=geo, wheels=[(pos, rot, geo, sub)]); used by tools/obj_model_y.py."""
import math
from asm_kit import tube

XF, XR = -1.445, 1.445
WR = 0.356                     # 255/45 R19 -> OD 0.712 m
TRK = 0.852                    # wheel centre |y| of the tyre centre plane
L2 = 2.395
# ---- side profile traced from the official side photo (px in the 1200x628 image) -> metres
PX = [(48, -L2), (232, XF), (960, XR), (1155, L2)]
GROUND_PX, ZS = 505, 237.6
def px2x(p):
    for (a, xa), (b, xb) in zip(PX, PX[1:]):
        if p <= b or b == PX[-1][0]: return xa + (xb - xa) * (p - a) / (b - a)
def pz(y): return (GROUND_PX - y) / ZS
def prof(pts): return [(round(px2x(a), 4), round(pz(b), 4)) for a, b in pts]
TOP = prof([(48, 374), (54, 348), (64, 329), (77, 315), (95, 302), (120, 289), (150, 274), (200, 261), (250, 252), (300, 243), (330, 237), (350, 227), (390, 201),
            (440, 171), (490, 147), (540, 132), (600, 124), (650, 120), (700, 118), (800, 124), (900, 137), (950, 149), (1000, 164), (1050, 184),
            (1100, 203), (1132, 213), (1146, 224), (1151, 236), (1155, 252)])
BOT = prof([(48, 410), (54, 429), (64, 441), (77, 448), (120, 462), (300, 466), (900, 466), (1060, 462), (1110, 452), (1140, 440), (1151, 428), (1155, 412)])
BELT = prof([(322, 239), (400, 243), (470, 245), (560, 241), (650, 236), (750, 227), (850, 214), (900, 206), (930, 196), (965, 182), (1005, 166)])
X_COWL, X_Q = px2x(328), px2x(1005)
HW = [(-L2, 0.45), (-2.38, 0.62), (-2.35, 0.74), (-2.30, 0.82), (-2.22, 0.875), (-2.10, 0.91), (-1.9, 0.94), (-1.6, 0.958), (-1.1, 0.958), (0.0, 0.948),
      (0.9, 0.955), (1.45, 0.962), (1.95, 0.945), (2.1, 0.925), (2.25, 0.885), (2.32, 0.835), (2.36, 0.77), (2.385, 0.67), (L2, 0.50)]
def lin(pts, x):
    if x <= pts[0][0]: return pts[0][1]
    for (a, va), (b, vb) in zip(pts, pts[1:]):
        if a <= x <= b: return va + (vb - va) * (x - a) / (b - a)
    return pts[-1][1]
def sm(pts, x, w=0.08, n=7):
    return sum(lin(pts, x + w * (k / (n - 1) - 0.5)) for k in range(n)) / n
def ztop(x): return sm(TOP, x, 0.05)
def zbot(x): return sm(BOT, x, 0.10)
def hw(x): return sm(HW, x, 0.06)
def zbelt(x):
    if x <= X_COWL: return ztop(x)
    if x >= X_Q: return ztop(x)
    return min(ztop(x), sm(BELT, x, 0.10))
ARCH_R = 0.455
def arch(x):
    for xw in (XF, XR):
        d = abs(x - xw)
        if d < ARCH_R: return WR + math.sqrt(ARCH_R * ARCH_R - d * d)
    return None
# ---- cross-sections
def catmull(cp, segs):
    out = []
    for i in range(len(cp) - 1):
        p0 = cp[max(0, i - 1)]; p1 = cp[i]; p2 = cp[i + 1]; p3 = cp[min(len(cp) - 1, i + 2)]
        for k in range(segs[i]):
            t = k / segs[i]; t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2 + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in (0, 1)))
    out.append(cp[-1]); return out
BSEG = [3, 3, 2, 4, 4, 2, 3, 4, 4]
def body_half(x):
    """half section, bottom centre -> outer side -> top centre (y >= 0)."""
    w, zb, zd = hw(x), zbot(x), zbelt(x)
    cabin = X_COWL < x < X_Q
    zsh = zd - (0.06 if cabin else 0.15)                  # shoulder (crease) just under the belt / fender roll-over
    zmax = zb + 0.50 * (zsh - zb)                          # widest point (haunch)
    cp = [(0.0, zb), (0.60 * w, zb), (w - 0.10, zb + 0.005), (w - 0.055, zb + 0.08), (w, zmax), (w - 0.045, zsh),
          (w - (0.07 if cabin else 0.14), zd - (0.004 if cabin else 0.05)), ((w - 0.15) if cabin else 0.55 * w, zd - (0.0 if cabin else 0.014)), (0.30 * w, zd), (0.0, zd)]
    pts = catmull(cp, BSEG)
    a = arch(x)
    if a is not None:
        pts = [(y, max(z, min(a, zsh - 0.02))) if (y > 0.64 and z < a) else (y, z) for y, z in pts]
    return pts
GSEG = [1, 2, 3, 4, 3, 3]
def glass_half(x):
    zb, zt = zbelt(x), ztop(x); w = hw(x)
    h = max(0.0, zt - zb)
    wb = w - 0.08                                         # glass base, inboard of the shoulder (tumblehome)
    wr = min(wb, 0.53 + 0.14 * max(0.0, (px2x(420) - x)) / 0.6) if h > 0.02 else wb
    cp = [(0.0, zb - 0.02), (wb - 0.01, zb - 0.02), (wb, zb), (wb - 0.06 - 0.13 * min(1, h / 0.5), zb + 0.55 * h), (wr, zt - 0.045 * min(1, h / 0.2)),
          (wr - 0.15, zt - 0.006 * min(1, h / 0.2)), (0.0, zt)]
    return catmull(cp, GSEG)
def ring(half, x):
    """full closed ring from a half section: right side bottom->top, then mirrored left top->bottom (centre points shared)."""
    r = [(x, y, z) for y, z in half]
    l = [(x, -y, z) for y, z in reversed(half[1:-1])]
    return r + l
def skin(xs, half_fn):
    rings = [ring(half_fn(x), x) for x in xs]
    n = len(rings[0]); V = [list(map(lambda v: round(v, 4), p)) for r in rings for p in r]; F = []
    for i in range(len(rings) - 1):
        for k in range(n):
            a, b = i * n + k, i * n + (k + 1) % n; c, d = a + n, b + n
            F += [[a, b, c], [b, d, c]]
    for i, flip in ((0, True), (len(rings) - 1, False)):          # end caps (own verts -> crisp edge)
        base = len(V); r = rings[i]; cz = sum(p[2] for p in r) / n
        V += [list(map(lambda v: round(v, 4), p)) for p in r] + [[round(r[0][0], 4), 0.0, round(cz, 4)]]
        for k in range(n):
            a, b = base + k, base + (k + 1) % n
            F.append([base + n, b, a] if flip else [base + n, a, b])
    return V, F
def xs_body(n=150):
    xs = [-L2 + 2 * L2 * (k / n) for k in range(n + 1)]
    extra = [xw + s * math.sqrt(max(0, 1 - f * f)) * ARCH_R for xw in (XF, XR) for s in (-1, 1) for f in (0.02, 0.06)]
    return sorted(set([round(x, 4) for x in xs + extra]))
# ---- surface helpers
def width_at(x, z):
    """outer half width of the body section at height z (upper part)."""
    half = body_half(x); best = 0.0
    for (y0, z0), (y1, z1) in zip(half, half[1:]):
        if (z0 - z) * (z1 - z) <= 0 and z0 != z1:
            best = max(best, y0 + (y1 - y0) * (z - z0) / (z1 - z0))
    return best
def end_contour(z, front=True, n=33, inset=0.004, ymax_frac=0.985):
    """points following the nose (front) or tail (rear) surface at height z, y from -ymax..ymax."""
    xs = [(-L2 + 0.6 * k / 200) if front else (L2 - 0.6 * k / 200) for k in range(201)]
    ws = [(x, width_at(x, z)) for x in xs]
    wmax = max(w for _, w in ws) * ymax_frac
    pts = []
    for j in range(n):
        y = -wmax + 2 * wmax * j / (n - 1); ay = abs(y)
        if ay <= ws[0][1]:
            pts.append([round(xs[0] + (-inset if front else inset), 4), round(y, 4), round(z, 4)]); continue
        for (xa, wa), (xb, wb) in zip(ws, ws[1:]):
            if wa <= ay <= wb:
                xx = xa if wb == wa else xa + (xb - xa) * (ay - wa) / (wb - wa)
                pts.append([round(xx + (-inset if front else inset), 4), round(y, 4), round(z, 4)]); break
    return pts
def band(z0, z1, front, ymax_frac=0.985, n=33, inset=0.006):
    """thin poly strip on the nose/tail surface between heights z0..z1."""
    a = end_contour(z0, front, n, inset, ymax_frac); b = end_contour(z1, front, n, inset, ymax_frac)
    m = min(len(a), len(b)); V = a[:m] + b[:m]; F = []
    for k in range(m - 1):
        F += [[k, k + 1, m + k], [k + 1, m + k + 1, m + k]]
    return dict(type="poly", verts=V, faces=F)
def surf_z(x, y):
    half = body_half(x)
    for (y0, z0), (y1, z1) in zip(reversed(half), list(reversed(half))[1:]):
        if y0 <= y <= y1 and y1 != y0: return z0 + (z1 - z0) * (y - y0) / (y1 - y0)
    return half[-1][1]
def rear_window():
    x0, x1 = X_Q - 0.03, px2x(1118); nx, ny = 16, 10; V, F = [], []
    for i in range(nx + 1):
        x = x0 + (x1 - x0) * i / nx; f = i / nx; wy = 0.64 - 0.10 * f
        for j in range(ny + 1):
            y = -wy + 2 * wy * j / ny; V.append([round(x, 4), round(y, 4), round(surf_z(x, y) + 0.007, 4)])
    for i in range(nx):
        for j in range(ny):
            a = i * (ny + 1) + j; b = a + ny + 1; F += [[a, b, a + 1], [a + 1, b, b + 1]]
    return dict(type="poly", verts=V, faces=F)
def build(PAINT, GLASS, BLACK, WHITE_L, RED_L, TIRE, RIM, RIMD):
    V, F = skin(xs_body(), body_half)
    xg = [X_COWL - 0.02 + (X_Q + 0.03 - X_COWL) * k / 90 for k in range(91)]
    GV, GF = skin(xg, glass_half)
    sub = []
    # front: thin full-width light bar at the hood leading edge + slightly thicker headlamp ends; black lower intake; lower lamp pods
    zl = 0.775
    sub.append(dict(geo=band(zl - 0.011, zl + 0.011, True, 0.93, inset=0.02), **dict(WHITE_L, emitStrength=2.4)))
    for s in (-1, 1):
        pts = [p for p in end_contour(zl, True, 61, 0.02, 0.95) if s * p[1] > 0.52]
        sub.append(dict(geo=tube(pts, 0.02, 8), **dict(WHITE_L, emitStrength=2.4)))
    sub.append(dict(geo=band(0.29, 0.41, True, 0.58, inset=0.025), **BLACK))
    # rear: full-width red light bar under the ducktail lip, wrapping the corners; black diffuser + lower bumper
    zr = 1.075
    sub.append(dict(geo=band(zr - 0.012, zr + 0.012, False, 0.99), **dict(RED_L, emitStrength=1.5)))
    for s in (-1, 1):
        pts = [p for p in end_contour(zr - 0.01, False, 81, 0.008, 0.995) if s * p[1] > 0.58]
        sub.append(dict(geo=tube(pts, 0.026, 8), **dict(RED_L, emitStrength=1.5)))
    sub.append(dict(geo=band(0.33, 0.50, False, 0.80), **BLACK))
    sub.append(dict(geo=rear_window(), **GLASS))
    # side: mirrors, flush handles, door seams, black rockers, black arch trims, fender camera
    xm = px2x(430); zm = zbelt(xm) + 0.06
    for s in (-1, 1):
        wy = hw(xm) - 0.10
        sub += [dict(geo=dict(type="box", size=[0.20, 0.17, 0.10], bevel=0.045), pos=[xm + 0.05, s * (wy + 0.17), zm + 0.02], rot=[0, 0, s * -8], **PAINT),
                dict(geo=dict(type="box", size=[0.12, 0.10, 0.05], bevel=0.02), pos=[xm, s * (wy + 0.06), zm - 0.02], **BLACK)]
        for px, pzz, ln in ((615, 273, 0.20), (868, 262, 0.20)):
            x = px2x(px); z = pz(pzz); sub.append(dict(geo=dict(type="box", size=[ln, 0.012, 0.022], bevel=0.005), pos=[x, s * (width_at(x, z) + 0.001), z], **BLACK))
        for px in (352, 655, 905):
            x = px2x(px); z0, z1 = zbot(x) + 0.07, zbelt(x) - 0.03; zz = [z0 + (z1 - z0) * k / 10 for k in range(11)]
            sub.append(dict(geo=tube([[round(x + (0.06 * (k / 10) ** 2 if px == 905 else 0), 4), round(s * (width_at(x, z) + 0.001), 4), round(z, 4)] for k, z in enumerate(zz)], 0.0045, 6),
                            color=[0.12, 0.125, 0.13], rough=0.6))
        x0, x1 = XF + ARCH_R + 0.02, XR - ARCH_R - 0.02
        sub.append(dict(geo=dict(type="box", size=[x1 - x0, 0.03, 0.10], bevel=0.01), pos=[(x0 + x1) / 2, s * (hw(0) - 0.02), zbot(0) + 0.05], **BLACK))
        for xw in (XF, XR):
            pts = []
            for k in range(25):
                a = math.pi * k / 24; x = xw - ARCH_R * math.cos(a); z = WR + ARCH_R * math.sin(a) + 0.01
                pts.append([round(x, 4), round(s * (hw(x) - 0.012), 4), round(z, 4)])
            sub.append(dict(geo=tube(pts, 0.022, 8), **BLACK))
            sub.append(dict(geo=dict(type="cyl", r=ARCH_R - 0.01, h=0.02, seg=40), pos=[xw, s * 0.62, WR], rot=[90, 0, 0], color=[0.02, 0.02, 0.022], rough=0.9))
        xc = px2x(318); zc = pz(232)
        sub.append(dict(geo=dict(type="box", size=[0.08, 0.02, 0.03], bevel=0.008), pos=[xc, s * (width_at(xc, zc) + 0.002), zc], **BLACK))
    wheels = []
    for i, (x, s) in enumerate(((XF, -1), (XF, 1), (XR, -1), (XR, 1))):
        H = 0.255
        rsub = [dict(geo=dict(type="cyl", r=WR * 0.70, h=0.02, seg=48), pos=[0, 0, H - 0.012], **RIM),
                dict(geo=dict(type="torus", r=WR * 0.69, tube=0.016), pos=[0, 0, H - 0.004], **RIM),
                dict(geo=dict(type="cyl", r=0.045, h=0.03, seg=24), pos=[0, 0, H - 0.002], **RIM)]
        for k in range(10):
            a = 2 * math.pi * k / 10
            rsub.append(dict(geo=dict(type="box", size=[0.05, WR * 0.50, 0.014], bevel=0.008),
                             pos=[round(0.13 * math.cos(a), 4), round(0.13 * math.sin(a), 4), H + 0.012], rot=[0, 0, round(math.degrees(a) - 90 + 26, 2)], **RIMD))
        wheels.append(((x, s * (TRK - H / 2), WR), (-90 * s, 0, 0), dict(type="cyl", r=WR, h=H, seg=56), rsub))
    return dict(body=(dict(type="poly", verts=V, faces=F), sub), glass=dict(type="poly", verts=GV, faces=GF), wheels=wheels)
