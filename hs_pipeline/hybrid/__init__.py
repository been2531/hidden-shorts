"""Hybrid episodes (story "mode": "hybrid"): free stock footage/stills + the
existing 2D cross-section cutaway + TTS narration with word/phrase-synced
captions.

AUDIO FIRST: the narration is synthesized per caption chunk, the measured
chunk durations set the timeline, and the picture is built to the voice:

  voice.py      narration -> per-chunk wav + measured duration (Supertonic cache)
  timeline.py   chunk timings -> segments (stock / cutaway) + word timings
  stock.py      pinned or searched CC0/PD/CC-BY stock, downloaded + LICENSES.csv
  cutaway.py    a window of an existing 2D story, retimed to the narration
  overlays.py   signal-burst scope trace, source note, caption scrim
  captions.py   high-contrast chunk captions with a word highlight
  compose.py    frame loop (stock Ken Burns / 2D / scan-wipe) -> H.264 + AAC
  qc.py         hybrid gates + contact sheet
  pipeline.py   run_hybrid(story) -> mp4 + log (used by hs_pipeline.modules.hybrid)

Everything is driven by one story.json, so a new hybrid episode is a file,
not a script.
"""
from __future__ import annotations

__all__ = ["run_hybrid"]


def run_hybrid(*a, **kw):
    from .pipeline import run_hybrid as _r
    return _r(*a, **kw)
