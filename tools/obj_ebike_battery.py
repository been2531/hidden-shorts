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

# Satin charcoal rounded case — glossy-black family like many downtube packs,
# no silver/blue brand graphic.
parts.append(part(
    "housing", {"type": "box", "size": [9.6, 9.0, 24.5], "bevel": 0.95},
    [0.07, 0.075, 0.08], [0, 0, 0], metal=0.04, rough=0.40,
    explode=[0, -6.5, 0], at=0.80, fly=0.035, side="double", env_k=1.15,
    gloss=True, clearcoat=0.78, clearcoat_rough=0.18,
))

# Carry handle: three rounded bars forming a loop (no cutout boolean needed).
# Loop sits ON TOP of the case and slightly toward camera so the hole reads.
parts.append(part(
    "handle_top", {"type": "box", "size": [9.15, 2.70, 1.95], "bevel": 0.85},
    [0.07, 0.075, 0.08], [0, -1.35, 15.40], metal=0.04, rough=0.38,
    explode=[0, -3.2, 4.4], at=0.80, fly=0.03, env_k=1.45,
    gloss=True, clearcoat=0.78, clearcoat_rough=0.18,
))
parts.append(part(
    "handle_l", {"type": "box", "size": [2.20, 2.70, 4.55], "bevel": 0.70},
    [0.07, 0.075, 0.08], [-3.48, -1.35, 13.20], metal=0.04, rough=0.38,
    explode=[0, -3.2, 4.4], at=0.80, fly=0.03, env_k=1.45,
    gloss=True, clearcoat=0.78, clearcoat_rough=0.18,
))
parts.append(part(
    "handle_r", {"type": "box", "size": [2.20, 2.70, 4.55], "bevel": 0.70},
    [0.07, 0.075, 0.08], [3.48, -1.35, 13.20], metal=0.04, rough=0.38,
    explode=[0, -3.2, 4.4], at=0.80, fly=0.03, env_k=1.45,
    gloss=True, clearcoat=0.78, clearcoat_rough=0.18,
))
# Opaque top deck under the handle so internals never read through the hole
parts.append(part(
    "top_deck", {"type": "box", "size": [9.35, 8.7, 0.62], "bevel": 0.28},
    [0.07, 0.075, 0.08], [0, 0.05, 12.22], metal=0.04, rough=0.38,
    explode=[0, -3.2, 4.4], at=0.80, fly=0.03, env_k=1.15,
    gloss=True, clearcoat=0.78, clearcoat_rough=0.18,
))
# Stepped foot like a real downtube / rack pack
parts.append(part(
    "foot", {"type": "box", "size": [8.6, 8.15, 2.35], "bevel": 0.55},
    [0.065, 0.068, 0.072], [0, 0.20, -13.30], metal=0.04, rough=0.42,
    explode=[0, -3.2, -4.4], at=0.80, fly=0.03, env_k=1.15,
    gloss=True, clearcoat=0.6, clearcoat_rough=0.24,
))

# Sliding latch under the handle (hook click).
parts.append(part(
    "latch", {"type": "box", "size": [2.6, 1.20, 1.40], "bevel": 0.22},
    [0.06, 0.062, 0.065], [0, -4.15, 12.05], metal=0.12, rough=0.38,
    explode=[0, -3.2, 4.4], at=0.80, fly=0.028,
    gloss=True, clearcoat=0.4, clearcoat_rough=0.28,
))
# Recessed LED window like a real handle-top pack
parts.append(part(
    "led_window", {"type": "box", "size": [5.6, 0.14, 1.85], "bevel": 0.06},
    [0.22, 0.23, 0.24], [0, -4.52, 10.15], metal=0.35, rough=0.32,
    explode=[0, -3.2, 4.4], at=0.80, fly=0.02,
))

# Four status LEDs in a small window under the handle — no numerals or text.
led_xs = [-1.35, -0.45, 0.45, 1.35]
for i, x in enumerate(led_xs):
    parts.append(part(
        f"led{i}", {"type": "cyl", "r": 0.16, "h": 0.12, "seg": 16},
        [0.18, 0.78, 0.42], [x, -4.58, 10.15], metal=0.08, rough=0.16,
        rot=[90, 0, 0], explode=[0, -3.2, 4.4], at=0.80, fly=0.02,
        emit=[0.25, 1.0, 0.45], emitStrength=0,
    ))

# Inner plastic cell holder (engine builds socket plates + nickel strips)
parts.append(part(
    "tray", {"type": "cell_holder", "size": [7.55, 6.35, 22.4]},
    [0.045, 0.046, 0.048], [0, 0.08, -0.4], metal=0.05, rough=0.74,
    at=0.79, fly=0.03,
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
            # Seated layout stays put — the engine locks cell/holder explode
            # so a 2x3 face does not rearrange into a hex cluster.
            wrap = [0.07, 0.22, 0.42]  # dark-blue PVC shrink wrap
            parts.append(part(
                f"cell{n}", {"type": "cell", "r": CELL_R, "h": CELL_H, "seg": 48},
                wrap, [x, y, z], metal=0.10, rough=0.46,
                at=0.78 + n * 0.002, fly=0.024, env_k=1.08,
                emit=[1.0, 0.14, 0.02], emitStrength=0,
            ))
            n += 1

# Nickel strips (engine absorbs these into the holder as ribbons + welds)
for i, z in enumerate([z + CELL_H + 0.08 for z in zs]):
    parts.append(part(
        f"strip{i}", {"type": "box", "size": [6.15, 0.30, 0.05], "bevel": 0.01},
        [0.86, 0.87, 0.89], [0, 0.0, z], metal=0.92, rough=0.22,
        at=0.785, fly=0.022,
    ))

# Protection / PCM board — opaque FR4-green PCB with chips, traces, weld pads.
# Must read as a real board (not a glass pane) on "A protection board".
parts.append(part(
    "pcm", {"type": "bms", "size": [9.2, 2.8, 0.16]},
    [0.045, 0.26, 0.11], [0, 0.05, -11.55], metal=0.04, rough=0.55,
    explode=[0, 2.2, -2.4], at=0.79, fly=0.025,
    sub=[
        {"geo": {"type": "box", "size": [1.55, 1.15, 0.32], "bevel": 0.04},
         "pos": [-1.7, 0.55, 0.36], "color": [0.06, 0.06, 0.07], "rough": 0.45},
        {"geo": {"type": "box", "size": [1.05, 0.78, 0.26], "bevel": 0.03},
         "pos": [1.55, -0.65, 0.33], "color": [0.06, 0.06, 0.07], "rough": 0.45},
        {"geo": {"type": "box", "size": [0.72, 0.62, 0.22], "bevel": 0.03},
         "pos": [2.05, 1.35, 0.31], "color": [0.07, 0.07, 0.08], "rough": 0.42},
        {"geo": {"type": "box", "size": [0.85, 0.55, 0.20], "bevel": 0.03},
         "pos": [-0.15, -1.35, 0.30], "color": [0.06, 0.06, 0.07], "rough": 0.45},
        {"geo": {"type": "box", "size": [0.38, 0.18, 0.14], "bevel": 0.02},
         "pos": [-2.4, -1.55, 0.27], "color": [0.18, 0.14, 0.08], "rough": 0.4},
        {"geo": {"type": "box", "size": [0.38, 0.18, 0.14], "bevel": 0.02},
         "pos": [-1.9, -1.55, 0.27], "color": [0.18, 0.14, 0.08], "rough": 0.4},
        {"geo": {"type": "box", "size": [0.32, 0.16, 0.12], "bevel": 0.02},
         "pos": [0.75, 1.85, 0.26], "color": [0.78, 0.70, 0.28], "metal": 0.7, "rough": 0.3},
        {"geo": {"type": "box", "size": [0.32, 0.16, 0.12], "bevel": 0.02},
         "pos": [1.15, 1.85, 0.26], "color": [0.78, 0.70, 0.28], "metal": 0.7, "rough": 0.3},
        {"geo": {"type": "box", "size": [2.85, 0.10, 0.04], "bevel": 0.01},
         "pos": [0.2, 0.95, 0.22], "color": [0.55, 0.38, 0.16], "metal": 0.55, "rough": 0.35},
        {"geo": {"type": "box", "size": [0.10, 2.15, 0.04], "bevel": 0.01},
         "pos": [-0.45, 0.05, 0.22], "color": [0.55, 0.38, 0.16], "metal": 0.55, "rough": 0.35},
        {"geo": {"type": "box", "size": [2.05, 0.10, 0.04], "bevel": 0.01},
         "pos": [1.05, -0.35, 0.22], "color": [0.55, 0.38, 0.16], "metal": 0.55, "rough": 0.35},
        # nickel weld pads
        {"geo": {"type": "box", "size": [0.55, 0.35, 0.08], "bevel": 0.01},
         "pos": [-2.4, -2.15, 0.24], "color": [0.86, 0.87, 0.89], "metal": 0.92, "rough": 0.2},
        {"geo": {"type": "box", "size": [0.55, 0.35, 0.08], "bevel": 0.01},
         "pos": [2.4, -2.15, 0.24], "color": [0.86, 0.87, 0.89], "metal": 0.92, "rough": 0.2},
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

# Delay seating so mechanism close-ups happen while the pack is still exploded.
SHELL = {
    "housing", "handle_top", "handle_l", "handle_r", "top_deck", "foot",
    "latch", "led_window", "led0", "led1", "led2", "led3", "rail",
}
for _p in parts:
    n = _p["name"]
    if n == "pcm":
        _p["category"] = "bms"
    if n.startswith("cell"):
        _p["category"] = "cell"
    if n in SHELL:
        _p["at"] = 0.90
    elif n.startswith("cell"):
        _p["at"] = round(min(0.895, 0.87 + max(0.0, _p["at"] - 0.78)), 5)
    elif n.startswith("strip") or n in {"tray", "pcm", "contact0", "contact1"}:
        _p["at"] = 0.885

# Per-caption staging. Windows match storyboard params.window (master T=39).
W = [
    (0.00000, 0.08462),  # Six adults died
    (0.08462, 0.15128),  # Called before dawn
    (0.15128, 0.23590),  # Cause not named
    (0.23590, 0.30769),  # Not that fire
    (0.30769, 0.37436),  # Rows of lithium cells
    (0.37436, 0.43846),  # Cells in a rack
    (0.43846, 0.50000),  # Ions between layers
    (0.50000, 0.58462),  # Cells can run away
    (0.58462, 0.64872),  # Heat can jump cells
    (0.64872, 0.72821),  # A protection board
    (0.72821, 0.79487),  # Cause still under investigation
    (0.79487, 0.86667),  # Findings will be shared
    (0.86667, 1.00000),  # so now you know why
]
CELLS = {f"cell{i}" for i in range(18)}
SHELL_PARTS = {"housing", "handle_top", "handle_l", "handle_r", "top_deck",
               "foot", "latch", "led_window", "led0", "led1", "led2", "led3", "rail"}
STRIPS = {"strip0", "strip1", "strip2"}
FEAT = [
    None,
    None,
    None,
    {"housing", "handle_top", "handle_l", "handle_r", "top_deck", "foot", "latch"} | CELLS | STRIPS | {"tray"},
    CELLS | STRIPS,
    CELLS | STRIPS | {"tray"},
    {"cell7"},
    {"cell7"},
    CELLS | STRIPS,
    {"pcm"},  # board only — cells stay ghosted so auto-frame can push in
    {"housing", "handle_top", "handle_l", "handle_r", "top_deck", "foot", "latch"},
    CELLS | STRIPS | {"tray", "pcm"},
    None,
]

latch_move = [
    [0.00, [0, 0, 0]],
    [0.016, [0, 0.55, -0.18]],
    [0.034, [0, 0, 0]],
    [1.00, [0, 0, 0]],
]
# LEDs glow through the hook and the "Called before dawn" beat
led_emit = [[0, 0], [0.018, 0], [0.028, 1.15], [0.145, 1.15], [0.175, 0], [1, 0]]

# Isolate cell7 (center of the middle layer), swell + heat on runaway,
# then spread heat cell-to-cell on the next beat.
swell = [
    [0.00, [1, 1, 1]],
    [0.498, [1, 1, 1]],
    [0.530, [1.10, 1.10, 1.10]],
    [0.575, [1.10, 1.10, 1.10]],
    [0.600, [1.04, 1.04, 1.04]],
    [0.650, [1, 1, 1]],
    [1.00, [1, 1, 1]],
]
heat7 = [[0, 0], [0.498, 0], [0.515, 2.6], [0.575, 2.4], [0.640, 2.0], [0.662, 0], [1, 0]]
# neighbor rings around cell7 (n = iz*6 + iy*3 + ix; cell7 = iz1,iy0,ix1)
SPREAD = [
    (["cell6", "cell8", "cell10", "cell4", "cell1", "cell13"], 0.590, 0.612),
    (["cell3", "cell5", "cell9", "cell11", "cell0", "cell2", "cell12", "cell14"], 0.610, 0.632),
    (["cell15", "cell16", "cell17"], 0.628, 0.646),
]
HOT = {"cell7"} | {n for group, *_ in SPREAD for n in group}
# Auto-frame focus per beat: cells, hot cells, BMS board. None = opaque pack.
FOCUS = [
    None,            # hook — standing pack
    None,            # explode overview
    None,            # cause not named
    None,            # not that fire
    CELLS | STRIPS,  # rows of lithium cells
    CELLS | STRIPS | {"tray"},  # cells in a rack
    {"cell7"},       # ions between layers
    {"cell7"},       # cells can run away
    HOT,             # heat can jump cells
    {"pcm"},         # protection board
    None,            # cause still under investigation
    None,            # findings will be shared
    None,            # loop
]
rack_pulse = [
    [0.00, [1, 1, 1]],
    [0.374, [1, 1, 1]],
    [0.396, [1.06, 1.06, 1.06]],
    [0.418, [1, 1, 1]],
    [0.434, [1.06, 1.06, 1.06]],
    [0.448, [1, 1, 1]],
    [1.00, [1, 1, 1]],
]

actions = [
    {"parts": ["latch"], "move": latch_move, "ease": "sine"},
    {"parts": ["led0", "led1", "led2", "led3"], "emit": led_emit},
    {"parts": ["cell7"], "scale": swell, "ease": "sine"},
    {"parts": ["cell7"], "emit": heat7},
    {"parts": ["tray"], "scale": rack_pulse, "ease": "sine"},
    {"parts": ["pcm"], "emit": [[0, 0], [1, 0]]},
]
for group, u_on, u_hold in SPREAD:
    actions.append({
        "parts": group,
        "emit": [[0, 0], [round(u_on - 0.008, 4), 0], [round(u_on, 4), 1.85],
                 [round(u_hold, 4), 1.55], [0.662, 0], [1, 0]],
    })
# On single-part macros, almost hide the shell so auto-frame can push in
# on the cell/board without cropping a ghosted housing, and QA sees the focus.
_MACRO_U0 = {round(W[i][0], 5) for i in (6, 7, 9)}  # cell close, runaway, BMS


def _ghost_for(name, feat, u0, u1):
    if name in SHELL_PARTS and round(float(u0), 5) in _MACRO_U0:
        return 0.05
    return 0.20


actions += isolate_actions([p["name"] for p in parts],
                           [(a, b, f) for (a, b), f in zip(W, FEAT)],
                           ghost=0.20, ghost_for=_ghost_for)

def _e(name):
    p = next(x for x in parts if x["name"] == name)
    return exploded_pos(p["pos"], p.get("explode"))


def _off(look, offset):
    return [round(look[i] + offset[i], 2) for i in range(3)], [round(v, 2) for v in look]


cell7_e = _e("cell7")
pcm_e = _e("pcm")
tray_e = _e("tray")
# midpoint of the cell rack
cell_mid = [
    sum(_e(f"cell{i}")[k] for i in range(18)) / 18
    for k in range(3)
]

# Closer than the old y=-60 orbit so the standing pack fills ~55-70% frame height.
_hook_pos, _hook_look = [6.2, -46.5, 6.4], [0.0, 0.15, 1.05]
_cams = [
    (_hook_pos, _hook_look),
    ([11.4, -45.0, 5.2], [0.1, 0.15, 1.0]),
    ([-9.2, -47.2, 8.6], [0.0, 0.10, 1.15]),
    ([8.4, -50.0, 7.2], [0.15, -0.4, 0.6]),
    _off(cell_mid, [6.5, -28.0, 4.0]),
    _off(tray_e, [-5.5, -26.5, 6.5]),
    _off(cell7_e, [3.8, -14.5, 2.2]),
    _off(cell7_e, [5.2, -13.2, 6.4]),
    _off(cell_mid, [7.2, -24.0, 3.0]),
    _off(pcm_e, [4.6, -16.5, 5.4]),
    ([7.0, -52.0, 7.8], [0.05, 0.10, 1.2]),
    ([5.8, -48.0, 6.0], [0.0, 0.05, 0.8]),
    (_hook_pos, _hook_look),
]
cam = {"keys": hold_keys([(W[i][0], W[i][1], _cams[i][0], _cams[i][1]) for i in range(13)]),
       "ease": "sine"}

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
    "hero_dolly": 1.04,
    "hemi": 0.48,
    "lights": [
        [[8, -10, 16], 2.20, [1.0, 0.97, 0.92]],
        [[-8, -4, 6], 0.88, [0.72, 0.82, 1.0]],
        [[7, 12, 10], 2.50, [1.0, 0.98, 0.94]],
        [[-6, 10, 8], 1.40, [0.70, 0.80, 1.0]],
    ],
    "contact_shadow": {"pos": [0, 0, -13.6], "size": [12, 10], "opacity": 0.16, "color": list(SHADOW)},
    "timeline": {"overshoot": 1.4, "float": 0, "float_cycles": 2, "pulse": 0.03,
                 "shake": 0, "ghost": True, "ghost_scale": 0.35, "ghost_alpha0": 0.48,
                 "alive_skip_cell_emit": True},
    "intro": {"start": 0.2359, "end": 0.2640, "stagger": 0.28, "keep_start": True},
    "root": {"rot_deg": [4, 0, -12]},
    "parts": parts,
    "actions": actions,
    "camera": cam,
    "focus_parts": focus_part_keys((a, b, f) for (a, b), f in zip(W, FOCUS)),
    "stage": {"bloom": False},
    "parts_index": {
        "housing": "satin charcoal rounded case (ghost) with rim-light catch",
        "handle_top": "carry-handle loop (no brand cutout graphic)",
        "latch": "sliding latch under the handle — hook click",
        "led0": "four status LEDs in a blank window",
        "tray": "inner plastic cell rack",
        "cell0": "18650-class cylinder + steel cap (illustrative rack of 18)",
        "strip0": "nickel bus strips across each layer",
        "pcm": "long green FR4 BMS/PCM strip with MOSFET row, balance IC, shunt, B-/P-/C- pads, and balance wires",
        "contact0": "gold discharge pads at the bottom",
        "rail": "plain rear mounting rail, no brand key",
    },
}

out = Path(__file__).resolve().parents[1] / "shotlib/objects/ebike_battery.json"
out.write_text(json.dumps(obj, indent=2))
print("wrote", out, "parts", len(parts))
