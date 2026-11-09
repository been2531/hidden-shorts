"""Writes shotlib/objects/zipper.json: our own generic coil/tooth zipper (no brand).
Units = cm, chain runs along +Z, slider travels +Z. Tape width and tooth pitch follow a
typical jacket zipper (~4 mm pitch, ~28 mm overall width).
"""
import json, pathlib
T = 22.0
u = lambda t: round(t / T, 5)
TAPE = [0.18, 0.20, 0.24]
TOOTH = dict(color=[0.78, 0.80, 0.83], metal=0.85, rough=0.28)
SLIDER = dict(color=[0.72, 0.74, 0.78], metal=0.9, rough=0.22)
PULL = dict(color=[0.55, 0.36, 0.18], rough=0.45)
N, PITCH, Z0 = 18, 0.38, 0.5
CHAIN = N * PITCH

parts = [
 dict(name="tape_l", geo=dict(type="box", size=[0.85, 0.06, CHAIN + 1.2], bevel=0.01), color=TAPE, rough=0.7,
      pos=[-0.72, 0, Z0 + CHAIN / 2], explode=[-2.2, 0, 0], at=u(2.2), fly=u(0.8)),
 dict(name="tape_r", geo=dict(type="box", size=[0.85, 0.06, CHAIN + 1.2], bevel=0.01), color=TAPE, rough=0.7,
      pos=[0.72, 0, Z0 + CHAIN / 2], explode=[2.2, 0, 0], at=u(3.4), fly=u(0.8)),
]
for i in range(N):
    z = Z0 + i * PITCH
    # staggered so opposite teeth nest
    parts.append(dict(name=f"tooth_l{i}", geo=dict(type="box", size=[0.28, 0.16, 0.22], bevel=0.02), **TOOTH,
                      pos=[-0.20, 0, z], explode=[-1.1 - 0.04 * i, 0.15 * ((i % 3) - 1), 0], at=u(5.0 + i * 0.18), fly=u(0.45)))
    parts.append(dict(name=f"tooth_r{i}", geo=dict(type="box", size=[0.28, 0.16, 0.22], bevel=0.02), **TOOTH,
                      pos=[0.20, 0, z + PITCH * 0.45], explode=[1.1 + 0.04 * i, -0.15 * ((i % 3) - 1), 0], at=u(5.1 + i * 0.18), fly=u(0.45)))
parts += [
 dict(name="bottom_box", geo=dict(type="box", size=[0.62, 0.28, 0.42], bevel=0.05), **TOOTH,
      pos=[0, 0, Z0 - 0.15], explode=[0, -1.3, -0.4], at=u(12.2), fly=u(0.7)),
 dict(name="top_stop_l", geo=dict(type="box", size=[0.22, 0.18, 0.28], bevel=0.03), **TOOTH,
      pos=[-0.22, 0, Z0 + CHAIN + 0.15], explode=[-1.0, 0.4, 0.5], at=u(13.2), fly=u(0.6)),
 dict(name="top_stop_r", geo=dict(type="box", size=[0.22, 0.18, 0.28], bevel=0.03), **TOOTH,
      pos=[0.22, 0, Z0 + CHAIN + 0.15], explode=[1.0, 0.4, 0.5], at=u(13.6), fly=u(0.6)),
 dict(name="slider", geo=dict(type="box", size=[0.72, 0.42, 0.95], bevel=0.08), **SLIDER,
      pos=[0, 0, Z0 + 2.2], explode=[0, 2.0, 0.3], at=u(15.2), fly=u(0.85),
      sub=[dict(geo=dict(type="box", size=[0.22, 0.18, 0.55], bevel=0.03), pos=[0, 0.22, 0], **SLIDER)]),
 dict(name="pull", geo=dict(type="box", size=[0.32, 0.08, 1.35], bevel=0.03), **PULL,
      pos=[0, 0.55, Z0 + 1.55], explode=[0, 2.4, -0.2], at=u(16.4), fly=u(0.75),
      sub=[dict(geo=dict(type="torus", r=0.16, tube=0.035), pos=[0, 0, 0.72], **SLIDER)]),
]
WIDE = [[0.8, -9.5, 4.2], [0, 0, 4.0]]
obj = dict(_doc="generic zipper (tooth chain + slider), no brand; built by tools/obj_zipper.py; T=22s",
           master_seconds=T, bg=[0.90, 0.865, 0.80], env=0.75, lens=40,
           parts=parts, extras=[],
           camera=dict(keys=[[0, *WIDE], [1, *WIDE]], ease="sine"))
out = pathlib.Path(__file__).resolve().parents[1] / "shotlib/objects/zipper.json"
out.write_text(json.dumps(obj, indent=1)); print(out)
