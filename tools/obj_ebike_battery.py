"""Generic e-bike rack/downtube lithium pack (own geometry, NO logo/text).
1 unit = 10 mm. Shape loosely referenced from Wikimedia Commons photos of
handle-top pedelec packs (Bosch Powerpack 400 and a Yamaha-style downtube
pack) — handle loop, tall rounded case, LED window, bottom contacts.
No brand marks, no model text, no decorative stripe.
Interior: illustrative rack of 18650-class cylinders + nickel strips + PCM
(not a teardown of any commercial pack, and not a depiction of the Brooklyn fire).
Run: python3 tools/obj_ebike_battery.py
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

# Satin charcoal rounded case — glossy-black family like many downtube packs,
# no silver/blue brand graphic.
parts.append(part(
    "housing", {"type": "box", "size": [9.6, 9.0, 24.5], "bevel": 0.95},
    [0.07, 0.075, 0.08], [0, 0, 0], metal=0.22, rough=0.20,
    explode=[0, -11.5, 0], at=0.80, fly=0.035, side="double", env_k=1.45,
    gloss=True, clearcoat=0.78, clearcoat_rough=0.18,
))

# Carry handle: three rounded bars forming a loop (no cutout boolean needed).
# Loop sits ON TOP of the case and slightly toward camera so the hole reads.
parts.append(part(
    "handle_top", {"type": "box", "size": [9.15, 2.70, 1.95], "bevel": 0.85},
    [0.07, 0.075, 0.08], [0, -1.35, 15.40], metal=0.22, rough=0.20,
    explode=[0, -11.5, 0], at=0.80, fly=0.03, env_k=1.45,
    gloss=True, clearcoat=0.78, clearcoat_rough=0.18,
))
parts.append(part(
    "handle_l", {"type": "box", "size": [2.20, 2.70, 4.55], "bevel": 0.70},
    [0.07, 0.075, 0.08], [-3.48, -1.35, 13.20], metal=0.22, rough=0.20,
    explode=[0, -11.5, 0], at=0.80, fly=0.03, env_k=1.45,
    gloss=True, clearcoat=0.78, clearcoat_rough=0.18,
))
parts.append(part(
    "handle_r", {"type": "box", "size": [2.20, 2.70, 4.55], "bevel": 0.70},
    [0.07, 0.075, 0.08], [3.48, -1.35, 13.20], metal=0.22, rough=0.20,
    explode=[0, -11.5, 0], at=0.80, fly=0.03, env_k=1.45,
    gloss=True, clearcoat=0.78, clearcoat_rough=0.18,
))
# Opaque top deck under the handle so internals never read through the hole
parts.append(part(
    "top_deck", {"type": "box", "size": [9.35, 8.7, 0.62], "bevel": 0.28},
    [0.07, 0.075, 0.08], [0, 0.05, 12.22], metal=0.22, rough=0.20,
    explode=[0, -11.5, 0], at=0.80, fly=0.03, env_k=1.45,
    gloss=True, clearcoat=0.78, clearcoat_rough=0.18,
))
# Stepped foot like a real downtube / rack pack
parts.append(part(
    "foot", {"type": "box", "size": [8.6, 8.15, 2.35], "bevel": 0.55},
    [0.065, 0.068, 0.072], [0, 0.20, -13.30], metal=0.22, rough=0.22,
    explode=[0, -11.5, 0], at=0.80, fly=0.03, env_k=1.4,
    gloss=True, clearcoat=0.6, clearcoat_rough=0.24,
))

# Sliding latch under the handle (hook click).
parts.append(part(
    "latch", {"type": "box", "size": [2.6, 1.20, 1.40], "bevel": 0.22},
    [0.06, 0.062, 0.065], [0, -4.15, 12.05], metal=0.18, rough=0.35,
    explode=[0, -11.5, 0], at=0.80, fly=0.028,
    gloss=True, clearcoat=0.4, clearcoat_rough=0.28,
))
# Recessed LED window like a real handle-top pack
parts.append(part(
    "led_window", {"type": "box", "size": [5.6, 0.14, 1.85], "bevel": 0.06},
    [0.22, 0.23, 0.24], [0, -4.52, 10.15], metal=0.35, rough=0.32,
    explode=[0, -11.5, 0], at=0.80, fly=0.02,
))

# Four status LEDs in a small window under the handle — no numerals or text.
led_xs = [-1.35, -0.45, 0.45, 1.35]
for i, x in enumerate(led_xs):
    parts.append(part(
        f"led{i}", {"type": "cyl", "r": 0.16, "h": 0.12, "seg": 16},
        [0.18, 0.78, 0.42], [x, -4.58, 10.15], metal=0.08, rough=0.16,
        rot=[90, 0, 0], explode=[0, -11.5, 0], at=0.80, fly=0.02,
        emit=[0.25, 1.0, 0.45], emitStrength=0,
    ))

# Inner plastic tray / cell rack
parts.append(part(
    "tray", {"type": "box", "size": [7.55, 6.35, 22.4], "bevel": 0.18},
    [0.22, 0.23, 0.24], [0, 0.08, -0.4], metal=0.04, rough=0.70,
    explode=[0, 2.4, 0.4], at=0.79, fly=0.03, alpha=0.50, side="double", ghost=True,
))

# 3 x 2 x 3 rack of 18650-class cells (illustrative count). Cylinders stand
# along Z so the explode reads as "rows of cells".
CELL_R, CELL_H = 0.90, 6.50
xs = [-2.05, 0.0, 2.05]
ys = [-1.15, 1.15]
zs = [-7.6, -0.6, 5.9]
n = 0
for iz, z in enumerate(zs):
    for iy, y in enumerate(ys):
        for ix, x in enumerate(xs):
            # tidy expanded grid — no tilt. Offsets stay axis-aligned so
            # rows remain parallel with the nickel strips.
            ex = (ix - 1) * 1.55
            ey = (iy * 2 - 1) * 1.15
            ez = (iz - 1) * 1.35
            cap_col = [0.78, 0.80, 0.82]
            wrap = [0.20, 0.21, 0.23]  # generic dark wrap, no print
            parts.append(part(
                f"cell{n}", {"type": "cyl", "r": CELL_R, "h": CELL_H, "seg": 22},
                wrap, [x, y, z], metal=0.18, rough=0.48,
                explode=[ex, ey, ez],
                at=0.78 + n * 0.002, fly=0.024, env_k=1.08,
                emit=[0.95, 0.32, 0.07], emitStrength=0,
                sub=[
                    # steel positive cap / button
                    {"geo": {"type": "cyl", "r": 0.62, "h": 0.16, "seg": 18},
                     "pos": [0, 0, CELL_H / 2 + 0.04],
                     "color": cap_col, "metal": 0.82, "rough": 0.22},
                    {"geo": {"type": "cyl", "r": 0.28, "h": 0.14, "seg": 14},
                     "pos": [0, 0, CELL_H / 2 + 0.14],
                     "color": cap_col, "metal": 0.86, "rough": 0.18},
                    # negative can rim
                    {"geo": {"type": "cyl", "r": 0.78, "h": 0.10, "seg": 18},
                     "pos": [0, 0, -CELL_H / 2 - 0.02],
                     "color": [0.70, 0.72, 0.74], "metal": 0.80, "rough": 0.28},
                ],
            ))
            n += 1

# Nickel strips across the top of each layer (simple welded bus, illustrative)
for i, z in enumerate([z + CELL_H / 2 + 0.12 for z in zs]):
    parts.append(part(
        f"strip{i}", {"type": "box", "size": [6.15, 3.05, 0.08], "bevel": 0.02},
        [0.86, 0.87, 0.89], [0, 0.0, z], metal=0.92, rough=0.22,
        explode=[0.0, 1.6, (i - 1) * 1.35],
        at=0.785, fly=0.022,
    ))

# Protection / PCM board at the bottom of the rack
parts.append(part(
    "pcm", {"type": "box", "size": [6.6, 5.2, 0.22], "bevel": 0.04},
    [0.12, 0.42, 0.24], [0, 0.05, -11.55], metal=0.08, rough=0.55,
    explode=[0, 2.2, -2.4], at=0.79, fly=0.025,
    emit=[0.25, 0.85, 0.40], emitStrength=0,
    sub=[
        {"geo": {"type": "box", "size": [1.35, 1.05, 0.28], "bevel": 0.04},
         "pos": [-1.8, 0.4, 0.22], "color": [0.08, 0.08, 0.09], "rough": 0.45},
        {"geo": {"type": "box", "size": [0.85, 0.62, 0.22], "bevel": 0.03},
         "pos": [1.6, -0.7, 0.20], "color": [0.08, 0.08, 0.09], "rough": 0.45},
        {"geo": {"type": "box", "size": [0.55, 0.55, 0.32], "bevel": 0.04},
         "pos": [2.15, 1.4, 0.22], "color": [0.55, 0.42, 0.16], "metal": 0.15, "rough": 0.55},
        # nickel weld pads
        {"geo": {"type": "box", "size": [0.55, 0.35, 0.06], "bevel": 0.01},
         "pos": [-2.4, -1.8, 0.14], "color": [0.86, 0.87, 0.89], "metal": 0.92, "rough": 0.2},
        {"geo": {"type": "box", "size": [0.55, 0.35, 0.06], "bevel": 0.01},
         "pos": [2.4, -1.8, 0.14], "color": [0.86, 0.87, 0.89], "metal": 0.92, "rough": 0.2},
    ],
))

# Bottom discharge / charge contacts (two gold pads) — no brand barrel plug
parts.append(part(
    "contact0", {"type": "cyl", "r": 0.38, "h": 0.28, "seg": 16},
    [0.82, 0.68, 0.28], [-1.35, -3.45, -12.55], metal=0.88, rough=0.22,
    explode=[-1.6, -2.2, -2.0], at=0.79, fly=0.02,
))
parts.append(part(
    "contact1", {"type": "cyl", "r": 0.38, "h": 0.28, "seg": 16},
    [0.82, 0.68, 0.28], [1.35, -3.45, -12.55], metal=0.88, rough=0.22,
    explode=[1.6, -2.2, -2.0], at=0.79, fly=0.02,
))

# Rear mounting rail hint (simple slot, no brand key)
parts.append(part(
    "rail", {"type": "box", "size": [3.4, 1.05, 18.5], "bevel": 0.16},
    [0.08, 0.085, 0.09], [0, 3.35, -0.8], metal=0.22, rough=0.50,
    explode=[0, 2.8, -0.4], at=0.80, fly=0.028,
))

# Latch click on the hook, then one cell glows during the runaway beat (~u 0.50)
latch_move = [
    [0.00, [0, 0, 0]],
    [0.016, [0, 0.55, -0.18]],
    [0.034, [0, 0, 0]],
    [1.00, [0, 0, 0]],
]
led_emit = [[0, 0], [0.018, 0], [0.028, 1.15], [0.22, 1.15], [0.30, 0], [1, 0]]
swell = [
    [0.00, [1, 1, 1]],
    [0.48, [1, 1, 1]],
    [0.52, [1.08, 1.08, 1.08]],
    [0.58, [1.08, 1.08, 1.08]],
    [0.63, [1, 1, 1]],
    [1.00, [1, 1, 1]],
]
heat = [[0, 0], [0.48, 0], [0.52, 0.95], [0.58, 0.95], [0.64, 0], [1, 0]]

actions = [
    {"parts": ["latch"], "move": latch_move, "ease": "sine"},
    {"parts": ["led0", "led1", "led2", "led3"], "emit": led_emit},
    {"parts": ["cell0"], "scale": swell, "ease": "sine"},
    {"parts": ["cell0"], "emit": heat},
    {"parts": ["pcm"], "emit": [[0, 0], [0.62, 0], [0.66, 0.40], [0.74, 0.40], [0.78, 0], [1, 0]]},
]

# Standing pack including the raised handle loop. Dense keys (gap <= 1.4 s)
# so house-look callouts (hardcoded dist 28.5) never punch in and crop the
# ~30-unit pack. Late keys stay further back so s11 keeps the handle in frame.
import math
_hook_pos, _hook_look = [7.2, -60.0, 8.8], [0.0, 0.25, 1.4]
_keys = [[0.0, list(_hook_pos), list(_hook_look)], [0.028, list(_hook_pos), list(_hook_look)]]
_u = 0.055
while _u < 0.935:
    a = (_u - 0.055) / 0.88 * math.pi * 2.0
    if 0.76 <= _u <= 0.88:
        # s11 lives near u=0.82 — wide enough for the handle, close enough
        # that empty_ratio stays <= 0.86 (y=-76 scored 0.872).
        pos = [7.8, -66.5, 9.2]
        look = [0.05, 0.15, 1.55]
    else:
        pos = [7.6 + 1.2 * math.sin(a), -66.0 - 2.0 * abs(math.sin(a * 0.5)),
               7.6 + 1.8 * math.cos(a)]
        look = [0.08 * math.sin(a), 0.14, 1.55 + 0.3 * math.cos(a)]
    _keys.append([round(_u, 3), [round(v, 2) for v in pos], [round(v, 2) for v in look]])
    _u += 0.036
_keys += [[0.94, list(_hook_pos), list(_hook_look)], [1.0, list(_hook_pos), list(_hook_look)]]
cam = {"keys": _keys, "ease": "sine"}

obj = {
    "_doc": "generic e-bike lithium pack, no brand/logo/text; tools/obj_ebike_battery.py; 1 unit = 10 mm; shape reference = Wikimedia handle-top pedelec packs (not Bosch/Yamaha clones)",
    "master_seconds": T,
    "bg": list(CREAM),
    "env": 0.95,
    "lens": 40,
    "near": 0.15,
    "view_offset": 0.18,
    "hero_look_down": 0.04,
    "hero_tilt": 8,
    "hero_yaw": 12,
    "hero_dolly": 1.18,
    "hemi": 0.48,
    "lights": [
        [[8, -10, 16], 2.20, [1.0, 0.97, 0.92]],
        [[-8, -4, 6], 0.88, [0.72, 0.82, 1.0]],
        [[7, 12, 10], 2.50, [1.0, 0.98, 0.94]],
        [[-6, 10, 8], 1.40, [0.70, 0.80, 1.0]],
    ],
    "contact_shadow": {"pos": [0, 0, -13.6], "size": [12, 10], "opacity": 0.16, "color": list(SHADOW)},
    "timeline": {"overshoot": 1.4, "float": 0, "float_cycles": 2, "pulse": 0.03,
                 "shake": 0, "ghost": True, "ghost_scale": 0.35, "ghost_alpha0": 0.48},
    "intro": {"start": 1.2 / T, "end": 2.15 / T, "stagger": 0.28},
    "root": {"rot_deg": [4, 0, -12]},
    "parts": parts,
    "actions": actions,
    "camera": cam,
    "stage": {"bloom": False},
    "parts_index": {
        "housing": "satin charcoal rounded case (ghost) with rim-light catch",
        "handle_top": "carry-handle loop (no brand cutout graphic)",
        "latch": "sliding latch under the handle — hook click",
        "led0": "four status LEDs in a blank window",
        "tray": "inner plastic cell rack",
        "cell0": "18650-class cylinder + steel cap (illustrative rack of 18)",
        "strip0": "nickel bus strips across each layer",
        "pcm": "protection / PCM board with weld pads (illustrative)",
        "contact0": "gold discharge pads at the bottom",
        "rail": "plain rear mounting rail, no brand key",
    },
}

out = Path(__file__).resolve().parents[1] / "shotlib/objects/ebike_battery.json"
out.write_text(json.dumps(obj, indent=2))
print("wrote", out, "parts", len(parts))
