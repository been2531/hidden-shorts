"""Generic thin aluminum clamshell laptop (own geometry, NO Apple silhouette).
1 unit = 25 mm. A 14-class lid is about 11.0 x 7.6 wu, slightly thickened so the
edge reads. The lid mark is a rounded rectangle / stadium — not a circle, not
an apple. Shape reference: Apple Newsroom product photo (front keyboard/screen
only). Lamp + tandem OLED stack are illustrative.
Run: python3 tools/obj_laptop.py
"""
import json
from pathlib import Path

T = 39.0
CREAM = [0.957, 0.937, 0.894]
SHADOW = [196 / 255, 187 / 255, 174 / 255]
ALU = [0.70, 0.71, 0.73]


def part(name, geo, color, pos, *, metal=0, rough=0.4, alpha=None, explode=None,
         explode_rot=None, at=0.2, fly=0.03, rot=None, emit=None, emitStrength=None,
         side=None, ghost=None, sub=None, env_k=None):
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
    return d


parts = []

# Lid housing — large face in XZ, thickness along Y, camera looks from -Y.
# Ghost so the lamp and OLED stack read through after explode.
parts.append(part(
    "lid_shell", {"type": "box", "size": [11.0, 0.42, 7.60], "bevel": 0.22},
    ALU, [0, 0, 0], metal=0.86, rough=0.28,
    explode=[0, -10.0, 0], at=0.80, fly=0.035, side="double", env_k=1.22,
    ghost=True,
))

# Frosted rounded-rect mark on the camera-facing (-Y) lid. Bevel makes a stadium,
# not a circle and not an apple. Starts dark, lights up in the hook.
parts.append(part(
    "mark", {"type": "box", "size": [1.92, 0.09, 1.28], "bevel": 0.52},
    [0.78, 0.80, 0.82], [0.0, -0.26, 0.18], metal=0.12, rough=0.18,
    explode=[0, -1.6, 0.15], at=0.88, fly=0.025, side="double", env_k=1.05,
    emit=[0.95, 0.97, 1.0], emitStrength=0,
    sub=[
        # larger faint halo so the window reads as a light, not a white sticker
        {"geo": {"type": "box", "size": [2.35, 0.04, 1.62], "bevel": 0.55},
         "pos": [0, 0.02, 0], "color": [0.85, 0.88, 0.92], "metal": 0.05, "rough": 0.35,
         "emit": [0.90, 0.94, 1.0], "emitStrength": 0.35},
    ],
))

# Separate lamp board behind the cutout (illustrative — Apple Support does not
# describe this part). Dark PCB stays dark; four LED parts glow so it reads as a lamp.
LAMP_EX = [1.2, -16.0, 5.6]
LAMP_EXR = None
LAMP_AT = 0.84
parts.append(part(
    "lamp", {"type": "box", "size": [2.05, 0.12, 1.38], "bevel": 0.06},
    [0.07, 0.20, 0.10], [0.0, 0.04, 0.18], metal=0.10, rough=0.58,
    explode=LAMP_EX, explode_rot=LAMP_EXR,
    at=LAMP_AT, fly=0.03, env_k=1.0,
    sub=[
        {"geo": {"type": "box", "size": [1.85, 0.03, 0.07], "bevel": 0.01},
         "pos": [0, -0.06, 0.58], "color": [0.78, 0.62, 0.22], "metal": 0.85, "rough": 0.28},
        {"geo": {"type": "box", "size": [1.85, 0.03, 0.07], "bevel": 0.01},
         "pos": [0, -0.06, -0.58], "color": [0.78, 0.62, 0.22], "metal": 0.85, "rough": 0.28},
        {"geo": {"type": "box", "size": [0.28, 0.08, 0.36], "bevel": 0.02},
         "pos": [0.78, -0.04, 0.0], "color": [0.18, 0.18, 0.19], "metal": 0.35, "rough": 0.40},
    ],
))
for i, (lx, lz) in enumerate(((-0.48, 0.28), (0.22, 0.28), (-0.48, -0.28), (0.22, -0.28))):
    parts.append(part(
        f"led{i}", {"type": "box", "size": [0.34, 0.07, 0.26], "bevel": 0.03},
        [0.96, 0.94, 0.82], [lx, -0.04, 0.18 + lz], metal=0.12, rough=0.28,
        explode=LAMP_EX, explode_rot=LAMP_EXR,
        at=LAMP_AT, fly=0.03,
        emit=[1.0, 0.97, 0.82], emitStrength=0,
    ))

# Tandem OLED: two self-illuminating pixel layers (Newsroom: two layers).
parts.append(part(
    "oled_outer", {"type": "box", "size": [10.15, 0.08, 6.85], "bevel": 0.05},
    [0.16, 0.17, 0.19], [0.0, 0.20, 0.02], metal=0.18, rough=0.32,
    explode=[-3.4, 3.2, 2.2], explode_rot=[8, 0, -6],
    at=0.855, fly=0.028, env_k=0.85, side="double",
    sub=[
        {"geo": {"type": "box", "size": [9.55, 0.05, 6.35], "bevel": 0.03},
         "pos": [0, -0.03, 0], "color": [0.05, 0.07, 0.10], "metal": 0.08, "rough": 0.28},
    ],
))
parts.append(part(
    "oled_inner", {"type": "box", "size": [10.15, 0.08, 6.85], "bevel": 0.05},
    [0.17, 0.15, 0.20], [0.0, 0.30, 0.02], metal=0.16, rough=0.34,
    explode=[3.6, 5.4, -1.6], explode_rot=[-6, 0, 5],
    at=0.87, fly=0.028, env_k=0.85, side="double",
    sub=[
        {"geo": {"type": "box", "size": [9.55, 0.05, 6.35], "bevel": 0.03},
         "pos": [0, 0.03, 0], "color": [0.06, 0.05, 0.11], "metal": 0.08, "rough": 0.28},
    ],
))

# Inner cover glass of the display (the screen the user looks at).
parts.append(part(
    "screen", {"type": "box", "size": [10.35, 0.06, 7.05], "bevel": 0.05},
    [0.05, 0.055, 0.06], [0.0, 0.38, 0.02], metal=0.35, rough=0.08,
    explode=[0.0, 6.8, -1.1], at=0.885, fly=0.025, alpha=0.88, side="double",
))

# Hinge barrel along X at the near-bottom edge.
parts.append(part(
    "hinge", {"type": "box", "size": [9.4, 0.34, 0.34], "bevel": 0.15},
    ALU, [0.0, 0.40, -3.70], metal=0.88, rough=0.26,
    explode=[0.0, 3.2, -3.2], at=0.86, fly=0.03, env_k=1.15,
))

# Base / palm rest.
parts.append(part(
    "base", {"type": "box", "size": [11.0, 0.52, 7.60], "bevel": 0.22},
    ALU, [0.0, 0.78, 0.0], metal=0.86, rough=0.30,
    explode=[0.0, 10.5, 0.4], at=0.82, fly=0.032, env_k=1.18, side="double",
    sub=[
        # two USB-C ports on the -X edge so it reads as a modern laptop
        {"geo": {"type": "box", "size": [0.10, 0.16, 0.42], "bevel": 0.02},
         "pos": [-5.46, 0.02, 1.55], "color": [0.12, 0.12, 0.13], "metal": 0.55, "rough": 0.35},
        {"geo": {"type": "box", "size": [0.10, 0.16, 0.42], "bevel": 0.02},
         "pos": [-5.46, 0.02, 0.85], "color": [0.12, 0.12, 0.13], "metal": 0.55, "rough": 0.35},
    ],
))

# Keyboard deck (one plate + five row ridges — not 80 individual keys).
key_rows = []
for i, z in enumerate((1.85, 1.15, 0.45, -0.25, -0.95)):
    key_rows.append({
        "geo": {"type": "box", "size": [8.6, 0.06, 0.48], "bevel": 0.04},
        "pos": [0, 0.04, z],
        "color": [0.16, 0.165, 0.17], "rough": 0.55,
    })
parts.append(part(
    "keyboard", {"type": "box", "size": [9.15, 0.10, 4.55], "bevel": 0.08},
    [0.11, 0.115, 0.12], [0.0, 0.50, 0.85], metal=0.08, rough=0.58,
    explode=[0.0, 8.4, 2.4], at=0.845, fly=0.028,
    sub=key_rows,
))

# Glass trackpad on the near edge of the base (negative Z / closer to hinge).
parts.append(part(
    "trackpad", {"type": "box", "size": [3.6, 0.06, 2.15], "bevel": 0.10},
    [0.22, 0.23, 0.24], [0.0, 0.50, -2.15], metal=0.42, rough=0.12,
    explode=[0.0, 8.8, -2.2], at=0.85, fly=0.025, env_k=1.05,
))

# Mark and lamp share one brightness curve: off, then on for the hook, a
# mid-episode dim/bright pulse (follows the room), then stay on.
glow = [
    [0.00, 0.00],
    [0.012, 0.00],
    [0.028, 1.35],   # hook: lights up in the first second
    [0.10, 1.20],
    [0.30, 1.15],
    [0.36, 0.28],    # dims with the room
    [0.42, 1.35],    # brightens again
    [0.50, 1.15],
    [1.00, 1.15],
]
led_glow = [[t, max(0.0, v * 0.85)] for t, v in glow]

actions = [
    {"parts": ["mark"], "emit": glow},
    {"parts": ["led0", "led1", "led2", "led3"], "emit": led_glow},
]

cam = {
    "keys": [
        [0.00,  [3.6, -19.4, 3.2], [0.0, 0.0, 0.05]],
        [0.028, [3.6, -19.4, 3.2], [0.0, 0.0, 0.05]],
        [0.055, [4.8, -24.0, 2.6], [0.1, 0.15, 0.20]],
        [0.16,  [4.6, -31.5, 4.2], [0.15, 0.20, 0.50]],
        [0.32,  [4.4, -30.0, 3.8], [0.12, 0.18, 0.48]],
        [0.44,  [4.2, -28.0, 3.4], [0.10, 0.30, 0.40]],
        [0.56,  [3.6, -27.0, 3.6], [0.10, 1.25, 0.22]],
        [0.70,  [2.2, -19.8, 7.0], [0.42, -5.52, 2.14]],
        [0.84,  [4.0, -20.5, 3.0], [0.05, 0.1, 0.12]],
        [0.94,  [3.6, -19.4, 3.2], [0.0, 0.0, 0.05]],
        [1.00,  [3.6, -19.4, 3.2], [0.0, 0.0, 0.05]],
    ],
    "ease": "sine",
}

obj = {
    "_doc": "generic aluminum clamshell laptop, no Apple silhouette; tools/obj_laptop.py; 1 unit = 25 mm; lid mark is a rounded rectangle; lamp + OLED stack illustrative",
    "master_seconds": T,
    "bg": list(CREAM),
    "env": 0.95,
    "lens": 40,
    "near": 0.15,
    "view_offset": 0.18,
    "hero_look_down": 0.06,
    "hero_tilt": 12,
    "hero_yaw": 26,
    "hero_dolly": 1.16,
    "hemi": 0.50,
    "lights": [
        [[6, -8, 9], 2.20, [1.0, 0.97, 0.92]],
        [[-6, -3, 3], 0.90, [0.72, 0.82, 1.0]],
        [[5, 9, 6], 2.60, [1.0, 0.98, 0.94]],
        [[-5, 7, 5], 1.50, [0.70, 0.80, 1.0]],
    ],
    "contact_shadow": {"pos": [0, 0, -4.2], "size": [13, 8], "opacity": 0.16, "color": list(SHADOW)},
    "timeline": {"overshoot": 1.4, "float": 0, "float_cycles": 2, "pulse": 0.03,
                 "shake": 0, "ghost": True, "ghost_scale": 0.35, "ghost_alpha0": 0.48},
    "intro": {"start": 1.2 / T, "end": 2.15 / T, "stagger": 0.28},
    "root": {"rot_deg": [6, 0, -14]},
    "parts": parts,
    "actions": actions,
    "camera": cam,
    "stage": {"bloom": False},
    "parts_index": {
        "lid_shell": "aluminum lid shell (ghost) — camera-facing back of the display",
        "mark": "rounded-rectangle lid window (NOT an Apple silhouette)",
        "lamp": "illustrative lamp board behind the cutout (not described by Apple Support)",
        "led0": "lamp LEDs (glow with the lid mark)",
        "oled_outer": "outer tandem OLED layer (Newsroom: two self-illuminating pixel layers)",
        "oled_inner": "inner tandem OLED layer",
        "screen": "inner cover glass",
        "hinge": "clamshell hinge barrel",
        "base": "aluminum base / palm rest",
        "keyboard": "keyboard deck (row ridges, not individual keys)",
        "trackpad": "glass trackpad",
    },
}

out = Path(__file__).resolve().parents[1] / "shotlib/objects/laptop.json"
out.write_text(json.dumps(obj, indent=2))
print("wrote", out, "parts", len(parts))
