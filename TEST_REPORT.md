# TEST_REPORT

| Date (KST) | Test | Command | Result |
|---|---|---|---|
| 11-03 11:54 | ffmpeg 3 s smoke (1080x1920/30, ASS, KR+Latin drawtext) | see ENVIRONMENT_AUDIT §5 | PASS (ffprobe ok; −17.3 LUFS noted) |
| 11-03 15:12 | Unit tests (4) | `python3 tests/test_units.py` | 4/4 PASS |
| 11-03 15:11 | E2E smoke storyboard (2 scenes, 9.7 s) | `nice -n 19 python3 -m amp.run storyboards/smoke_hidden_systems_baggage.json --min 5 --max 20` | QA 12/12 PASS; −14.4 LUFS, −1.2 dBTP; 9.4 s wall |
| 11-03 15:10 | same, earlier iteration | same | FAIL: captions empty (ASR 0 words, intermittent) → guard added |
| 11-03 15:09 | same, earlier iteration | same | FAIL: −16.3 LUFS; caption/diagram overlap → fixed |
| 11-03 15:15 | Unit tests (10): + ASR fallback spread, count-up, new scene validation, new scenes render + never touch caption band, number/abbrev token merge, fade only on chunk start | `python3 tests/test_units.py` | 10/10 PASS; sheet `out/unit/scene_types.jpg` |
| 11-03 15:17 | **hs_001 undersea cables** v1 (7 scenes, 174 words) | `nice -n 19 python3 -m amp.run storyboards/hs_001_undersea_cables.json` | QA FAIL: 64.6 s (> 60 s brief), true peak −0.1 dBTP after AAC, 2 caption chunks overflow (933/927 px) |
| 11-03 15:18 | hs_001 v2 (153 words, speed 1.1, limiter −3 dBFS, width-aware chunking) | same `--min 45 --max 60` | QA 12/12 PASS (54.8 s) — frames showed: per-word caption fade flicker, "0 .37 %" split tokens, empty timeline for ~3 s |
| 11-03 15:21 | **hs_001 v3 (current pilot)** | `nice -n 19 python3 -m amp.run storyboards/hs_001_undersea_cables.json --min 45 --max 60` | **QA 12/12 PASS**: 1080x1920, 30 fps, h264/yuv420p + AAC 48 k, 54.67 s, 7.3 MB, −14.6 LUFS, −2.1 dBTP, no black, no silence > 1.5 s, 142 caption events, 0 overflow; word timing source = ASR (first try); 30.5 s wall (encode 13.9 s, 2 threads, nice 19). Contact sheet inspected (12 frames). |
| 11-03 15:23 | Blender engine probe (bpy 5.2.3, headless) | `blender` probe script | EEVEE OK but ~5–20 s/frame (software GL, dithered alpha), Workbench OK, **Cycles CPU OK** → chosen |
| 11-03 15:27–15:35 | Globe shot `blender/shot_globe_cables.py` 540x960, Cycles 10 spp + denoise, 3 threads, nice 19, every 2nd frame (15 fps) | `nice -n 19 .bpyenv/bin/python shot_globe_cables.py -- frames=120 step=2 samples=10` | 60 frames in 466 s (**7.8 s/frame** while other bots ran, load 4–5) |
| 11-03 15:39–15:45 | Cross-section shot `blender/shot_cable_crosssection.py` same settings | `... shot_cable_crosssection.py -- frames=150 step=2 samples=10` | 75 frames in 366 s (**4.9 s/frame**) |
| 11-03 15:46 | Unit tests (11): + footage frame-advance/blend/hold, still Ken Burns, bottom scrim | `python3 tests/test_units.py` | 11/11 PASS |
| 11-03 15:47 | **Visual style test clip** (globe 3D → AI still Ken Burns → exploded cable 3D, captions + 1 key term) | `nice -n 19 python3 -m amp.run storyboards/style_test_hs_visual.json --out out/style_test/clip --min 10 --max 16` | QA 12/12 PASS: 15.76 s, 1080x1920 30 fps, −14.7 LUFS, −2.3 dBTP, 48 caption events, 0 overflow. Frames inspected: key box first overflowed width → auto-fit + 3 s hold fixed. Known: 3D is 540x960 upscaled (soft), AI still 720x1280 upscaled (soft), fibres overexposed, empty upper half in cross-section framing |

## 2026-11-03 17:08 KST — hs_001_v2 preview
- `python3 -m amp.run storyboards/hs_001_v2.json --min 25 --max 40` → PASS 15/15 (incl. new vo_onset_le_0.3s, beats_1.5-4.0s, loop_first_last_match). 31.13 s, -14.5 LUFS, -1.7 dBTP, ASR word timing.
- First QA attempt crashed (loop-frame seek past video end → empty frame); fixed by decoding the final 0.3 s and keeping the last frame.
- Frame inspection: contact sheet (12 tiles + last frame) checked; anchorB white-sand bug found in an earlier run → caustics disabled for anchorB, frames 36-70 re-rendered; xsecB re-framed. Unit tests: 13 passed.

## 2026-11-03 17:35 KST — engine look test + hs_001_v2_eevee
- Seabed shot, 540x960, 3 threads: Cycles 4spp 5.06 s/f, EEVEE 8spp 2.27, EEVEE 4spp 1.70, Workbench 0.33 (rejected: no fog/pulses). out/look_test/look_comparison.jpg + clip_*.mp4.
- Full EEVEE render 17:14:17-17:28:47 KST = 870 s. Assembly 57-64 s. QA 16/16. First assembly had captions only for the last 7 s (whisper dropped words) - fixed (coverage patch + QA check); 14 unit tests pass.
