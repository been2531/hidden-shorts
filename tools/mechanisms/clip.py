"""Pocket clip / spring clip: thin bent strip approximated as a box + bend torus."""
from __future__ import annotations


def clip_part(name="clip", length=2.0, width=0.28, thick=0.06, color=None,
              metal=0.7, rough=0.3, pos=None):
    color = list(color or [0.55, 0.58, 0.62])
    pos = list(pos or [0, 0, 0])
    mat = dict(color=color, metal=metal, rough=rough)
    return dict(
        name=name,
        geo=dict(type="box", size=[width, thick, length], bevel=0.02),
        **mat, pos=pos,
        sub=[dict(geo=dict(type="torus", r=0.14, tube=thick * 0.55),
                  pos=[0, 0.10, length * 0.42], **mat)],
    )
