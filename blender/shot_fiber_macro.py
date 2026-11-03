"""hs_001 v2 beat 6: macro dolly along a bundle of hair-thin optical fibres; laser light pulses race along them.
Stylized (colours = fibre colour coding), own work. Usage: python shot_fiber_macro.py -- out=DIR [res= samples= f0= f1=]"""
import bpy, math, os, sys, random
sys.path.insert(0, os.path.dirname(__file__)); from common import *
A = args(); ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
N = int(A.get("frames", 55)); sc = reset(res=tuple(map(int, A.get("res", "540x960").split("x"))), fps=15, samples=int(A.get("samples", 8))); fast(sc)
sc.frame_start, sc.frame_end = 1, N; random.seed(3)
world_color(sc, (0.0, 0.04, 0.12), 1.0)
COLS = [(0.1, 0.55, 1.0), (1.0, 0.25, 0.3), (0.2, 0.95, 0.4), (1.0, 0.8, 0.1), (0.65, 0.35, 1.0), (1.0, 0.5, 0.1), (0.9, 0.95, 1.0), (0.0, 0.9, 0.9)]
for k, c in enumerate(COLS):
    a = 2 * math.pi * k / len(COLS); y, z = 0.42 * math.cos(a), 0.42 * math.sin(a)
    m = mat(f"fib{k}", base=tuple(0.35 + 0.5 * v for v in c), rough=0.25)
    off, st = pulse_bands(m, tuple(0.55 + 0.45 * v for v in c), strength=1.3, axis="Z", period=random.uniform(3.0, 4.5), width=0.5)
    ph = random.uniform(0, 3); keyval(off, 1, ph); keyval(off, N, ph + 55.0)
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.17, depth=240, location=(0, y, z), rotation=(0, math.pi / 2, 0)); o = bpy.context.object
    bpy.ops.object.shade_smooth(); o.data.materials.append(m)
    # thin coloured glow sleeve (cheap fake bloom)
    g = mat(f"glow{k}", base=c, emit=c, emit_strength=0.6); g.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.18
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.24, depth=240, location=(0, y, z), rotation=(0, math.pi / 2, 0)); bpy.context.object.data.materials.append(g)
dust = mat("dust", base=(1, 1, 1), emit=(0.6, 0.9, 1.0), emit_strength=3.0)
for i in range(90):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=random.uniform(0.01, 0.03), location=(random.uniform(-8, 26), random.uniform(-4, 4), random.uniform(-3, 3)))
    bpy.context.object.data.materials.append(dust)
cam, tgt = camera(sc, (0, 0, 0), (0, 0, 0), lens=28)
key(cam, "location", 1, (-6.0, -1.2, 1.5)); key(tgt, "location", 1, (3.0, 0.3, -0.5))
key(cam, "location", N, (6.0, -1.0, 1.1)); key(tgt, "location", N, (15.0, 0.3, -0.5))
linear_all(cam, tgt)
for fc_owner in [m for m in bpy.data.materials if m.node_tree and m.node_tree.animation_data]: linear_all(fc_owner.node_tree)
light(sc, "AREA", (0, -3, 3), 300, rot=(math.radians(45), 0, 0), color=(0.6, 0.85, 1.0), size=8)
render(sc, A.get("out", os.path.join(ROOT, "out/hs_001_v2/shots/fiber")), int(A.get("f0", 1)), int(A.get("f1", N)), int(A.get("step", 1)))
