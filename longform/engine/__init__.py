#!/usr/bin/env python3
"""engine - the shared long-form engine (PolyMatter grammar) for @HiddenSystemsX.

One episode spec (JSON) in, one film out:

    plan     episode spec + measured takes -> timeline (cuts, cues)
    audio    the narration mix that timeline is cut to
    frames   the seven scene templates, drawn from the shared layers
    render   the film through one ffmpeg pipe (CRF 19-20, faststart)
    qc       gates measured on the delivered pixels, not on the intent

The v2 film (`v2_scenes.py`, 43 KB, one episode's numbers hard-coded) stays in
the tree and keeps rendering; nothing here imports it.  The type engine it used
moved to `engine.typography`, and `v2_type.py` is now a thin shim over it.

    python -m engine.episode_builder --spec episodes/libya_vs_philippines.json
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

VERSION = "3.0"
SCENE_TEMPLATES = ("opening_footage", "globe_ranking", "satellite_city",
                   "satellite_metric_card", "globe_dual_chart",
                   "fullbleed_timeseries", "closing_statement")

__all__ = ["ROOT", "VERSION", "SCENE_TEMPLATES"]
