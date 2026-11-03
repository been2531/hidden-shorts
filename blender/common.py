"""Shared bpy helpers for AMP 3D shots (Blender 5.2 bpy module, CPU Cycles)."""
import bpy, math, os, sys, time
from mathutils import Vector

def reset(res=(540, 960), fps=30, samples=16, threads=3):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.threads_mode = "FIXED"; sc.render.threads = threads   # Shorts Manager has CPU priority
    sc.render.resolution_x, sc.render.resolution_y = res; sc.render.fps = fps
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    return sc

def world_color(sc, rgb, strength=1.0):
    bg = sc.world.node_tree.nodes["Background"]; bg.inputs[0].default_value = (*rgb, 1); bg.inputs[1].default_value = strength; sc.world.color = rgb

def mat(name, base=(0.8, 0.8, 0.8), metal=0.0, rough=0.5, emit=None, emit_strength=0.0, alpha=1.0, transmission=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    m.diffuse_color = (*(emit if (emit and emit_strength > 1.0) else base), 1)   # used by the Workbench engine (flat/toon fast path)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*base, 1); b.inputs["Metallic"].default_value = metal; b.inputs["Roughness"].default_value = rough
    if emit: b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = emit_strength
    if alpha < 1: b.inputs["Alpha"].default_value = alpha
    if transmission: b.inputs["Transmission Weight"].default_value = transmission
    return m

def camera(sc, loc, target, lens=35):
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.lens = lens; cam.location = loc
    tgt = bpy.data.objects.new("cam_target", None); sc.collection.objects.link(tgt); tgt.location = target
    c = cam.constraints.new("TRACK_TO"); c.target = tgt; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
    return cam, tgt

def light(sc, kind, loc, energy, rot=(0, 0, 0), color=(1, 1, 1), size=1.0):
    l = bpy.data.lights.new(kind, kind); l.energy = energy; l.color = color
    if kind == "AREA": l.size = size
    o = bpy.data.objects.new(kind, l); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = rot; return o

def key(obj, path, frame, value, idx=None):
    setattr(obj, path, value) if idx is None else getattr(obj, path).__setitem__(idx, value)
    obj.keyframe_insert(data_path=path, frame=frame, index=-1 if idx is None else idx)

def render(sc, out_dir, f0, f1, step=1):
    """tscale=N (CLI arg) stretches time N x via frame remapping: final renders use tscale=2 -> true 30 fps, no frame blending."""
    ts = int(args().get("tscale", 1))
    if ts > 1:
        sc.render.frame_map_old = 100; sc.render.frame_map_new = 100 * ts; sc.render.fps = sc.render.fps * ts
        f0, f1 = (f0 - 1) * ts + 1, f1 * ts; sc.frame_end = sc.frame_end * ts
    os.makedirs(out_dir, exist_ok=True); t = time.time(); n = 0
    for f in range(f0, f1 + 1, step):
        sc.frame_set(f); sc.render.filepath = os.path.join(out_dir, f"{f:04d}.png")
        bpy.ops.render.render(write_still=True); n += 1
        print(f"[amp] frame {f} {time.time() - t:.1f}s", flush=True)
    print(f"[amp] {n} frames in {time.time() - t:.1f}s ({(time.time() - t) / max(n, 1):.2f}s/frame)", flush=True)

def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    return dict(x.split("=", 1) for x in a)

# ---- v2 "Zack-style" stylized helpers -------------------------------------------------------
def fast(sc, bounces=3):
    """Cheap preview light paths: stylized scenes need few bounces.
    CLI engine=workbench|eevee switches to the raster engines (flat/toon look, no fog nodes)."""
    eng = args().get("engine", "cycles")
    if eng == "workbench":
        sc.render.engine = "BLENDER_WORKBENCH"; sh = sc.display.shading
        sh.light = "STUDIO"; sh.color_type = "MATERIAL"; sh.show_shadows = True; sh.shadow_intensity = 0.35
        sh.show_cavity = True; sh.cavity_type = "WORLD"; sh.show_object_outline = True; sh.object_outline_color = (0.02, 0.02, 0.04)
        sc.display.render_aa = args().get("aa", "8")
        if sc.world: sc.world.color = sc.world.node_tree.nodes["Background"].inputs[0].default_value[:3] if sc.world.use_nodes else sc.world.color
    elif eng == "eevee":
        sc.render.engine = "BLENDER_EEVEE"
        try: sc.eevee.taa_render_samples = int(args().get("samples", 8))
        except Exception: pass
    c = sc.cycles; c.max_bounces = bounces; c.diffuse_bounces = 2; c.glossy_bounces = 1; c.transmission_bounces = 2
    c.transparent_max_bounces = 4; c.volume_bounces = 0; c.caustics_reflective = False; c.caustics_refractive = False
    c.use_adaptive_sampling = True; c.adaptive_threshold = 0.05
    sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.view_settings.exposure = -0.2

def toon(name, base, rough=0.55, fog=None, density=0.0, emit=None, emit_strength=0.0, metal=0.0):
    """Saturated principled + cheap distance fog (mix to fog colour by camera distance) - no volumes."""
    m = mat(name, base=base, rough=rough, emit=emit, emit_strength=emit_strength, metal=metal)
    if fog is None or density <= 0: return m
    nt = m.node_tree; out = nt.nodes["Material Output"]; bsdf = nt.nodes["Principled BSDF"]
    cd = nt.nodes.new("ShaderNodeCameraData"); e = nt.nodes.new("ShaderNodeMath"); e.operation = "MULTIPLY"; e.inputs[1].default_value = -density
    nt.links.new(cd.outputs["View Distance"], e.inputs[0]); ex = nt.nodes.new("ShaderNodeMath"); ex.operation = "EXPONENT"; nt.links.new(e.outputs[0], ex.inputs[0])
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0; nt.links.new(ex.outputs[0], inv.inputs[1])
    fe = nt.nodes.new("ShaderNodeEmission"); fe.inputs[0].default_value = (*fog, 1); fe.inputs[1].default_value = 1.0
    mx = nt.nodes.new("ShaderNodeMixShader"); nt.links.new(inv.outputs[0], mx.inputs[0]); nt.links.new(bsdf.outputs[0], mx.inputs[1]); nt.links.new(fe.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"]); return m

def pulse_bands(m, color, strength=6.0, axis="X", period=1.6, width=0.18, speed_key=None):
    """Adds travelling emissive bands along an object axis to material m. Returns the offset Value node (keyframe it)."""
    nt = m.node_tree; bsdf = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Object"], sep.inputs[0])
    off = nt.nodes.new("ShaderNodeValue"); off.outputs[0].default_value = 0.0
    sub = nt.nodes.new("ShaderNodeMath"); sub.operation = "SUBTRACT"; nt.links.new(sep.outputs[axis], sub.inputs[0]); nt.links.new(off.outputs[0], sub.inputs[1])
    md = nt.nodes.new("ShaderNodeMath"); md.operation = "FLOORED_MODULO"; md.inputs[1].default_value = period; nt.links.new(sub.outputs[0], md.inputs[0])
    lt = nt.nodes.new("ShaderNodeMath"); lt.operation = "LESS_THAN"; lt.inputs[1].default_value = width; nt.links.new(md.outputs[0], lt.inputs[0])
    st = nt.nodes.new("ShaderNodeMath"); st.operation = "MULTIPLY"; st.inputs[1].default_value = strength; nt.links.new(lt.outputs[0], st.inputs[0])
    bsdf.inputs["Emission Color"].default_value = (*color, 1); nt.links.new(st.outputs[0], bsdf.inputs["Emission Strength"])
    return off, st

def keyval(node_socket_owner, frame, value, socket=None):
    s = socket if socket is not None else node_socket_owner.outputs[0]
    s.default_value = value; s.keyframe_insert("default_value", frame=frame)

def linear_all(*objs):
    for o in objs:
        ad = getattr(o, "animation_data", None)
        if not ad or not ad.action: continue
        fcs = getattr(ad.action, "fcurves", None)
        if fcs is None:
            try: fcs = [fc for l in ad.action.layers for s in l.strips for cb in s.channelbags for fc in cb.fcurves]
            except Exception: fcs = []
        for fc in fcs:
            for kp in fc.keyframe_points: kp.interpolation = "LINEAR"

def box(name, size, loc, m, bevel=0.06, parent=None, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot); o = bpy.context.object; o.name = name; o.scale = size
    if bevel:
        bm = o.modifiers.new("bev", "BEVEL"); bm.width = bevel; bm.segments = 2; bm.limit_method = "NONE"
    o.data.materials.append(m)
    if parent: o.parent = parent
    return o

def curve_obj(name, pts, radius, m, parent=None, res=2):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = radius; cu.bevel_resolution = res; cu.use_fill_caps = True
    sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
    for p, v in zip(sp.points, pts): p.co = (*v, 1)
    ob = bpy.data.objects.new(name, cu); bpy.context.scene.collection.objects.link(ob); cu.materials.append(m)
    if parent: ob.parent = parent
    return ob
