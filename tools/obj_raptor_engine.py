"""Writes the reusable assembly object shotlib/objects/raptor_engine.json (hs_010; reusable for Starship / Super Heavy / Raptor-vs-Merlin
episodes). Generic Raptor-3-like full-flow staged-combustion methalox engine, own procedural geometry, NO logo / text / serials.
Look from SpaceX's Aug 2024 Raptor 1/2/3 photos (refs in /workspace/refs/raptor): dark matte nozzle + chamber, gimbal block on top,
one big J-shaped duct on one side, a hanging turbopump/preburner pod on each side, a flange skirt over the nozzle, almost no
external plumbing (Raptor 1/2-style pipe tangle exists only as the 'legacy_pipes' ghost for the hook). Proportions: 1 unit = 0.25 m,
height ~12.3 (3.1 m), nozzle exit r 2.67 (1.3 m dia). Axis +Z, nozzle exit at z=0.
Parts: nozzle, skirt, chamber, manifold, powerhead, gimbal, pump_f/pump_o (+ rotor_f/rotor_o turbines), pre_f/pre_o (preburner pods),
fuel_duct (J duct to the nozzle-top cooling manifold), legacy_pipes/legacy_red (ghost), flow_ch4/flow_lox (propellant feeds),
hot_f*/hot_o* (hot-gas path segments), chamber_core (combustion glow), regen_* (cooling channels, 4 nozzle bands + chamber),
inside_paths (internalised secondary paths), plume, cluster (32 more engines, Super Heavy layout 3/10/20) + booster_skirt.
Fade-in rule (template quirk): every part keeps material alpha 1; fades only via alpha actions (tools/asm_kit.Kit.finish).
Master timeline = hs_010 episode seconds (tools/hs010_common.py windows). Re-run after any narration change."""
import json, math, random, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from asm_kit import Kit, tube, merge, bezier, CREAM, TEAL, ORANGE, LIGHTS
from hs010_common import windows, KEYS, ROOT
B = windows(); T = round(B[-1], 3); S = dict(zip(KEYS, B))
K = Kit(T); P, A, u = K.P, K.A, K.u
DARK = dict(color=[0.085, 0.09, 0.10], metal=0.3, rough=0.6)
DARK2 = dict(color=[0.14, 0.145, 0.155], metal=0.55, rough=0.48)
STEEL = dict(color=[0.74, 0.75, 0.77], metal=1.0, rough=0.3)
BLUECAP = dict(color=[0.30, 0.45, 0.62], metal=0.6, rough=0.35)
REDCAP = dict(color=[0.62, 0.20, 0.16], metal=0.3, rough=0.5)
LOXC = [0.45, 0.70, 1.0]
GLOW_T = dict(color=TEAL, emit=TEAL, rough=0.3)
GLOW_B = dict(color=LOXC, emit=LOXC, rough=0.3)
GLOW_O = dict(color=ORANGE, emit=ORANGE, rough=0.3)
# ---------------------------------------------------------------- profile (z from nozzle exit)
NOZ = [(2.67, 0.0), (2.52, 1.2), (2.34, 2.4), (2.14, 3.5), (1.95, 4.5), (1.88, 4.93)]
def nozzle_geo(seg=96, wall=0.05):
    out = NOZ; inn = [(r - wall, z) for r, z in reversed(out)]
    return dict(type="lathe", pts=[list(p) for p in out] + [list(p) for p in inn] + [list(out[0])], seg=seg)
SKIRT = [[1.88, 4.93], [2.22, 5.10], [2.27, 5.32], [2.05, 5.55], [1.45, 5.80], [1.15, 6.0], [0.2, 6.0], [0.2, 4.93], [1.88, 4.93]]
# ---------------------------------------------------------------- engine body
P("nozzle", nozzle_geo(), DARK, side="double", sub=[dict(geo=dict(type="torus", r=2.66, tube=0.04), pos=[0, 0, 0.02], **DARK2)])
P("skirt", dict(type="lathe", pts=SKIRT, seg=96), DARK, sub=[
    dict(geo=dict(type="cyl", r=2.29, h=0.16, seg=96), pos=[0, 0, 5.18], **STEEL),          # clamp band
    *[dict(geo=dict(type="box", size=[0.16, 0.12, 0.26]), pos=[2.3 * math.cos(a), 2.3 * math.sin(a), 5.12], rot=[0, 0, math.degrees(a)], **dict(color=[0.80, 0.62, 0.20], metal=1.0, rough=0.35)) for a in (0.5, 2.6, 4.2)]])
CH = [[1.15, 5.95], [1.22, 6.3], [1.22, 7.6], [1.35, 7.85], [0.2, 7.85], [0.2, 5.95], [1.15, 5.95]]
P("chamber", dict(type="lathe", pts=CH, seg=72), DARK, sub=[dict(geo=dict(type="torus", r=1.24, tube=0.07), pos=[0, 0, z], **DARK2) for z in (6.45, 6.8, 7.15, 7.5)])
P("manifold", dict(type="lathe", pts=[[1.2, 7.8], [1.95, 7.85], [2.05, 8.05], [1.95, 8.3], [1.25, 8.45], [0.2, 8.45], [0.2, 7.8], [1.2, 7.8]], seg=72), DARK2)
PH_SUB = [dict(geo=dict(type="box", size=[0.42, 0.3, 0.36], bevel=0.05), pos=[0.95 * math.cos(a), 0.95 * math.sin(a), 9.0 + 0.5 * (k % 3)], rot=[0, 0, math.degrees(a)], **STEEL)
          for k, a in enumerate([0.3, 1.2, 1.9, 2.7, 3.6, 4.4, 5.2, 5.9])]
PH_SUB += [dict(geo=dict(type="cyl", r=0.1, h=0.25, seg=16), pos=[0.7 * math.cos(a), 0.7 * math.sin(a), 10.4], **STEEL) for a in (0.8, 2.4, 3.9, 5.5)]
P("powerhead", dict(type="lathe", pts=[[0.95, 8.45], [1.05, 8.7], [1.0, 10.2], [0.85, 10.55], [0.2, 10.6], [0.2, 8.45], [0.95, 8.45]], seg=64), DARK2, sub=PH_SUB)
P("gimbal", dict(type="cyl", r=0.8, h=0.2, seg=64), STEEL, pos=(0, 0, 10.6), sub=[
    dict(geo=dict(type="cyl", r=0.5, h=0.75, seg=48), pos=[0, 0, 0.2], **dict(color=[0.42, 0.43, 0.46], metal=0.9, rough=0.35)),
    dict(geo=dict(type="cyl", r=0.56, h=0.1, seg=48), pos=[0, 0, 0.55], **DARK2),
    dict(geo=dict(type="cyl", r=0.46, h=0.32, seg=48), pos=[0, 0, 0.95], **BLUECAP),
    dict(geo=dict(type="cyl", r=0.48, h=0.08, seg=48), pos=[0, 0, 1.27], **REDCAP),
    *[dict(geo=dict(type="box", size=[0.18, 0.18, 0.3]), pos=[0.66 * math.cos(a), 0.66 * math.sin(a), 0.2], **STEEL) for a in [k * math.pi / 3 for k in range(6)]]])
# ---------------------------------------------------------------- turbopumps (pump on top, turbine disc under it) + preburner pods
PX = 1.55
def side(tag, sgn, cap, glow):
    x = sgn * PX
    P(f"pump_{tag}", dict(type="lathe", pts=[[0.0, 9.0], [0.5, 9.0], [0.56, 9.3], [0.56, 10.2], [0.4, 10.45], [0.0, 10.5]], seg=48), dict(DARK2, emit=glow), pos=(x, 0, 0),
      sub=[dict(geo=dict(type="cyl", r=0.36, h=0.14, seg=40), pos=[0, 0, 10.42], **cap),
           dict(geo=dict(type="torus", r=0.58, tube=0.05), pos=[0, 0, 9.6], **STEEL)])
    P(f"rotor_{tag}", dict(type="gear", r=0.5, teeth=20, tooth=0.08, h=0.22), dict(color=[0.95, 0.72, 0.35], metal=0.8, rough=0.3), pos=(x, 0, 9.55))
    P(f"pre_{tag}", dict(type="lathe", pts=[[0.0, 6.1], [0.22, 6.18], [0.38, 6.5], [0.44, 7.2], [0.44, 8.6], [0.36, 9.0], [0.0, 9.0]], seg=40), DARK, pos=(x, 0, 0),
      sub=[dict(geo=dict(type="torus", r=0.45, tube=0.04), pos=[0, 0, z], **DARK2) for z in (7.4, 8.2)])
side("f", -1, BLUECAP, TEAL); side("o", 1, dict(color=[0.55, 0.57, 0.6], metal=0.9, rough=0.3), LOXC)
DUCT = bezier([-PX - 0.25, -0.35, 10.25], [-3.0, -0.35, 10.9], [-2.75, -0.35, 6.6], [-1.75, -0.3, 5.75], 26)
P("fuel_duct", tube(DUCT, 0.27, 20), DARK2)
# ---------------------------------------------------------------- legacy plumbing ghost (Raptor 1/2 look) for the hook
random.seed(4)
def rnd_pipe():
    a0 = random.uniform(0, 2 * math.pi); a1 = a0 + random.uniform(-1.6, 1.6)
    z0, z1 = random.uniform(6.2, 10.4), random.uniform(6.2, 10.4); r0, r1 = random.uniform(1.15, 1.7), random.uniform(1.15, 1.7)
    p0 = [r0 * math.cos(a0), r0 * math.sin(a0), z0]; p3 = [r1 * math.cos(a1), r1 * math.sin(a1), z1]
    rm = random.uniform(1.9, 2.4); am = (a0 + a1) / 2
    return tube(bezier(p0, [rm * math.cos(a0), rm * math.sin(a0), z0], [rm * math.cos(a1), rm * math.sin(a1), z1], p3, 14), random.uniform(0.04, 0.11), 8)
P("legacy_pipes", merge(*[rnd_pipe() for _ in range(34)]), STEEL)
P("legacy_red", merge(*[rnd_pipe() for _ in range(9)]), dict(color=[0.80, 0.22, 0.16], rough=0.5))
P("legacy_boxes", dict(type="box", size=[0.5, 0.35, 0.5], bevel=0.04), STEEL, pos=(1.5, -1.0, 9.3), sub=[
    dict(geo=dict(type="box", size=[0.45, 0.3, 0.55], bevel=0.04), pos=[-2.6, 0.5, -1.5], **STEEL),
    dict(geo=dict(type="box", size=[0.6, 0.3, 0.45], bevel=0.04), pos=[-1.0, 2.4, -0.4], **dict(color=[0.65, 0.75, 0.55], rough=0.5)),
    dict(geo=dict(type="cyl", r=0.22, h=1.4, seg=24), pos=[0.4, 0.4, -2.6], rot=[20, 0, 0], **STEEL)])
# ---------------------------------------------------------------- flows (front side y<0 so they read from the camera)
FY = -0.62
P("pre_glow_f", dict(type="lathe", pts=[[0, 6.3], [0.3, 6.6], [0.34, 8.7], [0, 8.85]], seg=32), GLOW_O, pos=(-PX, 0, 0))
P("pre_glow_o", dict(type="lathe", pts=[[0, 6.3], [0.3, 6.6], [0.34, 8.7], [0, 8.85]], seg=32), GLOW_O, pos=(PX, 0, 0))
HOT = {s: bezier([s * PX, -0.1, 9.1], [s * 0.9, -0.3, 9.6], [s * 0.25, -0.3, 9.0], [s * 0.25, -0.2, 7.0], 30) for s in (-1, 1)}
NSEG = 5
for s, tag in ((-1, "f"), (1, "o")):
    pts = HOT[s]
    for k in range(NSEG):
        P(f"hot_{tag}{k}", tube(pts[k * 6: k * 6 + 7], 0.1, 12, caps=True), GLOW_O)
P("chamber_core", dict(type="lathe", pts=[[0, 6.0], [0.95, 6.1], [1.05, 7.5], [0, 7.75]], seg=48), GLOW_O)
# ---------------------------------------------------------------- regenerative cooling channels (teal) on the nozzle (4 bands) + chamber
def contour_r(z):
    for (r0, z0), (r1, z1) in zip(NOZ, NOZ[1:]):
        if z0 <= z <= z1: return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
    return NOZ[-1][0]
NCH = 30
BANDS = [(3.75, 4.93), (2.5, 3.75), (1.25, 2.5), (0.05, 1.25)]
for i, (za, zb) in enumerate(BANDS):
    lines = []
    for k in range(NCH):
        a = 2 * math.pi * (k + 0.5) / NCH
        pts = [[(contour_r(z) + 0.03) * math.cos(a), (contour_r(z) + 0.03) * math.sin(a), z] for z in [za + (zb - za) * j / 6 for j in range(7)]]
        lines.append(tube(pts, 0.03, 6, caps=False))
    P(f"regen_{i}", merge(*lines), GLOW_T)
P("regen_ch", merge(*[tube([[1.26 * math.cos(2 * math.pi * k / 24), 1.26 * math.sin(2 * math.pi * k / 24), z] for z in (6.0, 6.6, 7.2, 7.8)], 0.03, 6, caps=False) for k in range(24)]), GLOW_T)
P("duct_glow", tube(DUCT, 0.285, 20), GLOW_T)
# ---------------------------------------------------------------- internalised secondary paths (inside the powerhead / manifold)
ins = []
for k in range(7):
    a = 2 * math.pi * k / 7
    ins.append(tube(bezier([0.75 * math.cos(a), 0.75 * math.sin(a), 10.3], [0.9 * math.cos(a + 0.4), 0.9 * math.sin(a + 0.4), 9.6], [1.5 * math.cos(a + 0.8), 1.5 * math.sin(a + 0.8), 8.5], [1.7 * math.cos(a + 1.0), 1.7 * math.sin(a + 1.0), 8.1], 14), 0.075, 8))
P("inside_paths", merge(*ins), GLOW_T)
# ---------------------------------------------------------------- plume (static-fire glow) + Super Heavy cluster (3 / 10 / 20 = 33)
P("plume", dict(type="lathe", pts=[[0.0, 0.0], [2.45, 0.0], [2.3, -2.5], [1.8, -6.5], [0.9, -10.0], [0.0, -11.5]], seg=64), dict(color=[0.50, 0.42, 0.95], emit=[0.45, 0.35, 1.0], rough=0.6))
P("plume_core", dict(type="lathe", pts=[[0.0, 0.0], [1.4, 0.0], [0.9, -0.8], [0.0, -1.3]], seg=48), dict(color=[1.0, 0.86, 0.95], emit=[1.0, 0.8, 0.95], rough=0.6),
  sub=[dict(geo=dict(type="lathe", pts=[[0.0, 0.0], [0.62 - 0.1 * k, -0.6], [0.0, -1.3]], seg=40), pos=[0, 0, -2.3 - 2.3 * k]) for k in range(3)])
R3, R10, R20 = 3.2, 9.8, 17.0
C = (-R3, 0.0)
ENG = [[2.67, 0.0], [2.34, 2.4], [1.88, 4.93], [2.27, 5.3], [1.2, 6.0], [1.2, 9.0], [0.0, 9.2], [0.0, 4.6], [1.78, 4.75], [2.28, 2.4], [2.61, 0.02], [2.67, 0.0]]
cl = []
for n, rr, ph in ((3, R3, 0.0), (10, R10, 0.31), (20, R20, 0.157)):
    for k in range(n):
        a = ph + 2 * math.pi * k / n
        if n == 3 and k == 0: continue          # the hero engine itself
        cl.append(dict(geo=dict(type="lathe", pts=ENG, seg=48), side="double", pos=[round(C[0] + rr * math.cos(a), 3), round(rr * math.sin(a), 3), 0.0], **DARK))
P("cluster", dict(type="cyl", r=0.01, h=0.01), DARK, sub=cl)
P("booster_skirt", dict(type="lathe", pts=[[19.6, 5.0], [19.8, 5.0], [19.8, 80.0], [19.6, 80.0], [19.6, 5.0]], seg=128), dict(color=[0.80, 0.81, 0.83], metal=1.0, rough=0.22), pos=(C[0], 0, 0), side="double",
  sub=[dict(geo=dict(type="cyl", r=19.6, h=0.2, seg=128), pos=[0, 0, 9.4], **dict(color=[0.55, 0.56, 0.58], metal=1.0, rough=0.35))])
# ================================================================= timeline (seconds)
H0 = S["hook"]
# hook: clean engine; legacy plumbing ghosts on ("Older Raptors were wrapped in pipes"), then dissolves ("Where did they go?")
LEG = ["legacy_pipes", "legacy_red", "legacy_boxes"]
A(LEG, alpha=K.akeys((1.55, 0), (2.0, 1), (3.55, 1), (4.35, 0), (S["inside"] + 0.2, 0), (S["inside"] + 0.6, 0.85), (S["inside"] + 2.2, 0.85), (S["inside"] + 3.3, 0)))
A(LEG, scale=K.mkeys((0, [1.25, 1.25, 1]), (1.55, [1.25, 1.25, 1]), (2.1, [1, 1, 1]), (3.55, [1, 1, 1]), (4.35, [1.6, 1.6, 1]),
                     (S["inside"] + 0.2, [1.4, 1.4, 1]), (S["inside"] + 0.7, [1, 1, 1]), (S["inside"] + 1.4, [1, 1, 1]), (S["inside"] + 3.2, [0.45, 0.45, 1])), ease="sine")
# props: propellant feeds light (teal methane / blue oxygen)
PR = S["props"]
A("pump_f", emit=K.akeys((PR + 0.5, 0), (PR + 0.9, 0.9), (PR + 2.6, 0.9), (PR + 3.2, 0)))
A("pump_o", emit=K.akeys((PR + 1.4, 0), (PR + 1.8, 0.9), (PR + 2.6, 0.9), (PR + 3.2, 0)))
# apart: gimbal up, pumps + pods out sideways (duct follows the fuel side), nozzle + skirt drop; back in two steps
AP = S["apart"]; RG = S["regen"]; BK = S["specs"]
FSIDE = ["pump_f", "rotor_f", "pre_f", "pre_glow_f", "fuel_duct", "duct_glow"]
OSIDE = ["pump_o", "rotor_o", "pre_o", "pre_glow_o"]
DX = 2.2
A("gimbal", move=K.mkeys((AP + 0.15, [0, 0, 0]), (AP + 1.0, [0, 0, 2.0]), (BK + 0.1, [0, 0, 2.0]), (BK + 0.9, [0, 0, -0.06]), (BK + 1.05, [0, 0, 0])), ease="sine")
A(FSIDE, move=K.mkeys((AP + 0.9, [0, 0, 0]), (AP + 1.8, [-DX, 0, 0]), (RG + 0.0, [-DX, 0, 0]), (RG + 0.8, [0.05, 0, 0]), (RG + 0.95, [0, 0, 0])), ease="sine")
A(OSIDE, move=K.mkeys((AP + 0.9, [0, 0, 0]), (AP + 1.8, [DX, 0, 0]), (RG + 0.0, [DX, 0, 0]), (RG + 0.8, [-0.05, 0, 0]), (RG + 0.95, [0, 0, 0])), ease="sine")
NZ = ["nozzle", "skirt"] + [f"regen_{i}" for i in range(4)]
A(NZ, move=K.mkeys((AP + 1.8, [0, 0, 0]), (AP + 2.7, [0, 0, -4.2]), (RG + 0.1, [0, 0, -4.2]), (RG + 0.9, [0, 0, 0.05]), (RG + 1.05, [0, 0, 0])), ease="sine")
# preburn (SLOW): pump housings x-ray, turbines spin, each preburner lights (fuel-rich first, then oxygen-rich)
PB = S["preburn"]
A(["pump_f", "pump_o", "pre_f", "pre_o"], alpha=K.akeys((PB + 0.2, 1), (PB + 0.8, 0.28), (S["chamber"] + 3.6, 0.28), (S["chamber"] + 4.1, 1)))
A("pre_glow_f", alpha=K.akeys((PB + 3.2, 0), (PB + 3.6, 1), (S["regen"] + 0.0, 1), (S["regen"] + 0.4, 0)))
A("pre_glow_o", alpha=K.akeys((PB + 4.5, 0), (PB + 4.9, 1), (S["regen"] + 0.0, 1), (S["regen"] + 0.4, 0)))
A(["pre_glow_f", "pre_glow_o"], emit=K.akeys((0, 1.3)))
for tag, t0 in (("f", PB + 3.3), ("o", PB + 4.6)):
    A(f"rotor_{tag}", move=[[0, [0, 0, 0], [0, 0, 0]], [u(t0), [0, 0, 0], [0, 0, 0]], [u(S["regen"] + 0.4), [0, 0, 0], [0, 0, 1440]], [1, [0, 0, 0], [0, 0, 1440]]], ease="linear")
# chamber: hot gas from both sides flows into the main chamber (segments light in order), chamber goes x-ray, combustion glows
CHS = S["chamber"]
for tag in ("f", "o"):
    for k in range(NSEG):
        t = CHS + 0.25 + 0.32 * k
        A(f"hot_{tag}{k}", alpha=K.akeys((t, 0), (t + 0.25, 1), (RG - 0.1, 1), (RG + 0.3, 0)))
A([f"hot_{t}{k}" for t in "fo" for k in range(NSEG)], emit=K.akeys((0, 1.4)))
A(["chamber", "manifold", "powerhead"], alpha=K.akeys((CHS + 0.9, 1), (CHS + 1.5, 0.3), (RG + 0.0, 0.3), (RG + 0.5, 1), (S["inside"] + 0.3, 1), (S["inside"] + 0.8, 0.3), (S["inside"] + 3.6, 0.3), (S["inside"] + 4.2, 1)))
A("chamber_core", alpha=K.akeys((CHS + 1.6, 0), (CHS + 2.0, 1), (RG + 0.0, 1), (RG + 0.5, 0)))
A("chamber_core", emit=K.akeys((CHS + 1.6, 0.5), (CHS + 2.2, 2.0), (CHS + 3.5, 1.3)))
# regen (SLOW): nozzle + skirt x-ray, methane duct lights, channels light band by band from the top down, then the chamber
A(["nozzle", "skirt"], alpha=K.akeys((RG + 1.0, 1), (RG + 1.5, 0.3), (S["inside"] + 0.0, 0.3), (S["inside"] + 0.5, 1)))
A("duct_glow", alpha=K.akeys((RG + 1.1, 0), (RG + 1.4, 1), (S["inside"] + 0.0, 1), (S["inside"] + 0.4, 0)))
for i in range(4):
    t = RG + 1.6 + 0.5 * i
    A(f"regen_{i}", alpha=K.akeys((t, 0), (t + 0.35, 1), (S["inside"] + 0.0, 1), (S["inside"] + 0.4, 0)))
A("regen_ch", alpha=K.akeys((RG + 3.6, 0), (RG + 3.95, 1), (S["inside"] + 0.0, 1), (S["inside"] + 0.4, 0)))
A([f"regen_{i}" for i in range(4)] + ["regen_ch", "duct_glow"], emit=K.akeys((0, 1.3)))
# inside: legacy ghost comes back and sinks into the metal (scaled into the housing), internal paths glow through the housing
IN = S["inside"]
A("inside_paths", alpha=K.akeys((IN + 1.6, 0), (IN + 2.2, 1), (IN + 3.6, 1), (IN + 4.1, 0)))
A("inside_paths", emit=K.akeys((0, 2.0)))
# specs: gimbal seats (above); static-fire plume
A(["plume", "plume_core"], alpha=K.akeys((BK + 1.4, 0), (BK + 1.8, 0.8), (S["back"] + 0.3, 0.8), (S["back"] + 0.9, 0)))
A("plume", emit=K.akeys((0, 1.7)))
A("plume_core", emit=K.akeys((0, 1.6)))
A(["plume", "plume_core"], scale=K.mkeys((BK + 1.4, [0.9, 0.9, 0.3]), (BK + 2.1, [1, 1, 1]), (S["back"] + 0.9, [1, 1, 1.05])), ease="sine")
# back: cluster + booster skirt fade in around the hero engine
BA = S["back"]
A(["cluster", "booster_skirt"], alpha=K.akeys((BA + 0.9, 0), (BA + 1.9, 1)))
# hidden-at-start parts: alpha 0 until their cue (flow / glow / ghost parts)
parts, actions = K.finish()
ROOTROT = [[0, [0, 0, -32]], [u(4.6), [0, 0, 0]], [1, [0, 0, 0]]]
ROOTMOVE = [[0, [0, 0, 0.9]], [u(0.35), [0, 0, -0.06]], [u(0.48), [0, 0, 0]], [1, [0, 0, 0]]]
# ---------------------------------------------------------------- camera (world): [u, pos, target]
HERO0 = [[-7.5, -21.5, 10.5], [0, 0, 6.3]]
HERO1 = [[-6.0, -24.5, 8.0], [0, 0, 6.2]]
TOPV = [[-5.0, -18.0, 12.5], [0, 0, 8.6]]
WIDE = [[-7.0, -29.0, 9.5], [0, 0, 5.4]]
PUMPS = [[-0.8, -21.5, 10.2], [-0.5, 0, 8.4]]
CHAMB = [[-3.0, -19.0, 9.8], [0, 0, 7.9]]
NOZV = [[-6.0, -18.5, 8.5], [0, 0, 5.2]]
INV = [[-5.5, -17.0, 11.5], [0, 0, 8.5]]
SPEC = [[-9.0, -33.0, 8.0], [0, 0, 3.6]]
UNDER = [[-10.0, -60.0, -30.0], [-3.2, 0, 8.0]]
PULL = [[-9.0, -48.0, -4.0], [-2.0, 0, 5.0]]
cam = [[0, *HERO0], [u(S["props"] - 0.2), *HERO1], [u(S["props"] + 0.5), *TOPV], [u(AP - 0.1), *TOPV], [u(AP + 1.0), *WIDE],
       [u(PB + 0.1), *WIDE], [u(PB + 1.0), *PUMPS], [u(CHS + 0.2), *PUMPS], [u(CHS + 1.0), *CHAMB], [u(RG + 0.3), *CHAMB], [u(RG + 1.2), *NOZV],
       [u(IN + 0.2), *NOZV], [u(IN + 0.9), *INV], [u(BK + 0.2), *INV], [u(BK + 1.2), *SPEC], [u(BA + 0.2), *SPEC], [u(BA + 1.1), *PULL], [u(BA + 2.6), *UNDER], [1, *UNDER]]
LENS = [[0, 40], [u(BA + 0.2), 40], [u(BA + 2.6), 34], [1, 34]]
obj = dict(_doc="Raptor-3-like methalox engine (generic, NO logo/text); tools/obj_raptor_engine.py; SpaceX Aug-2024 photo proportions; master T = hs_010 episode seconds",
           master_seconds=T, scene_t=B, bg=CREAM, env=0.85, lens=40, near=0.2, view_offset=0.1, hemi=0.6, shadow_extent=30,
           lights=LIGHTS, contact_shadow=dict(pos=[0, 0, -0.05], size=[9.5, 9.5], opacity=0.3, alpha=[[0, 1], [u(BK + 1.2), 1], [u(BK + 1.6), 0], [1, 0]]),
           timeline=dict(overshoot=1.2, float=0.0, float_cycles=1, pulse=0.0, shake=0.0),
           root=dict(rot=ROOTROT, move=ROOTMOVE), parts=parts, actions=actions,
           camera=dict(keys=cam, ease="sine", lens=LENS), stage=dict(bloom=False, logdepth=True),
           parts_index=dict(nozzle="regeneratively cooled bell, exit 1.3 m", skirt="nozzle-top flange + clamp band", chamber="main combustion chamber (ribbed)",
                            manifold="hot-gas manifold ring", powerhead="injector head + valve blocks", gimbal="gimbal block (thrust takes up here)",
                            pump_f="methane turbopump", pump_o="oxygen turbopump", rotor_f="fuel turbine", rotor_o="oxygen turbine",
                            pre_f="fuel-rich preburner pod", pre_o="oxygen-rich preburner pod", fuel_duct="big J duct (methane to cooling manifold, illustrative)",
                            legacy_pipes="Raptor 1/2-style external plumbing ghost (hook)", 
                            hot="hot-gas path segments", chamber_core="combustion glow", regen="cooling channels", inside_paths="internalised secondary paths",
                            plume="static-fire plume", cluster="32 more engines in the Super Heavy 3/10/20 layout", booster_skirt="booster aft skirt (stainless)"))
p = ROOT / "shotlib/objects/raptor_engine.json"; p.write_text(json.dumps(obj, separators=(",", ":"))); print(p, "T", T, "parts", len(parts), "size", p.stat().st_size)
