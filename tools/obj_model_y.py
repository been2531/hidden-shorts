"""Writes the reusable assembly object shotlib/objects/model_y.json (hs_012 Tesla Model Y teardown; reusable for later Model Y /
Model 3 / casting / pack episodes). Own procedural geometry, NO logo / wordmark / text. Exterior = extended version of the hs_006
Model Y line-up loft (tools/obj_roadster.py car_loft/cab_loft, 2025 'Juniper' proportions 4.79 x 1.92 x 1.62 m) in Quicksilver,
with the Juniper cues: thin full-width front light bar, low headlamps in the bumper corners, black lower grille, black glass
greenhouse + glass roof, full-width C-shaped rear light bar under the ducktail lip, black lower rear bumper, aero wheels.
Inside (research/trends/2026-11-04_model_y_teardown.md): steel body cage (stamped rails/pillars), ONE rear underbody casting
(Tesla: 70 parts -> 1), 70 'stampings' (10 groups of 7) that converge into it, giga-press die halves + melt glow, battery pack
in the floor (tray + ~2,100 drawn small cylinder cells in 4 modules + teal coolant snakes + lid), seats, front + rear drive units
(each with one fixed reduction gear), wheels. Frame: metres, nose -x, ground z = 0, wheelbase centre x = 0, driver side = -y.
Reuses obj_cybertruck_teardown.bar (rails) and its casting / cell / drive-unit construction (cybertruck*.json untouched).
Fade-in rule: every material alpha 1; fades only via alpha actions (asm_kit.Kit.finish). Master timeline = hs_012 windows."""
import json, math, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from asm_kit import Kit, tube, merge, CREAM, TEAL, ORANGE
from obj_cybertruck_teardown import bar
from hs012_common import windows, KEYS, ROOT
B = windows(); T = round(B[-1], 3); S = dict(zip(KEYS, B))
K = Kit(T); P, A, u = K.P, K.A, K.u
AL = {}
def AK(names, *pairs):   # merged alpha keys per part (the template uses only the LAST alpha action per part)
    for n in (names if isinstance(names, list) else [names]): AL.setdefault(n, []).extend(pairs)
PAINT = dict(color=[0.30, 0.315, 0.335], metal=0.85, rough=0.16, env_k=1.6, side="double")      # Quicksilver
GLASS = dict(color=[0.035, 0.04, 0.05], metal=0.6, rough=0.06, env_k=2.2, side="double")
BLACK = dict(color=[0.03, 0.032, 0.036], rough=0.45)
TIRE = dict(color=[0.035, 0.035, 0.04], rough=0.78)
RIM = dict(color=[0.62, 0.63, 0.65], metal=0.9, rough=0.28)
RIMD = dict(color=[0.12, 0.125, 0.13], metal=0.7, rough=0.35)
STEELC = dict(color=[0.33, 0.36, 0.40], metal=0.5, rough=0.45, emit=TEAL)
CAST = dict(color=[0.60, 0.61, 0.63], metal=0.7, rough=0.4, emit=ORANGE)
STAMP = dict(color=[0.36, 0.39, 0.43], metal=0.6, rough=0.4, emit=TEAL)
DIE = dict(color=[0.20, 0.215, 0.235], metal=0.6, rough=0.35)
MELT = dict(color=[1.0, 0.45, 0.08], emit=[1.0, 0.42, 0.06], rough=0.4)
DARK = dict(color=[0.10, 0.105, 0.115], metal=0.3, rough=0.55)
CAN = dict(color=[0.80, 0.81, 0.82], metal=1.0, rough=0.25, emit=TEAL)
COOL = dict(color=TEAL, emit=TEAL, rough=0.3)
SEAT = dict(color=[0.06, 0.06, 0.065], rough=0.7)
MOTOR = dict(color=[0.34, 0.355, 0.38], metal=0.6, rough=0.36, emit=TEAL)
HV = dict(color=[0.95, 0.42, 0.08], rough=0.45)
WHITE_L = dict(color=[0.95, 0.96, 1.0], emit=[0.9, 0.95, 1.0], rough=0.2, emitStrength=0.9)
RED_L = dict(color=[0.75, 0.04, 0.03], emit=[1.0, 0.05, 0.03], rough=0.3, emitStrength=0.9)
XF, XR, WR, TRK = -1.45, 1.45, 0.375, 0.83
# ---------------------------------------------------------------- body loft (hs_006 line-up Model Y, extended)
def sm(pts, x, w=0.2, n=9):
    def lin(x):
        if x <= pts[0][0]: return pts[0][1]
        for (a, va), (b, vb) in zip(pts, pts[1:]):
            if a <= x <= b: return va + (vb - va) * (x - a) / (b - a)
        return pts[-1][1]
    return sum(lin(x + w * (k / (n - 1) - 0.5)) for k in range(n)) / n
L2 = 2.395
TOP = [(-2.395, 0.50), (-2.33, 0.65), (-2.15, 0.75), (-1.7, 0.85), (-1.25, 0.93), (0.4, 1.00), (1.8, 1.05), (2.25, 1.07), (2.36, 1.02), (2.395, 0.80)]
HWB = [(-2.395, 0.62), (-2.25, 0.86), (-1.9, 0.93), (-1.45, 0.955), (0.3, 0.94), (1.45, 0.975), (2.2, 0.93), (2.395, 0.84)]
ZB = 0.19
def arch(x):
    for xw in (XF, XR):
        d = abs(x - xw); R = WR + 0.045
        if d < R: return round(WR - 0.02 + math.sqrt(R * R - d * d), 4)
    return None
NS = 72
xs = [-L2 + 2 * L2 * k / NS for k in range(NS + 1)]
BODY = [[round(x, 4), round(sm(HWB, x), 4), ZB, round(sm(TOP, x), 4), round(3.2 + 1.4 * min(1, max(0, (x + 2.2) / 0.6)), 3), 5.0, arch(x)] for x in xs]
CTOP = [(-1.25, 0.91), (-0.7, 1.27), (-0.2, 1.52), (0.45, 1.62), (1.2, 1.58), (1.85, 1.40), (2.2, 1.17), (2.32, 1.04)]
CHW = [(-1.25, 0.82), (0.4, 0.79), (1.6, 0.74), (2.32, 0.62)]
CAB = [[round(x, 4), round(sm(CHW, x, 0.25), 4), 0.86, round(sm(CTOP, x, 0.25), 4), 3.0, 4.0, None] for x in [-1.25 + 3.57 * k / 34 for k in range(35)]]
def topz(x): return sm(TOP, x)
P("glass", dict(type="loft", secs=CAB, ring=56, belt=0.30), GLASS)
bsub = []
# front: full-width thin light bar high on the nose, low headlamps at the bumper corners, black lower grille
bsub += [dict(geo=dict(type="box", size=[0.05, 1.04, 0.022], bevel=0.008), pos=[-2.355, 0, 0.60], **dict(WHITE_L, emitStrength=1.4))]
for s in (-1, 1):
    bsub += [dict(geo=dict(type="box", size=[0.10, 0.30, 0.045], bevel=0.015), pos=[-2.31, s * 0.64, 0.50], rot=[0, 0, -s * 22], **dict(WHITE_L, emitStrength=1.4)),
             ]
bsub += [dict(geo=dict(type="box", size=[0.12, 1.30, 0.12], bevel=0.04), pos=[-2.335, 0, 0.32], **BLACK)]
# rear: C-shaped full-width light bar under the ducktail lip, black lower bumper / diffuser
bsub += [dict(geo=dict(type="box", size=[0.03, 1.44, 0.03], bevel=0.008), pos=[2.375, 0, 0.92], **RED_L)]
for s in (-1, 1):
    bsub += [dict(geo=dict(type="box", size=[0.20, 0.03, 0.03], bevel=0.008), pos=[2.30, s * 0.78, 0.92], rot=[0, 0, s * 30], **RED_L)]
bsub += [dict(geo=dict(type="box", size=[0.14, 1.50, 0.20], bevel=0.05), pos=[2.32, 0, 0.36], **BLACK)]
# mirrors, flush door handle lines, rocker black strip, door seams
for s in (-1, 1):
    bsub += [dict(geo=dict(type="box", size=[0.18, 0.16, 0.10], bevel=0.04), pos=[-0.90, s * 0.99, 1.00], **PAINT),
             dict(geo=dict(type="box", size=[0.06, 0.06, 0.04]), pos=[-0.86, s * 0.92, 0.99], **BLACK),
             dict(geo=dict(type="box", size=[3.0, 0.02, 0.06]), pos=[0.0, s * 0.955, 0.25], **BLACK)]
    for x in (-0.95, 0.15, 1.10):
        bsub += [dict(geo=dict(type="box", size=[0.006, 0.012, 0.52]), pos=[x, s * 0.962, 0.62], color=[0.18, 0.185, 0.19], metal=0.5, rough=0.5)]
for x in (XF, XR):
    for s in (-1, 1):
        bsub += [dict(geo=dict(type="cyl", r=WR + 0.05, h=0.02, seg=40), pos=[x, s * 0.70, WR], rot=[90, 0, 0], **BLACK)]
P("body", dict(type="loft", secs=BODY, ring=72, belt=0.42, tub=0.62), PAINT, sub=bsub)
# wheels: tyre + aero rim (silver face, 5 dark slots)
WHEELS = []
for i, (x, s) in enumerate(((XF, -1), (XF, 1), (XR, -1), (XR, 1))):
    nm = f"wheel{i}"; WHEELS.append(nm)
    sub = [dict(geo=dict(type="cyl", r=WR * 0.76, h=0.02, seg=48), pos=[0, 0, 0.245], **RIMD)]
    sub += [dict(geo=dict(type="box", size=[0.07, WR * 0.62, 0.014]), pos=[0.14 * math.cos(2 * math.pi * k / 5), 0.14 * math.sin(2 * math.pi * k / 5), 0.262],
                 rot=[0, 0, 90 + 72 * k], **RIM) for k in range(5)]
    sub += [dict(geo=dict(type="torus", r=WR * 0.74, tube=0.012), pos=[0, 0, 0.262], **RIM)]
    sub += [dict(geo=dict(type="cyl", r=0.05, h=0.02, seg=24), pos=[0, 0, 0.262], **RIMD)]
    P(nm, dict(type="cyl", r=WR, h=0.245, seg=48), TIRE, pos=(x, s * (TRK - 0.12), WR), rot=(-90 * s, 0, 0), sub=sub)
# ---------------------------------------------------------------- body cage (stamped steel)
cg = []
for s in (-1, 1):
    y = s * 0.84
    cg += [bar([-1.15, y, 0.36], [1.05, y, 0.36], 0.12, h=0.16),                                 # rocker / sill
           bar([-1.15, y, 0.40], [-1.05, s * 0.80, 0.95], 0.10, h=0.06),                          # hinge pillar
           bar([-1.05, s * 0.80, 0.95], [-0.15, s * 0.74, 1.50], 0.07, h=0.05),                    # A pillar
           bar([-0.15, s * 0.74, 1.50], [1.30, s * 0.72, 1.55], 0.08, h=0.05),                     # roof rail
           bar([1.30, s * 0.72, 1.55], [2.25, s * 0.62, 1.10], 0.08, h=0.05),                      # D pillar
           bar([0.10, y, 0.40], [0.10, s * 0.75, 1.55], 0.13, h=0.05),                             # B pillar
           bar([1.05, s * 0.85, 0.42], [1.10, s * 0.75, 1.54], 0.08, h=0.05),                      # C pillar
           bar([-2.30, s * 0.46, 0.50], [-1.05, s * 0.50, 0.50], 0.11, h=0.14),                    # front rail
           bar([-2.0, s * 0.70, 0.80], [-1.05, s * 0.80, 0.95], 0.08, h=0.06),                     # upper load path
           bar([-1.55, s * 0.62, 0.45], [-1.55, s * 0.62, 0.86], 0.20, h=0.14)]                    # front shock tower
for x in (-1.10, -0.45, 0.30, 0.95):
    cg += [bar([x, -0.84, 0.30], [x, 0.84, 0.30], 0.08, h=0.05)]                                  # floor crossmembers (above the pack)
cg += [bar([-2.33, -0.62, 0.52], [-2.33, 0.62, 0.52], 0.10, h=0.12),                              # front crash bar
       bar([-1.05, -0.80, 0.95], [-1.05, 0.80, 0.95], 0.10, h=0.07),                              # cowl
       bar([-0.15, -0.74, 1.50], [-0.15, 0.74, 1.50], 0.07, h=0.04), bar([1.30, -0.72, 1.55], [1.30, 0.72, 1.55], 0.07, h=0.04),   # roof headers
       bar([2.25, -0.62, 1.10], [2.25, 0.62, 1.10], 0.07, h=0.05)]
cg += [dict(geo=dict(type="box", size=[0.03, 1.50, 0.42]), pos=[-1.10, 0, 0.62])]                # firewall
dot = dict(type="sphere", r=0.001)
P("cage", dot, STEELC, sub=cg)
# ---------------------------------------------------------------- rear underbody casting (one piece), local frame centred at CASTC
CX0, CX1 = 1.02, 2.34; CXM = (CX0 + CX1) / 2; CL = CX1 - CX0
def casting():
    sb = [dict(geo=dict(type="box", size=[CL, 1.56, 0.05], bevel=0.012), pos=[0, 0, -0.14])]
    for s in (-1, 1):
        sb += [dict(geo=dict(type="box", size=[CL, 0.07, 0.34], bevel=0.015), pos=[0, s * 0.78, 0.02])]
        sb += [dict(geo=dict(type="box", size=[0.34, 0.26, 0.50], bevel=0.03), pos=[XR - CXM, s * 0.60, 0.12])]
        for k in range(5):
            xa = -CL / 2 + CL * (k + 0.5) / 5
            sb += [dict(geo=dict(type="box", size=[0.30, 0.03, 0.03]), pos=[xa, s * 0.73, 0.02], rot=[0, 45, 0]),
                   dict(geo=dict(type="box", size=[0.30, 0.03, 0.03]), pos=[xa, s * 0.73, 0.02], rot=[0, -45, 0])]
    for k in range(6):
        sb += [dict(geo=dict(type="box", size=[0.035, 1.48, 0.16]), pos=[-CL / 2 + CL * (k + 0.5) / 6, 0, -0.06])]
    for y in (-0.36, 0.0, 0.36):
        sb += [dict(geo=dict(type="box", size=[CL - 0.05, 0.035, 0.14]), pos=[0, y, -0.06])]
    sb += [dict(geo=dict(type="box", size=[0.06, 1.50, 0.30], bevel=0.015), pos=[CL / 2 - 0.03, 0, 0.0])]    # rear wall
    return sb
CPOS = (CXM, 0.0, 0.52)
P("casting", dict(type="box", size=[CL, 1.50, 0.02]), CAST, pos=(CXM, 0, 0.36), sub=[dict(q, pos=[q["pos"][0], q["pos"][1], q["pos"][2] + 0.16]) for q in casting()])
# 70 stampings: 10 groups x 7 small brackets/panels, assembled pose = inside the casting volume
import random
rnd = random.Random(12)
STAMPS = []
for g in range(10):
    sub = []
    for k in range(7):
        sx, sy, sz = rnd.uniform(0.10, 0.34), rnd.uniform(0.08, 0.30), rnd.uniform(0.02, 0.10)
        sub.append(dict(geo=dict(type="box", size=[round(sx, 3), round(sy, 3), round(sz, 3)], bevel=0.008),
                        pos=[round(rnd.uniform(-CL / 2 + 0.15, CL / 2 - 0.15), 3), round(rnd.uniform(-0.62, 0.62), 3), round(rnd.uniform(-0.12, 0.14), 3)],
                        rot=[round(rnd.uniform(-25, 25), 1), round(rnd.uniform(-25, 25), 1), round(rnd.uniform(0, 90), 1)]))
    nm = f"stamp{g}"; STAMPS.append(nm)
    P(nm, dot, STAMP, pos=(CXM, 0, 0.52), sub=sub)
# giga press: die halves + shot sleeve + melt glow (around the lifted casting)
LIFT = [0.0, 0.0, 1.55]
ZC = 0.52 + LIFT[2]
P("die_bot", dict(type="box", size=[CL + 0.6, 2.1, 0.34], bevel=0.03), DIE, pos=(CXM, 0, ZC - 0.40),
  sub=[dict(geo=dict(type="box", size=[CL + 0.1, 1.7, 0.03]), pos=[0, 0, 0.18], color=[0.30, 0.31, 0.33], metal=0.7, rough=0.3)])
P("die_top", dict(type="box", size=[CL + 0.6, 2.1, 0.34], bevel=0.03), DIE, pos=(CXM, 0, ZC + 0.40),
  sub=[dict(geo=dict(type="box", size=[0.16, 0.16, 0.9]), pos=[sx, sy, 0.6], **DIE) for sx in (-CL / 2 - 0.15, CL / 2 + 0.15) for sy in (-0.9, 0.9)])
P("sleeve", dict(type="cyl", r=0.10, h=0.9, seg=32), DIE, pos=(CXM + CL / 2 + 0.3, 0, ZC - 0.40), rot=(0, 90, 0))
P("melt", dict(type="box", size=[CL - 0.05, 1.50, 0.16], bevel=0.02), MELT, pos=(CXM, 0, ZC))
# ---------------------------------------------------------------- battery pack in the floor
PX0, PX1, PZ0, PZ1 = -1.20, 1.00, 0.17, 0.29
P("pack_tray", dict(type="box", size=[PX1 - PX0, 1.50, 0.03], bevel=0.01), DARK, pos=((PX0 + PX1) / 2, 0, PZ0),
  sub=[dict(geo=dict(type="box", size=[PX1 - PX0, 0.04, 0.13], bevel=0.01), pos=[0, s * 0.73, 0.06]) for s in (-1, 1)]
    + [dict(geo=dict(type="box", size=[0.04, 1.50, 0.13], bevel=0.01), pos=[s * (PX1 - PX0) / 2, 0, 0.06]) for s in (-1, 1)])
D, NSC = 0.032, 8; V, F = [], []
NX = int((PX1 - PX0 - 0.08) / D)
yblocks = [-0.525, -0.175, 0.175, 0.525]; NY = 9
cx0 = (PX0 + PX1) / 2 - (NX - 1) * D / 2
for yc in yblocks:
    for i in range(NX):
        for j in range(NY):
            cx, cy = cx0 + i * D, yc + (j - (NY - 1) / 2) * D * 0.87 + (D * 0.25 if i % 2 else -D * 0.25); base = len(V)
            for z in (PZ1 - 0.06, PZ1):
                for k in range(NSC):
                    a = 2 * math.pi * k / NSC; V.append([round(cx + 0.0145 * math.cos(a), 4), round(cy + 0.0145 * math.sin(a), 4), round(z, 4)])
            for k in range(NSC):
                a0, a1, b0, b1 = base + k, base + (k + 1) % NSC, base + NSC + k, base + NSC + (k + 1) % NSC
                F += [[a0, a1, b1], [a0, b1, b0]]
            F += [[base + NSC, base + NSC + k, base + NSC + k + 1] for k in range(1, NSC - 1)]
NCELLS = len(yblocks) * NX * NY
P("cells", dict(type="poly", verts=V, faces=F, flat=True), CAN)
COOLS = []
for bi, yc in enumerate(yblocks):
    for r in range(2):
        yy = yc + (r - 0.5) * D * 0.87 * 4
        pts = [[PX0 + 0.06 + (PX1 - PX0 - 0.12) * k / 60, yy + 0.012 * math.sin(k * 1.9), PZ1 - 0.035] for k in range(61)]
        nm = f"cool{bi}{r}"; COOLS.append(nm)
        P(nm, tube(pts, 0.009, 8), COOL)
P("pack_lid", dict(type="box", size=[PX1 - PX0, 1.50, 0.015], bevel=0.005), DARK, pos=((PX0 + PX1) / 2, 0, PZ1 + 0.012))
# seats (front pair + rear bench)
st = []
for x, ys, w in ((-0.45, (-0.38, 0.38), 0.50), (0.62, (0.0,), 1.36)):
    for y in ys:
        st += [dict(geo=dict(type="box", size=[0.50, w, 0.13], bevel=0.04), pos=[x, y, 0.50]),
               dict(geo=dict(type="box", size=[0.12, w, 0.62], bevel=0.04), pos=[x + 0.28, y, 0.82], rot=[0, -12, 0])]
P("seats", dot, SEAT, sub=st)
# drive units (one per axle) + one fixed reduction gear each
SH = dict(color=[0.26, 0.27, 0.29], metal=0.6, rough=0.4)
def du():
    return [dict(geo=dict(type="cyl", r=0.16, h=0.40, seg=48), pos=[0, -0.05, 0], rot=[-90, 0, 0], **MOTOR),
            dict(geo=dict(type="box", size=[0.38, 0.22, 0.32], bevel=0.04), pos=[0.05, -0.16, -0.02], **MOTOR),
            dict(geo=dict(type="box", size=[0.30, 0.26, 0.10], bevel=0.03), pos=[-0.02, 0.18, 0.19], **MOTOR),
            dict(geo=dict(type="box", size=[0.10, 0.07, 0.05], bevel=0.01), pos=[-0.05, 0.20, 0.26], **HV),
            dict(geo=dict(type="cyl", r=0.03, h=0.45, seg=16), pos=[0, -0.28, 0], rot=[90, 0, 0], **SH),
            dict(geo=dict(type="cyl", r=0.03, h=0.40, seg=16), pos=[0, 0.30, 0], rot=[-90, 0, 0], **SH)]
P("motor_front", dot, MOTOR, pos=(XF, 0, WR), sub=du())
P("motor_rear", dot, MOTOR, pos=(XR, 0, WR), sub=du())
GEARM = dict(color=[0.85, 0.62, 0.20], metal=0.9, rough=0.3, emit=ORANGE)
for nm, x in (("gear_front", XF), ("gear_rear", XR)):
    P(nm, dict(type="gear", r=0.17, teeth=26, tooth=0.03, h=0.05), GEARM, pos=(x, -0.36, WR), rot=(90, 0, 0),
      sub=[dict(geo=dict(type="gear", r=0.07, teeth=11, tooth=0.025, h=0.05), pos=[0.22, 0.10, 0], **GEARM)])
# ---------------------------------------------------------------- timeline
SK, BD, PR, BF, PK, MO, BE, BK = (S[k] for k in KEYS[1:])
SKIN = ["glass", "body"]
INNER = ["cage", "casting", "pack_tray", "cells", "pack_lid", "seats", "motor_front", "motor_rear"]
# hook: x-ray flash of the casting through the body
AK("body", (1.6, 1), (2.2, 0.28), (3.6, 0.28), (4.2, 1), (SK + 0.5, 1), (SK + 1.3, 0), (BE + 0.4, 0), (BE + 1.4, 1))
AK("glass", (1.6, 1), (2.2, 0.35), (3.6, 0.35), (4.2, 1), (SK + 0.1, 1), (SK + 0.8, 0), (BE + 0.9, 0), (BE + 1.8, 1))
A("glass", move=K.mkeys((SK, [0, 0, 0]), (SK + 0.9, [0, 0, 1.0]), (BE + 0.6, [0, 0, 1.0]), (BE + 1.6, [0, 0, 2.1]), (BK + 0.9, [0, 0, 2.1]), (BK + 2.2, [0, 0, 0])))
A("body", move=K.mkeys((SK + 0.3, [0, 0, 0]), (SK + 1.4, [0, 0, 0.8]), (BE + 0.4, [0, 0, 0.8]), (BE + 1.4, [0, 0, 1.3]), (BK + 0.8, [0, 0, 1.3]), (BK + 2.0, [0, 0, 0])))
for nm in INNER:
    if nm == "casting": continue
    AK(nm, (1.4, 0), (2.0, 1), (3.8, 1), (4.3, 0), (SK + 0.2, 0), (SK + 0.8, 1))
# casting: hook glow, body-beat highlight, press lift / hot / cool, ghost in 'before', back down
AK("casting", (1.4, 0), (2.0, 1), (3.8, 1), (4.3, 0), (SK + 0.2, 0), (SK + 0.8, 1), (PR + 1.1, 1), (PR + 1.4, 0), (PR + 4.6, 0), (PR + 4.9, 1), (BF + 0.2, 1), (BF + 0.6, 0.22), (BF + 3.3, 0.22), (BF + 3.8, 1))
A("casting", emit=K.akeys((1.8, 0), (2.3, 0.9), (3.6, 0.9), (4.2, 0), (BD + 2.2, 0), (BD + 2.8, 0.9), (PR + 0.3, 0.9), (PR + 0.8, 0), (PR + 4.6, 0), (PR + 4.8, 1.6), (PR + 5.6, 1.1), (PR + 6.9, 0)))
A("casting", move=K.mkeys((PR + 0.1, [0, 0, 0]), (PR + 1.0, LIFT), (BF + 3.8, LIFT), (BF + 4.8, [0, 0, 0])))
A("cage", emit=K.akeys((BD + 0.4, 0), (BD + 0.9, 0.4), (BD + 2.0, 0.4), (BD + 2.5, 0)))
# press: dies appear, top closes, melt fills (glow), top opens, dies leave
AK(["die_bot", "die_top", "sleeve"], (PR + 0.8, 0), (PR + 1.3, 1), (PR + 5.4, 1), (PR + 6.1, 0))
A("die_top", move=K.mkeys((PR + 0.8, [0, 0, 0.9]), (PR + 1.3, [0, 0, 0.9]), (PR + 2.2, [0, 0, 0]), (PR + 4.3, [0, 0, 0]), (PR + 5.1, [0, 0, 0.9])))
A("die_bot", move=K.mkeys((PR + 0.8, [0, 0, -0.5]), (PR + 1.3, [0, 0, 0]), (PR + 5.1, [0, 0, 0]), (PR + 5.8, [0, 0, -0.5])))
A("sleeve", emit=K.akeys((PR + 2.3, 0), (PR + 2.6, 1.4), (PR + 3.6, 1.4), (PR + 4.0, 0)))
A("sleeve", move=K.mkeys((PR + 0.8, [0, 0, 0]), (PR + 1.3, [0, 0, 0])))
AK("melt", (PR + 2.4, 0), (PR + 2.6, 1), (PR + 4.6, 1), (PR + 4.9, 0))
A("melt", scale=[[0, [1, 1, 1]], [u(PR + 2.5), [0.05, 1, 1]], [u(PR + 3.6), [1, 1, 1]], [1, [1, 1, 1]]], ease="sine")
A("melt", emit=K.akeys((PR + 2.4, 1.6), (PR + 4.6, 1.6)))
A("melt", move=K.mkeys((PR + 2.5, [CL / 2 * 0.95, 0, 0]), (PR + 3.6, [0, 0, 0])))
# before: 70 stampings scattered around the lifted casting, then converge into it
rr = random.Random(5)
for g, nm in enumerate(STAMPS):
    a = 2 * math.pi * g / 10
    out = [round(1.2 * math.cos(a), 3), round(1.6 * math.sin(a), 3), round(LIFT[2] + 0.5 + 0.35 * rr.uniform(-1, 1), 3)]
    AK(nm, (BF + 0.3, 0), (BF + 0.8, 1), (BF + 3.4, 1), (BF + 3.8, 0))
    A(nm, move=K.mkeys((BF + 0.3, out), (BF + 1.6, out), (BF + 3.2, LIFT)))
    A(nm, emit=K.akeys((BF + 2.8, 0), (BF + 3.2, 1.0), (BF + 3.6, 0)))
# pack: lid + seats lift, pack slides out to -y, cells glow, coolant snakes light in sequence, back in
POUT = [0, -2.2, 0]
for nm in ["pack_tray", "cells", "pack_lid"] + COOLS:
    A(nm, move=K.mkeys((PK + 0.1, [0, 0, 0]), (PK + 1.3, POUT), (MO + 0.1, POUT), (MO + 1.1, [0, 0, 0])))
A("pack_lid", move=K.mkeys((PK + 1.3, [0, 0, 0]), (PK + 2.1, [0, 0, 0.7]), (MO - 0.4, [0, 0, 0.7]), (MO + 0.2, [0, 0, 0])))
AK("pack_lid", (PK + 1.5, 1), (PK + 2.2, 0), (MO - 0.5, 0), (MO + 0.1, 1))
A("seats", move=K.mkeys((PK + 0.1, [0, 0, 0]), (PK + 1.0, [0, 0, 0.55]), (MO + 0.2, [0, 0, 0.55]), (MO + 1.1, [0, 0, 0])))
A("cells", emit=K.akeys((PK + 2.2, 0), (PK + 2.8, 0.55), (PK + 3.4, 0.25), (MO, 0.25), (MO + 0.5, 0)))
for k, nm in enumerate(COOLS):
    t0 = PK + 3.0 + 0.32 * k
    AK(nm, (PK + 0.2, 1), (PK + 0.21, 0), (t0, 0), (t0 + 0.4, 1), (MO + 0.2, 1), (MO + 0.6, 0))
    A(nm, emit=K.akeys((t0, 0.6), (t0 + 0.5, 1.4), (MO, 1.4)))
# skin fades the inner parts' visibility: hide the cage + casting a bit while the pack is out (cleaner)
# motors: glow + gears spin
for nm in ("motor_front", "motor_rear"):
    A(nm, emit=K.akeys((MO + 0.6, 0), (MO + 1.1, 0.7), (BE, 0.7), (BE + 0.5, 0)))
for nm, x in (("gear_front", XF), ("gear_rear", XR)):
    AK(nm, (MO + 0.5, 0), (MO + 1.0, 1), (BE + 0.2, 1), (BE + 0.7, 0))
    A(nm, emit=K.akeys((MO + 0.8, 0.0), (MO + 1.3, 0.6)))
    A(nm, move=[[0, [0, 0, 0], [0, 0, 0]], [u(MO + 1.0), [0, 0, 0], [0, 0, 0]], [u(BE + 0.4), [0, 0, 0], [0, 0, 720]], [1, [0, 0, 0], [0, 0, 720]]], ease="linear")
AK(["cage", "seats"], (MO + 0.4, 1), (MO + 1.0, 0.18), (BE + 0.1, 0.18), (BE + 0.8, 1))
# best: exploded stack (pack down, cage + casting up a bit, body and glass back above) ; back: everything drops home
for nm in ["pack_tray", "cells", "pack_lid"] + COOLS:
    A(nm, move=K.mkeys((BE + 0.2, [0, 0, 0]), (BE + 1.4, [0, 0, -0.0]), (BK, [0, 0, 0])))
A(["cage", "seats"], move=K.mkeys((BE + 0.2, [0, 0, 0]), (BE + 1.4, [0, 0, 0.45]), (BK + 0.5, [0, 0, 0.45]), (BK + 1.6, [0, 0, 0])))
A("casting", move=K.mkeys((BE + 0.2, [0, 0, 0]), (BE + 1.4, [0, 0, 0.45]), (BK + 0.5, [0, 0, 0.45]), (BK + 1.6, [0, 0, 0])))
A(["motor_front", "motor_rear"], move=K.mkeys((BE + 0.2, [0, 0, 0]), (BE + 1.4, [0, 0, -0.0])))
for nm in INNER:
    if nm in COOLS: continue
    AK(nm, (BK + 2.0, 1), (BK + 2.6, 0))
for w in WHEELS:
    AK(w, (0, 1))
AK(["wheel0", "wheel2"], (MO + 0.3, 1), (MO + 0.9, 0.2), (BE, 0.2), (BE + 0.6, 1))
for n, ks in AL.items():
    ks = sorted(ks, key=lambda q: q[0]); A(n, alpha=K.akeys(*ks))
parts, actions = K.finish()
ROOTROT = [[0, [0, 0, -14]], [u(4.4), [0, 0, 0]], [u(BE + 0.2), [0, 0, 0]], [u(BK - 0.2), [0, 0, 8]], [u(T), [0, 0, -6]], [1, [0, 0, -6]]]
# ---------------------------------------------------------------- camera (driver side = -y, nose -x)
HERO0 = [[-6.4, -8.6, 2.0], [0.15, 0, 0.85]]
HERO1 = [[-5.6, -9.4, 2.9], [0.3, 0, 0.9]]
WIDE = [[-7.4, -10.6, 5.0], [0.2, 0, 1.4]]
CAGE = [[-5.4, -8.0, 3.6], [0.3, 0, 0.75]]
CASTV = [[5.6, -7.6, 3.6], [1.3, 0, 0.75]]
PRESS = [[6.2, -9.0, 5.0], [1.5, 0, 2.5]]
PACK = [[-3.2, -9.4, 4.6], [-0.1, -1.9, 0.3]]
PACKT = [[-1.0, -5.6, 3.6], [-0.1, -2.1, 0.25]]
MOT = [[-4.4, -3.6, 3.0], [-0.9, 0, 0.35]]
STACK = [[-7.6, -10.2, 5.6], [0.2, 0, 2.4]]
END = [[-6.4, -8.6, 2.0], [0.15, 0, 0.85]]
cam = [[0, *HERO0], [u(SK - 0.4), *HERO1], [u(SK + 0.6), *WIDE], [u(BD + 0.6), *CAGE], [u(BD + 2.2), *CAGE], [u(BD + 3.6), *CASTV], [u(PR + 0.3), *CASTV], [u(PR + 1.4), *PRESS],
       [u(BF + 3.5), *PRESS], [u(BF + 4.6), *CASTV], [u(PK + 0.2), *CASTV], [u(PK + 1.6), *PACK], [u(PK + 2.8), *PACKT], [u(MO + 0.2), *PACKT], [u(MO + 1.2), *MOT],
       [u(BE + 0.1), *MOT], [u(BE + 1.4), *STACK], [u(BK + 0.6), *STACK], [u(BK + 2.4), *END], [1, *END]]
obj = dict(_doc="Tesla Model Y (2025 'Juniper' proportions) teardown asset, own geometry, NO logo/text; tools/obj_model_y.py; metres; master T = hs_012 episode seconds",
           master_seconds=T, scene_t=B, bg=CREAM, env=0.85, lens=34, near=0.1, view_offset=0.1, hemi=0.55, shadow_extent=8,
           lights=[[[5, -6, 9], 2.6, [1, 0.97, 0.9]], [[-7, -3, 4], 1.1, [0.65, 0.8, 1.0]], [[3, 7, 2], 0.9, [1.0, 0.86, 0.72]]],
           contact_shadow=dict(pos=[0, 0, 0.002], size=[6.2, 3.0], opacity=0.36),
           timeline=dict(overshoot=1.2, float=0.0, float_cycles=1, pulse=0.0, shake=0.0),
           root=dict(rot=ROOTROT), parts=parts, actions=actions,
           camera=dict(keys=cam, ease="sine", lens=[[0, 34], [1, 34]]), stage=dict(bloom=False, logdepth=True),
           parts_index=dict(body="Quicksilver body shell (lights, mirrors, grille, bumpers as subs)", glass="black glass greenhouse + glass roof",
                            cage="stamped steel body cage", casting="rear underbody single-piece casting", stamp0="70 stampings (stamp0-9 x 7)",
                            die_top="giga-press top die", die_bot="giga-press bottom die", sleeve="shot sleeve", melt="molten aluminium fill",
                            pack_tray="pack tray", cells=f"{NCELLS} drawn small cylinder cells (illustrative count)", cool00="coolant snakes (cool00-31)",
                            pack_lid="pack lid", seats="seats", motor_front="front drive unit", motor_rear="rear drive unit", gear_front="fixed reduction gear"))
p = ROOT / "shotlib/objects/model_y.json"; p.write_text(json.dumps(obj, separators=(",", ":"))); print(p, "T", T, "parts", len(parts), "cells", NCELLS, "size", p.stat().st_size)
