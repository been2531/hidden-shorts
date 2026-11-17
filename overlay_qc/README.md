# overlay_qc — reusable overlay, audio and auto-QC (modules 3 + 4)

Channel-agnostic: nothing here knows about Hidden Systems, products or
YouTube. Inputs are frame size, label tracks, SFX events and plain frames, so
other pipelines (e.g. gymform.3d) can import it unchanged.

| module | what |
|---|---|
| `config.py` | `OverlayConfig` (font, pill, 2-step shadow, 3-layer leader, 0.88 W width clamp, side/top margins, bottom 15 % empty, slots, 3x supersampling) and `QCConfig` (all gate thresholds) |
| `labels.py` | `layout()` picks ONE plate box per label for its whole life (TEXT_LOCK) from the slot list, clear of avoid boxes and reserved boxes; `frame_records()` edge-clamps the leader tip per frame; `render_plate()` / `render_leader()` draw at float coordinates (sub-pixel) |
| `audio.py` | procedural SFX (`click`, `tick`, `clunk`, `latch`, `snap`, `whoosh`, `servo`) + drone bed, two-pass ffmpeg loudnorm to −14 LUFS / −1.5 dBTP; no narration, no licensed or keyed audio |
| `compose.py` | composites overlays onto rendered JPEG frames, collects per-frame stats (background-missing ring, content share, frame delta, loop seam) and pipes RGB + wav to ffmpeg |
| `qc.py` | `plan_gates` (duration, occupancy < 40 % fails, offscreen clipping 0, focus + whole-product bottom-band intrusion, plan zoom jolt, static ≥ 2 s), `label_gates` (1 label/screen, 1–2 words, width clamp, SAFE_MARGIN, bottom band, TEXT_DWELL, PLATE_PAD, label overlap, TEXT_LOCK, leader jump), `frame_gates` (background missing 0 %, product pixels in the bottom band, empty frames, 1-frame jolt, frozen ≥ 2 s, loop seam), `audio_gates`, `encode_gates` |

Every failure is a why string shaped `qc: beat <i> <beat_id> <check> <metric> <op> <threshold>`
so a rule engine (here `tools/episode_fix_rules.py`) can map it to a bounded param fix.
