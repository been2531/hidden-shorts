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
