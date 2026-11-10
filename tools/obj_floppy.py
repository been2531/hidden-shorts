"""Generic 3.5-inch floppy disk (own geometry, NO logo/label text, no FAA marks).
1 unit = 10 mm. Real disk is ~90 x 94 x 3.3 mm; thickness is slightly exaggerated
(5.5 mm) so the shutter and hub read on camera. Parts match a public disassembly
photo: plastic shell, sliding metal shutter, spring, nonwoven liner, magnetic
disk, metal hub with two drive holes, write-protect tab. No brand, no lined
label writing, no facility ident.
Run: python3 tools/obj_floppy.py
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
# Black plastic shell — classic 3.5" silhouette
parts.append(part(
    "housing", {"type": "box", "size": [9.0, 9.4, 0.55], "bevel": 0.18},
    [0.07, 0.072, 0.075], [0, 0, 0], metal=0.14, rough=0.24,
    explode=[0, 0, -4.0], at=0.88, fly=0.035, side="double", env_k=1.35,
    gloss=True, clearcoat=0.55, clearcoat_rough=0.28,
    sub=[
        # head window the shutter covers (dark recess on the front face)
        {"geo": {"type": "box", "size": [1.35, 2.45, 0.10], "bevel": 0.03},
         "pos": [0.0, -2.90, 0.26], "color": [0.04, 0.04, 0.045], "rough": 0.55},
        # write-protect notch cut into the top-right corner (label up, shutter down)
        {"geo": {"type": "box", "size": [0.58, 0.58, 0.58], "bevel": 0.04},
         "pos": [3.95, 4.18, 0.0], "color": [0.035, 0.035, 0.04], "rough": 0.55},
    ],
))

# Blank label panel (no lines, no writing)
parts.append(part(
    "label", {"type": "box", "size": [5.15, 3.45, 0.05], "bevel": 0.06},
    [0.68, 0.63, 0.52], [0.10, 1.85, 0.32], metal=0.02, rough=0.82,
    explode=[3.2, 3.6, 1.2], at=0.86, fly=0.025,
))

# Sliding metal shutter (rest = closed over the head window)
parts.append(part(
    "shutter", {"type": "box", "size": [3.60, 3.20, 0.12], "bevel": 0.04},
    [0.86, 0.87, 0.89], [0.0, -2.85, 0.36], metal=0.94, rough=0.14,
    explode=[-3.6, -3.2, 1.4], at=0.86, fly=0.028, env_k=1.25,
    sub=[
        {"geo": {"type": "box", "size": [1.20, 2.25, 0.05], "bevel": 0.02},
         "pos": [0.15, 0.05, 0.04], "color": [0.55, 0.56, 0.58], "metal": 0.7, "rough": 0.3},
    ],
))

# Nonwoven liner — offset opposite the disk so both stay readable
parts.append(part(
    "liner", {"type": "cyl", "r": 4.05, "h": 0.08, "seg": 36},
    [0.62, 0.60, 0.56], [0, -0.15, 0.02], metal=0.02, rough=0.92,
    explode=[0, -4.0, 0.4], at=0.80, fly=0.026, alpha=0.99, ghost=False, env_k=0.35,
))

# Thin dark-brown/black magnetic disk with a visible silver hub on its face.
# Explode it along +Y (up the label axis) and ghost it so it never covers
# the shell/shutter/liner, and so it stays inside the frame.
parts.append(part(
    "disk", {"type": "cyl", "r": 3.95, "h": 0.055, "seg": 48},
    [0.05, 0.035, 0.025], [0, -0.15, 0.06], metal=0.22, rough=0.42,
    explode=[0, 4.0, 0.2], at=0.81, fly=0.028, env_k=1.04, alpha=0.99, ghost=False,
    sub=[
        # silver metal hub on the camera-facing disc surface
        {"geo": {"type": "cyl", "r": 1.32, "h": 0.14, "seg": 28},
         "pos": [0, 0, 0.10],
         "color": [0.84, 0.85, 0.87], "metal": 0.92, "rough": 0.16},
        {"geo": {"type": "cyl", "r": 0.52, "h": 0.08, "seg": 20},
         "pos": [0, 0, 0.16],
         "color": [0.72, 0.73, 0.75], "metal": 0.90, "rough": 0.20},
        # two characteristic drive holes
        {"geo": {"type": "box", "size": [0.42, 0.42, 0.16], "bevel": 0.04},
         "pos": [-0.38, 0.38, 0.14], "color": [0.12, 0.12, 0.13], "rough": 0.5},
        {"geo": {"type": "box", "size": [0.55, 0.38, 0.16], "bevel": 0.04},
         "pos": [0.25, -0.40, 0.14], "color": [0.12, 0.12, 0.13], "rough": 0.5},
    ],
))

# Write-protect tab (corner slider) — no text
parts.append(part(
    "write_tab", {"type": "box", "size": [0.42, 0.42, 0.16], "bevel": 0.04},
    [0.16, 0.165, 0.17], [3.95, 4.18, 0.10], metal=0.15, rough=0.48,
    explode=[3.2, 3.4, 0.8], at=0.86, fly=0.02,
))

# Keep the shutter centred on the bottom edge through the hook still
# (t≈1.2s, u≈0.031). It slides open after the hook, then closes again.
shutter_move = [
    [0.00, [0, 0, 0], [0, 0, 0]],
    [0.045, [0, 0, 0], [0, 0, 0]],
    [0.065, [2.35, 0, 0], [0, 0, 0]],
    [0.20, [2.35, 0, 0], [0, 0, 0]],
    [0.26, [0, 0, 0], [0, 0, 0]],
    [1.00, [0, 0, 0], [0, 0, 0]],
]
# continuous slow spin of the disk during mid-timeline (mechanism beat)
disk_spin = [
    [0.00, [0, 0, 0], [0, 0, 0]],
    [0.40, [0, 0, 0], [0, 0, 0]],
    [0.70, [0, 0, 0], [0, 0, 220]],
    [1.00, [0, 0, 0], [0, 0, 220]],
]

actions = [
    {"parts": ["shutter"], "move": shutter_move, "ease": "sine"},
    {"parts": ["disk"], "move": disk_spin, "ease": "sine"},
]

# Dense, always-wide cameras so the exploded disc cannot overflow the frame.
# Mid keys stay further back than the hook (disc fill target ≤ ~50%).
import math
_hook_pos, _hook_look = [5.0, -18.8, 10.2], [0.0, -0.15, 0.05]
_keys = [[0.0, list(_hook_pos), list(_hook_look)], [0.028, list(_hook_pos), list(_hook_look)]]
_u = 0.055
while _u < 0.935:
    a = (_u - 0.055) / 0.88 * math.pi * 2.0
    pos = [5.4 + 1.0 * math.sin(a), -24.0 - 2.0 * abs(math.sin(a * 0.5)),
           9.6 + 1.4 * math.cos(a)]
    look = [0.06 * math.sin(a), -0.12, 0.08]
    _keys.append([round(_u, 3), [round(v, 2) for v in pos], [round(v, 2) for v in look]])
    _u += 0.036
_keys += [[0.94, list(_hook_pos), list(_hook_look)], [1.0, list(_hook_pos), list(_hook_look)]]
cam = {"keys": _keys, "ease": "sine"}

obj = {
    "_doc": "generic 3.5-inch floppy, no brand/logo/text; tools/obj_floppy.py; 1 unit = 10 mm; shape from Wikimedia disassembly photos",
    "master_seconds": T,
    "bg": list(CREAM),
    "env": 0.95,
    "lens": 40,
    "near": 0.15,
    "view_offset": 0.18,
    "hero_look_down": 0.06,
    "hero_tilt": 18,
    "hero_yaw": 8,
    "hero_dolly": 1.14,
    "hemi": 0.50,
    "lights": [
        [[6, -8, 9], 2.15, [1.0, 0.97, 0.92]],
        [[-6, -3, 3], 0.90, [0.72, 0.82, 1.0]],
        [[5, 9, 6], 2.40, [1.0, 0.98, 0.94]],
        [[-5, 7, 5], 1.40, [0.70, 0.80, 1.0]],
    ],
    "contact_shadow": {"pos": [0, 0, -0.42], "size": [12, 12], "opacity": 0.16, "color": list(SHADOW)},
    "timeline": {"overshoot": 1.4, "float": 0, "float_cycles": 2, "pulse": 0.03,
                 "shake": 0, "ghost": True, "ghost_scale": 0.90, "ghost_alpha0": 0.48},
    "intro": {"start": 1.2 / T, "end": 2.15 / T, "stagger": 0.28},
    "root": {"rot_deg": [62, 0, -8]},  # lie the disk facing camera, slightly tilted
    "parts": parts,
    "actions": actions,
    "camera": cam,
    "stage": {"bloom": False},
    "parts_index": {
        "housing": "black 3.5-inch plastic shell (ghost)",
        "label": "blank label panel, no writing",
        "shutter": "sliding metal shutter — hook slides it open",
        "liner": "nonwoven dust liner",
        "disk": "thin dark magnetic disk with silver hub on its face",
        "write_tab": "write-protect slider, no text",
    },
}

out = Path(__file__).resolve().parents[1] / "shotlib/objects/floppy.json"
out.write_text(json.dumps(obj, indent=2))
print("wrote", out, "parts", len(parts))
