"""Parametric machine screw / bolt + matching nut. Returns shotlib-style part dicts
or bpy objects when called from the explode engine."""
from __future__ import annotations

import math


def screw_parts(name="screw", length=1.2, shaft_r=0.12, head_r=0.22, head_h=0.14,
                thread_pitch=0.08, color=None, metal=0.85, rough=0.28, pos=None):
    """Head (cyl) + shaft (cyl) + optional helix thread. Units whatever the parent uses."""
    color = list(color or [0.72, 0.74, 0.78])
    pos = list(pos or [0, 0, 0])
    mat = dict(color=color, metal=metal, rough=rough)
    turns = max(2, int(length / max(thread_pitch, 0.04)))
    return [
        dict(name=f"{name}_head", geo=dict(type="cyl", r=head_r, h=head_h, seg=24),
             **mat, pos=[pos[0], pos[1], pos[2] + length], explode=[0, 0, 0.6]),
        dict(name=f"{name}_shaft", geo=dict(type="cyl", r=shaft_r, h=length, seg=20),
             **mat, pos=pos, explode=[0, 0, 0.3]),
        dict(name=f"{name}_thread", geo=dict(type="helix", r=shaft_r + 0.02, wire=thread_pitch * 0.35,
                                            h=length * 0.92, turns=turns),
             **mat, pos=pos, explode=[0.4, 0, 0.2]),
    ]


def nut_part(name="nut", r=0.24, h=0.12, color=None, metal=0.85, rough=0.28, pos=None):
    color = list(color or [0.72, 0.74, 0.78])
    pos = list(pos or [0, 0, 0])
    hex_shape = [[round(r * math.cos(math.pi / 6 + i * math.pi / 3), 4),
                  round(r * math.sin(math.pi / 6 + i * math.pi / 3), 4)] for i in range(6)]
    return dict(name=name, geo=dict(type="extrude", shape=hex_shape, depth=h, bevel=0.01),
                color=color, metal=metal, rough=rough, pos=pos)
