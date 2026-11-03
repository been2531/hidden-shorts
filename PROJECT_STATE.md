# PROJECT_STATE — Autonomous Media Pipeline (AMP)

_Last updated: 2026-11-03 15:21 KST (Asia/Seoul) · resume from this file in any new session; re-verify before trusting._

## Goal
Autonomous pipeline: discover → research → script → produce → QA → publish → analyse → improve.
Brands: **Hidden Systems** (how real-world infrastructure works, 2/week) and **Failure Autopsy** (why systems failed, 1/week).
Output spec: 9:16, 1080×1920, 30 fps, 45–90 s, for YouTube Shorts / IG Reels / TikTok / FB Reels. Free/local first; no paid APIs, purchases, public posting or account-permission changes without explicit approval.

## Current phase
- PHASE 1 (environment audit): **DONE** — see `ENVIRONMENT_AUDIT.md` (command evidence, §1–§7).
- PHASE 3/4 groundwork: **minimal E2E renderer working** (`amp/`), 6 scene types.
- PHASE 6/7/8 (light, manual): first real Hidden Systems storyboard `storyboards/hs_001_undersea_cables.json` (sources + fact classes inside) rendered at full length, QA pass. Script/research were written by the agent, not by an automated generator yet.
- Phase 2 benchmarking and Phase 3 full OSS survey not started.

## Last run (2026-11-03 15:21 KST)
`nice -n 19 python3 -m amp.run storyboards/hs_001_undersea_cables.json --min 45 --max 60` → exit 0, **QA 12/12 PASS**, 30.5 s wall.
Output (gitignored): `out/hs_001_undersea_cables/hs_001_undersea_cables.mp4` (54.67 s, 7.3 MB, −14.6 LUFS, −2.1 dBTP), `render_log.json`, `contact_sheet_v2.jpg`.
Earlier: smoke clip `out/smoke_hs_baggage/` (9.7 s, QA pass).

## Status of features
| Feature | Status | Evidence |
|---|---|---|
| Storyboard JSON schema + validation (`amp/storyboard.py`) | IMPLEMENTED | unit test + E2E |
| Local TTS, Supertonic EN (`amp/tts.py`) | IMPLEMENTED (EN only; KO untested) | E2E |
| Word timestamps, faster-whisper small.en (`amp/align.py`) | IMPLEMENTED (with fallback) | empty result → 1 retry → proportional spread from script; source logged in render_log (`word_timing_source`). Root cause of the one empty run still unknown; retry/fallback path unit-tested (spread) but not yet triggered in a real render |
| Token merge for captions (check-in, 0.37%, U.S.) | IMPLEMENTED | unit tests + hs_001 |
| Word-highlight ASS captions + overflow check (`amp/captions.py`) | IMPLEMENTED | unit tests + E2E |
| Voice processing to −14 LUFS / TP ≤ −1 (`amp/audio.py`) | IMPLEMENTED | QA −14.4 LUFS, −1.2 dBTP |
| Procedural visuals: `title`, `flow`, `stats`, `route`, `timeline`, `cause_effect`; cue-word sync, crossfade (`amp/visuals.py`) | IMPLEMENTED (functional look) | unit tests incl. caption-band contract; hs_001 contact sheet |
| ffmpeg encode H.264/AAC (`amp/render.py`) | IMPLEMENTED | ffprobe |
| Auto QA (`amp/qa.py`): res/aspect/fps/codec/duration/black/loudness/peak/silence/captions | IMPLEMENTED | E2E |
| Background music / SFX | not implemented — deliberately none until a CC0 source is verified (COST_AND_LICENSE_REPORT) | — |
| Sources/fact classes stored in storyboard | IMPLEMENTED (manual) | hs_001 `sources` + `facts` |
| Pilot hs_001 (Hidden Systems) | PARTIALLY IMPLEMENTED: rendered + QA pass; human-level quality review, music, thumbnail, platform metadata pending; not published | TEST_REPORT |
| Richer motion graphics (Remotion, 3D bpy) | UNVERIFIED (Remotion not installed; bpy 5.2.3 imports) | audit §2 |
| Auto-fix + bounded re-render on QA fail | not implemented | — |
| Topic discovery, research/fact-check, script generation | not implemented | — |
| Publishing (YT/IG/TikTok/FB) | BLOCKED — no accounts/credentials for these two brands; existing tokens belong to other bots' channels | audit §4 |
| Analytics | BLOCKED (depends on publishing) | — |

## Reuse vs missing
**Reuse (verified working on box):** ffmpeg 7.1.5 (ass/drawtext/xfade/loudnorm/ebur128/blackdetect), Supertonic TTS venv, faster-whisper venv + cached models, Pillow/numpy, Chrome 156, fonts (Pretendard, Inter, Noto Sans CJK KR — OFL), bpy 5.2.3.
**Reuse (code patterns, not run here):** shorts-labs `packages/render` (spec→mp4, loudnorm, subtitles), `packages/kinetic` (Remotion 4.0.528 compositions), `packages/signal/quality.ts` + `docs/quality-gate.md`, `wt-upload/packages/upload` (YouTube Data API uploader), xshorts `say.py` (KO TTS normalizer), daily_info_reels QC checklist.
**Missing:** BGM/SFX library with verified licences; richer visual modules (map, timeline, exploded/isometric 3D, data charts); Failure Autopsy-specific scene types (timeline, cause→effect); script/storyboard generator; fact-check/source store; topic backlog; platform accounts + official API credentials for the new brands; Remotion install.

## Proposed minimal architecture (current)
```
storyboard.json ─► tts (Supertonic, local) ─► audio track (pads, compression, −14 LUFS)
                                   └─► align (faster-whisper words) ─► captions (ASS, word highlight)
                                   └─► scene cue times ─► visuals (Pillow procedural frames) ─► ffmpeg x264/AAC ─► mp4
mp4 ─► qa (ffprobe/blackdetect/ebur128/silencedetect/caption checks) ─► render_log.json
```
Orchestrator = system `python3` (`amp/run.py`); heavy deps stay in their own venvs (subprocess). Each module has a single function interface; see `MODULE_REGISTRY.md`.
**Recommended stack:** keep this Python+ffmpeg core for the end-to-end path (fast on CPU: ~1× realtime at 2 threads). Add **Remotion** (reuse shorts-labs `kinetic`) only for scene types Pillow does badly (complex easing/typography/SVG icons), rendered as per-scene clips that the same mux/QA consumes; **bpy** for isometric/exploded 3D shots later, rendered on a cloud agent, not the shared box.

## Known issues
- hs_001 look/feel: functional infographic style, no music/SFX, plain title cards; some 1-word caption chunks ("AS"); "Human hair" stat holds only ~1.4 s; route seabed is a simple V; count-up of "1.7M" reads oddly mid-animation (e.g. "1.5M"). Not yet benchmark-driven.
- Narration voice is synthetic (Supertonic M1); naturalness not reviewed by a human.
- Intermittent empty ASR result (see audit §7 #4). Next: retry once on empty, then fall back to TTS-text + proportional timing.
- Visual style is functional but plain (big empty lower-middle area, single diagram type); not yet benchmark-driven.
- Box RAM only ~3.4 GiB free at 15:06 KST; Shorts Manager has CPU priority → keep `nice -n 19`, 2 threads, short renders.

## Blocked / needs user
- Platform accounts for Hidden Systems / Failure Autopsy (YouTube, IG, TikTok, FB) + OAuth app approval → required for Phase 10/11.
- GitHub remote: none created. Options: (a) new private repo `been2531/autonomous-media-pipeline` — current tokens are fine-grained and repo-scoped, so the user would need to create the repo (or grant a token with that repo) — (b) push as a folder/branch into `shorts-labs` (SHORTS_LABS_GH_TOKEN has push) — mixes projects, not recommended. Awaiting user choice.

## Done this session (15:13–15:21 KST)
1. ASR retry + script-spread fallback. 2. Scene types stats/route (HS) and timeline/cause_effect (FA) + 6 new unit tests (10/10). 3. hs_001 undersea-cables storyboard (ICPC + TeleGeography sources), 3 render iterations, final QA pass at 54.67 s.

## Next task (exact)
1. **Failure Autopsy pilot fa_001**: pick a case with an official investigation report (e.g. NTSB/CSB/national board), record sources + fact classes (confirmed / official finding / opinion / unverified), render 45–60 s using `timeline` + `cause_effect`, QA, log.
2. **Music bed**: find one CC0 ambient track (record licence URL + date), add optional `music` to storyboard with sidechain ducking under VO, keep −14 LUFS; QA.
3. Quality pass from hs_001 notes (caption chunk min 2 words, stat hold time, count-up format, hook title animation), then Phase 2 benchmark (≥30 channels) to drive the visual upgrade.
