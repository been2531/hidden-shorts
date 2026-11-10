"""Generic intelligent-eyewear pair (own geometry, NO brand marks or logos).
1 unit = 10 mm. Rectangular dark frames with slightly thicker temples so a
camera, speakers, battery and a small board can live inside — layout is
illustrative. Shape loosely referenced from Samsung Newsroom product photos
(I/O 2026 and Unpacked London 2026) without copying either brand's silhouette
or wordmarks.
Run: python3 tools/obj_ai_glasses.py
"""
import json
from pathlib import Path

T = 39.0
CREAM = [0.957, 0.937, 0.894]
SHADOW = [196 / 255, 187 / 255, 174 / 255]
ACETATE = [0.07, 0.075, 0.08]
GLASS = [0.62, 0.68, 0.72]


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

# Hollow rounded-rect rims (four bars) so the lenses are openings, not slabs.
# Parent bar + three subs travel together; name matches SHELL_RE.
for side, x, ex in (("L", -3.25, -7.5), ("R", 3.25, 7.5)):
    ow, oh, bt, dp = 5.70, 4.35, 0.56, 0.52
    top_z = 0.05 + (oh - bt) / 2
    parts.append(part(
        f"rim_shell_{side}", {"type": "box", "size": [ow, dp, bt], "bevel": 0.20},
        ACETATE, [x, 0.0, top_z], metal=0.08, rough=0.42,
        explode=[ex, -6.5, 0.4], at=0.80, fly=0.032, side="double", env_k=1.05, ghost=True,
        sub=[
            {"geo": {"type": "box", "size": [ow, dp, bt], "bevel": 0.20},
             "pos": [0, 0, - (oh - bt)], "color": ACETATE, "metal": 0.08, "rough": 0.42},
            {"geo": {"type": "box", "size": [bt, dp, oh - 2 * bt + 0.08], "bevel": 0.16},
             "pos": [-(ow - bt) / 2, 0, -(oh - bt) / 2], "color": ACETATE, "metal": 0.08, "rough": 0.42},
            {"geo": {"type": "box", "size": [bt, dp, oh - 2 * bt + 0.08], "bevel": 0.16},
             "pos": [(ow - bt) / 2, 0, -(oh - bt) / 2], "color": ACETATE, "metal": 0.08, "rough": 0.42},
        ],
    ))
    parts.append(part(
        f"lens_{side}", {"type": "box", "size": [ow - 2 * bt + 0.16, 0.10, oh - 2 * bt + 0.16], "bevel": 0.22},
        [0.48, 0.54, 0.58], [x, -0.08, 0.05], metal=0.40, rough=0.14, alpha=0.28,
        explode=[ex * 0.75, -8.5, 1.2],
        at=0.885, fly=0.025, side="double", env_k=0.85,
    ))

parts.append(part(
    "bridge_shell", {"type": "box", "size": [1.40, 0.38, 0.62], "bevel": 0.16},
    ACETATE, [0.0, 0.02, 0.55], metal=0.08, rough=0.42,
    explode=[0.0, -5.5, 2.8], at=0.81, fly=0.03, ghost=True,
))
for side, x in (("L", -0.85), ("R", 0.85)):
    parts.append(part(
        f"nosepad_{side}", {"type": "box", "size": [0.55, 0.28, 0.70], "bevel": 0.12},
        [0.82, 0.82, 0.80], [x, 0.18, -1.35], metal=0.05, rough=0.55,
        explode=[x * 2.2, 2.4, -2.8], at=0.86, fly=0.025,
    ))

# Temples extend +Y (away from the -Y camera). Slightly thicker so internals fit.
for side, x in (("L", -5.80), ("R", 5.80)):
    parts.append(part(
        f"temple_shell_{side}", {"type": "box", "size": [0.92, 9.6, 0.82], "bevel": 0.28},
        ACETATE, [x, 5.25, 0.95], metal=0.08, rough=0.42,
        explode=[(-9.5 if side == "L" else 9.5), 4.5, 0.6],
        at=0.82, fly=0.03, side="double", env_k=1.05, ghost=True,
        sub=[
            # thicker ear piece so the arm reads as a smart-glasses temple
            {"geo": {"type": "box", "size": [0.98, 3.4, 0.92], "bevel": 0.32},
             "pos": [0, 4.3, 0], "color": ACETATE, "metal": 0.08, "rough": 0.42},
        ],
    ))
    parts.append(part(
        f"hinge_{side}", {"type": "box", "size": [0.58, 0.55, 0.58], "bevel": 0.16},
        [0.12, 0.12, 0.13], [x, 0.42, 0.85], metal=0.55, rough=0.32,
        explode=[(-6.5 if side == "L" else 6.5), -1.5, 2.2],
        at=0.84, fly=0.028, env_k=1.1,
    ))

# Built-in camera (Samsung Unpacked: a built-in camera). Placement estimated
# at the right front corner, a common smart-glasses location.
parts.append(part(
    "camera", {"type": "box", "size": [0.48, 0.42, 0.48], "bevel": 0.12},
    [0.10, 0.10, 0.11], [6.35, 0.05, 0.15], metal=0.35, rough=0.28,
    explode=[3.8, -7.2, 3.4], at=0.85, fly=0.03, env_k=1.1,
    emit=[0.95, 0.95, 1.0], emitStrength=0,
    sub=[
        {"geo": {"type": "cyl", "r": 0.14, "h": 0.10},
         "pos": [0.0, -0.18, 0.0], "rot": [90, 0, 0],
         "color": [0.05, 0.08, 0.12], "metal": 0.55, "rough": 0.15,
         "emit": [0.4, 0.55, 0.9], "emitStrength": 0.15},
    ],
))

# Over-ear speakers (Google: private over-ear speakers). Grille of dots.
for side, x, sx in (("L", -5.80, -1), ("R", 5.80, 1)):
    holes = []
    for i, dy in enumerate((-0.45, 0.0, 0.45)):
        holes.append({
            "geo": {"type": "cyl", "r": 0.08, "h": 0.10},
            "pos": [sx * 0.28, dy, 0.0], "rot": [0, 0, 90],
            "color": [0.18, 0.18, 0.19], "rough": 0.55,
        })
    parts.append(part(
        f"speaker_{side}", {"type": "box", "size": [0.28, 1.35, 0.32], "bevel": 0.08},
        [0.14, 0.14, 0.15], [x + sx * 0.05, 8.7, 0.95], metal=0.15, rough=0.50,
        explode=[sx * 5.5, 7.2, 3.6], at=0.855, fly=0.028,
        sub=holes,
    ))

# Illustrative battery in the right temple (hours come from Samsung; placement estimated).
parts.append(part(
    "battery", {"type": "box", "size": [0.32, 3.60, 0.38], "bevel": 0.10},
    [0.78, 0.79, 0.62], [5.80, 6.4, 0.85], metal=0.35, rough=0.40,
    explode=[8.8, 2.2, -3.4], at=0.86, fly=0.028, env_k=1.05,
    sub=[
        {"geo": {"type": "box", "size": [0.34, 0.22, 0.40], "bevel": 0.04},
         "pos": [0, 1.85, 0], "color": [0.18, 0.18, 0.19], "metal": 0.4, "rough": 0.4},
    ],
))

# Illustrative compute board in the left temple (Samsung: Snapdragon AR1 Gen1).
parts.append(part(
    "soc", {"type": "box", "size": [0.30, 1.85, 0.42], "bevel": 0.04},
    [0.10, 0.32, 0.16], [-5.80, 5.5, 0.85], metal=0.12, rough=0.55,
    explode=[-8.5, 1.6, -3.2], at=0.87, fly=0.028,
    sub=[
        {"geo": {"type": "box", "size": [0.22, 0.55, 0.28], "bevel": 0.03},
         "pos": [0.08, 0.15, 0.0], "color": [0.12, 0.12, 0.13], "metal": 0.45, "rough": 0.35},
        {"geo": {"type": "box", "size": [0.10, 0.18, 0.14], "bevel": 0.02},
         "pos": [0.12, -0.55, 0.08], "color": [0.75, 0.62, 0.22], "metal": 0.85, "rough": 0.28},
    ],
))

# Tiny mic under the left rim (placement estimated).
parts.append(part(
    "mic", {"type": "cyl", "r": 0.10, "h": 0.16},
    [0.15, 0.15, 0.16], [-4.6, -0.22, -1.85], metal=0.4, rough=0.35, rot=[90, 0, 0],
    explode=[-4.2, -4.8, -3.5], at=0.875, fly=0.025,
))

# Touch zone on the right temple — pulses when "tapped" in the hook.
parts.append(part(
    "touch", {"type": "box", "size": [0.18, 1.6, 0.42], "bevel": 0.08},
    [0.16, 0.16, 0.17], [6.05, 3.6, 0.85], metal=0.12, rough=0.38,
    explode=[7.2, -0.8, 2.8], at=0.848, fly=0.025,
    emit=[0.55, 0.72, 1.0], emitStrength=0,
))

# Hook: tap pulse, then a brief camera wink.
tap = [[0.00, 0.0], [0.012, 0.0], [0.018, 1.4], [0.032, 0.15], [0.10, 0.0], [1.0, 0.0]]
wink = [[0.00, 0.0], [0.010, 0.0], [0.016, 1.1], [0.024, 0.0], [1.0, 0.0]]
actions = [
    {"parts": ["touch"], "emit": tap},
    {"parts": ["camera"], "emit": wink},
]

# Glasses extend +Y; look toward the visual center around y=3.5
cam = {
    "keys": [
        [0.00,  [3.8, -20.5, 4.2], [0.15, 3.2, 0.40]],
        [0.028, [3.8, -20.5, 4.2], [0.15, 3.2, 0.40]],
        [0.055, [4.6, -25.5, 3.8], [0.15, 3.4, 0.45]],
        [0.16,  [5.0, -29.5, 4.0], [0.10, 3.5, 0.50]],
        [0.32,  [4.6, -28.0, 3.6], [0.10, 3.4, 0.45]],
        [0.46,  [7.4, -16.0, 2.6], [6.1, 0.15, 0.20]],
        [0.60,  [-3.2, -20.5, 2.4], [-5.6, 5.5, 0.85]],
        [0.74,  [8.2, -18.5, 1.8], [5.8, 6.4, 0.50]],
        [0.88,  [4.2, -22.0, 4.0], [0.15, 3.3, 0.40]],
        [0.95,  [3.8, -20.5, 4.2], [0.15, 3.2, 0.40]],
        [1.00,  [3.8, -20.5, 4.2], [0.15, 3.2, 0.40]],
    ],
    "ease": "sine",
}

obj = {
    "_doc": "generic intelligent eyewear, no brand/logo/text; tools/obj_ai_glasses.py; 1 unit = 10 mm; camera/speakers official, internal layout illustrative",
    "master_seconds": T,
    "bg": list(CREAM),
    "env": 0.95,
    "lens": 40,
    "near": 0.15,
    "view_offset": 0.18,
    "hero_look_down": 0.08,
    "hero_tilt": 12,
    "hero_yaw": 18,
    "hero_dolly": 1.20,
    "hemi": 0.50,
    "lights": [
        [[6, -8, 9], 2.20, [1.0, 0.97, 0.92]],
        [[-6, -3, 3], 0.90, [0.72, 0.82, 1.0]],
        [[5, 9, 6], 2.50, [1.0, 0.98, 0.94]],
        [[-5, 7, 5], 1.45, [0.70, 0.80, 1.0]],
    ],
    "contact_shadow": {"pos": [0, 4.0, -2.5], "size": [16, 14], "opacity": 0.14, "color": list(SHADOW)},
    "timeline": {"overshoot": 1.4, "float": 0, "float_cycles": 2, "pulse": 0.03,
                 "shake": 0, "ghost": True, "ghost_scale": 0.35, "ghost_alpha0": 0.48},
    "intro": {"start": 1.2 / T, "end": 2.15 / T, "stagger": 0.28},
    "root": {"rot_deg": [8, 0, -16]},
    "parts": parts,
    "actions": actions,
    "camera": cam,
    "stage": {"bloom": False},
    "parts_index": {
        "rim_shell_L": "left front rim (ghost)",
        "rim_shell_R": "right front rim (ghost)",
        "lens_L": "left lens (clear, no brand etch)",
        "bridge_shell": "bridge",
        "temple_shell_L": "left temple / arm (ghost)",
        "temple_shell_R": "right temple / arm (ghost)",
        "camera": "built-in camera (Samsung Unpacked; placement estimated)",
        "speaker_L": "over-ear speaker grille (Google; placement estimated)",
        "battery": "illustrative temple battery",
        "soc": "illustrative compute board (Samsung names Snapdragon AR1 Gen1)",
        "touch": "temple touch zone (Google: tap the side of the frame)",
        "mic": "illustrative microphone",
    },
}

out = Path(__file__).resolve().parents[1] / "shotlib/objects/ai_glasses.json"
out.write_text(json.dumps(obj, indent=2))
print("wrote", out, "parts", len(parts))
