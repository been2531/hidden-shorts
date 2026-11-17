"""Mechanism template: how exam-hall countermeasures physically work.

Schematic only: clothing-surface thermal contrast, an RF detector (BLE presence
+ Wi-Fi uplink burst), an entry check, and a human 'AI inspector'. Not a how-to
for concealment or evasion. Opening photo + pose are for real_opening; internals
are placed after the photo exists.
"""
from __future__ import annotations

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
