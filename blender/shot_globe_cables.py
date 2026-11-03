"""Shot: stylized Earth (Natural Earth 110m land, public domain) with glowing submarine-cable
routes growing across the oceans; slow globe turn + camera push-in. Routes are STYLIZED
(hand-placed ocean waypoints), not survey-accurate - like TeleGeography's own stylized map."""
import bpy, math, os, sys
sys.path.insert(0, os.path.dirname(__file__)); from common import *
from mathutils import Vector
A = args(); ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
N = int(A.get("frames", 150)); sc = reset(res=tuple(map(int, A.get("res", "540x960").split("x"))), samples=int(A.get("samples", 16)))
if A.get("engine") == "eevee":
    sc.render.engine = "BLENDER_EEVEE"
    try: sc.eevee.taa_render_samples = int(A.get("samples", 16))
    except Exception as e: print("[amp] eevee samples", e)
sc.frame_start, sc.frame_end = 1, N
BRIGHT = A.get("palette") == "bright"   # v2 Zack-style: saturated planet, cyan routes, fast growth, 15 fps
if BRIGHT: sc.render.fps = 15; fast(sc)
world_color(sc, (0.01, 0.04, 0.13) if BRIGHT else (0.003, 0.006, 0.014), 1.0)
SFX = "_bright" if BRIGHT else ""

def xyz(lat, lon, r=1.0):
    la, lo = math.radians(lat), math.radians(lon)
    return Vector((r * math.cos(la) * math.cos(lo), r * math.cos(la) * math.sin(lo), r * math.sin(la)))

root = bpy.data.objects.new("globe_root", None); sc.collection.objects.link(root)
bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=64, radius=1.0); earth = bpy.context.object
bpy.ops.object.shade_smooth(); earth.parent = root
m = bpy.data.materials.new("earth"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
tc = nt.nodes.new("ShaderNodeTexCoord")
# explicit equirectangular lookup: u=(atan2(y,x)+pi)/2pi, v=(asin(z)+pi/2)/pi  (matches xyz() below)
sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Object"], sep.inputs[0])
def M(op, a, b=None, c=None):
    n = nt.nodes.new("ShaderNodeMath"); n.operation = op
    for i, v in enumerate((a, b, c)):
        if v is None: continue
        nt.links.new(v, n.inputs[i]) if not isinstance(v, (int, float)) else n.inputs.__getitem__(i).__setattr__("default_value", v)
    return n.outputs[0]
lon = M("ARCTAN2", sep.outputs["Y"], sep.outputs["X"])
u = M("DIVIDE", M("ADD", lon, math.pi), 2 * math.pi)
v = M("DIVIDE", M("ADD", M("ARCSINE", sep.outputs["Z"]), math.pi / 2), math.pi)
uv = nt.nodes.new("ShaderNodeCombineXYZ"); nt.links.new(u, uv.inputs[0]); nt.links.new(v, uv.inputs[1])
texs = {}
for name in (f"earth_stylized{SFX}_2048.png", f"earth_coast_emission{SFX}_2048.png"):
    tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = bpy.data.images.load(os.path.join(ROOT, "assets/textures", name))
    tex.extension = "EXTEND"; nt.links.new(uv.outputs[0], tex.inputs["Vector"]); texs[name] = tex
nt.links.new(texs[f"earth_stylized{SFX}_2048.png"].outputs["Color"], b.inputs["Base Color"])
# self-lit stylized look: emission = land/ocean colour + cyan coastline glow
mixc = nt.nodes.new("ShaderNodeMix"); mixc.data_type = "RGBA"; mixc.blend_type = "ADD"
nt.links.new(texs[f"earth_coast_emission{SFX}_2048.png"].outputs["Color"], mixc.inputs["Factor"])
nt.links.new(texs[f"earth_stylized{SFX}_2048.png"].outputs["Color"], mixc.inputs[6]); mixc.inputs[7].default_value = (0.9, 1.0, 1.0, 1) if BRIGHT else (0.1, 0.45, 0.8, 1)
nt.links.new(mixc.outputs[2], b.inputs["Emission Color"])
b.inputs["Emission Strength"].default_value = 0.55 if BRIGHT else 2.2; b.inputs["Roughness"].default_value = 0.6
earth.data.materials.append(m)
# atmosphere rim
bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=1.035); atm = bpy.context.object; bpy.ops.object.shade_smooth(); atm.parent = root
ma = bpy.data.materials.new("atm"); ma.use_nodes = True; n2 = ma.node_tree; n2.nodes.clear()
out = n2.nodes.new("ShaderNodeOutputMaterial"); mix = n2.nodes.new("ShaderNodeMixShader"); lw = n2.nodes.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = 0.25
tr = n2.nodes.new("ShaderNodeBsdfTransparent"); em = n2.nodes.new("ShaderNodeEmission"); em.inputs[0].default_value = (0.15, 0.55, 1.0, 1); em.inputs[1].default_value = 1.4 if BRIGHT else 2.5
pw = n2.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 4.0
n2.links.new(lw.outputs["Facing"], pw.inputs[0]); n2.links.new(pw.outputs[0], mix.inputs[0]); n2.links.new(tr.outputs[0], mix.inputs[1]); n2.links.new(em.outputs[0], mix.inputs[2]); n2.links.new(mix.outputs[0], out.inputs[0])
atm.data.materials.append(ma)

ROUTES = [  # (lat, lon) ocean waypoints, stylized
    [(40.6, -73.9), (41, -60), (45, -40), (49, -20), (50.8, -4.5)],
    [(36.8, -76.0), (37, -60), (40, -40), (42, -20), (43.4, -2.9)],
    [(33.9, -118.4), (30, -140), (32, -160), (35, 175), (34.9, 139.9)],
    [(47.0, -124.0), (48, -150), (46, -175), (40, 160), (35.5, 140.2)],
    [(43.3, 5.4), (37, 15), (33, 28), (31.4, 32.3)],
    [(29.9, 32.6), (20, 38.5), (12.5, 45), (10, 60), (6, 80), (3, 95), (1.3, 103.8)],
    [(-3.7, -38.5), (10, -33), (25, -25), (37.9, -8.9)],
    [(26.0, -80.0), (18, -64), (5, -45), (-3.7, -38.5)],
    [(1.3, 103.8), (-5, 105), (-15, 112), (-31.9, 115.8)],
    [(-33.9, 18.4), (-20, 5), (0, -5), (5, -4), (6.4, 3.4)],
]
cm = mat("cable", base=(0.0, 0.9, 1), emit=(0.0, 0.95, 1.0), emit_strength=1.6 if BRIGHT else 2.6)
dot_m = mat("dot", base=(1, 1, 1), emit=(0.8, 0.95, 1.0), emit_strength=8.0)
for i, wp in enumerate(ROUTES):
    pts = []
    for a, bpt in zip(wp, wp[1:]):
        va, vb = xyz(*a), xyz(*bpt)
        for k in range(16):
            t = k / 16; v = va.slerp(vb, t) if hasattr(va, "slerp") else (va * (1 - t) + vb * t)
            pts.append(v.normalized() * 1.004)
    pts.append(xyz(*wp[-1], 1.004))
    cu = bpy.data.curves.new(f"route{i}", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.008 if BRIGHT else 0.0045; cu.bevel_resolution = 2
    sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
    for p, v in zip(sp.points, pts): p.co = (*v, 1)
    ob = bpy.data.objects.new(f"route{i}", cu); sc.collection.objects.link(ob); ob.parent = root; cu.materials.append(cm)
    s, g = (2 + i * 3, 22) if BRIGHT else (8 + i * 6, 45); cu.bevel_factor_end = 0.0; cu.keyframe_insert("bevel_factor_end", frame=s)
    cu.bevel_factor_end = 1.0; cu.keyframe_insert("bevel_factor_end", frame=s + g)
    for ll in (wp[0], wp[-1]):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.012, location=xyz(*ll, 1.005)); d = bpy.context.object; d.parent = root; d.data.materials.append(dot_m)

key(root, "rotation_euler", 1, math.radians(-50), idx=2); key(root, "rotation_euler", N, math.radians(-22), idx=2)
cam, tgt = camera(sc, (0, -3.9, 1.45), (0, 0, 0.12), lens=40)
key(cam, "location", 1, (0, -5.2, 1.9) if BRIGHT else (0, -3.9, 1.45)); key(cam, "location", N, (0, -3.0, 1.0))
if BRIGHT: key(root, "rotation_euler", 1, math.radians(-70), idx=2); key(root, "rotation_euler", N, math.radians(-25), idx=2)
for o in (root, cam):
    if o.animation_data:
        for fc in o.animation_data.action.fcurves if hasattr(o.animation_data.action, "fcurves") else []:
            for kp in fc.keyframe_points: kp.interpolation = "SINE"
light(sc, "SUN", (0, 0, 0), 2.2, rot=(math.radians(55), math.radians(-35), math.radians(-30)), color=(1.0, 0.95, 0.9))
render(sc, A.get("out", os.path.join(ROOT, "out/style_test/shot_globe")), int(A.get("f0", 1)), int(A.get("f1", N)), int(A.get("step", 1)))
