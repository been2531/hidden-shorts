# ENVIRONMENT_AUDIT.md

Audit date: 2026-11-03 11:52–12:00 KST · machine: shared Grok Bot box (Linux) · auditor: executor subagent.
All findings below come from commands actually run in this session. Secrets were never printed (only file existence / JSON key names / login names).

## 1. Hardware / OS

| Item | Value | Evidence |
|---|---|---|
| CPU | 8 vCPU, Intel Xeon | `nproc` → 8; `lscpu` |
| RAM | 15 GiB total, ~11 GiB available | `free -h` |
| Swap | none | `free -h` |
| Disk | 128 G, 48 G free (64% used) | `df -h /workspace` |
| GPU | **none** (no `/dev/nvidia*`, no `/dev/dri`, no `nvidia-smi`) | `ls /dev/nvidia* /dev/dri` → not found |
| Load at audit | 0.72 / 1.64 / 1.58; one `node` process at ~100% CPU (another bot) | `uptime`, `ps --sort=-pcpu` |

Implication: CPU-only. Remotion/Blender renders are feasible but slow; keep box renders short and `nice -n 19`; heavy batch → cloud agent.

## 2. Tooling

| Tool | Status | Version / path |
|---|---|---|
| node / npm / npx | present | v24.22.1 / 11.21.1 (`/usr/local/bin`) |
| python3 | present | 3.13.5 (system: pillow 13, numpy 2.5.4, opencv 5.0, playwright 1.63, edge-tts 7.3.1) |
| ffmpeg / ffprobe | present | 7.1.5 (Debian). Filters verified: `ass`, `subtitles`, `drawtext`, `xfade`, `zoompan`, `loudnorm`, `ebur128`, `blackdetect`, `silencedetect`; encoders `libx264`, `libx265`, `aac`, `libopus` |
| Google Chrome | present | 156.0.8078.47 (`/usr/bin/google-chrome`) — usable as Remotion `browserExecutable` |
| Chromium / Playwright browsers cache | not present | `~/.cache/ms-playwright` missing |
| Remotion | **not installed on box** | declared in `shorts-labs/packages/kinetic/package.json` (`remotion 4.0.528`) but no `node_modules` anywhere under /workspace (maxdepth 5) |
| Motion Canvas | not found | — |
| Manim | not installed | `import manim` → ModuleNotFoundError |
| MoviePy | not installed | `import moviepy` → ModuleNotFoundError |
| Blender | CLI missing, **bpy 5.2.3 LTS python module works** | `/workspace/.bpyenv/bin/python -c "import bpy"` → `bpy 5.2.3 LTS` (1 s) |
| ImageMagick | missing | `convert` not found |
| gh / git | present | gh 2.103.0, git 2.47.3 |
| bc | missing (trivial) | — |

### Local TTS / ASR (all free, local unless noted)

| Venv | Contents | Verified this session |
|---|---|---|
| `/workspace/venv-supertonic` | supertonic 1.3.1 (onnx, ko/en, voice styles in `~/.cache/supertonic3`) | **YES** — EN line synthesized in 2.8 s wall → `tests/render_smoke/out/vo_en.wav` (2.23 s) |
| `/workspace/venv-whisper` | faster-whisper 1.2.1; HF cache has `faster-whisper-small.en`, `medium.en` | **YES** — word timestamps in 3 s (int8, 2 threads). Note: passing a file path fails (`av 19.0.1` vs faster-whisper `metadata_errors` mismatch) → feed PCM via ffmpeg (done in `asr.py`) |
| `/workspace/venv-kokoro` | kokoro-onnx 0.6.1, edge-tts, faster-whisper | NOT verified — no `kokoro*.onnx` / `voices*.bin` model files found on box |
| `/workspace/venv-tts`, system | edge-tts 7.3.1 | not run (network service; unofficial MS endpoint → licence/ToS risk for commercial use, see notes) |
| `/workspace/venv-melo` | torch 2.14.1+cpu (MeloTTS) | not run |
| `/workspace/ytenv` | demucs, yt-dlp | not run (benchmark download tooling) |
| `/workspace/venv-ytdlp` | yt-dlp 2026.8.19 | not run |

### Fonts
`fc-list` → 3,713 entries; 38 Korean-capable families (`fc-list :lang=ko`). Latin: Inter, Inter Tight, Bebas Neue, Montserrat, Dela Gothic One. Korean: Noto Sans CJK KR (`/usr/share/fonts/opentype/noto/NotoSansCJK-*.ttc`), Noto Sans/Serif KR, Pretendard, Gothic A1, Nanum*. All OFL-type families → commercial use OK (verify per font in COST_AND_LICENSE later).

## 3. Existing projects on the box (reuse candidates)

| Path | What it is | Git remote | Reuse value |
|---|---|---|---|
| `/workspace/shorts-labs` | Unified shorts desk monorepo (TS). `packages/render` = spec JSON → 1080×1920 30fps H.264/AAC mp4 (kinds: clip, stills, cards, recipe), ASS subtitles, loudnorm −14 LUFS, `render.json` manifest, `UPLOAD.yaml`. `packages/kinetic` = Remotion engine (compositions: KineticTypeReel, SignalShort, …). `packages/hero3d` = Blender heroes. `packages/signal/quality.ts` = quality gate. `docs/quality-gate.md`, `motion-graphics-methods.md`, `market-shorts-study.md` | `been2531/shorts-labs` (private) | **HIGH** — render CLI, subtitle and QA conventions. `npm install` not done on box → **UNVERIFIED here** |
| `/workspace/wt-upload` | shorts-labs worktree on `feat/youtube-upload`: `packages/upload` (YouTube Data API OAuth via `~/.config/shorts-labs/client_secret.json` + `youtube_token.json`; `youtube.ts`, `prepare.ts`, `meta.ts`) | same repo | **HIGH** for Phase 10; token belongs to an existing channel (which one = UNVERIFIED), must not be used for new brands without approval |
| `/workspace/xshorts` | Python episode builder (Supertonic TTS per line → silence trim → slot timing → PNG plates → Ken Burns clips → concat → BGM ducking mix). `say.py` = Korean number/abbrev normalizer for TTS | (part of other bot work) | MEDIUM — TTS+timing+ducking logic worth porting; visual style (Ken Burns slides) is what the new spec forbids |
| `/workspace/flipcut-archive` | Archive of a previous channel's videos/manifests | `been2531/flipcut-archive` (private) | LOW (reference only) |
| `/workspace/daily_info_reels` | Fitness/anatomy 3D reel pipeline (gymform3d), PIPELINE.md, PRODUCTION_QC_CHECKLIST.md | `been2531/gymform3d-archive` | MEDIUM — QC checklist & bpy rendering patterns |
| `/workspace/.bpyenv` | Blender 5.2.3 as python module | — | HIGH for isometric/exploded-view 3D later |
| `/workspace/next6/lib*`, `/workspace/bgm` | BGM files used by other bots | — | licence of each track UNVERIFIED → do not reuse until checked |

## 4. Accounts / credentials (existence only — never printed, never committed)

| Item | Location | Notes |
|---|---|---|
| GitHub (`gh`) | env `GH_TOKEN` → logged in as **been2531** (fine-grained PAT) | sees only public repos + gymform3d-archive, seori-archive |
| `SHORTS_LABS_GH_TOKEN` | env | sees shorts-labs, hookbench, shorts-factory, shorts-video, shorts-studio (private); `push=true` on shorts-labs & shorts-factory |
| `FLIPCUT_GH_TOKEN`, `SOOM_GH_TOKEN`, `HANIBORI_GH_TOKEN` | env | each scoped to one archive repo |
| `/home/box/.kairo/github_token` + `git-cred-gymform3d.sh` | file | gymform3d credential helper |
| YouTube OAuth | `~/.config/shorts-labs/{client_secret.json,youtube_token.json}` | existing channel, owner UNVERIFIED |
| Instagram tokens | `~/.seori/ig_token`, `~/.kairo/ig_token.json` (keys: access_token, ig_user_id, username…), `~/.soom/ig_token.json`, env `IG_ACCESS_TOKEN`, `KAIRO_/SOOM_/HANIBORI_IG_*` | belong to other bots' accounts |
| TikTok | `~/.seori/tiktok_token.json` (access/refresh token, scope), env `TIKTOK_CLIENT_KEY` | belongs to Seori account |
| Others | env `HF_TOKEN`, `XAI_API_KEY` | XAI = possibly paid usage → do not call without approval |

No credentials exist yet for **Hidden Systems / Failure Autopsy** accounts on any platform.

## 5. Render smoke test (IMPLEMENTED — real run)

Files: `tests/render_smoke/{tts.py, asr.py, subs.ass}` → outputs in `tests/render_smoke/out/` (gitignored).

```bash
# 1) local TTS (Supertonic M1, en) — 2.8 s wall
nice -n 19 /workspace/venv-supertonic/bin/python tts.py "How does an airport really work?" out/vo_en.wav en
# 2) ffmpeg 3 s 1080x1920 30fps: grid bg + moving box + drawtext (KR+Latin) + ASS captions + loudnorm — ~1.5 s wall
nice -n 19 ffmpeg ... -c:v libx264 -crf 20 -pix_fmt yuv420p -r 30 -c:a aac out/smoke_3s.mp4
# 3) ASR word timestamps (faster-whisper small.en, int8, 2 threads) — 3 s wall
nice -n 19 /workspace/venv-whisper/bin/python asr.py out/vo_en.wav out/words.json
```

ffprobe result:
```
stream|codec_name=h264|width=1080|height=1920|pix_fmt=yuv420p|r_frame_rate=30/1
stream|codec_name=aac|sample_rate=48000|channels=1
format|duration=3.000000|size=99978
```
QA: `blackdetect` → no black intervals; `ebur128` → I = −17.3 LUFS (single-pass loudnorm on a 3 s clip undershoots −14; needs two-pass/measured loudnorm). Frame at 1.5 s visually checked: title (Korean+Latin) and caption render correctly, no clipping.
ASR words: How 0.00–0.52, does 0.52–0.66, an 0.66–0.76, airport 0.76–1.06, really 1.06–1.34, work? 1.34–1.62 — proves my hand-timed captions (switch at 1.20 s) were off → captions must be driven by ASR/forced alignment.

## 6. Not tested / open (as of 15:20 KST)
- Remotion render on this box (needs `npm install` in shorts-labs/packages/kinetic, ~hundreds of MB; Chrome 156 present).
- shorts-labs `npm run render` CLI on this box.
- Kokoro (no model files), MeloTTS, edge-tts.
- Any upload API.
- Note: the 11:55 one-off ffmpeg smoke command was not saved verbatim (shown as `...` above); it is superseded by the reproducible E2E run in §7.

## 7. Re-check + end-to-end smoke (2026-11-03 15:06–15:20 KST, resumed session)

Re-verified at resume: `uptime` → load 1.66/1.74/1.76; `free -h` → **only ~3.4 GiB RAM available** (other bots busy; one `python` at 88 % CPU); `df -h` → 45 G free. Old smoke clip still valid (`ffprobe` → h264 1080x1920 30/1, 3.000 s).

Reusable code inspected: `shorts-labs/packages/render/src/` (2,072 lines TS: `audio.ts` two-pass loudnorm, `subtitles.ts` SRT/JSON → segments, `cards.ts`/`clip.ts` ffmpeg graphs with VO ducking). Pattern ported (not copied wholesale) into `amp/audio.py`; shorts-labs itself left untouched (another bot's repo, no `node_modules`).

E2E command (real run, all local, $0):
```bash
cd /workspace/autonomous-media-pipeline
nice -n 19 python3 -m amp.run storyboards/smoke_hidden_systems_baggage.json --min 5 --max 20
```
Step timings (s): tts 2.32 · audio_track 0.14 · align 3.02 · captions 0.00 · voice_fx+loudness 0.70 · visuals+encode 2.67 (299 frames, Pillow→ffmpeg pipe, x264 veryfast, 2 threads) · qa 0.57 → **9.4 s wall for 9.7 s of video**.
ffprobe: `h264 1080x1920 yuv420p 30/1 · aac 48000 · duration 9.73 s · 1.33 MB`.
QA: all 12 checks pass — integrated −14.4 LUFS, true peak −1.2 dBFS, no black segments, no silence >1.5 s, 30 caption events, 0 overflow.
Frames at 1.0/3.2/6.0/9.0 s inspected visually: diagram nodes appear on their cue words (check-in, barcode, scanners, sorter, gate), captions sit in their own band and no longer cover the diagram.

Issues found and fixed during the run:
1. Captions overlapped the last diagram node → layout zones (`DIAGRAM_TOP/BOTTOM`) separated from caption band.
2. Whisper split "check-in" into `check` + `-in` → `align.merge_fragments` (unit-tested).
3. Loudness −16.4 LUFS (speech crest factor blocks linear loudnorm) → compressor + measured gain + limiter loop → −14.4 LUFS.
4. One run returned **0 ASR words** (empty captions) even though the same worker on the same wav returned 30 words when re-run → intermittent; added a hard guard (render aborts) + QA `captions_present`. Root cause UNVERIFIED.
5. Packet dot drew over node labels → moved to a side rail.

