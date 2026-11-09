"""Spur gear pair: mesh rotation with inverse tooth ratio."""
import math
import bpy
import bmesh
from mathutils import Matrix, Vector


def _gear_mesh(name, radius=0.6, teeth=12, tooth=None, height=0.18, hole=0.12):
    tooth = tooth if tooth is not None else 0.12 * radius
    ro, ri = radius, radius - tooth
    bm = bmesh.new()
    verts_outer = []
    n = teeth * 4
    for i in range(n):
        a = i / n * 2 * math.pi
        r = ro if (i % 4 in (1, 2)) else ri
        verts_outer.append(bm.verts.new((r * math.cos(a), r * math.sin(a), 0.0)))
    bm.verts.ensure_lookup_table()
    face = bm.faces.new(verts_outer)
    if hole:
        # punch a circular hole via inset + delete (approx) — keep a hub instead
        pass
    geom = bmesh.ops.extrude_face_region(bm, geom=[face])
    extruded = [v for v in geom["geom"] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=extruded, vec=(0, 0, height))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    if hole:
        # visual hub bore: inner cylinder boolean is heavy; leave solid with a smaller child bore skip
        obj["hs_hole"] = hole
    return obj


def build_gear(name="gear", radius=0.6, teeth=12, tooth=None, height=0.18, location=(0, 0, 0)):
    obj = _gear_mesh(name, radius, teeth, tooth, height)
    obj.location = location
    obj["hs_kind"] = "gear"
    obj["hs_teeth"] = teeth
    return obj


def build_gear_pair(name="gears", teeth_a=12, teeth_b=18, module=0.08, height=0.18, location=(0, 0, 0)):
    ra, rb = teeth_a * module / 2, teeth_b * module / 2
    a = build_gear(f"{name}_a", radius=ra, teeth=teeth_a, height=height, location=(location[0] - rb, location[1], location[2]))
    b = build_gear(f"{name}_b", radius=rb, teeth=teeth_b, height=height, location=(location[0] + ra, location[1], location[2]))
    # nudge so pitch circles touch
    gap = ra + rb
    a.location = (location[0] - gap * rb / (ra + rb), location[1], location[2])
    b.location = (location[0] + gap * ra / (ra + rb), location[1], location[2])
    a.location = (location[0] - rb, location[1], location[2])
    b.location = (location[0] + ra, location[1], location[2])
    return a, b


def animate_gears(gear_a, gear_b, f0, f1, turns=1.0):
    ta = int(gear_a.get("hs_teeth") or 12)
    tb = int(gear_b.get("hs_teeth") or 12)
    # ω_a / ω_b = -N_b / N_a  →  angle_b = -angle_a * ta / tb
    deg_a = turns * 360.0
    deg_b = -deg_a * ta / tb
    for obj, deg in ((gear_a, deg_a), (gear_b, deg_b)):
        obj.rotation_euler[2] = obj.rotation_euler[2]
        obj.keyframe_insert("rotation_euler", frame=f0, index=2)
        obj.rotation_euler[2] = obj.rotation_euler[2] + math.radians(deg)
        obj.keyframe_insert("rotation_euler", frame=f1, index=2)
        ad = obj.animation_data
        if ad and ad.action:
            fcs = getattr(ad.action, "fcurves", None) or []
            for fc in fcs:
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"
    return gear_a, gear_b
