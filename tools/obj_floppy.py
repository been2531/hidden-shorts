"""Generic 3.5-inch floppy disk (own geometry, NO logo/label text, no FAA marks).
1 unit = 10 mm. Real disk is ~90 x 94 x 3.3 mm; thickness is slightly exaggerated
(5.5 mm) so the shutter and hub read on camera. Parts match a public disassembly
photo: plastic shell, sliding metal shutter, spring, nonwoven liner, magnetic
disk, metal hub with two drive holes, write-protect tab. No brand, no lined
label writing, no facility ident.
Run: python3 tools/obj_floppy.py
"""
import json
import sys
from pathlib import Path

_TOOLS = Path(__file__).resolve().parent
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))
from _stage import exploded_pos, hold_keys, isolate_actions, focus_part_keys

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
    explode=[0, 0, -4.0], at=0.90, fly=0.035, side="double", env_k=1.35,
    gloss=True, clearcoat=0.72, clearcoat_rough=0.18,
    sub=[
        # head window the shutter covers (dark recess on the front face)
        {"geo": {"type": "box", "size": [1.35, 2.45, 0.10], "bevel": 0.03},
         "pos": [0.0, -2.90, 0.26], "color": [0.04, 0.04, 0.045], "rough": 0.55},
        # write-protect notch cut into the top-right corner (label up, shutter down)
        {"geo": {"type": "box", "size": [0.58, 0.58, 0.58], "bevel": 0.04},
         "pos": [3.95, 4.18, 0.0], "color": [0.035, 0.035, 0.04], "rough": 0.55},
    ],
))

# Blank label panel — smaller, glued to the shell (no lines, no writing)
parts.append(part(
    "label", {"type": "box", "size": [3.35, 2.15, 0.07], "bevel": 0.05},
    [0.68, 0.63, 0.52], [0.10, 1.95, 0.31], metal=0.02, rough=0.82,
    explode=[0.0, 0.0, 0.06], at=0.90, fly=0.02,
))

# Sliding metal shutter (rest = closed over the head window)
parts.append(part(
    "shutter", {"type": "box", "size": [3.60, 3.20, 0.32], "bevel": 0.08},
    [0.86, 0.87, 0.89], [0.0, -2.85, 0.42], metal=0.94, rough=0.12,
    explode=[-3.6, -3.2, 1.4], at=0.90, fly=0.028, env_k=1.25,
    gloss=True, clearcoat=0.55, clearcoat_rough=0.16,
    sub=[
        {"geo": {"type": "box", "size": [1.20, 2.25, 0.10], "bevel": 0.03},
         "pos": [0.15, 0.05, 0.12], "color": [0.55, 0.56, 0.58], "metal": 0.72, "rough": 0.28},
    ],
))

# Nonwoven liner — offset opposite the disk so both stay readable
parts.append(part(
    "liner", {"type": "cyl", "r": 3.15, "h": 0.28, "seg": 36},
    [0.30, 0.26, 0.22], [0, -0.15, 0.02], metal=0.02, rough=0.88,
    explode=[0, -4.0, 0.4], at=0.88, fly=0.026, alpha=1.0, ghost=False, env_k=0.28,
))

# Thin dark-brown/black magnetic disk with a visible silver hub on its face.
# Explode it along +Y (up the label axis) and ghost it so it never covers
# the shell/shutter/liner, and so it stays inside the frame.
parts.append(part(
    "disk", {"type": "cyl", "r": 3.95, "h": 0.22, "seg": 48},
    [0.06, 0.04, 0.03], [0, -0.15, 0.06], metal=0.28, rough=0.22,
    explode=[0, 4.0, 0.2], at=0.88, fly=0.028, env_k=1.15, ghost=False,
    gloss=True, clearcoat=0.62, clearcoat_rough=0.18,
    sub=[
        # silver metal hub on the camera-facing disc surface
        {"geo": {"type": "cyl", "r": 1.32, "h": 0.20, "seg": 28},
         "pos": [0, 0, 0.16],
         "color": [0.84, 0.85, 0.87], "metal": 0.92, "rough": 0.14},
        {"geo": {"type": "cyl", "r": 0.52, "h": 0.10, "seg": 20},
         "pos": [0, 0, 0.24],
         "color": [0.72, 0.73, 0.75], "metal": 0.90, "rough": 0.18},
        # two characteristic drive holes
        {"geo": {"type": "box", "size": [0.42, 0.42, 0.18], "bevel": 0.04},
         "pos": [-0.38, 0.38, 0.20], "color": [0.12, 0.12, 0.13], "rough": 0.5},
        {"geo": {"type": "box", "size": [0.55, 0.38, 0.18], "bevel": 0.04},
         "pos": [0.25, -0.40, 0.20], "color": [0.12, 0.12, 0.13], "rough": 0.5},
    ],
))

# Write-protect tab (corner slider) — no text
parts.append(part(
    "write_tab", {"type": "box", "size": [0.48, 0.48, 0.28], "bevel": 0.07},
    [0.16, 0.165, 0.17], [3.95, 4.18, 0.12], metal=0.22, rough=0.32,
    explode=[1.15, 1.25, 0.35], at=0.90, fly=0.02,
    gloss=True, clearcoat=0.35, clearcoat_rough=0.28,
))

# Per-caption staging. Windows match storyboard params.window (master T=39).
# 6 shutter slides; 7 liner isolate (brief); 8 disk spin; 9 write-tab toggle;
# 10 pull-back size comparison; 11 assembled glossy floppy.
W = [
    (0.00000, 0.07949),  # FAA retires floppies
    (0.07949, 0.15385),  # Weather on old disks
    (0.15385, 0.23590),  # A digital display
    (0.23590, 0.32308),  # Four old systems
    (0.32308, 0.41282),  # First five upgrades
    (0.41282, 0.48974),  # Four hundred thirty-five
    (0.48974, 0.55897),  # A sliding shutter
    (0.55897, 0.62564),  # A liner keeps dust
    (0.62564, 0.70000),  # A spinning magnetic disk
    (0.70000, 0.77949),  # Alerts shared instantly
    (0.77949, 0.85641),  # Pilot reports too
    (0.85641, 1.00000),  # so now you know why
]
SHELL = {"housing", "label", "shutter", "write_tab"}
SHELL = {"housing", "label", "shutter", "write_tab"}
FEAT = [
    SHELL,   # assembled hook — hide disk/liner so they cannot show through
    SHELL,
    SHELL,
    None,    # explode overview
    SHELL,
    {"housing", "label"},
    {"shutter"},
    {"liner"},
    {"disk"},
    {"write_tab", "housing"},
    SHELL,
    SHELL,   # reassembled glossy disk
]

shutter_move = [
    [0.00, [0, 0, 0], [0, 0, 0]],
    [0.488, [0, 0, 0], [0, 0, 0]],
    [0.512, [2.35, 0, 0], [0, 0, 0]],
    [0.700, [2.35, 0, 0], [0, 0, 0]],
    [0.760, [0, 0, 0], [0, 0, 0]],
    [1.00, [0, 0, 0], [0, 0, 0]],
]
disk_spin = [
    [0.00, [0, 0, 0], [0, 0, 0]],
    [0.624, [0, 0, 0], [0, 0, 0]],
    [0.700, [0, 0, 0], [0, 0, 360]],
    [0.760, [0, 0, 0], [0, 0, 360]],
    [1.00, [0, 0, 0], [0, 0, 0]],
]
tab_toggle = [
    [0.00, [0, 0, 0], [0, 0, 0]],
    [0.698, [0, 0, 0], [0, 0, 0]],
    [0.718, [0, -0.42, 0], [0, 0, 0]],
    [0.736, [0, 0, 0], [0, 0, 0]],
    [0.754, [0, -0.42, 0], [0, 0, 0]],
    [0.772, [0, 0, 0], [0, 0, 0]],
    [1.00, [0, 0, 0], [0, 0, 0]],
]

actions = [
    {"parts": ["shutter"], "move": shutter_move, "ease": "sine"},
    {"parts": ["disk"], "move": disk_spin, "ease": "sine"},
    {"parts": ["write_tab"], "move": tab_toggle, "ease": "sine"},
]
actions += isolate_actions([p["name"] for p in parts],
                           [(a, b, f) for (a, b), f in zip(W, FEAT)],
                           ghost=0.20)
# Last-wins: fully hide disk/liner unless they are featured (or during the
# explode overview). Stops them showing through the assembled ghost shell.
def _vis_keys(name, on=1.0, off=0.0):
    ks = []
    for (u0, u1), feat in zip(W, FEAT):
        val = on if (feat is None or name in feat) else off
        ks += [[round(u0 + 0.01, 4), val], [round(max(u0 + 0.012, u1 - 0.006), 4), val]]
    if ks[0][0] > 0:
        ks.insert(0, [0.0, ks[0][1]])
    ks.append([1.0, off])
    return ks

actions.append({"parts": ["disk"], "alpha": _vis_keys("disk"), "ease": "sine"})
actions.append({"parts": ["liner"], "alpha": _vis_keys("liner"), "ease": "sine"})

def _e(name):
    p = next(x for x in parts if x["name"] == name)
    return exploded_pos(p["pos"], p.get("explode"))


def _off(look, offset):
    return [round(look[i] + offset[i], 2) for i in range(3)], [round(v, 2) for v in look]


housing_e = _e("housing")
shutter_e = _e("shutter")
liner_e = _e("liner")
disk_e = _e("disk")
tab_e = _e("write_tab")

_hook_pos, _hook_look = [5.0, -18.8, 10.2], [0.0, -0.15, 0.05]
_cams = [
    (_hook_pos, _hook_look),
    ([8.6, -16.2, 7.2], [0.05, -0.1, 0.08]),
    ([-7.2, -17.4, 9.0], [0.0, -0.05, 0.08]),
    ([6.4, -21.5, 8.4], [0.1, 0.2, 0.15]),
    ([11.2, -18.6, 4.2], [0.4, 0.1, 0.2]),
    _off(housing_e, [-6.8, -16.5, 7.4]),
    _off(shutter_e, [2.4, -11.2, 4.6]),
    _off(liner_e, [1.8, -10.4, 6.2]),
    _off(disk_e, [3.2, -12.0, 7.4]),
    _off([0.4*housing_e[i]+0.6*tab_e[i] for i in range(3)], [6.5, -16.5, 8.8]),
    ([7.2, -28.5, 14.5], [0.0, -0.1, 0.1]),  # pull-back size comparison
    (_hook_pos, _hook_look),
]
cam = {"keys": hold_keys([(W[i][0], W[i][1], _cams[i][0], _cams[i][1]) for i in range(12)]),
       "ease": "sine"}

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
    "intro": {"start": 0.2359, "end": 0.2640, "stagger": 0.28, "keep_start": True},
    "root": {"rot_deg": [62, 0, -8]},  # lie the disk facing camera, slightly tilted
    "parts": parts,
    "actions": actions,
    "camera": cam,
    "focus_parts": focus_part_keys((a, b, f) for (a, b), f in zip(W, FEAT)),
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
