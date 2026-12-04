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
| `nfmt/morph_rail.py` | `python3 -m nfmt.morph_rail story.json` → mp4; `validate_story(s)`; `plan(beats, windows, words)`; `layout_check(beats)`; `station_geometry(beat, cam, t)` | one story JSON (say + **device**/n/highlight/num_label/sub_label/flag/rows·versus/zoom) → 35-45 s 1080×1920 mp4 + `build_log.json`; **3호 drafting board** (cream `#F6F3EB`, world-space 25/100 px micro grid, rail at y=1430) and **five declarative devices** — `grid_100`, `country_silhouette` (Natural Earth 1:10m outline + red pin), `hbar_compare`, `scale_balance`, `bubble_pack` — plus the X-RAY colour law (matte `#DEDED6` / mid `#8A8A86` / ink `#141414` / one red point) and vector flag badges (28 recipes, neutral globe fallback) | `nfmt.engine` (edge-tts WordBoundary), `amp.audio`, `amp.sfx`, `amp.qa`, `nfmt.style_qc` | `tests/test_morph_rail.py`, `tools/morph_rail_verify.py`, `tools/build_country_shapes.py` |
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

## v3 production path (2026-11-03 KST) — "storyboard picks shots, library renders them"
| Module | Interface | Input → Output | Deps | Test |
|---|---|---|---|---|
| **`amp/make_episode.py`** | CLI `nice -n 19 python3 -m amp.make_episode storyboards/<id>.json [--out --min --max]` | storyboard → mp4 + contact sheet + `summary.json` + `SUMMARY.md` + row in `out/episode_timings.csv`; prints only the summary. **Exit codes: 0 pass · 2 QA fail · 10 storyboard invalid · 11 shot/parallax render failed · 12 other error** (`out/<id>/error.txt`) | all below | E2E hs_001_v3 |
| `amp/run.py` | `produce(sb_path, sb, out, dmin, dmax) -> log` (CLI unchanged) | now resolves shots first; log has `shots`, `spans` | — | E2E |
| **`amp/shots.py`** | `resolve(sb) -> report`; CLI `python3 -m amp.shots SB` | `shot`/`parallax` visuals (also inside `sequence`) → cached frame dirs → rewritten as `footage`. Cache key = sha1(template, params, seconds, size, fps, **shotlib code version**) → `cache/shots/<template>_<key>/` (gitignored). All misses render in ONE Chrome via `shotlib/runner.mjs`, `nice 19` + `taskset -c $AMP_CPUS` (default 0-2) | node 24, Chrome 156 | unit (cache hit rewrite, key) |
| **`amp/parallax.py`** | `render(image, out_dir, W,H,fps,seconds,zoom,pan)`, `render_cached(v, W,H,fps, dir)` | still → Depth-Anything-V2-Small depth (ONNX CPU, 2 threads; auto-download, Apache-2.0) → 2.5D dolly/pan JPEG frames | onnxruntime, opencv | E2E hs_demo_parallax |
| **`shotlib/runner.mjs`** | `node runner.mjs jobs.json` (jobs = [{template, params, width, height, fps, seconds, out}]) | JPEG frames + `shot.json` timing per job; JSON line per job; exit 3 on page error | puppeteer-core, three r187, SwiftShader | — |
| `shotlib/core/stage.js` | `makeStage(W,H,{tonemap:'aces'|'agx', exposure, bloom:{strength,radius,threshold,scale}|false, shadows, lens})` | renderer + scene + camera + half-res UnrealBloom | three | — |
| `shotlib/core/gltf.js` | `loadProp(url, {size})` | glTF (Y-up) → Z-up group, centred, on z=0, shadows on | three GLTFLoader | prop_turntable |
| `shotlib/core/kit.js` | `rng, toon, glow, pulseMaterial(axis u|v), at/step (keyframes), moveCamera, box, cylX, cylinder, tube(.grow), loadGLTF, sun, studioEnv, seabedWorld, seaSurfaceWorld, dust` | Z-up (Blender coords port 1:1; multi-axis rotations use three 'ZYX' == Blender 'XYZ') | three | — |
| `tools/fetch_asset.py` | `python3 tools/fetch_asset.py polyhaven <id>` / `url <zip|glb> --name --license CC0|CC-BY-4.0|QAL-1.0 --source-page` | asset → `assets/3d/<source>/<name>/` (gitignored) + row in `assets/3d/LICENSES.csv` | stdlib | ran: polyhaven rock_moss_set_01 |
| `tools/compare_shots.py` | `python3 tools/compare_shots.py out/<id>/render_log.json out.jpg` | v3 cache frames vs Blender v2 (EEVEE if complete else Cycles), 10/50/90 % | Pillow | — |

### Looks (post-process, one storyboard flag)
| Module | Interface | What | Deps | Used by |
|---|---|---|---|---|
| `amp/pen.py` | storyboard `"look":"pen"` (+ `"caption_style":"pen"`, `"scrim_color":[247,246,242]`); per-shot `visual.pen={"glow_white":true,...}`; CLI `python3 -m amp.pen --test in.jpg out.jpg` | brand pen-ink look on any shot frames: XDoG + Lab colour-edge outlines, 3-layer cross-hatch by tone, stipple, paper grain; bright cyan/white emissive pixels kept as teal glow. Cache `cache/pen/<shot>_<ver>_<params>_1080x1920` (3D render cache reused), 3 procs pinned to AMP_CPUS | numpy, OpenCV 5 | hs_001_pen (970 frames 160 s ≈ 0.165 s/frame wall @1080, 3 procs) |
| `amp/tts.py` cache | automatic | `cache/tts/<sha(text,voice,lang,speed)>.wav` — look variants / re-runs reuse identical audio | — | hs_001_pen |
| `amp/captions.py` style `pen` | `caption_style:"pen"` | zack chunking, dark ink text (28,30,34) + 9 px paper edge, no shadow | — | hs_001_pen |

### Shot templates (`shotlib/templates/*.js`, `build(S, params) -> {update(u, t)}`; any template accepts `params.window=[u0,u1]` and `params.stage{...}`)
| Template | What | Key params | hs_001 uses |
|---|---|---|---|
| `path_follow` | camera travels along a linear system with flow pulses in a world | `world{type:seabed, shallow, seed, caustics, fog, sun}`, `path{x0,x1,amp,freq,z,radius,color}`, `pulse{color,period,width,strength,from,to}|false`, `camera` preset (`track_low`, `descend_to_track`, `hero_side`) or `{keys:[[u,[pos],[target]]]}`, `lens` | seabed, dive |
| `globe_routes` | stylized self-lit Earth + growing glowing routes, spin + push-in | `texture`, `coast_texture`, `routes[[[lat,lon]...]]`, `route{color,radius,start,stagger,grow}`, `spin_deg`, `camera`, `lens` | globe |
| `exploded_view` | concentric layers telescope out of a flush cut; optional scale-reference prop | `layers[{radius,color,metal,rough,ring{count,radius,wire}}]`, `cores{count,radius,ring,colors,glow}`, `explode{start,stagger,move}`, `reference{radius,color,offset_y,visible}`, `tilt_deg`, `spin_deg`, `camera`, `env` | xsecA, xsecB |
| `macro_tunnel` | macro dolly along a bundle of strands with light pulses | `strands{colors,ring,radius,length,period,strength,travel}`, `dust{count}`, `camera`, `bg` | fiber |
| `prop_turntable` | hero reveal of one glTF prop (fetched CC0 asset) on a studio floor, orbit + push-in | `model`, `size`, `orbit_deg`, `dist`, `height`, `floor`, `bg`, `env`; use `stage:{bloom:false}` | — (tested with Poly Haven rock_moss_set_01) |
| **`assembly`** | **main Hidden Systems format**: finished object bursts apart, parts fly back in build order and snap (overshoot + pulse + shake), then actions (press/rotate/x-ray/highlight), optional outro; loop-safe float bob | `parts[{name, geo{type: cyl|lathe|box|sphere|torus|helix|extrude|gear|array}, color, metal, rough, alpha, side, pos, rot, explode, explode_rot, at, fly, sub[]}]`, `intro{start,end,stagger}`, `timeline{overshoot,float,float_cycles,pulse,shake}`, `actions[{parts, move[[u,[dx,dy,dz],[rx,ry,rz]]], scale, alpha, emit}]`, `outro`, `root`, `camera{keys}`, `bg`, `env`, `lights`. Objects: `shotlib/objects/<name>.json`, used as shot `"object":"<name>"` + `params.window` | hs_003 (ballpoint_pen, 8 parts) |
| `machine_action` | one machine doing one job: `cable_ship`, `repair_ship`, `plough`, `anchor_drag` | `machine`, `frames[f0,f1]` (window of the machine timeline), `hull_color`, `world{}`, `camera` | lay, plough, anchorA/B, repair |
Visual JSON: `{"type":"shot","template":"machine_action","params":{"machine":"cable_ship"},"seconds":3.67,"label":"lay","cue?":"word","key?":{...}}` · `{"type":"parallax","image":"assets/images/x.jpg","seconds":3,"zoom":0.1,"pan":-0.017,"label":"..."}` · storyboard `shot_defaults{width,height,fps}` (default 1080x1920@30; hs_001_v3 uses 720x1280@30), `duration_range[min,max]`.

### Assembly format helpers (2026-11-03 20:58 KST)
| Module | Interface | What |
|---|---|---|
| `shotlib/objects/*.json` | shot `{"type":"shot","template":"assembly","object":"ballpoint_pen","params":{"window":[u0,u1]},"seconds":s,"fit":true}` | reusable object = parts + actions + camera on one master timeline (`master_seconds`); `amp/shots.py` merges object JSON under inline params (cache key includes the merged params) |
| `tools/obj_ballpoint_pen.py` | `python3 tools/obj_ballpoint_pen.py` | authoring script for ballpoint_pen.json (times in seconds -> u); copy it for new objects |
| `amp/align.py` `snap_to_script(ws, scenes)` | automatic inside `words()` (source tag `+script(N fixed)`) | captions/cues use the script tokens, timed by difflib-matched ASR words; unmatched tokens spread between neighbours |
| `amp/pen.py` styles `clean` / `outline` | storyboard `"look":"pen","pen_style":"clean"` (assembly default) | clean = crisp 3D + unsharp + fine grain + vignette (no wash); outline = + 2 px Canny ink lines; ~0.015 s/frame |
| `amp/captions.py` style `premium` | `"caption_style":"premium"` | phrase chunks, <=2 balanced lines, Pretendard ExtraBold 66, ink + thin paper edge, bottom at 82 % (MarginV 345) |
| storyboard `frame_blend`, `encode` | `"frame_blend": false`, `"encode": {"crf":17, "preset":"medium"}` | nearest-frame time-stretch (no ghosting); encoder quality per episode |
| assembly `contact_shadow`, `view_offset`, `extras`, `root.move` | object JSON | soft blob shadow (alpha keys), lift object above captions, paper sheet + ink stroke (grow keys), move whole object (writing) |
| `amp/sfx.py` `at_frac` | scene sfx `{"file":..., "at_frac":0.42}` | SFX at a fraction of the scene window (fit shots: same fraction of the template window) |

## Update 2026-11-03 21:50 KST — mechanism pacing, key auto-placement, upload parity
| Module | API | Purpose |
|---|---|---|
| `amp/run.py` `MECH_SPEED=0.88`, `MECH_PAUSE=0.45` | scene `"beat":"mechanism"` (+ optional `"speed"`, `"pause_after"`; storyboard `"mechanism":{"speed_factor","pause_s"}`) | **template default**: mechanism/principle beats read ~12% slower and hold 0.45 s after the line (that pause belongs to the scene window, so fit shots hold the state on screen) |
| `amp/tts.py` per-item speed | item `{"text","out","speed"?}` | per-scene speed; cache key uses the item speed |
| `amp/audio.py build_track(..., extra=[s per scene])` | | extra silence after scene i, counted in scene i's window |
| `amp/sfx.py` `at_master` | scene sfx `{"file":..., "at_master": 20.6}` | SFX at an object-timeline second (exact click frame), mapped through single fit shots AND sequences (same cue rule as `visuals._shot_starts`) |
| `amp/visuals.py _place_key` | `visual.key` (optional `"pos":[cx,cy]`) | key label auto-avoids the subject: object mask vs backdrop colour, tries top/upper/mid rows × centre/left/right (side slots wrap to 2 lines) and picks the least overlap; position fixed for the whole hold |
| `tools/obj_ballpoint_pen.py` `MECH_STROKE/MECH_TURN/MECH_HOLD/REAL_STROKE` | authoring constants | first click cycle in slow motion with a hold on each state (press → cam turns → ledge → hold), second cycle at real speed. Copy for new assembly objects |
| `tools/youtube_upload.py` | `STUDIO_ONLY`, localizations, house-rule checks | parity with Shorts Studio uploader: category 27, en/en, private+publishAt, not for kids, synthetic, embeddable, public stats, license youtube, optional 20-lang `localizations` (part=snippet,status,localizations), description: no URL, Sources line, `Narration: AI voice`, 4-5 hashtags; prints Studio-only manual steps |
| `publish/hs_003.json` | variants v3 (new mp4), v2 (dev/hs_003_v2_28s.mp4) | hs_003 upload metadata DRAFT (not uploaded) |

## Update 2026-11-03 23:05 KST — hs_005 foldable hinge (iPhone Duo crackgate)
| Module | API | Purpose |
|---|---|---|
| assembly geo `ribbon` | `{type:"ribbon", h, thick, keys:[[u,[x0,z0,x1,z1,...]]]}` | ONE continuous bendable strip along Y (folding screen, flex cable); keyed cross-section interpolated per frame (no seams, unlike box segments) |
| assembly `emit_map`, `env_k` (part/sub) | `"emit_map": "/project/assets/textures/..png"` | emissive texture (lit wallpaper) whose brightness = the part's `emit` keys; per-material env-map strength (hero "photoreal" look). Textures awaited before frame 0 |
| assembly `near`; stage `logdepth` | object `near: 0.8`, `stage: {logdepth: true}` | depth precision for thin layered parts under SwiftShader (fixes dotted z-fighting lines) |
| `tools/obj_foldable_hinge.py` | `python3 tools/obj_foldable_hinge.py` | generic foldable (no logo): teardrop bend solver, links, gears/cams/springs, pleated cable, support bar, camera bump, hero pose, crack stroke; T=38.4 s |
| `tools/sb_hs005.py` | `python3 tools/sb_hs005.py` | writes storyboards/hs_005_foldable_hinge.json (windows from the object timeline) |
| `amp/captions.py` style `keywords` | `"caption_style":"keywords"` + scene `keywords[{text,cue,sub?}]` | keyword-only big captions (built for the short-lived 5-6-line style; NOT the default — owner reverted to hs_003 style) |
| `visual.key` `style:"plain"`, `size` | `{"text","cue","hold","pos":[540,300],"size":124,"style":"plain"}` (or storyboard `key_style`) | big key text with a paper edge, no box / no underline |
| `tools/youtube_upload.py` title rule | metadata `title_keywords` | warns unless every keyword is in the first 30 chars; title > 60 chars warns (keyword-first house rule) |

## 2026-11-03 (hs_006 Roadster thrusters)
- `shotlib/templates/assembly.js`: geo `loft` (smooth car-like body skinned through superellipse sections along X; `zbSide` cuts wheel arches without CSG); `root.rot` keyed root rotation (roll upside down).
- `tools/obj_roadster.py` -> `shotlib/objects/roadster_thrusters.json` (generic red two-seater, no logo: 2 COPV tanks, valve, 10 nozzles + plumes, 4 suction fans, skirt, wheels, body, canopy, lights, road plank; hover / suction / upside-down roll / rear-thrust launch / hop).
- `tools/sb_hs006.py` -> `storyboards/hs_006_roadster_thrusters.json` (all figures attributed as Tesla/Musk claims).
- `tools/preview_obj.py`: quick stills of any assembly object at master times (contact sheet in /workspace).

## 2026-11-17 story engine (owner spec: one story.json per episode)
| Module | Interface | Input → Output | Test |
|---|---|---|---|
| `explainer/asset_normalizer.py` | `normalize(path, up, front, real_mm, license, ...)`, `index_for_story(story)`; CLI `python3 -m explainer.asset_normalizer <glb>` | CC0/CC-BY glTF/GLB → `parts_index.json` (transform, per-part bbox/centre/size/hull, materials, license) | `tests/test_story.py` |
| `explainer/camera.py` | `plan_story(story, index, W, H)`, `frame_part()`, eases `snap`/`expo_out`/`smootherstep` | story + index → per-frame plan (camera, part offset/opacity/cut/spin, focus/product screen boxes) | `tests/test_story.py` |
| `shotlib/templates/explainer.js` | runner template `explainer` | plan + model → frames (replays the plan verbatim) | preview |
| `overlay_qc/` | `labels.layout/frame_records/composite`, `audio.mix`, `compose.compose`, `qc.plan_gates/label_gates/frame_gates/audio_gates/encode_gates` | channel-agnostic overlay, −14 LUFS SFX bed, QC why strings | `tests/test_story.py` |
| `tools/story_episode.py` | `run_story(story_path, out_dir, W, H, overrides, plan_only)`; CLI | story.json → plan gates → render → overlay+audio → mp4 + QC log | `tests/test_story.py` |
| `tools/finish_episode.py` | story specs: `story_finish()`; flags `--plan-only`, `--no-wait`, `--keep-frames`, `--legacy-camera-gates` | self-fix loop over story QC (rules in `episode_fix_rules.py`) | `tests/test_story.py` |
| `research/topics/queue_20261117.json` | data | 10 topics (Track A/B) + licensed model candidates | — |

## 2026-12-02 PolyMatter v3 long-form engine (`longform/`, 16:9 · 90 s)
One episode spec (JSON/YAML) in, one 1920×1080 film out: plan → audio → frames → render → QC.
Benchmark grammar measured off `Money on the Map` / `Vox Atlas` / `PolyMatter` frames
(`longform/README.md`). Nothing in the engine knows the episode: `episodes/libya_vs_philippines.json`
is data (9 cuts, 7 templates, 90.00 s); `data/takes.json` is the measured narration it is cut to.

| Module | Interface | Input → Output | Deps | Test |
|---|---|---|---|---|
| `longform/engine/episode_builder.py` | `load_spec(p)`, `estimate_duration(spec)`, `build_plan(spec, out)`, `frames_stage(plan)`, `run(spec, stage, deliver)`; CLI `cd longform && python -m engine.episode_builder --spec episodes/<id>.json --stage plan\|audio\|frames\|render\|qc\|all` | spec → plan.json (cuts, lines, cues) → mix → segments → mp4 → qc.json | all below | `longform/tests/test_engine.py` |
| `longform/engine/scene_templates.py` | `build_scenes(plan) -> [Scene]`, `Scene.prepare/frame(t, dur, rec)`; `TEMPLATES` = `opening_footage`, `globe_ranking`, `satellite_city`, `satellite_metric_card`, `globe_dual_chart`, `fullbleed_timeseries`, `closing_statement`; backgrounds `field`/`photo`/`globe`/`satellite`/`clip` | plan cut + params → 1920×1080 RGB frame + every drawn text box | `lf_globe`, `lf_sat`, `lf_pro`, `stock_media`, `engine.motion_layers` | assembly test (needs plates) |
| `longform/engine/motion_layers.py` | `Camera`, `RoadLayer.frame()`, `polyline_at()`, `count_value()`, `fmt_usd()`, `ease_out_back()` | plate + camera path → cropped/projected plate; OSM way mask revealed by completion time; pin pops, count-ups | `lf_tokens` | unit |
| `longform/engine/typography.py` | `put(img, text, xy, size, rec=, tag=, track_id=)`, `band()`, `plate_tile()`, `radial()`, `scrim_map()` | text → drawn glyphs + a record (contrast measured under the glyph, track id) | `lf_pro`, `lf_tokens` | unit |
| `longform/engine/render.py` | `Film(plan).prepare/frame(i)/still(t, out)/render/render_segments(out, seg)`; `mux(video, audio, out)`; `ffmpeg_exe()` | frames → one ffmpeg pipe per segment, `-c copy` join, CRF 19 + VBV + `+faststart`; traces per drawn box | `imageio-ffmpeg`, `lf_tokens` | E2E |
| `longform/engine/audio.py` | `ensure_mix(plan, out) -> {mode, path, seconds}` — `reuse` / `synth` / `silent` | plan → mix at the plan length (−14 LUFS on the real mix) | ffmpeg; `audio_engine` for `synth` | E2E |
| `longform/engine/captions.py` | `cues_for_lines(lines, cuts)`, `render_srt(cues)`, `parse_srt(text)`, `build_for_run(build_dir, out, audio)`; CLI `python -m engine.captions --plan build/<id>/plan.json --out <id>.en.srt` | narration lines + the measured word clock + the gated `sub` windows → `<id>.en.srt` (≤2×42 chars per cue, clamped to its cut, `measured`/`estimated` flagged); no audio, no network | stdlib | unit (`longform/tests/test_captions.py`) |
| `longform/engine/qc_longform.py` | `run(mp4, plan, traces, strip, proof, report)`; gates `bg_detail`, `bg_gate`, `motion_delta`, `page_gates`, `void_gate` + size/loudness/text-motion | delivered pixels + traces → per-gate pass/fail + strip/proof sheets | `cv2`, ffmpeg | unit |
| `longform/engine/thumbnail.py` | `style_of(plan)`, `title_lines(st, plan)`, `compose(plan, out)`, `build_for_run(mp4, plan, out)`, `build_sheet(entries, out)`; CLI `python -m engine.thumbnail --mp4 <id>.mp4 --plan build/<id>/plan.json --out <id>.thumbnail.png` (or `--plans episodes --out-dir ci_out/thumbs --sheet week.png`) | spec's `thumbnail_style` + its own numbers → `<id>.thumbnail.png` 1280×720: four compositions (`split_vs`, `cliff_chart`, `hero_icon`, `map_spotlight`), one title block ≥88 px with the contrast measured, no wordmark/chip/caption/axis; a spec with no style keeps the opening-cut frame + `thumbnail_hook`. PNG over 2 MB comes back as `.jpg`; `thumbnails.set` is the uploader's job | Pillow, `engine.thumbgeo`, `data/flags` + `data/geo` (both locked), ffmpeg for the fallback | unit (`longform/tests/test_thumbnail_styles.py`, `test_thumbnail.py`) |
| `longform/engine/thumbgeo.py` | `land(code, keep_min=, hard_min=)`, `bounds(rings)`, `Frame(lon0, lon1, lat0, lat1, box)`, `fit(rings, box)`; CLI `python -m engine.thumbgeo IRL GRC` | Natural Earth 50m countries (locked `geo_50m`) → a country's exterior rings in lon/lat, home parts only (France loses Guiana, Norway Svalbard, Greece its islets under 0.4 % of the mainland) | stdlib | unit (through the thumbnail tests) |
| `longform/engine/proof.py` | CLI `python -m engine.proof` | v2 vs v3 stills → measured before/after sheet | `engine.qc_longform` | — |
| `longform/engine/stock_media.py` | `Clip(path, start, seconds, fps).plate_frame(t)`, `fetch_video()`, `try_pick_video()`, `clip_credit()` | licensed Wikimedia video → decoded 2× plate frames (disk-cached) | ffmpeg | unit (skips without clip) |
| `longform/lf_sat.py` `longform/lf_globe.py` `longform/lf_pro.py` `longform/lf_tokens.py` `longform/stock_media.py` | plates / Earth / type / tone / stills — see `longform/README.md` | — | `cache/sat` tiles (network), `cache/stock` texture | via engine tests |

## 2026-12-04 H2 number ranking reveal (`nfmt/formats/rank_reveal.py`, 9:16 · 25-40 s)
The @histriphy structure (one rank per screen, counted down 10 → 1, the whole table at the end)
without its satellite map: a data-driven seventh format, so a new ranking is one JSON file.
`nfmt.build` passes the episode's `spec` block to `fmt.load_spec()` (data-driven formats only).

| Module | Interface | Input → Output | Deps | Test |
|---|---|---|---|---|
| `nfmt/formats/rank_reveal.py` | `python3 -m nfmt.build hs_h2_gdp2075`; `RankReveal().load_spec(meta)`; `validate_spec(spec) -> spec`; `Renderer.frame(t)`, `.layout_report()`; `RankReveal.still(t)`; `clock(windows,total,words) -> {stack,t_recap}`; `value_str(row,u)`, `annotation()` | `publish/<id>.json` (masthead/poster/unit/rows) → 25-40 s 1080×1920 mp4 + `build_log.json`: poster, ten entries (rank / name / 250 px tabular value with count-up / proportional bar), recap table + computed top-three annotation; captions grey-ink at 1560 | `nfmt.engine` (edge-tts WordBoundary), `nfmt.palette`, `nfmt.draw`, `nfmt.snd`, `amp.audio`, `amp.sfx`, `amp.qa`, `nfmt.style_qc` | `tests/test_rank_reveal.py` |
| `nfmt/palette.py` | `PAPER`, `INK`, `MATTE`, `MID`, `RED`, `TRACK` | the house colour law in one leaf module (morph_rail imports it, rank_reveal imports it — no cycle) | — | through every paper format |
| `nfmt/build.py` `make(name, spec=None)` | — | an episode's `spec` reaches a data-driven format; the six fixed-format shorts are unchanged | — | `tests/test_nfmt_build_episode.py` |
| `tools/rank_stills.py` | `python3 tools/rank_stills.py <mp4> --times a,b` / `--from F --to T --step S` / `--n N` [--cols --out] | mp4 → contact sheet (270×480 tiles + timecodes); seeks after `-i` so a still is the frame it names | Pillow, ffmpeg | used in the H2 review |
| `publish/hs_h2_*.json` | `spec` block + upload metadata | the three pilot tables (2075 GDP / 2050 population / 2024 military spending) with their sources in `description` | — | `tests/test_rank_reveal.py` |
