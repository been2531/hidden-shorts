"""Writes the reusable assembly object shotlib/objects/ai_rack.json (hs_015 AI data center rack; GB200 NVL72-class, reusable for any
liquid-cooled GPU rack). Own procedural geometry, NO logo / text: black 19-inch rack frame + side panels, top-to-bottom 2 TOR switches,
4 power shelves, 10 compute trays, 9 NVLink-style switch trays (middle), 8 compute trays, 4 power shelves. One 'hero' compute tray opens:
board, 2 CPUs + 4 GPUs, copper cold plates, teal inlet / orange outlet tubes, rear quick connects. Rear: copper cable spine (72 drawn
strands standing in for 5,000+), inlet (teal) / outlet (orange) manifolds, floor pipes to a generic coolant unit (CDU) box.
1 unit = 10 cm (rack ~ 0.6 x 1.07 x 2.0 m). Front = -y (camera side), rear = +y. Fade-in rule: every material alpha 1; fades only via
alpha actions (asm_kit.Kit.finish). Master timeline = hs_015 episode seconds (tools/hs015_common.py windows)."""
import json, math, sys, pathlib, random
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from asm_kit import Kit, tube, merge, bezier, CREAM, TEAL, ORANGE, LIGHTS
from hs015_common import windows, KEYS, ROOT
B = windows(); T = round(B[-1], 3); S = dict(zip(KEYS, B))
K = Kit(T); P, A, u = K.P, K.A, K.u
AL = {}
def AK(names, *pairs):
    for n in (names if isinstance(names, list) else [names]): AL.setdefault(n, []).extend(pairs)
FRAME = dict(color=[0.09, 0.095, 0.11], metal=0.5, rough=0.45, env_k=0.3)
PANEL = dict(color=[0.08, 0.085, 0.095], metal=0.3, rough=0.55, side="double", env_k=0.3)
CTRAY = dict(color=[0.07, 0.075, 0.085], metal=0.35, rough=0.5, emit=TEAL, env_k=0.3)
STRAY = dict(color=[0.12, 0.13, 0.15], metal=0.4, rough=0.45, emit=TEAL, env_k=0.3)
PSU = dict(color=[0.55, 0.57, 0.60], metal=0.7, rough=0.35)
BEZ = dict(color=[0.09, 0.095, 0.105], metal=0.5, rough=0.4, env_k=0.3)
LED = dict(color=[0.2, 0.9, 0.5], emit=[0.2, 1.0, 0.5], emitStrength=1.2)
PCB = dict(color=[0.05, 0.22, 0.15], rough=0.5)
PKG = dict(color=[0.10, 0.11, 0.12], metal=0.3, rough=0.35, emit=TEAL)
DIE = dict(color=[0.55, 0.57, 0.62], metal=0.9, rough=0.2)
COPPER = dict(color=[0.85, 0.50, 0.30], metal=0.95, rough=0.25, emit=ORANGE)
TIN = dict(color=[0.25, 0.62, 0.70], metal=0.2, rough=0.35, emit=TEAL)
TOUT = dict(color=[0.95, 0.50, 0.18], metal=0.2, rough=0.35, emit=ORANGE)
CABLE = dict(color=[0.80, 0.47, 0.26], metal=0.8, rough=0.3, emit=[1.0, 0.55, 0.25])
STEEL = dict(color=[0.70, 0.72, 0.75], metal=0.9, rough=0.3)
U, Z0, XW, YF, YR = 0.4445, 1.0, 2.6, -4.9, 3.9
def zc(s): return Z0 + s * U + 0.2
CLO, SW, CHI = list(range(5, 13)), list(range(13, 22)), list(range(22, 32))
PSS, TORS = [0, 1, 2, 3, 33, 34, 35, 36], [38, 39]
HS = 27                                       # hero compute tray slot
YC, DEP = (YF + YR) / 2, YR - YF
# ---------------------------------------------------------------- rack
P("frame", dict(type="box", size=[6.1, 10.7, 0.8], bevel=0.05), FRAME, pos=(0, 0.3, 0.4),
  sub=[dict(geo=dict(type="box", size=[0.22, 0.22, 19.0]), pos=[x, y, 9.9], **FRAME) for x in (-2.93, 2.93) for y in (-5.2, 5.0)])
P("side_l", dict(type="box", size=[0.06, 10.5, 19.0]), PANEL, pos=(-3.05, 0.3, 10.3))
P("side_r", dict(type="box", size=[0.06, 10.5, 19.0]), PANEL, pos=(3.05, 0.3, 10.3))
P("top", dict(type="box", size=[6.2, 10.7, 0.16], bevel=0.04), FRAME, pos=(0, 0.3, 19.88))
def tray(nm, s, mat, led=True):
    sub = [dict(geo=dict(type="box", size=[5.2, 0.05, 0.38]), pos=[0, -DEP / 2 - 0.02, 0], **BEZ)]
    if led: sub.append(dict(geo=dict(type="box", size=[0.14, 0.03, 0.09]), pos=[2.1, -DEP / 2 - 0.06, 0.06], **LED))
    P(nm, dict(type="box", size=[5.2, DEP, 0.40], bevel=0.03), mat, pos=(0, YC, zc(s)), sub=sub)
CT, ST = [], []
for s in CLO + CHI:
    if s == HS: continue
    nm = f"ct{s}"; CT.append(nm); tray(nm, s, CTRAY)
for s in SW:
    nm = f"sw{s}"; ST.append(nm); tray(nm, s, STRAY)
for s in PSS: tray(f"ps{s}", s, PSU, led=False)
for s in TORS: tray(f"tor{s}", s, dict(FRAME, color=[0.2, 0.21, 0.23]))
# ---------------------------------------------------------------- hero tray (slot HS)
Z = zc(HS)
P("htray", dict(type="box", size=[5.2, DEP, 0.05]), CTRAY, pos=(0, YC, Z - 0.175),
  sub=[dict(geo=dict(type="box", size=[0.05, DEP, 0.36]), pos=[x, 0, 0.18], **CTRAY) for x in (-2.575, 2.575)] +
      [dict(geo=dict(type="box", size=[5.2, 0.05, 0.38]), pos=[0, -DEP / 2 - 0.02, 0.17], **BEZ),
       dict(geo=dict(type="box", size=[0.14, 0.03, 0.09]), pos=[2.1, -DEP / 2 - 0.06, 0.23], **LED),
       dict(geo=dict(type="box", size=[5.2, 0.05, 0.36]), pos=[0, DEP / 2, 0.18], **CTRAY)])
P("hlid", dict(type="box", size=[5.2, DEP, 0.04]), CTRAY, pos=(0, YC, Z + 0.19))
P("board", dict(type="box", size=[4.9, 6.6, 0.03]), PCB, pos=(0, -0.6, Z - 0.135))
CHIPS, PLATES = [], []
for side, x in (("l", -1.3), ("r", 1.3)):
    for k, (y, sz, kind) in enumerate(((-2.7, 0.9, "cpu"), (-0.8, 1.3, "gpu"), (1.2, 1.3, "gpu"))):
        nm = f"{kind}_{side}{k}"; CHIPS.append(nm)
        P(nm, dict(type="box", size=[sz, sz, 0.08], bevel=0.02), PKG, pos=(x, y, Z - 0.08),
          sub=[dict(geo=dict(type="box", size=[sz * 0.6, sz * 0.6, 0.04]), pos=[0, 0, 0.06], **DIE)])
        pn = f"plate_{side}{k}"; PLATES.append(pn)
        P(pn, dict(type="box", size=[sz + 0.06, sz + 0.06, 0.13], bevel=0.03), COPPER, pos=(x, y, Z + 0.05))
TUBES_IN, TUBES_OUT, QCS = [], [], []
for side, x in (("l", -1.3), ("r", 1.3)):
    tin = [[x + 0.35, YR - 0.1, Z + 0.13], [x + 0.35, 1.2, Z + 0.15], [x + 0.35, -2.7, Z + 0.15]]
    tout = [[x - 0.35, -2.7, Z + 0.15], [x - 0.35, 1.2, Z + 0.15], [x - 0.35, YR - 0.1, Z + 0.13]]
    P(f"tin_{side}", tube(tin, 0.07, 10), TIN); TUBES_IN.append(f"tin_{side}")
    P(f"tout_{side}", tube(tout, 0.07, 10), TOUT); TUBES_OUT.append(f"tout_{side}")
    for dx in (0.35, -0.35):
        nm = f"qc_{side}{'i' if dx > 0 else 'o'}"; QCS.append(nm)
        P(nm, dict(type="cyl", r=0.11, h=0.3, seg=20), STEEL, pos=(x + dx, YR + 0.25, Z + 0.13), rot=(90, 0, 0))
HT = ["htray", "hlid", "board"] + CHIPS + PLATES + TUBES_IN + TUBES_OUT + QCS
# ---------------------------------------------------------------- rear: copper spine, manifolds, floor pipes, CDU
rnd = random.Random(7); strands = []
for j, s in enumerate(CLO + CHI):
    zsw = zc(SW[j % 9])
    for x in (-1.8, -0.6, 0.6, 1.8):
        xx = x + rnd.uniform(-0.25, 0.25); yy = rnd.uniform(4.5, 5.0)
        strands.append(tube(bezier([xx, YR + 0.05, zc(s)], [xx, yy, zc(s)], [xx, yy, zsw], [xx, YR + 0.05, zsw], n=14), 0.05, 6, caps=False))
P("cables", merge(*strands), CABLE)
MY = 5.3
P("man_in", tube([[-2.45, MY, 18.6], [-2.45, MY, 0.9], [-2.45, MY, 0.35], [-2.45, MY + 0.6, 0.3], [9.0, MY + 0.6, 0.3]], 0.17, 16), TIN)
P("man_out", tube([[2.45, MY, 18.6], [2.45, MY, 0.9], [2.45, MY, 0.55], [2.45, MY + 1.3, 0.5], [9.0, MY + 1.3, 0.5]], 0.17, 16), TOUT)
P("cdu", dict(type="box", size=[2.6, 2.6, 3.0], bevel=0.12), dict(STEEL, color=[0.62, 0.65, 0.68]), pos=(10.3, MY + 0.9, 1.5),
  sub=[dict(geo=dict(type="box", size=[0.04, 2.0, 2.2]), pos=[-1.32, -0.0 + 0, 0.1 + 0.0], **FRAME)] +
      [dict(geo=dict(type="box", size=[2.0, 0.04, 0.06]), pos=[0, -1.32, -1.0 + 0.25 * i], **FRAME) for i in range(9)])
# ---------------------------------------------------------------- timeline
TR, GP, SP, CU, CO, LO, WT, BK = (S[k] for k in KEYS[1:])
OUT = [0, -6.8, 0]
A(HT, move=K.mkeys((TR + 0.9, [0, 0, 0]), (TR + 2.2, OUT), (SP + 0.2, OUT), (SP + 1.4, [0, 0, 0]), (CO + 0.1, [0, 0, 0]), (CO + 1.3, OUT), (LO + 0.1, OUT), (LO + 1.2, [0, 0, 0])))
A("hlid", move=K.mkeys((TR + 2.2, [0, 0, 0]), (TR + 2.9, [0, 0, 2.2]), (SP - 0.2, [0, 0, 2.2]), (SP + 0.2, [0, 0, 0]), (CO + 1.3, [0, 0, 0]), (CO + 1.9, [0, 0, 2.2]), (LO - 0.1, [0, 0, 2.2]), (LO + 0.2, [0, 0, 0])))
AK("hlid", (0, 1), (TR + 2.4, 1), (TR + 2.9, 0), (SP - 0.2, 0), (SP + 0.1, 1), (CO + 1.4, 1), (CO + 1.9, 0), (LO - 0.1, 0), (LO + 0.2, 1))
# a few neighbour trays nudge out and back when the trays slide
for k, s in enumerate([22, 24, 29, 31, 6, 9]):
    A(f"ct{s}", move=K.mkeys((TR + 0.1 + 0.12 * k, [0, 0, 0]), (TR + 0.7 + 0.12 * k, [0, -1.4, 0]), (TR + 1.6 + 0.12 * k, [0, -1.4, 0]), (TR + 2.2 + 0.12 * k, [0, 0, 0])))
# chips glow (GPUs then CPUs); all compute trays glow for '72 GPUs'
GPUS = [c for c in CHIPS if c.startswith("gpu")]; CPUS = [c for c in CHIPS if c.startswith("cpu")]
A(GPUS, emit=K.akeys((TR + 2.9, 0), (TR + 3.3, 1.0), (GP + 2.6, 1.0), (GP + 3.0, 0)))
A(CPUS, emit=K.akeys((TR + 3.6, 0), (TR + 4.0, 0.8), (GP + 0.4, 0.8), (GP + 0.8, 0)))
for k, nm in enumerate(sorted(CT, key=lambda n: int(n[2:]))):
    a = GP + 0.3 + 0.07 * k
    A(nm, emit=K.akeys((a, 0), (a + 0.3, 0.55), (GP + 3.4, 0.55), (GP + 3.8, 0)))
A("htray", emit=K.akeys((GP + 0.3, 0), (GP + 0.6, 0.55), (GP + 3.4, 0.55), (GP + 3.8, 0)))
# side panels + top ghost for the rear / side views
AK(["side_l", "side_r", "top"], (0, 1), (SP + 1.2, 1), (SP + 1.9, 0.12), (LO + 2.2, 0.12), (WT + 0.2, 1))
# switch trays glow; cables appear with a copper glow
for k, nm in enumerate(ST):
    A(nm, emit=K.akeys((SP + 1.6 + 0.08 * k, 0), (SP + 1.9 + 0.08 * k, 0.9), (CU + 0.2, 0.9), (CU + 0.6, 0)))
AK("cables", (0, 1))
A("cables", emit=K.akeys((SP + 4.4, 0), (SP + 4.9, 0.6), (CU + 0.4, 0.6), (CU + 0.9, 1.2), (CU + 3.0, 1.2), (CU + 3.5, 0)))
# cold plates drop onto the chips; tubes fade in; coolant: inlet teal glow, plates heat orange, outlet orange glow
AK(PLATES, (0, 0), (CO + 1.7, 0), (CO + 2.0, 1), (BK + 1.0, 1))
A(PLATES, move=K.mkeys((CO + 1.7, [0, 0, 1.6]), (CO + 2.6, [0, 0, 0])))
AK(TUBES_IN + TUBES_OUT + QCS, (0, 0), (CO + 2.6, 0), (CO + 3.0, 1), (BK + 1.0, 1))
A(TUBES_IN, emit=K.akeys((CO + 4.2, 0), (CO + 4.6, 1.2), (CO + 7.6, 1.2), (CO + 8.0, 0)))
A(PLATES, emit=K.akeys((CO + 5.0, 0), (CO + 5.6, 0.9), (CO + 7.6, 0.9), (CO + 8.0, 0)))
A(TUBES_OUT, emit=K.akeys((CO + 5.8, 0), (CO + 6.2, 1.2), (CO + 7.6, 1.2), (CO + 8.0, 0)))
AK(GPUS + CPUS, (0, 1))
# rack loop: manifolds + floor pipes + CDU
A("man_in", emit=K.akeys((LO + 0.4, 0), (LO + 0.8, 1.1), (WT + 0.2, 1.1), (WT + 0.6, 0)))
A("man_out", emit=K.akeys((LO + 0.8, 0), (LO + 1.2, 1.1), (WT + 0.2, 1.1), (WT + 0.6, 0)))
AK("cdu", (0, 0), (LO - 0.2, 0), (LO + 0.4, 1), (WT + 0.6, 1), (WT + 1.2, 0))
AK(["man_in", "man_out"], (0, 1))
for n, ks in AL.items():
    ks = sorted(ks, key=lambda q: q[0]); A(n, alpha=K.akeys(*ks))
parts, actions = K.finish()
ROOTROT = [[0, [0, 0, -10]], [u(TR), [0, 0, 0]], [u(WT), [0, 0, 0]], [u(T), [0, 0, -8]], [1, [0, 0, -8]]]
# ---------------------------------------------------------------- camera (front = -y)
HERO = [[-13.0, -31.0, 14.0], [0, 0, 9.8]]
TRAYV = [[-7.0, -21.0, 21.0], [0, -6.0, 12.6]]
GPUSV = [[-9.0, -34.0, 12.0], [0.5, -1.0, 9.8]]
SPINEV = [[-26.0, 30.0, 14.0], [0, 3.0, 9.4]]
COPPV = [[-16.0, 27.0, 12.0], [0, 4.4, 9.4]]
COLDV = [[-5.5, -18.0, 20.5], [0, -7.0, 12.8]]
LOOPV = [[20.0, 29.0, 10.5], [3.8, 3.2, 6.8]]
BACK = [[-13.0, -31.0, 14.0], [0, 0, 9.8]]
cam = [[0, *HERO], [u(TR + 0.6), *HERO], [u(TR + 2.4), *TRAYV], [u(GP - 0.1), *TRAYV], [u(GP + 1.1), *GPUSV], [u(SP + 0.6), *GPUSV], [u(SP + 2.6), *SPINEV],
       [u(CU - 0.1), *SPINEV], [u(CU + 1.0), *COPPV], [u(CO - 0.2), *COPPV], [u(CO + 1.5), *COLDV], [u(LO + 0.1), *COLDV], [u(LO + 1.5), *LOOPV], [u(WT), *LOOPV],
       [u(WT + 1.6), *BACK], [1, *BACK]]
obj = dict(_doc="liquid-cooled AI GPU rack (GB200 NVL72-class, own geometry, NO logo/text); tools/obj_ai_rack.py; 1 unit = 10 cm; master T = hs_015 episode seconds",
           master_seconds=T, scene_t=B, bg=CREAM, env=0.7, lens=40, near=0.2, view_offset=0.1, hemi=0.7, shadow_extent=40,
           lights=LIGHTS, contact_shadow=dict(pos=[2, 1, 0.0], size=[30, 30], opacity=0.16),
           timeline=dict(overshoot=1.2, float=0.0, float_cycles=1, pulse=0.0, shake=0.0),
           root=dict(rot=ROOTROT), parts=parts, actions=actions,
           camera=dict(keys=cam, ease="sine", lens=[[0, 40], [1, 40]]), stage=dict(bloom=False, logdepth=True),
           parts_index=dict(frame="rack frame + posts", side_l="side panel", top="top cover", ct5="compute trays ct5-ct31 (hero slot 27 separate)", sw13="switch trays sw13-sw21",
                            ps0="power shelves", tor38="TOR switches", htray="hero compute tray", hlid="hero tray lid", board="hero tray board",
                            gpu_l1="GPUs gpu_[lr][12]", cpu_l0="CPUs cpu_[lr]0", plate_l0="cold plates", tin_l="inlet tubes", tout_l="outlet tubes",
                            qc_li="quick connects", cables="copper spine", man_in="inlet manifold + floor pipe", man_out="outlet manifold + floor pipe", cdu="coolant unit"))
p = ROOT / "shotlib/objects/ai_rack.json"; p.write_text(json.dumps(obj, separators=(",", ":"))); print(p, "T", T, "parts", len(parts), "size", p.stat().st_size)
