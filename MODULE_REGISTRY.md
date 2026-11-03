# MODULE_REGISTRY

| Module | Interface | Input → Output | Deps | Test |
|---|---|---|---|---|
| `amp/config.py` | constants | — | — | — |
| `amp/storyboard.py` | `load(path) -> dict` (raises ValueError) | storyboard JSON → validated dict | stdlib | `tests/test_units.py` |
| `amp/tts.py` | `synthesize(items, voice, lang, speed, workdir)` | texts → wav per scene | `/workspace/venv-supertonic` (Supertonic 1.3.1, ONNX) | E2E |
| `amp/align.py` | `words(wav, out_json, workdir, lang, fallback_scenes, retries=1) -> (words, source)`, `merge_fragments()`, `spread_words()` | wav → word timings; empty ASR → 1 retry → proportional spread from script (source logged) | `/workspace/venv-whisper` (faster-whisper 1.2.1) | unit + E2E |
| `amp/audio.py` | `build_track(wavs, out) -> (windows, total)`, `voice_process(src, dst) -> lufs`, `loudnorm_filter()` | scene wavs → padded track, −14 LUFS | ffmpeg, numpy | E2E/QA |
| `amp/captions.py` | `build_ass(words, out, total) -> {events, chunks, overflow}` | words → ASS | Pillow (measure) | unit + E2E |
| `amp/visuals.py` | `Renderer(sb, windows, words).frames(total)` → RGB bytes | storyboard + timings → frames (`title`, `flow`, `stats`, `route`, `timeline`, `cause_effect`, **`footage`**, **`still`**); items reveal on cue words; optional `key` overlay | Pillow | frame inspection |
| `amp/render.py` | `encode(frames, wav, ass, af, out) -> n_frames` | frames+audio+ASS → mp4 | ffmpeg (libx264, aac, libass) | ffprobe |
| `amp/qa.py` | `run(mp4, dur_range, lufs, caption_report) -> report` | mp4 → checks + pass | ffmpeg/ffprobe | E2E |
| `amp/run.py` | CLI `python3 -m amp.run SB [--out --min --max]` | storyboard → mp4 + render_log.json; exit 2 on QA fail | all above | E2E |

## Scene type schemas (visual.*)
- `title`: `title` (\n for lines), `kicker?`, `source_label?`
- `flow`: `title?`, `nodes[2-8]{label, cue?}`
- `stats`: `title?`, `items[1-3]{value, label, cue?}` — numeric values count up; value auto-fits width
- `route`: `title?`, `ocean?`, `sea_level?`, `points[2-7]{label, x 0..1, y 0..1, cue?, label_pos?}`
- `timeline`: `title?`, `events[2-6]{label, when?, cue?}`
- `cause_effect`: `title?`, `causes[1-3]{label, share?, cue?}`, `effect{label, cue?}`
All accept `source_label` (rendered small above caption band). Layout contract: nothing drawn at y ≥ 1240 (`CAPTION_TOP`), enforced by unit test.
- `footage`: `frames` (dir of PNGs or glob), `src_fps` (default 15), `speed?`, `offset?`, `key?` — frame-blended, cover-fit, holds last frame
- `still`: `image`, `zoom [z0,z1]`, `pan [[cx0,cy0],[cx1,cy1]]` (0..1), `key?` — Ken Burns, eased
- `key` (any scene): `{text, cue?, hold=3.0}` — the only non-caption on-screen text; auto-fits width
- Visual-first scenes get a bottom scrim (y>1050) for caption legibility.

## 3D shot scripts (blender/, run with /workspace/.bpyenv/bin/python, CPU Cycles)
| Script | Shot | Args (`-- k=v`) | Cost on box |
|---|---|---|---|
| `common.py` | helpers: reset (threads=3), materials, camera w/ target, lights, keyframes, frame loop | — | — |
| `make_earth_texture.py` | Natural Earth → stylized equirect textures | — | <1 s |
| `shot_globe_cables.py` | globe turn + push-in, 10 stylized cable routes grow, landing dots | frames, res, samples, step, f0, f1, out, engine | 7.8 s/frame @540x960 10 spp |
| `shot_cable_crosssection.py` | exploded cable layers telescope out, pull-back + axial spin | same | 4.9 s/frame @540x960 10 spp |
