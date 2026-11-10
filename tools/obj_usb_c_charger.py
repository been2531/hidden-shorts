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
# Glossy warm-white squat brick (~49 x 49 x 28 mm, Apple 35W-compact proportions).
# Prongs sit on the large +Z face; USB-C on the thin -Y edge. No logo/text/ribs.
body = [0.84, 0.82, 0.78]
parts.append(part(
    "housing", {"type": "box", "size": [4.9, 4.9, 2.8], "bevel": 0.58},
    body, [0, 0, 0], metal=0.06, rough=0.16,
    explode=[0, -8.8, 0], at=0.88, fly=0.035, side="double", env_k=0.88,
    gloss=True, clearcoat=0.88, clearcoat_rough=0.12,
))

# Folding US prongs (rest pose = unfolded / pointing +Z). Hook action folds them.
for i, x in enumerate([-0.635, 0.635]):
    parts.append(part(
        f"prong{i}", {"type": "box", "size": [0.16, 0.64, 1.88], "bevel": 0.04},
        [0.82, 0.83, 0.85], [x, 1.15, 2.34], metal=0.92, rough=0.14,
        explode=[(-3.6 if i == 0 else 3.6), -4.2, 4.6], at=0.88, fly=0.025, env_k=1.5,
        sub=[
            {"geo": {"type": "box", "size": [0.22, 0.78, 0.28], "bevel": 0.04},
             "pos": [0, 0, -0.82], "color": [0.78, 0.76, 0.72], "rough": 0.48},
        ],
    ))

# Single USB-C receptacle on the front face (no USB-A, no extra ports)
parts.append(part(
    "usbc", {"type": "box", "size": [0.92, 0.18, 0.34], "bevel": 0.04},
    [0.12, 0.12, 0.13], [0, -2.47, 0.0], metal=0.55, rough=0.35,
    explode=[0, -6.4, -2.2], at=0.88, fly=0.022,
    emit=[0.25, 0.85, 1.0], emitStrength=0,
    sub=[
        {"geo": {"type": "box", "size": [0.78, 0.10, 0.22], "bevel": 0.02},
         "pos": [0, -0.06, 0], "color": [0.08, 0.08, 0.09], "rough": 0.55},
    ],
))

# Inner PCB — opaque FR4-style board with soldered components (not a glass plane)
parts.append(part(
    "pcb", {"type": "box", "size": [4.20, 4.20, 0.28], "bevel": 0.05},
    [0.055, 0.145, 0.085], [0, 0.05, 0.05], metal=0.04, rough=0.48,
    explode=[0, 7.6, 0.4], at=0.86, fly=0.03,
    sub=[
        # black IC packages
        {"geo": {"type": "box", "size": [0.95, 0.72, 0.18], "bevel": 0.03},
         "pos": [-1.15, 1.15, 0.22], "color": [0.06, 0.06, 0.07], "rough": 0.45},
        {"geo": {"type": "box", "size": [0.58, 0.50, 0.14], "bevel": 0.02},
         "pos": [1.35, 1.20, 0.20], "color": [0.06, 0.06, 0.07], "rough": 0.45},
        {"geo": {"type": "box", "size": [0.42, 0.32, 0.10], "bevel": 0.02},
         "pos": [1.15, -1.25, 0.18], "color": [0.07, 0.07, 0.08], "rough": 0.42},
        # chip passives / pads
        {"geo": {"type": "box", "size": [0.28, 0.14, 0.08], "bevel": 0.01},
         "pos": [-1.55, -1.35, 0.17], "color": [0.18, 0.14, 0.08], "rough": 0.4},
        {"geo": {"type": "box", "size": [0.28, 0.14, 0.08], "bevel": 0.01},
         "pos": [-1.15, -1.35, 0.17], "color": [0.18, 0.14, 0.08], "rough": 0.4},
        {"geo": {"type": "box", "size": [0.22, 0.12, 0.06], "bevel": 0.01},
         "pos": [0.55, 1.55, 0.16], "color": [0.78, 0.70, 0.28], "metal": 0.7, "rough": 0.3},
        {"geo": {"type": "box", "size": [0.22, 0.12, 0.06], "bevel": 0.01},
         "pos": [0.85, 1.55, 0.16], "color": [0.78, 0.70, 0.28], "metal": 0.7, "rough": 0.3},
        # copper-ish traces as low raised bars
        {"geo": {"type": "box", "size": [1.85, 0.07, 0.03], "bevel": 0.01},
         "pos": [0.2, 0.85, 0.15], "color": [0.55, 0.38, 0.16], "metal": 0.55, "rough": 0.35},
        {"geo": {"type": "box", "size": [0.07, 1.45, 0.03], "bevel": 0.01},
         "pos": [-0.55, 0.15, 0.15], "color": [0.55, 0.38, 0.16], "metal": 0.55, "rough": 0.35},
        {"geo": {"type": "box", "size": [1.25, 0.07, 0.03], "bevel": 0.01},
         "pos": [0.85, -0.55, 0.15], "color": [0.55, 0.38, 0.16], "metal": 0.55, "rough": 0.35},
    ],
))

# Glass fuse
parts.append(part(
    "fuse", {"type": "cyl", "r": 0.22, "h": 1.15, "seg": 16},
    [0.82, 0.84, 0.86], [-1.50, 1.35, 0.20], metal=0.15, rough=0.18,
    rot=[0, 90, 0], explode=[-6.2, 3.4, 3.6], at=0.865, fly=0.022,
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
    explode=[6.4, 4.2, 2.8], at=0.868, fly=0.024, env_k=1.05,
    sub=[
        {"geo": {"type": "cyl", "r": 0.48, "h": 0.08, "seg": 22},
         "pos": [0, 0, 0.56], "color": [0.82, 0.82, 0.84], "metal": 0.55, "rough": 0.35},
    ],
))

# GaN switch package (small black rectangle) — placement illustrative
parts.append(part(
    "gan", {"type": "box", "size": [0.85, 0.85, 0.38], "bevel": 0.06},
    [0.07, 0.07, 0.08], [-1.20, -0.90, 0.35], metal=0.12, rough=0.48,
    explode=[-5.5, 5.2, -0.6], at=0.870, fly=0.022,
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
    explode=[0.4, 6.8, -3.4], at=0.872, fly=0.026,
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
    explode=[5.8, 3.6, -3.8], at=0.874, fly=0.022,
))

# USB PD controller IC
parts.append(part(
    "pd_ic", {"type": "box", "size": [0.65, 0.65, 0.10], "bevel": 0.03},
    [0.06, 0.06, 0.07], [-1.40, 0.20, 0.55], metal=0.15, rough=0.42,
    explode=[-5.2, 2.8, -4.0], at=0.876, fly=0.02,
    emit=[0.30, 0.75, 0.95], emitStrength=0,
))

# Per-caption staging. Windows match storyboard params.window (master T=39).
# 0 hook assembled + prong unfold; 3 fold/unfold demo; 7 GaN heat; 8 transformer pulse;
# 9 watts sync-pulse; 10 USB-C PD handshake (port <-> chip).
W = [
    (0.00000, 0.08205),  # USB-C is required
    (0.08205, 0.16923),  # Phones since twenty-four
    (0.16923, 0.24359),  # Laptops since April
    (0.24359, 0.31282),  # One common charger
    (0.31282, 0.38462),  # Sold separately now
    (0.38462, 0.45385),  # Labels on the box
    (0.45385, 0.53077),  # A small wall brick
    (0.53077, 0.62051),  # A compact switch
    (0.62051, 0.69231),  # Not the speed itself
    (0.69231, 0.78205),  # Watts set the speed
    (0.78205, 0.85385),  # The port talks back
    (0.85385, 1.00000),  # so now you know why
]
EXTERIOR = {"housing", "prong0", "prong1", "usbc"}
INTERNALS = {"pcb", "fuse", "cap", "gan", "transformer", "rectifier", "pd_ic"}
FEAT = [
    None,
    None,
    {"usbc"},
    EXTERIOR,
    {"housing", "prong0", "prong1"},
    {"housing", "prong0", "prong1"},
    INTERNALS,
    {"gan"},
    {"transformer"},
    {"pd_ic", "usbc"},
    {"usbc", "pd_ic"},
    None,
]

prong_move = [
    [0.00, [0, -0.55, -0.95], [90, 0, 0]],
    [0.018, [0, 0, 0], [0, 0, 0]],
    [0.244, [0, 0, 0], [0, 0, 0]],
    [0.262, [0, -0.55, -0.95], [90, 0, 0]],
    [0.278, [0, -0.55, -0.95], [90, 0, 0]],
    [0.300, [0, 0, 0], [0, 0, 0]],
    [1.00, [0, 0, 0], [0, 0, 0]],
]
gan_heat = [[0, 0], [0.528, 0], [0.548, 0.95], [0.610, 0.95], [0.628, 0], [1, 0]]
xf_scale = [
    [0.00, [1, 1, 1]],
    [0.620, [1, 1, 1]],
    [0.642, [1.14, 1.14, 1.14]],
    [0.662, [1, 1, 1]],
    [0.682, [1.14, 1.14, 1.14]],
    [0.692, [1, 1, 1]],
    [1.00, [1, 1, 1]],
]


def _sync_pulses(u0, u1, n=4, lo=0.12, hi=0.95):
    ks = []
    step = (u1 - u0) / n
    for i in range(n):
        a = u0 + i * step
        ks += [[round(a, 4), lo], [round(a + step * 0.45, 4), hi], [round(a + step * 0.92, 4), lo]]
    return ks


def _alt_pulses(u0, u1, n=5, phase=0, lo=0.08, hi=0.95):
    ks = []
    step = (u1 - u0) / n
    for i in range(n):
        a = u0 + i * step
        on_first = ((i + phase) % 2 == 0)
        ks += [
            [round(a, 4), hi if on_first else lo],
            [round(a + step * 0.92, 4), hi if on_first else lo],
        ]
    return ks


usbc_emit = (
    [[0, 0], [0.688, 0]]
    + _sync_pulses(0.69231, 0.780, n=4)
    + [[0.7815, 0.15]]
    + _alt_pulses(0.78205, 0.852, n=5, phase=0)
    + [[0.854, 0], [1, 0]]
)
pd_emit = (
    [[0, 0], [0.688, 0]]
    + _sync_pulses(0.69231, 0.780, n=4)
    + [[0.7815, 0.15]]
    + _alt_pulses(0.78205, 0.852, n=5, phase=1)
    + [[0.854, 0], [1, 0]]
)
pd_scale = [
    [0.00, [1, 1, 1]],
    [0.692, [1, 1, 1]],
    [0.708, [1.22, 1.22, 1.22]],
    [0.724, [1, 1, 1]],
    [0.740, [1.22, 1.22, 1.22]],
    [0.756, [1, 1, 1]],
    [0.772, [1.22, 1.22, 1.22]],
    [0.782, [1, 1, 1]],
    [1.00, [1, 1, 1]],
]

actions = [
    {"parts": ["prong0", "prong1"], "move": prong_move, "ease": "sine"},
    {"parts": ["gan"], "emit": gan_heat},
    {"parts": ["transformer"], "scale": xf_scale, "ease": "sine"},
    {"parts": ["usbc"], "emit": usbc_emit},
    {"parts": ["pd_ic"], "emit": pd_emit},
    {"parts": ["pd_ic"], "scale": pd_scale, "ease": "sine"},
]
actions += isolate_actions([p["name"] for p in parts],
                           [(a, b, f) for (a, b), f in zip(W, FEAT)],
                           ghost=0.20)

def _e(name):
    p = next(x for x in parts if x["name"] == name)
    return exploded_pos(p["pos"], p.get("explode"))


def _off(look, offset):
    return [round(look[i] + offset[i], 2) for i in range(3)], [round(v, 2) for v in look]


housing_e = _e("housing")
usbc_e = _e("usbc")
gan_e = _e("gan")
xf_e = _e("transformer")
pd_e = _e("pd_ic")
pcb_e = _e("pcb")
p0, p1 = _e("prong0"), _e("prong1")
prongs_mid = [(p0[i] + p1[i]) / 2 for i in range(3)]
hand_mid = [(usbc_e[i] + pd_e[i]) / 2 for i in range(3)]

_hook_pos, _hook_look = [6.4, -16.8, 8.2], [0.0, 0.0, 0.35]
_cams = [
    (_hook_pos, _hook_look),
    ([9.6, -18.8, 7.0], [0.15, -1.4, 0.25]),
    _off(usbc_e, [2.4, -11.5, 2.6]),
    # pull back and look slightly below the prongs so the brick sits higher
    (_off(prongs_mid, [5.2, -16.5, 4.2])[0],
     [round(prongs_mid[0], 2), round(prongs_mid[1], 2), round(prongs_mid[2] - 1.6, 2)]),
    _off(housing_e, [14.8, -14.5, 3.6]),
    _off(housing_e, [2.2, -14.8, 13.5]),
    _off(pcb_e, [9.2, -15.4, 7.2]),
    # approach GaN from +Y (housing explodes toward -Y and was occluding)
    _off(gan_e, [6.8, 6.2, 4.4]),
    # transformer: pull back so the bobbin does not fill the frame
    _off(xf_e, [-6.8, 7.2, 5.6]),
    # watts / PD IC from the +Y side, not through the shell
    _off(pd_e, [7.4, 6.4, 5.2]),
    _off(hand_mid, [-5.4, -13.2, 3.2]),
    (_hook_pos, _hook_look),
]
cam = {"keys": hold_keys([(W[i][0], W[i][1], _cams[i][0], _cams[i][1]) for i in range(12)]),
       "ease": "sine"}

obj = {
    "_doc": "generic fold-prong USB-C PD charger, no brand/logo/text; tools/obj_usb_c_charger.py; 1 unit = 10 mm",
    "master_seconds": T,
    "bg": list(CREAM),
    "env": 0.58,
    "lens": 40,
    "near": 0.15,
    "view_offset": 0.18,
    "hero_look_down": 0.04,
    "hero_tilt": 10,
    "hero_yaw": 6,
    "hero_dolly": 1.16,
    "hemi": 0.26,
    "lights": [
        [[7, -9, 8], 1.72, [0.78, 0.86, 1.0]],
        [[-7, -4, 3], 0.48, [0.52, 0.60, 0.82]],
        [[4, 10, 5], 1.15, [0.92, 0.90, 0.86]],
        [[-8, 6, 2], 1.55, [0.40, 0.50, 0.70]],
    ],
    "contact_shadow": {
        "pos": [0, 0, -1.55], "size": [9, 9], "opacity": 0.28,
        "color": [0.22, 0.20, 0.18], "keep_color": True,
    },
    "timeline": {"overshoot": 1.4, "float": 0, "float_cycles": 2, "pulse": 0.03,
                 "shake": 0, "ghost": True, "ghost_scale": 0.35, "ghost_alpha0": 0.48},
    "intro": {"start": 1.2 / T, "end": 2.15 / T, "stagger": 0.28},
    "root": {"rot_deg": [8, 0, -18]},
    "parts": parts,
    "actions": actions,
    "camera": cam,
    "focus_parts": focus_part_keys((a, b, f) for (a, b), f in zip(W, FEAT)),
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
