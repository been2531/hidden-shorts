"""Mechanism template: how exam-hall countermeasures physically work.

The handheld thermal camera is traced from the opening photo. Clothing-surface
heat, an RF burst, and an entry check stay schematic. See _exam_device.
"""
from __future__ import annotations

from pathlib import Path

from hs_pipeline.templates._exam_device import (
    ICON, SHAPE_MIN, build as _build, measure as _measure, shape_class,
)

HERE = Path(__file__).resolve().parent
CANON = HERE / "exam_countermeasures.canon.json"   # canonical source (tools/exam_canon.py); never the traced output
HAND_OUTLINE = False

OPENING_PROMPT = (
    "Photorealistic 9:16 portrait still of a quiet exam-hall aisle. In the foreground, "
    "a handheld thermal camera is held up; its screen shows a false-colour infrared "
    "view of a seated examinee seen from behind (no recognizable face), with a small "
    "anomalous warm or cool patch on the outer surface of a jacket shoulder. Neutral "
    "daylight, no readable text, no logos, no brand marks. The thermal camera and its "
    "screen sit near the horizontal centre, about 40-45% down the frame, occupying "
    "0.35-0.55 of the frame width. Bottom 15% of the frame is plain floor. Sharp focus "
    "on the thermal screen. No other electronic gadgets are visible on the person."
)
POSE_SPEC = {
    "view": "aisle view, slightly elevated, handheld thermal camera in the foreground",
    "object_frac_w": [0.35, 0.55],
    "object_centre": [0.5, 0.42],
    "must_show": ["handheld thermal camera screen with a false-colour clothing-surface patch",
                  "seated figure from behind", "aisle / desks"],
    "occluders_ok": ["a hand holding the camera", "out-of-focus desks"],
    "forbid": ["readable text", "logos", "recognizable faces", "named persons", "device brand marks",
               "a clearly identifiable hidden gadget on the body", "cutaway of a concealment method"],
    "min_px": [720, 1280],
}

REQUIRED_HINTS = ()
SILHOUETTE = ("thermal_cam",)
EDGE_FIT_PARTS = ("thermal_cam",)
EDGE_FIT_KEY = ("thermal_cam",)
KEY = ("device_tl", "device_tr", "device_br", "device_bl", "device_top")
REF = ("screen_c", "device_c")
HOLDOUT = ("device_top",)


def measure(obj, mate, skin, hints=None):
    return _measure(obj, mate, skin, hints)


def build(feats, crop, root, hints, obj=None, skin=None, full=None):
    return _build(feats, crop, root, hints, obj=obj, skin=skin, full=full,
                  canon_path=CANON, housing_id="thermal_cam")
