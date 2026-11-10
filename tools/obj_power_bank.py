"""Generic 20W-class power bank (own geometry, NO logo/text). 1 unit = 10 mm.
Typical brick ~66 x 20 x 105 mm, rounded like the CPSC HAIARA W5 PRO photo (shape reference only).
Cell count and board layout are illustrative. Run: python3 tools/obj_power_bank.py
"""
import json
from pathlib import Path

T = 39.0
CREAM = [0.957, 0.937, 0.894]
SHADOW = [196/255, 187/255, 174/255]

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

parts = []
# Outer housing — ghost shell (matte black, rounded like the CPSC photo; no 20W print)
parts.append(part(
    "housing", {"type": "box", "size": [6.6, 2.05, 10.4], "bevel": 0.55},
    [0.08, 0.082, 0.088], [0, 0, 0], metal=0.28, rough=0.42,
    explode=[0, -10.0, 0], at=0.80, fly=0.035, side="double",
))
# Inner plastic tray
parts.append(part(
    "tray", {"type": "box", "size": [6.05, 1.55, 9.55], "bevel": 0.12},
    [0.18, 0.19, 0.20], [0, 0.02, 0.05], metal=0.05, rough=0.62,
    explode=[0, 7.0, 1.0], at=0.82, fly=0.03, alpha=0.92, side="double",
))
# Two pouch cells (illustrative; many 20W banks use stacked pouches)
for i, x in enumerate([-1.45, 1.45]):
    parts.append(part(
        f"cell{i}", {"type": "box", "size": [2.7, 0.85, 7.6], "bevel": 0.08},
        [0.78, 0.79, 0.81], [x, 0.05, 0.55], metal=0.72, rough=0.34,
        explode=[(-6.2 if i == 0 else 6.2), 1.0, 1.2], explode_rot=[0, (-8 if i == 0 else 8), 0],
        at=0.835 + i * 0.02, fly=0.028, env_k=1.1,
        sub=[{
            "geo": {"type": "box", "size": [2.55, 0.12, 7.4], "bevel": 0.02},
            "pos": [0, -0.42, 0], "color": [0.12, 0.28, 0.55], "rough": 0.7,
        }],
    ))
# Nickel strips
parts.append(part(
    "strip_top", {"type": "box", "size": [5.4, 0.06, 0.42], "bevel": 0.02},
    [0.72, 0.73, 0.75], [0, 0.12, 4.55], metal=0.88, rough=0.28,
    explode=[0, 4.5, 5.0], at=0.86, fly=0.025,
))
parts.append(part(
    "strip_bot", {"type": "box", "size": [5.4, 0.06, 0.42], "bevel": 0.02},
    [0.72, 0.73, 0.75], [0, 0.12, -3.4], metal=0.88, rough=0.28,
    explode=[0, 4.0, -4.5], at=0.865, fly=0.025,
))
# Protection / PCM board (green FR4) — “supposed to” cut current; layout illustrative
parts.append(part(
    "pcm", {"type": "box", "size": [5.6, 0.14, 1.55], "bevel": 0.03},
    [0.12, 0.38, 0.22], [0, 0.15, -4.35], metal=0.15, rough=0.48,
    explode=[0, -3.4, -7.0], at=0.87, fly=0.03,
    sub=[
        {"geo": {"type": "box", "size": [0.7, 0.22, 0.45], "bevel": 0.03},
         "pos": [-1.8, 0.18, 0.15], "color": [0.18, 0.18, 0.2], "metal": 0.4, "rough": 0.4},
        {"geo": {"type": "box", "size": [0.7, 0.22, 0.45], "bevel": 0.03},
         "pos": [-0.85, 0.18, 0.15], "color": [0.18, 0.18, 0.2], "metal": 0.4, "rough": 0.4},
        {"geo": {"type": "box", "size": [0.55, 0.18, 0.55], "bevel": 0.04},
         "pos": [1.6, 0.16, 0.1], "color": [0.25, 0.25, 0.27], "metal": 0.35, "rough": 0.45},
    ],
))
# Thermistor bead (estimate: many packs have one NTC on a cell)
parts.append(part(
    "thermistor", {"type": "sphere", "r": 0.16},
    [0.55, 0.22, 0.12], [2.05, 0.55, 1.2], metal=0.2, rough=0.55,
    explode=[6.2, 5.0, 2.2], at=0.875, fly=0.025,
    emit=[0.7, 0.15, 0.05], emitStrength=0,
))
# USB-C (bottom edge)
parts.append(part(
    "usbc", {"type": "box", "size": [0.92, 0.32, 0.28], "bevel": 0.05},
    [0.22, 0.22, 0.24], [-1.15, -0.85, -5.05], metal=0.55, rough=0.35,
    explode=[-4.0, -5.5, -3.0], at=0.88, fly=0.022,
    sub=[{"geo": {"type": "box", "size": [0.72, 0.12, 0.14]},
          "pos": [0, -0.12, 0], "color": [0.08, 0.08, 0.09], "rough": 0.5}],
))
# USB-A
parts.append(part(
    "usba", {"type": "box", "size": [1.25, 0.48, 0.52], "bevel": 0.04},
    [0.55, 0.56, 0.58], [1.25, -0.78, -4.95], metal=0.75, rough=0.3,
    explode=[4.5, -6.0, -2.8], at=0.885, fly=0.022,
    sub=[{"geo": {"type": "box", "size": [1.05, 0.14, 0.28]},
          "pos": [0, -0.22, 0], "color": [0.12, 0.12, 0.13], "rough": 0.45}],
))
# Four charge LEDs on the bottom short edge (front face stays blank like the CPSC photo)
for i, x in enumerate([-2.35, -1.85, 2.0, 2.5]):
    parts.append(part(
        f"led{i}", {"type": "box", "size": [0.22, 0.10, 0.16], "bevel": 0.03},
        [0.25, 0.85, 0.45], [x, -0.95, -5.12], metal=0.1, rough=0.25,
        explode=[x * 0.8, -5.5, -1.2], at=0.89 + i * 0.004, fly=0.02,
        emit=[0.15, 0.95, 0.4], emitStrength=0,
    ))
# USB-C cable tip for the hook (slides in during the first second)
parts.append(part(
    "plug", {"type": "box", "size": [0.80, 2.5, 0.22], "bevel": 0.045},
    [0.14, 0.14, 0.15], [-1.15, -2.10, -5.05], metal=0.15, rough=0.5,
    explode=[0, -8.0, 0], at=0.81, fly=0.02, ghost=False,
    sub=[{"geo": {"type": "box", "size": [0.44, 1.15, 0.44], "bevel": 0.14},
          "pos": [0, -1.05, 0], "color": [0.11, 0.11, 0.12], "rough": 0.62}],
))

# In-use: plug slides into USB-C, LEDs light. Times are fractions of T.
plug_in = [
    [0.0, [0, -1.8, 0]],
    [0.007, [0, -1.8, 0]],
    [0.022, [0, 0.0, 0]],
    [0.96, [0, 0.0, 0]],
    [1.0, [0, 0.0, 0]],
]
led_emit = [[0, 0], [0.018, 0], [0.026, 0.95], [0.06, 0.95], [0.08, 0.2],
            [0.90, 0.2], [0.93, 0.95], [1.0, 0.95]]

actions = [
    {"parts": ["plug"], "move": plug_in, "ease": "sine"},
    {"parts": ["led0", "led1", "led2", "led3"], "emit": led_emit},
    {"parts": ["thermistor"], "emit": [[0, 0], [0.38, 0], [0.42, 1.1], [0.52, 1.1], [0.56, 0], [1, 0]]},
    {"parts": ["pcm"], "emit": [[0, 0], [0.48, 0], [0.52, 0.35], [0.62, 0.35], [0.66, 0], [1, 0]]},
]

# Camera: Z-up, look from -Y. Hero of standing pack, then explode, then cells, then PCM, back to hero.
cam = {
    "keys": [
        [0.0,   [2.4, -16.2, 2.4], [0, 0, 0.15]],
        [0.028, [2.4, -16.2, 2.4], [0, 0, 0.15]],
        [0.055, [4.8, -24.0, 2.4], [0, 0, 0.25]],
        [0.14,  [6.2, -25.0, 2.6], [0.1, 0, 0.3]],
        [0.30,  [6.0, -26.0, 2.6], [0.15, 0, 0.55]],
        [0.42,  [5.8, -25.0, 2.2], [0.15, 0, 0.45]],
        [0.55,  [3.6, -14.2, -5.0], [0.15, -0.9, -6.55]],
        [0.68,  [3.8, -14.8, -4.8], [0.2, -0.95, -6.6]],
        [0.82,  [3.4, -18.5, 2.0], [0, 0, 0.2]],
        [0.94,  [2.4, -16.2, 2.4], [0, 0, 0.15]],
        [1.0,   [2.4, -16.2, 2.4], [0, 0, 0.15]],
    ],
    "ease": "sine",
}

obj = {
    "_doc": "generic 20W-class power bank, no brand/logo/text; tools/obj_power_bank.py; 1 unit = 10 mm; shape reference = CPSC HAIARA W5 PRO photo (rounded black brick)",
    "master_seconds": T,
    "bg": list(CREAM),
    "env": 0.85,
    "lens": 40,
    "near": 0.15,
    "view_offset": 0.20,
    "hero_look_down": 0.22,
    "hero_tilt": 6,
    "hero_yaw": 22,
    "hero_dolly": 1.14,
    "hemi": 0.55,
    "lights": [[[5, -7, 8], 2.2, [1, 0.97, 0.92]], [[-6, -2, 4], 1.1, [0.7, 0.84, 1.0]], [[2, 5, -3], 1.4, [0.75, 0.82, 1.0]]],
    "contact_shadow": {"pos": [0, 0, -5.6], "size": [9, 5], "opacity": 0.15, "color": list(SHADOW)},
    "timeline": {"overshoot": 1.4, "float": 0, "float_cycles": 2, "pulse": 0.03, "shake": 0, "ghost": True, "ghost_scale": 0.35, "ghost_alpha0": 0.48},
    "intro": {"start": 1.2 / T, "end": 2.15 / T, "stagger": 0.28},
    "root": {"rot_deg": [8, 0, -18]},
    "parts": parts,
    "actions": actions,
    "camera": cam,
    "stage": {"bloom": False},
    "parts_index": {
        "housing": "matte black rounded shell (ghost)",
        "tray": "inner plastic carrier",
        "cell0": "pouch cells (illustrative pair)",
        "pcm": "protection / PCM board",
        "thermistor": "NTC bead (many packs have one; placement estimated)",
        "usbc": "USB-C port",
        "usba": "USB-A port",
        "led0": "charge LEDs",
        "plug": "cable tip for the in-use hook",
    },
}

out = Path(__file__).resolve().parents[1] / "shotlib/objects/power_bank.json"
out.write_text(json.dumps(obj, indent=2))
print("wrote", out, "parts", len(parts))
