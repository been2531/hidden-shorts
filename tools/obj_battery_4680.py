"""Writes the reusable assembly object shotlib/objects/battery_4680.json (hs_004; reusable for any later 4680 / Cybercab / pack episode).
Tesla 4680-format cylindrical cell, generic (NO logo / wordmark / text on any part). Proportions from the TUM teardown
(Ank et al., J. Electrochem. Soc. 170 120536, 2023): can 46 mm x 80 mm (0.5 mm wall), 16 mm positive terminal on the closed
end, jelly roll 44.5 mm x 71 mm with a 5 mm hollow core (no mandrel), held by two 10 mm blue tapes; notched + folded
("tabless") electrode flaps at both roll ends; aluminium (cathode) and copper (anode) current-collector disks with hexagonal
symmetry, laser-welded seams; negative end closed by a crimped cap with a copper rivet. 1 unit = 10 mm; axis +Z;
cap (negative) end at z=0, terminal (positive) end at z=8.
Separate parts: can, cap, roll, tapes, tabs_top/tabs_bot (folded flaps), disk_al/disk_cu (+ welds), 4 sheet ribbons
(cathode/separator/anode/separator) that unwind and re-roll, foil_edge + 20 flaps (laser-cut tabless edge), old_tab +
path_long/path_up (single-tab long current path), paths_short (tabless short paths), laser, dims, cell_2170 (scale ref), pack.
Fade-in rule (template quirk): every part keeps material alpha 1; fades are done only with alpha actions.
Master timeline = hs_004 episode seconds (tools/hs004_common.py windows). Re-run after any narration change."""
import json, math, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hs004_common import windows, ROOT
B = windows(); T = round(B[-1], 3)
u = lambda t: round(max(0.0, min(T, t)) / T, 5)
S = dict(zip(["hook", "size", "open", "unwind", "tab", "tabless", "short", "disks", "back", "ramp"], B))
CREAM = [0.90, 0.865, 0.80]
CAN = dict(color=[0.80, 0.81, 0.82], metal=1.0, rough=0.2)
AL = dict(color=[0.86, 0.87, 0.89], metal=1.0, rough=0.28)
CU = dict(color=[0.86, 0.46, 0.24], metal=1.0, rough=0.26)
SEP = dict(color=[0.95, 0.96, 0.97], rough=0.55)
ANODE = dict(color=[0.09, 0.09, 0.10], rough=0.7)
CATH = dict(color=[0.26, 0.29, 0.36], rough=0.55)
TAPE = dict(color=[0.22, 0.45, 0.86], rough=0.45)
TEAL = [0.0, 0.62, 0.68]
GLOW = dict(color=TEAL, emit=TEAL, rough=0.3)
parts, actions = [], []
def P(name, geo, mat, pos=(0, 0, 0), rot=None, sub=None, **kw):
    d = dict(name=name, geo=geo, **mat, pos=list(pos), at=0.0, fly=0.0001, **kw)
    if rot: d["rot"] = list(rot)
    if sub: d["sub"] = sub
    parts.append(d); return d
def A(names, **kw): actions.append(dict(parts=names if isinstance(names, list) else [names], **kw))
def akeys(*pairs):   # pairs of (seconds, alpha) -> template keys with u=0/1 ends
    k = [[0, pairs[0][1]]] + [[u(t), a] for t, a in pairs] + [[1, pairs[-1][1]]]; return k
def mkeys(*pairs):   # (seconds, [dx,dy,dz], [rx,ry,rz]?) -> move/scale keys
    k = lambda t, x: [t, *x[1:]]
    return [k(0, pairs[0])] + [k(u(x[0]), x) for x in pairs] + [k(1, pairs[-1])]
# ---------------------------------------------------------------- can (closed positive end at z=8) + cap (negative end, z=0)
RO, RI, H = 2.3, 2.25, 8.0
can_geo = dict(type="lathe", pts=[[RI, 0.0], [RO, 0.0], [RO, H - 0.08], [RO - 0.05, H - 0.01], [RO - 0.12, H], [0.0, H], [0.0, H - 0.05], [RI, H - 0.05], [RI, 0.0]], seg=96)
P("can", can_geo, CAN, side="double", sub=[
    dict(geo=dict(type="cyl", r=0.8, h=0.1, seg=64), pos=[0, 0, H], **CAN),                                  # 16 mm positive terminal (+1 mm)
    dict(geo=dict(type="torus", r=0.86, tube=0.035), pos=[0, 0, H + 0.01], color=[0.12, 0.12, 0.13], rough=0.5)])   # terminal insulator ring
P("cap", dict(type="cyl", r=RO, h=0.14, seg=96), CAN, pos=(0, 0, -0.1), sub=[
    dict(geo=dict(type="torus", r=2.22, tube=0.06), pos=[0, 0, 0.14], **CAN),                                  # crimped rim
    dict(geo=dict(type="cyl", r=0.26, h=0.05, seg=32), pos=[0, 0, -0.04], **CU)])                             # copper rivet (fill hole)
# ---------------------------------------------------------------- jelly roll (44.5 x 71 mm, 5 mm hollow core) + tapes + folded flaps
Z0, Z1, RR = 0.45, 7.55, 2.10
P("roll", dict(type="lathe", pts=[[0.25, Z0], [RR, Z0], [RR, Z1], [0.25, Z1], [0.25, Z0]], seg=96), SEP)
P("tapes", dict(type="lathe", pts=[[RR + 0.08, 0.7], [RR + 0.1, 0.7], [RR + 0.1, 1.7], [RR + 0.08, 1.7]], seg=96), TAPE,
  sub=[dict(geo=dict(type="lathe", pts=[[RR + 0.08, 6.3], [RR + 0.1, 6.3], [RR + 0.1, 7.3], [RR + 0.08, 7.3]], seg=96), **TAPE)])
def flap_rings(z, mat):
    subs = []
    for k, r in enumerate([0.55, 0.85, 1.15, 1.45, 1.75, 2.02]):
        n = int(2 * math.pi * r / 0.24)
        subs.append(dict(geo=dict(type="array", count=n, radius=r, z=0, phase=7 * k, geo=dict(type="box", size=[0.32, 0.2, 0.025])), pos=[0, 0, z], **mat))
    return subs
P("tabs_top", dict(type="cyl", r=0.4, h=0.02, seg=48), AL, pos=(0, 0, Z1), sub=flap_rings(0.02, AL))       # cathode flaps -> positive end
P("tabs_bot", dict(type="cyl", r=0.4, h=0.02, seg=48), CU, pos=(0, 0, Z0 - 0.02), sub=flap_rings(-0.01, CU))
# ---------------------------------------------------------------- current-collector disks (hexagonal) + laser welds
def disk(name, z, mat, explode_z, t_in, t_seat):
    P(name, dict(type="cyl", r=2.0, h=0.03, seg=6), mat, pos=(0, 0, z), sub=[
        dict(geo=dict(type="box", size=[0.5, 1.6, 0.03]), pos=[0, 0.9, 0.02], **mat),                           # leaf-shaped connector
        dict(geo=dict(type="cyl", r=0.55, h=0.03, seg=6), pos=[0, 0, 0.02], **mat)])
    A(name, ease="sine", move=mkeys((t_in, [0, 0, explode_z]), (t_seat, [0, 0, -0.05 * math.copysign(1, explode_z)]), (t_seat + 0.12, [0, 0, 0])))
    A(name, alpha=akeys((t_in - 0.05, 0), (t_in + 0.25, 1)))
def welds(name, z, t):
    P(name, dict(type="array", count=5, radius=1.1, z=0, geo=dict(type="box", size=[1.6, 0.11, 0.04])), dict(color=[0.95, 0.42, 0.08], emit=[1.0, 0.4, 0.05], rough=0.3), pos=(0, 0, z))
    A(name, alpha=akeys((t - 0.02, 0), (t + 0.08, 1)))
    A(name, emit=akeys((t, 0.0), (t + 0.1, 2.2), (t + 0.9, 0.25)))
D0 = S["disks"]
disk("disk_al", Z1 + 0.04, dict(color=[0.66, 0.69, 0.73], metal=1.0, rough=0.42), 3.2, D0 + 0.05, D0 + 0.8); welds("welds_top", Z1 + 0.08, D0 + 1.0)
disk("disk_cu", Z0 - 0.06, CU, -3.2, D0 + 0.9, D0 + 1.6); welds("welds_bot", Z0 - 0.1, D0 + 1.85)
# ---------------------------------------------------------------- the electrode sheet: 4 ribbons that unwind from the roll and re-roll
# illustration order front->back once flat: cathode, separator, anode, separator (staircase lengths + a slight backward fan so all
# four layers read from the oblique camera); real winding order is separator-wrapped (Ank et al.) - simplified on purpose
LAYERS = [("sheet_cath", 2.18, 6.0, 6.9, CATH, 0), ("sheet_sep1", 2.16, 6.6, 7.1, SEP, 1), ("sheet_anode", 2.14, 7.2, 6.9, ANODE, 2), ("sheet_sep2", 2.12, 7.8, 7.1, SEP, 3)]
FAN = 0.06
NPT = 72
def sheet_pts(r, L, d, j=0):
    """attached at angle -90 deg (front, y=-r) and wound CCW; d = unwound length from the free end -> straight tangent along the
    peel direction. d = L -> fully flat along +X at y=-r. Returns ribbon local [x0,z0,...] (local z = -world y)."""
    sp = L - d; th_p = -math.pi / 2 + sp / r
    pk = (r * math.cos(th_p), r * math.sin(th_p)); tg = (-math.sin(th_p), math.cos(th_p))
    out = []
    for i in range(NPT):
        s = L * i / (NPT - 1)
        if s <= sp: th = -math.pi / 2 + s / r; x, y = r * math.cos(th), r * math.sin(th)
        else: x, y = pk[0] + (s - sp) * tg[0], pk[1] + (s - sp) * tg[1] + j * FAN * (s - sp) * (d / L)
        out += [round(x, 4), round(-y, 4)]
    return out
U0, U1 = S["unwind"] + 0.2, S["unwind"] + 2.7          # unwind (scene 3)
R0, R1 = S["short"] + 0.25, S["short"] + 2.1            # re-roll (scene 6)
NK = 14
for name, r, L, h, mat, j in LAYERS:
    keys = [[0, sheet_pts(r, L, 0)], [u(U0), sheet_pts(r, L, 0)]]
    for k in range(1, NK + 1):
        f = k / NK; fe = 0.5 - 0.5 * math.cos(math.pi * f); keys.append([u(U0 + (U1 - U0) * f), sheet_pts(r, L, L * fe, j)])
    keys.append([u(R0), sheet_pts(r, L, L, j)])
    for k in range(1, NK + 1):
        f = k / NK; fe = 0.5 - 0.5 * math.cos(math.pi * f); keys.append([u(R0 + (R1 - R0) * f), sheet_pts(r, L, L * (1 - fe), j)])
    keys.append([1, sheet_pts(r, L, 0)])
    P(name, dict(type="ribbon", h=h, thick=0.012, keys=keys), mat, pos=(0, 0, 4.0), rot=(90, 0, 0), side="double")
    A(name, alpha=akeys((U0 - 0.05, 0), (U0 + 0.3, 1), (R1 - 0.1, 1), (R1 + 0.25, 0)))
A("tapes", alpha=akeys((U0 - 0.25, 1), (U0 + 0.05, 0), (R1, 0), (R1 + 0.35, 1)))
# ---------------------------------------------------------------- single tab + long current path (scene 4, slow)
TB = S["tab"]; XE = 5.8; ZTOP = 4.0 + 6.9 / 2       # electrode top edge 7.45
P("old_tab", dict(type="box", size=[0.38, 0.03, 1.05]), AL, pos=(XE - 0.25, -2.195, ZTOP + 0.48))
A("old_tab", alpha=akeys((TB + 0.15, 0), (TB + 0.5, 1), (S["tabless"] + 0.1, 1), (S["tabless"] + 0.5, 0)))
P("path_long", dict(type="cyl", r=0.09, h=XE - 0.45, seg=16), GLOW, pos=(0.2, -2.23, 4.0), rot=(0, 90, 0))
P("path_up", dict(type="cyl", r=0.09, h=ZTOP + 0.9 - 4.0, seg=16), GLOW, pos=(XE - 0.25, -2.23, 4.0))
P("spark", dict(type="sphere", r=0.2), GLOW)
TL0, TL1, TU1 = TB + 1.0, TB + 4.2, TB + 5.1
A("path_long", scale=mkeys((TL0, [1, 1, 0.002]), (TL1, [1, 1, 1])), ease="linear")
A("path_up", scale=mkeys((TL1, [1, 1, 0.002]), (TU1, [1, 1, 1])), ease="linear")
A(["path_long", "path_up"], alpha=akeys((TL0 - 0.05, 0), (TL0 + 0.1, 1), (S["tabless"] + 0.1, 1), (S["tabless"] + 0.5, 0)))
A(["path_long", "path_up", "spark"], emit=akeys((0, 1.0)))
A("spark", move=mkeys((TL0, [0.2, -2.25, 4.0]), (TL1, [XE - 0.25, -2.25, 4.0]), (TU1, [XE - 0.25, -2.25, ZTOP + 0.9])), ease="linear")
A("spark", alpha=akeys((TL0 - 0.05, 0), (TL0 + 0.1, 1), (TU1 + 0.3, 1), (TU1 + 0.6, 0)))
# ---------------------------------------------------------------- tabless: foil edge -> laser cuts flaps -> flaps fold flat -> short paths (scene 5, slow)
TS = S["tabless"]; XA, XB = 0.35, 5.75; NF = 20; LZ0, LZ1 = TS + 0.5, TS + 2.7; FOLD0 = TS + 2.9
P("foil_edge", dict(type="extrude", shape=[[-(XB - XA + 0.2), 0], [0, 0], [0, 0.012], [-(XB - XA + 0.2), 0.012]], depth=0.62), AL, pos=(XB + 0.1, -2.2, ZTOP))
A("foil_edge", alpha=akeys((U1 - 0.1, 0), (U1 + 0.3, 1), (LZ1, 1), (LZ1 + 0.05, 0)))
A("foil_edge", scale=mkeys((LZ0, [1, 1, 1]), (LZ1, [0.002, 1, 1])), ease="linear")
xl = lambda t: XA + (XB - XA) * (t - LZ0) / (LZ1 - LZ0)
P("laser", dict(type="box", size=[0.5, 0.5, 0.36], bevel=0.06), dict(color=[0.16, 0.17, 0.19], metal=0.5, rough=0.35), pos=(0, -2.2, ZTOP + 2.3),
  sub=[dict(geo=dict(type="cyl", r=0.03, h=1.85, seg=10), pos=[0, 0, -1.85], color=[1.0, 0.12, 0.05], emit=[1.0, 0.12, 0.05]),
       dict(geo=dict(type="sphere", r=0.09), pos=[0, 0, -1.86], color=[1.0, 0.35, 0.1], emit=[1.0, 0.3, 0.05])])
A("laser", move=mkeys((LZ0 - 0.3, [XA - 0.6, 0, 0]), (LZ0, [XA, 0, 0]), (LZ1, [XB, 0, 0]), (LZ1 + 0.5, [XB + 1.2, 0, 0.6])), ease="linear")
A("laser", alpha=akeys((LZ0 - 0.5, 0), (LZ0 - 0.25, 1), (LZ1 + 0.2, 1), (LZ1 + 0.5, 0)))
A("laser", emit=akeys((0, 1.8)))
FL = [f"flap_{k:02d}" for k in range(NF)]
for k, n in enumerate(FL):
    x = XA + (XB - XA) * (k + 0.5) / NF; tc = LZ0 + (LZ1 - LZ0) * (k + 0.5) / NF; tf = FOLD0 + 0.05 * k
    P(n, dict(type="extrude", shape=[[-0.09, 0], [0.09, 0], [0.07, 0.012], [-0.07, 0.012]], depth=0.62), AL, pos=(x, -2.2, ZTOP))
    A(n, alpha=akeys((tc - 0.02, 0), (tc + 0.06, 1), (S["short"] + 0.05, 1), (S["short"] + 0.4, 0)))
    A(n, move=mkeys((tf, [0, 0, 0], [0, 0, 0]), (tf + 0.55, [0, 0, 0], [-84, 0, -6]), (tf + 0.7, [0, 0, 0], [-80, 0, -6])), ease="sine")
    A(n, emit=akeys((TS + 4.3, 0), (TS + 4.7, 0.9)))
P("paths_short", dict(type="cyl", r=0.05, h=1.05, seg=10), GLOW, pos=(XA + (XB - XA) * 0.5 / NF, -2.23, ZTOP - 1.0),
  sub=[dict(geo=dict(type="cyl", r=0.05, h=1.05, seg=10), pos=[(XB - XA) * k / NF, 0, 0], **GLOW) for k in range(1, NF)])
A("paths_short", scale=mkeys((TS + 4.2, [1, 1, 0.002]), (TS + 4.7, [1, 1, 1])))
A("paths_short", alpha=akeys((TS + 4.15, 0), (TS + 4.3, 1), (S["short"] + 0.05, 1), (S["short"] + 0.4, 0)))
A("paths_short", emit=akeys((0, 1.0)))
# scene 6: short paths shown on the re-rolled end (flaps glow teal)
P("end_glow", dict(type="cyl", r=0.4, h=0.02, seg=48), GLOW, pos=(0, 0, Z1 + 0.012), sub=flap_rings(0.02, GLOW))   # every flap = a contact
A("end_glow", alpha=akeys((R1 + 0.15, 0), (R1 + 0.6, 1), (S["disks"] - 0.1, 1), (S["disks"] + 0.3, 0)))
A("end_glow", emit=akeys((0, 0.8)))
# ---------------------------------------------------------------- open (scene 2) + reassemble (scene 8)
O0, BK = S["open"], S["back"]
A("can", ease="sine", move=mkeys((O0 + 0.1, [0, 0, 0]), (O0 + 1.4, [0, 0, 30]), (BK + 0.05, [0, 0, 30]), (BK + 0.95, [0, 0, -0.06]), (BK + 1.08, [0, 0, 0])))
A("cap", ease="sine", move=mkeys((O0 + 0.25, [0, 0, 0]), (O0 + 1.3, [0, 0, -12]), (BK + 0.6, [0, 0, -12]), (BK + 1.25, [0, 0, 0.06]), (BK + 1.38, [0, 0, 0])))
A("cap", alpha=akeys((O0 + 0.7, 1), (O0 + 1.2, 0), (BK + 0.6, 0), (BK + 0.9, 1)))
A("cap", scale=mkeys((BK + 1.3, [1, 1, 1]), (BK + 1.4, [1.025, 1.025, 0.8]), (BK + 1.55, [1, 1, 1])))     # crimp click
# ---------------------------------------------------------------- size (scene 1): dimension lines + smaller 2170 cell for scale (no text on objects)
Z_ = S["size"]
P("dim_w", dict(type="cyl", r=0.07, h=2 * RO, seg=10), GLOW, pos=(-RO, -RO - 0.05, H + 0.75), rot=(0, 90, 0),
  sub=[dict(geo=dict(type="cyl", r=0.04, h=0.5, seg=8), pos=[0, 0, z], rot=[90, 0, 0], **GLOW) for z in (0, 2 * RO)])
P("dim_h", dict(type="cyl", r=0.07, h=H, seg=10), GLOW, pos=(RO + 0.7, -0.4, 0),
  sub=[dict(geo=dict(type="cyl", r=0.04, h=0.5, seg=8), pos=[-0.25, 0, z], rot=[0, 90, 0], **GLOW) for z in (0, H)])
A("dim_w", scale=mkeys((Z_ + 0.4, [1, 1, 0.002]), (Z_ + 1.1, [1, 1, 1])))
A("dim_h", scale=mkeys((Z_ + 1.4, [1, 1, 0.002]), (Z_ + 2.2, [1, 1, 1])))
A(["dim_w"], alpha=akeys((Z_ + 0.35, 0), (Z_ + 0.45, 1), (O0 - 0.1, 1), (O0 + 0.2, 0)))
A(["dim_h"], alpha=akeys((Z_ + 1.35, 0), (Z_ + 1.45, 1), (O0 - 0.1, 1), (O0 + 0.2, 0)))
A(["dim_w", "dim_h"], emit=akeys((0, 0.9)))
P("cell_2170", dict(type="cyl", r=1.05, h=7.0, seg=64), CAN, pos=(-4.6, 0.6, 0), sub=[dict(geo=dict(type="cyl", r=0.45, h=0.1, seg=32), pos=[0, 0, 7.0], **CAN)])
A("cell_2170", alpha=akeys((Z_ + 2.0, 0), (Z_ + 2.4, 1), (O0 - 0.15, 1), (O0 + 0.15, 0)))
A("cell_2170", move=mkeys((Z_ + 2.0, [-1.5, 0, 0]), (Z_ + 2.6, [0, 0, 0])), ease="sine")
# ---------------------------------------------------------------- ramp (scene 9): finished cells line up behind (pack scale)
RP = S["ramp"]
grid = [(x, y) for y, xs in ((6.0, (-7.5, -2.5, 2.5, 7.5)), (10.4, (-10.0, -5.0, 0.0, 5.0, 10.0)), (14.8, (-12.5, -7.5, -2.5, 2.5, 7.5, 12.5))) for x in xs]
cell_sub = lambda x, y: [dict(geo=dict(type="cyl", r=RO, h=H, seg=64), pos=[x, y, 0], **CAN), dict(geo=dict(type="cyl", r=0.8, h=0.1, seg=32), pos=[x, y, H], **CAN)]
psub = [s for (x, y) in grid[1:] for s in cell_sub(x, y)] + [dict(geo=dict(type="cyl", r=0.8, h=0.1, seg=32), pos=[grid[0][0], grid[0][1], H], **CAN)]
for q in psub: q["pos"] = [q["pos"][0] - grid[0][0], q["pos"][1] - grid[0][1], q["pos"][2]]   # sub pos is relative to the part
P("pack", dict(type="cyl", r=RO, h=H, seg=64), CAN, pos=(grid[0][0], grid[0][1], 0), sub=psub)
A("pack", alpha=akeys((RP + 0.2, 0), (RP + 0.9, 1)))
A("pack", move=mkeys((RP + 0.2, [0, 0, -1.2]), (RP + 1.2, [0, 0, 0])), ease="sine")
# hook: the finished cell drops in (motion from frame 0) and settles with a click
ROOTMOVE = [[0, [0, 0, 1.4]], [u(0.3), [0, 0, -0.1]], [u(0.42), [0, 0, 0]], [1, [0, 0, 0]]]
# hidden parts still cast shadows in the template -> while a part's alpha is 0 on both ends of a key segment, shrink it to ~0
# (extra multiplicative scale action; materials keep alpha 1, so fade-ins are not capped)
for act in [x for x in actions if "alpha" in x]:
    ak, sk = act["alpha"], []
    for i in range(len(ak) - 1):
        (u0, a0), (u1, a1) = ak[i], ak[i + 1]
        v = [1e-4] * 3 if (a0 == 0 and a1 == 0) else [1, 1, 1]
        sk += [[u0 + (1e-5 if i else 0), v], [max(u0, u1 - 1e-5), v]]
    sk.append([1, sk[-1][1]])
    actions.append(dict(parts=act["parts"], scale=sk, ease="linear"))
# ---------------------------------------------------------------- camera (world): [u, pos, target]
HERO0 = [[4.0, -13.8, 11.6], [0, 0, 4.4]]
HERO1 = [[4.8, -15.8, 9.0], [0, 0, 4.0]]
SIZE = [[1.2, -17.5, 9.2], [-1.4, 0, 4.0]]
OPEN = [[4.4, -14.0, 9.0], [0, 0, 4.2]]
SHEET = [[14.8, -16.8, 12.2], [3.0, 0.4, 4.0]]
TABV = [[13.6, -15.8, 12.4], [2.9, 0.0, 4.8]]
EDGE = [[9.6, -10.6, 11.6], [3.0, -1.0, 6.6]]
TOP = [[2.2, -5.2, 15.5], [0, 0, 7.4]]
DISK = [[4.6, -13.6, 11.2], [0, 0, 4.0]]
BACK = [[5.0, -15.8, 9.6], [0, 0, 4.0]]
WIDE = [[7.5, -24.0, 15.5], [0, 4.0, 3.5]]
cam = [[0, *HERO0], [u(S["size"] - 0.3), *HERO1], [u(S["size"] + 0.4), *SIZE], [u(O0 - 0.1), *SIZE], [u(O0 + 0.6), *OPEN],
       [u(S["unwind"] + 0.3), *OPEN], [u(U1), *SHEET], [u(TB + 0.3), *SHEET], [u(TB + 1.2), *TABV], [u(TS + 0.1), *TABV],
       [u(TS + 0.8), *EDGE], [u(S["short"] + 0.2), *EDGE], [u(R1 + 0.3), *TOP], [u(S["disks"] - 0.1), *TOP], [u(S["disks"] + 0.5), *DISK],
       [u(BK + 0.2), *DISK], [u(BK + 1.0), *BACK], [u(RP + 0.1), *BACK], [u(RP + 2.4), *WIDE], [1, *WIDE]]
LENS = [[0, 40], [1, 40]]
obj = dict(_doc="Tesla 4680-format cylindrical cell (generic, NO logo/text); tools/obj_battery_4680.py; TUM teardown proportions; master T = hs_004 episode seconds",
           master_seconds=T, scene_t=B, bg=CREAM, env=0.85, lens=40, near=0.2, view_offset=0.1, hemi=0.55, shadow_extent=24,
           lights=[[[6, -9, 12], 2.5, [1, 0.97, 0.92]], [[-8, -3, 5], 1.1, [0.75, 0.85, 1.0]], [[3, 8, 6], 1.3, [1.0, 0.9, 0.8]]],
           contact_shadow=dict(pos=[0, 0, -0.12], size=[7.5, 7.5], opacity=0.28),
           timeline=dict(overshoot=1.2, float=0.0, float_cycles=1, pulse=0.0, shake=0.0),
           root=dict(rot=[[0, [0, 0, 0]], [1, [0, 0, 0]]], move=ROOTMOVE), parts=parts, actions=actions,
           camera=dict(keys=cam, ease="sine", lens=LENS), stage=dict(bloom=False, logdepth=True),
           parts_index=dict(can="46x80 mm can, closed positive end + 16 mm terminal", cap="crimped negative cap + copper rivet", roll="jelly roll 44.5x71 mm, 5 mm core",
                            tapes="two 10 mm blue tapes", tabs_top="folded aluminium (cathode) flaps", tabs_bot="folded copper (anode) flaps",
                            disk_al="hexagonal aluminium collector disk", disk_cu="hexagonal copper collector disk",
                            sheets="cathode / separator / anode / separator ribbons (unwind + re-roll)", flaps="20 laser-cut flaps (tabless edge)",
                            old_tab="single conventional tab (comparison)", pack="cells lining up (scale)"))
p = ROOT / "shotlib/objects/battery_4680.json"; p.write_text(json.dumps(obj, indent=1)); print(p, "T", T, "parts", len(parts))
