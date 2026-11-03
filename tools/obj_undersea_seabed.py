"""Writes shotlib/objects/undersea_seabed.json (hs_008 ending, replaces the hs_001 toy seabed/dive/anchor shots):
the same black LW cable (undersea_cable look) lying across a clean sandy seabed, light pulses running along it; a dragging
ship anchor (generic stockless-style, illustrative) ploughs in from behind, catches the cable, red fault flash, light stops.
Clean underwater look: flat teal-blue water background, sand floor, soft key light from above; no filter, no camera shake.
Master timeline = hs_008 episode seconds (tools/hs008_common.py windows)."""
import json, sys, math, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hs008_common import windows, ROOT
B = windows(); T = round(B[-1], 3); u = lambda t: round(max(0.0, min(T, t)) / T, 5)
S = dict(zip(["hook", "cause", "pe", "cu", "steel", "rep", "amp", "power", "back", "deep", "faults"], B))
D0, F0 = S["deep"], S["faults"]
TC = F0 + 2.55          # anchor catches the cable (~"anchors")
PE = dict(color=[0.035, 0.04, 0.05], rough=0.4)
IRON = dict(color=[0.22, 0.23, 0.25], metal=0.7, rough=0.45)
parts = [dict(name="cable", geo=dict(type="cyl", r=0.5, h=160, seg=48), **PE, pos=[-80, 0, 0.5], rot=[0, 90, 0])]
# data pulses = thin glowing rings sliding along the cable (+X)
SP, V = 7.0, 6.0
for k in range(9):
    x0 = -46 + k * SP
    parts.append(dict(name=f"ring{k}", geo=dict(type="cyl", r=0.53, h=0.32, seg=40), color=[0.0, 0.62, 0.85], pos=[x0, 0, 0.5], rot=[0, 90, 0]))
rocks = [(-9, 6, 1.1, 0.5), (7, 7.5, 0.8, 0.4), (-4.5, -4.5, 0.55, 0.3), (12, -3.2, 0.7, 0.35), (-16, -1.5, 0.9, 0.45), (3, 13, 1.3, 0.6), (-20, 11, 1.6, 0.7)]
for i, (x, y, r, h) in enumerate(rocks):
    parts.append(dict(name=f"rock{i}", geo=dict(type="sphere", r=r), color=[0.16, 0.15, 0.14], rough=0.85, pos=[x, y, 0.05], scale=[1.0, 0.85, h / r]))
# sand ripples: very low flat ellipses (subtle, premium)
for i in range(0):
    parts.append(dict(name=f"ripple{i}", geo=dict(type="cyl", r=1.0, h=0.04, seg=40), color=[0.74, 0.66, 0.50], rough=0.95, pos=[-14 + 6 * i, 3.5 - 2.6 * (i % 3), 0.0], scale=[5.5, 0.35, 1.0], rot=[0, 0, 18]))
# anchor (local: crown at origin, shank +Z); leans toward -Y (chain to the ship), dragged toward -Y
an_sub = [dict(geo=dict(type="cyl", r=0.20, h=5.2, seg=20)),
          dict(geo=dict(type="box", size=[2.6, 0.34, 0.34], bevel=0.06), pos=[0.95, 0, 0.75], rot=[0, -38, 0]),
          dict(geo=dict(type="box", size=[2.6, 0.34, 0.34], bevel=0.06), pos=[-0.95, 0, 0.75], rot=[0, 38, 0]),
          dict(geo=dict(type="extrude", shape=[[0, 0], [0.9, 0.15], [0.55, 1.1]], depth=0.16, bevel=0.03), pos=[1.85, 0.08, 1.35], rot=[90, 0, -15]),
          dict(geo=dict(type="extrude", shape=[[0, 0], [-0.9, 0.15], [-0.55, 1.1]], depth=0.16, bevel=0.03), pos=[-1.85, 0.08, 1.35], rot=[90, 0, 15]),
          dict(geo=dict(type="sphere", r=0.42), pos=[0, 0, 0.05]),
          dict(geo=dict(type="torus", r=0.36, tube=0.09), pos=[0, 0, 5.45], rot=[90, 0, 0]),
          dict(geo=dict(type="cyl", r=0.07, h=26, seg=8), pos=[0, 0, 5.75], rot=[-22, 0, 0], color=[0.30, 0.31, 0.33])]
parts.append(dict(name="anchor", geo=an_sub[0]["geo"], **IRON, pos=[0.4, 24.0, 0.35], rot=[62, 0, 0], sub=an_sub[1:]))
parts.append(dict(name="fault", geo=dict(type="sphere", r=0.75), color=[1.0, 0.16, 0.08], alpha=0.8, pos=[0.4, 0.2, 0.7]))
parts.append(dict(name="sand_puff", geo=dict(type="sphere", r=1.0), color=[0.5, 0.42, 0.3], alpha=0.3, rough=1.0, pos=[0.4, 1.6, 0.4], scale=[1.6, 1.0, 0.6]))
for p in parts: p["at"] = 0.0; p["fly"] = 0.0001
acts = []
for k in range(9):
    x0 = -46 + k * SP
    acts.append(dict(parts=[f"ring{k}"], ease="linear", move=[[0, [-V * D0, 0, 0]], [1, [V * (T - D0), 0, 0]]]))
    # light stops after the fault: rings fade out
    acts.append(dict(parts=[f"ring{k}"], emit=[[0, 1.1], [u(TC + 0.15), 1.1], [u(TC + 0.5), 0.0], [1, 0.0]]))
    acts.append(dict(parts=[f"ring{k}"], alpha=[[0, 1], [u(TC + 0.2), 1], [u(TC + 0.6), 0], [1, 0]]))
acts += [dict(parts=["anchor"], ease="sine", move=[[0, [0, 0, 0]], [u(F0 - 0.2), [0, 0, 0]], [u(TC), [0, -22.55, -0.05]], [u(TC + 0.25), [0, -22.75, 0.12], [-4, 0, 2]], [u(TC + 1.3), [0, -23.3, 0.25], [-6, 0, 3]], [1, [0, -23.3, 0.25], [-6, 0, 3]]]),
         dict(parts=["fault"], emit=[[0, 1.6], [1, 1.6]]),
         dict(parts=["fault"], alpha=[[0, 0], [u(TC), 0], [u(TC + 0.12), 0.75], [u(TC + 0.9), 0.35], [1, 0.3]]),
         dict(parts=["fault"], scale=[[0, [0.3, 0.3, 0.3]], [u(TC), [0.3, 0.3, 0.3]], [u(TC + 0.3), [1.2, 1.2, 1.2]], [1, [0.9, 0.9, 0.9]]]),
         dict(parts=["sand_puff"], alpha=[[0, 0], [u(F0 + 0.6), 0], [u(F0 + 1.2), 0.25], [u(TC + 0.6), 0.3], [1, 0.15]]),
         dict(parts=["sand_puff"], move=[[0, [0, 14, 0]], [u(F0 + 0.6), [0, 14, 0]], [u(TC), [0, -0.2, 0.2]], [1, [0, -0.6, 0.4]]], ease="sine"),
         dict(parts=["sand_puff"], scale=[[0, [1, 1, 1]], [u(TC), [1.4, 1.4, 1.2]], [1, [2.0, 1.8, 1.6]]], ease="sine")]
WIDE = [[9.0, -13.0, 8.0], [-2.0, 6.0, 0.0]]
cam = [[0, *WIDE], [u(D0), *WIDE], [u(F0), [8.6, -12.6, 7.8], [-1.0, 6.5, 0.0]],
       [u(F0 + 2.0), [8.2, -12.2, 7.6], [-0.5, 7.0, 0.2]], [u(F0 + 2.001), [6.2, -9.0, 6.4], [0.3, 1.2, 0.4]], [1, [5.8, -8.5, 6.0], [0.3, 1.1, 0.4]]]
obj = dict(_doc="hs_008 seabed: LW cable on a clean sandy seabed + dragging anchor fault (illustrative, generic); tools/obj_undersea_seabed.py",
           master_seconds=T, scene_t=B, bg=[0.07, 0.30, 0.38], env=0.55, lens=40, near=0.2, view_offset=0.08, hemi=0.5, shadow_extent=30,
           lights=[[[3, -4, 14], 1.45, [0.92, 0.98, 1.0]], [[-8, -6, 4], 0.7, [0.45, 0.8, 0.95]], [[4, 9, 5], 0.6, [0.6, 0.85, 0.9]]],
           floor=dict(z=0.0, color=[0.22, 0.175, 0.11], radius=90),
           timeline=dict(overshoot=1.2, float=0.0, float_cycles=1, pulse=0.0, shake=0.0),
           root=dict(rot_deg=[0, 0, 0]), parts=parts, actions=acts, camera=dict(keys=cam, ease="sine"), stage=dict(bloom=False, logdepth=True))
p = ROOT / "shotlib/objects/undersea_seabed.json"; p.write_text(json.dumps(obj, indent=1)); print(p, T, "TC", TC)
