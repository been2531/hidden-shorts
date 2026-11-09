"""Common explode / assemble engine for Hidden Systems Shorts.

Headless Blender (bpy module or `blender -b -P`). Imports a multi-object
model (glTF/GLB/FBX/OBJ/STL) or a shotlib assembly JSON, normalises it to a
9:16 cream studio, then plays assembled → explode → hold → reassemble
(and an optional working-motion beat from tools/mechanisms/).

  python3 tools/explode_engine.py -- model=shotlib/objects/ballpoint_pen.json out=out/engine_test preview=1
  blender -b -P tools/explode_engine.py -- model=assets/models/padlock/foo.glb axis=z outline=1

Every beat is validated against the 1.5–4.0 s house rule (same window as
tools/beat_check.py, ±0.05 s). Captions are not drawn here.
"""
from __future__ import annotations

import json, math, os, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

CREAM = (0.90, 0.865, 0.80)
INK = (0.10, 0.08, 0.06)
BEAT_LO, BEAT_HI, BEAT_TOL = 1.5, 4.0, 0.05
DEFAULT_BEATS = {"assembled": 1.8, "explode": 2.2, "hold": 1.8, "reassemble": 2.2, "working": 2.0}
PALETTE = [
    dict(color=(0.70, 0.72, 0.75), metal=0.9, rough=0.32),
    dict(color=(0.86, 0.66, 0.30), metal=0.85, rough=0.30),
    dict(color=(0.015, 0.28, 0.30), metal=0.05, rough=0.35),
    dict(color=(0.80, 0.82, 0.85), metal=1.0, rough=0.22),
    dict(color=(0.035, 0.07, 0.30), metal=0.0, rough=0.30),
    dict(color=(0.90, 0.52, 0.10), metal=0.3, rough=0.35),
]


def parse_kv(argv):
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    # drop blender's own argv head when launched via -P without '--' parsing already done
    out = {}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a.startswith("--") and "=" in a:
            k, v = a[2:].split("=", 1); out[k] = v
        elif a.startswith("--") and i + 1 < len(argv) and not argv[i + 1].startswith("--"):
            out[a.lstrip("-")] = argv[i + 1]; i += 1
        elif a.startswith("--"):
            out[a.lstrip("-")] = "1"
        elif "=" in a:
            k, v = a.split("=", 1); out[k] = v
        else:
            out.setdefault("_", []).append(a)
        i += 1
    return out


def _ensure_bpy(argv):
    try:
        import bpy  # noqa: F401
        return
    except ImportError:
        pass
    bpyenv = Path("/workspace/.bpyenv/bin/python")
    blender = Path(os.environ.get("BLENDER") or "/home/box/opt/blender-4.2.3-linux-x64/blender")
    self = str(Path(__file__).resolve())
    prefix = ["nice", "-n", "19"]
    if Path("/usr/bin/taskset").exists():
        prefix = ["taskset", "-c", "0-2"] + prefix
    if bpyenv.exists():
        cmd = prefix + [str(bpyenv), self, *argv]
    elif blender.exists():
        cmd = prefix + [str(blender), "-b", "-P", self, "--", *argv]
    else:
        sys.exit("explode_engine: bpy not available and no blender binary found")
    raise SystemExit(subprocess.call(cmd))


def as_bool(v, default=False):
    if v is None:
        return default
    return str(v).lower() not in {"0", "false", "no", "off", ""}


def as_float(v, default):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def as_int(v, default):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------------------
# Materials / look
# ---------------------------------------------------------------------------
def mat(name, color=(0.7, 0.7, 0.7), metal=0.0, rough=0.4, emit=None, emit_strength=0.0, alpha=1.0):
    import bpy
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color, 1)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if emit:
        try:
            b.inputs["Emission Color"].default_value = (*emit, 1)
            b.inputs["Emission Strength"].default_value = emit_strength
        except KeyError:
            pass
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        m.blend_method = "BLEND"
    return m


def apply_spec_mat(obj, spec, fallback, idx=0):
    color = tuple(spec.get("color") or fallback.get("color") or PALETTE[idx % len(PALETTE)]["color"])
    m = mat(
        f"{obj.name}_mat",
        color=color,
        metal=float(spec.get("metal", fallback.get("metal", PALETTE[idx % len(PALETTE)]["metal"]))),
        rough=float(spec.get("rough", fallback.get("rough", PALETTE[idx % len(PALETTE)]["rough"]))),
        emit=spec.get("emit") or fallback.get("emit"),
        emit_strength=float(spec.get("emitStrength", fallback.get("emitStrength", 0.0)) or 0.0),
        alpha=float(spec.get("alpha", fallback.get("alpha", 1.0)) or 1.0),
    )
    if obj.data.materials:
        obj.data.materials[0] = m
    else:
        obj.data.materials.append(m)
    return m


def fallback_materials(objects):
    for i, o in enumerate(objects):
        if o.type != "MESH":
            continue
        slots = [m for m in (o.data.materials or []) if m]
        if slots:
            continue
        apply_spec_mat(o, {}, {}, i)


def add_ink_outline(objects, thickness=0.01):
    import bpy
    ink = mat("hs_ink_outline", color=INK, metal=0.0, rough=1.0)
    # emission-ish dark so it reads as ink even in bright studio light
    try:
        ink.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (*INK, 1)
        ink.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.15
    except KeyError:
        pass
    for o in objects:
        if o.type != "MESH":
            continue
        if not o.data.materials:
            o.data.materials.append(mat(f"{o.name}_base", **PALETTE[0]))
        if ink.name not in [m.name for m in o.data.materials if m]:
            o.data.materials.append(ink)
        mod = o.modifiers.new("hs_outline", "SOLIDIFY")
        mod.thickness = thickness
        try:
            mod.offset = 1.0
        except Exception:
            pass
        try:
            mod.use_flip_normals = True
        except Exception:
            pass
        try:
            mod.material_offset = len(o.data.materials) - 1
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Geometry builders (shotlib assembly primitives, Z-up, cyl/helix base at z=0)
# ---------------------------------------------------------------------------
def _new_mesh(name, verts, faces):
    import bpy
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def geo_cyl(name, g):
    import bpy
    r, r2, h = g["r"], g.get("r2", g["r"]), g["h"]
    seg = int(g.get("seg") or 32)
    # Shotlib cyl: axis +Z, base at local z=0. Blender's cone is centered, so bake a +h/2 shift.
    bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r2, depth=h, vertices=seg, location=(0, 0, h / 2.0))
    o = bpy.context.object
    o.name = name
    bpy.ops.object.transform_apply(location=True)
    return o


def geo_lathe(name, g):
    pts, seg = g["pts"], int(g.get("seg") or 48)
    n = len(pts)
    verts, faces = [], []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        c, s = math.cos(a), math.sin(a)
        for r, z in pts:
            verts.append((r * c, r * s, z))
    for i in range(seg):
        i2 = (i + 1) % seg
        for j in range(n - 1):
            a, b = i * n + j, i * n + j + 1
            c, d = i2 * n + j + 1, i2 * n + j
            faces.append((a, b, c, d))
    return _new_mesh(name, verts, faces)


def geo_box(name, g):
    import bpy
    sx, sy, sz = g["size"]
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    o = bpy.context.object
    o.name = name
    o.scale = (sx, sy, sz)
    bpy.ops.object.transform_apply(scale=True)
    bev = g.get("bevel") or 0
    if bev:
        m = o.modifiers.new("bev", "BEVEL")
        m.width = float(bev)
        m.segments = 2
    return o


def geo_sphere(name, g):
    import bpy
    bpy.ops.mesh.primitive_uv_sphere_add(radius=g["r"], segments=32, ring_count=16)
    o = bpy.context.object
    o.name = name
    return o


def geo_torus(name, g):
    import bpy
    bpy.ops.mesh.primitive_torus_add(major_radius=g["r"], minor_radius=g["tube"], major_segments=48, minor_segments=12)
    o = bpy.context.object
    o.name = name
    return o


def geo_helix(name, g):
    import bpy
    r, h, turns, wire = g["r"], g["h"], g["turns"], g.get("wire") or 0.03
    n = max(24, int(turns * 24))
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
        sp.points[i].co = (r * math.cos(a), r * math.sin(a), t * h, 1.0)
    o = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(o)
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    try:
        bpy.ops.object.convert(target="MESH")
        o = bpy.context.object
        o.name = name
    except Exception:
        pass
    return o


def geo_extrude(name, g):
    shape, depth = g["shape"], g["depth"]
    # triangulate the outline as a fan (convex-ish plates) then extrude
    n = len(shape)
    verts = [(x, y, 0.0) for x, y in shape] + [(x, y, depth) for x, y in shape]
    faces = [tuple(range(n))] + [tuple(range(n, 2 * n))]
    for i in range(n):
        a, b = i, (i + 1) % n
        faces.append((a, b, b + n, a + n))
    return _new_mesh(name, verts, faces)


def geo_poly(name, g):
    return _new_mesh(name, [tuple(v) for v in g["verts"]], [tuple(f) for f in g["faces"]])


def geo_gear(name, g):
    from mechanisms.gear import build_gear
    return build_gear(name, radius=g["r"], teeth=int(g["teeth"]), tooth=g.get("tooth"), height=g["h"])


def geo_from_spec(name, g):
    t = g["type"]
    if t == "cyl":
        return geo_cyl(name, g)
    if t == "lathe":
        return geo_lathe(name, g)
    if t == "box":
        return geo_box(name, g)
    if t == "sphere":
        return geo_sphere(name, g)
    if t == "torus":
        return geo_torus(name, g)
    if t == "helix":
        return geo_helix(name, g)
    if t == "extrude":
        return geo_extrude(name, g)
    if t == "poly":
        return geo_poly(name, g)
    if t == "gear":
        return geo_gear(name, g)
    if t == "array":
        import math as _m
        grp_bits = []
        for k in range(int(g["count"])):
            a = 2 * _m.pi * k / g["count"] + float(g.get("phase") or 0) * _m.pi / 180
            o = geo_from_spec(f"{name}_{k}", g["geo"])
            o.location = (g["radius"] * _m.cos(a), g["radius"] * _m.sin(a), g.get("z") or 0)
            o.rotation_euler[2] = a
            grp_bits.append(o)
        return _join(grp_bits, name)
    raise RuntimeError(f"unsupported geo type: {t}")


def _join(objects, name):
    import bpy
    objects = [o for o in objects if o]
    if not objects:
        return None
    if len(objects) == 1:
        objects[0].name = name
        return objects[0]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.join()
    objects[0].name = name
    return objects[0]


def _deg(rot):
    if not rot:
        return (0.0, 0.0, 0.0)
    return tuple(math.radians(float(x)) for x in rot)


def load_shotlib(path: Path):
    data = json.loads(Path(path).read_text())
    built = []
    explode_map = {}
    for i, ps in enumerate(data.get("parts") or []):
        name = ps.get("name") or f"part{i}"
        obj = geo_from_spec(name, ps["geo"])
        apply_spec_mat(obj, ps, {}, i)
        children = []
        for j, sb in enumerate(ps.get("sub") or []):
            so = geo_from_spec(f"{name}_sub{j}", sb["geo"] if "geo" in sb else sb)
            apply_spec_mat(so, sb, ps, i)
            so.parent = obj
            so.location = tuple(sb.get("pos") or (0, 0, 0))
            so.rotation_euler = _deg(sb.get("rot"))
            children.append(so)
        if children:
            # keep children parented (they follow the part origin) — joining curves+meshes can fail
            try:
                mesh_kids = [c for c in children if c.type == "MESH"]
                if mesh_kids:
                    _join([obj] + mesh_kids, name)
            except Exception:
                pass
        obj.location = tuple(ps.get("pos") or (0, 0, 0))
        obj.rotation_euler = _deg(ps.get("rot"))
        if ps.get("scale"):
            obj.scale = tuple(ps["scale"])
        if ps.get("explode"):
            explode_map[name] = list(ps["explode"])
        built.append(obj)
    return built, explode_map, data


def import_mesh_file(path: Path):
    import bpy
    ext = path.suffix.lower()
    fp = str(path)
    before = set(bpy.data.objects)
    if ext in {".glb", ".gltf"}:
        bpy.ops.import_scene.gltf(filepath=fp)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=fp)
    elif ext == ".obj":
        try:
            bpy.ops.wm.obj_import(filepath=fp)
        except Exception:
            bpy.ops.import_scene.obj(filepath=fp)
    elif ext == ".stl":
        try:
            bpy.ops.wm.stl_import(filepath=fp)
        except Exception:
            bpy.ops.import_mesh.stl(filepath=fp)
    else:
        raise RuntimeError(f"unsupported import: {ext}")
    extra = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    return extra


def build_builtin(kind: str):
    """Small parametric assemblies used when no external model is on disk."""
    import bpy
    from mechanisms.spring import build_spring
    from mechanisms.hinge import build_hinge
    from mechanisms.pin_tumbler import build_pin_tumbler
    from mechanisms.gear import build_gear_pair
    kind = kind.lower()
    if kind in {"pen", "ballpoint", "ballpoint_pen"}:
        parts = []
        bpy.ops.mesh.primitive_cone_add(radius1=0.16, radius2=0.04, depth=0.7, location=(0, 0, 0.35))
        tip = bpy.context.object; tip.name = "tip"; parts.append(tip)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.13, depth=10.4, location=(0, 0, 1.12 + 5.2))
        refill = bpy.context.object; refill.name = "refill"; parts.append(refill)
        spring = build_spring("spring", radius=0.21, turns=9, height=1.6, wire=0.03, location=(0, 0, 1.3))
        parts.append(spring)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.47, depth=6.2, location=(0, 0, 3.1))
        front = bpy.context.object; front.name = "front_barrel"; parts.append(front)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.47, depth=6.2, location=(0, 0, 9.3))
        rear = bpy.context.object; rear.name = "rear_barrel"; parts.append(rear)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0.6, 0, 10.4))
        clip = bpy.context.object; clip.name = "clip"; clip.scale = (0.1, 0.34, 3.6)
        bpy.ops.object.transform_apply(scale=True); parts.append(clip)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.3, depth=1.6, location=(0, 0, 12.9))
        button = bpy.context.object; button.name = "button"; parts.append(button)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.27, depth=0.7, location=(0, 0, 11.85))
        cam = bpy.context.object; cam.name = "cam"; parts.append(cam)
        return parts, {}, {"builtin": "pen"}
    if kind in {"padlock", "lock"}:
        parts = []
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.2))
        body = bpy.context.object; body.name = "body"; body.scale = (1.6, 0.7, 1.8)
        bpy.ops.object.transform_apply(scale=True); parts.append(body)
        la, lb, pin, pivot = build_hinge("shackle", length=0.9, width=0.35, thickness=0.08, knuckle=0.06, location=(0, 0, 1.3))
        parts += [la, lb, pin, pivot]
        tum = build_pin_tumbler("tumbler", pins=4, location=(0, 0, -0.4))
        parts += tum["key_pins"] + tum["drivers"] + tum["springs"]
        return parts, {}, {"builtin": "padlock", "tumbler": tum}
    if kind == "gears":
        a, b = build_gear_pair("gears", teeth_a=10, teeth_b=16, module=0.12)
        return [a, b], {}, {"builtin": "gears"}
    raise RuntimeError(f"unknown builtin: {kind}")


# ---------------------------------------------------------------------------
# Normalise / explode
# ---------------------------------------------------------------------------
def world_bbox(objects):
    from mathutils import Vector
    import bpy
    bpy.context.view_layer.update()
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    any_ok = False
    for o in objects:
        if o.type not in {"MESH", "CURVE"}:
            continue
        try:
            corners = [o.matrix_world @ Vector(c) for c in o.bound_box]
        except Exception:
            continue
        any_ok = True
        for c in corners:
            mins.x, mins.y, mins.z = min(mins.x, c.x), min(mins.y, c.y), min(mins.z, c.z)
            maxs.x, maxs.y, maxs.z = max(maxs.x, c.x), max(maxs.y, c.y), max(maxs.z, c.z)
    if not any_ok:
        return Vector((0, 0, 0)), Vector((1, 1, 1))
    return mins, maxs


def part_center(obj):
    from mathutils import Vector
    try:
        corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
        s = Vector((0, 0, 0))
        for c in corners:
            s += c
        return s / len(corners)
    except Exception:
        return obj.matrix_world.translation.copy()


def part_size(obj):
    from mathutils import Vector
    try:
        corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
        xs, ys, zs = [c.x for c in corners], [c.y for c in corners], [c.z for c in corners]
        return max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs), 1e-6)
    except Exception:
        return 1.0


def bake_matrix(objects, mat4):
    import bpy
    bpy.context.view_layer.update()
    for o in objects:
        o.matrix_world = mat4 @ o.matrix_world
    bpy.context.view_layer.update()
    for o in objects:
        loc, rot, scale = o.matrix_world.decompose()
        o.location = loc
        o.rotation_mode = "XYZ"
        o.rotation_euler = rot.to_euler("XYZ")
        o.scale = scale


def normalize_assembly(objects, axis="auto", target=2.2):
    from mathutils import Matrix, Vector
    mins, maxs = world_bbox(objects)
    size = maxs - mins
    center = (mins + maxs) * 0.5
    dims = [size.x, size.y, size.z]
    longest = max(range(3), key=lambda i: dims[i])
    axis_idx = {"x": 0, "y": 1, "z": 2}.get((axis or "auto").lower(), None)
    if axis_idx is None:
        axis_idx = longest
    # rotate longest/requested axis onto +Z so the object stands up in 9:16
    src = [Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))][axis_idx]
    rot = src.rotation_difference(Vector((0, 0, 1))).to_matrix().to_4x4()
    scale = target / max(dims[longest], 1e-6)
    xform = Matrix.Scale(scale, 4) @ rot @ Matrix.Translation(-center)
    bake_matrix(objects, xform)
    import bpy
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    if objects:
        bpy.context.view_layer.objects.active = objects[0]
        try:
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        except Exception:
            pass
    return {"scale": scale, "axis": "xyz"[axis_idx], "matrix": xform, "target": target}


def compute_explode(objects, axis="z", scale=1.35, stagger="size", overrides=None, xform=None):
    from mathutils import Vector
    overrides = overrides or {}
    centers = {o: part_center(o) for o in objects}
    sizes = {o: part_size(o) for o in objects}
    centroid = sum((centers[o] for o in objects), Vector((0, 0, 0))) / max(len(objects), 1)
    axis_v = Vector({"x": (1, 0, 0), "y": (0, 1, 0)}.get(axis, (0, 0, 1)))
    max_size = max(sizes.values()) if sizes else 1.0
    # rank
    if stagger == "axis":
        ranked = sorted(objects, key=lambda o: centers[o].dot(axis_v))
    else:
        ranked = sorted(objects, key=lambda o: sizes[o], reverse=True)
    rank = {o: i for i, o in enumerate(ranked)}
    result = {}
    for o in objects:
        if o.name in overrides:
            vec = Vector(overrides[o.name])
            if xform is not None:
                vec = xform.to_3x3() @ vec
            result[o] = vec
            continue
        off = centers[o] - centroid
        if off.length < 1e-5:
            off = axis_v * (0.18 * (rank[o] - (len(objects) - 1) / 2))
            if off.length < 1e-5:
                off = Vector((0.25, 0, 0))
        radial = off.normalized()
        along = off.dot(axis_v)
        along_dir = axis_v * (1.0 if along >= 0 else -1.0)
        direction = (radial * 0.38 + along_dir * 0.62).normalized()
        mag = scale * (0.55 + 0.45 * (sizes[o] / max_size))
        result[o] = direction * mag
    return result, rank, centroid


def ease_keys(obj, data_path, index=None):
    ad = getattr(obj, "animation_data", None)
    if not ad or not ad.action:
        return
    fcs = getattr(ad.action, "fcurves", None)
    if fcs is None:
        try:
            fcs = [fc for l in ad.action.layers for s in l.strips for cb in s.channelbags for fc in cb.fcurves]
        except Exception:
            fcs = []
    for fc in fcs:
        if data_path and fc.data_path != data_path:
            continue
        if index is not None and fc.array_index != index:
            continue
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.easing = "EASE_IN_OUT"


def animate_explode(objects, explode, rank, beats, fps, stagger_mode="size"):
    """Return list of (name, start_s, end_s) beats and the frame ranges."""
    f = lambda s: int(round(s * fps)) + 1  # blender frames are 1-indexed
    t = 0.0
    spans = []
    order = ["assembled", "explode", "hold", "reassemble"]
    if beats.get("working", 0) > 0:
        order.append("working")
    frames = {}
    for name in order:
        dur = float(beats[name])
        spans.append((name, t, t + dur))
        frames[name] = (f(t), f(t + dur))
        t += dur
    n = max(len(objects), 1)
    expl_a, expl_b = frames["explode"]
    assm_a, assm_b = frames["reassemble"]
    hold_a, hold_b = frames["hold"]
    motion = max(expl_b - expl_a - 2, int(1.2 * fps))
    # stagger so the last part still has >= 1.2 s of travel
    max_stagger = max(0, (expl_b - expl_a) - motion)
    step = max_stagger / max(n - 1, 1) if n > 1 else 0

    for o in objects:
        rest = o.location.copy()
        vec = explode[o]
        popped = rest + vec
        r = rank.get(o, 0)
        s0 = expl_a + int(step * r)
        s1 = s0 + motion
        r0 = assm_a + int(step * r)
        r1 = r0 + motion
        o.location = rest
        o.keyframe_insert("location", frame=1)
        o.keyframe_insert("location", frame=frames["assembled"][1])
        o.keyframe_insert("location", frame=s0)
        o.location = popped
        o.keyframe_insert("location", frame=s1)
        o.keyframe_insert("location", frame=hold_b)
        o.keyframe_insert("location", frame=r0)
        o.location = rest
        o.keyframe_insert("location", frame=min(r1, assm_b))
        o.keyframe_insert("location", frame=frames[order[-1]][1])
        ease_keys(o, "location")
    total_s = spans[-1][2]
    return spans, frames, total_s


def apply_working(kind, objects, frames, extra=None):
    if "working" not in frames:
        return
    f0, f1 = frames["working"]
    extra = extra or {}
    kind = (kind or "auto").lower()
    names = {o.name.lower(): o for o in objects}

    def named(*subs):
        return [o for o in objects if any(s in o.name.lower() for s in subs)]

    try:
        if kind in {"auto", "spring"} and named("spring"):
            from mechanisms.spring import animate_spring
            for o in named("spring"):
                animate_spring(o, f0, f1, compress=0.55, cycles=1)
            for o in named("button"):
                rest = o.location.copy()
                o.keyframe_insert("location", frame=f0)
                o.location = (rest.x, rest.y, rest.z - 0.25)
                o.keyframe_insert("location", frame=(f0 + f1) // 2)
                o.location = rest
                o.keyframe_insert("location", frame=f1)
                ease_keys(o, "location")
            if kind == "spring" or named("spring"):
                if kind != "auto" or not (kind == "auto" and named("kpin")):
                    return
        if kind in {"auto", "pin_tumbler", "pin-tumbler", "tumbler"} and (named("kpin", "key_pin") or extra.get("tumbler")):
            from mechanisms.pin_tumbler import animate_pin_tumbler
            tum = extra.get("tumbler")
            if tum:
                animate_pin_tumbler(tum, f0, f1)
                return
            # reconstruct groups from names
            kp, dp, sp = named("kpin", "key_pin"), named("dpin", "driver"), named("spring")
            if kp:
                # reuse spring compression + a small lift
                from mechanisms.spring import animate_spring
                for o in kp + dp:
                    rest = o.location.copy()
                    o.keyframe_insert("location", frame=f0)
                    o.location = (rest.x, rest.y, rest.z + 0.22)
                    o.keyframe_insert("location", frame=(f0 + f1) // 2)
                    o.location = rest
                    o.keyframe_insert("location", frame=f1)
                    ease_keys(o, "location")
                for o in sp:
                    animate_spring(o, f0, f1, compress=0.6, cycles=1)
                return
        if kind in {"auto", "gear", "gears"} and named("gear"):
            from mechanisms.gear import animate_gears
            gears = named("gear")
            if len(gears) >= 2:
                animate_gears(gears[0], gears[1], f0, f1, turns=1.2)
                return
        if kind in {"auto", "hinge"} and (named("hinge_pivot", "pivot") or extra.get("hinge_pivot")):
            from mechanisms.hinge import animate_hinge
            piv = extra.get("hinge_pivot") or named("pivot")[0]
            animate_hinge(piv, f0, f1, angle_deg=65)
            return
        if kind in {"auto", "ratchet"} and named("ratchet", "pawl"):
            from mechanisms.ratchet import animate_ratchet
            wheels = named("wheel", "ratchet")
            pawls = named("pawl")
            if wheels and pawls:
                animate_ratchet(wheels[0], pawls[0], f0, f1, clicks=4)
                return
        if kind == "auto":
            return
        print(f"[engine] working hook {kind!r} had nothing to attach to", file=sys.stderr)
    except Exception as e:
        print(f"[engine] working motion failed: {e}", file=sys.stderr)


# ---------------------------------------------------------------------------
# Scene / camera / render
# ---------------------------------------------------------------------------
def setup_scene(width, height, fps, samples, engine, threads=2):
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    eng = engine.lower()
    if eng == "eevee":
        for name in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
            try:
                sc.render.engine = name
                break
            except TypeError:
                continue
        try:
            sc.eevee.taa_render_samples = samples
        except Exception:
            pass
    elif eng == "workbench":
        sc.render.engine = "BLENDER_WORKBENCH"
    else:
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = samples
        sc.cycles.use_denoising = True
        sc.cycles.use_adaptive_sampling = True
    sc.render.resolution_x, sc.render.resolution_y = width, height
    sc.render.resolution_percentage = 100
    sc.render.fps = fps
    sc.render.image_settings.file_format = "PNG"
    sc.render.threads_mode = "FIXED"
    sc.render.threads = threads
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    w = bpy.data.worlds.new("hs_world")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (*CREAM, 1)
    bg.inputs[1].default_value = 0.85
    # studio lights (directional-ish areas), cream-friendly
    def area(name, loc, energy, color, size=2.4, rot=(0, 0, 0)):
        lamp = bpy.data.lights.new(name, "AREA")
        lamp.energy = energy
        lamp.color = color
        lamp.size = size
        ob = bpy.data.objects.new(name, lamp)
        sc.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = rot
        return ob
    # aim roughly at origin
    area("key", (2.6, -4.2, 5.2), 350, (1.0, 0.97, 0.92), 3.2, (math.radians(55), 0, math.radians(20)))
    area("fill", (-3.4, -1.6, 2.4), 90, (0.75, 0.85, 1.0), 4.0, (math.radians(70), 0, math.radians(-50)))
    area("rim", (1.4, 3.6, 2.8), 140, (1.0, 0.90, 0.80), 2.0, (math.radians(65), 0, math.radians(160)))
    hemi = bpy.data.lights.new("hemi", "SUN")
    hemi.energy = 0.35
    hemi.color = (1.0, 0.98, 0.94)
    ho = bpy.data.objects.new("hemi", hemi)
    sc.collection.objects.link(ho)
    ho.rotation_euler = (math.radians(35), 0, math.radians(20))
    return sc


def setup_camera(sc, objects, explode, lens=40):
    import bpy
    from mathutils import Vector
    mins, maxs = world_bbox(objects)
    # include exploded positions so nothing clips
    extra = Vector((0, 0, 0))
    for o, v in explode.items():
        extra.x = max(extra.x, abs(v.x))
        extra.y = max(extra.y, abs(v.y))
        extra.z = max(extra.z, abs(v.z))
    mins = mins - extra * 0.15
    maxs = maxs + extra
    center = (mins + maxs) * 0.5
    size = maxs - mins
    cam_data = bpy.data.cameras.new("hs_cam")
    cam_data.lens = lens
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = 36
    cam = bpy.data.objects.new("hs_cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    fov = 2 * math.atan((36 / 2) / lens)
    need = max(size.z, size.x * 16 / 9 * 0.55, size.y * 16 / 9 * 0.55) * 1.28
    dist = (need * 0.5) / math.tan(fov * 0.5)
    cam.location = (center.x + dist * 0.18, center.y - dist, center.z + dist * 0.16)
    tgt = bpy.data.objects.new("hs_cam_target", None)
    sc.collection.objects.link(tgt)
    tgt.location = center
    c = cam.constraints.new("TRACK_TO")
    c.target = tgt
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    # ground plane under the assembled object (shadows only)
    bpy.ops.mesh.primitive_plane_add(size=20, location=(center.x, center.y, mins.z - extra.z * 0.02 - 0.02))
    ground = bpy.context.object
    ground.name = "hs_ground"
    gm = mat("hs_ground", color=CREAM, metal=0.0, rough=1.0)
    ground.data.materials.append(gm)
    try:
        ground.is_shadow_catcher = True
    except Exception:
        pass
    return cam


def validate_beats(spans):
    bad = []
    for name, a, b in spans:
        d = b - a
        if not (BEAT_LO - BEAT_TOL <= d <= BEAT_HI + BEAT_TOL):
            bad.append((name, d))
    if bad:
        raise SystemExit(f"explode_engine: beats outside {BEAT_LO}-{BEAT_HI}s (±{BEAT_TOL}): {bad}")
    return True


def render_frames(sc, frame_dir: Path, f0, f1):
    import bpy
    frame_dir.mkdir(parents=True, exist_ok=True)
    sc.frame_start, sc.frame_end = f0, f1
    n = 0
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        sc.render.filepath = str(frame_dir / f"{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        n += 1
        if n % 10 == 0:
            print(f"[engine] rendered {n}/{f1 - f0 + 1} frames", flush=True)
    return n


def encode_mp4(frame_dir: Path, fps: int, dest: Path, f0: int):
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-framerate", str(fps), "-start_number", str(f0),
        "-i", str(frame_dir / "%04d.png"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "22",
        str(dest),
    ]
    subprocess.run(cmd, check=True)
    return dest


def contact_sheet(frame_dir: Path, spans, fps, dest: Path, f0=1):
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        payload = json.dumps({"frame_dir": str(frame_dir), "spans": spans, "fps": fps, "dest": str(dest), "f0": f0})
        subprocess.check_call(["python3", "-c",
            "import json,sys; from pathlib import Path; sys.path.insert(0, %r); "
            "from explode_engine import contact_sheet; "
            "d=json.loads(sys.argv[1]); contact_sheet(Path(d['frame_dir']), d['spans'], d['fps'], Path(d['dest']), f0=d['f0'])"
            % str(Path(__file__).resolve().parent), payload])
        return dest
    from PIL import Image, ImageDraw, ImageFont
    thumbs = []
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 16)
    except Exception:
        font = ImageFont.load_default()
    for name, a, b in spans:
        mid = (a + b) / 2
        fr = int(round(mid * fps)) + 1
        fr = max(f0, fr)
        path = frame_dir / f"{fr:04d}.png"
        if not path.exists():
            # nearest existing
            cands = sorted(frame_dir.glob("*.png"))
            if not cands:
                continue
            path = min(cands, key=lambda p: abs(int(p.stem) - fr))
        im = Image.open(path).convert("RGB")
        th = im.resize((270, 480))
        d = ImageDraw.Draw(th)
        d.rectangle([0, 0, 270, 24], fill=(20, 20, 20))
        d.text((8, 4), f"{a:.1f}-{b:.1f}s  {name}", fill=(255, 230, 120), font=font)
        thumbs.append(th)
        im.save(dest.parent / f"still_{name}.jpg", quality=90)
    if not thumbs:
        raise RuntimeError("no frames for contact sheet")
    cols = min(5, len(thumbs))
    rows = (len(thumbs) + cols - 1) // cols
    sheet = Image.new("RGB", (270 * cols, 480 * rows), (0, 0, 0))
    for i, im in enumerate(thumbs):
        sheet.paste(im, (270 * (i % cols), 480 * (i // cols)))
    dest.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(dest, quality=88)
    return dest


def collect_parts(extra_skip=None):
    import bpy
    skip = {"hs_cam", "hs_cam_target", "hs_ground", "key", "fill", "rim", "hemi"}
    if extra_skip:
        skip |= set(extra_skip)
    parts = []
    for o in bpy.data.objects:
        if o.name in skip or o.type not in {"MESH", "CURVE", "EMPTY"}:
            continue
        if o.type == "EMPTY" and o.get("hs_kind") != "hinge_pivot":
            continue
        if o.type == "LIGHT" or o.type == "CAMERA":
            continue
        if o.parent and o.parent in parts:
            continue  # child follows parent
        if o.type in {"MESH", "CURVE"} or o.get("hs_kind") == "hinge_pivot":
            parts.append(o)
    # drop empties that aren't mechanism pivots from explode list if they have no visual
    return [o for o in parts if o.type in {"MESH", "CURVE"}]


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def run(cfg):
    import bpy
    preview = as_bool(cfg.get("preview"), False)
    width = as_int(cfg.get("width"), 360 if preview else 1080)
    height = as_int(cfg.get("height"), 640 if preview else 1920)
    fps = as_int(cfg.get("fps"), 15 if preview else 30)
    samples = as_int(cfg.get("samples"), 4 if preview else 16)
    engine = cfg.get("engine") or ("eevee" if preview else "eevee")
    threads = as_int(cfg.get("threads"), 2)
    lens = as_float(cfg.get("lens"), 40)
    outline = as_bool(cfg.get("outline"), True)
    axis = (cfg.get("axis") or "auto").lower()
    stagger = (cfg.get("stagger") or "size").lower()
    expl_scale = as_float(cfg.get("explode_scale"), 1.4)
    working = cfg.get("working") or "auto"
    out_dir = Path(cfg.get("out") or "out/engine_test")
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    spec = {}
    if cfg.get("spec"):
        spec = json.loads(Path(cfg["spec"]).read_text() if Path(cfg["spec"]).exists() else cfg["spec"])
    beats = dict(DEFAULT_BEATS)
    if spec.get("beats"):
        beats.update(spec["beats"])
    if cfg.get("beats"):
        # assembled,explode,hold,reassemble[,working]
        parts = [float(x) for x in str(cfg["beats"]).split(",")]
        names = ["assembled", "explode", "hold", "reassemble", "working"]
        for n, v in zip(names, parts):
            beats[n] = v
    if str(working).lower() in {"0", "none", "off", "false"}:
        beats["working"] = 0
        working = "none"
    if cfg.get("no_working"):
        beats["working"] = 0
        working = "none"

    sc = setup_scene(width, height, fps, samples, engine, threads=threads)
    extra_meta = {}
    explode_over = {}
    objects = []

    model = cfg.get("model") or cfg.get("shotlib") or cfg.get("builtin")
    if not model and cfg.get("_"):
        model = cfg["_"][0]
    if not model:
        raise SystemExit("explode_engine: pass model=<file|shotlib json> or builtin=pen|padlock")

    mp = Path(model)
    if not mp.is_absolute():
        mp = (ROOT / mp) if (ROOT / mp).exists() else mp

    if cfg.get("builtin") or (not mp.exists() and model in {"pen", "padlock", "gears", "ballpoint", "ballpoint_pen", "lock"}):
        objects, explode_over, extra_meta = build_builtin(cfg.get("builtin") or model)
    elif mp.suffix.lower() == ".json":
        objects, explode_over, extra_meta = load_shotlib(mp)
    elif mp.exists():
        objects = import_mesh_file(mp)
    else:
        raise SystemExit(f"explode_engine: model not found: {model}")

    if spec.get("parts"):
        explode_over.update({k: v.get("explode") for k, v in spec["parts"].items() if isinstance(v, dict) and v.get("explode")})
    objects = [o for o in objects if o and o.name in {x.name for x in objects}]
    objects = collect_parts()
    if len(objects) < 1:
        raise SystemExit("explode_engine: no mesh parts to explode")
    fallback_materials(objects)
    info = normalize_assembly(objects, axis=axis, target=as_float(cfg.get("target"), 2.2))
    if outline:
        add_ink_outline([o for o in objects if o.type == "MESH"], thickness=as_float(cfg.get("outline_w"), 0.012))
    use_model_expl = (spec.get("explode_from") == "model") or as_bool(cfg.get("use_model_explode"), False)
    expl, rank, centroid = compute_explode(
        objects, axis=info["axis"], scale=expl_scale, stagger=stagger,
        overrides=explode_over if use_model_expl else None,
        xform=info["matrix"] if use_model_expl else None,
    )
    cam = setup_camera(sc, objects, expl, lens=lens)
    spans, frames, total_s = animate_explode(objects, expl, rank, beats, fps, stagger_mode=stagger)
    validate_beats(spans)
    apply_working(working, objects, frames, extra=extra_meta)

    f0, f1 = 1, int(round(total_s * fps)) + 1
    sc.frame_start, sc.frame_end = f0, f1
    print(f"[engine] {len(objects)} parts, {total_s:.2f}s, {f1 - f0 + 1} frames, {width}x{height} @{fps} {engine}")
    for name, a, b in spans:
        print(f"   {a:5.2f}-{b:5.2f}  {b - a:4.2f}s  {name}")

    mp4 = out_dir / "preview.mp4"
    sheet = out_dir / "stills_contact_sheet.jpg"
    if as_bool(cfg.get("render"), True):
        frame_dir = Path(tempfile.mkdtemp(prefix="hs_expl_"))
        try:
            render_frames(sc, frame_dir, f0, f1)
            encode_mp4(frame_dir, fps, mp4, f0)
            contact_sheet(frame_dir, spans, fps, sheet, f0=f0)
        finally:
            shutil.rmtree(frame_dir, ignore_errors=True)
    else:
        print("[engine] render=0, skipped frames/mp4/sheet")

    report = {
        "parts": [o.name for o in objects],
        "part_count": len(objects),
        "beats": [{"name": n, "start": a, "end": b, "duration": round(b - a, 3)} for n, a, b in spans],
        "total_seconds": total_s,
        "axis": info["axis"],
        "mp4": str(mp4.relative_to(ROOT)) if mp4.is_relative_to(ROOT) else str(mp4),
        "contact_sheet": str(sheet.relative_to(ROOT)) if sheet.is_relative_to(ROOT) else str(sheet),
        "resolution": [width, height],
        "fps": fps,
        "engine": engine,
        "model": str(model),
    }
    (out_dir / "report.json").write_text(json.dumps(report, indent=2))
    print(f"[engine] mp4 {mp4}")
    print(f"[engine] sheet {sheet}")
    print(json.dumps(report, indent=2))
    return report


def main():
    argv = sys.argv[1:]
    _ensure_bpy(argv)
    cfg = parse_kv(argv)
    return 0 if run(cfg) else 1


if __name__ == "__main__":
    raise SystemExit(main())
