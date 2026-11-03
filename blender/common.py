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
    bg = sc.world.node_tree.nodes["Background"]; bg.inputs[0].default_value = (*rgb, 1); bg.inputs[1].default_value = strength

def mat(name, base=(0.8, 0.8, 0.8), metal=0.0, rough=0.5, emit=None, emit_strength=0.0, alpha=1.0, transmission=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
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
    os.makedirs(out_dir, exist_ok=True); t = time.time(); n = 0
    for f in range(f0, f1 + 1, step):
        sc.frame_set(f); sc.render.filepath = os.path.join(out_dir, f"{f:04d}.png")
        bpy.ops.render.render(write_still=True); n += 1
        print(f"[amp] frame {f} {time.time() - t:.1f}s", flush=True)
    print(f"[amp] {n} frames in {time.time() - t:.1f}s ({(time.time() - t) / max(n, 1):.2f}s/frame)", flush=True)

def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    return dict(x.split("=", 1) for x in a)
