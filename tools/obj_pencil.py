"""Writes shotlib/objects/pencil.json: our own generic HB wood pencil (no brand).
Units = cm, axis +Z, tip at z=0. Typical proportions: ~18.5 cm long, ~7.5 mm hex (across flats).
"""
import json, math, pathlib
T = 20.0
u = lambda t: round(t / T, 5)
CEDAR = [0.72, 0.46, 0.22]
YELLOW = [0.93, 0.75, 0.12]
LEAD = [0.16, 0.16, 0.17]
PINK = [0.86, 0.48, 0.55]
CHROME = dict(color=[0.80, 0.82, 0.85], metal=1.0, rough=0.25)
HEX_R = 0.433   # circumradius of 7.5 mm AF hex
def hexagon(r, n=6):
    return [[round(r * math.cos(math.pi / 6 + i * 2 * math.pi / n), 4),
             round(r * math.sin(math.pi / 6 + i * 2 * math.pi / n), 4)] for i in range(n)]

parts = [
 dict(name="lead", geo=dict(type="cyl", r=0.10, h=16.4, seg=20), color=LEAD, rough=0.55,
      pos=[0, 0, 0.12], explode=[0, 0, -1.6], at=u(2.4), fly=u(0.9)),
 dict(name="wood_cone", geo=dict(type="lathe", pts=[[0.04, 0], [0.11, 0.15], [HEX_R, 2.05], [HEX_R - 0.02, 2.05], [0.09, 0.18], [0.0, 0.05]], seg=6),
      color=CEDAR, rough=0.55, pos=[0, 0, 0.15], explode=[1.4, 0.2, -0.4], at=u(4.4), fly=u(0.9)),
 dict(name="wood_shaft", geo=dict(type="extrude", shape=hexagon(HEX_R - 0.025), depth=13.4, bevel=0.01),
      color=CEDAR, rough=0.5, pos=[0, 0, 2.2], explode=[-1.5, 0.3, 0.2], at=u(6.2), fly=u(0.9)),
 dict(name="paint", geo=dict(type="extrude", shape=hexagon(HEX_R), depth=13.35, bevel=0.01),
      color=YELLOW, rough=0.4, pos=[0, 0, 2.22], explode=[1.6, -0.4, 0.3], at=u(8.0), fly=u(0.85)),
 dict(name="ferrule", geo=dict(type="cyl", r=0.41, h=1.35, seg=40), **CHROME,
      pos=[0, 0, 15.55], explode=[0.2, 1.5, 0.6], at=u(10.2), fly=u(0.8),
      sub=[dict(geo=dict(type="torus", r=0.415, tube=0.035), pos=[0, 0, 0.28], **CHROME),
           dict(geo=dict(type="torus", r=0.415, tube=0.035), pos=[0, 0, 1.05], **CHROME)]),
 dict(name="ferrule_rings", geo=dict(type="torus", r=0.42, tube=0.03), **CHROME,
      pos=[0, 0, 16.05], explode=[1.1, -0.2, 0.5], at=u(11.4), fly=u(0.7)),
 dict(name="eraser", geo=dict(type="cyl", r=0.36, h=1.15, seg=28), color=PINK, rough=0.65,
      pos=[0, 0, 16.88], explode=[0, 0, 1.5], at=u(13.0), fly=u(0.8)),
]
WIDE = [[1.2, -16.0, 10.0], [0, 0, 9.2]]
obj = dict(_doc="generic HB wood pencil, no brand; built by tools/obj_pencil.py; T=20s",
           master_seconds=T, bg=[0.90, 0.865, 0.80], env=0.75, lens=40,
           parts=parts, extras=[],
           camera=dict(keys=[[0, *WIDE], [u(18), *WIDE], [1, *WIDE]], ease="sine"))
out = pathlib.Path(__file__).resolve().parents[1] / "shotlib/objects/pencil.json"
out.write_text(json.dumps(obj, indent=1)); print(out)
