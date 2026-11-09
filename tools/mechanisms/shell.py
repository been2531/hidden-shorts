"""Hollow housing / barrel / case: outer cylinder minus a smaller inner one
(represented as two stacked parts so the engine can explode them separately)."""
from __future__ import annotations


def shell_parts(name="shell", outer_r=0.6, inner_r=0.48, h=2.0, color=None,
                metal=0.15, rough=0.4, pos=None):
    color = list(color or [0.25, 0.32, 0.38])
    pos = list(pos or [0, 0, 0])
    mat = dict(color=color, metal=metal, rough=rough)
    return [
        dict(name=f"{name}_outer", geo=dict(type="cyl", r=outer_r, h=h, seg=40), **mat, pos=pos),
        dict(name=f"{name}_liner", geo=dict(type="cyl", r=inner_r, h=max(0.1, h - 0.08), seg=32),
             color=[c * 0.85 for c in color], metal=metal, rough=rough + 0.05,
             pos=[pos[0], pos[1], pos[2] + 0.04]),
    ]
