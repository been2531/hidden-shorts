"""Mechanism template: exam-hall hidden-uplink detection (news-level abstract chain).

The 2D is a schematic, not a product and not a how-to. The handheld RF detector
is traced from the opening photo; three abstract nodes (camera → cloud AI →
answer screen) sit in the hall. See _exam_device for measure/build.
"""
from __future__ import annotations

from pathlib import Path

from hs_pipeline.templates._exam_device import (
    ICON, SHAPE_MIN, build as _build, measure as _measure, shape_class,
)

HERE = Path(__file__).resolve().parent
CANON = HERE / "exam_ai_uplink.canon.json"   # canonical source (tools/exam_canon.py); never the traced output
HAND_OUTLINE = False

OPENING_PROMPT = (
    "Photorealistic 9:16 portrait still of a quiet exam hall seen from an aisle, "
    "slightly elevated, strictly no readable text and no logos. In the foreground, "
    "a handheld radio-frequency detector / spectrum unit is held at chest height; "
    "its small display shows a sudden sharp signal spike and a warning LED just lit. "
    "Behind it, rows of desks and exam papers; seated figures only from the back or "
    "softly out of focus — no recognizable faces, no identifiable person. Neutral "
    "daylight from high windows, tense stillness, sharp focus on the detector display. "
    "The detector sits near the horizontal centre, about 40-45% down the frame, "
    "occupying 0.35-0.55 of the frame width. Bottom 15% of the frame is plain floor "
    "with no object and no text."
)
POSE_SPEC = {
    "view": "aisle view, slightly elevated, detector in the foreground, desks receding",
    "object_frac_w": [0.35, 0.55],
    "object_centre": [0.5, 0.42],
    "must_show": ["handheld RF detector display with a spike", "desks and papers", "aisle"],
    "occluders_ok": ["a hand holding the detector", "out-of-focus seated figures from behind"],
    "forbid": ["readable text", "logos", "recognizable faces", "named persons", "device brand marks",
               "close-up of a hidden camera or of wiring"],
    "min_px": [720, 1280],
}

REQUIRED_HINTS = ()
SILHOUETTE = ("detector",)
EDGE_FIT_PARTS = ("detector",)
EDGE_FIT_KEY = ("detector",)
KEY = ("device_tl", "device_tr", "device_br", "device_bl", "device_top")
REF = ("screen_c", "device_c")
HOLDOUT = ("device_top",)


def measure(obj, mate, skin, hints=None):
    return _measure(obj, mate, skin, hints)


def build(feats, crop, root, hints, obj=None, skin=None, full=None):
    return _build(feats, crop, root, hints, obj=obj, skin=skin, full=full,
                  canon_path=CANON, housing_id="detector")
