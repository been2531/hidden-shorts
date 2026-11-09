"""Parametric mechanism pieces for the explode/assemble engine.

Each module exposes build_* (create meshes) and animate_* (keyframe a working beat).
Imported only inside Blender / bpy.
"""
from .spring import build_spring, animate_spring
from .gear import build_gear, build_gear_pair, animate_gears
from .ratchet import build_ratchet, animate_ratchet
from .hinge import build_hinge, animate_hinge
from .pin_tumbler import build_pin_tumbler, animate_pin_tumbler

__all__ = [
    "build_spring", "animate_spring",
    "build_gear", "build_gear_pair", "animate_gears",
    "build_ratchet", "animate_ratchet",
    "build_hinge", "animate_hinge",
    "build_pin_tumbler", "animate_pin_tumbler",
]
