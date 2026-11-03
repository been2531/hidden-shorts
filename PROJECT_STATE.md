# PROJECT_STATE — Autonomous Media Pipeline (AMP)

_Last updated: 2026-11-03 15:20 KST (Asia/Seoul) · resume from this file in any new session; re-verify before trusting._

## Goal
Autonomous pipeline: discover → research → script → produce → QA → publish → analyse → improve.
Brands: **Hidden Systems** (how real-world infrastructure works, 2/week) and **Failure Autopsy** (why systems failed, 1/week).
Output spec: 9:16, 1080×1920, 30 fps, 45–90 s, for YouTube Shorts / IG Reels / TikTok / FB Reels. Free/local first; no paid APIs, purchases, public posting or account-permission changes without explicit approval.

## Current phase
- PHASE 1 (environment audit): **DONE** — see `ENVIRONMENT_AUDIT.md` (command evidence, §1–§7).
- PHASE 3/4 groundwork: **minimal E2E renderer working** (`amp/`), smoke clip only (9.7 s). Phase 2 benchmarking and Phase 3 full OSS survey not started.

## Last run
`nice -n 19 python3 -m amp.run storyboards/smoke_hidden_systems_baggage.json --min 5 --max 20` → exit 0, QA pass (12/12), 9.4 s wall.
Output: `out/smoke_hs_baggage/smoke_hs_baggage.mp4` (gitignored) + `render_log.json` + `contact_v3.jpg`.

## Status of features
| Feature | Status | Evidence |
|---|---|---|
| Storyboard JSON schema + validation (`amp/storyboard.py`) | IMPLEMENTED | unit test + E2E |
| Local TTS, Supertonic EN (`amp/tts.py`) | IMPLEMENTED (EN only; KO untested) | E2E |
| Word timestamps, faster-whisper small.en (`amp/align.py`) | PARTIALLY IMPLEMENTED | works, but 1 of 3 runs returned 0 words (guard added, cause unknown) |
| Word-highlight ASS captions + overflow check (`amp/captions.py`) | IMPLEMENTED | unit tests + E2E |
| Voice processing to −14 LUFS / TP ≤ −1 (`amp/audio.py`) | IMPLEMENTED | QA −14.4 LUFS, −1.2 dBTP |
| Procedural visuals: `title`, `flow` diagram, cue-synced reveal, push-in, crossfade (`amp/visuals.py`) | IMPLEMENTED (basic look) | frames inspected |
| ffmpeg encode H.264/AAC (`amp/render.py`) | IMPLEMENTED | ffprobe |
| Auto QA (`amp/qa.py`): res/aspect/fps/codec/duration/black/loudness/peak/silence/captions | IMPLEMENTED | E2E |
| Background music / SFX | PLACEHOLDER (none; existing `/workspace/bgm` licences unverified) | — |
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
- Intermittent empty ASR result (see audit §7 #4). Next: retry once on empty, then fall back to TTS-text + proportional timing.
- Visual style is functional but plain (big empty lower-middle area, single diagram type); not yet benchmark-driven.
- Box RAM only ~3.4 GiB free at 15:06 KST; Shorts Manager has CPU priority → keep `nice -n 19`, 2 threads, short renders.

## Blocked / needs user
- Platform accounts for Hidden Systems / Failure Autopsy (YouTube, IG, TikTok, FB) + OAuth app approval → required for Phase 10/11.
- GitHub remote: none created. Options: (a) new private repo `been2531/autonomous-media-pipeline` — current tokens are fine-grained and repo-scoped, so the user would need to create the repo (or grant a token with that repo) — (b) push as a folder/branch into `shorts-labs` (SHORTS_LABS_GH_TOKEN has push) — mixes projects, not recommended. Awaiting user choice.

## Next task (exact)
1. Fix ASR robustness (retry + fallback) and add `timeline` + `cause_effect` scene types for Failure Autopsy, plus a `map/route` or `stat` scene for Hidden Systems.
2. Write one real **45–60 s Hidden Systems storyboard** with sourced facts (Phase 6 light) and render it through `amp.run` with default `--min 45 --max 90`; inspect frames; log in TEST_REPORT.
3. Then Phase 2 benchmark (≥30 channels) to drive visual upgrades; Phase 3 OSS/licence list (Remotion licence terms for company use must be checked).
