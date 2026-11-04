"""Writes the reusable assembly object shotlib/objects/earbud.json (hs_013 AirPods Pro 3; reusable for any stem-style ANC earbud).
Own procedural geometry, NO logo / text: gloss-white rounded head split into an ear-side half (angled nozzle + dark mesh, IR
heart-rate window) and an outer half (black outer-mic mesh) carrying the short flat stem (squeeze-sensor strip, bottom mic mesh),
silicone ear tip with foam inside. Inside: coin-shaped battery (+ glue beads for the repair beat), dynamic driver (frame, cone,
magnet), chip board, flex cable, outer / inner / stem microphones. Scenery: noise wave (orange), anti-noise wave (teal, inverted),
cancelled flat line, sound rings, two mic beams, heart-rate trace. 1 unit = 2 mm (bud ~ 31 x 19 x 27 mm). Stem down (-z), nozzle
toward -x (into the ear), camera side = -y. Fade-in rule: every material alpha 1; fades only via alpha actions (asm_kit.Kit.finish).
Master timeline = hs_013 episode seconds (tools/hs013_common.py windows)."""
import json, math, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from asm_kit import Kit, tube, merge, CREAM, TEAL, ORANGE, LIGHTS
from hs013_common import windows, KEYS, ROOT
B = windows(); T = round(B[-1], 3); S = dict(zip(KEYS, B))
K = Kit(T); P, A, u = K.P, K.A, K.u
AL = {}
def AK(names, *pairs):
    for n in (names if isinstance(names, list) else [names]): AL.setdefault(n, []).extend(pairs)
WHITE = dict(color=[0.93, 0.93, 0.92], metal=0.0, rough=0.16, env_k=1.2, side="double")
TIPM = dict(color=[0.80, 0.81, 0.82], rough=0.6, side="double")
FOAM = dict(color=[0.95, 0.90, 0.72], rough=0.9, emit=[1.0, 0.85, 0.5])
MESH = dict(color=[0.05, 0.05, 0.055], rough=0.6)
CELL = dict(color=[0.78, 0.79, 0.80], metal=1.0, rough=0.25, emit=TEAL)
DRV = dict(color=[0.22, 0.23, 0.25], metal=0.5, rough=0.4, emit=TEAL)
CONE = dict(color=[0.55, 0.56, 0.58], metal=0.3, rough=0.35)
PCB = dict(color=[0.05, 0.25, 0.16], rough=0.45, emit=TEAL)
CHIP = dict(color=[0.06, 0.06, 0.07], rough=0.3)
FLEX = dict(color=[0.86, 0.50, 0.12], rough=0.45)
MIC = dict(color=[0.55, 0.56, 0.6], metal=0.8, rough=0.3, emit=TEAL)
IRW = dict(color=[0.20, 0.02, 0.03], metal=0.2, rough=0.15, emit=[1.0, 0.1, 0.08])
GLUE = dict(color=[0.98, 0.72, 0.20], rough=0.3, emit=[1.0, 0.65, 0.1])
GT = dict(color=TEAL, emit=TEAL, rough=0.3)
GO = dict(color=ORANGE, emit=ORANGE, rough=0.3)
GR = dict(color=[0.95, 0.12, 0.10], emit=[1.0, 0.1, 0.08], rough=0.3)
GW = dict(color=[0.55, 0.57, 0.6], emit=[0.6, 0.62, 0.66], rough=0.3)
HC = (0.0, 0.0, 4.0)       # head centre
RH = 4.3
def dome(R, D, n=18, p=2.6):
    pts = []
    for i in range(n + 1):
        t = (math.pi / 2) * i / n
        pts.append([round(max(1e-3, R * math.cos(t) ** (2 / p)), 4), round(D * math.sin(t), 4)])
    return pts
# ---------------------------------------------------------------- shell halves + stem + tip
NZ = (-4.6, -0.6, 4.6); NZR = (0, -68, -12)       # nozzle base, rot so local +z -> mostly -x (slightly -y, up)
P("shell_in", dict(type="lathe", pts=dome(RH, 3.0), seg=56), WHITE, pos=HC, rot=(0, -90, 0),
  sub=[dict(geo=dict(type="cyl", r=1.55, r2=1.35, h=2.6, seg=40), pos=[0.2, 0.6, 2.2], rot=[-12, 22, 0], **WHITE),
       dict(geo=dict(type="cyl", r=1.38, h=0.08, seg=40), pos=[0.75, 0.75, 4.75], rot=[-12, 22, 0], **MESH),
       dict(geo=dict(type="cyl", r=0.55, h=0.1, seg=32), pos=[-1.7, 1.6, 2.35], rot=[0, -38, -30], **IRW)])
P("shell_out", dict(type="lathe", pts=dome(RH, 3.4), seg=56), WHITE, pos=HC, rot=(0, 90, 0),
  sub=[dict(geo=dict(type="cyl", r=0.85, h=0.1, seg=32), pos=[-1.6, 0.0, 3.05], rot=[0, -26, 0], **MESH)])
STEM = (1.5, 0.0, -2.3)
P("stem", dict(type="box", size=[2.4, 2.0, 9.0], bevel=0.95), WHITE, pos=STEM, rot=(0, -9, 0),
  sub=[dict(geo=dict(type="box", size=[1.2, 0.08, 0.5], bevel=0.03), pos=[0, -1.0, -4.25], **MESH),
       dict(geo=dict(type="box", size=[1.6, 0.06, 2.2], bevel=0.03), pos=[0, -1.01, 0.6], color=[0.86, 0.865, 0.86], rough=0.3)])
TIP = (-4.2, 0.75, 4.75)
tip_pts = [[0.7, 0.0], [1.2, 0.05], [2.2, 0.45], [2.5, 1.05], [2.3, 1.65], [1.5, 2.05], [0.8, 2.15], [0.6, 2.15]]
P("tip", dict(type="lathe", pts=tip_pts, seg=56), TIPM, pos=TIP, rot=(0, -84, 0))
P("foam", dict(type="lathe", pts=[[0.8, 0.3], [1.7, 0.7], [1.9, 1.1], [1.4, 1.6], [0.8, 1.8]], seg=40), FOAM, pos=TIP, rot=(0, -84, 0))
# ---------------------------------------------------------------- internals
P("battery", dict(type="cyl", r=2.3, h=1.3, seg=48), CELL, pos=(0.9, 0, 4.2), rot=(0, 90, 0),
  sub=[dict(geo=dict(type="cyl", r=1.6, h=0.05, seg=40), pos=[0, 0, 1.3], color=[0.65, 0.66, 0.68], metal=1, rough=0.3)])
P("driver", dict(type="cyl", r=2.5, h=0.7, seg=48), DRV, pos=(-1.3, -0.1, 4.25), rot=(0, -90, 0),
  sub=[dict(geo=dict(type="cyl", r=2.1, r2=0.6, h=0.6, seg=48), pos=[0, 0, 0.7], **CONE),
       dict(geo=dict(type="cyl", r=1.0, h=0.7, seg=32), pos=[0, 0, -0.7], color=[0.35, 0.36, 0.38], metal=0.9, rough=0.3)])
P("board", dict(type="box", size=[2.0, 0.35, 3.0], bevel=0.1), PCB, pos=(1.5, 0.15, 0.9), rot=(0, -9, 0),
  sub=[dict(geo=dict(type="box", size=[1.2, 0.3, 1.2], bevel=0.08), pos=[0, -0.3, 0.5], **CHIP),
       dict(geo=dict(type="box", size=[0.5, 0.25, 0.5]), pos=[-0.4, -0.25, -0.8], **CHIP)])
FLEXP = [[1.5, 0.3, 2.4], [1.6, 0.6, 3.4], [0.9, 1.6, 4.6], [-0.6, 1.4, 5.6], [-1.6, 0.7, 5.8]]
P("flex", tube(FLEXP, 0.22, 8), FLEX)
P("mic_out", dict(type="cyl", r=0.55, h=0.6, seg=24), MIC, pos=(2.4, 0, 6.1), rot=(0, 64, 0))
P("mic_in", dict(type="cyl", r=0.45, h=0.5, seg=24), MIC, pos=(-2.6, 0.9, 3.0), rot=(0, -90, 0))
P("mic_s1", dict(type="cyl", r=0.45, h=0.5, seg=24), MIC, pos=(1.95, -0.2, -4.9), rot=(0, 180, 0))
P("mic_s2", dict(type="cyl", r=0.45, h=0.5, seg=24), MIC, pos=(1.25, -0.2, -1.9), rot=(90, 0, 0))
P("sensor", dict(type="box", size=[1.4, 0.12, 2.0], bevel=0.04), GT, pos=(1.45, -1.06, -1.0), rot=(0, -9, 0))
GLUES = []
for k in range(8):
    a = 2 * math.pi * k / 8
    nm = f"glue{k}"; GLUES.append(nm)
    P(nm, dict(type="sphere", r=0.42), GLUE, pos=(1.65, 2.35 * math.cos(a), 4.2 + 2.35 * math.sin(a)))
# ---------------------------------------------------------------- scenery: waves, rings, beams, heart trace
WZ = 12.6
def wave(amp, sign=1, n=90, L=16.0, k=3.5, x0=-8.0):
    return [[x0 + L * i / n, -0.5, WZ + sign * amp * math.sin(2 * math.pi * k * i / n)] for i in range(n + 1)]
P("noise", tube(wave(1.3), 0.2, 8), GO)
P("anti", tube([[x, y, z - WZ] for x, y, z in wave(1.3, -1)], 0.2, 8), GT, pos=(0, 0, WZ))
P("flat", tube([[-8.0, -0.5, WZ], [8.0, -0.5, WZ]], 0.2, 8), GW)
RINGS = []
def rings(nm, mat, pos, rot, r0):
    for k in range(3):
        n = f"{nm}{k}"; RINGS.append(n)
        P(n, dict(type="torus", r=r0 + 1.3 * k, tube=0.14), mat, pos=pos, rot=rot)
rings("ring_d", GT, (-5.4, -0.6, 4.6), (0, 90, 0), 1.6)      # rings out of the nozzle (speaker plays)
rings("ring_n", GO, (6.2, 0, 6.6), (0, 90, 0), 1.2)          # noise arriving at the outer mic
rings("ring_h", GR, (-4.6, -1.6, 2.6), (90, 0, 0), 0.9)      # heart-rate light pulses
BEAMS = []
for nm, pos in (("beam1", (2.0, -0.5, -5.6)), ("beam2", (1.3, -1.2, -1.9))):
    BEAMS.append(nm)
    P(nm, dict(type="cyl", r=0.25, r2=2.2, h=7.0, seg=32), dict(GT, side="double"), pos=pos, rot=(0, -125, 0))
ECG = [[-14 + i * 0.25, -0.5, 6.0] for i in range(9)] + [[-11.75, -0.5, 6.0], [-11.4, -0.5, 7.6], [-11.0, -0.5, 3.8], [-10.6, -0.5, 6.8], [-10.2, -0.5, 6.0]] + \
      [[-10.0 + i * 0.25, -0.5, 6.0] for i in range(9)] + [[-7.75, -0.5, 6.0], [-7.4, -0.5, 7.6], [-7.0, -0.5, 3.8], [-6.6, -0.5, 6.8], [-6.2, -0.5, 6.0]]
P("ecg", tube([[x + 3.0, y, z + 4.6] for x, y, z in ECG], 0.17, 8), GR)
# ---------------------------------------------------------------- timeline
TP, OP, AN, CA, ST, HE, RP, BK = (S[k] for k in KEYS[1:])
# tip off (with foam glow), stays off until 'back'
TOFF = [-3.2, -1.6, 2.6]
A(["tip", "foam"], move=K.mkeys((TP + 0.1, [0, 0, 0]), (TP + 1.0, TOFF), (BK + 0.2, TOFF), (BK + 1.3, [0, 0, 0])))
AK("foam", (0, 0), (TP + 0.9, 0), (TP + 1.3, 1), (OP + 0.2, 1), (OP + 0.7, 0), (BK + 0.3, 0), (BK + 1.2, 1), (BK + 1.21, 0))
A("foam", emit=K.akeys((TP + 1.2, 0), (TP + 1.6, 0.6), (OP, 0.6), (OP + 0.5, 0)))
AK("tip", (TP + 1.0, 1), (TP + 1.5, 0.7), (OP + 0.4, 0.7), (OP + 0.9, 0), (BK + 0.1, 0), (BK + 0.6, 1))
# shells open
SIN = [-4.2, -0.6, 0.0]; SOUT = [4.0, 0.6, 0.0]
A("shell_in", move=K.mkeys((OP + 0.1, [0, 0, 0]), (OP + 1.2, SIN), (BK + 0.1, SIN), (BK + 1.2, [0, 0, 0])))
A(["shell_out", "stem"], move=K.mkeys((OP + 0.1, [0, 0, 0]), (OP + 1.2, SOUT), (ST - 0.2, SOUT), (ST + 0.8, [0, 0, 0]), (RP + 0.1, [0, 0, 0]), (RP + 0.9, SOUT), (BK + 0.1, SOUT), (BK + 1.2, [0, 0, 0])))
A(["board", "mic_s1", "mic_s2", "sensor"], move=K.mkeys((OP + 0.1, [0, 0, 0]), (OP + 1.2, SOUT), (ST - 0.2, SOUT), (ST + 0.8, [0, 0, 0]), (RP + 0.1, [0, 0, 0]), (RP + 0.9, SOUT), (BK + 0.1, SOUT), (BK + 1.2, [0, 0, 0])))
INNER = ["battery", "driver", "board", "flex", "mic_out", "mic_in", "mic_s1", "mic_s2"]
AK(INNER, (0, 0), (OP + 0.1, 0), (OP + 0.6, 1), (BK + 1.1, 1), (BK + 1.6, 0))
AK("sensor", (0, 0), (ST + 0.6, 0), (ST + 1.0, 1), (HE, 1), (HE + 0.4, 0))
# shells ghost while the waves play, back for stem / heart beats
AK(["shell_in", "shell_out", "stem"], (OP + 1.2, 1), (AN + 0.3, 1), (AN + 0.9, 0.3), (CA + 3.6, 0.3), (ST + 0.4, 1))
A("battery", emit=K.akeys((OP + 1.0, 0), (OP + 1.4, 0.8), (OP + 2.2, 0), (RP + 0.6, 0), (RP + 1.0, 0.9), (RP + 4.0, 0.9), (RP + 4.4, 0)))
A("driver", emit=K.akeys((OP + 1.9, 0), (OP + 2.3, 0.8), (OP + 3.0, 0), (AN + 5.4, 0), (AN + 5.8, 1.0), (CA + 0.8, 1.0), (CA + 1.2, 0)))
A("board", emit=K.akeys((OP + 2.6, 0), (OP + 3.0, 0.8), (OP + 3.7, 0), (AN + 3.4, 0), (AN + 3.8, 1.0), (AN + 5.2, 1.0), (AN + 5.6, 0)))
A("mic_out", emit=K.akeys((AN + 1.6, 0), (AN + 2.0, 1.4), (AN + 3.4, 1.4), (AN + 3.8, 0)))
A("mic_in", emit=K.akeys((CA + 2.6, 0), (CA + 3.0, 1.4), (CA + 4.2, 1.4), (CA + 4.5, 0)))
# waves: noise slides in, anti grows out of flat (= flipped copy), anti moves onto noise, both fade, flat line remains
AK("noise", (0, 0), (AN + 0.5, 0), (AN + 1.1, 1), (CA + 1.0, 1), (CA + 1.5, 0))
A("noise", move=K.mkeys((AN + 0.5, [10, 0, 0]), (AN + 2.2, [0, 0, 0])))
AK("anti", (0, 0), (AN + 3.6, 0), (AN + 3.9, 1), (CA + 1.0, 1), (CA + 1.5, 0))
A("anti", move=K.mkeys((AN + 3.6, [0, 0, -3.6]), (CA + 0.1, [0, 0, -3.6]), (CA + 0.9, [0, 0, 0])))
A("anti", scale=[[0, [1, 1, 1]], [u(AN + 3.6), [1, 1, 0.05]], [u(AN + 5.0), [1, 1, 1]], [1, [1, 1, 1]]], ease="sine")
AK("flat", (0, 0), (CA + 0.9, 0), (CA + 1.4, 1), (ST - 0.2, 1), (ST + 0.3, 0))
def ring_pulse(prefix, t0, period, n, mx=1.0):
    for k in range(3):
        nm = f"{prefix}{k}"; ks = [(0, 0)]
        for j in range(n):
            a = t0 + j * period + 0.18 * k
            ks += [(a, 0), (a + 0.2, mx), (a + 0.55, 0)]
        AK(nm, *ks)
ring_pulse("ring_d", AN + 5.6, 0.7, 3)
ring_pulse("ring_n", AN + 1.0, 0.6, 3)
ring_pulse("ring_h", HE + 1.0, 0.9, 4)
# stem: squeeze pinches, sensor glows; mic beams
A("stem", scale=[[0, [1, 1, 1]], [u(ST + 0.9), [1, 1, 1]], [u(ST + 1.1), [1, 0.9, 1]], [u(ST + 1.3), [1, 1, 1]], [u(ST + 1.6), [1, 0.9, 1]], [u(ST + 1.8), [1, 1, 1]], [1, [1, 1, 1]]], ease="sine")
A("sensor", emit=K.akeys((ST + 0.9, 0.3), (ST + 1.2, 1.4), (ST + 2.0, 1.4), (ST + 2.4, 0.3)))
for nm in BEAMS:
    AK(nm, (0, 0), (ST + 2.4, 0), (ST + 2.9, 0.45), (HE - 0.1, 0.45), (HE + 0.3, 0))
    A(nm, emit=K.akeys((ST + 2.4, 0.8), (HE, 0.8)))
for nm in ("mic_s1", "mic_s2"):
    A(nm, emit=K.akeys((ST + 2.3, 0), (ST + 2.7, 1.4), (HE, 1.4), (HE + 0.3, 0)))
# heart: IR window lives on shell_in (emit pulses on the whole shell would tint it) -> pulse rings + ECG trace + IR dot glow via rings
AK("ecg", (0, 0), (HE + 1.2, 0), (HE + 1.8, 1), (RP - 0.1, 1), (RP + 0.3, 0))
A("ecg", scale=[[0, [0.02, 1, 1]], [u(HE + 1.2), [0.02, 1, 1]], [u(HE + 3.6), [1, 1, 1]], [1, [1, 1, 1]]], ease="linear")
# repair: glue beads around the battery
for k, nm in enumerate(GLUES):
    AK(nm, (0, 0), (RP + 1.0 + 0.12 * k, 0), (RP + 1.3 + 0.12 * k, 1), (BK - 0.1, 1), (BK + 0.3, 0))
    A(nm, emit=K.akeys((RP + 1.2, 0.8), (BK, 0.8)))
for n, ks in AL.items():
    ks = sorted(ks, key=lambda q: q[0]); A(n, alpha=K.akeys(*ks))
parts, actions = K.finish()
ROOTROT = [[0, [0, 0, -22]], [u(TP), [0, 0, 0]], [u(BK + 0.2), [0, 0, 0]], [u(T), [0, 0, -14]], [1, [0, 0, -14]]]
# ---------------------------------------------------------------- camera (camera side -y)
HERO0 = [[-8.0, -34.0, 7.0], [-0.5, 0, 1.6]]
HERO1 = [[-13.0, -30.0, 5.5], [-2.5, 0, 2.4]]
OPEN = [[-6.0, -33.0, 6.5], [0, 0, 2.8]]
WAVES = [[-3.0, -40.0, 11.0], [0, 0, 6.6]]
STEMV = [[-6.0, -34.0, 0.5], [1.0, 0, 0.8]]
HEART = [[-14.0, -30.0, 9.0], [-4.0, 0, 6.0]]
REP = [[-6.0, -33.0, 8.0], [1.0, 0, 3.0]]
BACK = [[-9.0, -34.0, 6.0], [-0.5, 0, 1.6]]
cam = [[0, *HERO0], [u(TP - 0.2), *HERO0], [u(TP + 0.8), *HERO1], [u(OP + 0.2), *HERO1], [u(OP + 1.4), *OPEN], [u(AN + 0.2), *OPEN], [u(AN + 1.4), *WAVES],
       [u(CA + 3.6), *WAVES], [u(ST + 0.6), *STEMV], [u(HE + 0.1), *STEMV], [u(HE + 1.2), *HEART], [u(RP + 0.1), *HEART], [u(RP + 1.0), *REP], [u(BK + 0.2), *REP],
       [u(BK + 1.6), *BACK], [1, *BACK]]
obj = dict(_doc="stem ANC earbud (AirPods Pro 3-style, own geometry, NO logo/text); tools/obj_earbud.py; 1 unit = 2 mm; master T = hs_013 episode seconds",
           master_seconds=T, scene_t=B, bg=CREAM, env=0.9, lens=40, near=0.2, view_offset=0.1, hemi=0.6, shadow_extent=30,
           lights=LIGHTS, contact_shadow=dict(pos=[0, 0, -6.4], size=[14, 14], opacity=0.22),
           timeline=dict(overshoot=1.2, float=0.0, float_cycles=1, pulse=0.0, shake=0.0),
           root=dict(rot=ROOTROT), parts=parts, actions=actions,
           camera=dict(keys=cam, ease="sine", lens=[[0, 40], [1, 40]]), stage=dict(bloom=False, logdepth=True),
           parts_index=dict(shell_in="ear-side half (nozzle, mesh, IR window)", shell_out="outer half (outer-mic mesh)", stem="stem (squeeze strip, bottom mic mesh)",
                            tip="silicone ear tip", foam="foam inside the tip", battery="coin-shaped battery", driver="speaker driver", board="chip board",
                            flex="flex cable", mic_out="outer mic", mic_in="inner mic", mic_s1="stem mic 1", mic_s2="stem mic 2", sensor="squeeze sensor strip",
                            glue0="glue beads (glue0-7)", noise="noise wave", anti="anti-noise wave", flat="cancelled line", ecg="heart-rate trace"))
p = ROOT / "shotlib/objects/earbud.json"; p.write_text(json.dumps(obj, separators=(",", ":"))); print(p, "T", T, "parts", len(parts), "size", p.stat().st_size)
