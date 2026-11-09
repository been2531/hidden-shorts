"""Pin-tumbler stack: brass key pins, steel drivers, springs. Used by padlock working-motion."""
import math
import bpy
from .spring import build_spring, animate_spring


def _cyl(name, radius, height, location, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=height, location=location, rotation=rotation)
    o = bpy.context.object
    o.name = name
    return o


def build_pin_tumbler(name="tumbler", pins=4, location=(0, 0, 0), spacing=0.42,
                      key_lengths=None, lift=0.28):
    """Pins point +Z. Shear line sits at z = location.z + 0.7. Returns dict of parts."""
    key_lengths = key_lengths or [0.34, 0.22, 0.40, 0.28][:pins]
    driver_h = 0.32
    parts = {"key_pins": [], "drivers": [], "springs": [], "lifts": []}
    shear_z = location[2] + 0.7
    for i in range(pins):
        x = location[0] + (i - (pins - 1) / 2) * spacing
        y, z0 = location[1], location[2]
        lk = key_lengths[i]
        # key pin sits below the shear line; lift raises the split onto it
        kp_z = z0 + lk / 2
        dp_z = z0 + lk + driver_h / 2 + 0.01
        sp_z = z0 + lk + driver_h + 0.28
        kp = _cyl(f"{name}_kpin{i}", 0.09, lk, (x, y, kp_z))
        dp = _cyl(f"{name}_dpin{i}", 0.09, driver_h, (x, y, dp_z))
        sp = build_spring(f"{name}_spring{i}", radius=0.07, turns=6, height=0.36, wire=0.018, location=(x, y, sp_z))
        need = (shear_z - (z0 + lk))  # how far to lift so split hits shear
        parts["key_pins"].append(kp)
        parts["drivers"].append(dp)
        parts["springs"].append(sp)
        parts["lifts"].append(need)
        kp["hs_kind"] = "key_pin"
        dp["hs_kind"] = "driver_pin"
    parts["shear_z"] = shear_z
    parts["name"] = name
    return parts


def animate_pin_tumbler(parts, f0, f1):
    """Lift every stack so the split lands on the shear line, hold, then drop."""
    mid_a = f0 + int((f1 - f0) * 0.4)
    mid_b = f0 + int((f1 - f0) * 0.7)
    for kp, dp, sp, lift in zip(parts["key_pins"], parts["drivers"], parts["springs"], parts["lifts"]):
        for obj in (kp, dp):
            rest = obj.location.copy()
            obj.keyframe_insert("location", frame=f0)
            obj.location = (rest.x, rest.y, rest.z + lift)
            obj.keyframe_insert("location", frame=mid_a)
            obj.keyframe_insert("location", frame=mid_b)
            obj.location = rest
            obj.keyframe_insert("location", frame=f1)
        animate_spring(sp, f0, f1, compress=0.55, cycles=1)
    return parts
