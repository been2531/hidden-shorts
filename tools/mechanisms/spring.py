"""Coil spring: compress / extend along local Z (rest pose at scale_z = 1)."""
import math
import bpy
from mathutils import Vector


def build_spring(name="spring", radius=0.22, turns=8, height=1.6, wire=0.035, location=(0, 0, 0), rotation=(0, 0, 0)):
    n = max(32, int(turns * 24))
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = wire
    cu.bevel_resolution = 3
    cu.use_fill_caps = True
    sp = cu.splines.new("POLY")
    sp.points.add(n)
    for i in range(n + 1):
        t = i / n
        a = t * turns * 2 * math.pi
        sp.points[i].co = (radius * math.cos(a), radius * math.sin(a), t * height, 1.0)
    obj = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = rotation  # radians
    obj["hs_kind"] = "spring"
    obj["hs_rest_height"] = height
    try:
        import bpy
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.convert(target="MESH")
        obj = bpy.context.object
        obj["hs_kind"] = "spring"
        obj["hs_rest_height"] = height
    except Exception:
        pass
    return obj


def animate_spring(obj, f0, f1, compress=0.45, cycles=2):
    """Scale Z down to `compress * rest_z` and back, `cycles` times between frames f0..f1."""
    sx, sy, sz = obj.scale.x, obj.scale.y, obj.scale.z
    obj.scale = (sx, sy, sz)
    obj.keyframe_insert("scale", frame=f0)
    span = max(1, f1 - f0)
    for i in range(cycles):
        a = f0 + int((i + 0.5) / cycles * span)
        b = f0 + int((i + 1.0) / cycles * span)
        obj.scale = (sx, sy, sz * compress)
        obj.keyframe_insert("scale", frame=a)
        obj.scale = (sx, sy, sz)
        obj.keyframe_insert("scale", frame=b)
    _ease_fcurves(obj)


def _ease_fcurves(obj):
    ad = obj.animation_data
    if not ad or not ad.action:
        return
    fcs = getattr(ad.action, "fcurves", None)
    if fcs is None:
        try:
            fcs = [fc for l in ad.action.layers for s in l.strips for cb in s.channelbags for fc in cb.fcurves]
        except Exception:
            fcs = []
    for fc in fcs:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.easing = "EASE_IN_OUT"
