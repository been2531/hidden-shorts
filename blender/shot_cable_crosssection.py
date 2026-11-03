"""Shot: exploded view of a deep-sea fibre-optic cable (layers telescope out of a flush cut),
3/4 hero angle, slow dolly + axial spin. Layer order after Wikipedia 'Submarine communications cable'
cross-section (polyethylene, steel wires, aluminium water barrier, polycarbonate, copper tube,
petroleum jelly, optical fibres) - real cables vary; proportions are illustrative."""
import bpy, math, os, sys
sys.path.insert(0, os.path.dirname(__file__)); from common import *
A = args(); ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
N = int(A.get("frames", 150)); sc = reset(res=tuple(map(int, A.get("res", "540x960").split("x"))), samples=int(A.get("samples", 16)))
sc.frame_start, sc.frame_end = 1, N
V2 = A.get("style") == "v2"   # hs_001 v2: bright teal studio, tamed fibre glow, 2 camera setups (hose 1-30 / explode 31-75), 15 fps
if V2: sc.render.fps = 15; fast(sc)
world_color(sc, (0.0, 0.22, 0.34) if V2 else (0.004, 0.008, 0.018), 1.0)
root = bpy.data.objects.new("cable_root", None); sc.collection.objects.link(root)
L = 8.0
def cyl(r, end_x, m, y=0.0, z=0.0, verts=64):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=L, location=(end_x - L / 2, y, z), rotation=(0, math.pi / 2, 0))
    o = bpy.context.object; bpy.ops.object.shade_smooth(); o.data.materials.append(m); o.parent = root; return o
LAYERS = [  # (name, radius, material) outer -> inner
    ("polyethylene", 0.52, mat("pe", base=(0.05, 0.055, 0.065) if not V2 else (0.07, 0.08, 0.1), rough=0.3)),
    ("steel_wires", None, mat("steel", base=(0.6, 0.62, 0.65), metal=1.0, rough=0.28)),
    ("aluminium", 0.355, mat("alu", base=(0.85, 0.86, 0.88), metal=1.0, rough=0.18)),
    ("polycarbonate", 0.33, mat("pc", base=(0.85, 0.8, 0.65), rough=0.3)),
    ("copper", 0.27, mat("cu", base=(0.95, 0.5, 0.3), metal=1.0, rough=0.22)),
    ("jelly", 0.17, mat("jelly", base=(1.0, 0.75, 0.25), rough=0.15, transmission=0.0, emit=(1.0, 0.6, 0.15), emit_strength=0.15)),
]
STEP, T0, DT, MOVE = (0.62, 33, 3, 20) if V2 else (0.62, 12, 8, 50)   # explode distance per layer, start frame, stagger, move frames
groups = []
for i, (name, r, m) in enumerate(LAYERS):
    objs = []
    if name == "steel_wires":
        for k in range(22):
            a = 2 * math.pi * k / 22; objs.append(cyl(0.046, 0, m, 0.43 * math.cos(a), 0.43 * math.sin(a), verts=16))
    else:
        objs.append(cyl(r, 0, m))
    groups.append((i, objs))
fib_cols = [(0.1, 0.8, 1), (1, 0.3, 0.3), (0.3, 1, 0.4), (1, 0.85, 0.2), (0.7, 0.4, 1), (1, 0.5, 0.1), (0.9, 0.9, 1), (0.2, 0.5, 1)]
fibs = []
for k, c in enumerate(fib_cols):
    a = 2 * math.pi * k / 8
    fibs.append(cyl(0.028, 0, mat(f"fib{k}", base=c, emit=c, emit_strength=0.35 if V2 else 2.0), 0.085 * math.cos(a), 0.085 * math.sin(a), verts=12))
groups.append((len(LAYERS), fibs))
for i, objs in groups:
    for o in objs:
        x0 = o.location.x; f0 = T0 + i * DT
        o.location.x = x0; o.keyframe_insert("location", index=0, frame=f0)
        o.location.x = x0 + STEP * i + (0.5 if i == len(LAYERS) else 0); o.keyframe_insert("location", index=0, frame=f0 + MOVE)
root.rotation_euler = (0, math.radians(-32), math.radians(-10)); key(root, "rotation_euler", 1, 0.0, idx=0); key(root, "rotation_euler", N, math.radians(40), idx=0)
cam, tgt = camera(sc, (6.0, -7.0, 2.6), (1.3, 0, 1.0), lens=40)
if V2:
    key(cam, "location", 1, (-3.0, -4.2, 1.6)); key(tgt, "location", 1, (-1.0, 0, 0.0))      # A: hose-sized cable, slow slide
    key(cam, "location", 30, (-1.6, -4.0, 1.3)); key(tgt, "location", 30, (0.0, 0, 0.0))
    key(cam, "location", 31, (3.6, -4.4, 1.1)); key(tgt, "location", 31, (-0.1, 0, 0.0))      # B: hero 3/4 on the cut face, pull back
    key(cam, "location", 75, (7.2, -9.0, 3.0)); key(tgt, "location", 75, (1.9, 0, 1.1))
    # scale reference for "about as wide as a garden hose": a green garden hose beside the cable, shot A only
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.5, depth=L, location=(-L / 2, 1.35, 0), rotation=(0, math.pi / 2, 0)); hose = bpy.context.object
    bpy.ops.object.shade_smooth(); hose.data.materials.append(mat("hose", base=(0.1, 0.65, 0.15), rough=0.35)); hose.parent = root
    hose.hide_render = False; hose.keyframe_insert("hide_render", frame=30); hose.hide_render = True; hose.keyframe_insert("hide_render", frame=31)
    for o in (cam, tgt): linear_all(o)
else:
    key(cam, "location", 1, (4.2, -5.0, 1.2)); key(cam, "location", N, (5.6, -7.6, 2.4))   # pull back as layers explode
    key(tgt, "location", 1, (0.2, 0, 0.1)); key(tgt, "location", N, (1.5, 0, 1.0))
light(sc, "AREA", (4, -4, 5), 480 if V2 else 900, rot=(math.radians(40), 0, math.radians(45)), size=4)
light(sc, "AREA", (-2, 4, 2), 600, rot=(math.radians(-70), 0, math.radians(200)), color=(0.4, 0.75, 1.0), size=3)
light(sc, "AREA", (6, 2, -2), 250, rot=(math.radians(110), 0, math.radians(100)), color=(1.0, 0.8, 0.6), size=3)
render(sc, A.get("out", os.path.join(ROOT, "out/style_test/shot_xsec")), int(A.get("f0", 1)), int(A.get("f1", N)), int(A.get("step", 1)))
