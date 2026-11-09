"""Writes shotlib/objects/watch.json: our own generic mechanical wristwatch (no brand).

Units = cm. Face toward the camera (-Y), 12 o'clock along +Z, thickness along Y.
Case ~40 mm, thickness ~11 mm — typical dress-watch proportions.
"""
import json, math, pathlib
T = 22.0
u = lambda t: round(t / T, 5)
STEEL = dict(color=[0.72, 0.74, 0.77], metal=0.92, rough=0.22)
GOLD = dict(color=[0.78, 0.62, 0.28], metal=0.85, rough=0.3)
CREAM_D = [0.93, 0.90, 0.82]
HAND = dict(color=[0.12, 0.12, 0.13], metal=0.4, rough=0.3)
# Cylinders are +Z locally; -90 X aims the axis along -Y (toward the camera).
FACE = [-90, 0, 0]

parts = [
 dict(name="case", geo=dict(type="cyl", r=2.05, h=0.72, seg=64), **STEEL,
      pos=[0, 0, 0], rot=FACE, explode=[0, 1.2, 0], at=u(2.2), fly=u(0.85),
      sub=[dict(geo=dict(type="torus", r=2.05, tube=0.08), pos=[0, 0, 0.08], **STEEL)]),
 dict(name="caseback", geo=dict(type="cyl", r=1.88, h=0.12, seg=48), **STEEL,
      pos=[0, 0.12, 0], rot=FACE, explode=[0, 1.8, 0], at=u(3.6), fly=u(0.75)),
 dict(name="dial", geo=dict(type="cyl", r=1.78, h=0.06, seg=48), color=CREAM_D, rough=0.45,
      pos=[0, -0.42, 0], rot=FACE, explode=[1.6, -0.3, 0.4], at=u(5.2), fly=u(0.8)),
 dict(name="crystal", geo=dict(type="cyl", r=1.82, h=0.10, seg=48),
      color=[0.85, 0.92, 0.95], alpha=0.28, rough=0.06, side="double",
      pos=[0, -0.62, 0], rot=FACE, explode=[0, -1.5, 0], at=u(6.6), fly=u(0.7)),
 dict(name="crown", geo=dict(type="cyl", r=0.18, h=0.32, seg=20), **GOLD,
      pos=[2.18, -0.32, 0], rot=[0, 90, 0], explode=[1.5, 0, 0.2], at=u(8.0), fly=u(0.65),
      sub=[dict(geo=dict(type="cyl", r=0.22, h=0.08, seg=16), pos=[0, 0, 0.18], **GOLD)]),
 dict(name="hour_hand", geo=dict(type="box", size=[0.14, 0.05, 0.72], bevel=0.01), **HAND,
      pos=[-0.22, -0.50, 0.22], rot=[0, -50, 0], explode=[-1.1, -0.5, 0.8], at=u(9.4), fly=u(0.6)),
 dict(name="minute_hand", geo=dict(type="box", size=[0.10, 0.05, 1.15], bevel=0.01), **HAND,
      pos=[0, -0.54, 0.48], explode=[1.2, -0.5, 0.9], at=u(10.4), fly=u(0.6)),
 dict(name="mainspring", geo=dict(type="helix", r=0.55, wire=0.04, h=0.22, turns=5), **GOLD,
      pos=[0, -0.08, 0], rot=FACE, explode=[-1.4, 0.3, -0.6], at=u(12.0), fly=u(0.75)),
 dict(name="gear_a", geo=dict(type="gear", r=0.62, teeth=14, tooth=0.08, h=0.10),
      color=[0.82, 0.66, 0.32], metal=0.7, rough=0.3,
      pos=[-0.45, -0.22, 0.08], rot=FACE, explode=[-1.1, -0.2, 1.0], at=u(13.6), fly=u(0.7)),
 dict(name="gear_b", geo=dict(type="gear", r=0.42, teeth=10, tooth=0.07, h=0.10),
      color=[0.82, 0.66, 0.32], metal=0.7, rough=0.3,
      pos=[0.55, -0.22, 0.08], rot=FACE, explode=[1.1, -0.2, 1.0], at=u(14.6), fly=u(0.7)),
]
for i in range(12):
    a = math.radians(i * 30)
    x, z = 1.52 * math.sin(a), 1.52 * math.cos(a)
    parts.append(dict(
        name=f"marker{i}",
        geo=dict(type="box", size=[0.08, 0.04, 0.22]), **GOLD,
        pos=[x, -0.48, z], rot=[0, i * 30, 0],
        explode=[0.6 * math.sin(a), -0.8, 0.6 * math.cos(a)],
        at=u(16.0 + (i % 4) * 0.15), fly=u(0.4),
    ))
WIDE = [[0.4, -7.2, 1.2], [0, -0.3, 0]]
obj = dict(
    _doc="generic mechanical wristwatch, no brand; built by tools/obj_watch.py; T=22s; face -Y, 12 o'clock +Z",
    master_seconds=T, bg=[0.90, 0.865, 0.80], env=0.75, lens=40,
    axis="z",
    parts=parts, extras=[],
    camera=dict(keys=[[0, *WIDE], [1, *WIDE]], ease="sine"),
)
out = pathlib.Path(__file__).resolve().parents[1] / "shotlib/objects/watch.json"
out.write_text(json.dumps(obj, indent=1))
print(out)
