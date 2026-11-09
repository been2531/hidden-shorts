"""Simple ball bearing: inner race, outer race, and a ring of balls (array)."""
from __future__ import annotations


def bearing_parts(name="bearing", outer_r=0.55, inner_r=0.22, width=0.22,
                  balls=8, ball_r=0.07, color=None, metal=0.9, rough=0.2, pos=None):
    color = list(color or [0.78, 0.80, 0.83])
    pos = list(pos or [0, 0, 0])
    mat = dict(color=color, metal=metal, rough=rough)
    mid_r = (outer_r + inner_r) * 0.5
    return [
        dict(name=f"{name}_outer", geo=dict(type="cyl", r=outer_r, h=width, seg=40), **mat, pos=pos),
        dict(name=f"{name}_inner", geo=dict(type="cyl", r=inner_r, h=width * 0.95, seg=28), **mat, pos=pos),
        dict(name=f"{name}_balls", geo=dict(type="array", count=balls, radius=mid_r,
                                           geo=dict(type="sphere", r=ball_r)),
             **mat, pos=[pos[0], pos[1], pos[2] + width * 0.5]),
    ]
