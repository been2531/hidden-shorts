# TEST_REPORT

| Date (KST) | Test | Command | Result |
|---|---|---|---|
| 11-03 11:54 | ffmpeg 3 s smoke (1080x1920/30, ASS, KR+Latin drawtext) | see ENVIRONMENT_AUDIT §5 | PASS (ffprobe ok; −17.3 LUFS noted) |
| 11-03 15:12 | Unit tests (4) | `python3 tests/test_units.py` | 4/4 PASS |
| 11-03 15:11 | E2E smoke storyboard (2 scenes, 9.7 s) | `nice -n 19 python3 -m amp.run storyboards/smoke_hidden_systems_baggage.json --min 5 --max 20` | QA 12/12 PASS; −14.4 LUFS, −1.2 dBTP; 9.4 s wall |
| 11-03 15:10 | same, earlier iteration | same | FAIL: captions empty (ASR 0 words, intermittent) → guard added |
| 11-03 15:09 | same, earlier iteration | same | FAIL: −16.3 LUFS; caption/diagram overlap → fixed |
