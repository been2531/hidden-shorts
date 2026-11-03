"""Writes two reusable assembly objects for hs_008 (and any later cable episode):
  shotlib/objects/undersea_cable.json    - deep-sea lightweight (LW) cable segment, standing on its axis (+Z), cut face at z=0.
      Real layer order (ISCPC/Routledge handbook ch.23, Alcatel OALC4, Tyco LW via atlantic-cable.com), outside -> in:
      polyethylene sheath -> copper conductor tube -> steel wire strands -> gel-filled (thixotropic) steel tube -> fibres.
      Radii are proportioned for readability (fibre/tube enlarged; real fibres ~0.25 mm in a 2.3 mm tube in a 17 mm cable).
      Timeline: snap (hook) -> peel layer by layer (stepped cutaway) -> hold -> reassemble with a click per layer.
  shotlib/objects/undersea_repeater.json - cable with a repeater housing (illustrative, no brand): signal pulse fades over
      distance, enters the repeater, a pump laser energises the erbium-doped fibre coil, the pulse leaves stronger; copper
      conductor glows (powered from shore).
Master timeline = episode seconds (scene starts from tools/tts_measure.py via tools/hs008_common.py); storyboard windows
slice it. Re-run after any narration change: python3 tools/hs008_common.py && python3 tools/tts_measure.py /tmp/hs008_nar.json
&& python3 tools/obj_undersea_cable.py && python3 tools/sb_hs008.py"""
import json, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hs008_common import windows, ROOT
B = windows(); T = round(B[-1], 3)
u = lambda t: round(max(0.0, min(T, t)) / T, 5)
CREAM = [0.90, 0.865, 0.80]
PE = dict(color=[0.035, 0.04, 0.05], rough=0.42)
COPPER = dict(color=[0.80, 0.36, 0.16], metal=1.0, rough=0.26)
STEEL = dict(color=[0.70, 0.72, 0.75], metal=1.0, rough=0.24)
TUBE = dict(color=[0.82, 0.84, 0.86], metal=1.0, rough=0.18)
GEL = dict(color=[1.0, 0.72, 0.22], rough=0.12, alpha=0.62)
FIB = [[0.0, 0.50, 1.0], [1.0, 0.10, 0.08], [0.08, 0.80, 0.18], [1.0, 0.66, 0.0], [0.52, 0.16, 1.0], [1.0, 0.36, 0.0], [0.95, 0.95, 0.95], [0.04, 0.26, 1.0]]   # colour-coded (richer v2)
def tube(ri, ro, z0, z1, b=0.02):   # hollow tube (lathe), slightly bevelled rims so edges catch light
    return dict(type="lathe", pts=[[ri, z0], [ro, z0], [ro, z1 - b], [ro - b, z1], [ri + b, z1], [ri, z1 - b], [ri, z0]], seg=72)
L0 = -40.0
def layers(z0, z1, tag=""):
    fib = [dict(geo=dict(type="cyl", r=0.042, h=z1 - z0 + 0.04, seg=12), pos=[0.155 * __import__("math").cos(k * 0.7854), 0.155 * __import__("math").sin(k * 0.7854), 0], color=c, rough=0.35) for k, c in enumerate(FIB)]
    return dict(
     sheath=dict(geo=tube(0.735, 1.0, z0, z1), **PE),
     copper=dict(geo=tube(0.60, 0.735, z0, z1), **COPPER),
     steel=dict(geo=dict(type="array", count=14, radius=0.47, z=z0, geo=dict(type="cyl", r=0.106, h=z1 - z0, seg=16)), **STEEL),
     ctube=dict(geo=tube(0.27, 0.33, z0, z1, 0.01), **TUBE, sub=[dict(geo=dict(type="cyl", r=0.272, h=z1 - z0 - 0.01, seg=40), pos=[0, 0, z0], **GEL)]),
     fibers=dict(geo=dict(type="cyl", r=0.03, h=z1 - z0 + 0.04, seg=10), color=[0.95, 0.97, 1.0], pos=[0, 0, z0], sub=fib))

S = dict(zip(["hook", "cause", "pe", "cu", "steel", "rep", "amp", "power", "back", "deep", "faults"], B))
# ---------------------------------------------------------------- cable object
L = layers(L0, 0.0)
DROP = dict(sheath=-3.2, copper=-2.4, steel=-1.6, ctube=-0.9)
PEEL = dict(sheath=(S["pe"] + 0.25, 1.0), copper=(S["cu"] + 0.25, 0.9), steel=(S["steel"] + 0.15, 0.85), ctube=(S["steel"] + 1.95, 0.8))   # start, duration (s)
BACK = dict(ctube=S["back"] + 0.0, steel=S["back"] + 0.25, copper=S["back"] + 0.5, sheath=S["back"] + 0.75)                     # reassembly (bottom -> top)
SNAP0, SNAP1 = 0.2, 1.0
parts, actions = [], []
for n in ["sheath", "copper", "steel", "ctube", "fibers"]:
    parts.append(dict(name=n, **L[n]) if "pos" in L[n] else dict(name=n, pos=[0, 0, L0] if n != "steel" else [0, 0, 0], **{k: v for k, v in L[n].items()}))
# lathe tubes carry absolute z; array uses z=z0 internally; cyl parts carry pos
for p in parts:
    if p["name"] in ("sheath", "copper", "ctube"): p["pos"] = [0, 0, 0]
    p["at"] = 0.0; p["fly"] = 0.0001
for n, d in DROP.items():
    s0, du = PEEL[n]; b = BACK[n]
    actions.append(dict(parts=[n], ease="sine", move=[[0, [0, 0, 0]], [u(s0), [0, 0, 0]], [u(s0 + du), [0, 0, d]], [u(b), [0, 0, d]],
                                                       [u(b + 0.30), [0, 0, 0.10]], [u(b + 0.42), [0, 0, 0]], [1, [0, 0, 0]]]))   # slides back + tiny overshoot = click
# glows: fibres lit (teal-ish own colours) -> cut out at the break -> back on when exposed / at reassembly; copper glows on "power"
actions += [dict(parts=["fibers"], emit=[[0, 0.9], [u(1.5), 0.9], [u(1.62), 0.1], [u(1.72), 0.7], [u(1.85), 0.0], [u(S["steel"] + 2.6), 0.0], [u(S["steel"] + 3.2), 0.35],
                                         [u(S["rep"]), 0.35], [u(S["back"]), 0.35], [u(S["back"] + 1.6), 0.3], [1, 0.3]]),
            dict(parts=["copper"], emit=[[0, 0], [u(S["cu"] + 1.4), 0], [u(S["cu"] + 1.8), 0.55], [u(S["cu"] + 3.0), 0.55], [u(S["cu"] + 3.25), 0], [1, 0]])]
# hook: the piece above the cut snaps off and leaves (same layer stack, one part)
cut = layers(0.0, 6.0); cp = cut["sheath"]
parts.append(dict(name="cut_piece", geo=cp["geo"], **PE, pos=[0, 0, 0], at=0.0, fly=0.0001,
                  sub=[dict(geo=cut["copper"]["geo"], **COPPER), dict(geo=cut["ctube"]["geo"], **TUBE), dict(geo=cut["ctube"]["sub"][0]["geo"], **GEL)]))
actions += [dict(parts=["cut_piece"], ease="sine", move=[[0, [0, 0, 0.32]], [u(SNAP0), [0, 0, 0.32]], [u(SNAP0 + 0.12), [0.25, 0.05, 0.75], [6, -4, 0]],
                                                       [u(SNAP1), [1.9, 1.2, 3.4], [28, -18, 6]], [u(2.4), [3.2, 2.4, 5.8], [40, -26, 9]], [1, [3.2, 2.4, 5.8], [40, -26, 9]]]),
            dict(parts=["cut_piece"], alpha=[[0, 1], [u(1.3), 1], [u(2.1), 0], [1, 0]])]
HOOK0 = [[4.2, -14.2, 5.6], [0, 0, 0.0]]
FACE = [[2.9, -8.6, 10.6], [0, 0, -0.45]]
PEELV = [[4.3, -12.6, 4.0], [0, 0, -1.9]]
END = [[5.6, -13.8, 4.0], [1.3, 0, -1.4]]
cam = [[0, *HOOK0], [u(SNAP0), *HOOK0], [u(2.4), [3.0, -9.8, 6.4], [0, 0, -0.5]], [u(S["cause"]), *FACE],
       [u(S["cause"] + 1.9), [1.65, -5.0, 6.0], [0, 0, -0.45]], [u(S["pe"] - 0.05), *PEELV],
       [u(S["cu"]), [4.1, -12.1, 3.8], [0, 0, -1.95]], [u(S["steel"] + 1.6), [3.9, -11.6, 3.6], [0, 0, -1.8]],
       [u(S["steel"] + 2.6), [2.1, -6.4, 3.2], [0, 0, -0.6]], [u(S["rep"]), [1.95, -6.0, 3.0], [0, 0, -0.6]],
       [u(S["back"]), *PEELV], [u(S["back"] + 1.0), *PEELV], [u(S["back"] + 1.9), *END], [1, *END]]
LENS = [[0, 55], [u(SNAP0 + 0.5), 55], [u(S["cause"]), 85], [u(S["pe"] - 0.3), 85], [u(S["pe"] - 0.05), 55], [1, 55]]
# reassembled cable lies down (axis -> +X) next to a garden hose for scale (TG/ISCPC: deep-sea cable ~ garden hose, 17-22 mm)
parts.append(dict(name="hose", geo=tube(0.72, 1.05, L0, -0.35, 0.05), color=[0.04, 0.36, 0.10], rough=0.5, pos=[2.55, 0.5, 0], at=0.0, fly=0.0001))
parts.append(dict(name="seam", geo=dict(type="torus", r=1.0, tube=0.035), color=[0.25, 0.9, 1.0], pos=[0, 0, 0], at=0.0, fly=0.0001))
actions += [dict(parts=["hose"], alpha=[[0, 0], [u(S["back"] + 1.15), 0], [u(S["back"] + 1.3), 1], [1, 1]]),
            dict(parts=["hose"], ease="sine", move=[[0, [7, 0, 0]], [u(S["back"] + 1.15), [7, 0, 0]], [u(S["back"] + 1.6), [-0.1, 0, 0]], [u(S["back"] + 1.75), [0, 0, 0]], [1, [0, 0, 0]]]),
            dict(parts=["seam"], emit=[[0, 0.8], [u(SNAP0), 0.8], [u(SNAP0 + 0.25), 0], [1, 0]]),
            dict(parts=["seam"], alpha=[[0, 0], [1, 0]])]
ROOTROT = [[0, [0, 0, 0]], [1, [0, 0, 0]]]
cable = dict(_doc="deep-sea LW submarine cable segment (generic, no brand); tools/obj_undersea_cable.py; master T = hs_008 episode seconds",
             master_seconds=T, scene_t=B, bg=CREAM, env=0.8, lens=55, near=0.2, view_offset=0.1, hemi=0.55,
             lights=[[[6, -9, 10], 2.5, [1, 0.97, 0.92]], [[-8, -3, 4], 1.1, [0.75, 0.85, 1.0]], [[3, 8, 5], 1.3, [1.0, 0.9, 0.8]]],
             timeline=dict(overshoot=1.2, float=0.0, float_cycles=1, pulse=0.0, shake=0.0),
             root=dict(rot=ROOTROT), parts=parts, actions=actions, camera=dict(keys=cam, ease="sine", lens=LENS), stage=dict(bloom=False, logdepth=True),
             layer_order_out_to_in=["polyethylene sheath", "copper conductor", "steel wire strands", "gel-filled tube", "optical fibres"])
# ---------------------------------------------------------------- repeater object (cable along X)
RX = 0.0; FAR = -46.0
rot = [0, 90, 0]
HOUS = dict(type="lathe", pts=[[0.40, -4.6], [0.55, -4.2], [0.95, -3.4], [1.3, -2.9], [1.3, 2.9], [0.95, 3.4], [0.55, 4.2], [0.40, 4.6]], seg=72)
GREY = dict(color=[0.42, 0.45, 0.50], metal=0.8, rough=0.32)
rparts = [
 dict(name="cable", geo=dict(type="cyl", r=0.36, h=140, seg=40), **PE, pos=[-70, 0, 0], rot=rot),
 dict(name="cu_line", geo=dict(type="cyl", r=0.2, h=140, seg=24), **COPPER, pos=[-70, 0, 0], rot=rot),
 dict(name="fiber", geo=dict(type="cyl", r=0.05, h=140, seg=10), color=[0.10, 0.75, 1.0], rough=0.2, pos=[-70, 0, 0], rot=rot),
 dict(name="housing", geo=HOUS, **GREY, side="double", pos=[RX, 0, 0], rot=rot,
      sub=[dict(geo=dict(type="torus", r=1.31, tube=0.05), pos=[0, 0, z], color=[0.42, 0.44, 0.47]) for z in (-2.6, 2.6)]),
 dict(name="housing_far", geo=HOUS, **GREY, side="double", pos=[FAR, 0, 0], rot=rot,
      sub=[dict(geo=HOUS, pos=[0, 0, FAR])]),   # (rotated frame: local +Z = world +X) a third housing further away -> spacing pattern
 dict(name="coil", geo=dict(type="helix", r=0.62, wire=0.065, h=3.4, turns=11), color=[0.86, 0.18, 0.42], rough=0.3, pos=[RX - 1.7, 0, 0], rot=rot),
 dict(name="laser", geo=dict(type="box", size=[1.0, 0.62, 0.42], bevel=0.05), color=[0.20, 0.22, 0.26], metal=0.6, rough=0.35, emit=[1.0, 0.12, 0.04], pos=[RX - 2.25, -0.5, -0.8],
      sub=[dict(geo=dict(type="sphere", r=0.17), pos=[0.48, 0, 0.05], color=[1.0, 0.18, 0.08])]),
 dict(name="pump_glow", geo=dict(type="sphere", r=0.5), color=[0.95, 0.04, 0.02], alpha=0.85, pos=[RX - 1.75, -0.5, -0.75]),
 dict(name="beam", geo=dict(type="cyl", r=0.09, h=0.9, seg=10), color=[1.0, 0.18, 0.06], pos=[RX - 1.75, -0.5, -0.75], rot=[-40, -30, 0]),
 dict(name="pulse", geo=dict(type="sphere", r=0.55), color=[0.0, 0.55, 0.78], rough=0.2, pos=[0, 0, 0]),
 dict(name="halo", geo=dict(type="sphere", r=1.05), color=[0.2, 0.8, 1.0], rough=0.3, alpha=0.3, pos=[0, 0, 0]),
]
for p in rparts: p["at"] = 0.0; p["fly"] = 0.0001
R0 = S["rep"]; A0 = S["amp"]; P0 = S["power"]
XR0, XR1 = R0 + 3.2, R0 + 4.0        # housing -> x-ray
X_IN = RX - 3.6
pulse_move = [[0, [FAR + 5, 0, 0]], [u(R0 + 0.2), [FAR + 5, 0, 0]], [u(R0 + 4.6), [X_IN, 0, 0]], [u(A0 + 0.5), [X_IN + 0.2, 0, 0]],
              [u(A0 + 3.4), [RX + 1.9, 0, 0]], [u(A0 + 4.9), [RX + 3.7, 0, 0]], [u(P0 + 0.6), [RX + 9, 0, 0]], [1, [RX + 30, 0, 0]]]
ractions = [
 dict(parts=["pulse", "halo"], move=pulse_move, ease="linear"),
 dict(parts=["halo"], alpha=[[0, 0], [u(A0 + 2.6), 0], [u(A0 + 3.4), 0.3], [1, 0.3]]),
 dict(parts=["halo"], emit=[[0, 0.8], [1, 0.8]]),
 dict(parts=["pulse"], scale=[[0, [1.7, 1.7, 1.7]], [u(R0 + 0.2), [1.7, 1.7, 1.7]], [u(R0 + 4.6), [0.62, 0.62, 0.62]], [u(A0 + 1.2), [0.62, 0.62, 0.62]],
                              [u(A0 + 3.4), [1.3, 1.3, 1.3]], [1, [1.3, 1.3, 1.3]]], ease="sine"),
 dict(parts=["pulse"], emit=[[0, 1.1], [u(R0 + 0.2), 1.1], [u(R0 + 4.6), 0.2], [u(A0 + 1.2), 0.2], [u(A0 + 3.4), 0.95], [1, 0.95]]),
 dict(parts=["housing", "housing_far"], alpha=[[0, 1], [u(XR0), 1], [u(XR1), 0.46], [u(A0), 0.46], [u(A0 + 0.5), 0.28], [u(P0), 0.28], [u(P0 + 0.4), 0.46], [u(P0 + 0.9), 0.5], [1, 0.5]]),
 dict(parts=["cable"], alpha=[[0, 1], [u(XR0), 1], [u(XR1), 0.32], [1, 0.32]]),
 dict(parts=["cu_line"], alpha=[[0, 1], [u(XR0), 1], [u(XR1), 0.35], [u(P0), 0.35], [u(P0 + 0.4), 1], [1, 1]]),
 dict(parts=["laser", "beam"], emit=[[0, 0], [u(A0 + 0.2), 0], [u(A0 + 0.7), 3.0], [u(A0 + 4.4), 3.0], [u(A0 + 4.9), 0.8], [1, 0.8]]),
 dict(parts=["pump_glow"], emit=[[0, 1.2], [1, 1.2]]),
 dict(parts=["pump_glow"], alpha=[[0, 0], [u(A0 + 0.2), 0], [u(A0 + 0.7), 0.85], [u(A0 + 4.4), 0.85], [u(A0 + 4.9), 0.12], [u(P0 + 0.3), 0], [1, 0]]),
 dict(parts=["beam"], alpha=[[0, 0], [u(A0 + 0.2), 0], [u(A0 + 0.6), 1], [u(P0), 1], [u(P0 + 0.3), 0], [1, 0]]),
 dict(parts=["coil"], emit=[[0, 0], [u(A0 + 0.5), 0], [u(A0 + 1.1), 0.95], [u(A0 + 3.6), 0.95], [u(A0 + 4.4), 0.3], [1, 0.3]]),
 dict(parts=["fiber"], emit=[[0, 0.15], [u(A0 + 3.4), 0.15], [u(A0 + 3.7), 0.9], [1, 0.9]]),
 dict(parts=["cu_line"], emit=[[0, 0], [u(P0 + 0.1), 0], [u(P0 + 0.6), 0.55], [1, 0.55]]),
]
RWIDE = [[20.0, -9.5, 13.5], [-11, 0, -1.0]]          # looking back along the cable: far repeaters at the top of the 9:16 frame
RCLOSE = [[10.6, -12.6, 8.0], [-0.5, 0, -0.6]]
rcam = [[0, *RWIDE], [u(R0 + 1.8), [18.5, -9.0, 12.5], [-10, 0, -1.0]], [u(R0 + 4.5), *RCLOSE],
        [u(A0 + 0.3), [10.1, -12.0, 7.6], [-0.5, 0, -0.6]], [u(A0 + 4.4), [9.2, -11.0, 7.0], [-0.3, 0, -0.6]], [u(P0), [9.2, -11.0, 7.0], [-0.3, 0, -0.6]],
        [u(P0 + 1.9), *RWIDE], [1, *RWIDE]]
rep = dict(_doc="submarine cable repeater (illustrative, generic, no brand): pulse fades -> EDFA (pump laser + erbium-doped fibre coil) -> stronger; copper conductor powered from shore; tools/obj_undersea_cable.py",
           master_seconds=T, scene_t=B, bg=CREAM, env=0.8, lens=36, near=0.3, view_offset=0.05, hemi=0.55, shadow_extent=40,
           lights=[[[6, -9, 10], 2.4, [1, 0.97, 0.92]], [[-8, -3, 4], 1.1, [0.75, 0.85, 1.0]], [[3, 8, 5], 1.2, [1.0, 0.9, 0.8]]],
           contact_shadow=dict(pos=[0, 0.4, -2.2], size=[11, 3.4], opacity=0.22),
           timeline=dict(overshoot=1.2, float=0.0, float_cycles=1, pulse=0.0, shake=0.0),
           root=dict(rot_deg=[0, 0, 0]), parts=rparts, actions=ractions, camera=dict(keys=rcam, ease="sine"), stage=dict(bloom=False, logdepth=True))
for name, o in (("undersea_cable", cable), ("undersea_repeater", rep)):
    p = ROOT / f"shotlib/objects/{name}.json"; p.write_text(json.dumps(o, indent=1)); print(p, "T", T)
