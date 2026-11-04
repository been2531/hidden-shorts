"""Writes the reusable assembly object shotlib/objects/key_fob.json (hs_011; reusable for keyless entry / Tesla key card / NFC / relay
theft episodes). Generic modern car smart key (NO brand shape, NO logo/text): rounded-squircle black shell (glossy front, matte back),
4 buttons (lock / unlock / trunk glyphs, red panic), key-ring loop, emergency metal blade in the bottom, PCB with chip, crystal,
tactile domes, UHF loop antenna trace, LF 3-axis-style ferrite coil, CR2032-size coin cell. 1 unit = 5 mm; fob ~ 60 x 38 x 15 mm.
Long axis = Z (vertical), buttons face -Y. Scenery for the mechanism beats: 'code' bit rows (counter + 32-bit hop code, illustrative),
car door panel with handle (LF call rings / UHF answer rings), two relay boxes + relay chain, start button on a dash slab.
Fade-in rule (template quirk): every part keeps material alpha 1; fades only via alpha actions (tools/asm_kit.Kit.finish).
Master timeline = hs_011 episode seconds (tools/hs011_common.py windows)."""
import json, math, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from asm_kit import Kit, tube, merge, CREAM, TEAL, ORANGE, LIGHTS
from hs011_common import windows, KEYS, ROOT
B = windows(); T = round(B[-1], 3); S = dict(zip(KEYS, B))
K = Kit(T); P, A, u = K.P, K.A, K.u
GLOSS = dict(color=[0.025, 0.026, 0.03], metal=0.1, rough=0.18)
MATTE = dict(color=[0.04, 0.042, 0.046], metal=0.0, rough=0.6)
RUBBER = dict(color=[0.07, 0.072, 0.078], rough=0.55)
GLYPH = dict(color=[0.72, 0.73, 0.75], rough=0.4)
CHROME = dict(color=[0.82, 0.83, 0.85], metal=1.0, rough=0.18)
STEEL = dict(color=[0.74, 0.75, 0.77], metal=1.0, rough=0.3)
PCB = dict(color=[0.04, 0.22, 0.14], rough=0.45)
COPPER = dict(color=[0.86, 0.50, 0.26], metal=1.0, rough=0.3)
BLACKCHIP = dict(color=[0.03, 0.03, 0.035], rough=0.35)
FERRITE = dict(color=[0.12, 0.12, 0.13], rough=0.7)
RED = dict(color=[0.75, 0.08, 0.06], rough=0.4)
CARP = dict(color=[0.70, 0.72, 0.76], metal=0.85, rough=0.25)
GLASS = dict(color=[0.06, 0.07, 0.09], metal=0.3, rough=0.08)
LF = [0.62, 0.48, 1.0]
GLOW_T = dict(color=TEAL, emit=TEAL, rough=0.3)
GLOW_L = dict(color=LF, emit=LF, rough=0.3)
GLOW_R = dict(color=[0.95, 0.12, 0.08], emit=[1.0, 0.1, 0.05], rough=0.3)
XZ = (90, 0, 0)          # extrude (XY shape, +Z depth) -> world XZ shape, depth toward -Y
HZ, HW = 6.0, 3.8
def outline(hz=HZ, hw=HW, n=4.0, k=64, inset=0.0):
    pts = []
    for i in range(k):
        t = 2 * math.pi * i / k; c, s = math.cos(t), math.sin(t)
        z = (hz - inset) * math.copysign(abs(s) ** (2 / n), s)
        w = (hw - inset) * (1 - 0.11 * (z / hz))
        pts.append([round(w * math.copysign(abs(c) ** (2 / n), c), 4), round(z, 4)])
    return pts
SH = outline()
# ---------------------------------------------------------------- shell + buttons + ring + blade
P("shell_front", dict(type="extrude", shape=SH, depth=1.15, bevel=0.3), GLOSS, pos=(0, -0.15, 0), rot=XZ)
P("shell_back", dict(type="extrude", shape=SH, depth=1.15, bevel=0.3), MATTE, pos=(0, 1.3, 0), rot=XZ,
  sub=[dict(geo=dict(type="cyl", r=2.25, h=0.1, seg=64), pos=[0, -2.2, -0.42], rot=[0, 0, 0], **dict(color=[0.06, 0.06, 0.07], rough=0.5))])
TRIM = [[q[0], 0.08, q[1]] for q in outline(hw=HW + 0.28, hz=HZ + 0.28, k=72)]
P("trim", tube(TRIM + [TRIM[0]], 0.13, 10, caps=False), CHROME)
BTN = [(2.3, "lock"), (0.55, "unlock"), (-1.2, "trunk")]
def glyph(kind):
    sub = []
    if kind in ("lock", "unlock"):
        sub.append(dict(geo=dict(type="box", size=[0.7, 0.08, 0.5], bevel=0.04), pos=[0, -0.2, -0.1], **GLYPH))
        sub.append(dict(geo=dict(type="torus", r=0.24, tube=0.06), pos=[0.0 if kind == "lock" else 0.22, -0.2, 0.22 if kind == "lock" else 0.32], rot=[90, 0, 0], **GLYPH))
    else:
        sub.append(dict(geo=dict(type="box", size=[0.9, 0.08, 0.12]), pos=[0, -0.2, 0.18], **GLYPH))
        sub.append(dict(geo=dict(type="box", size=[0.9, 0.08, 0.38], bevel=0.04), pos=[0, -0.2, -0.15], **GLYPH))
    return sub
for z, kind in BTN:
    P(f"btn_{kind}", dict(type="box", size=[2.6, 0.38, 1.35], bevel=0.17), RUBBER, pos=(0, -1.72, z), sub=glyph(kind))
P("btn_panic", dict(type="box", size=[1.6, 0.36, 0.9], bevel=0.17), RED, pos=(0, -1.72, -2.85))
P("ring", dict(type="torus", r=0.75, tube=0.22), CHROME, pos=(0, 0.0, HZ + 0.75), rot=(90, 0, 90))
BL = [[-0.5, 0.0], [0.5, 0.0], [0.5, -4.6], [0.25, -5.0], [-0.1, -5.0], [-0.1, -4.6], [-0.35, -4.4], [-0.1, -4.1], [-0.35, -3.8], [-0.1, -3.5], [-0.35, -3.2], [-0.1, -2.9], [-0.5, -2.7]]
P("blade", dict(type="extrude", shape=BL, depth=0.36, bevel=0.03), STEEL, pos=(-1.2, 0.2, -HZ + 4.9), rot=XZ,
  sub=[dict(geo=dict(type="box", size=[1.6, 0.9, 0.5], bevel=0.15), pos=[0, 0.25, 0.25], **MATTE)])
# ---------------------------------------------------------------- PCB + parts (front side y<0, battery on the back y>0)
PCB_SH = outline(inset=0.65, k=48)
P("pcb", dict(type="extrude", shape=PCB_SH, depth=0.12), PCB, pos=(0, 0.06, 0), rot=XZ, sub=[        # subs in the part's local frame: local (x, y=z_world, z=-y_world)
    dict(geo=dict(type="box", size=[1.0, 0.5, 0.16], bevel=0.05), pos=[1.6, 3.2, 0.2], **CHROME),                 # crystal
    *[dict(geo=dict(type="cyl", r=0.42, h=0.22, seg=24), pos=[0, z, 0.12], **CHROME) for z, _ in BTN],           # tactile domes
    dict(geo=dict(type="cyl", r=0.32, h=0.22, seg=24), pos=[0, -2.85, 0.12], **CHROME),
    *[dict(geo=dict(type="box", size=[0.3, 0.16, 0.12]), pos=[-1.9 + 0.45 * k, -4.1, 0.18], **BLACKCHIP) for k in range(5)]])
P("chip", dict(type="box", size=[1.5, 0.28, 1.5], bevel=0.05), dict(BLACKCHIP, emit=TEAL), pos=(-1.55, -0.2, 1.2))
ANT = [[p[0], -0.1, p[1]] for p in outline(inset=0.9, k=40)]
ANT = ANT[-6:] + ANT[:22]           # open loop along the top + sides
P("antenna", tube(ANT, 0.07, 8), dict(COPPER, emit=TEAL))
P("coil", dict(type="cyl", r=0.28, h=2.6, seg=24), FERRITE, pos=(-1.3, -0.45, -1.75), rot=(0, 90, 0),
  sub=[dict(geo=dict(type="helix", r=0.34, wire=0.06, h=2.0, turns=18), pos=[0, 0, 0.3], **dict(COPPER, emit=LF))])
P("battery", dict(type="cyl", r=2.0, h=0.64, seg=64), dict(STEEL, emit=TEAL), pos=(0, 0.2, -2.2), rot=(-90, 0, 0),
  sub=[dict(geo=dict(type="cyl", r=1.75, h=0.02, seg=64), pos=[0, 0, 0.64], **CHROME)])
P("clip", dict(type="box", size=[3.4, 0.12, 0.5]), STEEL, pos=(0, 0.95, -2.2))
# ---------------------------------------------------------------- code rows (illustrative): 4-bit counter + 16 of the 32 hop bits
CNT_Y, CODE_Z = -1.0, 10.2
def cubes(xs, z, mat, sz=0.9):
    return dict(type="box", size=[sz, sz, sz], bevel=0.08), [dict(geo=dict(type="box", size=[sz, sz, sz], bevel=0.08), pos=[x, 0, 0], **mat) for x in xs]
def row(name, xs, z, mat, y=CNT_Y):
    g, sub = cubes(xs, z, mat); P(name, dict(type="box", size=[0.01, 0.01, 0.01]), mat, pos=(0, y, z), sub=sub)
CX = [-1.65 + 1.1 * k for k in range(4)]
HX = [-6.05 + 1.1 * k for k in range(12)]
row("cnt_base", CX, CODE_Z + 2.2, dict(color=[0.80, 0.78, 0.74], rough=0.6))
row("cnt_a", [CX[1], CX[2]], CODE_Z + 2.2, GLOW_T)                      # 0110
row("cnt_b", [CX[1], CX[2], CX[3]], CODE_Z + 2.2, GLOW_T)               # 0111
row("hop_base", HX, CODE_Z, dict(color=[0.80, 0.78, 0.74], rough=0.6))
PAT_A = [0, 2, 3, 6, 9, 10]; PAT_B = [1, 4, 5, 7, 8, 11]; PAT_C = [0, 1, 3, 5, 6, 10]
row("hop_a", [HX[i] for i in PAT_A], CODE_Z, GLOW_T)
row("hop_b", [HX[i] for i in PAT_B], CODE_Z, GLOW_T)
row("hop_c", [HX[i] for i in PAT_C], CODE_Z, GLOW_T)
row("hop_old", [HX[i] for i in PAT_A], CODE_Z - 1.6, GLOW_R)
P("reject", dict(type="box", size=[2.2, 0.3, 0.42], bevel=0.1), GLOW_R, pos=(HX[-1] + 2.2, CNT_Y - 0.4, CODE_Z - 1.6), rot=(0, 45, 0),
  sub=[dict(geo=dict(type="box", size=[0.42, 0.3, 2.2], bevel=0.1), pos=[0, 0, 0])])
P("arrow_up", dict(type="cyl", r=0.1, h=1.2, seg=12), GLOW_T, pos=(0.6, CNT_Y, CODE_Z + 0.6))      # counter -> chip -> code link
# ---------------------------------------------------------------- car door (LF call, UHF answer) + relays + start button
DX0 = 2.0; DY = 7.5
DOOR_SH = [[0, -7.5], [14.5, -7.5], [15.2, -6.5], [15.2, 6.2], [0, 6.2], [-0.4, 2.0], [-0.2, -6.5]]
WIN_SH = [[0.6, 6.6], [14.6, 6.6], [14.6, 11.4], [6.5, 11.4], [0.6, 7.6]]
P("door", dict(type="extrude", shape=DOOR_SH, depth=0.7, bevel=0.35), CARP, pos=(DX0, DY + 0.6, -1.0), rot=XZ, sub=[         # local (x, y=z_world, z=-y_world)
    dict(geo=dict(type="extrude", shape=WIN_SH, depth=0.45, bevel=0.2), pos=[0, 0, 0.1], **GLASS),
    dict(geo=dict(type="box", size=[15.0, 0.16, 0.9]), pos=[7.5, 6.35, -0.05], **CHROME),
    dict(geo=dict(type="box", size=[2.2, 1.3, 1.4], bevel=0.45), pos=[0.6, 7.6, -1.0], **CARP),                        # side mirror
    dict(geo=dict(type="cyl", r=4.2, h=1.6, seg=64), pos=[18.5, -9.0, -0.6], **dict(color=[0.05, 0.05, 0.055], rough=0.7)),   # tyre
    dict(geo=dict(type="cyl", r=2.7, h=1.7, seg=10), pos=[18.5, -9.0, -0.65], **dict(color=[0.55, 0.56, 0.58], metal=1.0, rough=0.3)),
    dict(geo=dict(type="box", size=[0.12, 13.5, 0.9]), pos=[-0.5, -0.6, -0.05], **dict(color=[0.35, 0.36, 0.38], rough=0.5))])
P("handle", dict(type="box", size=[3.6, 0.5, 0.8], bevel=0.3), CHROME, pos=(DX0 + 4.6, DY - 0.6, 3.2))
def rings(name, mat, pos, r0, rot=XZ):
    P(name, dict(type="torus", r=r0, tube=0.09), mat, pos=pos, rot=rot)
for k in range(3):
    rings(f"lf_{k}", GLOW_L, (DX0 + 4.6, DY - 1.0, 3.2), 1.0)
    rings(f"uhf_{k}", GLOW_T, (0, -0.2, 2.0), 1.0)
P("relay_car", dict(type="box", size=[2.2, 1.4, 3.2], bevel=0.3), dict(color=[0.12, 0.12, 0.13], rough=0.5), pos=(DX0 + 3.0, DY - 2.5, -5.5),
  sub=[dict(geo=dict(type="cyl", r=0.09, h=2.6, seg=12), pos=[0.6, 0, 1.6], **STEEL), dict(geo=dict(type="box", size=[0.5, 0.1, 0.3]), pos=[0, -0.72, 0.8], **GLOW_R)])
P("relay_key", dict(type="box", size=[2.2, 1.4, 3.2], bevel=0.3), dict(color=[0.12, 0.12, 0.13], rough=0.5), pos=(-11.0, 0.0, -5.5),
  sub=[dict(geo=dict(type="cyl", r=0.09, h=2.6, seg=12), pos=[0.6, 0, 1.6], **STEEL), dict(geo=dict(type="box", size=[0.5, 0.1, 0.3]), pos=[0, -0.72, 0.8], **GLOW_R)])
NCH = 14
for k in range(NCH):
    x = DX0 + 3.0 - (DX0 + 3.0 + 11.0) * (k + 0.5) / NCH
    P(f"chain_{k}", dict(type="sphere", r=0.42), GLOW_L, pos=(x, (DY - 2.5) * (x + 11.0) / (DX0 + 14.0), -3.0))
P("dash", dict(type="box", size=[11.0, 7.0, 1.4], bevel=0.5), dict(color=[0.10, 0.10, 0.11], rough=0.55), pos=(0, 0.5, -14.2),
  sub=[dict(geo=dict(type="cyl", r=1.9, h=0.25, seg=64), pos=[0, -0.5, 0.7], **CHROME),
       dict(geo=dict(type="cyl", r=1.6, h=0.5, seg=64), pos=[0, -0.5, 0.7], **dict(color=[0.06, 0.06, 0.07], rough=0.3))])
P("start_ring", dict(type="torus", r=1.75, tube=0.1), GLOW_T, pos=(0, 0.0, -13.25), rot=(0, 0, 0))
# ================================================================= timeline
FOB = ["shell_front", "shell_back", "trim", "btn_lock", "btn_unlock", "btn_trunk", "btn_panic", "ring", "blade", "pcb", "chip", "antenna", "coil", "battery", "clip"] + [f"uhf_{k}" for k in range(3)]
H, SL, BD, CN, NC, PK, RL, DD, BK = (S[k] for k in KEYS)
# hook: a press on unlock (button dips), a teal answer ring
A("btn_unlock", move=K.mkeys((1.0, [0, 0, 0]), (1.15, [0, 0.18, 0]), (1.4, [0, 0, 0]), (CN + 2.0, [0, 0, 0]), (CN + 2.15, [0, 0.18, 0]), (CN + 2.4, [0, 0, 0])), ease="sine")
PULSES = {}
def ring_pulse(name, t, grow=6.0, dur=1.1, a=1.0): PULSES.setdefault(name, []).append((t, grow, dur, a))
def flush_pulses():
    for name, ps in PULSES.items():
        ps.sort(); al, sc = [], []
        for t, grow, dur, a in ps:
            al += [(t - 0.02, 0), (t + 0.08, a), (t + dur, 0)]; sc += [(t, [0.3, 0.3, 0.3]), (t + dur, [grow, grow, grow])]
        A(name, alpha=K.akeys(*al)); A(name, scale=K.mkeys(*sc), ease="linear")
# shell beat: back shell + battery drop back, blade slides out
A(["shell_back", "trim"], move=K.mkeys((SL + 0.1, [0, 0, 0]), (SL + 0.9, [0, 5.2, 0]), (DD - 0.6, [0, 5.2, 0]), (DD + 0.3, [0, 0, 0])), ease="sine")
A(["battery", "clip"], move=K.mkeys((SL + 0.3, [0, 0, 0]), (SL + 1.1, [0, 3.0, 0]), (DD - 0.6, [0, 3.0, 0]), (DD + 0.3, [0, 0, 0])), ease="sine")
A("blade", move=K.mkeys((SL + 1.2, [0, 0, 0]), (SL + 2.0, [0, 0, -5.6]), (BK + 0.6, [0, 0, -5.6]), (BK + 1.4, [0, 0, 0])), ease="sine")
A("battery", emit=K.akeys((SL + 0.6, 0), (SL + 1.0, 0.8), (SL + 2.0, 0)))
# board beat: front shell + buttons lift toward the camera side; chip / antenna light
FRONT = ["shell_front", "btn_lock", "btn_unlock", "btn_trunk", "btn_panic"]
A(FRONT, move=K.mkeys((BD + 0.05, [0, 0, 0]), (BD + 0.85, [0, -5.0, 0]), (PK - 0.1, [0, -5.0, 0]), (PK + 0.7, [0, 0, 0])), ease="sine")
A("chip", emit=K.akeys((BD + 1.3, 0), (BD + 1.6, 1.2), (BD + 2.2, 0.15), (CN + 2.3, 0.15), (CN + 2.7, 1.3), (NC + 2.6, 1.3), (NC + 3.2, 0)))
A("antenna", emit=K.akeys((BD + 2.0, 0), (BD + 2.3, 1.3), (BD + 2.9, 0), (CN + 4.4, 0), (CN + 4.7, 1.3), (NC + 1.0, 0)))
# counter (SLOW): rows appear, button press -> counter 0110 -> 0111, scrambled into a hop code
A(["cnt_base", "hop_base"], alpha=K.akeys((CN + 0.6, 0), (CN + 1.1, 1), (NC + 3.4, 1), (NC + 3.9, 0)))
A("cnt_a", alpha=K.akeys((CN + 0.9, 0), (CN + 1.2, 1), (CN + 2.25, 1), (CN + 2.35, 0)))
A("cnt_b", alpha=K.akeys((CN + 2.3, 0), (CN + 2.45, 1), (NC + 3.4, 1), (NC + 3.9, 0)))
A("arrow_up", alpha=K.akeys((CN + 3.2, 0), (CN + 3.5, 1), (CN + 4.6, 1), (CN + 4.9, 0)))
A("arrow_up", emit=K.akeys((0, 1.3)))
A("hop_a", alpha=K.akeys((CN + 4.2, 0), (CN + 4.45, 1), (NC + 0.5, 1), (NC + 0.6, 0)))
A("hop_b", alpha=K.akeys((NC + 0.55, 0), (NC + 0.7, 1), (NC + 1.25, 1), (NC + 1.35, 0)))
A("hop_c", alpha=K.akeys((NC + 1.3, 0), (NC + 1.45, 1), (NC + 3.4, 1), (NC + 3.9, 0)))
A(["hop_a", "hop_b", "hop_c", "cnt_a", "cnt_b"], emit=K.akeys((0, 1.3)))
A("hop_old", alpha=K.akeys((NC + 2.0, 0), (NC + 2.3, 1), (NC + 3.4, 1), (NC + 3.9, 0)))
A("hop_old", move=K.mkeys((NC + 2.0, [-3, 0, 0]), (NC + 2.6, [0, 0, 0])), ease="sine")
A("reject", alpha=K.akeys((NC + 2.75, 0), (NC + 2.9, 1), (NC + 3.4, 1), (NC + 3.9, 0)))
A(["hop_old", "reject"], emit=K.akeys((0, 1.2)))
ring_pulse("uhf_0", 0.75 + 0.45, 7.0)
ring_pulse("uhf_1", CN + 4.6, 7.0)
ring_pulse("uhf_2", NC + 0.6, 7.0)
# pocket (SLOW): fob closes (front back on above; back shell stays off so the coil reads), door slides in, LF call rings, coil glows, key answers
A(["door", "handle"], alpha=K.akeys((PK + 0.3, 0), (PK + 1.0, 1), (DD + 0.0, 1), (DD + 0.6, 0)))
A(["door", "handle"], move=K.mkeys((PK + 0.3, [12, 0, 0]), (PK + 1.2, [0, 0, 0])), ease="sine")
for k, t in enumerate((PK + 2.0, PK + 2.5, PK + 3.0)):
    A(f"lf_{k}", alpha=K.akeys((t - 0.02, 0), (t + 0.08, 1), (t + 1.3, 0), (RL + 0.9 + 0.4 * k - 0.02, 0), (RL + 0.9 + 0.4 * k + 0.08, 1), (RL + 0.9 + 0.4 * k + 1.3, 0)))
    A(f"lf_{k}", scale=K.mkeys((t, [0.3, 0.3, 0.3]), (t + 1.3, [9.0, 9.0, 9.0]), (RL + 0.9 + 0.4 * k, [0.3, 0.3, 0.3]), (RL + 0.9 + 0.4 * k + 1.3, [2.5, 2.5, 2.5])), ease="linear")
A([f"lf_{k}" for k in range(3)], emit=K.akeys((0, 1.4)))
A("coil", emit=K.akeys((PK + 3.0, 0), (PK + 3.3, 1.5), (PK + 4.6, 0.3), (RL + 2.6, 0.3), (RL + 2.9, 1.5), (RL + 3.6, 0.3), (DD + 1.8, 0.3), (DD + 2.2, 1.6), (BK + 0.3, 1.6), (BK + 0.8, 0)))
# key answer: teal rings from the fob toward the door (scaled, slow)
ring_pulse("uhf_0", PK + 4.4, 9.0, 1.6)
A("handle", move=K.mkeys((PK + 5.4, [0, 0, 0]), (PK + 5.7, [0, -0.6, 0]), (RL + 0.1, [0, -0.6, 0]), (RL + 0.4, [0, 0, 0]), (RL + 3.0, [0, 0, 0]), (RL + 3.3, [0, -0.6, 0])), ease="sine")
# relay: fob slides far left (to 'the house'), relay boxes + chain light, rings jump; answer rides back
A(FOB, move=K.mkeys((RL + 0.1, [0, 0, 0]), (RL + 0.9, [-16.0, 0, 0]), (DD + 0.1, [-16.0, 0, 0]), (DD + 0.9, [0, 0, -9.0]), (DD + 1.7, [0, 0, -8.15]), (BK + 0.3, [0, 0, -8.15]), (BK + 1.3, [0, 0, 0])), ease="sine")
A(["relay_car", "relay_key"], alpha=K.akeys((RL + 0.5, 0), (RL + 0.9, 1), (DD + 0.0, 1), (DD + 0.4, 0)))
for k in range(NCH):
    t = RL + 1.3 + 0.08 * k
    A(f"chain_{k}", alpha=K.akeys((t, 0), (t + 0.1, 1), (t + 0.5, 1), (t + 0.8, 0.35), (DD + 0.0, 0.35), (DD + 0.3, 0)))
A([f"chain_{k}" for k in range(NCH)], emit=K.akeys((0, 1.4)))
A(["relay_car", "relay_key"], emit=K.akeys((RL + 1.0, 0), (RL + 1.3, 1.2), (DD, 1.2), (DD + 0.3, 0)))
# dead battery: battery dims to a ghost, fob drops to the start button; coil + chip powered by the car; start ring lights
A("battery", alpha=K.akeys((DD + 0.6, 1), (DD + 1.0, 0.25), (BK + 0.6, 0.25), (BK + 1.0, 1)))
A(["shell_front", "shell_back", "trim"], alpha=K.akeys((PK + 0.6, 1), (PK + 1.2, 0.3), (BK + 0.6, 0.3), (BK + 1.2, 1)))
A(["dash", "start_ring"], alpha=K.akeys((DD + 0.3, 0), (DD + 0.9, 1), (BK + 0.5, 1), (BK + 1.1, 0)))
A("start_ring", emit=K.akeys((DD + 2.4, 0.0), (DD + 2.8, 1.8)))
flush_pulses()
parts, actions = K.finish()
# chip emit for the dead-battery beat merged into its first emit action
for a in actions:
    if a["parts"] == ["chip"] and "emit" in a:
        a["emit"] = K.akeys((BD + 1.3, 0), (BD + 1.6, 1.2), (BD + 2.2, 0.15), (CN + 2.3, 0.15), (CN + 2.7, 1.3), (NC + 2.6, 1.3), (NC + 3.2, 0), (DD + 2.0, 0), (DD + 2.4, 1.4), (BK + 0.5, 1.4), (BK + 1.0, 0)); break
ROOTROT = [[0, [0, 0, -18]], [u(3.6), [0, 0, 0]], [1, [0, 0, 0]]]
ROOTMOVE = [[0, [0, 0, 0.7]], [u(0.3), [0, 0, -0.05]], [u(0.42), [0, 0, 0]], [1, [0, 0, 0]]]
# ---------------------------------------------------------------- camera
HERO0 = [[-9.0, -24.0, 6.0], [0, 0, 0.6]]
HERO1 = [[-7.0, -27.0, 3.0], [0, 0, 0.2]]
SIDE = [[-24.0, -16.0, 5.0], [0, 1.0, -1.2]]
BOARD = [[-17.0, -19.0, 4.5], [0, -1.0, 0.4]]
CODE = [[-15.0, -27.0, 9.5], [-0.5, -1.5, 5.6]]
DOOR = [[-3.0, -34.0, 5.0], [4.0, 3.0, 1.0]]
RELAY = [[-9.0, -50.0, 6.0], [-6.5, 2.0, -0.5]]
DASH = [[-6.0, -24.0, -1.5], [0, 0, -9.5]]
BACK = [[-8.0, -27.0, 3.0], [0, 0, 0.0]]
cam = [[0, *HERO0], [u(SL - 0.2), *HERO1], [u(SL + 0.6), *SIDE], [u(BD + 0.1), *SIDE], [u(BD + 0.9), *BOARD], [u(CN + 0.2), *BOARD], [u(CN + 1.1), *CODE],
       [u(PK + 0.1), *CODE], [u(PK + 1.3), *DOOR], [u(RL + 0.1), *DOOR], [u(RL + 1.0), *RELAY], [u(DD + 0.1), *RELAY], [u(DD + 1.2), *DASH], [u(BK + 0.2), *DASH], [u(BK + 1.4), *BACK], [1, *BACK]]
obj = dict(_doc="generic car smart key / key fob (NO brand shape/logo/text); tools/obj_key_fob.py; 1 unit = 5 mm; master T = hs_011 episode seconds",
           master_seconds=T, scene_t=B, bg=CREAM, env=0.9, lens=40, near=0.2, view_offset=0.1, hemi=0.6, shadow_extent=40,
           lights=LIGHTS, contact_shadow=dict(pos=[0, 2, -8.5], size=[12, 12], opacity=0.22, alpha=[[0, 1], [u(RL), 1], [u(RL + 0.4), 0], [1, 0]]),
           timeline=dict(overshoot=1.2, float=0.0, float_cycles=1, pulse=0.0, shake=0.0),
           root=dict(rot=ROOTROT, move=ROOTMOVE), parts=parts, actions=actions,
           camera=dict(keys=cam, ease="sine", lens=[[0, 40], [1, 40]]), stage=dict(bloom=False, logdepth=True),
           parts_index=dict(shell_front="glossy front shell", shell_back="matte back shell", btn_lock="lock button (glyph)", btn_unlock="unlock button (glyph)",
                            btn_trunk="trunk button (glyph)", btn_panic="red panic button", ring="key-ring loop", blade="emergency mechanical key blade",
                            pcb="circuit board + crystal + tactile domes", chip="encoder / transponder chip", antenna="UHF loop antenna trace", coil="LF ferrite coil",
                            battery="CR2032-size coin cell", code_rows="counter + hop-code bits (illustrative)", door="car door + handle (LF antenna)",
                            relays="relay attack boxes + chain", dash="start button on a dash slab"))
p = ROOT / "shotlib/objects/key_fob.json"; p.write_text(json.dumps(obj, separators=(",", ":"))); print(p, "T", T, "parts", len(parts), "size", p.stat().st_size)
