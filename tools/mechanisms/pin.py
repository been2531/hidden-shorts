"""Cylindrical pin / dowel used as an axle or alignment pin."""
from __future__ import annotations


def pin_part(name="pin", r=0.08, h=1.0, color=None, metal=0.6, rough=0.35, pos=None):
    color = list(color or [0.55, 0.56, 0.58])
    pos = list(pos or [0, 0, 0])
    return dict(name=name, geo=dict(type="cyl", r=r, h=h, seg=20),
                color=color, metal=metal, rough=rough, pos=pos)
