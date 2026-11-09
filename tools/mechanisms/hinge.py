"""Door-style hinge: two leaves + a pin. animate_hinge swings leaf_b around the pin axis."""
import math
import bpy


def _box(name, size, location, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location, rotation=rotation)
    o = bpy.context.object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    return o


def build_hinge(name="hinge", length=1.2, width=0.45, thickness=0.06, knuckle=0.07, location=(0, 0, 0)):
    leaf_a = _box(f"{name}_leaf_a", (width, thickness, length), (location[0] - width * 0.5 - knuckle, location[1], location[2]))
    leaf_b = _box(f"{name}_leaf_b", (width, thickness, length), (location[0] + width * 0.5 + knuckle, location[1], location[2]))
    bpy.ops.mesh.primitive_cylinder_add(radius=knuckle, depth=length * 1.05, location=location)
    pin = bpy.context.object
    pin.name = f"{name}_pin"
    # parent leaf_b to an empty at the pin so rotation is around the hinge axis (Z)
    empty = bpy.data.objects.new(f"{name}_pivot", None)
    bpy.context.scene.collection.objects.link(empty)
    empty.location = location
    leaf_b.parent = empty
    leaf_b.matrix_parent_inverse = empty.matrix_world.inverted()
    empty["hs_kind"] = "hinge_pivot"
    leaf_a["hs_kind"] = "hinge_leaf"
    leaf_b["hs_kind"] = "hinge_leaf"
    pin["hs_kind"] = "hinge_pin"
    return leaf_a, leaf_b, pin, empty


def animate_hinge(pivot, f0, f1, angle_deg=70):
    """Swing the moving leaf out and back once during the working beat."""
    mid = (f0 + f1) // 2
    pivot.rotation_euler[2] = 0
    pivot.keyframe_insert("rotation_euler", frame=f0, index=2)
    pivot.rotation_euler[2] = math.radians(angle_deg)
    pivot.keyframe_insert("rotation_euler", frame=mid, index=2)
    pivot.rotation_euler[2] = 0
    pivot.keyframe_insert("rotation_euler", frame=f1, index=2)
    ad = pivot.animation_data
    if ad and ad.action:
        fcs = getattr(ad.action, "fcurves", None) or []
        for fc in fcs:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.easing = "EASE_IN_OUT"
    return pivot
