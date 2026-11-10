"""Fixed Hidden Systems direction, taken from the undersea-cable grammar.

Every assembly/direction episode plays the same story regardless of product:

  assembled hook -> shell fades to 0 -> isolate focus parts ->
  reassembly -> loop that matches the hook.

The camera does one constant-speed slow push-in per shot. A new angle
arrives only by a hard cut. Front is home; at most one contiguous
justified excursion, then front until the end.

Episodes supply the product, its parts and the captions. They do not
author a camera path or a one-off story structure.
"""
from __future__ import annotations

GRAMMAR = {
    "hook": "assembled, opaque, home/front",
    "disassembly": "shell fades to 0 after the hook window (beat 0 u1); no stacked translucent ghosts",
    "focus": "isolate named focus parts by hiding or sliding non-focus to 0; one camera per angle block",
    "reassembly": "outro seats parts before the loop",
    "loop": "last shot matches the hook pose and angle",
    "camera": "one constant-speed slow push-in per shot; new angles only by hard cut",
    "excursion": "at most one contiguous justified non-front block, then front until the end",
}

TEMPLATE = "direction"


def apply_direction(params: dict) -> dict:
    """Fill house direction defaults so an object only needs parts + product."""
    p = params
    p.setdefault("auto_frame", True)
    p.setdefault("camera_rules", True)
    tl = dict(p.get("timeline") or {})
    tl.setdefault("shake", 0)
    tl.setdefault("float", 0)
    tl.setdefault("ghost", True)
    p["timeline"] = tl
    if not p.get("outro") and p.get("intro"):
        intro = p["intro"]
        start = float(intro.get("start") or 0)
        # Mirror a short reassembly window near the end.
        p["outro"] = {
            "start": max(0.82, 1.0 - max(0.08, (intro.get("end") or start + 0.04) - start)),
            "end": 0.96,
            "stagger": intro.get("stagger", 0.3),
        }
    return p


def check_direction(camera_plan) -> dict:
    """Reuse the house camera-path rules as the direction check."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from tools.frame_check import camera_path_check
    return camera_path_check(camera_plan)


def describe() -> dict:
    return {"template": TEMPLATE, "grammar": GRAMMAR}
