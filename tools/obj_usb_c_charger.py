"""Generic fold-prong USB-C PD wall charger (own geometry, NO logo/text).
1 unit = 10 mm. Shape loosely referenced from Wikimedia photos of compact
GaN USB-C cubes with folding US prongs (not an Apple or Anker clone: no
wordmarks, no two-tone brand faceplate, no decorative ribs).
Internals are illustrative of a small switch-mode brick (fuse, bulk cap,
GaN package, transformer, rectifier, PD controller, USB-C), not a teardown
of any named product. The comparison teardown used for parts-family
reference is an older USB-A silicon charger.
Run: python3 tools/obj_usb_c_charger.py
"""
import json
from pathlib import Path

T = 39.0
CREAM = [0.957, 0.937, 0.894]
SHADOW = [196 / 255, 187 / 255, 174 / 255]


def part(name, geo, color, pos, *, metal=0, rough=0.4, alpha=None, explode=None,
         explode_rot=None, at=0.2, fly=0.03, rot=None, emit=None, emitStrength=None,
         side=None, ghost=None, sub=None, env_k=None, gloss=None,
         clearcoat=None, clearcoat_rough=None):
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
    if gloss:
        d["gloss"] = True
    if clearcoat is not None:
        d["clearcoat"] = clearcoat
    if clearcoat_rough is not None:
        d["clearcoat_rough"] = clearcoat_rough
    return d


parts = []
# Glossy warm-white squat brick (~49 x 49 x 28 mm, Apple 35W-compact proportions).
# Prongs sit on the large +Z face; USB-C on the thin -Y edge. No logo/text/ribs.
body = [0.88, 0.86, 0.82]
parts.append(part(
    "housing", {"type": "box", "size": [4.9, 4.9, 2.8], "bevel": 0.58},
    body, [0, 0, 0], metal=0.06, rough=0.16,
    explode=[0, -8.8, 0], at=0.80, fly=0.035, side="double", env_k=1.45,
    gloss=True, clearcoat=0.88, clearcoat_rough=0.12,
))

# Folding US prongs (rest pose = unfolded / pointing +Z). Hook action folds them.
for i, x in enumerate([-0.635, 0.635]):
    parts.append(part(
        f"prong{i}", {"type": "box", "size": [0.16, 0.64, 1.88], "bevel": 0.04},
        [0.82, 0.83, 0.85], [x, 1.15, 2.34], metal=0.92, rough=0.14,
        explode=[(-3.6 if i == 0 else 3.6), -4.2, 4.6], at=0.80, fly=0.025, env_k=1.5,
        sub=[
            {"geo": {"type": "box", "size": [0.22, 0.78, 0.28], "bevel": 0.04},
             "pos": [0, 0, -0.82], "color": [0.78, 0.76, 0.72], "rough": 0.48},
        ],
    ))

# Single USB-C receptacle on the front face (no USB-A, no extra ports)
parts.append(part(
    "usbc", {"type": "box", "size": [0.92, 0.18, 0.34], "bevel": 0.04},
    [0.12, 0.12, 0.13], [0, -2.47, 0.0], metal=0.55, rough=0.35,
    explode=[0, -6.4, -2.2], at=0.80, fly=0.022,
    sub=[
        {"geo": {"type": "box", "size": [0.78, 0.10, 0.22], "bevel": 0.02},
         "pos": [0, -0.06, 0], "color": [0.08, 0.08, 0.09], "rough": 0.55},
    ],
))

# Inner PCB
parts.append(part(
    "pcb", {"type": "box", "size": [4.20, 4.20, 0.14], "bevel": 0.04},
    [0.12, 0.42, 0.24], [0, 0.05, 0.05], metal=0.08, rough=0.55,
    explode=[0, 7.6, 0.4], at=0.76, fly=0.03, alpha=0.92,
))

# Glass fuse
parts.append(part(
    "fuse", {"type": "cyl", "r": 0.22, "h": 1.15, "seg": 16},
    [0.82, 0.84, 0.86], [-1.50, 1.35, 0.20], metal=0.15, rough=0.18,
    rot=[0, 90, 0], explode=[-6.2, 3.4, 3.6], at=0.77, fly=0.022,
    alpha=0.72, side="double",
    sub=[
        {"geo": {"type": "cyl", "r": 0.18, "h": 0.16, "seg": 12},
         "pos": [0.55, 0, 0], "color": [0.72, 0.58, 0.22], "metal": 0.8, "rough": 0.25},
        {"geo": {"type": "cyl", "r": 0.18, "h": 0.16, "seg": 12},
         "pos": [-0.55, 0, 0], "color": [0.72, 0.58, 0.22], "metal": 0.8, "rough": 0.25},
    ],
))

# Bulk electrolytic capacitor — must sit fully inside the 28 mm cavity
# (Z half-extent 1.4) when the housing is closed.
parts.append(part(
    "cap", {"type": "cyl", "r": 0.48, "h": 1.10, "seg": 22},
    [0.08, 0.08, 0.09], [1.35, 1.20, 0.15], metal=0.25, rough=0.45,
    explode=[6.4, 4.2, 2.8], at=0.775, fly=0.024, env_k=1.05,
    sub=[
        {"geo": {"type": "cyl", "r": 0.48, "h": 0.08, "seg": 22},
         "pos": [0, 0, 0.56], "color": [0.82, 0.82, 0.84], "metal": 0.55, "rough": 0.35},
    ],
))

# GaN switch package (small black rectangle) — placement illustrative
parts.append(part(
    "gan", {"type": "box", "size": [0.85, 0.85, 0.38], "bevel": 0.06},
    [0.07, 0.07, 0.08], [-1.20, -0.90, 0.35], metal=0.12, rough=0.48,
    explode=[-5.5, 5.2, -0.6], at=0.778, fly=0.022,
    emit=[0.95, 0.45, 0.12], emitStrength=0,
    sub=[
        {"geo": {"type": "box", "size": [0.55, 0.08, 0.08], "bevel": 0.01},
         "pos": [0, -0.22, -0.62], "color": [0.78, 0.70, 0.28], "metal": 0.7, "rough": 0.3},
    ],
))

# Transformer / magnetics — shorter so it stays inside the closed shell
parts.append(part(
    "transformer", {"type": "box", "size": [1.35, 1.35, 0.85], "bevel": 0.10},
    [0.86, 0.74, 0.18], [0.20, -0.30, 0.15], metal=0.05, rough=0.62,
    explode=[0.4, 6.8, -3.4], at=0.78, fly=0.026,
    sub=[
        {"geo": {"type": "box", "size": [1.45, 1.45, 0.36], "bevel": 0.08},
         "pos": [0, 0, 0], "color": [0.12, 0.12, 0.13], "metal": 0.25, "rough": 0.45},
        {"geo": {"type": "cyl", "r": 0.38, "h": 0.80, "seg": 16},
         "pos": [0, 0, 0], "color": [0.72, 0.42, 0.12], "metal": 0.45, "rough": 0.4},
    ],
))

# Secondary rectifier package
parts.append(part(
    "rectifier", {"type": "box", "size": [0.75, 0.70, 0.28], "bevel": 0.05},
    [0.07, 0.07, 0.08], [1.50, -1.20, 0.35], metal=0.12, rough=0.48,
    explode=[5.8, 3.6, -3.8], at=0.782, fly=0.022,
))

# USB PD controller IC
parts.append(part(
    "pd_ic", {"type": "box", "size": [0.65, 0.65, 0.10], "bevel": 0.03},
    [0.06, 0.06, 0.07], [-1.40, 0.20, 0.55], metal=0.15, rough=0.42,
    explode=[-5.2, 2.8, -4.0], at=0.784, fly=0.02,
    emit=[0.30, 0.75, 0.95], emitStrength=0,
))

# Prongs unfold on the hook (no plug/cable — it read as a floating grey stick).
prong_move = [
    [0.00, [0, -0.55, -0.95], [90, 0, 0]],
    [0.018, [0, 0, 0], [0, 0, 0]],
    [1.00, [0, 0, 0], [0, 0, 0]],
]
gan_heat = [[0, 0], [0.42, 0], [0.48, 0.55], [0.62, 0.55], [0.70, 0], [1, 0]]
pd_glow = [[0, 0], [0.55, 0], [0.60, 0.70], [0.78, 0.70], [0.84, 0], [1, 0]]

actions = [
    {"parts": ["prong0", "prong1"], "move": prong_move, "ease": "sine"},
    {"parts": ["gan"], "emit": gan_heat},
    {"parts": ["pd_ic"], "emit": pd_glow},
]

# Pull back so the whole cube + unfolded prongs stay inside the frame
# (previous hook cropped the prongs and the top-left corner).
import math
_hook_pos, _hook_look = [6.4, -16.8, 8.2], [0.0, 0.0, 0.35]
_keys = [[0.0, list(_hook_pos), list(_hook_look)], [0.028, list(_hook_pos), list(_hook_look)]]
_u = 0.055
while _u < 0.935:
    a = (_u - 0.055) / 0.88 * math.pi * 2.0
    pos = [6.6 + 0.8 * math.sin(a), -17.2 - 1.4 * abs(math.sin(a * 0.5)),
           7.4 + 1.4 * math.cos(a)]
    look = [0.06 * math.sin(a), 0.02, 0.28 + 0.12 * math.cos(a)]
    _keys.append([round(_u, 3), [round(v, 2) for v in pos], [round(v, 2) for v in look]])
    _u += 0.036
_keys += [[0.94, list(_hook_pos), list(_hook_look)], [1.0, list(_hook_pos), list(_hook_look)]]
cam = {"keys": _keys, "ease": "sine"}

obj = {
    "_doc": "generic fold-prong USB-C PD charger, no brand/logo/text; tools/obj_usb_c_charger.py; 1 unit = 10 mm",
    "master_seconds": T,
    "bg": list(CREAM),
    "env": 0.95,
    "lens": 40,
    "near": 0.15,
    "view_offset": 0.18,
    "hero_look_down": 0.04,
    "hero_tilt": 10,
    "hero_yaw": 6,
    "hero_dolly": 1.16,
    "hemi": 0.48,
    "lights": [
        [[6, -8, 9], 2.15, [1.0, 0.97, 0.92]],
        [[-6, -3, 3], 0.85, [0.72, 0.82, 1.0]],
        [[5, 9, 6], 2.55, [1.0, 0.98, 0.94]],
        [[-5, 7, 5], 1.45, [0.70, 0.80, 1.0]],
    ],
    "contact_shadow": {"pos": [0, 0, -1.55], "size": [8, 8], "opacity": 0.15, "color": list(SHADOW)},
    "timeline": {"overshoot": 1.4, "float": 0, "float_cycles": 2, "pulse": 0.03,
                 "shake": 0, "ghost": True, "ghost_scale": 0.35, "ghost_alpha0": 0.48},
    "intro": {"start": 1.2 / T, "end": 2.15 / T, "stagger": 0.28},
    "root": {"rot_deg": [8, 0, -18]},
    "parts": parts,
    "actions": actions,
    "camera": cam,
    "stage": {"bloom": False},
    "parts_index": {
        "housing": "warm-white rounded cube (ghost), no brand faceplate",
        "prong0": "folding US prongs — hook unfolds them",
        "usbc": "single USB-C receptacle on the front face",
        "pcb": "green switch-mode board",
        "fuse": "glass mains fuse",
        "cap": "bulk electrolytic capacitor",
        "gan": "small GaN switch package (illustrative placement)",
        "transformer": "bobbin transformer / magnetics",
        "rectifier": "secondary rectifier package",
        "pd_ic": "USB Power Delivery controller (illustrative)",
    },
}

out = Path(__file__).resolve().parents[1] / "shotlib/objects/usb_c_charger.json"
out.write_text(json.dumps(obj, indent=2))
print("wrote", out, "parts", len(parts))
