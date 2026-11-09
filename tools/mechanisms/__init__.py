"""Parametric mechanism pieces for the explode/assemble engine.

Each original module exposes build_* (create meshes) and animate_* (keyframe a
working beat) and is imported only inside Blender / bpy.

screw / pin / shell / tube / clip / bearing expose shotlib-style part dicts so
product generators can assemble a full object from our own library.
"""
from .spring import build_spring, animate_spring
from .gear import build_gear, build_gear_pair, animate_gears
from .ratchet import build_ratchet, animate_ratchet
from .hinge import build_hinge, animate_hinge
from .pin_tumbler import build_pin_tumbler, animate_pin_tumbler
from .screw import screw_parts, nut_part
from .pin import pin_part
from .shell import shell_parts
from .tube import tube_part
from .clip import clip_part
from .bearing import bearing_parts

__all__ = [
    "build_spring", "animate_spring",
    "build_gear", "build_gear_pair", "animate_gears",
    "build_ratchet", "animate_ratchet",
    "build_hinge", "animate_hinge",
    "build_pin_tumbler", "animate_pin_tumbler",
    "screw_parts", "nut_part", "pin_part", "shell_parts",
    "tube_part", "clip_part", "bearing_parts",
]
