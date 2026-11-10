# Fast inner loop (stills before video)

Use this order on every new or revised episode so a full 1080×1920 render
is the last step, not the feedback loop. See
`research/pipeline_optimization_2026-11-10.md` for the timing evidence.

1. **Precheck (no 3D).**  
   `nice -n 19 python3 tools/precheck.py storyboards/<id>.json`  
   TTS (cached when possible), duration, beat lengths, authored-caption lint,
   overflow and Shorts safe-zone. Matches Routinizer thresholds in `amp/qa.py`
   (`duration_range`, `beat_range` ±0.05 s, `onset_max`, `captions_no_overflow`,
   `captions_in_safe_zone`). Should finish in well under a minute.

2. **Stills contact sheet + likeness.**  
   `nice -n 19 python3 tools/contact_sheet.py storyboards/<id>.json`  
   `nice -n 19 python3 tools/likeness_check.py storyboards/<id>.json`  
   Four to eight key frames (hook, explode, middles, loop) into
   `out/<id>/contact_sheet.jpg`, then a silhouette overlay of the hook still
   against `likeness.references` (`out/<id>/likeness/overlay.jpg`, IoU score).
   Fix the model or hook angle here. Do not start a video yet.

3. **Full render only when the Hidden render watcher is idle.**  
   Read `/home/box/routinizer/state/hidden_render.heartbeat.json`.  
   Idle means `result` is not `rendering` (typical idle values:
   `nothing_to_render`, `yielded`, `rendered`).  
   If it is `rendering`, wait — a preview or `amp.make_episode` on this box
   makes Routinizer yield and blocks the private upload. When idle, either
   let the watcher pick up a READY board or run
   `nice -n 19 python3 -m amp.make_episode storyboards/<id>.json`.

Do not treat `tools/preview_episode.py` as the inner loop; a half-res video
still costs several minutes and fights uploads.

## Next steps (not in this change)

Material upgrades from the 2026-11-10 research, to implement later:

- Darker, glossier metals so steel sits below cream `#F4EFE4`
- Default small bevels on cylinders, lathes, extrudes and gears
- Hero glass as `MeshPhysicalMaterial` (transmission / IOR) on a few meshes only
