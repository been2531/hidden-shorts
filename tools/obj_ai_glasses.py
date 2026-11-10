"""Generic modern smart glasses (Wayfarer-like glossy acetate, NO brand marks).
1 unit = 10 mm. Glossy black acetate with clearcoat, filleted wayfarer rims,
dark gradient lenses, metal hinge/rivets, tapered curved temples with speaker
grille + capture button + touchpad, camera+LED at the front corner.
Hook: glasses on a generic answer sheet, camera LED blinks (no cream finger).
Silhouette referenced from public Ray-Ban Meta Wayfarer photos without copying
wordmarks or logos.
Run: python3 tools/obj_ai_glasses.py
"""
import json, math
from pathlib import Path

T = 39.0
CREAM = [0.957, 0.937, 0.894]
SHADOW = [196 / 255, 187 / 255, 174 / 255]
ACETATE = [0.028, 0.029, 0.032]
ACETATE_SOFT = [0.038, 0.039, 0.042]


def part(name, geo, color, pos, *, metal=0, rough=0.4, alpha=None, explode=None,
         explode_rot=None, at=0.2, fly=0.03, rot=None, emit=None, emitStrength=None,
         side=None, ghost=None, sub=None, env_k=None, gloss=None,
         clearcoat=None, clearcoat_rough=None):
    d = {"name": name, "geo": geo, "color": color, "pos": pos, "at": round(at, 5), "fly": fly}
    if metal: d["metal"] = metal
    if rough is not None: d["rough"] = rough
    if alpha is not None: d["alpha"] = alpha
    if explode: d["explode"] = explode
    if explode_rot: d["explode_rot"] = explode_rot
    if rot: d["rot"] = rot
    if emit: d["emit"] = emit
    if emitStrength is not None: d["emitStrength"] = emitStrength
    if side: d["side"] = side
    if ghost is not None: d["ghost"] = ghost
    if sub: d["sub"] = sub
    if env_k is not None: d["env_k"] = env_k
    if gloss is not None: d["gloss"] = gloss
    if clearcoat is not None: d["clearcoat"] = clearcoat
    if clearcoat_rough is not None: d["clearcoat_rough"] = clearcoat_rough
    return d


def rounded_trap(w_top, w_bot, h, r=0.72, seg=8):
    """Wayfarer outline in shape XY (x right, y up). Clockwise from top-left.
    r may be a single radius or (tl, tr, br, bl)."""
    tl = (-w_top,  h / 2)
    tr = ( w_top,  h / 2)
    br = ( w_bot, -h / 2)
    bl = (-w_bot, -h / 2)
    if isinstance(r, (int, float)):
        r = (r, r, r, r)

    def nrm(vx, vy):
        L = math.hypot(vx, vy) or 1
        return vx / L, vy / L

    pts = []
    seq = [
        (tl, bl, tr, r[0]),
        (tr, tl, br, r[1]),
        (br, tr, bl, r[2]),
        (bl, br, tl, r[3]),
    ]
    for (cx, cy), (px, py), (nx, ny), rr in seq:
        ix, iy = nrm(cx - px, cy - py)
        ox, oy = nrm(nx - cx, ny - cy)
        sx, sy = cx - ix * rr, cy - iy * rr
        ex, ey = cx + ox * rr, cy + oy * rr
        cix, ciy = nrm(iy, -ix)
        mx, my = sx + cix * rr, sy + ciy * rr
        a0 = math.atan2(sy - my, sx - mx)
        a1 = math.atan2(ey - my, ex - mx)
        if a1 > a0:
            a1 -= 2 * math.pi
        for k in range(seg + 1):
            a = a0 + (a1 - a0) * (k / seg)
            pts.append([mx + rr * math.cos(a), my + rr * math.sin(a)])
    return pts


def face_shape(pts):
    # Extrude lives in XY and depth +Z. rot [-90,0,0] maps shape-Y -> -world-Z
    # and depth-Z -> world-Y. Flip shape Y so top of the frame is +world Z.
    return [[x, -y] for x, y in pts]


parts = []

RIM_DEPTH = 0.62          # ~6.2 mm acetate front
EYE_X = 3.50
# Real Wayfarer proportion: ~140 mm wide x ~42 mm tall (~3.3:1), slight trap.
# Previous 2.58/1.78/2.52 read as a visor (almost 4.8:1, bottoms too pinched).
W_TOP, W_BOT, H = 2.55, 2.30, 3.72
# Top-outer a touch squarer (camera lives there); bottoms drop and round like RB2140.
RIM_R = (0.48, 0.40, 0.90, 0.88)
LENS_W_TOP, LENS_W_BOT, LENS_H = 2.03, 1.84, 2.50
LENS_R = (0.38, 0.32, 0.72, 0.70)
# Hole is the same opening, shifted down so the brow stays chunky (~7.2 mm)
# and the bottom rim is a bit thinner (~5.0 mm).
HOLE_SHIFT = -0.11
rim_pts_R = rounded_trap(W_TOP, W_BOT, H, r=RIM_R, seg=10)
lens_pts_R = rounded_trap(LENS_W_TOP, LENS_W_BOT, LENS_H, r=LENS_R, seg=10)
lens_pts_R = [[x, y + HOLE_SHIFT] for x, y in lens_pts_R]
grad_pts_R = rounded_trap(LENS_W_TOP - 0.06, LENS_W_BOT * 0.92, LENS_H * 0.48,
                          r=(0.32, 0.26, 0.34, 0.32), seg=8)
# Gradient sits in the upper half of the opening.
grad_pts_R = [[x, y + HOLE_SHIFT + LENS_H * 0.22] for x, y in grad_pts_R]
rim_pts_L = [[-x, y] for x, y in rim_pts_R]
lens_pts_L = [[-x, y] for x, y in lens_pts_R]
grad_pts_L = [[-x, y] for x, y in grad_pts_R]

GLOSS = dict(gloss=True, clearcoat=0.88, clearcoat_rough=0.14, env_k=1.48,
             metal=0.08, rough=0.11)

for side, x, ex, rim_pts, lens_pts, grad_pts in (
    ("L", -EYE_X, -7.4, rim_pts_L, lens_pts_L, grad_pts_L),
    ("R", EYE_X, 7.4, rim_pts_R, lens_pts_R, grad_pts_R),
):
    # Slight wrap: yaw each rim a few degrees so the outer edge sits further back.
    wrap = -4.0 if side == "R" else 4.0
    # Hollow acetate rim: polygonal hole so the sheet shows through the lenses.
    hole = list(reversed(face_shape(lens_pts)))
    parts.append(part(
        f"rim_shell_{side}",
        {"type": "extrude", "shape": face_shape(rim_pts), "holes": [hole],
         "depth": RIM_DEPTH, "bevel": 0.13},
        ACETATE, [x, 0.04, 0.12], rot=[-90, wrap, 0],
        explode=[ex, -6.0, 0.5], at=0.80, fly=0.032, side="double",
        ghost=True, **GLOSS,
    ))
    # Dark gradient sunglass lens seated in the opening (slightly in front).
    parts.append(part(
        f"lens_{side}",
        {"type": "extrude", "shape": face_shape(lens_pts), "depth": 0.08, "bevel": 0.02},
        [0.16, 0.175, 0.185], [x, -0.02, 0.12], metal=0.52, rough=0.05,
        rot=[-90, wrap, 0], explode=[ex * 0.8, -8.2, 1.1], at=0.885, fly=0.025,
        side="double", alpha=0.40, env_k=1.70,
    ))
    # Upper gradient overlay (darker top half).
    parts.append(part(
        f"lens_grad_{side}",
        {"type": "extrude", "shape": face_shape(grad_pts), "depth": 0.045, "bevel": 0.016},
        [0.055, 0.060, 0.068], [x, -0.05, 0.12], metal=0.54, rough=0.042,
        rot=[-90, wrap, 0], explode=[ex * 0.8, -8.4, 1.3], at=0.888, fly=0.025,
        side="double", alpha=0.38, env_k=1.58,
    ))

# Saddle bridge — upper connector only, so the keyhole (inverted-U) stays open.
parts.append(part(
    "bridge_shell", {"type": "box", "size": [1.72, 0.58, 1.18], "bevel": 0.28},
    ACETATE, [0.0, 0.14, 1.32],
    explode=[0.0, -5.0, 2.6], at=0.81, fly=0.03, ghost=True, **GLOSS,
))
for side, x in (("L", -0.70), ("R", 0.70)):
    parts.append(part(
        f"nosepad_{side}", {"type": "box", "size": [0.42, 0.22, 0.56], "bevel": 0.10},
        [0.52, 0.49, 0.46], [x, 0.32, -1.18], metal=0.04, rough=0.55,
        explode=[x * 2.4, 2.2, -2.6], at=0.86, fly=0.025,
    ))

# Temples: thick oval housing at the hinge, taper and a gentle drop at the ear.
# Parent sits at the hinge; mid / rear / ear pieces are subs so they ghost together.
for side, hx, sx in (("L", -5.82, -1), ("R", 5.82, 1)):
    ear_rot = [8, 0, 0]
    parts.append(part(
        f"temple_shell_{side}",
        {"type": "box", "size": [1.14, 3.35, 1.16], "bevel": 0.22},
        ACETATE, [hx + sx * 0.04, 1.72, 0.62],
        explode=[sx * 9.2, 3.8, 0.5], at=0.82, fly=0.03, side="double",
        ghost=True, **GLOSS,
        sub=[
            # One long slightly dropped oval arm (continuous side silhouette).
            {"geo": {"type": "box", "size": [0.88, 8.60, 0.78], "bevel": 0.18},
             "pos": [sx * 0.08, 4.80, -0.08], "rot": [4, 0, 0], "color": ACETATE,
             "metal": 0.08, "rough": 0.11, "gloss": True,
             "clearcoat": 0.88, "clearcoat_rough": 0.14, "env_k": 1.45},
        ],
    ))
    # 5-barrel metal hinge at the front of the temple.
    barrels = []
    for i, dz in enumerate((-0.30, -0.15, 0.0, 0.15, 0.30)):
        barrels.append({
            "geo": {"type": "cyl", "r": 0.09, "h": 0.22},
            "pos": [sx * -0.18, -0.02, dz], "rot": [0, 90, 0],
            "color": [0.62, 0.63, 0.66], "metal": 0.88, "rough": 0.22, "env_k": 1.35,
        })
    parts.append(part(
        f"hinge_{side}",
        {"type": "box", "size": [0.36, 0.40, 0.78], "bevel": 0.08},
        [0.56, 0.57, 0.60], [hx, 0.22, 0.64], metal=0.86, rough=0.22,
        explode=[sx * 6.2, -1.2, 2.0], at=0.84, fly=0.028, env_k=1.3,
        sub=barrels,
    ))
    # Classic wayfarer rivets on the front near each temple (two, stacked).
    for i, z in enumerate((1.15, 0.18)):
        parts.append(part(
            f"rivet_{side}_{i}",
            {"type": "cyl", "r": 0.075, "h": 0.06},
            [0.58, 0.59, 0.62], [hx + sx * 0.18, -0.28, z], metal=0.82, rough=0.24,
            rot=[90, 0, 0], explode=[sx * 5.4, -2.4, 1.6], at=0.842, fly=0.022, env_k=1.2,
        ))

# Camera + LED sit in the wearer's-right (our +X) top-outer front corner,
# matching the real placement: dark lens in a thin metal ring, small LED above-out.
CAM_X, CAM_Y, CAM_Z = 5.82, -0.32, 1.62
parts.append(part(
    "cam_bezel", {"type": "box", "size": [0.40, 0.26, 0.40], "bevel": 0.14},
    ACETATE, [CAM_X + 0.02, 0.00, CAM_Z + 0.02],
    explode=[3.5, -6.5, 3.0], at=0.848, fly=0.03, **GLOSS,
))
parts.append(part(
    "cam_ring", {"type": "cyl", "r": 0.20, "h": 0.07},
    [0.62, 0.63, 0.66], [CAM_X, CAM_Y, CAM_Z], metal=0.88, rough=0.18,
    rot=[90, 0, 0], explode=[3.55, -6.7, 3.15], at=0.85, fly=0.03, env_k=1.4,
))
parts.append(part(
    "camera", {"type": "cyl", "r": 0.145, "h": 0.08},
    [0.04, 0.045, 0.05], [CAM_X, CAM_Y - 0.04, CAM_Z], metal=0.55, rough=0.12,
    rot=[90, 0, 0], explode=[3.6, -6.8, 3.2], at=0.851, fly=0.03, env_k=1.2,
))
parts.append(part(
    "cam_led", {"type": "cyl", "r": 0.065, "h": 0.055},
    [0.82, 0.90, 0.96], [CAM_X + 0.22, CAM_Y, CAM_Z + 0.22], metal=0.22, rough=0.18,
    rot=[90, 0, 0], explode=[3.5, -6.6, 3.5], at=0.852, fly=0.03,
    emit=[0.85, 0.96, 1.0], emitStrength=0,
))
# Matching flush accent on the left front corner (symmetric silhouette, not a 2nd camera).
parts.append(part(
    "accent_L", {"type": "cyl", "r": 0.13, "h": 0.06},
    [0.06, 0.07, 0.08], [-5.82, -0.32, 1.62], metal=0.35, rough=0.28,
    rot=[90, 0, 0], explode=[-3.5, -6.5, 3.0], at=0.849, fly=0.03,
))

# Capture button on top of the right front temple housing.
parts.append(part(
    "capture_btn", {"type": "box", "size": [0.36, 0.58, 0.10], "bevel": 0.04},
    [0.10, 0.11, 0.12], [6.12, 1.90, 1.28], metal=0.18, rough=0.32,
    explode=[7.2, 0.4, 2.8], at=0.846, fly=0.025,
))

# Outer touchpad on the right temple (long shallow inset).
parts.append(part(
    "touch", {"type": "box", "size": [0.05, 1.85, 0.42], "bevel": 0.02},
    [0.045, 0.046, 0.050], [6.42, 3.55, 0.62], metal=0.04, rough=0.55,
    explode=[7.0, -0.6, 2.6], at=0.848, fly=0.025,
    emit=[0.45, 0.70, 1.0], emitStrength=0, gloss=False,
))
parts.append(part(
    "touch_ring", {"type": "cyl", "r": 0.36, "h": 0.045},
    [0.18, 0.28, 0.42], [6.54, 3.60, 0.66], metal=0.42, rough=0.35,
    rot=[0, 0, 90], alpha=0.0,
    explode=[7.0, -0.6, 2.6], at=0.848, fly=0.025,
    emit=[0.55, 0.82, 1.0], emitStrength=0, side="double",
))

# Open-ear speaker grille: long pill on the underside of each mid-temple.
for side, hx, sx in (("L", -5.88, -1), ("R", 5.88, 1)):
    slits = []
    for i in range(6):
        slits.append({
            "geo": {"type": "box", "size": [0.36, 0.06, 0.035], "bevel": 0.01},
            "pos": [0, -0.72 + i * 0.26, 0],
            "color": [0.04, 0.04, 0.045], "rough": 0.62, "gloss": False,
        })
    parts.append(part(
        f"speaker_{side}",
        {"type": "box", "size": [0.52, 1.78, 0.07], "bevel": 0.03},
        [0.055, 0.055, 0.06], [hx + sx * 0.02, 6.55, 0.14], metal=0.08, rough=0.55,
        explode=[sx * 5.2, 6.5, 3.2], at=0.855, fly=0.028, gloss=False,
        sub=slits,
    ))

# Illustrative internals, shaped like the real parts (flat temple LiPo, small PCB,
# disc drivers, hinge mic) so the explode reads as a plausible teardown.
parts.append(part(
    "battery", {"type": "box", "size": [0.38, 3.55, 0.70], "bevel": 0.10},
    [0.78, 0.72, 0.42], [5.90, 4.85, 0.55], metal=0.28, rough=0.42,
    explode=[8.6, 2.0, -3.2], at=0.86, fly=0.028, env_k=1.05,
    sub=[
        {"geo": {"type": "box", "size": [0.20, 0.55, 0.22], "bevel": 0.04},
         "pos": [0.14, 1.55, 0.18], "color": [0.55, 0.56, 0.58], "metal": 0.7, "rough": 0.3},
    ],
))
parts.append(part(
    "soc", {"type": "box", "size": [0.32, 2.15, 0.52], "bevel": 0.04},
    [0.10, 0.34, 0.16], [-5.88, 4.15, 0.55], metal=0.10, rough=0.55,
    explode=[-8.4, 1.4, -3.0], at=0.87, fly=0.028,
    sub=[
        {"geo": {"type": "box", "size": [0.18, 0.48, 0.30], "bevel": 0.03},
         "pos": [0.10, 0.15, 0.08], "color": [0.12, 0.12, 0.13], "metal": 0.45, "rough": 0.35},
        {"geo": {"type": "cyl", "r": 0.10, "h": 0.08},
         "pos": [0.12, -0.65, 0.10], "color": [0.72, 0.55, 0.18], "metal": 0.6, "rough": 0.3},
    ],
))
parts.append(part(
    "mic", {"type": "cyl", "r": 0.10, "h": 0.14},
    [0.18, 0.18, 0.20], [5.55, 0.85, 0.22], metal=0.35, rough=0.40,
    rot=[90, 0, 0], explode=[6.8, -2.2, -2.4], at=0.862, fly=0.024,
))
for side, hx, sx in (("L", -5.88, -1), ("R", 5.88, 1)):
    parts.append(part(
        f"driver_{side}", {"type": "cyl", "r": 0.30, "h": 0.12},
        [0.12, 0.12, 0.13], [hx, 6.55, 0.42], metal=0.25, rough=0.45,
        rot=[0, 90, 0], explode=[sx * 5.0, 6.2, -2.6], at=0.858, fly=0.026,
    ))

# Hook: camera LED double-blinks on the exam-desk sheet. No finger mesh.
wink = [
    [0.00, 0.0], [0.012, 0.0],
    [0.017, 2.1], [0.026, 0.18],
    [0.032, 1.9], [0.042, 0.16],
    [1.00, 0.16],
]
actions = [
    {"parts": ["cam_led"], "emit": wink},
]


def u(sec):
    return round(sec / T, 5)


# Generic OMR-style sheet (not an official CSAT form). Visible on the hook
# and the loop return so first frame == last frame.
extras = [
    {
        "type": "sheet",
        "size": [16.4, 22.0, 0.05],
        "pos": [0.35, 4.2, -1.42],
        "color": [0.97, 0.95, 0.90],
        "ruled": True,
        "alpha": [
            [0.00, 1],
            [u(1.15), 1],
            [u(2.25), 0],
            [0.92, 0],
            [0.955, 1],
            [1.00, 1],
        ],
    }
]

# 3/4 hero: show the full pair on the sheet at a flattering angle (not a one-eye
# macro). Taller rims already add vertical presence vs the old visor.
HERO_POS = [8.4, -21.5, 6.3]
HERO_LOOK = [0.35, 3.10, 0.48]
cam = {
    "keys": [
        [0.00,  list(HERO_POS),  list(HERO_LOOK)],
        [0.028, list(HERO_POS),  list(HERO_LOOK)],
        [0.055, [8.3, -20.2, 6.0], [0.18, 2.95, 0.46]],
        [0.16,  [6.4, -23.0, 7.0], [0.10, 2.50, 0.40]],
        [0.32,  [7.2, -21.6, 5.8], [0.15, 2.70, 0.42]],
        [0.46,  [10.2, -16.8, 4.4], [3.5, 2.20, 0.62]],
        [0.60,  [-7.0, -18.4, 4.2], [-3.1, 3.40, 0.58]],
        [0.74,  [7.0, -21.8, 6.0], [0.10, 2.70, 0.42]],
        [0.88,  [7.8, -21.4, 6.2], [0.16, 2.90, 0.46]],
        [0.95,  list(HERO_POS),  list(HERO_LOOK)],
        [1.00,  list(HERO_POS),  list(HERO_LOOK)],
    ],
    "ease": "sine",
}

obj = {
    "_doc": "generic wayfarer-like smart glasses, glossy black acetate, no brand; tools/obj_ai_glasses.py; 1 unit = 10 mm",
    "master_seconds": T,
    "bg": list(CREAM),
    "env": 1.22,
    "lens": 40,
    "near": 0.15,
    "view_offset": 0.10,
    "frame_dolly": 1.08,
    "hero_look_down": 0.12,
    "hero_tilt": 6,
    "hero_yaw": 18,
    "hero_dolly": 1.26,
    "hemi": 0.38,
    "lights": [
        [[7, -10, 11], 2.55, [1.0, 0.98, 0.94]],
        [[-8, -4, 4], 1.05, [0.64, 0.78, 1.0]],
        [[5, 10, 7], 2.20, [1.0, 0.97, 0.93]],
        [[-5, 8, 5], 1.25, [0.70, 0.82, 1.0]],
    ],
    "contact_shadow": {"pos": [0, 3.8, -2.5], "size": [16, 14], "opacity": 0.16, "color": list(SHADOW)},
    "timeline": {"overshoot": 1.4, "float": 0, "float_cycles": 2, "pulse": 0.03,
                 "shake": 0, "ghost": True, "ghost_scale": 0.35, "ghost_alpha0": 0.48},
    "intro": {"start": 1.2 / T, "end": 2.15 / T, "stagger": 0.28},
    "root": {"rot_deg": [4, 0, -8]},
    "parts": parts,
    "actions": actions,
    "extras": extras,
    "camera": cam,
    "stage": {"bloom": False},
    "parts_index": {
        "rim_shell_L": "left wayfarer acetate rim (ghost, glossy)",
        "rim_shell_R": "right wayfarer acetate rim (ghost, glossy)",
        "lens_L": "left gradient-tinted lens",
        "lens_grad_L": "left upper-lens dark tint",
        "bridge_shell": "saddle bridge",
        "brow_shell": "continuous wayfarer brow",
        "temple_shell_L": "left temple: thick hinge housing, taper, ear drop",
        "temple_shell_R": "right temple: thick hinge housing, taper, ear drop",
        "hinge_L": "left 5-barrel metal hinge",
        "hinge_R": "right 5-barrel metal hinge",
        "cam_bezel": "right top-outer corner housing for camera and LED",
        "cam_ring": "metal camera ring",
        "camera": "right hinge-corner camera lens",
        "cam_led": "status LED beside that camera at the same corner",
        "capture_btn": "capture button on top of the right temple",
        "touch": "outer right-temple touchpad",
        "touch_ring": "ripple ring on the temple at the hook tap",
        "speaker_L": "open-ear speaker grille on the temple underside",
        "speaker_R": "open-ear speaker grille on the temple underside",
        "battery": "flat LiPo in the right temple (illustrative)",
        "soc": "compute board in the left temple (illustrative)",
        "mic": "hinge-adjacent microphone (illustrative)",
        "driver_L": "left disc speaker driver (illustrative)",
        "driver_R": "right disc speaker driver (illustrative)",
    },
}

out = Path(__file__).resolve().parents[1] / "shotlib/objects/ai_glasses.json"
out.write_text(json.dumps(obj, indent=2))
print("wrote", out, "parts", len(parts), "rim pts", len(rim_pts_R))
