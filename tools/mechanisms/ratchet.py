"""Ratchet wheel + pawl: stepwise click rotation with a dipping pawl."""
import math
import bpy
from .gear import build_gear


def build_ratchet(name="ratchet", teeth=10, radius=0.55, height=0.16, location=(0, 0, 0)):
    wheel = build_gear(f"{name}_wheel", radius=radius, teeth=teeth, height=height, location=location)
    wheel["hs_kind"] = "ratchet_wheel"
    wheel["hs_teeth"] = teeth
    # pawl: small lever that rests on the rim
    bpy.ops.mesh.primitive_cube_add(size=1, location=(location[0] + radius + 0.12, location[1], location[2] + height * 0.5))
    pawl = bpy.context.object
    pawl.name = f"{name}_pawl"
    pawl.scale = (0.28, 0.08, 0.08)
    bpy.ops.object.transform_apply(scale=True)
    pawl.location = (location[0] + radius + 0.05, location[1], location[2] + height * 0.5)
    pawl["hs_kind"] = "ratchet_pawl"
    return wheel, pawl


def animate_ratchet(wheel, pawl, f0, f1, clicks=4):
    teeth = int(wheel.get("hs_teeth") or 10)
    step = math.radians(360.0 / teeth)
    span = max(1, f1 - f0)
    wheel.rotation_euler[2] = wheel.rotation_euler[2]
    wheel.keyframe_insert("rotation_euler", frame=f0, index=2)
    rest = tuple(pawl.rotation_euler)
    pawl.keyframe_insert("rotation_euler", frame=f0, index=1)
    for i in range(clicks):
        t0 = f0 + int(i / clicks * span)
        t1 = f0 + int((i + 0.55) / clicks * span)
        t2 = f0 + int((i + 1) / clicks * span)
        wheel.rotation_euler[2] = wheel.rotation_euler[2] + step
        wheel.keyframe_insert("rotation_euler", frame=t2, index=2)
        pawl.rotation_euler[1] = rest[1] + math.radians(18)
        pawl.keyframe_insert("rotation_euler", frame=t1, index=1)
        pawl.rotation_euler[1] = rest[1]
        pawl.keyframe_insert("rotation_euler", frame=t2, index=1)
    return wheel, pawl
