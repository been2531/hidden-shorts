"""Reusable Cybertruck TEARDOWN asset (hs_009; reusable for any later Cybertruck / Tesla-structure episode) ->
shotlib/objects/cybertruck_teardown.json. Own procedural geometry, NO logo / wordmark / text. Exterior = the hs_006 truck
(tools/obj_cybertruck.py helpers, unchanged; cybertruck.json is NOT touched) with the one-piece hull split into separate
stainless panels, plus the hidden systems under the skin (research/trends/2026-11-04_cybertruck_teardown.md):
  skin:    hood (= powered frunk lid), roof/bed rails, side_l/r (lower chamfer + vertical), upper_l/r (leaning band),
           cant_l/r (roof-edge cant rail strip, recall 25V170), front_face, tailgate, glass (armor glass), bed_cover (vault
           tonneau), light bars, bumpers, arch cladding, mirrors, single wiper
  inside:  frame (conventional body frame: sills, roof rails, headers, cross members, bed rails), pillars_ab (boron-steel
           A/B pillars, Munro), casting_front / casting_rear ("giant castings"; rear piece count NOT emphasised),
           pack_tray + pack_cells (1,344 4680-format cells = 4 blocks x 7 x 48, green foam; cell look = battery_4680 can)
           + pack_lid, seats (mounted on the pack), motor_front / motor_rear (dual motor default) + motor_rear2 (Cyberbeast
           only, hidden unless labelled), steering_wheel + steer_front / steer_rear actuators + sig_* (no shaft: signal
           segments), etherloop (48 V wiring loop) + lv_battery, air_spring0-3, wells, wheel0-3.
Library use:  from obj_cybertruck_teardown import ctt_parts  -> list of parts (assembled pose, at=0) for any new timeline.
Frame: metres, nose -x, ground z=0, wheelbase centre x=0, driver side = -y. Fade-in rule: every material alpha 1; fades
only via alpha actions (+ shrink while invisible so hidden parts cast no shadow). Master timeline = hs_009 windows."""
import json, math, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import obj_cybertruck as C
from obj_cybertruck import (L2, HW, XF, XR, WR, TW, STEEL, BLACK, GLASS, ztop, zbelt, wroof, hw, zbot, section, XS, patch, on_top, rng, ZC, APEX)

TEAL = [0.0, 0.62, 0.68]
GLOW = dict(color=TEAL, emit=TEAL, rough=0.3)
FRAME = dict(color=[0.30, 0.32, 0.35], metal=0.35, rough=0.5)
BORON = dict(color=[0.30, 0.33, 0.37], emit=TEAL, metal=0.35, rough=0.45)
CAST = dict(color=[0.24, 0.26, 0.29], metal=0.2, rough=0.6)
CAN = dict(color=[0.80, 0.81, 0.82], metal=1.0, rough=0.25)
FOAM = dict(color=[0.40, 0.78, 0.26], rough=0.8)
DARK = dict(color=[0.10, 0.105, 0.115], metal=0.3, rough=0.55)
SEAT = dict(color=[0.07, 0.07, 0.08], rough=0.75)
MOTOR = dict(color=[0.30, 0.315, 0.34], metal=0.55, rough=0.38)
MOTOR_HI = dict(MOTOR)
ORANGE = dict(color=[0.95, 0.42, 0.08], rough=0.45)
RUBBER = dict(color=[0.05, 0.05, 0.055], rough=0.8)

# ------------------------------------------------------------------ geometry helpers
def band(xs, prof, s=1):
    """faceted strip: for each x, prof(x) -> [(y, z), ...] polyline; quads between neighbours. s=-1 mirrors y."""
    V, F = [], []
    n = len(prof(xs[0]))
    for x in xs:
        for (y, z) in prof(x): V.append([round(x, 4), round(s * y, 4), round(z, 4)])
    for i in range(len(xs) - 1):
        for k in range(n - 1):
            a, b, c, d = i * n + k, i * n + k + 1, (i + 1) * n + k, (i + 1) * n + k + 1
            F += [[a, c, b], [b, c, d]]
    return dict(type="poly", verts=V, faces=F, flat=True)
def cap(x):   # end face of the hull section at x (convex polygon, fan)
    pts = section(x); V = [[x, round(y, 4), round(z, 4)] for (y, z) in pts]
    return dict(type="poly", verts=V, faces=[[0, k, k + 1] for k in range(1, len(V) - 1)], flat=True)
def bar(p0, p1, w, mat=None, h=None):   # square-section rail between two points (box along local x)
    d = [b - a for a, b in zip(p0, p1)]; L = math.sqrt(sum(v * v for v in d))
    pitch = -math.degrees(math.asin(d[2] / L)); yaw = math.degrees(math.atan2(d[1], d[0]))
    q = dict(geo=dict(type="box", size=[round(L, 4), w, h or w]), pos=[round((a + b) / 2, 4) for a, b in zip(p0, p1)], rot=[0, round(pitch, 3), round(yaw, 3)])
    if mat: q.update(mat)
    return q
def cyl_rot(d):   # part rot so that local +Z (cyl axis, base at origin) points along d
    L = math.sqrt(sum(v * v for v in d)); return [0, round(math.degrees(math.acos(d[2] / L)), 3), round(math.degrees(math.atan2(d[1], d[0])), 3)], L
XB = [x for x in XS]
def xs_in(a, b): return [a] + [x for x in XB if a < x < b] + [b]
def sec_pts(x):
    zb, zt, zbl, wr, h = zbot(x), ztop(x), zbelt(x), wroof(x), hw(x)
    zbl = min(zbl, zt - 0.015); zc = min(max(ZC, zb + 0.004), zbl - 0.004)
    return (h - 0.12, zb), (h, zc), (h, zbl), (min(wr, h - 0.01), zt)

# ------------------------------------------------------------------ the part library (assembled pose)
def ctt_parts():
    P = []
    def add(name, geo, mat, pos=(0, 0, 0), rot=None, sub=None, **kw):
        d = dict(name=name, geo=geo, **mat, pos=[round(v, 4) for v in pos], at=0.0, fly=0.0001, **kw)
        if rot: d["rot"] = list(rot)
        if sub: d["sub"] = sub
        P.append(d); return d
    dot = dict(type="sphere", r=0.001)
    # --- stainless skin, split into panels (same surfaces as the hs_006 one-piece hull)
    XW = -1.74
    add("hood", band(xs_in(-L2, XW), lambda x: [(-sec_pts(x)[3][0], ztop(x)), (sec_pts(x)[3][0], ztop(x))]), STEEL)          # powered frunk lid
    add("roof", band(xs_in(XW, L2), lambda x: [(-sec_pts(x)[3][0], ztop(x) - 0.003), (sec_pts(x)[3][0], ztop(x) - 0.003)]), STEEL)  # under glass + tonneau: rails/bands
    seams = lambda s: [dict(geo=dict(type="box", size=[0.008, 0.006, zbelt(x) - ZC - 0.03]), pos=[x, s * (HW + 0.003), (zbelt(x) + ZC) / 2], color=[0.16, 0.165, 0.17], metal=0.6, rough=0.5) for x in (-1.62, -0.18, 0.95)]
    for s, nm in ((-1, "l"), (1, "r")):
        add("side_" + nm, band(XB, lambda x: list(sec_pts(x)[:3]), s), STEEL, sub=seams(s))
        add("upper_" + nm, band(XB, lambda x: [sec_pts(x)[2], sec_pts(x)[3]], s), STEEL)
        # cant rail: thin stainless strip on the leaning band right under the roof edge, windshield base -> sail
        def cant(x, s=s):
            (y2, z2), (y3, z3) = sec_pts(x)[2], sec_pts(x)[3]
            f0, f1 = 0.80, 1.0; ny, nz = (z3 - z2), -(y3 - y2); l = math.hypot(ny, nz) or 1; ny, nz = ny / l * 0.012, nz / l * 0.012
            return [(y2 + (y3 - y2) * f0 + ny, z2 + (z3 - z2) * f0 + nz), (y2 + (y3 - y2) * f1 + ny, z2 + (z3 - z2) * f1 + nz)]
        add("cant_" + nm, band(xs_in(-1.70, 0.90), cant, s), dict(STEEL, color=[0.70, 0.71, 0.72]))
    add("front_face", cap(-L2), STEEL)
    add("tailgate", cap(L2), STEEL)
    # --- exterior pieces reused from the hs_006 asset (unchanged geometry)
    keep = {"glass", "bed_cover", "light_front", "light_rear", "bumper_front", "bumper_rear", "arches_r", "arches_l", "mirror_r", "mirror_l", "wells", "wheel0", "wheel1", "wheel2", "wheel3"}
    for p in C.ct_parts(prefix=""):
        if p["name"] not in keep: continue
        p = {k: v for k, v in p.items() if k not in ("explode", "order", "at")}; p.update(at=0.0, fly=0.0001); P.append(p)
    add("wiper", dict(type="box", size=[0.035, 1.30, 0.018], bevel=0.006), BLACK, pos=(XW + 0.06, -0.08, ztop(XW + 0.06) + 0.03), rot=(0, -12, 4))   # single wiper, parked at the base
    # --- conventional body frame (Munro: body-in-white style inner skeleton)
    # stamped box-section rails (flat, wider than deep) following the single-peak roofline
    fr = []
    yb = lambda x: hw(x) - 0.08
    edge = lambda x, s: [x, s * (min(wroof(x), hw(x) - 0.01) - 0.06), ztop(x) - 0.06]
    for s in (-1, 1):
        fr += [bar([-1.66, s * yb(-1.6), 0.60], [0.98, s * yb(0.98), 0.60], 0.12, h=0.17)]                            # rocker (deep box section)
        fr += [bar(edge(-0.30, s), edge(0.92, s), 0.11, h=0.06)]                                                       # roof rail (apex -> C)
        fr += [bar(edge(0.92, s), [2.70, s * (min(wroof(2.70), hw(2.70) - 0.01) - 0.06), ztop(2.70) - 0.06], 0.10, h=0.06)]   # sail rail down the roofline
        fr += [bar(edge(0.92, s), [0.98, s * yb(0.98), 0.66], 0.13, h=0.06)]                                           # C pillar
        fr += [bar([0.98, s * (HW - 0.10), 1.10], [2.76, s * (hw(2.76) - 0.10), 1.16], 0.10, h=0.05)]                  # bed side top rail
        fr += [bar([0.98, s * 0.62, 0.60], [1.42, s * 0.62, 0.62], 0.12, h=0.14)]                                      # rear longitudinal -> casting
        fr += [bar([-1.66, s * 0.62, 0.60], [-1.50, s * 0.62, 0.60], 0.12, h=0.14)]                                    # front longitudinal -> casting
        for x in (1.6, 2.2, 2.7): fr += [bar([x, s * (HW - 0.10), 0.66], [x, s * (hw(x) - 0.10), 1.15], 0.08, h=0.04)]  # bed side ribs
    for x in (-1.66, -1.05, -0.19, 0.45, 0.98):                                                                       # floor crossmembers (hat sections)
        fr += [bar([x, -yb(x), 0.58], [x, yb(x), 0.58], 0.10, h=0.07)]
    fr += [bar([-1.70, -yb(-1.7), 1.10], [-1.70, yb(-1.7), 1.10], 0.12, h=0.08),                                       # cowl
           bar(edge(-0.30, -1), edge(-0.30, 1), 0.10, h=0.05), bar(edge(0.92, -1), edge(0.92, 1), 0.10, h=0.05),        # roof headers
           bar([0.98, -yb(0.98), 1.10], [0.98, yb(0.98), 1.10], 0.10, h=0.07),                                         # rear bulkhead top
           bar([2.76, -0.9, 0.66], [2.76, 0.9, 0.66], 0.10, h=0.12)]                                                   # rear sill / tailgate opening
    fr += [dict(geo=dict(type="box", size=[0.03, 2 * yb(-1.7) - 0.1, 0.28]), pos=[-1.70, 0, 0.76]),                    # dash / firewall panel
           dict(geo=dict(type="box", size=[0.03, 2 * yb(0.98) - 0.1, 0.44]), pos=[0.98, 0, 0.86]),                     # rear cab panel
           dict(geo=dict(type="box", size=[1.76, 1.62, 0.02]), pos=[1.86, 0, 0.66])]                                   # bed floor
    add("frame", dot, FRAME, sub=[dict(q, **FRAME) for q in fr])
    pl = []
    for s in (-1, 1):
        pl += [bar([-1.70, s * yb(-1.7), 0.62], [-1.70, s * yb(-1.7), 1.10], 0.14, h=0.07),                            # hinge pillar (lower A)
               bar([-1.70, s * yb(-1.7), 1.10], edge(-1.70, s), 0.10, h=0.06), bar(edge(-1.70, s), edge(-0.30, s), 0.10, h=0.06),   # A pillar up the windshield edge
               bar([-0.19, s * yb(-0.19), 0.62], edge(-0.19, s), 0.16, h=0.06)]                                        # B pillar (wide stamped)
    add("pillars_ab", dot, BORON, sub=[dict(q, **BORON) for q in pl], emitStrength=0.0)
    # --- giant castings (front + rear), ribbed
    def casting(x0, x1, xw):
        L, xm = x1 - x0, (x0 + x1) / 2
        sb = [dict(geo=dict(type="box", size=[L, 1.30, 0.05], bevel=0.01), pos=[xm, 0, 0.47])]                             # floor plate
        for s in (-1, 1):
            sb += [dict(geo=dict(type="box", size=[L, 0.06, 0.40], bevel=0.01), pos=[xm, s * 0.56, 0.69])]                  # side walls (rails)
            sb += [dict(geo=dict(type="box", size=[0.36, 0.26, 0.48], bevel=0.02), pos=[xw, s * 0.62, 0.86])]               # shock tower
            for k in range(5):                                                                                          # X ribs on the walls
                xa = x0 + L * (k + 0.5) / 5
                sb += [dict(geo=dict(type="box", size=[0.34, 0.03, 0.03]), pos=[xa, s * 0.52, 0.69], rot=[0, 45, 0]),
                       dict(geo=dict(type="box", size=[0.34, 0.03, 0.03]), pos=[xa, s * 0.52, 0.69], rot=[0, -45, 0])]
        for k in range(5):
            sb += [dict(geo=dict(type="box", size=[0.04, 1.10, 0.20]), pos=[x0 + L * (k + 0.5) / 5, 0, 0.59])]             # cross ribs
        for y in (-0.28, 0.0, 0.28):
            sb += [dict(geo=dict(type="box", size=[L - 0.05, 0.04, 0.16]), pos=[xm, y, 0.57])]                              # longitudinal ribs (waffle)
        return sb
    add("casting_front", dot, CAST, sub=casting(-2.72, -1.50, XF))
    add("casting_rear", dot, CAST, sub=casting(1.40, 2.74, XR))
    # --- structural pack: tray + 1,344 cells (4 blocks x 7 x 48) in green foam + lid (seats mount on it)
    PX0, PX1, PZ0, PZ1 = -1.30, 1.10, 0.34, 0.52
    add("pack_tray", dict(type="box", size=[PX1 - PX0, 1.56, 0.05], bevel=0.01), DARK, pos=((PX0 + PX1) / 2, 0, PZ0 + 0.025),
        sub=[dict(geo=dict(type="box", size=[PX1 - PX0, 0.05, 0.17], bevel=0.01), pos=[0, s * 0.755, 0.06]) for s in (-1, 1)]
          + [dict(geo=dict(type="box", size=[0.05, 1.56, 0.17], bevel=0.01), pos=[s * (PX1 - PX0) / 2, 0, 0.06]) for s in (-1, 1)])
    D, NS = 0.046, 10; V, F = [], []
    cx0 = (PX0 + PX1) / 2 - 47 * D / 2
    yblocks = [-0.555, -0.185, 0.185, 0.555]
    for yc in yblocks:
        for i in range(48):
            for j in range(7):
                cx, cy = cx0 + i * D, yc + (j - 3) * D; base = len(V)
                for z in (PZ1 - 0.012, PZ1):
                    for k in range(NS):
                        a = 2 * math.pi * k / NS; V.append([round(cx + 0.021 * math.cos(a), 4), round(cy + 0.021 * math.sin(a), 4), round(z, 4)])
                for k in range(NS):
                    a0, a1, b0, b1 = base + k, base + (k + 1) % NS, base + NS + k, base + NS + (k + 1) % NS
                    F += [[a0, a1, b1], [a0, b1, b0]]
                F += [[base + NS, base + NS + k, base + NS + k + 1] for k in range(1, NS - 1)]
    add("pack_cells", dict(type="poly", verts=V, faces=F, flat=True), dict(CAN, emit=TEAL),
        sub=[dict(geo=dict(type="box", size=[48 * D + 0.02, 7 * D + 0.02, PZ1 - 0.02 - PZ0 - 0.05]), pos=[(PX0 + PX1) / 2, yc, PZ0 + 0.05 + (PZ1 - 0.02 - PZ0 - 0.05) / 2], **FOAM) for yc in yblocks])
    add("pack_lid", dict(type="box", size=[PX1 - PX0, 1.56, 0.02], bevel=0.005), DARK, pos=((PX0 + PX1) / 2, 0, PZ1 + 0.018),
        sub=[dict(geo=dict(type="box", size=[0.05, 1.40, 0.03]), pos=[x, 0, 0.02], color=[0.16, 0.165, 0.18], rough=0.5) for x in (-0.78, -0.30, 0.42, 0.85)])
    seats = []
    for x, ys, w in ((-0.62, (-0.40, 0.40), 0.52), (0.48, (0.0,), 1.40)):
        for y in ys:
            seats += [dict(geo=dict(type="box", size=[0.50, w, 0.13], bevel=0.04), pos=[x, y, 0.66]),
                      dict(geo=dict(type="box", size=[0.12, w, 0.62], bevel=0.04), pos=[x + 0.27, y, 0.98], rot=[0, -12, 0]),
                      dict(geo=dict(type="box", size=[0.30, 0.06, 0.08]), pos=[x, y - w / 2 + 0.08, 0.56], color=[0.25, 0.26, 0.28], metal=0.6),
                      dict(geo=dict(type="box", size=[0.30, 0.06, 0.08]), pos=[x, y + w / 2 - 0.08, 0.56], color=[0.25, 0.26, 0.28], metal=0.6)]
    add("seats", dot, SEAT, sub=seats)
    # --- drive units: one per axle (dual motor); motor_rear2 = Cyberbeast's second rear motor (show only when labelled)
    SH = dict(color=[0.26, 0.27, 0.29], metal=0.6, rough=0.4)
    def du(y=0.0, shafts=True):   # drive unit: motor can + gearbox + inverter + orange HV + half-shafts to the hubs (axle line)
        q = [dict(geo=dict(type="cyl", r=0.19, h=0.46, seg=48), pos=[0, y - 0.05, 0], rot=[-90, 0, 0], **MOTOR),
             dict(geo=dict(type="cyl", r=0.205, h=0.04, seg=48), pos=[0, y - 0.07, 0], rot=[-90, 0, 0], **MOTOR),
             dict(geo=dict(type="box", size=[0.42, 0.24, 0.36], bevel=0.04), pos=[0.06, y - 0.18, -0.02], **MOTOR),
             dict(geo=dict(type="box", size=[0.34, 0.30, 0.12], bevel=0.03), pos=[-0.02, y + 0.20, 0.22], **MOTOR),
             dict(geo=dict(type="box", size=[0.12, 0.08, 0.06], bevel=0.01), pos=[-0.05, y + 0.22, 0.31], **ORANGE)]
        if shafts:
            q += [dict(geo=dict(type="cyl", r=0.032, h=0.50, seg=16), pos=[0, -0.30, 0], rot=[90, 0, 0], **SH),
                  dict(geo=dict(type="cyl", r=0.032, h=0.36, seg=16), pos=[0, 0.42, 0], rot=[-90, 0, 0], **SH)]
            q += [dict(geo=dict(type="sphere", r=0.06), pos=[0, sy * yy, 0], **SH) for sy, yy in ((-1, 0.80), (1, 0.78), (-1, 0.30), (1, 0.42))]   # CV joints
        return q
    add("motor_front", dot, MOTOR_HI, pos=(XF, 0, WR), sub=du(), emitStrength=0.0)
    add("motor_rear", dot, MOTOR_HI, pos=(XR, 0, WR), sub=du(), emitStrength=0.0)
    add("motor_rear2", dot, MOTOR_HI, pos=(XR + 0.46, 0, WR), sub=du(shafts=False), emitStrength=0.0)
    # --- steer-by-wire: wheel (squircle) + front/rear actuators; NO shaft (signal segments are separate parts so they can grow)
    SW = (-1.12, -0.40, 1.02)
    ring = [dict(geo=dict(type="box", size=[0.05, 0.36, 0.05], bevel=0.018), pos=[0, 0, z]) for z in (-0.15, 0.15)] + \
           [dict(geo=dict(type="box", size=[0.05, 0.05, 0.28], bevel=0.018), pos=[0, y, 0]) for y in (-0.19, 0.19)] + \
           [dict(geo=dict(type="box", size=[0.05, 0.12, 0.08], bevel=0.02), pos=[0.01, 0, 0]),
            dict(geo=dict(type="box", size=[0.12, 0.05, 0.05], bevel=0.01), pos=[0.07, 0, -0.02], color=[0.16, 0.17, 0.18])]
    add("steering_wheel", dot, SEAT, pos=SW, rot=(0, -24, 0), sub=ring)
    def actuator(x):
        return [dict(geo=dict(type="box", size=[0.10, 1.10, 0.09], bevel=0.02), pos=[0, 0, 0]),
                dict(geo=dict(type="cyl", r=0.075, h=0.22, seg=32), pos=[0.11, -0.25, 0], rot=[0, 90, 0], **MOTOR)]
    add("steer_front", dot, MOTOR_HI, pos=(XF + 0.30, 0, WR + 0.02), sub=actuator(XF), emitStrength=0.0)
    add("steer_rear", dot, MOTOR_HI, pos=(XR + 0.30, 0, WR + 0.02), sub=actuator(XR), emitStrength=0.0)
    hub = [SW[0] - 0.04, SW[1], SW[2] - 0.05]; fl = [-1.30, -0.40, 0.64]
    for nm, a, b in (("sig_wheel", hub, fl), ("sig_front", fl, [XF + 0.32, -0.30, WR + 0.08]), ("sig_rear", fl, [XR + 0.32, -0.30, WR + 0.08])):
        r, Lr = cyl_rot([q - p for p, q in zip(a, b)])
        add(nm, dict(type="cyl", r=0.024, h=round(Lr, 4), seg=10), GLOW, pos=a, rot=r)
    # --- 48 V low-voltage loop ("Etherloop": power + data around the cabin) + small 48 V battery
    loop = [(-1.62, -0.82, 0.70), (0.92, -0.82, 0.70), (0.92, 0.82, 0.70), (-1.62, 0.82, 0.70)]
    lp = [bar(list(loop[k]), list(loop[(k + 1) % 4]), 0.045) for k in range(4)]
    lp += [bar([-1.62, s * 0.82, 0.70], [-1.62, s * 0.82, 1.05], 0.018) for s in (-1, 1)] + [bar([-1.62, 0.0, 0.70], [-2.30, 0.0, 0.80], 0.018), bar([0.92, 0.0, 0.70], [2.55, 0.0, 0.72], 0.018)]
    add("etherloop", dot, GLOW, sub=lp, emitStrength=0.0)
    add("lv_battery", dict(type="box", size=[0.26, 0.20, 0.14], bevel=0.02), DARK, pos=(-2.36, 0.0, 0.80), sub=[dict(geo=dict(type="box", size=[0.08, 0.05, 0.03]), pos=[0.05, 0.05, 0.08], **ORANGE)])
    # --- adaptive air suspension: 4 air springs (rubber bellows + cap) inboard of each wheel
    for i, (x, s) in enumerate(((XF, -1), (XF, 1), (XR, -1), (XR, 1))):
        add(f"air_spring{i}", dict(type="lathe", pts=[[0.0, 0.0], [0.07, 0.0], [0.085, 0.06], [0.075, 0.12], [0.088, 0.19], [0.075, 0.25], [0.0, 0.25]], seg=32), RUBBER,
            pos=(x + 0.02, s * 0.50, WR + 0.12), sub=[dict(geo=dict(type="cyl", r=0.06, h=0.04, seg=24), pos=[0, 0, 0.25], **MOTOR)])
    return P

SKIN = ["hood", "roof", "side_l", "side_r", "upper_l", "upper_r", "cant_l", "cant_r", "front_face", "tailgate", "glass", "bed_cover",
        "light_front", "light_rear", "bumper_front", "bumper_rear", "arches_l", "arches_r", "mirror_l", "mirror_r", "wiper"]
# explode vectors for the skin (metres, world): outward + up; cant rails leave first
EXPL = {"hood": [-0.7, 0, 1.05], "glass": [0, 0, 1.05], "wiper": [-0.7, 0, 1.12], "roof": [0, 0, 1.75], "bed_cover": [0.7, 0, 1.05],
        "cant_l": [0, -0.85, 1.35], "cant_r": [0, 0.85, 1.35], "upper_l": [0, -1.05, 0.75], "upper_r": [0, 1.05, 0.75], "mirror_l": [0, -1.05, 0.75], "mirror_r": [0, 1.05, 0.75],
        "side_l": [0, -1.35, 0.12], "side_r": [0, 1.35, 0.12], "arches_l": [0, -1.35, 0.12], "arches_r": [0, 1.35, 0.12],
        "front_face": [-1.15, 0, 0.12], "light_front": [-1.15, 0, 0.12], "bumper_front": [-1.15, 0, 0.12],
        "tailgate": [1.15, 0, 0.12], "light_rear": [1.15, 0, 0.12], "bumper_rear": [1.15, 0, 0.12]}

if __name__ == "__main__":
    from hs009_common import windows, ROOT, KEYS
    B = windows(); T = round(B[-1], 3); S = dict(zip(KEYS, B))
    u = lambda t: round(max(0.0, min(T, t)) / T, 5)
    parts = ctt_parts(); actions = []
    names = {p["name"] for p in parts}
    def A(n, **kw):
        n = n if isinstance(n, list) else [n]
        for x in n: assert x in names, x
        actions.append(dict(parts=n, **kw))
    def akeys(*pairs): return [[0, pairs[0][1]]] + [[u(t), a] for t, a in pairs] + [[1, pairs[-1][1]]]
    def mkeys(*pairs):
        k = lambda t, x: [t, *x[1:]]
        return [k(0, pairs[0])] + [k(u(x[0]), x) for x in pairs] + [k(1, pairs[-1])]
    Z3 = [0, 0, 0]
    # ---- hook (0-4.6): hero truck turns; "Lift it off" -> skin lifts away (cant rails first), frame stays
    L0 = 2.35; BK = S["back"]
    for k, n in enumerate(sorted(SKIN, key=lambda n: (0 if n.startswith("cant") else 1, n))):
        e = EXPL[n]; t0 = L0 + (0 if n.startswith("cant") else 0.25)
        far = [v * 2.4 for v in e]; tb = BK + 0.1
        A(n, ease="sine", move=mkeys((t0, Z3), (t0 + 1.2, e), (S["frame"] - 0.4, [v * 1.08 for v in e]), (S["frame"] + 0.5, far), (tb - 0.02, far), (tb, [v * 1.2 for v in e]), (tb + 1.1, [v * -0.015 for v in e]), (tb + 1.25, Z3)))
        A(n, alpha=akeys((S["frame"] - 0.1, 1), (S["frame"] + 0.45, 0), (tb, 0), (tb + 0.3, 1)))
    A(["arches_l", "arches_r"], alpha=akeys((L0 + 0.15, 1), (L0 + 0.55, 0), (BK + 0.5, 0), (BK + 0.9, 1)))
    A("wells", alpha=akeys((L0 + 0.2, 1), (L0 + 0.7, 0), (BK + 0.9, 0), (BK + 1.3, 1)))
    # ---- skin (4.6-7.1): panels hover as flat slabs; subtle stainless sheen sweep (no motion needed)
    # ---- frame (7.1-12.9, slow): frame holds; boron A/B pillars glow teal on "boron"
    FR = S["frame"]
    A("frame", emit=akeys((FR + 0.6, 0.0), (FR + 1.2, 0.25), (FR + 3.2, 0.25), (FR + 3.7, 0.0)))
    A("pillars_ab", emit=akeys((FR + 3.6, 0.0), (FR + 4.1, 1.5), (S["cast"] - 0.1, 1.5), (S["cast"] + 0.4, 0.0)))
    # ---- castings (12.9-16.0): slide out along the length, glow, slide back
    CS = S["cast"]
    A("casting_front", ease="sine", move=mkeys((CS + 0.2, Z3), (CS + 1.1, [1.2, -2.9, 2.35]), (CS + 2.5, [1.2, -2.9, 2.35]), (CS + 3.05, Z3)))
    A("casting_rear", ease="sine", move=mkeys((CS + 0.2, Z3), (CS + 1.1, [-1.17, -2.9, 2.35]), (CS + 2.5, [-1.17, -2.9, 2.35]), (CS + 3.05, Z3)))
    A(["casting_front", "casting_rear"], emit=akeys((CS + 0.4, 0.0), (CS + 1.0, 0.03), (CS + 2.4, 0.03), (CS + 3.0, 0.0)))
    # ---- pack (16.0-23.3, slow): pack slides out toward camera (-y) with the seats on it; lid + seats lift; cells glow
    PK = S["pack"]; OUT = [0, -2.3, 0]
    A(["pack_tray", "pack_cells"], ease="sine", move=mkeys((PK + 0.2, Z3), (PK + 1.6, OUT), (S["motors"] - 1.1, OUT), (S["motors"] - 0.1, Z3)))
    A(["pack_lid", "seats"], ease="sine", move=mkeys((PK + 0.2, Z3), (PK + 1.6, OUT), (PK + 2.2, OUT), (PK + 3.2, [0, -1.2, 0.95]), (S["motors"] - 1.6, [0, -1.2, 0.95]),
                                                    (S["motors"] - 1.1, OUT), (S["motors"] - 0.1, Z3)))
    A("pack_cells", emit=akeys((PK + 3.4, 0.0), (PK + 4.0, 0.55), (S["motors"] - 1.6, 0.55), (S["motors"] - 1.1, 0.0)))
    # ---- motors (23.3-26.4): front + rear drive units rise and glow; Cyberbeast's extra rear motor fades in on "Cyberbeast"
    MO = S["motors"]; UP = [0, 0, 1.05]
    A("motor_front", ease="sine", move=mkeys((MO + 0.1, Z3), (MO + 0.8, [0, 0, 0.95]), (MO + 2.6, [0, 0, 0.95]), (MO + 3.2, Z3)))
    A(["motor_rear", "motor_rear2"], ease="sine", move=mkeys((MO + 0.1, Z3), (MO + 0.8, [0, 0, 0.95]), (MO + 2.6, [0, 0, 0.95]), (MO + 3.2, Z3)))
    A(["motor_front", "motor_rear"], emit=akeys((MO + 0.3, 0.0), (MO + 0.9, 0.15), (MO + 2.7, 0.15), (MO + 3.1, 0.0)))
    A("motor_rear2", emit=akeys((0, 0.15)))
    A("motor_rear2", alpha=akeys((MO + 1.5, 0), (MO + 1.9, 1), (MO + 2.6, 1), (MO + 3.0, 0)))
    # ---- steer-by-wire (26.4-32.1, slow): no shaft; signal runs wheel -> floor -> front + rear actuators; all four wheels turn
    ST = S["steer"]
    A("steering_wheel", ease="sine", move=mkeys((ST + 2.4, Z3, Z3), (ST + 3.2, Z3, [-35, 0, 0]), (ST + 4.6, Z3, [-35, 0, 0]), (ST + 5.3, Z3, Z3)))
    for n, t0, t1 in (("sig_wheel", ST + 1.0, ST + 1.6), ("sig_front", ST + 1.6, ST + 2.4), ("sig_rear", ST + 1.6, ST + 2.7)):
        A(n, ease="linear", scale=mkeys((t0, [1, 1, 0.002]), (t1, [1, 1, 1])))
        A(n, alpha=akeys((t0 - 0.05, 0), (t0 + 0.05, 1), (S["wire"] - 0.2, 1), (S["wire"] + 0.2, 0)))
        A(n, emit=akeys((0, 1.2)))
    A(["steer_front", "steer_rear"], emit=akeys((ST + 2.3, 0.0), (ST + 2.8, 0.8), (S["wire"] - 0.2, 0.8), (S["wire"] + 0.2, 0.0)))
    A("casting_front", alpha=akeys((ST - 0.1, 1), (ST + 0.4, 0), (S["wire"] + 0.2, 0), (S["wire"] + 0.6, 1)))
    for n, yaw in (("wheel0", 20), ("wheel1", 20), ("wheel2", -12), ("wheel3", -12)):
        A(n, ease="sine", move=mkeys((ST + 2.6, Z3, Z3), (ST + 3.4, Z3, [0, 0, yaw]), (ST + 4.6, Z3, [0, 0, yaw]), (ST + 5.4, Z3, Z3)))
    # ---- 48 V loop (32.1-37.3): the loop lights up and pulses; the 48 V battery glows
    WI = S["wire"]
    A("etherloop", emit=akeys((WI + 0.2, 0.0), (WI + 0.8, 2.2), (WI + 2.0, 1.4), (WI + 2.8, 2.2), (WI + 3.6, 1.4), (WI + 4.4, 2.2), (BK + 0.2, 1.0), (BK + 0.8, 0.0)))
    A("etherloop", alpha=akeys((WI + 0.1, 0), (WI + 0.6, 1)))
    A("lv_battery", emit=akeys((WI + 0.4, 0.0), (WI + 1.0, 0.6), (BK + 0.2, 0.6), (BK + 0.8, 0.0)))
    # shrink while invisible (hidden parts would still cast shadows)
    for act in [x for x in actions if "alpha" in x]:
        ak, sk = act["alpha"], []
        for i in range(len(ak) - 1):
            (u0, a0), (u1, a1) = ak[i], ak[i + 1]
            v = [1e-4] * 3 if (a0 == 0 and a1 == 0) else [1, 1, 1]
            sk += [[u0 + (1e-5 if i else 0), v], [max(u0, u1 - 1e-5), v]]
        sk.append([1, sk[-1][1]])
        actions.append(dict(parts=act["parts"], scale=sk, ease="linear"))
    # ---- camera [u, pos, target] (driver side = -y, nose -x)
    HERO0 = [[-6.8, -9.1, 2.3], [0.25, 0, 1.0]]
    HERO1 = [[-6.3, -10.5, 3.2], [0.2, 0, 1.05]]
    WIDE = [[-8.3, -11.8, 5.2], [0.1, 0, 1.5]]
    FRAMEV = [[-6.0, -9.0, 3.2], [0.1, 0, 0.95]]
    FRAMEC = [[-3.9, -6.5, 2.7], [-0.4, 0, 1.05]]
    SIDE = [[-2.4, -7.4, 3.5], [0.0, -0.8, 1.8]]
    PACK = [[-3.8, -9.6, 4.4], [-0.1, -1.6, 0.6]]
    PACKT = [[-1.2, -5.2, 3.9], [-0.1, -2.1, 0.55]]
    MOTV = [[-5.0, -3.4, 2.4], [-0.5, 0, 0.95]]
    STEER = [[-2.9, -1.4, 2.2], [-1.3, -0.4, 0.85]]
    STEERW = [[7.2, -6.6, 5.2], [0.75, 0, 0.25]]
    WIRE = [[-3.0, -4.6, 4.4], [-0.4, 0, 0.7]]
    END = [[-6.8, -9.1, 2.3], [0.25, 0, 1.0]]
    CASTC = [[-0.2, -9.0, 4.6], [0.0, -2.2, 1.55]]
    F = S
    cam = [[0, *HERO0], [u(2.3), *HERO1], [u(F["skin"] + 0.3), *WIDE], [u(F["frame"] - 0.1), *WIDE], [u(F["frame"] + 1.6), *FRAMEV], [u(F["frame"] + 4.0), *FRAMEC],
           [u(F["cast"] - 0.2), *FRAMEC], [u(F["cast"] + 0.9), *CASTC], [u(F["pack"] - 0.1), *CASTC], [u(F["pack"] + 1.6), *PACK], [u(F["pack"] + 3.6), *PACKT],
           [u(F["motors"] - 1.2), *PACKT], [u(F["motors"] + 0.6), *MOTV], [u(F["steer"] - 0.1), *MOTV], [u(F["steer"] + 1.0), *STEER], [u(F["steer"] + 3.0), *STEER],
           [u(F["steer"] + 4.4), *STEERW], [u(F["wire"] + 0.2), *STEERW], [u(F["wire"] + 1.4), *WIRE], [u(BK - 0.2), *WIRE], [u(BK + 0.5), *WIDE], [u(BK + 2.0), *END], [1, *END]]
    obj = dict(_doc="Cybertruck teardown asset (own geometry, NO logo/text); tools/obj_cybertruck_teardown.py; master T = hs_009 episode seconds; library: ctt_parts()",
               master_seconds=T, scene_t=B, bg=[0.90, 0.865, 0.80], env=0.85, lens=34, near=0.1, view_offset=0.12, hemi=0.55, shadow_extent=8,
               lights=[[[5, -6, 9], 2.6, [1, 0.97, 0.9]], [[-7, -3, 4], 1.1, [0.65, 0.8, 1.0]], [[3, 7, 2], 0.9, [1.0, 0.86, 0.72]]],
               contact_shadow=dict(pos=[0, 0, 0.002], size=[6.6, 3.2], opacity=0.36),
               timeline=dict(overshoot=1.2, float=0.0, float_cycles=1, pulse=0.0, shake=0.0),
               root=dict(rot=[[0, [0, 0, 0]], [1, [0, 0, 0]]]), parts=parts, actions=actions,
               camera=dict(keys=cam, ease="sine", lens=[[0, 34], [1, 34]]), stage=dict(bloom=False, logdepth=True),
               parts_index=dict(skin=SKIN, frame="conventional body frame (sills, roof rails, headers, cross members, bed rails)", pillars_ab="boron-steel A + B pillars (Munro)",
                                castings="casting_front, casting_rear (giant castings; rear piece count not claimed)", pack="pack_tray + pack_cells (1,344 4680-format cells, 4x7x48, green foam) + pack_lid",
                                seats="seats mounted on the pack", motors="motor_front, motor_rear (dual motor) + motor_rear2 (Cyberbeast only)",
                                steer="steering_wheel (squircle, no shaft), steer_front, steer_rear, sig_wheel/sig_front/sig_rear", lv="etherloop (48 V loop), lv_battery",
                                suspension="air_spring0-3", other="wells, wheel0-3 (hex aero covers)"))
    p = ROOT / "shotlib/objects/cybertruck_teardown.json"; p.write_text(json.dumps(obj)); print(p, "T", T, "parts", len(parts), p.stat().st_size // 1024, "KB")
