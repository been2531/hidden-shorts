"""Reusable Cybertruck-like hard-surface 3D asset (own geometry, no logo/wordmark), reference research/cybertruck_ref/README.md.

  from obj_cybertruck import ct_parts, ct_subs
  ct_parts(prefix="ct_")  -> separate assembly parts (body, glass, light bars, wheels, arch cladding, bumpers, bed cover,
                             mirrors, wheel wells) with explode vectors + seat times -> its own teardown/assembly episode.
  ct_subs()               -> the same pieces flattened into sub-meshes of ONE part (a parked truck in another scene).
  python3 tools/obj_cybertruck.py  -> shotlib/objects/cybertruck.json (exploded -> assembled -> orbit, 12 s master).

Frame: metres, nose toward -x, ground z = 0, centre of the wheelbase at x = 0. 5.68 x 2.0 x 1.79 m (body, no mirrors).
Every part has rot = [0, 0, 0]; rotated geometry lives in subs, so ct_subs() can flatten by adding the part position."""
import json, math, pathlib

L2, HW = 2.84, 1.0                       # half length, body half width
XF, XR, WR, TW = -1.905, 1.905, 0.44, 0.30   # axles (3.81 m wheelbase), tyre radius / width
STEEL = dict(color=[0.64, 0.65, 0.66], metal=0.88, rough=0.34, env_k=1.35, side="double")
BLACK = dict(color=[0.035, 0.036, 0.04], metal=0.25, rough=0.62)
GLASS = dict(color=[0.035, 0.04, 0.05], metal=0.7, rough=0.06, env_k=2.4, side="double")
TIRE = dict(color=[0.035, 0.035, 0.04], metal=0.0, rough=0.85)
COVER = dict(color=[0.12, 0.12, 0.13], metal=0.35, rough=0.45)
LIT = dict(color=[0.95, 0.96, 1.0], emit=[0.92, 0.95, 1.0], rough=0.2, emitStrength=1.8)
RED = dict(color=[0.75, 0.04, 0.03], emit=[1.0, 0.06, 0.03], rough=0.3, emitStrength=1.6)

def lin(pts, x):
    for (a, va), (b, vb) in zip(pts, pts[1:]):
        if a <= x <= b: return va + (vb - va) * (x - a) / (b - a)
    return pts[0][1] if x < pts[0][0] else pts[-1][1]
APEX = -0.30
def ztop(x): return lin([(-L2, 1.06), (APEX, 1.79), (L2, 1.25)], x)            # the single-peak roof line (hood = windshield = roof slope)
def zbelt(x): return lin([(-L2, 1.035), (-1.7, 1.10), (0.9, 1.16), (L2, 1.215)], x)   # top of the vertical side panel
def wroof(x): return lin([(-L2, 0.80), (-2.5, 0.96), (-1.7, 0.94), (APEX, 0.68), (0.9, 0.74), (L2, 0.90)], x)   # roof-edge half width (glass leans in)
def hw(x): return lin([(-L2, 0.82), (-2.55, HW), (2.72, HW), (L2, 0.94)], x)    # chamfered front / rear corners
def zbot(x):   # body bottom; hexagonal (trapezoid) wheel arches raise it across the whole width
    z = 0.70 if x < -2.70 else (0.62 if x > 2.74 else 0.50)
    for xw in (XF, XR):
        d = abs(x - xw)
        if d < 0.40: z = 1.00
        elif d < 0.66: z = max(z, 1.00 - 0.50 * (d - 0.40) / 0.26)
    return z
ZC = 0.78   # top of the lower chamfer (side panel leans in below it)

def section(x):   # 8-point convex section, CCW seen from +x: bottom-right, chamfer, belt, roof edge, mirrored
    zb, zt, zbl, wr, h = zbot(x), ztop(x), zbelt(x), wroof(x), hw(x)
    zbl = min(zbl, zt - 0.015); zc = min(max(ZC, zb + 0.004), zbl - 0.004)
    R = [(h - 0.12, zb), (h, zc), (h, zbl), (min(wr, h - 0.01), zt)]
    return R + [(-y, z) for (y, z) in reversed(R)]

XS = sorted(set([round(-L2 + 5.68 * k / 140, 4) for k in range(141)] + [round(xw + d, 4) for xw in (XF, XR) for d in (-0.66, -0.40, 0.40, 0.66)]
               + [round(v, 4) for v in (-2.70, -2.699, 2.74, 2.741, -2.55, APEX, -1.7, 0.9, 2.72)]))
def hull():
    V, F = [], []
    for x in XS:
        for (y, z) in section(x): V.append([x, round(y, 4), round(z, 4)])
    n = 8
    for i in range(len(XS) - 1):
        for k in range(n):
            a, b, c, d = i * n + k, i * n + (k + 1) % n, (i + 1) * n + k, (i + 1) * n + (k + 1) % n
            F += [[a, c, b], [b, c, d]]
    for i, flip in ((0, True), (len(XS) - 1, False)):   # caps (sections are convex)
        for k in range(1, n - 1):
            f = [i * n, i * n + k, i * n + k + 1]; F.append(f[::-1] if flip else f)
    return dict(type="poly", verts=V, faces=F, flat=True)

def patch(fn, us, vs):   # grid patch from fn(u, v) -> [x, y, z]
    V, F, nv = [], [], len(vs)
    for u in us:
        for v in vs: V.append([round(c, 4) for c in fn(u, v)])
    for i in range(len(us) - 1):
        for j in range(nv - 1):
            a, b, c, d = i * nv + j, i * nv + j + 1, (i + 1) * nv + j, (i + 1) * nv + j + 1
            F += [[a, c, b], [b, c, d]]
    return dict(type="poly", verts=V, faces=F, flat=False)
OFF = 0.008
def on_top(x, f):   # point on the roof/hood plane at fraction f in [-1, 1] of the roof-edge width, lifted OFF
    return [x, f * min(wroof(x), hw(x) - 0.01), ztop(x) + OFF]
def on_side(x, t, s=1):   # point on the leaning glass plane (belt -> roof edge) at t in [0, 1], pushed OFF outward
    y0, z0 = hw(x), min(zbelt(x), ztop(x) - 0.015); y1, z1 = min(wroof(x), hw(x) - 0.01), ztop(x)
    ey, ez = y1 - y0, z1 - z0; l = math.hypot(ey, ez) or 1; ny, nz = ez / l, -ey / l
    return [x, s * (y0 + ey * t + ny * OFF), z0 + ez * t + nz * OFF]
def rng(a, b, n): return [a + (b - a) * k / n for k in range(n + 1)]

def side_window(x0b, x1b, x0t, x1t, s, t0=0.08, t1=0.90):
    return patch(lambda u, t: on_side(x0b + (x0t - x0b) * (t - t0) / (t1 - t0) + ((x1b + (x1t - x1b) * (t - t0) / (t1 - t0)) - (x0b + (x0t - x0b) * (t - t0) / (t1 - t0))) * u, t, s), rng(0, 1, 10), rng(t0, t1, 4))

def arch_band(xw):   # black hexagonal arch flare outline in the x-z plane (extruded along -y)
    inner = [(xw - 0.66, 0.50), (xw - 0.40, 1.00), (xw + 0.40, 1.00), (xw + 0.66, 0.50)]
    outer = [(xw + 0.82, 0.44), (xw + 0.47, 1.13), (xw - 0.47, 1.13), (xw - 0.82, 0.44)]
    return [[round(a, 4), round(b, 4)] for a, b in inner + outer]

def wheel_subs(sy):
    r = [-90 * sy, 0, 0]
    return [dict(geo=dict(type="cyl", r=WR, h=TW, seg=48), pos=[0, -sy * TW / 2, 0], rot=r, **TIRE),
            dict(geo=dict(type="array", count=30, radius=WR - 0.012, geo=dict(type="box", size=[0.05, 0.075, TW * 0.92]), z=TW / 2), pos=[0, -sy * TW / 2, 0], rot=r, **TIRE),
            dict(geo=dict(type="cyl", r=0.315, h=0.016, seg=6), pos=[0, sy * (TW / 2 - 0.002), 0], rot=r, **COVER),          # hexagonal aero cover
            dict(geo=dict(type="array", count=6, radius=0.17, geo=dict(type="box", size=[0.20, 0.035, 0.012])), pos=[0, sy * (TW / 2 + 0.012), 0], rot=r, color=[0.24, 0.245, 0.25], metal=0.4, rough=0.4),
            dict(geo=dict(type="cyl", r=0.05, h=0.02), pos=[0, sy * (TW / 2 + 0.01), 0], rot=r, color=[0.06, 0.06, 0.065], rough=0.5)]

def ct_parts(prefix="ct_", t0=1.0, dt=0.32):
    P = []
    def add(name, geo, mat, pos, explode, sub=None):
        d = dict(name=prefix + name, geo=geo, **mat, pos=[round(v, 4) for v in pos], rot=[0, 0, 0], explode=explode, order=len(P))
        if sub: d["sub"] = sub
        P.append(d)
    dot = dict(type="sphere", r=0.001)
    add("body", hull(), STEEL, [0, 0, 0], [0, 0, 3.2],
        sub=[dict(geo=dict(type="box", size=[0.008, 0.006, zbelt(x) - ZC - 0.03]), pos=[x, s * (HW + 0.003), (zbelt(x) + ZC) / 2], color=[0.16, 0.165, 0.17], metal=0.6, rough=0.5)
             for x in (-1.62, -0.18, 0.95) for s in (-1, 1)])                       # door / fender seams
    g = [dict(geo=patch(lambda x, f: on_top(x, f), rng(-1.74, -0.47, 12), rng(-0.95, 0.95, 6)), **GLASS),   # windshield (steep rake = the roof line)
         dict(geo=patch(lambda x, f: on_top(x, f), rng(-0.40, 0.52, 8), rng(-0.92, 0.92, 6)), **GLASS),     # glass roof
         dict(geo=patch(lambda x, f: on_top(x, f), rng(0.62, 0.86, 3), rng(-0.80, 0.80, 4)), **GLASS)]      # small rear window
    for s in (-1, 1):
        g += [dict(geo=side_window(-1.52, -0.26, -1.05, -0.26, s), **GLASS), dict(geo=side_window(-0.12, 0.88, -0.12, 0.42, s), **GLASS)]
    add("glass", dot, GLASS, [0, 0, 0], [0, 0, 2.4], sub=g)
    add("bed_cover", patch(lambda x, f: on_top(x, f), rng(0.96, 2.80, 12), rng(-0.86, 0.86, 4)), dict(color=[0.07, 0.072, 0.08], metal=0.4, rough=0.5, side="double"), [0, 0, 0], [1.2, 0, 2.6],
        sub=[dict(geo=dict(type="box", size=[0.012, 2 * wroof(x) * 0.84, 0.006]), pos=[x, 0, ztop(x) + 0.012], rot=[0, math.degrees(math.atan(0.54 / 3.14)), 0], color=[0.16, 0.16, 0.17], metal=0.5, rough=0.4)
             for x in rng(1.1, 2.7, 8)])                                             # vault-cover slats
    add("light_front", dot, LIT, [-L2 - 0.008, 0, 1.0], [-1.4, 0, 0.6],
        sub=[dict(geo=dict(type="box", size=[0.018, 1.60, 0.03], bevel=0.006), pos=[-0.004, 0, 0], **LIT),
             dict(geo=dict(type="box", size=[0.012, 1.66, 0.075]), pos=[0.004, 0, -0.008], color=[0.02, 0.02, 0.025], emit=[0, 0, 0], rough=0.4)])   # dark reveal around the bar (emit 0: subs inherit the part's emit)
    add("light_rear", dot, RED, [L2 + 0.006, 0, 1.19], [1.4, 0, 0.6],
        sub=[dict(geo=dict(type="box", size=[0.018, 1.70, 0.03], bevel=0.008), pos=[0, 0, 0], **RED)]
           + [dict(geo=dict(type="box", size=[0.02, 0.14, 0.09], bevel=0.01), pos=[0.002, s * 0.86, 0.0], **RED) for s in (-1, 1)])
    add("bumper_front", dict(type="box", size=[0.34, 1.80, 0.30], bevel=0.03), BLACK, [-2.66, 0, 0.56], [-1.6, 0, -0.2],
        sub=[dict(geo=dict(type="box", size=[0.02, 1.2, 0.05], bevel=0.01), pos=[-0.172, 0, -0.02], color=[0.015, 0.015, 0.018], rough=0.7)])   # lower intake slot
    add("bumper_rear", dict(type="box", size=[0.28, 1.86, 0.30], bevel=0.03), BLACK, [2.72, 0, 0.53], [1.6, 0, -0.2])
    for s, nm in ((1, "r"), (-1, "l")):
        add("arches_" + nm, dot, BLACK, [0, s * (HW + 0.07), 0], [0, s * 1.6, 0.2],
            sub=[dict(geo=dict(type="extrude", shape=arch_band(xw), depth=0.10), pos=[0, 0, 0] if s > 0 else [0, 0.10, 0], rot=[90, 0, 0], **BLACK) for xw in (XF, XR)])
        add("mirror_" + nm, dict(type="box", size=[0.20, 0.12, 0.10], bevel=0.02), STEEL, [-1.50, s * 1.07, 1.14], [0, s * 0.8, 0.6],
            sub=[dict(geo=dict(type="box", size=[0.06, 0.10, 0.04]), pos=[0.02, -s * 0.08, -0.03], **BLACK)])
    add("wells", dot, dict(color=[0.02, 0.02, 0.022], rough=0.9), [0, 0, 0], [0, 0, -1.4],
        sub=[dict(geo=dict(type="box", size=[1.2, 1.72, 0.52]), pos=[xw, 0, 0.76], color=[0.02, 0.02, 0.022], rough=0.9) for xw in (XF, XR)])
    for i, (x, s) in enumerate(((XF, -1), (XF, 1), (XR, -1), (XR, 1))):
        add(f"wheel{i}", dot, TIRE, [x, s * (HW - TW / 2 - 0.01), WR], [0, s * 1.5, 0.3], sub=wheel_subs(s))
    n = len(P)
    for k, p in enumerate(P): p["at"] = round(t0 + dt * k, 3)   # seat order = list order (seconds; caller converts)
    return P

def ct_subs(lit=False):   # flatten parts into subs of one part at the truck origin. Emission strength is per PART in the
    out = []                 # assembly template, so lights go in a separate part: ct_subs(lit=True) = light bars only
    for p in ct_parts(prefix=""):
        if p["name"].startswith("light") != lit: continue
        base = {k: v for k, v in p.items() if k not in ("name", "pos", "rot", "explode", "at", "order", "sub", "geo")}
        if not (p["geo"]["type"] == "sphere" and p["geo"]["r"] < 0.01): out.append(dict(geo=p["geo"], pos=p["pos"], rot=[0, 0, 0], **base))
        for sb in p.get("sub", []):
            q = dict(sb); q["pos"] = [round(a + b, 4) for a, b in zip(p["pos"], sb.get("pos", [0, 0, 0]))]
            for k, v in base.items(): q.setdefault(k, v)
            out.append(q)
    return out

if __name__ == "__main__":   # standalone object: exploded -> assembled (each part seats in turn) -> slow orbit; loops
    T = 12.0; u = lambda t: round(t / T, 5)
    P = ct_parts(t0=0.8, dt=0.38)
    for p in P: p["at"] = u(p["at"]); p["fly"] = u(0.6); p.pop("order")
    cam = []
    for k in range(25):
        a = math.radians(-125 + 360 * k / 24); t = T * k / 24
        cam.append([u(t), [round(9.5 * math.cos(a), 3), round(9.5 * math.sin(a), 3), 3.0], [0, 0, 0.85]])
    obj = dict(_doc="Cybertruck-like asset (own geometry, no logo) built by tools/obj_cybertruck.py; T=%.1f s" % T, master_seconds=T,
               bg=[0.90, 0.865, 0.80], env=0.85, lens=34, near=0.1, shadow_extent=8,
               lights=[[[5, -6, 9], 2.6, [1, 0.97, 0.9]], [[-7, -3, 4], 1.1, [0.65, 0.8, 1.0]], [[3, 7, 2], 0.9, [1.0, 0.86, 0.72]]],
               contact_shadow=dict(pos=[0, 0, 0.002], size=[6.6, 3.2], opacity=0.42),
               timeline=dict(overshoot=1.2, float=0.08, float_cycles=2, pulse=0.02, shake=0.0),
               outro=dict(start=u(10.6), end=u(11.9), stagger=0.4), parts=P, camera=dict(keys=cam, ease="linear"), stage=dict(bloom=False))
    out = pathlib.Path(__file__).resolve().parents[1] / "shotlib/objects/cybertruck.json"
    out.write_text(json.dumps(obj)); print(out, len(P), "parts", out.stat().st_size // 1024, "KB")
