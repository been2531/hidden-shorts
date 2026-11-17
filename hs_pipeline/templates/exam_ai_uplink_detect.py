"""Mechanism template: exam-hall hidden-uplink detection (news-level abstract chain).

The 2D is a schematic, not a product and not a how-to. Three abstract nodes
(camera → cloud AI → answer screen) plus an RF detector that lights when the
uplink bursts. Housing / registration against the opening photo is filled in
by trace_2d after the photo exists; this file only supplies the opening prompt
and pose spec for real_opening.
"""
from __future__ import annotations

# what real_opening asks for when the episode has no photo yet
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
