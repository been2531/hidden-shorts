"""Hidden Systems story engine (spec 2026-11-17): one story.json per episode.

Module 1  explainer.asset_normalizer  licensed glTF/GLB -> normalized part index
Module 2  explainer.camera            auto framing, explode/cutaway, Snap-Burst + Creep
Modules 3/4 live in the channel-agnostic package ``overlay_qc`` (labels/audio/QC).
``tools/story_episode.py`` renders a story; ``tools/finish_episode.py`` routes
story specs through the same self-fix rule loop.
"""
