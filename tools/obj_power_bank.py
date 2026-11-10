"""Generic 20W-class power bank (own geometry, NO logo/text). 1 unit = 10 mm.
Typical brick ~66 x 20 x 105 mm, rounded like the CPSC HAIARA W5 PRO photo (shape reference only).
Pouch cells with foil tabs to the PCM; cell count and board layout are illustrative.
Run: python3 tools/obj_power_bank.py
"""
import json
from pathlib import Path

T = 39.0
CREAM = [0.957, 0.937, 0.894]
SHADOW = [196 / 255, 187 / 255, 174 / 255]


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
# Satin black rounded shell — bevel catches the rim light; no 20W / brand print
parts.append(part(
    "housing", {"type": "box", "size": [6.6, 2.05, 10.4], "bevel": 0.55},
    [0.09, 0.095, 0.10], [0, 0, 0], metal=0.38, rough=0.36,
    explode=[0, -10.0, 0], at=0.80, fly=0.035, side="double", env_k=1.25,
))
# Inner plastic tray (holder)
parts.append(part(
    "tray", {"type": "box", "size": [6.05, 1.48, 9.4], "bevel": 0.10},
    [0.22, 0.23, 0.24], [0, 0.04, 0.08], metal=0.04, rough=0.68,
    explode=[0, 11.0, 1.2], at=0.82, fly=0.03, alpha=0.55, side="double", ghost=True,
))

# Two aluminum pouch cells with folded seals, a small label, and nickel foil tabs
# that reach the PCM (welds). Blue is a sticker, not the whole face.
for i, x in enumerate([-1.48, 1.48]):
    tab_x = -0.45 if i == 0 else 0.45
    parts.append(part(
        f"cell{i}", {"type": "box", "size": [2.55, 0.78, 7.15], "bevel": 0.14},
        [0.78, 0.79, 0.81], [x, 0.06, 0.70], metal=0.62, rough=0.42,
        explode=[(-8.2 if i == 0 else 6.8), (-3.2 if i == 0 else -1.5), -0.3],
        explode_rot=[0, (-7 if i == 0 else 7), 0],
        at=0.835 + i * 0.02, fly=0.028, env_k=1.15,
        emit=[0.95, 0.35, 0.08], emitStrength=0,
        sub=[
            # folded foil seal along the long edges
            {"geo": {"type": "box", "size": [2.70, 0.08, 7.25], "bevel": 0.02},
             "pos": [0, 0.38, 0], "color": [0.58, 0.59, 0.61], "metal": 0.55, "rough": 0.45},
            # small center label (not a full-face wrap)
            {"geo": {"type": "box", "size": [1.35, 0.06, 2.1], "bevel": 0.02},
             "pos": [0, -0.40, 0.4], "color": [0.14, 0.30, 0.52], "rough": 0.72},
            # nickel foil tab extending off the bottom end toward the PCM
            {"geo": {"type": "box", "size": [0.50, 0.09, 1.75], "bevel": 0.02},
             "pos": [tab_x, -0.22, -4.30], "color": [0.86, 0.87, 0.89], "metal": 0.92, "rough": 0.22},
        ],
    ))

# Thin black EVA foam pad above the cells (not a mystery bar)
parts.append(part(
    "foam", {"type": "box", "size": [5.4, 0.28, 0.85], "bevel": 0.08},
    [0.62, 0.52, 0.38], [0, 0.10, 4.55], metal=0.02, rough=0.95,
    explode=[0, 4.2, 4.8], at=0.86, fly=0.025,
))

# Protection / PCM board with nickel weld pads aligned to the cell tabs
parts.append(part(
    "pcm", {"type": "box", "size": [5.6, 0.14, 1.55], "bevel": 0.03},
    [0.12, 0.40, 0.22], [0, 0.15, -4.35], metal=0.15, rough=0.48,
    explode=[0, -2.6, -1.6], at=0.87, fly=0.03,
    sub=[
        # weld pads under each tab
        {"geo": {"type": "box", "size": [0.55, 0.06, 0.40], "bevel": 0.015},
         "pos": [-1.93, 0.10, 0.35], "color": [0.84, 0.85, 0.87], "metal": 0.9, "rough": 0.24},
        {"geo": {"type": "box", "size": [0.55, 0.06, 0.40], "bevel": 0.015},
         "pos": [1.93, 0.10, 0.35], "color": [0.84, 0.85, 0.87], "metal": 0.9, "rough": 0.24},
        # MOSFETs / passives
        {"geo": {"type": "box", "size": [0.70, 0.22, 0.45], "bevel": 0.03},
         "pos": [-0.7, 0.18, -0.15], "color": [0.18, 0.18, 0.20], "metal": 0.4, "rough": 0.4},
        {"geo": {"type": "box", "size": [0.70, 0.22, 0.45], "bevel": 0.03},
         "pos": [0.3, 0.18, -0.15], "color": [0.18, 0.18, 0.20], "metal": 0.4, "rough": 0.4},
        {"geo": {"type": "box", "size": [0.55, 0.18, 0.55], "bevel": 0.04},
         "pos": [1.55, 0.16, -0.25], "color": [0.25, 0.25, 0.27], "metal": 0.35, "rough": 0.45},
    ],
))

# Thermistor bead on cell1 (placement estimated)
parts.append(part(
    "thermistor", {"type": "sphere", "r": 0.16},
    [0.55, 0.22, 0.12], [2.05, 0.55, 1.2], metal=0.2, rough=0.55,
    explode=[6.2, 5.0, 2.2], at=0.875, fly=0.025,
    emit=[0.7, 0.15, 0.05], emitStrength=0,
))

# USB-C on the bottom-front edge — larger metallic rim + dark cavity so it reads in 3/4
parts.append(part(
    "usbc", {"type": "box", "size": [1.02, 0.38, 0.34], "bevel": 0.10},
    [0.55, 0.56, 0.58], [-1.15, -0.92, -5.08], metal=0.78, rough=0.28,
    explode=[-4.0, -5.5, -3.0], at=0.88, fly=0.022,
    sub=[{"geo": {"type": "box", "size": [0.78, 0.16, 0.16], "bevel": 0.04},
          "pos": [0, -0.14, 0], "color": [0.06, 0.06, 0.07], "rough": 0.45}],
))
# USB-A
parts.append(part(
    "usba", {"type": "box", "size": [1.28, 0.50, 0.54], "bevel": 0.05},
    [0.62, 0.63, 0.65], [1.25, -0.80, -4.96], metal=0.80, rough=0.28,
    explode=[4.5, -6.0, -2.8], at=0.885, fly=0.022,
    sub=[{"geo": {"type": "box", "size": [1.08, 0.16, 0.30]},
          "pos": [0, -0.22, 0], "color": [0.10, 0.10, 0.11], "rough": 0.45}],
))

# Four charge LED pips on the LOWER FRONT FACE (visible in the hero 3/4)
for i, x in enumerate([-1.35, -0.45, 0.45, 1.35]):
    parts.append(part(
        f"led{i}", {"type": "box", "size": [0.34, 0.07, 0.22], "bevel": 0.03},
        [0.22, 0.88, 0.42], [x, -1.04, -3.55], metal=0.08, rough=0.22,
        explode=[x * 0.4, -5.2, -0.6], at=0.89 + i * 0.004, fly=0.02,
        emit=[0.15, 0.95, 0.4], emitStrength=0,
    ))

# Obvious USB-C cable: metallic oval head seated in the port + round black lead
# Head center sits just outside the USB-C cavity so the plug reads as inserted.
parts.append(part(
    "plug", {"type": "box", "size": [0.88, 0.62, 0.28], "bevel": 0.09},
    [0.42, 0.43, 0.45], [-1.15, -1.42, -5.08], metal=0.72, rough=0.30,
    explode=[0, -8.0, 0], at=0.81, fly=0.02, ghost=False,
    sub=[
        # tongue into the port
        {"geo": {"type": "box", "size": [0.70, 0.22, 0.14], "bevel": 0.03},
         "pos": [0, 0.36, 0], "color": [0.72, 0.73, 0.75], "metal": 0.85, "rough": 0.25},
        # rubber strain relief
        {"geo": {"type": "box", "size": [0.48, 0.42, 0.36], "bevel": 0.14},
         "pos": [0, -0.42, 0], "color": [0.08, 0.08, 0.09], "rough": 0.7},
        # round black cable along -Y (toward camera)
        {"geo": {"type": "cyl", "r": 0.15, "h": 2.15, "seg": 22},
         "pos": [0, -0.62, 0], "rot": [90, 0, 0], "color": [0.07, 0.07, 0.08], "rough": 0.65},
    ],
))

# In-use: cable slides into USB-C, LEDs light. Times are fractions of T.
plug_in = [
    [0.0, [0, -1.35, 0]],
    [0.007, [0, -1.35, 0]],
    [0.022, [0, 0.0, 0]],
    [0.96, [0, 0.0, 0]],
    [1.0, [0, 0.0, 0]],
]
led_emit = [[0, 0], [0.018, 0], [0.026, 0.95], [0.06, 0.95], [0.08, 0.22],
            [0.90, 0.22], [0.93, 0.95], [1.0, 0.95]]
# Illustration only: one pouch warms and swells slightly during the runaway beat
# (storyboard window ~0.431-0.546). Not a CPSC finding about the recalled units.
swell = [
    [0.00, [1, 1, 1]],
    [0.42, [1, 1, 1]],
    [0.48, [1.06, 1.16, 1.04]],
    [0.54, [1.06, 1.16, 1.04]],
    [0.59, [1, 1, 1]],
    [1.00, [1, 1, 1]],
]
heat = [[0, 0], [0.42, 0], [0.47, 0.9], [0.54, 0.9], [0.59, 0], [1, 0]]

actions = [
    {"parts": ["plug"], "move": plug_in, "ease": "sine"},
    {"parts": ["led0", "led1", "led2", "led3"], "emit": led_emit},
    {"parts": ["cell0"], "scale": swell, "ease": "sine"},
    {"parts": ["cell0"], "emit": heat},
    {"parts": ["thermistor"], "emit": [[0, 0], [0.38, 0], [0.42, 1.1], [0.52, 1.1], [0.56, 0], [1, 0]]},
    {"parts": ["pcm"], "emit": [[0, 0], [0.48, 0], [0.52, 0.35], [0.62, 0.35], [0.66, 0], [1, 0]]},
]

# Pulled-back hero so the whole brick fits above the caption; 3/4 product tilt.
cam = {
    "keys": [
        [0.0,   [4.0, -18.2, 3.6], [0, 0, 0.05]],
        [0.028, [4.0, -18.2, 3.6], [0, 0, 0.05]],
        [0.055, [5.2, -24.5, 2.6], [0, 0, 0.25]],
        [0.14,  [6.4, -25.5, 2.8], [0.1, 0, 0.35]],
        [0.30,  [6.2, -26.5, 2.6], [0.15, 0, 0.55]],
        [0.42,  [6.0, -25.5, 2.2], [0.15, 0, 0.45]],
        [0.55,  [5.4, -25.2, 4.4], [0.12, -0.05, 0.25]],
        [0.68,  [5.6, -25.6, 4.0], [0.12, -0.05, -0.15]],
        [0.82,  [4.2, -18.8, 3.4], [0, 0, 0.08]],
        [0.94,  [4.0, -18.2, 3.6], [0, 0, 0.05]],
        [1.0,   [4.0, -18.2, 3.6], [0, 0, 0.05]],
    ],
    "ease": "sine",
}

obj = {
    "_doc": "generic 20W-class power bank, no brand/logo/text; tools/obj_power_bank.py; 1 unit = 10 mm; shape reference = CPSC HAIARA W5 PRO photo (rounded black brick)",
    "master_seconds": T,
    "bg": list(CREAM),
    "env": 0.95,
    "lens": 40,
    "near": 0.15,
    "view_offset": 0.18,
    "hero_look_down": 0.04,
    "hero_tilt": 10,
    "hero_yaw": 28,
    "hero_dolly": 1.20,
    "hemi": 0.48,
    "lights": [
        [[6, -8, 9], 2.15, [1.0, 0.97, 0.92]],     # key
        [[-6, -3, 3], 0.85, [0.72, 0.82, 1.0]],    # fill
        [[5, 9, 6], 2.55, [1.0, 0.98, 0.94]],      # warm rim / edge highlight
        [[-5, 7, 5], 1.45, [0.70, 0.80, 1.0]],     # cool opposite rim
    ],
    "contact_shadow": {"pos": [0, 0, -5.6], "size": [9, 5], "opacity": 0.15, "color": list(SHADOW)},
    "timeline": {"overshoot": 1.4, "float": 0, "float_cycles": 2, "pulse": 0.03,
                 "shake": 0, "ghost": True, "ghost_scale": 0.35, "ghost_alpha0": 0.48},
    "intro": {"start": 1.2 / T, "end": 2.15 / T, "stagger": 0.28},
    "root": {"rot_deg": [6, 0, -16]},
    "parts": parts,
    "actions": actions,
    "camera": cam,
    "stage": {"bloom": False},
    "parts_index": {
        "housing": "satin black rounded shell (ghost) with rim-light catch",
        "tray": "inner plastic carrier",
        "cell0": "aluminum pouch cell + nickel foil tab (illustrative pair)",
        "foam": "EVA foam pad above the cells",
        "pcm": "protection / PCM board with tab weld pads",
        "thermistor": "NTC bead (many packs have one; placement estimated)",
        "usbc": "USB-C port",
        "usba": "USB-A port",
        "led0": "front charge LEDs",
        "plug": "USB-C connector + round cable for the in-use hook",
    },
}

out = Path(__file__).resolve().parents[1] / "shotlib/objects/power_bank.json"
out.write_text(json.dumps(obj, indent=2))
print("wrote", out, "parts", len(parts))
