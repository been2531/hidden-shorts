"""Standalone Blender -P script: render one assembled-hook still from a JSON spec.

Invoked as: blender -b -noaudio -P tools/blender_hook_render.py -- spec.json
Does not import amp (Blender's Python is a separate interpreter).
"""
from __future__ import annotations

import json
import math
import os
import sys
import time

import bpy
from mathutils import Euler, Vector


def _argv_spec():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    path = argv[0] if argv else os.environ.get("HOOK_SPEC")
    if not path:
        raise SystemExit("blender_hook_render: missing spec.json")
    with open(path, "r") as fh:
        return json.load(fh)


def _set_input(sock, value):
    try:
        sock.default_value = value
    except Exception:
        pass


def _principled(name, color, metal=0.0, rough=0.4, clearcoat=0.0,
                clearcoat_rough=0.2, emit=None, emit_strength=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    col = tuple(float(c) for c in (color or [0.5, 0.5, 0.5]))[:3]
    _set_input(bsdf.inputs["Base Color"], (*col, 1.0))
    if "Roughness" in bsdf.inputs:
        _set_input(bsdf.inputs["Roughness"], float(rough if rough is not None else 0.4))
    if "Metallic" in bsdf.inputs:
        _set_input(bsdf.inputs["Metallic"], float(metal or 0.0))
    coat = float(clearcoat or 0.0)
    if coat and "Coat Weight" in bsdf.inputs:
        _set_input(bsdf.inputs["Coat Weight"], coat)
        if "Coat Roughness" in bsdf.inputs:
            _set_input(bsdf.inputs["Coat Roughness"], float(clearcoat_rough or 0.2))
    elif coat and "Clearcoat" in bsdf.inputs:
        _set_input(bsdf.inputs["Clearcoat"], coat)
    if emit and float(emit_strength or 0) > 0:
        ecol = tuple(float(c) for c in emit)[:3]
        if "Emission Color" in bsdf.inputs:
            _set_input(bsdf.inputs["Emission Color"], (*ecol, 1.0))
        elif "Emission" in bsdf.inputs:
            _set_input(bsdf.inputs["Emission"], (*ecol, 1.0))
        if "Emission Strength" in bsdf.inputs:
            _set_input(bsdf.inputs["Emission Strength"], float(emit_strength))
    a = 1.0 if alpha is None else float(alpha)
    if a < 0.999 and "Alpha" in bsdf.inputs:
        _set_input(bsdf.inputs["Alpha"], a)
        m.blend_method = "BLEND"
    return m


def _add_box(part):
    geo = part.get("geo") or {}
    size = [float(v) for v in (geo.get("size") or [1, 1, 1])]
    pos = Vector(part.get("pos") or [0, 0, 0])
    rot = [math.radians(float(v)) for v in (part.get("rot") or [0, 0, 0])]
    bpy.ops.mesh.primitive_cube_add(size=2, location=pos)
    obj = bpy.context.active_object
    obj.name = str(part.get("name") or "box")
    obj.scale = (size[0] / 2.0, size[1] / 2.0, size[2] / 2.0)
    obj.rotation_euler = Euler(rot, "XYZ")
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bev = float(geo.get("bevel") or 0)
    if bev > 0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = min(bev, min(size) / 2.0 - 1e-3)
        mod.segments = 3
        mod.limit_method = "ANGLE"
    return obj


def _add_cyl(part):
    geo = part.get("geo") or {}
    r = float(geo.get("r") or 0.5)
    h = float(geo.get("h") or 1.0)
    seg = int(geo.get("seg") or 24)
    pos = Vector(part.get("pos") or [0, 0, 0])
    rot = Euler([math.radians(float(v)) for v in (part.get("rot") or [0, 0, 0])], "XYZ")
    offset = rot.to_matrix() @ Vector((0.0, 0.0, h / 2.0))
    bpy.ops.mesh.primitive_cylinder_add(
        radius=r, depth=h, vertices=max(8, seg), location=pos + offset,
    )
    obj = bpy.context.active_object
    obj.name = str(part.get("name") or "cyl")
    obj.rotation_euler = rot
    return obj


def _add_part(part):
    geo = part.get("geo") or {}
    typ = geo.get("type")
    if typ == "box":
        obj = _add_box(part)
    elif typ == "cyl":
        obj = _add_cyl(part)
    else:
        return None
    mat = _principled(
        str(part.get("name") or "mat"),
        part.get("color"),
        metal=part.get("metal"),
        rough=part.get("rough"),
        clearcoat=part.get("clearcoat"),
        clearcoat_rough=part.get("clearcoat_rough"),
        emit=part.get("emit"),
        emit_strength=part.get("emitStrength") or part.get("emit_strength"),
        alpha=part.get("alpha"),
    )
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)
    return obj


def _look_at(cam, pos, center, lens_mm, tilt):
    cam.location = Vector(pos)
    direction = (Vector(center) - Vector(pos)).normalized()
    # Camera looks along local -Z; local Y is up. World is Z-up.
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = float(lens_mm)
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_height = 36.0
    cam.data.clip_start = 0.05
    cam.data.clip_end = 2000.0
    if tilt:
        fov = 2.0 * math.atan(18.0 / max(float(lens_mm), 1.0))
        extra = -math.atan(0.28 * math.tan(fov / 2.0))
        cam.rotation_euler.rotate_axis("X", extra)


def main():
    spec = _argv_spec()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    try:
        scene.render.engine = "BLENDER_EEVEE"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    try:
        if "BLENDER_EEVEE" in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys():
            scene.render.engine = "BLENDER_EEVEE"
    except Exception:
        pass

    out = spec["out"]
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    scene.render.resolution_x = int(spec.get("width") or 1080)
    scene.render.resolution_y = int(spec.get("height") or 1920)
    scene.render.resolution_percentage = 100
    scene.render.filepath = out
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 92
    scene.render.threads_mode = "FIXED"
    scene.render.threads = int(spec.get("threads") or 2)
    scene.render.film_transparent = False
    scene.render.use_persistent_data = False

    cream = tuple(float(c) for c in (spec.get("cream") or [0.957, 0.937, 0.894]))[:3]
    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputWorld")
    mix = nt.nodes.new("ShaderNodeMixShader")
    lp = nt.nodes.new("ShaderNodeLightPath")
    cream_bg = nt.nodes.new("ShaderNodeBackground")
    _set_input(cream_bg.inputs["Color"], (*cream, 1.0))
    _set_input(cream_bg.inputs["Strength"], 1.0)
    env_bg = nt.nodes.new("ShaderNodeBackground")
    hdri = spec.get("hdri") or ""
    if hdri and os.path.isfile(hdri):
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(hdri)
        nt.links.new(env.outputs["Color"], env_bg.inputs["Color"])
        _set_input(env_bg.inputs["Strength"], 0.72)
    else:
        _set_input(env_bg.inputs["Color"], (*cream, 1.0))
        _set_input(env_bg.inputs["Strength"], float(spec.get("hemi") or 0.5))
    # Fac=1 (camera ray) -> cream; Fac=0 -> HDRI lighting only
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(env_bg.outputs["Background"], mix.inputs[1])
    nt.links.new(cream_bg.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out_n.inputs["Surface"])

    n_parts = 0
    for i, part in enumerate(spec.get("parts") or []):
        part = dict(part)
        part.setdefault("name", f"p{i}")
        obj = _add_part(part)
        if obj is not None:
            n_parts += 1
            if obj.name not in scene.collection.objects:
                try:
                    scene.collection.objects.link(obj)
                except RuntimeError:
                    pass

    # Seamless cream card behind the pack, facing the camera.
    bpy.ops.mesh.primitive_plane_add(size=400, location=(0.0, 80.0, 0.0))
    card = bpy.context.active_object
    card.name = "cream_card"
    card.rotation_euler = (math.radians(90), 0.0, 0.0)
    cm = bpy.data.materials.new("CreamCard")
    cm.use_nodes = True
    nt = cm.node_tree
    nt.nodes.clear()
    out_m = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    _set_input(em.inputs["Color"], (*cream, 1.0))
    _set_input(em.inputs["Strength"], 1.0)
    nt.links.new(em.outputs["Emission"], out_m.inputs["Surface"])
    if card.data.materials:
        card.data.materials[0] = cm
    else:
        card.data.materials.append(cm)

    cam_data = bpy.data.cameras.new("HookCam")
    cam = bpy.data.objects.new("HookCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cspec = spec.get("camera") or {}
    _look_at(
        cam,
        cspec.get("pos") or [0, -12, 2],
        cspec.get("center") or [0, 0, 1.5],
        spec.get("lens") or 40,
        cspec.get("tilt", True),
    )

    for i, light in enumerate(spec.get("lights") or []):
        if not light:
            continue
        loc = light[0] if isinstance(light[0], (list, tuple)) else [8, -10, 16]
        energy = float(light[1]) if len(light) > 1 else 2.0
        color = tuple(float(c) for c in (light[2] if len(light) > 2 else [1, 1, 1]))[:3]
        lamp = bpy.data.lights.new(f"L{i}", type="SUN")
        lamp.energy = energy
        lamp.color = color
        lamp.angle = math.radians(8)
        ob = bpy.data.objects.new(f"L{i}", lamp)
        ob.location = Vector(loc)
        direction = Vector((0, 0, 1.5)) - Vector(loc)
        if direction.length > 1e-6:
            ob.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(ob)

    ee = scene.eevee
    samples = int(spec.get("samples") or 8)
    if hasattr(ee, "taa_render_samples"):
        ee.taa_render_samples = samples
    if hasattr(ee, "use_gtao"):
        ee.use_gtao = True
    if hasattr(ee, "use_bloom"):
        ee.use_bloom = True
        ee.bloom_threshold = 1.05
        ee.bloom_intensity = 0.06
    if hasattr(ee, "use_ssr"):
        ee.use_ssr = True
    if hasattr(ee, "use_shadows"):
        ee.use_shadows = True

    try:
        items = bpy.types.ColorManagedViewSettings.bl_rna.properties["view_transform"].enum_items.keys()
        scene.view_settings.view_transform = "Filmic" if "Filmic" in items else "AgX"
    except Exception:
        pass
    scene.view_settings.look = "None"

    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    elapsed = time.time() - t0
    meta = os.path.splitext(out)[0] + ".time.txt"
    with open(meta, "w") as fh:
        fh.write(f"{elapsed:.4f}\nengine={scene.render.engine}\nparts={n_parts}\n")
    print(f"BLENDER_HOOK_S={elapsed:.4f} engine={scene.render.engine} parts={n_parts} out={out}")


if __name__ == "__main__":
    main()
