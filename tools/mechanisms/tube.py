"""Thin-walled tube / refill / barrel liner."""
from __future__ import annotations


def tube_part(name="tube", r=0.2, h=2.0, color=None, metal=0.1, rough=0.45, pos=None):
    color = list(color or [0.18, 0.42, 0.72])
    pos = list(pos or [0, 0, 0])
    return dict(name=name, geo=dict(type="cyl", r=r, h=h, seg=28),
                color=color, metal=metal, rough=rough, pos=pos)
