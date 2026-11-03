"""hs_001 v2 stylized ("Zack-like") ocean shots - one shared world, several modes (own work, all procedural):
  seabed  - low tracking shot along a cable on a sunny turquoise seabed, cyan data pulses (beat 1 / loop target)
  dive    - camera descends from mid-water and lands EXACTLY on seabed frame 1 (beat 8b -> loop)
  anchorA - wide: a dragged ship anchor ploughs toward the cable (beat 7a)
  anchorB - close: anchor hits, cable snaps, spark, pulses stop on the far side (beat 7b)
  plough  - shallow water: yellow sea plough buries the cable (beat 4)
  lay     - above water: cable ship pays out cable over a stern sheave (beat 3)
  repair  - above water: repair ship hauls the broken cable over its bow sheave (beat 8a)
Illustrative, not to scale. Usage: python shot_ocean.py -- mode=seabed out=DIR [res=540x960 samples=8 f0= f1= step=]"""
import bpy, math, os, sys, random
sys.path.insert(0, os.path.dirname(__file__)); from common import *
A = args(); ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MODE = A.get("mode", "seabed")
FR = {"seabed": 45, "dive": 40, "anchorA": 35, "anchorB": 35, "plough": 45, "lay": 55, "repair": 40}
N = FR[MODE.replace("anchorB", "anchorB")]
sc = reset(res=tuple(map(int, A.get("res", "540x960").split("x"))), fps=15, samples=int(A.get("samples", 8))); fast(sc)
sc.frame_start, sc.frame_end = 1, N
random.seed(7)
UNDER = MODE in ("seabed", "dive", "anchorA", "anchorB", "plough")
SHALLOW = MODE == "plough"
FOG = (0.02, 0.42, 0.52) if SHALLOW else (0.0, 0.26, 0.40)
DENS = 0.035 if SHALLOW else 0.045

def seabed():
    world_color(sc, FOG, 1.0)
    sand = toon("sand", (1.0, 0.72, 0.36) if SHALLOW else (0.95, 0.62, 0.30), rough=0.9, fog=FOG, density=DENS)
    nt = sand.node_tree; b = nt.nodes["Principled BSDF"]
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 1.2; bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.25
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    # stylized caustics: voronoi cell edges -> emission, drifting (4D W keyed)
    vo = nt.nodes.new("ShaderNodeTexVoronoi"); vo.voronoi_dimensions = "4D"; vo.feature = "DISTANCE_TO_EDGE"; vo.inputs["Scale"].default_value = 0.3
    vo.inputs["W"].default_value = 0.0; vo.inputs["W"].keyframe_insert("default_value", frame=1); vo.inputs["W"].default_value = 2.0; vo.inputs["W"].keyframe_insert("default_value", frame=60)
    cr = nt.nodes.new("ShaderNodeMapRange"); cr.inputs[1].default_value = 0.0; cr.inputs[2].default_value = 0.09; cr.inputs[3].default_value = 1.1; cr.inputs[4].default_value = 0.0
    nt.links.new(vo.outputs["Distance"], cr.inputs[0]); b.inputs["Emission Color"].default_value = (0.75, 1.0, 0.95, 1)
    # anchorB (frames 36-70): voronoi caustics blew the sand to white after ~f45 -> disabled there
    if A.get("caustics", "0" if MODE == "anchorB" else "1") != "0": nt.links.new(cr.outputs[0], b.inputs["Emission Strength"])
    bpy.ops.mesh.primitive_plane_add(size=160, location=(0, 0, 0)); bpy.context.object.data.materials.append(sand)
    rock = toon("rock", (0.38, 0.28, 0.55), rough=0.8, fog=FOG, density=DENS)
    coral = [toon(f"coral{i}", c, rough=0.6, fog=FOG, density=DENS) for i, c in enumerate([(1.0, 0.35, 0.45), (1.0, 0.55, 0.1), (0.75, 0.3, 0.95)])]
    weed = toon("weed", (0.15, 0.75, 0.3), rough=0.6, fog=FOG, density=DENS)
    for i in range(70):
        x, y = random.uniform(-25, 25), random.uniform(-14, 30)
        if abs(y) < 1.6: continue
        k = random.random()
        if k < 0.45:
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=random.uniform(0.3, 1.3), location=(x, y, 0))
            o = bpy.context.object; o.scale.z = random.uniform(0.35, 0.7); o.rotation_euler.z = random.uniform(0, 6); o.data.materials.append(rock)
        elif k < 0.75:
            for j in range(3):
                bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=random.uniform(0.15, 0.4), location=(x + random.uniform(-.4, .4), y + random.uniform(-.4, .4), random.uniform(0.1, 0.5)))
                o = bpy.context.object; bpy.ops.object.shade_smooth(); o.data.materials.append(coral[i % 3])
        else:
            for j in range(4):
                h = random.uniform(0.8, 2.2)
                bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.09, radius2=0.01, depth=h, location=(x + random.uniform(-.5, .5), y + random.uniform(-.5, .5), h / 2),
                                                rotation=(random.uniform(-.25, .25), random.uniform(-.25, .25), 0))
                bpy.context.object.data.materials.append(weed)
    light(sc, "SUN", (0, 0, 10), 3.2, rot=(math.radians(25), math.radians(15), 0), color=(1.0, 0.96, 0.85))

def cable_path(x0=-40, x1=40, n=160):
    return [(x0 + (x1 - x0) * i / n, 0.35 * math.sin((x0 + (x1 - x0) * i / n) * 0.15), 0.13) for i in range(n + 1)]

def data_cable(name, pts, pulses=True):
    m = toon(name + "_m", (0.035, 0.04, 0.05), rough=0.35, fog=FOG, density=DENS)
    off = st = None
    if pulses:
        off, st = pulse_bands(m, (0.0, 0.85, 1.0), strength=12.0, axis="X", period=3.2, width=0.35)
        keyval(off, 1, 0.0); keyval(off, 60, 24.0)
    ob = curve_obj(name, pts, 0.13, m); return ob, off, st

def cam_keys(cam, tgt, keys):
    for f, loc, t in keys: key(cam, "location", f, loc); key(tgt, "location", f, t)

SEABED_F1 = ((-3.2, -2.3, 1.25), (0.2, 0.0, -0.1))
SEABED_FN = ((-0.4, -2.1, 1.05), (3.0, 0.0, -0.1))

if MODE in ("seabed", "dive"):
    seabed(); cab, off, _ = data_cable("cable", cable_path())
    # make pulses phase-continuous for the loop: dive (beat 8b) ends at the phase seabed (beat 1) starts with
    cam, tgt = camera(sc, SEABED_F1[0], SEABED_F1[1], lens=30)
    if MODE == "seabed":
        cam_keys(cam, tgt, [(1, *SEABED_F1), (N, *SEABED_FN)])
        keyval(off, 1, 0.0); keyval(off, N, 18.0)
    else:
        cam_keys(cam, tgt, [(1, (-5.5, -1.2, 9.0), (-2.0, 0.6, 0.0)), (N, *SEABED_F1)])
        keyval(off, 1, -16.0); keyval(off, N, 0.0)
    linear_all(cam, tgt)

elif MODE in ("anchorA", "anchorB"):
    seabed()
    left, offL, stL = data_cable("cableL", [p for p in cable_path(-40, 0.0, 80)])
    right, offR, stR = data_cable("cableR", [p for p in cable_path(0.0, 40, 80)])
    for o, sgn in ((left, -1), (right, 1)):   # pivot at far end so the snapped ends swing apart
        o.data.transform(__import__("mathutils").Matrix.Translation((-sgn * 40, 0, 0))); o.location.x = sgn * 40
    keyval(offL, 1, 0.0); keyval(offL, 70, 28.0); keyval(offR, 1, 0.0); keyval(offR, 40, 16.0); keyval(offR, 41, 16.0); keyval(offR, 70, 16.0)
    keyval(stR, 40, 7.0, socket=stR.inputs[1]); keyval(stR, 44, 0.0, socket=stR.inputs[1])
    for o, sgn in ((left, -1), (right, 1)):
        o.rotation_euler.z = 0; o.keyframe_insert("rotation_euler", index=2, frame=40)
        o.rotation_euler.z = sgn * -math.radians(2.2); o.keyframe_insert("rotation_euler", index=2, frame=48)
    # anchor (stylized classic silhouette): shank, curved arms with flukes, stock, ring; tilted as when dragged by its chain
    from mathutils import Matrix, Vector as V
    metal = toon("anchor", (0.16, 0.17, 0.22), rough=0.4, metal=0.5, fog=FOG, density=DENS)
    an = bpy.data.objects.new("anchor", None); sc.collection.objects.link(an)          # drag position (unrotated)
    body = bpy.data.objects.new("anchor_body", None); sc.collection.objects.link(body); body.parent = an
    body.rotation_euler = (math.radians(76), 0, 0); body.location = (0, 0, 0.55); body.scale = (1.2, 1.2, 1.2)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.13, depth=3.0, location=(0, 0, 1.5)); o = bpy.context.object; o.data.materials.append(metal); o.parent = body
    arc = [(1.25 * math.sin(t), 0, 0.75 - 0.75 * math.cos(t)) for t in [math.radians(x) for x in range(-75, 76, 10)]]
    curve_obj("arms", arc, 0.12, metal, parent=body)
    for sgn in (-1, 1):
        t = math.radians(75); tip = (sgn * 1.25 * math.sin(t), 0, 0.75 - 0.75 * math.cos(t))
        bpy.ops.mesh.primitive_cone_add(vertices=3, radius1=0.42, radius2=0.0, depth=0.8, location=(tip[0] - sgn * 0.08, 0, tip[2] + 0.2), rotation=(0, sgn * math.radians(-28), 0))
        f = bpy.context.object; f.scale.y = 0.35; f.data.materials.append(metal); f.parent = body
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.09, depth=2.2, location=(0, 0, 2.65), rotation=(math.radians(90), 0, 0)); o = bpy.context.object; o.data.materials.append(metal); o.parent = body
    bpy.ops.mesh.primitive_torus_add(major_radius=0.3, minor_radius=0.07, location=(0, 0, 3.25), rotation=(0, math.radians(90), 0)); o = bpy.context.object; o.data.materials.append(metal); o.parent = body
    ring = Matrix.Translation((0, 0, 0.55)) @ Matrix.Rotation(math.radians(76), 4, "X") @ Matrix.Diagonal((1.2, 1.2, 1.2, 1)) @ V((0, 0, 3.25))
    chain_m = toon("chain", (0.3, 0.3, 0.33), rough=0.5, metal=0.4, fog=FOG, density=DENS)
    curve_obj("chain", [tuple(ring), (0, ring.y - 5, ring.z + 1.2), (0, ring.y - 14, ring.z + 5), (0, ring.y - 28, ring.z + 15)], 0.07, chain_m, parent=an)
    key(an, "location", 1, (0.4, -7.5, 0)); key(an, "location", 38, (0.4, -0.3, 0)); key(an, "location", 48, (0.4, 0.8, 0)); key(an, "location", 70, (0.4, 1.7, 0))
    # sand cloud + spark
    puff = toon("puff", (0.95, 0.85, 0.65), rough=1.0); puff.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.45
    for j in range(6 if MODE == "anchorA" else 0):   # anchorB: puffs would sit in front of the close camera (blew out the sand)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.35, location=(random.uniform(-1, 1.6), -3.2 - j * 0.6, 0.3)); p = bpy.context.object; p.data.materials.append(puff); p.parent = an
        p.scale = (1, 1, 1); p.keyframe_insert("scale", frame=1 + j * 3); p.scale = (2.2, 2.2, 1.6); p.keyframe_insert("scale", frame=30 + j * 3)
    spark_m = mat("spark", base=(1, 1, 1), emit=(1.0, 0.75, 0.3), emit_strength=14)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.35, location=(0, 0.05, 0.25)); sp = bpy.context.object; sp.data.materials.append(spark_m)
    for f, s in ((39, 0.01), (41, 1.4), (45, 0.5), (49, 0.01)): sp.scale = (s, s, s); sp.keyframe_insert("scale", frame=f)
    cam, tgt = camera(sc, (7, -14, 4.5), (0, -4, 0.3), lens=28)
    if MODE == "anchorA":
        cam_keys(cam, tgt, [(1, (9.0, -12.0, 3.2), (0.0, -6.5, 0.6)), (35, (7.5, -6.5, 2.6), (0.0, -1.5, 0.5))])
    else:
        cam_keys(cam, tgt, [(36, (5.0, -5.2, 2.0), (0.0, -0.4, 0.4)), (70, (4.0, -4.0, 1.6), (0.0, 0.4, 0.4))])
    linear_all(cam, tgt, an)

elif MODE == "plough":
    seabed()
    yel = toon("plough_y", (1.0, 0.72, 0.03), rough=0.4, fog=FOG, density=DENS); dark = toon("plough_d", (0.08, 0.08, 0.1), rough=0.5, fog=FOG, density=DENS)
    pl = bpy.data.objects.new("plough", None); sc.collection.objects.link(pl)
    box("body", (2.6, 1.3, 0.7), (0, 0, 0.75), yel, parent=pl)
    for s in (-1, 1): box("skid", (3.4, 0.22, 0.18), (0, s * 0.85, 0.12), dark, parent=pl)
    box("share", (0.3, 0.35, 1.0), (-0.9, 0, 0.1), dark, parent=pl, rot=(0, math.radians(25), 0))
    box("towbar", (2.0, 0.15, 0.15), (2.0, 0, 1.1), yel, parent=pl, rot=(0, math.radians(-20), 0))
    box("cabletop", (0.8, 0.5, 0.35), (0.4, 0, 1.25), dark, parent=pl)
    cm = toon("lay_cable", (0.035, 0.04, 0.05), rough=0.35, fog=FOG, density=DENS)
    curve_obj("incoming", [(0.4, 0, 1.4), (2.5, 0, 3.2), (8, 0, 9), (14, 0, 16)], 0.12, cm, parent=pl)
    curve_obj("tow", [(3.0, 0, 1.45), (6, 0.3, 4.2), (12, 0.4, 11), (16, 0.4, 17)], 0.05, dark, parent=pl)
    mound_m = toon("mound", (0.78, 0.55, 0.32), rough=0.95, fog=FOG, density=DENS)
    md = curve_obj("mound", [(-30 + i, 0, 0) for i in range(61)], 0.45, mound_m); md.scale.z = 0.4
    X0, X1 = -3.0, 3.0
    key(pl, "location", 1, (X0, 0, 0)); key(pl, "location", N, (X1, 0, 0))
    for f, x in ((1, X0), (N, X1)): md.data.bevel_factor_end = (x - 1.3 + 30) / 60; md.data.keyframe_insert("bevel_factor_end", frame=f)
    puff = toon("puff", (0.98, 0.88, 0.68), rough=1.0); puff.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.4
    for j in range(7):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.3, location=(-1.4 - j * 0.35, random.uniform(-.5, .5), 0.35)); p = bpy.context.object; p.data.materials.append(puff); p.parent = pl
        for f in range(1 + j * 2, N + 1, 14): p.scale = (0.6,) * 3; p.keyframe_insert("scale", frame=f); p.scale = (1.9,) * 3; p.keyframe_insert("scale", frame=min(N, f + 7))
    cam, tgt = camera(sc, (0, 0, 0), (0, 0, 0), lens=30)
    cam_keys(cam, tgt, [(1, (X0 - 3.5, -6.5, 2.6), (X0 + 0.3, 0, 0.7)), (N, (X1 - 2.0, -5.2, 2.0), (X1 + 0.3, 0, 0.7))])
    linear_all(cam, tgt, pl, md)

else:  # above water: lay / repair
    SKY = (0.25, 0.55, 1.0); world_color(sc, SKY, 0.9)
    sea = toon("sea", (0.0, 0.25, 0.75), rough=0.18, fog=(0.45, 0.72, 1.0), density=0.006)
    nt = sea.node_tree; b = nt.nodes["Principled BSDF"]; nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.6
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.35; nt.links.new(nz.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    bpy.ops.mesh.primitive_plane_add(size=600, location=(0, 0, 0)); bpy.context.object.data.materials.append(sea)
    light(sc, "SUN", (0, 0, 10), 4.0, rot=(math.radians(40), math.radians(-20), math.radians(30)), color=(1.0, 0.95, 0.85))
    repair = MODE == "repair"
    hullc = (0.92, 0.92, 0.95) if repair else (0.04, 0.14, 0.48)
    H = {k: toon(k, c, rough=r) for k, c, r in [("hull", hullc, 0.4), ("red", (0.85, 0.1, 0.08), 0.5), ("white", (0.96, 0.96, 0.98), 0.5),
         ("win", (0.05, 0.08, 0.15), 0.2), ("yel", (1.0, 0.75, 0.05), 0.4), ("orange", (1.0, 0.42, 0.08), 0.4), ("deck", (0.55, 0.6, 0.62), 0.7)]}
    sh = bpy.data.objects.new("ship", None); sc.collection.objects.link(sh)
    box("hull", (8, 2.1, 1.5), (0, 0, 0.45), H["hull"], bevel=0.12, parent=sh)
    box("bow", (1.5, 1.5, 1.5), (4.0, 0, 0.45), H["hull"], bevel=0.12, parent=sh, rot=(0, 0, math.radians(45)))
    box("boot", (8.06, 2.14, 0.3), (0, 0, -0.18), H["red"], bevel=0.02, parent=sh)
    box("stripe", (8.04, 2.12, 0.14), (0, 0, 1.05), H["red"] if repair else H["white"], bevel=0.02, parent=sh)
    box("deck", (7.6, 1.9, 0.08), (0, 0, 1.22), H["deck"], bevel=0, parent=sh)
    bx = 1.6 if not repair else -1.2
    box("bridge", (2.1, 1.7, 1.2), (bx, 0, 1.85), H["white"], parent=sh); box("bridge_win", (2.14, 1.74, 0.26), (bx, 0, 2.15), H["win"], bevel=0.02, parent=sh)
    box("bridge2", (1.4, 1.3, 0.6), (bx, 0, 2.75), H["white"], parent=sh); box("mast", (0.1, 0.1, 1.4), (bx, 0, 3.6), H["white"], bevel=0, parent=sh)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.32, depth=1.0, location=(bx - 1.2, 0, 2.3)); f_ = bpy.context.object; f_.data.materials.append(H["orange"]); f_.parent = sh
    cab_m = toon("cable_top", (0.03, 0.035, 0.045), rough=0.35)
    if not repair:   # stern A-frame + sheave + drum, cable paying out astern
        for s in (-1, 1): box("aframe", (0.2, 0.2, 2.0), (-3.8, s * 0.8, 2.2), H["yel"], parent=sh, rot=(0, math.radians(-15), 0))
        box("abar", (0.25, 1.8, 0.25), (-4.05, 0, 3.15), H["yel"], parent=sh)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.45, depth=0.3, location=(-4.15, 0, 2.75), rotation=(math.radians(90), 0, 0)); whl = bpy.context.object; whl.data.materials.append(H["yel"]); whl.parent = sh
        bpy.ops.mesh.primitive_cylinder_add(radius=0.65, depth=1.4, location=(-1.3, 0, 1.95), rotation=(math.radians(90), 0, 0)); drum = bpy.context.object; drum.data.materials.append(cab_m); drum.parent = sh
        curve_obj("payout", [(-1.3, 0, 2.6), (-3.0, 0, 3.05), (-4.15, 0, 3.2), (-4.7, 0, 2.6), (-5.6, 0, 1.2), (-6.6, 0, -0.2), (-7.5, 0, -1.5)], 0.11, cab_m, parent=sh)
        whl.rotation_euler.y = 0; whl.keyframe_insert("rotation_euler", index=1, frame=1); whl.rotation_euler.y = math.radians(-720); whl.keyframe_insert("rotation_euler", index=1, frame=N)
        foam = mat("foam", base=(1, 1, 1), emit=(1, 1, 1), emit_strength=0.6); foam.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.75
        for j in range(26):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=random.uniform(0.12, 0.3), location=(-4.4 - j * 0.45, random.uniform(-1.0, 1.0) * (0.5 + j * 0.06), 0.0))
            o = bpy.context.object; o.scale.z = 0.25; o.data.materials.append(foam); o.parent = sh
        key(sh, "location", 1, (0, 0, 0)); key(sh, "location", N, (3.2, 0, 0))
        cam, tgt = camera(sc, (0, 0, 0), (0, 0, 0), lens=30)
        cam_keys(cam, tgt, [(1, (-10.5, -7.0, 3.6), (-3.2, 0, 1.3)), (N, (-6.0, -7.2, 3.0), (0.2, 0, 1.5))])
    else:            # bow sheave + broken cable end hauled out of the sea with a grapnel
        box("bowframe", (0.25, 1.4, 0.25), (4.25, 0, 2.3), H["yel"], parent=sh)
        for s in (-1, 1): box("bowpost", (0.2, 0.2, 1.1), (4.25, s * 0.6, 1.75), H["yel"], parent=sh)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.4, depth=0.3, location=(4.6, 0, 2.3), rotation=(math.radians(90), 0, 0)); whl = bpy.context.object; whl.data.materials.append(H["yel"]); whl.parent = sh
        haul = curve_obj("haul", [(-1, 0, 1.5), (2, 0, 2.0), (4.6, 0, 2.7), (5.2, 0, 2.1), (5.8, 0, 0.8), (6.3, 0, -0.6), (6.6, 0, -2.0)], 0.11, cab_m, parent=sh)
        haul.data.bevel_factor_mapping_start = "SPLINE"; haul.data.bevel_factor_mapping_end = "SPLINE"
        # hauling: the cable "end" climbs out of the sea and over the sheave (bevel_factor_start eats from the deck end backwards)
        haul.data.bevel_factor_start = 0.0; haul.data.bevel_factor_end = 0.55; haul.data.keyframe_insert("bevel_factor_end", frame=1)
        haul.data.bevel_factor_end = 1.0; haul.data.keyframe_insert("bevel_factor_end", frame=N)
        grap = toon("grapnel", (1.0, 0.6, 0.05), rough=0.4, metal=0.3)
        g = bpy.data.objects.new("grapnel", None); sc.collection.objects.link(g); g.parent = sh
        box("g_shank", (0.12, 0.12, 0.9), (0, 0, 0), grap, bevel=0.02, parent=g)
        for a in range(4): box("g_prong", (0.5, 0.1, 0.1), (0.22 * math.cos(a * math.pi / 2), 0.22 * math.sin(a * math.pi / 2), -0.45), grap, bevel=0.02, parent=g, rot=(0, math.radians(-35), a * math.pi / 2))
        key(g, "location", 1, (6.5, 0, -0.9)); key(g, "location", N, (5.3, 0, 2.2))
        box("crane", (0.3, 0.3, 3.0), (2.6, 0.7, 2.7), H["yel"], parent=sh); box("jib", (5.0, 0.25, 0.25), (4.9, 0.4, 4.2), H["yel"], parent=sh, rot=(0, math.radians(-10), math.radians(-8)))
        splash = mat("splash", base=(1, 1, 1), emit=(1, 1, 1), emit_strength=0.8); splash.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.8
        for j in range(8):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.12, location=(6.4 + random.uniform(-.5, .5), random.uniform(-.5, .5), 0.1)); o = bpy.context.object; o.data.materials.append(splash); o.parent = sh
            o.location.z = 0.0; o.keyframe_insert("location", index=2, frame=1 + j * 4); o.location.z = random.uniform(0.6, 1.3); o.keyframe_insert("location", index=2, frame=8 + j * 4)
            o.location.z = 0.0; o.keyframe_insert("location", index=2, frame=14 + j * 4)
        cam, tgt = camera(sc, (0, 0, 0), (0, 0, 0), lens=30)
        cam_keys(cam, tgt, [(1, (12.0, -8.5, 4.4), (3.6, 0, 1.2)), (N, (10.2, -6.8, 3.4), (4.4, 0, 1.4))])
    for f in range(1, N + 1, 12): sh.rotation_euler.x = math.radians(1.2 * (1 if (f // 12) % 2 else -1)); sh.keyframe_insert("rotation_euler", index=0, frame=f)
    linear_all(cam, tgt)

for m_ in bpy.data.materials:
    if m_.node_tree and m_.node_tree.animation_data: linear_all(m_.node_tree)
out = A.get("out", os.path.join(ROOT, "out/hs_001_v2/shots", MODE))
f0 = int(A.get("f0", 36 if MODE == "anchorB" else 1)); f1 = int(A.get("f1", 70 if MODE == "anchorB" else N))
if MODE == "anchorB": sc.frame_end = 70
render(sc, out, f0, f1, int(A.get("step", 1)))
