"""Generic space-black aluminum clamshell laptop, open ~110°, viewed from behind.
Own geometry, NO Apple silhouette. 1 unit = 25 mm.
The lid mark is a rounded square that glows through the lid (halo planes),
not a white sticker. Lamp + tandem OLED stack are illustrative.
Run: python3 tools/obj_laptop.py
"""
import json, math
from pathlib import Path

T = 39.0
CREAM = [0.957, 0.937, 0.894]
SHADOW = [196 / 255, 187 / 255, 174 / 255]
# space-black anodized aluminum — dark, but rim light should catch the edges
ALU = [0.22, 0.225, 0.235]
ALU_SOFT = [0.30, 0.305, 0.315]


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


def rx(p, deg=20.0):
    th = math.radians(deg)
    x, y, z = p
    return [x, y * math.cos(th) - z * math.sin(th), y * math.sin(th) + z * math.cos(th)]


def add(a, b):
    return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]


# Open 110° = 20° past vertical, top of the lid leaning toward the -Y camera.
TILT = 20.0
LW, LT, LH = 11.2, 0.34, 7.70   # lid width, thickness, height
# Lid is a box in XZ (face toward -Y), rotated about its center by TILT.
# Place it so the bottom edge sits on the hinge at (0, 0.12, 0.38).
hinge = [0.0, 0.12, 0.38]
bottom_local = [0.0, 0.0, -LH / 2]
lid_pos = add(hinge, [-c for c in rx(bottom_local, TILT)])

parts = []

# Thin lid — rounded corners, space-black alu. Ghost after explode.
parts.append(part(
    "lid_shell", {"type": "box", "size": [LW, LT, LH], "bevel": 0.28},
    ALU, lid_pos, metal=0.88, rough=0.26, rot=[TILT, 0, 0],
    explode=[0.0, -9.0, 1.2], at=0.80, fly=0.035, side="double", env_k=1.35,
    ghost=True,
))

# Rounded-square mark, flush with the outer (-Y) face. Same alu when off;
# emit + halo planes make a soft glow through the lid, not a sticker.
mark_local = [0.0, -(LT / 2 + 0.015), 0.22]
mark_pos = add(lid_pos, rx(mark_local, TILT))
parts.append(part(
    "mark", {"type": "box", "size": [1.32, 0.025, 1.02], "bevel": 0.30},
    ALU, mark_pos, metal=0.88, rough=0.24, rot=[TILT, 0, 0],
    explode=[0.0, -2.2, 0.4], at=0.88, fly=0.025, side="double", env_k=1.1,
    emit=[0.85, 0.92, 1.0], emitStrength=0,
))
# Soft emissive bloom (not UnrealBloomPass — that greys cream). Two larger,
# darker translucent cards so material() will not rewrite them to aqua.
for hi, (sz, ay, a0, es) in enumerate((
    ([1.95, 0.018, 1.52], 0.045, 0.34, 0.0),
    ([2.70, 0.012, 2.10], 0.080, 0.16, 0.0),
)):
    h_local = [0.0, -(LT / 2 + ay), 0.22]
    parts.append(part(
        f"mark_glow{hi+1}", {"type": "box", "size": sz, "bevel": 0.01},
        [0.20, 0.30, 0.48], add(lid_pos, rx(h_local, TILT)),
        metal=0.42, rough=0.55, rot=[TILT, 0, 0], alpha=a0,
        explode=[0.0, -2.2 - 0.3 * (hi + 1), 0.4], at=0.88, fly=0.025,
        emit=[0.70, 0.86, 1.0], emitStrength=es, side="double",
    ))
# Illustrative lamp board inside the lid (Apple Support does not describe it).
lamp_local = [0.0, 0.02, 0.22]
lamp_pos = add(lid_pos, rx(lamp_local, TILT))
parts.append(part(
    "lamp", {"type": "box", "size": [1.85, 0.10, 1.25], "bevel": 0.06},
    [0.07, 0.20, 0.10], lamp_pos, metal=0.10, rough=0.58, rot=[TILT, 0, 0],
    explode=[1.4, -14.0, 4.8], at=0.84, fly=0.03,
    sub=[
        {"geo": {"type": "box", "size": [0.32, 0.06, 0.24], "bevel": 0.03},
         "pos": [-0.40, -0.06, 0.22], "color": [0.96, 0.94, 0.82], "metal": 0.12, "rough": 0.28,
         "emit": [1.0, 0.97, 0.82], "emitStrength": 0.4},
        {"geo": {"type": "box", "size": [0.32, 0.06, 0.24], "bevel": 0.03},
         "pos": [0.22, -0.06, 0.22], "color": [0.96, 0.94, 0.82], "metal": 0.12, "rough": 0.28,
         "emit": [1.0, 0.97, 0.82], "emitStrength": 0.4},
        {"geo": {"type": "box", "size": [0.32, 0.06, 0.24], "bevel": 0.03},
         "pos": [-0.40, -0.06, -0.22], "color": [0.96, 0.94, 0.82], "metal": 0.12, "rough": 0.28,
         "emit": [1.0, 0.97, 0.82], "emitStrength": 0.4},
        {"geo": {"type": "box", "size": [0.32, 0.06, 0.24], "bevel": 0.03},
         "pos": [0.22, -0.06, -0.22], "color": [0.96, 0.94, 0.82], "metal": 0.12, "rough": 0.28,
         "emit": [1.0, 0.97, 0.82], "emitStrength": 0.4},
        {"geo": {"type": "box", "size": [1.65, 0.03, 0.07], "bevel": 0.01},
         "pos": [0, -0.05, 0.52], "color": [0.78, 0.62, 0.22], "metal": 0.85, "rough": 0.28},
    ],
))

# Tandem OLED layers + inner screen (Newsroom: two self-illuminating pixel layers).
for name, local, size_y, col, ex, at in (
    ("oled_outer", [0.0, 0.10, 0.0], 0.07, [0.16, 0.17, 0.19], [-3.2, 4.5, 2.0], 0.855),
    ("oled_inner", [0.0, 0.20, 0.0], 0.07, [0.17, 0.15, 0.20], [3.4, 6.2, -1.4], 0.87),
    ("screen", [0.0, 0.28, 0.0], 0.06, [0.05, 0.055, 0.06], [0.0, 8.5, -2.2], 0.885),
):
    parts.append(part(
        name, {"type": "box", "size": [10.15, size_y, 6.85], "bevel": 0.06},
        col, add(lid_pos, rx(local, TILT)), metal=0.20, rough=0.22, rot=[TILT, 0, 0],
        explode=ex, at=at, fly=0.028, env_k=0.85, side="double",
        alpha=0.88 if name == "screen" else None,
        sub=([{
            "geo": {"type": "box", "size": [9.55, 0.04, 6.35], "bevel": 0.03},
            "pos": [0, 0.0, 0], "color": [0.05, 0.06, 0.09], "metal": 0.08, "rough": 0.28,
        }] if name.startswith("oled") else None),
    ))

# Hinge barrel along X at the clamshell joint.
parts.append(part(
    "hinge", {"type": "box", "size": [10.6, 0.40, 0.40], "bevel": 0.18},
    ALU_SOFT, hinge, metal=0.90, rough=0.24,
    explode=[0.0, 2.4, -2.8], at=0.86, fly=0.03, env_k=1.25,
))

# Base / palm rest, horizontal, extending +Y (away from the behind-camera).
BW, BD, BT = 11.2, 7.70, 0.46
base_pos = [0.0, BD / 2 + 0.15, 0.0]
parts.append(part(
    "base", {"type": "box", "size": [BW, BD, BT], "bevel": 0.22},
    ALU, base_pos, metal=0.88, rough=0.28,
    explode=[0.0, 11.0, -0.8], at=0.82, fly=0.032, env_k=1.28, side="double",
    sub=[
        {"geo": {"type": "box", "size": [0.10, 0.16, 0.40], "bevel": 0.02},
         "pos": [-BW / 2 + 0.02, 1.4, 0.02], "color": [0.10, 0.10, 0.11], "metal": 0.55, "rough": 0.35},
        {"geo": {"type": "box", "size": [0.10, 0.16, 0.40], "bevel": 0.02},
         "pos": [-BW / 2 + 0.02, 2.1, 0.02], "color": [0.10, 0.10, 0.11], "metal": 0.55, "rough": 0.35},
    ],
))

# Keyboard deck — inset so the base edge reads as a step.
key_rows = []
for zoff, yy in enumerate((1.15, 0.45, -0.25, -0.95, -1.65)):
    key_rows.append({
        "geo": {"type": "box", "size": [8.5, 0.48, 0.07], "bevel": 0.04},
        "pos": [0, yy, 0.05],
        "color": [0.10, 0.105, 0.11], "rough": 0.55,
    })
parts.append(part(
    "keyboard", {"type": "box", "size": [9.2, 4.6, 0.12], "bevel": 0.08},
    [0.10, 0.105, 0.11], [0.0, 3.35, BT / 2 + 0.04], metal=0.08, rough=0.58,
    explode=[0.0, 8.8, 2.6], at=0.845, fly=0.028,
    sub=key_rows,
))

parts.append(part(
    "trackpad", {"type": "box", "size": [3.5, 2.15, 0.07], "bevel": 0.10},
    [0.18, 0.185, 0.19], [0.0, 6.55, BT / 2 + 0.04], metal=0.40, rough=0.12,
    explode=[0.0, 10.2, 1.8], at=0.85, fly=0.025, env_k=1.05,
))

# Mark + both halo planes share the hook glow curve.
glow = [
    [0.00, 1.00],
    [0.012, 1.05],
    [0.028, 1.45],
    [0.10, 1.10],
    [0.30, 1.00],
    [0.36, 0.40],
    [0.42, 1.35],
    [0.50, 1.00],
    [1.00, 1.00],
]
actions = [
    {"parts": ["mark", "mark_glow1", "mark_glow2"], "emit": glow},
]

# Behind / 3/4: camera looks at the lid back and a sliver of the base + keyboard edge.
lid_look = add(lid_pos, [0, 0, 0])
cam = {
    "keys": [
        [0.00,  [5.6, -23.8, 7.2], [0.2, 1.8, 3.2]],
        [0.028, [5.6, -23.8, 7.2], [0.2, 1.8, 3.2]],
        [0.055, [6.6, -32.5, 7.2], [0.15, 2.0, 3.0]],
        [0.16,  [7.0, -35.0, 6.8], [0.12, 2.2, 2.8]],
        [0.32,  [6.4, -33.5, 6.6], [0.12, 2.0, 2.9]],
        [0.46,  [5.8, -31.0, 6.2], [0.10, 1.6, 3.1]],
        [0.56,  [5.0, -30.0, 6.0], [0.10, 1.8, 3.3]],
        [0.70,  [4.2, -28.0, 6.8], add(lamp_pos, [0.15, -0.8, 0.10])],
        [0.84,  [6.2, -31.5, 7.0], [0.15, 1.8, 3.1]],
        [0.94,  [5.6, -23.8, 7.2], [0.2, 1.8, 3.2]],
        [1.00,  [5.6, -23.8, 7.2], [0.2, 1.8, 3.2]],
    ],
    "ease": "sine",
}

obj = {
    "_doc": "generic space-black clamshell laptop open ~110°, behind/3/4; no Apple silhouette; tools/obj_laptop.py; 1 unit = 25 mm",
    "master_seconds": T,
    "bg": list(CREAM),
    "env": 1.05,
    "lens": 40,
    "near": 0.15,
    "view_offset": 0.16,
    "frame_dolly": 1.14,
    "hero_look_down": 0.16,
    "hero_tilt": 8,
    "hero_yaw": 26,
    "hero_dolly": 1.20,
    "hemi": 0.42,
    "lights": [
        [[7, -9, 10], 2.35, [1.0, 0.97, 0.92]],
        [[-6, -4, 4], 0.95, [0.72, 0.82, 1.0]],
        [[6, 10, 7], 2.70, [1.0, 0.98, 0.94]],
        [[-6, 8, 6], 1.55, [0.70, 0.80, 1.0]],
    ],
    "contact_shadow": {"pos": [0, 3.2, -0.35], "size": [16, 14], "opacity": 0.16, "color": list(SHADOW)},
    "timeline": {"overshoot": 1.4, "float": 0, "float_cycles": 2, "pulse": 0.03,
                 "shake": 0, "ghost": True, "ghost_scale": 0.35, "ghost_alpha0": 0.48},
    "intro": {"start": 1.2 / T, "end": 2.15 / T, "stagger": 0.28},
    "root": {"rot_deg": [4, 0, -12]},
    "parts": parts,
    "actions": actions,
    "camera": cam,
    "stage": {"bloom": False},
    "parts_index": {
        "lid_shell": "thin space-black lid, open ~110°, camera sees the back",
        "mark": "rounded-square lid window (NOT an Apple silhouette); mark_glow1/2 are a soft emissive bloom",
        "lamp": "illustrative lamp board behind the cutout",
        "oled_outer": "outer tandem OLED layer",
        "oled_inner": "inner tandem OLED layer",
        "screen": "inner cover glass",
        "hinge": "clamshell hinge barrel",
        "base": "space-black base / palm rest",
        "keyboard": "keyboard deck (row ridges)",
        "trackpad": "glass trackpad",
    },
}

out = Path(__file__).resolve().parents[1] / "shotlib/objects/laptop.json"
out.write_text(json.dumps(obj, indent=2))
print("wrote", out, "parts", len(parts))
print("lid_pos", [round(v, 3) for v in lid_pos], "mark_pos", [round(v, 3) for v in mark_pos])
