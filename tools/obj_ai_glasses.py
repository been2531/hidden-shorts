"""Generic modern smart glasses (Wayfarer-like glossy acetate, NO brand marks).

Front and temples are built from traced official-photo contours
(shotlib/objects/ai_glasses_contours.json). 1 unit = 10 mm.

Run: python3 tools/obj_ai_glasses.py
"""
import json
import math
from pathlib import Path
import sys

_TOOLS = Path(__file__).resolve().parent
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))
from _stage import focus_part_keys

import numpy as np

T = 39.0
CREAM = [0.957, 0.937, 0.894]
SHADOW = [196 / 255, 187 / 255, 174 / 255]
# Near-black acetate (#0b0b0c). Low metal / env so inner faces stay black, not chrome.
ACETATE = [11 / 255, 11 / 255, 12 / 255]

ROOT = Path(__file__).resolve().parents[1]
CONTOURS = json.loads((ROOT / "shotlib/objects/ai_glasses_contours.json").read_text())


def part(name, geo, color, pos, *, metal=0, rough=0.4, alpha=None, explode=None,
         explode_rot=None, at=0.2, fly=0.03, rot=None, emit=None, emitStrength=None,
         side=None, ghost=None, sub=None, env_k=None, gloss=None,
         clearcoat=None, clearcoat_rough=None, transmission=None, thickness=None,
         ior=None, attenuation_color=None, vertex_colors=None, depth_write=None):
    d = {"name": name, "geo": geo, "color": color, "pos": pos, "at": round(at, 5), "fly": fly}
    if metal:
        d["metal"] = metal
    if rough is not None:
        d["rough"] = rough
    if alpha is not None:
        d["alpha"] = alpha
    if explode:
        d["explode"] = explode
    if explode_rot:
        d["explode_rot"] = explode_rot
    if rot:
        d["rot"] = rot
    if emit:
        d["emit"] = emit
    if emitStrength is not None:
        d["emitStrength"] = emitStrength
    if side:
        d["side"] = side
    if ghost is not None:
        d["ghost"] = ghost
    if sub:
        d["sub"] = sub
    if env_k is not None:
        d["env_k"] = env_k
    if gloss is not None:
        d["gloss"] = gloss
    if clearcoat is not None:
        d["clearcoat"] = clearcoat
    if clearcoat_rough is not None:
        d["clearcoat_rough"] = clearcoat_rough
    if transmission is not None:
        d["transmission"] = transmission
    if thickness is not None:
        d["thickness"] = thickness
    if ior is not None:
        d["ior"] = ior
    if attenuation_color is not None:
        d["attenuation_color"] = attenuation_color
    if vertex_colors is not None:
        d["vertex_colors"] = vertex_colors
    if depth_write is not None:
        d["depth_write"] = depth_write
    return d


def face_shape(pts):
    # Extrude lives in XY; rot [-90,0,0] maps shape-Y -> -world-Z.
    # Flip shape Y so +model-Y (up) becomes +world Z after the rotation.
    return [[float(x), -float(y)] for x, y in pts]


# Front can take a little clearcoat; temples must not read as chrome.
# metal is omitted (0) so part() does not write a metal field.
# Official acetate reads as soft satin, not piano-black. Roughness in the
# 0.35–0.45 band plus a modest clearcoat gives a thin highlight on fillets
# without chrome or terraced specular bands.
FRONT_GLOSS = dict(gloss=True, clearcoat=0.26, clearcoat_rough=0.50, env_k=0.38,
                   rough=0.40)
TEMPLE_GLOSS = dict(gloss=True, clearcoat=0.20, clearcoat_rough=0.52, env_k=0.30,
                    rough=0.42)
GLOSS = FRONT_GLOSS  # alias used by end pieces


def _grow(pts, s=1.035):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
    return [[cx + s * (x - cx), cy + s * (y - cy)] for x, y in pts]


def _catmull_rom_closed(pts, n=400):
    """Uniform-arc-length sample of a closed centripetal-ish Catmull-Rom spline."""
    pts = np.asarray(pts, dtype=np.float64)
    if len(pts) > 1 and np.allclose(pts[0], pts[-1]):
        pts = pts[:-1]
    n0 = len(pts)
    seg = np.linalg.norm(np.roll(pts, -1, axis=0) - pts, axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    total = float(s[-1])
    ts = np.linspace(0.0, total, n, endpoint=False)
    out = np.zeros((n, 2), dtype=np.float64)
    for k, t in enumerate(ts):
        i = int(np.searchsorted(s, t, side="right") - 1)
        i = max(0, min(n0 - 1, i))
        denom = max(s[i + 1] - s[i], 1e-12)
        u = (t - s[i]) / denom
        p0 = pts[(i - 1) % n0]
        p1 = pts[i % n0]
        p2 = pts[(i + 1) % n0]
        p3 = pts[(i + 2) % n0]
        u2, u3 = u * u, u * u * u
        out[k] = 0.5 * ((2 * p1)
                        + (-p0 + p2) * u
                        + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u2
                        + (-p0 + 3 * p1 - 3 * p2 + p3) * u3)
    return out


def flatten_brow(pts):
    """Snap the top silhouette to a flat brow, keeping kicked-up outer corners
    and a smooth drop into the narrow keyhole. Removes pixel-stair scallops."""
    arr = [list(p) for p in pts]
    plateau = sorted(y for x, y in arr if 3.1 < abs(x) < 5.8 and y > 1.6)
    top = plateau[len(plateau) // 2] if plateau else max(p[1] for p in arr)
    valley = sorted(y for x, y in arr if abs(x) < 0.55 and y > 1.2)
    kv = valley[len(valley) // 2] if valley else top - 0.60
    for i, (x, y) in enumerate(arr):
        if y < 1.35:
            continue
        env = max(yy for xx, yy in arr if abs(xx - x) < 0.20)
        if env - y > 0.14:
            continue
        ax = abs(x)
        if 3.15 <= ax <= 6.05:
            arr[i][1] = top
        elif ax < 3.15:
            t = max(0.0, min(1.0, (ax - 0.40) / 2.75))
            t = t * t * (3 - 2 * t)
            arr[i][1] = kv + (top - kv) * t
    return arr


def smooth_curves_keep_corners(pts, corner_deg=32.0, iters=12, lam=0.42):
    """Laplacian-relax curved spans; freeze sharp Wayfarer corners so the
    kick-up and keyhole stay put while pixel-stairs on the lower rims go away.
    """
    arr = np.asarray(pts, dtype=np.float64)
    if len(arr) > 1 and np.allclose(arr[0], arr[-1]):
        arr = arr[:-1]
    prev = np.roll(arr, 1, axis=0)
    nxt = np.roll(arr, -1, axis=0)
    v1 = arr - prev
    v2 = nxt - arr
    v1 = v1 / (np.linalg.norm(v1, axis=1, keepdims=True) + 1e-12)
    v2 = v2 / (np.linalg.norm(v2, axis=1, keepdims=True) + 1e-12)
    cross = v1[:, 0] * v2[:, 1] - v1[:, 1] * v2[:, 0]
    dot = np.clip((v1 * v2).sum(axis=1), -1.0, 1.0)
    ang = np.degrees(np.arctan2(np.abs(cross), dot))
    frozen = ang >= corner_deg
    out = arr.copy()
    for _ in range(iters):
        avg = 0.5 * (np.roll(out, 1, axis=0) + np.roll(out, -1, axis=0))
        relaxed = out * (1.0 - lam) + avg * lam
        out = np.where(frozen[:, None], out, relaxed)
    return out


def lens_mesh(lpts, R=13.25, thick=0.10, rings=6):
    """Base-4 convex sunglass (R = 530 mm / 4 / 10 mm-unit = 13.25).
    Built in extrude-local space (after face_shape): +Z is depth = world +Y
    after Rx(-90), so negative Z bulges toward the viewer. Vertex colors run
    dark-grey at the brow to a lighter tint at the lower rim.
    """
    shape = face_shape(lpts)
    n = len(shape)
    cx = sum(p[0] for p in shape) / n
    cy = sum(p[1] for p in shape) / n
    d_max = max(math.hypot(x - cx, y - cy) for x, y in shape) or 1.0
    # Sphere sag at the furthest outline point; subtract it so the outline
    # stays in the hole plane and only the interior bulges (base-4 ~2.4 mm).
    sag_c = R - math.sqrt(max(R * R - min(d_max * d_max, R * R * 0.92), 1e-8))

    def sag(x, y):
        u = min(math.hypot(x - cx, y - cy) / d_max, 1.0)
        return sag_c * (1.0 - u * u)

    ring_pts = []
    for r in range(1, rings + 1):
        u = r / rings
        ring_pts.append([
            (cx + u * (x - cx), cy + u * (y - cy),
             -sag(cx + u * (x - cx), cy + u * (y - cy)))
            for x, y in shape
        ])

    verts = [[cx, cy, -sag(cx, cy)]]
    for ring in ring_pts:
        verts.extend([list(p) for p in ring])

    faces = []
    for i in range(n):
        faces.append([0, 1 + i, 1 + (i + 1) % n])
    for r in range(rings - 1):
        i0 = 1 + r * n
        i1 = 1 + (r + 1) * n
        for i in range(n):
            a, b = i0 + i, i0 + (i + 1) % n
            c, d = i1 + (i + 1) % n, i1 + i
            faces.append([a, b, c])
            faces.append([a, c, d])

    back = len(verts)
    verts.append([cx, cy, thick - 0.25 * sag(cx, cy)])
    for ring in ring_pts:
        verts.extend([[p[0], p[1], thick + 0.25 * p[2]] for p in ring])
    for i in range(n):
        faces.append([back, back + 1 + (i + 1) % n, back + 1 + i])
    for r in range(rings - 1):
        i0 = back + 1 + r * n
        i1 = back + 1 + (r + 1) * n
        for i in range(n):
            a, b = i0 + i, i0 + (i + 1) % n
            c, d = i1 + (i + 1) % n, i1 + i
            faces.append([a, c, b])
            faces.append([a, d, c])
    f0 = 1 + (rings - 1) * n
    b0 = back + 1 + (rings - 1) * n
    for i in range(n):
        a, b = f0 + i, f0 + (i + 1) % n
        c, d = b0 + (i + 1) % n, b0 + i
        faces.append([a, b, c])
        faces.append([a, c, d])

    model_y = [-v[1] for v in verts]
    y0, y1 = min(model_y), max(model_y)
    colors = []
    for my in model_y:
        u = (my - y0) / max(y1 - y0, 1e-9)   # 0 bottom, 1 top
        g = 0.24 * (1.0 - u) + 0.07 * u       # lighter below, darker at brow
        colors.append([round(g, 4), round(g * 1.02, 4), round(g * 1.06, 4)])
    return verts, faces, colors


def _clip_poly(pts, keep_left, x_cut):
    """Clip a closed polyline against a vertical line."""
    pts = [list(p) for p in pts]
    out = []
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        a_in = (a[0] <= x_cut) if keep_left else (a[0] >= x_cut)
        b_in = (b[0] <= x_cut) if keep_left else (b[0] >= x_cut)
        if a_in:
            out.append(a)
        if a_in != b_in:
            t = (x_cut - a[0]) / ((b[0] - a[0]) or 1e-12)
            out.append([x_cut, a[1] + t * (b[1] - a[1])])
    return out


def apply_panto(pos, rot, deg=8.0, pivot=(0.0, 0.88, 0.70)):
    """Rotate a part around world X through the hinge so the front nods 8°."""
    rot = list(rot or [0.0, 0.0, 0.0])
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    x, y, z = pos
    py, pz = y - pivot[1], z - pivot[2]
    y2 = pivot[1] + py * c - pz * s
    z2 = pivot[2] + py * s + pz * c
    rot[0] = rot[0] + deg
    return [float(x), float(y2), float(z2)], rot


def temple_mesh(sx):
    """Swept rounded-rect temple in part-local space: +Y back, +Z up, +X = world +X.
    Hinge at the origin. 148 mm long: 120 mm to the bend, ~28 mm downward hook,
    13→7 mm taper, 4 mm thick, slight inward bow + 6° toe-in.
    """
    n_arm, n_hook, n_sec = 24, 20, 8
    BEND, HOOK = 10.0, 3.5
    hook_angle = math.radians(80.0)
    center = []
    for i in range(n_arm):
        tt = BEND * i / (n_arm - 1)
        bow = -sx * 0.38 * math.sin(math.pi * tt / BEND)
        center.append((bow, tt, 0.0))
    hook_r = HOOK / hook_angle
    for i in range(1, n_hook + 1):
        u = i / n_hook
        th = hook_angle * u
        y = BEND + hook_r * math.sin(th)
        z = -hook_r * (1.0 - math.cos(th))
        bow = -sx * 0.38 * (1.0 - 0.30 * u)
        center.append((bow, y, z))
    ang = sx * math.radians(6.0)
    ca, sa = math.cos(ang), math.sin(ang)
    lined = []
    for x, y, z in center:
        lined.append((x * ca - y * sa, x * sa + y * ca, z))
    center = np.asarray(lined, dtype=np.float64)

    def half_h(s):
        if s <= 10.0:
            u = s / 10.0
            return 0.75 * (1.0 - u) + 0.45 * u
        u = min(1.0, (s - 10.0) / 3.5)
        return 0.45 * (1.0 - 0.12 * u)

    def half_w(_s):
        return 0.20  # 4 mm thick

    # parallel-transport frames
    up = np.array([0.0, 0.0, 1.0])
    frames = []
    for i, p in enumerate(center):
        if i < len(center) - 1:
            T = center[i + 1] - p
        else:
            T = p - center[i - 1]
        T = T / (np.linalg.norm(T) + 1e-12)
        side = np.cross(T, up)
        if np.linalg.norm(side) < 1e-8:
            side = np.array([float(sx), 0.0, 0.0])
        side = side / (np.linalg.norm(side) + 1e-12)
        U = np.cross(side, T)
        U = U / (np.linalg.norm(U) + 1e-12)
        frames.append((p, side, U))
        up = U

    # rounded-rect cross section in (side, up)
    def section_offsets(hh, hw):
        return [
            (hw, hh * 0.72), (hw * 0.62, hh), (-hw * 0.62, hh), (-hw, hh * 0.72),
            (-hw, -hh * 0.72), (-hw * 0.62, -hh), (hw * 0.62, -hh), (hw, -hh * 0.72),
        ]

    raw_s = [10.0 * i / (n_arm - 1) for i in range(n_arm)] + [
        10.0 + 3.5 * i / n_hook for i in range(1, n_hook + 1)
    ]
    verts = []
    for (p, side, U), s in zip(frames, raw_s):
        hh, hw = half_h(s), half_w(s)
        for a, b in section_offsets(hh, hw):
            q = p + a * side + b * U
            verts.append([round(float(q[0]), 4), round(float(q[1]), 4), round(float(q[2]), 4)])

    faces = []
    ns = n_sec
    nr = len(frames)
    for i in range(nr - 1):
        for j in range(ns):
            a = i * ns + j
            b = i * ns + (j + 1) % ns
            c = (i + 1) * ns + (j + 1) % ns
            d = (i + 1) * ns + j
            faces.append([a, b, c])
            faces.append([a, c, d])
    # hinge cap (i=0) and tip cap (i=nr-1)
    # hinge: fan so thickness face is hidden inside the wrap
    h0 = 0
    for j in range(1, ns - 1):
        faces.append([h0, h0 + j + 1, h0 + j])
    t0 = (nr - 1) * ns
    for j in range(1, ns - 1):
        faces.append([t0, t0 + j, t0 + j + 1])
    return verts, faces


PANT = 8.0
WRAP_YAW = 0.0  # frame wrap is carried by end-piece extrusion + bowed temples
HINGE_PIVOT = (0.0, 0.88, 0.70)

outer = _catmull_rom_closed(
    smooth_curves_keep_corners(flatten_brow(CONTOURS["front_outer"]),
                              corner_deg=32.0, iters=5, lam=0.28), 400)
# Compensate Laplacian shrinkage so the traced width (and 3/4 coverage) stays put.
_ow = max(p[0] for p in flatten_brow(CONTOURS["front_outer"])) - min(p[0] for p in flatten_brow(CONTOURS["front_outer"]))
_nw = max(p[0] for p in outer) - min(p[0] for p in outer)
if _nw > 0:
    _s = _ow / _nw
    outer = np.asarray(outer, dtype=np.float64) * _s
lens_L = _catmull_rom_closed(_grow(CONTOURS["lens_L"], 1.03), 180)
lens_R = _catmull_rom_closed(_grow(CONTOURS["lens_R"], 1.03), 180)
# Official front: camera ring on image-left, LED on image-right.
led_hint = CONTOURS["cam_hint"]    # image-right end piece
cam_hint = CONTOURS["led_hint"]    # image-left end piece

# Single 5.5 mm slab: 4.5 mm extrude + 0.5 mm fillet on EACH cap = 5.5 mm.
# bevel_segments=8 turns the old 3-step terrace into one smooth fillet.
FILLET = 0.05             # 0.5 mm profile
RIM_DEPTH = 0.45
TEMPLE_THICK = 0.40       # 4 mm acetate
X_MAX = max(p[0] for p in outer)
X_MIN = min(p[0] for p in outer)
HX = X_MAX - 0.21         # temple center lines up with the lofted wrap

end_shape_R = _clip_poly(outer, keep_left=False, x_cut=X_MAX - 1.38)
end_shape_L = _clip_poly(outer, keep_left=True, x_cut=X_MIN + 1.38)

parts = []

holes = [list(reversed(face_shape(lens_L))),
         list(reversed(face_shape(lens_R)))]
front_pos, front_rot = apply_panto([0.0, 0.04, 0.0], [-90.0, 0.0, 0.0], PANT, HINGE_PIVOT)
parts.append(part(
    "front_shell",
    {"type": "extrude", "shape": face_shape(outer), "holes": holes,
     "depth": RIM_DEPTH, "bevel": FILLET, "bevel_segments": 32,
     "curve_segments": 16, "steps": 1},
    ACETATE, front_pos, rot=front_rot,
    explode=[0.0, -6.4, 1.4], at=0.80, fly=0.032,
    ghost=True, **FRONT_GLOSS,
))

# Curved (base-4) gradient glass: transmission so the temple reads faintly
# through, clearcoat + env so a soft studio streak bends across the bulge.
# opacity 1 keeps depthWrite on; see-through comes from transmission.
for side, lpts, ex in (("L", lens_L, -7.4), ("R", lens_R, 7.4)):
    lv, lf, lc = lens_mesh(lpts)
    lp, lr = apply_panto([0.0, 0.038, 0.0], [-90.0, 0.0, 0.0], PANT, HINGE_PIVOT)
    parts.append(part(
        f"lens_{side}",
        {"type": "poly", "verts": lv, "faces": lf, "colors": lc},
        [1.0, 1.0, 1.0], lp, metal=0.0, rough=0.06,
        rot=lr, explode=[ex * 0.75, -8.2, 1.1], at=0.885, fly=0.025,
        gloss=True, clearcoat=1.0, clearcoat_rough=0.20,
        transmission=0.58, thickness=0.30, ior=1.52,
        attenuation_color=[0.11, 0.12, 0.13],
        vertex_colors=True, depth_write=True,
        env_k=1.25, side="double",
    ))

# End-piece wrap: loft that starts inside the front slab and overlaps the
# temple start so the junction shares one satin finish (no visible slug).
for side, sx in (("L", -1), ("R", 1)):
    wrap_x = (X_MAX - 0.32) if sx > 0 else (X_MIN + 0.32)
    ep, er = apply_panto([wrap_x, 0.08, 0.92], [0.0, 0.0, 90.0], PANT, HINGE_PIVOT)
    parts.append(part(
        f"end_piece_{side}",
        {"type": "loft", "ring": 48, "belt": 0.50, "secs": [
            [0.00, 0.28, -0.68, 0.68, 2.8, 2.8],
            [0.42, 0.24, -0.72, 0.72, 2.6, 2.6],
            [0.75, 0.21, -0.74, 0.74, 2.5, 2.5],
            [1.05, 0.20, -0.75, 0.75, 2.5, 2.5],
        ]},
        ACETATE, ep, rot=er,
        explode=[sx * 4.6, -3.2, 1.2], at=0.812, fly=0.028,
        ghost=True, **TEMPLE_GLOSS,
    ))

# Temples: swept mesh, 148 mm, bowed, hooked.
for side, hx, sx in (("L", -HX, -1), ("R", HX, 1)):
    verts, faces = temple_mesh(sx)
    parts.append(part(
        f"temple_shell_{side}",
        {"type": "poly", "verts": verts, "faces": faces},
        ACETATE, [hx - sx * 0.14, 0.95, 0.92],
        explode=[sx * 9.2, 3.8, 0.5], at=0.82, fly=0.03,
        ghost=True, **TEMPLE_GLOSS,
    ))
    parts.append(part(
        f"speaker_{side}",
        {"type": "box", "size": [0.045, 0.22, 0.012], "bevel": 0.004},
        list(ACETATE), [hx - sx * 0.14, 6.15, 0.34],
        explode=[sx * 5.2, 6.5, 3.2], at=0.855, fly=0.028,
        gloss=True, rough=0.55, clearcoat=0.05, env_k=0.08,
    ))

# Camera: glossy black lens + thin metallic ring, slightly proud of the
# front so it reads in both the head-on and the official-style 3/4.
CAM_X, CAM_Z, CAM_Y = cam_hint[0] - 0.08, cam_hint[1] + 0.08, -0.025
cp, cr = apply_panto([CAM_X, CAM_Y, CAM_Z], [90.0, 0.0, 0.0], PANT, HINGE_PIVOT)
parts.append(part(
    "cam_ring", {"type": "torus", "r": 0.175, "tube": 0.026},
    [0.58, 0.59, 0.61], cp, metal=0.88, rough=0.18,
    rot=cr, explode=[3.55, -6.7, 3.15], at=0.85, fly=0.03,
    gloss=True, clearcoat=0.35, clearcoat_rough=0.22, env_k=1.15,
))
ip, ir = apply_panto([CAM_X, CAM_Y - 0.01, CAM_Z], [90.0, 0.0, 0.0], PANT, HINGE_PIVOT)
parts.append(part(
    "camera", {"type": "cyl", "r": 0.145, "h": 0.04},
    [0.02, 0.02, 0.025], ip, metal=0.15, rough=0.08,
    rot=ir, explode=[3.6, -6.8, 3.2], at=0.851, fly=0.03,
    gloss=True, clearcoat=1.0, clearcoat_rough=0.08, env_k=1.7,
))
LED_X, LED_Z = led_hint[0] + 0.08, led_hint[1] + 0.08
lp, lr = apply_panto([LED_X, -0.02, LED_Z], [90.0, 0.0, 0.0], PANT, HINGE_PIVOT)
parts.append(part(
    "cam_led", {"type": "cyl", "r": 0.075, "h": 0.03},
    [0.06, 0.065, 0.07], lp, rough=0.16, metal=0.35,
    rot=lr, explode=[-3.5, -6.6, 3.5], at=0.852, fly=0.03,
    gloss=True, clearcoat=0.55, clearcoat_rough=0.18, env_k=0.7,
    emit=[0.85, 0.96, 1.0], emitStrength=0,
))

# Illustrative camera module internals (hidden inside the end piece when assembled;
# revealed by the scene-7 cutaway). Not a likeness silhouette change.
_stack_ex = [3.58, -6.75, 3.18]
for name, y_off, geo, color, extra in (
    ("cam_lens_1", 0.34, {"type": "cyl", "r": 0.155, "h": 0.090}, [0.70, 0.78, 0.84],
     {"transmission": 0.86, "thickness": 0.14, "ior": 1.52, "attenuation_color": [0.40, 0.50, 0.60],
      "gloss": True, "clearcoat": 0.8, "clearcoat_rough": 0.06, "env_k": 1.2, "rough": 0.06, "metal": 0.04}),
    ("cam_lens_2", 0.50, {"type": "cyl", "r": 0.135, "h": 0.075}, [0.58, 0.68, 0.76],
     {"transmission": 0.80, "thickness": 0.12, "ior": 1.55, "attenuation_color": [0.32, 0.42, 0.55],
      "gloss": True, "clearcoat": 0.75, "clearcoat_rough": 0.08, "env_k": 1.1, "rough": 0.08, "metal": 0.05}),
):
    sp, sr = apply_panto([CAM_X, CAM_Y + y_off, CAM_Z], [90.0, 0.0, 0.0], PANT, HINGE_PIVOT)
    parts.append(part(
        name, geo, color, sp, rot=sr, explode=list(_stack_ex), at=0.849, fly=0.028,
        ghost=False, **extra,
    ))
sp, sr = apply_panto([CAM_X, CAM_Y + 0.66, CAM_Z], [90.0, 0.0, 0.0], PANT, HINGE_PIVOT)
parts.append(part(
    "cam_sensor", {"type": "box", "size": [0.28, 0.048, 0.28], "bevel": 0.008},
    [0.08, 0.16, 0.22], sp, rot=sr, metal=0.42, rough=0.30,
    explode=list(_stack_ex), at=0.850, fly=0.028, ghost=False, env_k=0.75,
    gloss=True, clearcoat=0.3, clearcoat_rough=0.32,
))
lp, lr = apply_panto([CAM_X + 0.18, CAM_Y + 0.60, CAM_Z + 0.10], [90.0, 0.0, 0.0], PANT, HINGE_PIVOT)
parts.append(part(
    "cam_ir_led", {"type": "cyl", "r": 0.070, "h": 0.055},
    [0.62, 0.18, 0.08], lp, rot=lr, rough=0.20, metal=0.22,
    explode=[3.50, -6.70, 3.25], at=0.8505, fly=0.026, ghost=False,
    gloss=True, clearcoat=0.45, clearcoat_rough=0.18, env_k=0.65,
    emit=[1.0, 0.32, 0.08], emitStrength=0,
))

# Internals stay inside the temples for the explode beat (not visible assembled).
parts.append(part(
    "battery", {"type": "box", "size": [0.10, 1.40, 0.16], "bevel": 0.04},
    [0.78, 0.62, 0.20], [HX - 0.14, 4.6, 0.88], metal=0.55, rough=0.38,
    explode=[8.6, 2.0, -3.2], at=0.86, fly=0.028, env_k=0.4,
))
parts.append(part(
    "soc", {"type": "box", "size": [0.09, 1.20, 0.14], "bevel": 0.03},
    [0.16, 0.46, 0.22], [-HX + 0.14, 4.1, 0.88], metal=0.18, rough=0.42,
    explode=[-8.4, 1.4, -3.0], at=0.87, fly=0.028,
))
parts.append(part(
    "mic", {"type": "cyl", "r": 0.06, "h": 0.08},
    [0.62, 0.62, 0.64], [HX - 0.48, 1.35, 0.70], metal=0.45, rough=0.35,
    rot=[90, 0, 0], explode=[6.8, -2.2, -2.4], at=0.862, fly=0.024,
))
for side, hx, sx in (("L", -HX, -1), ("R", HX, 1)):
    parts.append(part(
        f"driver_{side}", {"type": "cyl", "r": 0.08, "h": 0.06},
        [0.72, 0.48, 0.20], [hx - sx * 0.14, 6.1, 0.88], metal=0.50, rough=0.35,
        rot=[0, 90, 0], explode=[sx * 5.0, 6.2, -2.6], at=0.858, fly=0.026,
    ))

wink = [
    [0.00, 0.0], [0.012, 0.0],
    [0.017, 2.1], [0.026, 0.18],
    [0.032, 1.9], [0.042, 0.16],
    [1.00, 0.0],
]
# Scene 7 window [0.473, 0.557]: fade the camera-side end piece after the assembled
# macro so the lens stack + IR LED read as a cutaway. Other windows never see this u.
actions = [
    {"parts": ["cam_led"], "emit": wink},
    {"parts": ["end_piece_L", "front_shell"], "alpha": [
        [0.00, 1], [0.500, 1], [0.522, 0.10], [0.554, 0.10], [0.557, 1], [1.00, 1],
    ]},
    {"parts": ["camera"], "alpha": [
        [0.00, 1], [0.500, 1], [0.522, 0.05], [0.554, 0.05], [0.557, 1], [1.00, 1],
    ]},
    {"parts": ["cam_ir_led"], "emit": [
        [0.00, 0.0], [0.505, 0.0], [0.522, 1.55], [0.554, 1.55], [0.557, 0.0], [1.00, 0.0],
    ]},
]


def u(sec):
    return round(sec / T, 5)


sheet_alpha = [
    [0.00, 1],
    [u(1.15), 1],
    [u(2.25), 0],
    [0.92, 0],
    [0.955, 1],
    [1.00, 1],
]
extras = [
    {
        "type": "sheet",
        "size": [22.0, 30.0, 0.022],
        "pos": [1.3, 6.4, -2.36],
        "color": [0.95, 0.93, 0.89],
        "omr": True,
        "map_w": 2048,
        "map_h": 2896,
        "alpha": sheet_alpha,
    },
    {
        "type": "pen",
        "length": 13.2,
        "r": 0.22,
        "pos": [9.15, 3.6, -2.12],
        "rot": [0, 0, 22],
        "color": [0.05, 0.05, 0.055],
        "alpha": sheet_alpha,
    },
]


def world_of(pos):
    """Object-space point after root.rot_deg [10, 0, -16] (Three.js Euler ZYX = Rx then Ry then Rz)."""
    rx, ry, rz = (math.radians(a) for a in (10.0, 0.0, -16.0))
    x, y, z = pos
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    y, z = y * cx - z * sx, y * sx + z * cx
    x, z = x * cy + z * sy, -x * sy + z * cy
    x, y = x * cz - y * sz, x * sz + y * cz
    return [x, y, z]


def make_cam(yaw, pitch, dist, look):
    yr, pr = math.radians(yaw), math.radians(pitch)
    pos = [
        look[0] + dist * math.sin(yr) * math.cos(pr),
        look[1] - dist * math.cos(yr) * math.cos(pr),
        look[2] + dist * math.sin(pr),
    ]
    return [round(c, 4) for c in pos], [round(c, 4) for c in look]


def exploded(pos, explode):
    gK = 0.35
    return [pos[i] + explode[i] * gK for i in range(3)]


LOOK = world_of([0.25, 2.40, 0.45])
LOOK_CAM = world_of([-6.6529, -0.056, 0.786])
LOOK_STACK = world_of([-6.70, 0.55, 0.82])
LOOK_SPK = world_of([-6.75, 6.15, 0.55])

# Dense keys (gap <= 1.55/39) so house-look rhythm enrichment does not insert
# random internal callouts. Consecutive scenes use distinct yaw/pitch/side.
# Hook / loop: 3/4 high, whole pair, ~65-75% width above the caption band.
cam_spec = [
    (0.000, 48, 24, 44.0, LOOK),
    (0.028, 48, 24, 44.0, LOOK),
    (0.078, 48, 24, 44.0, LOOK),
    (0.079, 28, 32, 50.0, LOOK),
    (0.114, 22, 34, 49.0, LOOK),
    (0.149, 64, 14, 50.0, world_of([0.40, 3.40, 0.35])),
    (0.181, 68, 12, 49.0, world_of([0.50, 3.80, 0.32])),
    (0.213, -42, 20, 48.0, LOOK),
    (0.241, -46, 18, 47.0, LOOK),
    (0.270, 18, 42, 48.0, world_of([0.20, 2.80, 0.20])),
    (0.302, 12, 46, 47.0, world_of([0.15, 2.60, 0.15])),
    (0.334, 78, 12, 46.0, world_of([1.60, 4.40, 0.70])),
    (0.364, 82, 10, 45.0, world_of([1.80, 4.80, 0.72])),
    (0.394, -58, 18, 48.0, LOOK),
    (0.432, -62, 16, 47.0, LOOK),
    (0.452, -64, 15, 46.5, LOOK),
    (0.473, 10, 20, 3.5, LOOK_CAM),
    (0.500, 14, 18, 3.2, LOOK_CAM),
    (0.528, 48, 12, 3.3, LOOK_STACK),
    (0.556, 54, 10, 3.0, LOOK_STACK),
    (0.557, 58, 10, 20.0, LOOK_SPK),
    (0.585, 62, 8, 19.0, LOOK_SPK),
    (0.614, 40, 26, 50.0, LOOK),
    (0.645, 36, 28, 49.0, LOOK),
    (0.676, -28, 34, 48.0, LOOK),
    (0.710, -22, 36, 47.0, LOOK),
    (0.745, 52, 10, 48.0, world_of([0.30, 4.40, 0.35])),
    (0.775, 55, 8, 47.0, world_of([0.30, 4.80, 0.32])),
    (0.804, -32, 22, 44.0, LOOK),
    (0.836, -28, 20, 43.0, LOOK),
    (0.869, 44, 16, 44.0, LOOK),
    (0.894, 46, 15, 43.5, LOOK),
    # 49.28 = 44 * 1.12, matching _hook_push_from_frame_zero's widened first key
    # so the whole last beat (not just u=1) matches frame 0 for the loop.
    (0.918, 48, 24, 49.28, LOOK),
    (0.960, 48, 24, 49.28, LOOK),
    (1.000, 48, 24, 49.28, LOOK),
]
cam = {
    "keys": [[round(u_, 5), *make_cam(yaw, pitch, dist, look)] for u_, yaw, pitch, dist, look in cam_spec],
    "ease": "sine",
}

# Per-beat auto-frame: camera module / lens-stack cutaway / speakers.
# Other beats default to the opaque assembled (or exploded) glasses.
_FOCUS = [
    (0.00000, 0.47277, None),
    (0.47277, 0.52200, {"camera", "cam_ring", "cam_led"}),
    (0.52200, 0.55693, {"cam_lens_1", "cam_lens_2", "cam_sensor", "cam_ir_led"}),
    (0.55693, 0.61386, {"speaker_L", "speaker_R", "driver_L", "driver_R",
                        "temple_shell_L", "temple_shell_R"}),
    (0.61386, 1.00000, None),
]

obj = {
    "_doc": "traced wayfarer-like smart glasses, glossy #0b0b0c acetate, no brand; tools/obj_ai_glasses.py; 1 unit = 10 mm",
    "master_seconds": T,
    "bg": list(CREAM),
    "env": 0.52,
    "lens": 40,
    "near": 0.12,
    "view_offset": 0.14,
    "frame_dolly": 1.0,
    "hero_look_down": 0.0,
    "hero_tilt": 0,
    "hero_yaw": 0,
    "hero_dolly": 1.0,
    "push_in_amount": 0.05,
    "hemi": 0.06,
    "lights": [
        [[0.4, -3, 20], 1.28, [1.0, 0.99, 0.97]],
        [[-8, -4, 4], 0.26, [0.55, 0.65, 1.0]],
        [[6, 14, 6], 0.62, [1.0, 0.97, 0.93]],
        [[-4, 9, 8], 0.36, [1.0, 0.98, 0.95]],
        [[0.3, -18, 15], 1.05, [1.0, 1.0, 0.98]],
        [[16, 3, 8], 0.58, [0.96, 0.98, 1.0]],
    ],
    "contact_shadow": {"pos": [1.3, 6.4, -2.38], "size": [24, 32], "opacity": 0.16, "color": list(SHADOW)},
    "timeline": {"overshoot": 1.4, "float": 0, "float_cycles": 2, "pulse": 0.03,
                 "shake": 0, "ghost": True, "ghost_scale": 0.35, "ghost_alpha0": 0.30,
                 "ghost_smoked": True},
    "intro": {"start": 1.2 / T, "end": 2.15 / T, "stagger": 0.28},
    "root": {"rot_deg": [10, 0, -16]},
    "parts": parts,
    "actions": actions,
    "extras": extras,
    "camera": cam,
    "focus_parts": focus_part_keys(_FOCUS),
    "stage": {"bloom": False},
    "parts_index": {
        "front_shell": "traced wayfarer front (splined outer minus lens openings, 8 deg panto)",
        "lens_L": "left base-4 gradient glass",
        "lens_R": "right base-4 gradient glass",
        "temple_shell_L": "left acetate temple, wrap through ear hook (one mesh)",
        "temple_shell_R": "right acetate temple, wrap through ear hook (one mesh)",
        "speaker_L": "subtle dark speaker slit on the left temple underside",
        "speaker_R": "subtle dark speaker slit on the right temple underside",
        "cam_ring": "thin metallic camera ring on the image-left end piece",
        "camera": "glossy black camera lens inside that ring",
        "cam_led": "small glossy status LED on the image-right end piece",
        "cam_lens_1": "second camera element behind the outer lens (cutaway)",
        "cam_lens_2": "third camera element (cutaway)",
        "cam_sensor": "camera sensor die behind the lens stack (cutaway)",
        "cam_ir_led": "illustrative IR LED beside the sensor (cutaway)",
        "battery": "flat cell in the right temple (illustrative, hidden when assembled)",
        "soc": "board in the left temple (illustrative, hidden when assembled)",
        "mic": "hinge-adjacent microphone (illustrative)",
        "driver_L": "left speaker driver (illustrative)",
        "driver_R": "right speaker driver (illustrative)",
    },
}

out = ROOT / "shotlib/objects/ai_glasses.json"
out.write_text(json.dumps(obj, indent=2))
print("wrote", out, "parts", len(parts),
      "outer", len(outer),
      "width", round(X_MAX - X_MIN, 2),
      "panto", PANT)

