"""Generic modern smart glasses (Wayfarer-like acetate, NO brand marks).
1 unit = 10 mm. Smooth tapered front, rounded lenses, temples that thicken
at the hinge and taper toward the ear, camera+LED together at the right hinge corner, speaker
slit on the temple. Hook: glasses on a generic answer sheet, camera LED blinks (no cream finger).
Shape loosely referenced from Samsung Newsroom photos without copying either
Gentle Monster or Warby Parker silhouette or wordmark.
Run: python3 tools/obj_ai_glasses.py
"""
import json, math
from pathlib import Path

T = 39.0
CREAM = [0.957, 0.937, 0.894]
SHADOW = [196 / 255, 187 / 255, 174 / 255]
ACETATE = [0.045, 0.046, 0.050]
FLESH = [0.82, 0.62, 0.50]


def part(name, geo, color, pos, *, metal=0, rough=0.4, alpha=None, explode=None,
         explode_rot=None, at=0.2, fly=0.03, rot=None, emit=None, emitStrength=None,
         side=None, ghost=None, sub=None, env_k=None):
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
    return d


def rounded_trap(w_top, w_bot, h, r=0.72, seg=6):
    """Wayfarer-ish outline in shape XY (x right, y up). Clockwise from top-left."""
    tl = (-w_top,  h / 2)
    tr = ( w_top,  h / 2)
    br = ( w_bot, -h / 2)
    bl = (-w_bot, -h / 2)
    corners = [
        (tl, (1, 0), (0, -1)),   # after going right along top, then down the left? 
    ]
    # Build with four corners: TL, TR, BR, BL. Incoming direction then outgoing.
    # TL: incoming from bottom (0,+1) wait we go clockwise: TL -> TR -> BR -> BL -> TL
    # At TR: incoming (+1,0), outgoing toward BR (mostly down)
    def nrm(vx, vy):
        L = math.hypot(vx, vy) or 1
        return vx / L, vy / L

    pts = []
    seq = [
        # corner, from_pt, to_pt  — we'll compute inset + arc
        (tl, bl, tr),
        (tr, tl, br),
        (br, tr, bl),
        (bl, br, tl),
    ]
    for (cx, cy), (px, py), (nx, ny) in seq:
        # incoming vector (prev -> corner), outgoing (corner -> next)
        ix, iy = nrm(cx - px, cy - py)
        ox, oy = nrm(nx - cx, ny - cy)
        # start of arc: back along incoming by r; end of arc: forward along outgoing by r
        sx, sy = cx - ix * r, cy - iy * r
        ex, ey = cx + ox * r, cy + oy * r
        # perpendiculars to estimate center: incoming perp toward inside
        # For clockwise, inside is to the right of incoming: (iy, -ix)
        cix, ciy = nrm(iy, -ix)
        # center = start + r * inward_normal_of_incoming_edge
        # incoming edge direction is (ix,iy); right-hand inward for clockwise is (iy, -ix)
        mx, my = sx + cix * r, sy + ciy * r
        a0 = math.atan2(sy - my, sx - mx)
        a1 = math.atan2(ey - my, ex - mx)
        # sweep clockwise (decreasing angle) unless we must wrap
        if a1 > a0:
            a1 -= 2 * math.pi
        for k in range(seg + 1):
            a = a0 + (a1 - a0) * (k / seg)
            pts.append([mx + r * math.cos(a), my + r * math.sin(a)])
    return pts


parts = []
# Extrude lives in XY and depth +Z. rot [-90,0,0] maps shape-Y -> -world-Z and
# depth-Z -> world-Y. Flip shape Y so top of the frame is +world Z.
def face_shape(pts):
    return [[x, -y] for x, y in pts]

RIM_DEPTH = 0.80
EYE_X = 3.15
# Half-widths: wayfarer is a rounded rectangle, only a mild bottom taper.
# Large corner radii turned the old outline into a hexagon.
rim_pts = rounded_trap(2.52, 2.18, 3.02, r=0.38, seg=8)
lens_pts = rounded_trap(2.04, 1.76, 2.34, r=0.30, seg=8)

for side, x, ex in (("L", -EYE_X, -7.2), ("R", EYE_X, 7.2)):
    parts.append(part(
        f"rim_shell_{side}",
        {"type": "extrude", "shape": face_shape(rim_pts), "depth": RIM_DEPTH, "bevel": 0.10},
        ACETATE, [x, 0.0, 0.12], metal=0.14, rough=0.13, rot=[-90, 0, 0],
        explode=[ex, -6.0, 0.5], at=0.80, fly=0.032, side="double", env_k=1.18,
        ghost=True,
    ))
    # metal 0.42 so cream-vanish rewrite does not force smoked aqua @ 0.90
    parts.append(part(
        f"lens_{side}",
        {"type": "extrude", "shape": face_shape(lens_pts), "depth": 0.10, "bevel": 0.03},
        [0.38, 0.43, 0.48], [x, -0.08, 0.12], metal=0.42, rough=0.08, rot=[-90, 0, 0],
        explode=[ex * 0.8, -8.2, 1.1], at=0.885, fly=0.025, side="double",
        alpha=0.30, env_k=1.15,
    ))

parts.append(part(
    "bridge_shell", {"type": "box", "size": [1.55, 0.52, 0.72], "bevel": 0.22},
    ACETATE, [0.0, 0.10, 0.78], metal=0.14, rough=0.13,
    explode=[0.0, -5.0, 2.6], at=0.81, fly=0.03, ghost=True, env_k=1.16,
))
# Continuous wayfarer brow line across the top of both rims.
# Low, slim brow so it reads as the thick top of the rims, not a floating slab.
parts.append(part(
    "brow_shell", {"type": "box", "size": [8.15, 0.42, 0.34], "bevel": 0.16},
    ACETATE, [0.0, 0.08, 1.52], metal=0.14, rough=0.13,
    explode=[0.0, -6.2, 3.0], at=0.805, fly=0.03, ghost=True, env_k=1.16, side="double",
))
for side, x in (("L", -0.72), ("R", 0.72)):
    parts.append(part(
        f"nosepad_{side}", {"type": "box", "size": [0.48, 0.26, 0.62], "bevel": 0.12},
        [0.78, 0.76, 0.72], [x, 0.22, -0.95], metal=0.05, rough=0.50,
        explode=[x * 2.4, 2.2, -2.6], at=0.86, fly=0.025,
    ))

# Temples: thick at the hinge, taper toward the ear. Parent is the front
# segment; thinner mid and ear pieces are subs so they ghost together.
for side, x, sx in (("L", -5.72, -1), ("R", 5.72, 1)):
    parts.append(part(
        f"temple_shell_{side}", {"type": "box", "size": [1.36, 4.15, 1.22], "bevel": 0.42},
        ACETATE, [x, 2.15, 0.95], metal=0.14, rough=0.13,
        explode=[sx * 9.2, 3.8, 0.5], at=0.82, fly=0.03, side="double", env_k=1.18,
        ghost=True,
        sub=[
            {"geo": {"type": "box", "size": [1.22, 4.35, 1.10], "bevel": 0.38},
             "pos": [sx * 0.03, 3.70, -0.04], "color": ACETATE, "metal": 0.16, "rough": 0.12},
            {"geo": {"type": "box", "size": [1.02, 3.70, 0.92], "bevel": 0.34},
             "pos": [sx * 0.07, 7.15, -0.12], "color": ACETATE, "metal": 0.16, "rough": 0.12},
        ],
    ))
    parts.append(part(
        f"hinge_{side}", {"type": "box", "size": [0.62, 0.48, 0.62], "bevel": 0.16},
        [0.42, 0.42, 0.44], [x, 0.28, 0.85], metal=0.72, rough=0.28,
        explode=[sx * 6.2, -1.2, 2.0], at=0.84, fly=0.028, env_k=1.2,
    ))

# Camera lens + status LED together in a small housing at the right
# top-outer hinge corner (forward-facing pair, no brand marks).
parts.append(part(
    "cam_housing", {"type": "box", "size": [0.64, 0.30, 0.82], "bevel": 0.13},
    ACETATE, [5.62, -0.40, 1.38], metal=0.14, rough=0.13,
    explode=[3.5, -6.5, 3.0], at=0.848, fly=0.03, env_k=1.16,
))
parts.append(part(
    "camera", {"type": "cyl", "r": 0.14, "h": 0.10},
    [0.06, 0.07, 0.08], [5.52, -0.54, 1.22], metal=0.45, rough=0.16, rot=[90, 0, 0],
    explode=[3.6, -6.8, 3.2], at=0.85, fly=0.03, env_k=1.15,
))
parts.append(part(
    "cam_led", {"type": "cyl", "r": 0.075, "h": 0.08},
    [0.78, 0.90, 0.96], [5.70, -0.52, 1.58], metal=0.18, rough=0.20, rot=[90, 0, 0],
    explode=[3.5, -6.6, 3.5], at=0.852, fly=0.03,
    emit=[0.85, 0.96, 1.0], emitStrength=0,
))

# Speaker slit along the outer temple arm (not a toy box at the ear tip).
for side, x, sx in (("L", -5.72, -1), ("R", 5.72, 1)):
    parts.append(part(
        f"speaker_{side}", {"type": "box", "size": [0.08, 2.25, 0.14], "bevel": 0.03},
        [0.06, 0.06, 0.07], [x + sx * 0.62, 6.05, 0.38], metal=0.14, rough=0.50,
        explode=[sx * 5.2, 6.5, 3.2], at=0.855, fly=0.028,
        sub=[
            {"geo": {"type": "box", "size": [0.05, 1.85, 0.07], "bevel": 0.02},
             "pos": [sx * 0.03, 0, 0], "color": [0.11, 0.11, 0.12], "rough": 0.58},
        ],
    ))

# Illustrative internals (same as before, kept for the explode story).
parts.append(part(
    "battery", {"type": "box", "size": [0.30, 3.2, 0.36], "bevel": 0.10},
    [0.78, 0.79, 0.62], [5.72, 5.4, 0.85], metal=0.35, rough=0.40,
    explode=[8.5, 2.0, -3.2], at=0.86, fly=0.028, env_k=1.05,
))
parts.append(part(
    "soc", {"type": "box", "size": [0.28, 1.7, 0.40], "bevel": 0.04},
    [0.10, 0.32, 0.16], [-5.72, 4.6, 0.85], metal=0.12, rough=0.55,
    explode=[-8.2, 1.4, -3.0], at=0.87, fly=0.028,
    sub=[
        {"geo": {"type": "box", "size": [0.20, 0.50, 0.26], "bevel": 0.03},
         "pos": [0.08, 0.12, 0.0], "color": [0.12, 0.12, 0.13], "metal": 0.45, "rough": 0.35},
    ],
))

# Touch zone on the right temple — pulses on the hook tap.
parts.append(part(
    "touch", {"type": "box", "size": [0.16, 1.55, 0.50], "bevel": 0.08},
    [0.10, 0.11, 0.12], [6.12, 3.15, 0.85], metal=0.12, rough=0.22,
    explode=[7.0, -0.6, 2.6], at=0.848, fly=0.025,
    emit=[0.45, 0.70, 1.0], emitStrength=0,
))
# Expanding ripple ring (flat disk) on the temple — no cream finger.
parts.append(part(
    "touch_ring", {"type": "cyl", "r": 0.38, "h": 0.05},
    [0.18, 0.28, 0.42], [6.28, 3.15, 0.92], metal=0.42, rough=0.35,
    rot=[0, 0, 90], alpha=0.40,
    explode=[7.0, -0.6, 2.6], at=0.848, fly=0.025,
    emit=[0.55, 0.82, 1.0], emitStrength=0, side="double",
))

# Hook: camera LED double-blinks on the exam-desk sheet. No finger mesh.
# Soft idle emit so the LED reads as a status lamp after the blink.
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
        "size": [15.6, 21.2, 0.05],
        "pos": [0.25, 3.9, -1.36],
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

cam = {
    "keys": [
        [0.00,  [6.0, -21.4, 5.15], [0.55, 3.05, 0.08]],
        [0.028, [6.0, -21.4, 5.15], [0.55, 3.05, 0.08]],
        [0.055, [5.8, -25.0, 4.2], [0.3, 2.8, 0.45]],
        [0.16,  [6.0, -27.0, 4.4], [0.25, 3.0, 0.45]],
        [0.32,  [5.6, -26.0, 4.0], [0.25, 2.8, 0.40]],
        [0.46,  [6.4, -24.5, 3.4], [2.0, 1.4, 0.35]],
        [0.60,  [-3.2, -24.5, 3.2], [-2.0, 3.8, 0.70]],
        [0.74,  [4.6, -25.0, 3.8], [-1.2, 2.8, 0.45]],
        [0.775, [4.4, -25.4, 4.0], [-1.0, 2.8, 0.45]],
        [0.88,  [5.4, -26.0, 4.4], [0.25, 2.8, 0.40]],
        [0.95,  [6.0, -21.4, 5.15], [0.55, 3.05, 0.08]],
        [1.00,  [6.0, -21.4, 5.15], [0.55, 3.05, 0.08]],
    ],
    "ease": "sine",
}

obj = {
    "_doc": "generic wayfarer-like smart glasses, no brand; tools/obj_ai_glasses.py; 1 unit = 10 mm",
    "master_seconds": T,
    "bg": list(CREAM),
    "env": 1.05,
    "lens": 40,
    "near": 0.15,
    "view_offset": 0.16,
    "frame_dolly": 1.21,
    "hero_look_down": 0.10,
    "hero_tilt": 10,
    "hero_yaw": 28,
    "hero_dolly": 1.20,
    "hemi": 0.46,
    "lights": [
        [[6, -8, 9], 2.25, [1.0, 0.97, 0.92]],
        [[-6, -3, 3], 0.95, [0.72, 0.82, 1.0]],
        [[5, 9, 6], 2.55, [1.0, 0.98, 0.94]],
        [[-5, 7, 5], 1.50, [0.70, 0.80, 1.0]],
    ],
    "contact_shadow": {"pos": [0, 3.6, -2.4], "size": [16, 14], "opacity": 0.14, "color": list(SHADOW)},
    "timeline": {"overshoot": 1.4, "float": 0, "float_cycles": 2, "pulse": 0.03,
                 "shake": 0, "ghost": True, "ghost_scale": 0.35, "ghost_alpha0": 0.48},
    "intro": {"start": 1.2 / T, "end": 2.15 / T, "stagger": 0.28},
    "root": {"rot_deg": [6, 0, -14]},
    "parts": parts,
    "actions": actions,
    "extras": extras,
    "camera": cam,
    "stage": {"bloom": False},
    "parts_index": {
        "rim_shell_L": "left wayfarer acetate rim (ghost)",
        "rim_shell_R": "right wayfarer acetate rim (ghost)",
        "lens_L": "left rounded lens",
        "bridge_shell": "bridge",
        "temple_shell_L": "left temple, thick at hinge, taper to ear",
        "temple_shell_R": "right temple",
        "cam_housing": "right top-outer hinge capsule for camera and LED",
        "camera": "right hinge-corner camera lens",
        "cam_led": "status LED beside that camera at the same corner",
        "speaker_L": "speaker slit along the temple arm",
        "battery": "illustrative temple battery",
        "soc": "illustrative compute board",
        "touch": "temple touch zone (pulses on the hook tap)",
        "touch_ring": "ripple ring on the temple at the hook tap",
        "brow_shell": "wayfarer top brow line",
    },
}

out = Path(__file__).resolve().parents[1] / "shotlib/objects/ai_glasses.json"
out.write_text(json.dumps(obj, indent=2))
print("wrote", out, "parts", len(parts), "rim pts", len(rim_pts))
