"""Standalone Blender -P script: hook still + optional thumbnail still.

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
from mathutils import Euler, Quaternion, Vector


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


def _link(scene, obj):
    if obj.name not in scene.collection.objects:
        try:
            scene.collection.objects.link(obj)
        except RuntimeError:
            pass
    return obj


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


def _satin_body(name, color):
    """Smooth satin paint: gentle clearcoat, no sparkle flake / bump noise."""
    return _principled(name, color, metal=0.28, rough=0.34, clearcoat=0.62, clearcoat_rough=0.18)


def _emission_add(name, color, strength, alpha):
    """Additive emission halo (not a solid plastic sphere)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    col = tuple(float(c) for c in color)[:3]
    _set_input(em.inputs["Color"], (*col, 1.0))
    _set_input(em.inputs["Strength"], float(strength))
    # Fac: 0 = emission, 1 = transparent
    mix.inputs[0].default_value = max(0.0, min(1.0, 1.0 - float(alpha)))
    nt.links.new(em.outputs[0], mix.inputs[1])
    nt.links.new(tr.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out_n.inputs["Surface"])
    try:
        m.blend_method = "BLEND"
    except Exception:
        pass
    try:
        m.shadow_method = "NONE"
    except Exception:
        pass
    return m


def _ghost_glass(name):
    """Clear transmissive glass with dark fresnel edges, not milky fog."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    face = nt.nodes.new("ShaderNodeBsdfPrincipled")
    rim = nt.nodes.new("ShaderNodeBsdfPrincipled")
    layer = nt.nodes.new("ShaderNodeLayerWeight")
    mix = nt.nodes.new("ShaderNodeMixShader")

    def _glass_inputs(bsdf, color, trans, alpha, rough, ior):
        _set_input(bsdf.inputs["Base Color"], (*color, 1.0))
        if "Roughness" in bsdf.inputs:
            _set_input(bsdf.inputs["Roughness"], rough)
        if "Metallic" in bsdf.inputs:
            _set_input(bsdf.inputs["Metallic"], 0.0)
        if "Transmission Weight" in bsdf.inputs:
            _set_input(bsdf.inputs["Transmission Weight"], trans)
        elif "Transmission" in bsdf.inputs:
            _set_input(bsdf.inputs["Transmission"], trans)
        if "IOR" in bsdf.inputs:
            _set_input(bsdf.inputs["IOR"], ior)
        if "Alpha" in bsdf.inputs:
            _set_input(bsdf.inputs["Alpha"], alpha)

    _glass_inputs(face, (0.90, 0.94, 0.97), 0.96, 0.10, 0.035, 1.45)
    _glass_inputs(rim, (0.035, 0.042, 0.050), 0.18, 0.84, 0.08, 1.52)
    if "Blend" in layer.inputs:
        _set_input(layer.inputs["Blend"], 0.42)
    # Fac 0 = rim (grazing), 1 = clear face. LayerWeight Facing is 1 on-axis.
    nt.links.new(rim.outputs[0], mix.inputs[1])
    nt.links.new(face.outputs[0], mix.inputs[2])
    facing = layer.outputs["Facing"] if "Facing" in layer.outputs else layer.outputs[1]
    nt.links.new(facing, mix.inputs[0])
    nt.links.new(mix.outputs[0], out_n.inputs["Surface"])
    try:
        m.blend_method = "BLEND"
        m.use_screen_refraction = True
        m.refraction_depth = 0.45
    except Exception:
        pass
    return m


def _add_cyclorama(scene, cream, floor_z):
    """One-piece studio cove: floor curves into the backdrop so there is no horizon seam."""
    radius = 64.0
    floor_len = 160.0
    cove_y0 = 14.0
    width = 320.0
    wall_h = 220.0
    segs = 28
    profile = [(-floor_len, floor_z), (cove_y0, floor_z)]
    for i in range(1, segs + 1):
        a = (math.pi / 2.0) * (i / segs)
        profile.append((cove_y0 + radius * math.sin(a), floor_z + radius * (1.0 - math.cos(a))))
    profile.append((cove_y0 + radius, floor_z + radius + wall_h))
    xs = (-width * 0.5, width * 0.5)
    verts = []
    for y, z in profile:
        verts.append((xs[0], y, z))
        verts.append((xs[1], y, z))
    faces = []
    for i in range(len(profile) - 1):
        a = i * 2
        faces.append((a, a + 1, a + 3, a + 2))
    mesh = bpy.data.meshes.new("cyclorama")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    try:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    except Exception:
        pass
    obj = bpy.data.objects.new("cyclorama", mesh)
    scene.collection.objects.link(obj)
    # One-piece shadeless cream: a lit principled cove goes gray and
    # cream_key then punches holes in glass. Emission has no horizon seam
    # because the floor, cove, and wall share this single material.
    mat = bpy.data.materials.new("CycCream")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    _set_input(em.inputs["Color"], (*tuple(float(c) for c in cream[:3]), 1.0))
    _set_input(em.inputs["Strength"], 1.0)
    nt.links.new(em.outputs[0], out_n.inputs["Surface"])
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)
    for attr, val in (("visible_shadow", False), ("visible_diffuse", False),
                      ("visible_glossy", False), ("visible_transmission", False)):
        if hasattr(obj, attr):
            try:
                setattr(obj, attr, val)
            except Exception:
                pass
    return obj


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
    bev = float(geo.get("bevel") or 0) or min(size) * 0.04
    if bev > 0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = min(bev, min(size) / 2.0 - 1e-3)
        mod.segments = 4
        mod.limit_method = "ANGLE"
    return obj


def _add_cyl(part):
    geo = part.get("geo") or {}
    r = float(geo.get("r") or 0.5)
    h = float(geo.get("h") or 1.0)
    seg = int(geo.get("seg") or 24)
    pos = Vector(part.get("pos") or [0, 0, 0])
    rot = Euler([math.radians(float(v)) for v in (part.get("rot") or [0, 0, 0])], "XYZ")
    name = str(part.get("name") or "")
    # Cells are authored as centered stacks (buildLiIonCell). Generic cyl
    # parts (LEDs) keep the Three.js +h/2 origin shift.
    if name.startswith("cell"):
        offset = Vector((0.0, 0.0, 0.0))
    else:
        offset = rot.to_matrix() @ Vector((0.0, 0.0, h / 2.0))
    bpy.ops.mesh.primitive_cylinder_add(
        radius=r, depth=h, vertices=max(8, seg), location=pos + offset,
    )
    obj = bpy.context.active_object
    obj.name = str(part.get("name") or "cyl")
    obj.rotation_euler = rot
    return obj


def _add_part(part, shell_names):
    geo = part.get("geo") or {}
    typ = geo.get("type")
    if typ == "box":
        obj = _add_box(part)
    elif typ == "cyl":
        obj = _add_cyl(part)
    else:
        return None
    name = str(part.get("name") or "p")
    obj.name = name
    if name in shell_names or name.startswith("handle") or name in {"housing", "foot", "top_deck", "latch"}:
        mat = _satin_body(name + "_mat", part.get("color") or [0.07, 0.075, 0.08])
    elif name.startswith("cell"):
        mat = _principled(name + "_mat", [0.03, 0.05, 0.16], metal=0.14, rough=0.40)
    elif name == "led_window" or name.endswith("_window"):
        mat = _principled(name + "_mat", [0.035, 0.038, 0.042], metal=0.22, rough=0.12,
                          clearcoat=0.9, clearcoat_rough=0.06)
    elif name.startswith("led"):
        mat = _principled(name + "_mat", part.get("color") or [0.18, 0.78, 0.42],
                          metal=0.05, rough=0.16, emit=[0.20, 1.0, 0.38], emit_strength=2.4)
    else:
        mat = _principled(
            name + "_mat", part.get("color"),
            metal=part.get("metal"), rough=part.get("rough"),
            clearcoat=part.get("clearcoat"), clearcoat_rough=part.get("clearcoat_rough"),
            emit=part.get("emit"), emit_strength=part.get("emitStrength") or part.get("emit_strength"),
            alpha=part.get("alpha"),
        )
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)
    obj.pass_index = 1 if name.startswith("cell") else 0
    if name.startswith("cell") and typ == "cyl":
        h = float((part.get("geo") or {}).get("h") or 6.5)
        r = float((part.get("geo") or {}).get("r") or 0.9)
        bpy.ops.mesh.primitive_cylinder_add(
            radius=r * 0.72, depth=max(0.14, h * 0.035),
            location=Vector(part.get("pos") or [0, 0, 0]) + Vector((0, 0, h / 2.0 + 0.05)),
        )
        cap = bpy.context.active_object
        cap.name = name + "_cap"
        cm = _principled(name + "_cap", [0.78, 0.80, 0.82], metal=0.86, rough=0.2)
        cap.data.materials.append(cm)
        cap.pass_index = 1
    return obj


def _look_at(cam, pos, center, lens_mm, tilt):
    cam.location = Vector(pos)
    direction = (Vector(center) - Vector(pos)).normalized()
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


def _undo_gltf_yup_import(imported):
    """Undo Blender's glTF Y-up -> Z-up conversion.

    Three.js writes the Z-up assembly transforms as-is. The Blender importer
    then maps (x, y, z) -> (x, -z, y). A -90 deg X rotation about the origin
    restores the Three.js world that the exported hook_camera lives in.
    """
    if not imported:
        return 0
    imported_set = set(imported)
    roots = [o for o in imported if o.parent not in imported_set]
    fix = Euler((-math.pi / 2.0, 0.0, 0.0), "XYZ").to_matrix().to_4x4()
    for obj in roots:
        obj.matrix_world = fix @ obj.matrix_world
    print(f"GLTF_YUP_UNDO roots={len(roots)}")
    return len(roots)


def _apply_framer_camera(cam, cspec, default_lens=40):
    """Apply the exported Three.js framer camera exactly (9:16 vertical sensor)."""
    pos = cspec.get("pos") or [0, -12, 2]
    target = cspec.get("target") or cspec.get("look") or cspec.get("center") or [0, 0, 1.5]
    lens = cspec.get("lens_mm") or cspec.get("lens") or default_lens
    cam.location = Vector(pos)
    quat = cspec.get("quat")
    if quat and len(quat) >= 4:
        # Three.js quaternion.toArray() is (x, y, z, w).
        cam.rotation_mode = "QUATERNION"
        cam.rotation_quaternion = Quaternion((quat[3], quat[0], quat[1], quat[2]))
    else:
        cam.rotation_mode = "XYZ"
        _look_at(cam, pos, target, lens, bool(cspec.get("tilt")))
    cam.data.lens = float(lens)
    fit = str(cspec.get("sensor_fit") or "VERTICAL").upper()
    cam.data.sensor_fit = fit if fit in {"VERTICAL", "HORIZONTAL", "AUTO"} else "VERTICAL"
    cam.data.sensor_height = float(cspec.get("sensor_height") or 36.0)
    if cspec.get("sensor_width"):
        cam.data.sensor_width = float(cspec["sensor_width"])
    cam.data.clip_start = 0.05
    cam.data.clip_end = 2000.0


def _camera_equals_framer(cam, cspec, eps_pos=0.05, eps_lens=0.15):
    """Pre-render check: Blender camera matches the exported framer camera."""
    if not cspec or not cspec.get("pos"):
        return False, "framer camera missing pos"
    want_pos = Vector(cspec["pos"])
    dpos = (cam.location - want_pos).length
    if dpos > eps_pos:
        return False, f"pos delta {dpos:.4f} > {eps_pos}"
    want_lens = float(cspec.get("lens_mm") or cspec.get("lens") or cam.data.lens)
    if abs(float(cam.data.lens) - want_lens) > eps_lens:
        return False, f"lens {cam.data.lens:.3f} != {want_lens:.3f}"
    want_fit = str(cspec.get("sensor_fit") or "VERTICAL").upper()
    got_fit = str(cam.data.sensor_fit).upper()
    if got_fit != want_fit:
        return False, f"sensor_fit {got_fit} != {want_fit}"
    want_h = float(cspec.get("sensor_height") or 36.0)
    if abs(float(cam.data.sensor_height) - want_h) > 0.05:
        return False, f"sensor_height {cam.data.sensor_height} != {want_h}"
    return True, "ok"


def _add_area(scene, name, loc, size, energy, color, target, shadows=True):
    lamp = bpy.data.lights.new(name, type="AREA")
    lamp.shape = "RECTANGLE"
    lamp.size = size[0]
    lamp.size_y = size[1]
    lamp.energy = energy
    lamp.color = color
    if hasattr(lamp, "use_shadow"):
        lamp.use_shadow = bool(shadows)
    if hasattr(lamp, "use_contact_shadow"):
        lamp.use_contact_shadow = bool(shadows)
        lamp.contact_shadow_distance = 2.5
        lamp.contact_shadow_thickness = 0.22
    ob = bpy.data.objects.new(name, lamp)
    ob.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    if direction.length > 1e-6:
        ob.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(ob)
    return ob


def _add_downtube_details(scene, label_map=""):
    """Keyed lock, charge port + rubber cap, mount rail, base contacts, generic label."""
    steel = _principled("LockSteel", [0.62, 0.63, 0.65], metal=0.88, rough=0.22)
    brass = _principled("LockBrass", [0.62, 0.48, 0.18], metal=0.9, rough=0.28)
    rubber = _principled("PortRubber", [0.04, 0.04, 0.045], metal=0.02, rough=0.72)
    gold = _principled("ContactGold", [0.83, 0.68, 0.28], metal=0.95, rough=0.18)
    nick = _principled("RailNickel", [0.55, 0.56, 0.58], metal=0.86, rough=0.3)

    def mesh(obj, mat):
        if obj.data.materials:
            obj.data.materials[0] = mat
        else:
            obj.data.materials.append(mat)
        return _link(scene, obj)

    # Key cylinder on the front-right of the LED window (camera looks +Y from -Y).
    bpy.ops.mesh.primitive_cylinder_add(radius=0.58, depth=0.72, location=(3.45, -4.58, 10.15),
                                        rotation=(math.radians(90), 0, 0))
    mesh(bpy.context.active_object, brass)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.28, depth=0.22, location=(3.45, -4.98, 10.15),
                                        rotation=(math.radians(90), 0, 0))
    mesh(bpy.context.active_object, steel)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(3.45, -5.10, 10.15))
    slot = bpy.context.active_object
    slot.scale = (0.07, 0.08, 0.28)
    mesh(slot, _principled("KeySlot", [0.02, 0.02, 0.02], rough=0.6))

    # Charge port with a flipped-up rubber cap, front-left below the LED window.
    bpy.ops.mesh.primitive_cylinder_add(radius=0.62, depth=0.42, location=(-3.35, -4.58, 8.05),
                                        rotation=(math.radians(90), 0, 0))
    mesh(bpy.context.active_object, steel)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.34, depth=0.26, location=(-3.35, -4.82, 8.05),
                                        rotation=(math.radians(90), 0, 0))
    mesh(bpy.context.active_object, _principled("PortHole", [0.03, 0.03, 0.03], rough=0.55))
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-3.35, -4.88, 8.72))
    cap = bpy.context.active_object
    cap.scale = (0.88, 0.18, 0.82)
    cap.rotation_euler = (math.radians(-55), 0, 0)
    mesh(cap, _principled("PortCap", [0.10, 0.055, 0.04], metal=0.02, rough=0.68))

    # Mounting rails on the back (+Y).
    for x in (-2.35, 2.35):
        bpy.ops.mesh.primitive_cube_add(size=2, location=(x, 4.62, -1.0))
        rail = bpy.context.active_object
        rail.scale = (0.28, 0.16, 9.4)
        bev = rail.modifiers.new("Bevel", "BEVEL")
        bev.width = 0.05
        bev.segments = 2
        mesh(rail, nick)

    # Foot contacts live on the authored contact0/contact1 parts (front of
    # the foot). Extra pads here read as floating once the shell is ghosted.

    # Phillips-ish screw heads on the handle.
    for x in (-2.6, 2.6):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.16, depth=0.08, location=(x, -1.35, 16.25))
        mesh(bpy.context.active_object, steel)

    # Generic warning plate on the front face (no brand). A plane keeps UVs readable.
    bpy.ops.mesh.primitive_plane_add(size=2, location=(0.0, -4.58, -6.05),
                                     rotation=(math.radians(90), 0, 0))
    plate = bpy.context.active_object
    plate.scale = (1.85, 1.08, 1.0)
    lab = _principled("SpecLabel", [0.12, 0.12, 0.13], metal=0.04, rough=0.5)
    if label_map and os.path.isfile(label_map):
        img = bpy.data.images.load(label_map)
        nt = lab.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        if hasattr(tex, "extension"):
            tex.extension = "EXTEND"
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    mesh(plate, lab)


def _setup_world(scene, cream, hdri, hemi):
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
    if hdri and os.path.isfile(hdri):
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(hdri)
        nt.links.new(env.outputs["Color"], env_bg.inputs["Color"])
        _set_input(env_bg.inputs["Strength"], 0.42)
    else:
        _set_input(env_bg.inputs["Color"], (*cream, 1.0))
        _set_input(env_bg.inputs["Strength"], float(hemi or 0.45))
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(env_bg.outputs["Background"], mix.inputs[1])
    nt.links.new(cream_bg.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out_n.inputs["Surface"])


def _enable_bloom(scene, threshold=0.28, size=8, mix=0.32):
    """EEVEE Next dropped ee.use_bloom; drive a compositor Glare node."""
    scene.use_nodes = True
    scene.render.use_compositing = True
    tree = scene.node_tree
    tree.nodes.clear()
    rl = tree.nodes.new("CompositorNodeRLayers")
    glare = tree.nodes.new("CompositorNodeGlare")
    for kind in ("BLOOM", "FOG_GLOW"):
        try:
            glare.glare_type = kind
            break
        except Exception:
            continue
    for attr, val in (("threshold", float(threshold)), ("mix", float(mix)), ("size", int(size))):
        if hasattr(glare, attr):
            try:
                setattr(glare, attr, val)
            except Exception:
                pass
    for sock, val in (("Threshold", float(threshold)), ("Mix", float(mix)), ("Size", float(size))):
        if sock in glare.inputs:
            try:
                glare.inputs[sock].default_value = val
            except Exception:
                pass
    comp = tree.nodes.new("CompositorNodeComposite")
    tree.links.new(rl.outputs["Image"], glare.inputs["Image"])
    tree.links.new(glare.outputs["Image"], comp.inputs["Image"])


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

    cream = tuple(float(c) for c in (spec.get("cream") or [0.957, 0.937, 0.894]))[:3]
    _setup_world(scene, cream, spec.get("hdri") or "", spec.get("hemi") or 0.48)

    shell_names = set()
    n_parts = 0
    cell_objs = []
    shell_objs = []
    min_z = 0.0
    assembly_gltf = spec.get("assembly_gltf") or ""
    if assembly_gltf and os.path.isfile(assembly_gltf):
        before = set(bpy.data.objects.keys())
        try:
            bpy.ops.import_scene.gltf(filepath=assembly_gltf)
        except Exception as exc:
            print("assembly_gltf import failed:", exc)
            assembly_gltf = ""
        if assembly_gltf:
            imported = [bpy.data.objects[k] for k in bpy.data.objects.keys() if k not in before]
            _undo_gltf_yup_import(imported)
            for obj in imported:
                _link(scene, obj)
                n_parts += 1
                name = (obj.name or "").lower()
                if name.startswith("cell") or ".cell" in name:
                    cell_objs.append(obj)
                if any(h in name for h in ("housing", "foot", "handle", "latch", "shell", "top_deck", "rail")):
                    shell_objs.append(obj)
                    shell_names.add(obj.name)
                try:
                    min_z = min(min_z, float(obj.bound_box[0][2] + obj.location.z))
                except Exception:
                    pass
            print(f"assembly_gltf imported objects={len(imported)} from {assembly_gltf}")
    if n_parts == 0:
      for i, part in enumerate(spec.get("parts") or []):
        part = dict(part)
        name = str(part.get("name") or f"p{i}")
        part["name"] = name
        if name in {"housing", "foot", "top_deck", "latch"} or name.startswith("handle"):
            shell_names.add(name)
        obj = _add_part(part, shell_names)
        if obj is None:
            continue
        n_parts += 1
        _link(scene, obj)
        if name.startswith("cell"):
            cell_objs.append(obj)
        if name in shell_names:
            shell_objs.append(obj)
        geo = part.get("geo") or {}
        pos = part.get("pos") or [0, 0, 0]
        if geo.get("type") == "box" and geo.get("size"):
            min_z = min(min_z, float(pos[2]) - float(geo["size"][2]) / 2.0)
        elif geo.get("type") == "cyl":
            min_z = min(min_z, float(pos[2]) - float(geo.get("h") or 1) / 2.0)

    if n_parts == 0 and spec.get("detail_kit") == "ebike_downtube":
        _add_downtube_details(scene, spec.get("label_map") or "")

    _add_cyclorama(scene, cream, min_z - 0.04)

    cam_data = bpy.data.cameras.new("HookCam")
    cam = bpy.data.objects.new("HookCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cspec = spec.get("camera") or {}
    target = cspec.get("target") or cspec.get("look") or cspec.get("center") or [0, 0, 1.5]
    _apply_framer_camera(cam, cspec, spec.get("lens") or 40)
    match_ok, match_why = _camera_equals_framer(cam, cspec)
    print(f"BLENDER_CAMERA_MATCH={str(match_ok).lower()} {match_why}")
    if not match_ok:
        raise SystemExit(f"blender camera != framer camera: {match_why}")

    # Overhead-front key: short soft contact pool, not a long rake.
    _add_area(scene, "Key", (5, -10, 90), (36, 30), 2800, (1.0, 0.97, 0.91), target, True)
    _add_area(scene, "Fill", (-38, -42, 22), (110, 88), 1450, (0.80, 0.85, 0.96), target, False)
    _add_area(scene, "Rim", (34, 58, 40), (18, 12), 2400, (0.90, 0.94, 1.0), target, False)
    _add_area(scene, "Spec", (9, -64, 34), (6.5, 4.2), 1700, (1.0, 0.99, 0.96), target, False)

    ee = scene.eevee
    samples = int(spec.get("samples") or 16)
    if hasattr(ee, "taa_render_samples"):
        ee.taa_render_samples = samples
    if hasattr(ee, "use_gtao"):
        ee.use_gtao = True
    if hasattr(ee, "gtao_distance"):
        ee.gtao_distance = 0.55
    if hasattr(ee, "use_bloom"):
        ee.use_bloom = True
        ee.bloom_threshold = 1.02
        ee.bloom_intensity = 0.08
    if hasattr(ee, "use_ssr"):
        ee.use_ssr = True
    if hasattr(ee, "use_ssr_refraction"):
        ee.use_ssr_refraction = True
    if hasattr(ee, "use_taa_reprojection"):
        ee.use_taa_reprojection = True
    # Smooth satin: temporal AA is EEVEE's denoise; also kill sparkle from
    # low-quality normals (the body used to read as grainy flake).
    if hasattr(scene.render, "use_high_quality_normals"):
        scene.render.use_high_quality_normals = True
    if hasattr(ee, "use_shadow_jitter_viewport"):
        ee.use_shadow_jitter_viewport = False
    if hasattr(ee, "use_shadows"):
        ee.use_shadows = True
    # Do not raytrace the HDRI sun — it casts a long rake that inflates
    # the hook bbox and fights the studio key's short contact shadow.
    if hasattr(ee, "use_raytracing"):
        ee.use_raytracing = False

    try:
        items = bpy.types.ColorManagedViewSettings.bl_rna.properties["view_transform"].enum_items.keys()
        scene.view_settings.view_transform = "Filmic" if "Filmic" in items else "AgX"
    except Exception:
        pass
    scene.view_settings.look = "None"
    try:
        scene.view_settings.exposure = 0.85
    except Exception:
        pass

    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    hook_s = time.time() - t0

    thumb_s = 0.0
    thumb_out = spec.get("thumb_out") or ""
    if thumb_out:
        # Reveal the stack through a glass-like shell; keep the foot readable
        # so base contacts stay seated instead of floating in cream.
        glass = _ghost_glass("GhostShell")
        foot_mat = _principled("GhostFoot", [0.08, 0.085, 0.09], metal=0.22, rough=0.38,
                               clearcoat=0.4, alpha=0.62)
        handle_mat = _principled("GhostHandle", [0.10, 0.11, 0.12], metal=0.18, rough=0.32,
                                  clearcoat=0.35, alpha=0.72)
        for obj in shell_objs:
            if obj.name == "foot":
                mat = foot_mat
            elif obj.name.startswith("handle") or obj.name in {"latch", "top_deck"}:
                mat = handle_mat
            else:
                mat = glass
            if obj.data.materials:
                obj.data.materials[0] = mat
            else:
                obj.data.materials.append(mat)
        if cell_objs:
            glow = max(cell_objs, key=lambda o: (o.location.z, -abs(o.location.x), -o.location.y))
            navy = _principled("NavyCell", [0.03, 0.05, 0.16], metal=0.14, rough=0.40)
            navy_cap = _principled("NavyCap", [0.50, 0.54, 0.60], metal=0.88, rough=0.18)
            for other in cell_objs:
                if other.data.materials:
                    other.data.materials[0] = navy
                else:
                    other.data.materials.append(navy)
                cap_n = other.name + "_cap"
                if cap_n in bpy.data.objects:
                    cap_o = bpy.data.objects[cap_n]
                    if cap_o.data.materials:
                        cap_o.data.materials[0] = navy_cap
                    else:
                        cap_o.data.materials.append(navy_cap)
            # White-yellow core, orange-red body, tight halo — no fog sphere.
            gm = _principled("RunawayCell", [0.95, 0.20, 0.03], metal=0.04, rough=0.22,
                             emit=[1.0, 0.40, 0.04], emit_strength=6.0)
            if glow.data.materials:
                glow.data.materials[0] = gm
            else:
                glow.data.materials.append(gm)
            cap_name = glow.name + "_cap"
            if cap_name in bpy.data.objects:
                cap_obj = bpy.data.objects[cap_name]
                cm = _principled("RunawayCap", [1.0, 0.86, 0.28], metal=0.10, rough=0.14,
                                 emit=[1.0, 0.90, 0.32], emit_strength=11.0)
                if cap_obj.data.materials:
                    cap_obj.data.materials[0] = cm
                else:
                    cap_obj.data.materials.append(cm)
            core = glow.location + Vector((0.0, 0.0, 2.35))
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.40, location=core)
            core_ob = bpy.context.active_object
            core_ob.data.materials.append(_emission_add("GlowCore", (1.0, 0.90, 0.22), 20.0, 0.98))
            bpy.ops.mesh.primitive_uv_sphere_add(radius=1.05, location=glow.location + Vector((0, 0, 1.45)))
            mid = bpy.context.active_object
            mid.data.materials.append(_emission_add("GlowMid", (1.0, 0.36, 0.04), 2.4, 0.20))
            for other in cell_objs:
                if other is glow:
                    continue
                if (other.location - glow.location).length > 2.9:
                    continue
                nm = _principled(other.name + "_warm", [0.16, 0.06, 0.04], metal=0.08, rough=0.38,
                                 emit=[1.0, 0.30, 0.05], emit_strength=0.22)
                if other.data.materials:
                    other.data.materials[0] = nm
                else:
                    other.data.materials.append(nm)
        if hasattr(ee, "use_bloom"):
            ee.use_bloom = True
            ee.bloom_threshold = 0.82
            ee.bloom_intensity = 0.13
            ee.bloom_radius = 4.6
            ee.bloom_color = (1.0, 0.55, 0.12)
        # Tight compositor glow only — a hot Glare node washes the shell to milk.
        _enable_bloom(scene, threshold=0.72, size=5, mix=0.09)
        if hasattr(ee, "use_ssr_refraction"):
            ee.use_ssr_refraction = True
        try:
            scene.view_settings.exposure = 0.12
        except Exception:
            pass
        # Whole pack in frame, identifying top (handle / lock / gauge) visible.
        # No TARGET_NDC tilt — that shove put the handle off the top edge.
        _look_at(cam, [6.8, -42.0, 1.2], [0.0, 0.0, 1.2], 36, False)
        os.makedirs(os.path.dirname(thumb_out) or ".", exist_ok=True)
        scene.render.filepath = thumb_out
        t1 = time.time()
        bpy.ops.render.render(write_still=True)
        thumb_s = time.time() - t1

    elapsed = hook_s + thumb_s
    meta = os.path.splitext(out)[0] + ".time.txt"
    with open(meta, "w") as fh:
        fh.write(f"{elapsed:.4f}\nengine={scene.render.engine}\nparts={n_parts}\n"
                 f"hook_s={hook_s:.4f}\nthumb_s={thumb_s:.4f}\n")
    print(f"BLENDER_HOOK_S={hook_s:.4f} THUMB_S={thumb_s:.4f} engine={scene.render.engine} "
          f"parts={n_parts} out={out}")


if __name__ == "__main__":
    main()
