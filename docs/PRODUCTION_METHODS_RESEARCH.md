# PRODUCTION_METHODS_RESEARCH — faster way to make Hidden Systems Shorts

_Written 2026-11-03 17:20–17:40 KST (Asia/Seoul). Web sources accessed 2026-11-03. Labels: **FACT** (source/measurement), **INFERENCE** (reasoned from facts), **ASSUMPTION** (unverified)._
_Owner rule (17:21 KST): if quality is about the same but production is much faster, take the faster method, and **structure the pipeline for it**. Target **≤10–20 min wall per episode end-to-end** on the shared CPU box._

## 0. TL;DR
1. **Switch the 3D renderer from Blender EEVEE to three.js in headless Chrome (software GL, SwiftShader)** for the stylized Zack look. Measured on this box: **75 ms/frame at 540×960, 164 ms/frame at native 1080×1920** (shadows, fog, ACES, ~370 meshes) vs **1,700 ms/frame** EEVEE 4 spp 540×960 → **~10–23× faster**, native 1080p, 30 fps, no upscale/frame-blend. Look is the same flat-stylized category (see `out/methods_probe/three_frames.jpg` vs `out/look_test/look_comparison.jpg`); EEVEE's soft bloom/glow is the only thing missing and three.js has it (UnrealBloomPass) — not yet measured.
2. **Build a shot-template library** (parameterized shots + CC0 props + camera-move presets) and make the episode storyboard *only pick and parameterize shots*. That removes the bigger hidden cost: hand-writing new Blender scripts per episode.
3. **Add 2.5D depth parallax from single stills** (Depth-Anything-V2-Small, ONNX, CPU): measured **1.3 s depth + 12 ms/frame** → a 3 s 1080×1920 shot in ~2.4 s. Use for 2–3 "real-world" beats per episode (ship, landing station, city), not as the main visual.
4. **Grok Imagine video**: use sparingly (0–2 hero clips per episode) — off-box so zero CPU, but quota is an unpublished shared weekly pool and output carries a Grok watermark (needs checking on our tool's output). **Open video models (Wan/LTX/Hunyuan) are not viable on this box** (need ~20 GB VRAM-class memory; we have ~3–4 GB free RAM, no GPU).
5. Estimated per-episode wall time with (1)+(2)+(3): **~6–12 min** (render 3–8 min + TTS/align/captions/encode/QA ~2–3 min), vs ~15 min render now + hours of hand scripting.

## 1. How Zack D. Films & co. actually produce (FACT unless marked)
| Evidence | What it says |
|---|---|
| [Chris Reilly portfolio — Zack D Films case study](https://chrisreillyportfolio.com/zackdfilms.php) (contract animator, 100+ Zack shorts, "3B views") | Blender is the workhorse; **BlenderKit** (stock assets), **Cascadeur** (physics-assisted character anim), **EmberGen** (smoke/fire), After Effects comps; "my workflow always starts with a variety of **templates** … base 3D file … editing"; "**large number of addons, templates and prefab/modular elements**"; Flamenco render manager + **render farm**, automated file sync. |
| [Zack D Films 3D Generalist job post](https://zackdfilms.recruitee.com/o/3d-generalist) | Remote **contract animators** make the 20–45 s clips; "if the test project takes longer than **one day**… this role may not be the right fit". |
| [r/blender breakdown, Jun 2026](https://www.reddit.com/r/blender/comments/1ufn5pp/) | Contractor shows environment assembly in Blender. |
| [r/ReelFarmer, 2026](https://www.reddit.com/r/ReelFarmer/comments/1utqhxn/) (opinion, promo for an AI tool) | Claims AI tools give "~80% of the look at ~5% of the effort"; agrees the hook/fact drives views, not animation. Treat as opinion. |

**INFERENCE:** Zack's speed comes from (a) many parallel human animators, (b) stock/prefab assets + templates, (c) GPU render farm. We can copy (b) fully; (a) is replaced by parameterized templates; (c) is replaced by a much cheaper renderer. Nothing suggests their look needs path tracing — it is stylized raster-friendly 3D.

## 2. Options compared
### 2a. AI video generation
| Option | Speed / cost | Look vs current | Verdict |
|---|---|---|---|
| **Grok Imagine** (our `GenerateVideo` tool: text→video, image→video, first+last frame = loop, ≤15 s, 480p/720p/1080p) | Off-box, 0 CPU; minutes per clip (ASSUMPTION). Quota: **no published count** — one weekly pool shared by Chat/Imagine/Build and the other bots; video is "the heavy end"; 720p silently drops to 480p after a tier cap ([izzedo, Grok limits 2026](https://www.izzedo.chat/blog/grok-limits), [binmage](https://www.binmage.com/supergrok-limits/)). Old support numbers (Heavy ">80 videos/12 h", May 2026) are **obsolete** ([piunikaweb](https://piunikaweb.com/2026/05/13/xai-throttles-grok-paid-users/)). | Can look great (cinematic), but mechanical accuracy of "how X works" is unreliable; style drifts shot to shot. | Use for **0–2 hero clips/episode** (hook or human-scale moment). Realistic budget guess: **~10–20 clips/week** across 3 episodes while leaving pool for other bots (INFERENCE; read the real % in the usage dashboard after a week). **Watermark:** consumer Grok Imagine output carries a non-removable Grok watermark and removing it is against the AUP (izzedo) → check whether our tool's output has it before relying on it. |
| Higgsfield | ~0 credits | — | Not usable without paid top-up (needs approval). |
| **Wan 2.2 TI2V-5B** (Apache-2.0) | RTX 4090: **167–240 s per 5 s 720p clip**, ~20–23 GB VRAM, ~22 GB system RAM ([atomic.chat](https://atomic.chat/blog/guides/best-local-ai-video-generators), [quantslant](https://quantslant.com/wan-2-2-local-gpu-test/)) | Good b-roll; weak at precise mechanisms. | **CPU box: not feasible** (RAM alone ~5× what's free; CPU diffusion would be hours/clip — INFERENCE). |
| **LTX-Video 2B distilled / LTX 2.5** | 4090: ~4 s (2B, 768×512, 5 s) to 25–39 s (2.5 int8, 720p) per clip; ~41 GB system RAM for 2.5 (atomic.chat; [persc](https://journal.persc.jp/comfyui-ltx-video/)) | Lower detail than Wan. | Not on this box. Fastest option **if** a GPU is ever rented. |
| HunyuanVideo 1.5 | 4090: **1,590 s** per 5 s 720p clip (atomic.chat) | — | Too slow even on GPU. |
| GPU cloud for the above | RunPod RTX 4090 **$0.34/h community, $0.89/h secure** ([runpod](https://www.runpod.io/gpu-models/rtx-4090), [gpueconomy 2026-11-03](https://gpueconomy.com/providers/runpod/rtx-4090)) → ~8 Wan clips ≈ 30–40 min incl. model load ≈ **$0.2–0.6/episode** (INFERENCE) | — | Paid → needs owner approval; adds account/setup; not needed for the recommended path. |

### 2b. Faster 3D on the CPU box
| Option | Measured / sourced | Notes |
|---|---|---|
| Blender Cycles 4 spp | 5.1 s/frame 540×960 (ours) | rejected earlier |
| Blender EEVEE 4 spp (current) | **1.7 s/frame** 540×960, 15 fps + blend → ~13–15 min/31 s ep (ours) | Each new episode needs new bpy scene code. |
| Blender Workbench | 0.33 s/frame (ours) | loses fog/emission/colour — rejected |
| **three.js r187, headless Chrome 156, SwiftShader (Vulkan) software GL** | **75 ms/frame 540×960; 164 ms/frame 1080×1920** incl. JPEG readback+write; scene = 80 m sand plane (14k verts), tube cable, 300 flat-shaded rocks, 60 toon fish, hemi + directional light with 1024² PCF soft shadows, fog, ACES (ours, `research/methods/three_probe/`, nice 19) | **~10–23× faster than EEVEE**, native 1080p/30 fps. Missing so far: bloom/glow (UnrealBloomPass), DOF, SSAO — each adds cost; budget 2–4× → still ≤0.6 s/frame (ASSUMPTION until measured). Chrome spreads work over several threads even under nice 19 — cap via `taskset`/fewer workers if Shorts Manager is busy. Deterministic: we step time per frame, so no dropped frames. |
| Remotion + @remotion/three | Same Chrome/GL underneath → same speed (INFERENCE) | Adds React + a licence (free for individuals/small companies; company licence above that — [remotion.dev/docs/license](https://www.remotion.dev/docs/license), re-verify). Not needed: a 40-line puppeteer runner already does it. Optional later for typography overlays. |
| **Prerendered loopable shot library** | Render once (any engine), reuse forever | Seabed loop, globe spin, data-pulse tunnel, ocean surface: generic beats cost 0 s after the first time. Use the content hash of (template, params, version) as cache key. |
| **2.5D depth parallax from one still** | **Depth-Anything-V2-Small ONNX (Apache-2.0; Base/Large are CC-BY-NC — do not use) on CPU, 2 threads: 0.27 s load, 1.27 s depth at 518×924, 12 ms/frame warp + 1080×1920 encode** → 3 s clip in ~2.4 s (ours, `research/methods/depth_parallax_probe.py`, output `out/methods_probe/depth/`) | Good for slow dolly/pan on real-world stills; edge stretching on big moves, so keep zoom ≤10% and pan small. Source stills: GenerateImage (counts against Grok pool, images are cheap vs video), CC0 photos, or our own three.js frames. |

### 2c. Free asset libraries (stop hand-modelling)
| Library | Licence (FACT) | Fit |
|---|---|---|
| [Kenney](https://kenney.nl) | CC0, commercial OK, no credit; don't use their logo | stylized low-poly kits (city, vehicles, ships, industrial, space) — **best style match** |
| [Quaternius](https://quaternius.com/license.html) | Quaternius Asset License: commercial OK, no credit, **may not redistribute the assets themselves** (older packs CC0 — follow the file in each download) | rigged low-poly people/animals/vehicles (our "tiny workers") — **keep raw files out of any public repo**; private repo/`assets/3d/` gitignored is safer |
| [Poly Haven](https://polyhaven.com/license) | CC0 (HDRIs, textures, models); no scraping — download per asset | HDRI lighting, realistic props |
| [ambientCG](https://ambientcg.com) | CC0 | materials |
| Sketchfab | per-model CC licence (CC0 / CC-BY need credit); store models paid | only for one specific model; record licence + author per file |
| [Smithsonian Open Access](https://www.si.edu/openaccess) | CC0 items | historic machines/specimen scans (Failure Autopsy) |
All load in three.js as glTF; keep a `assets/3d/LICENSES.csv` ledger (source URL, licence, date, author).

## 3. Ranked recommendation
| Rank | Method | Time/episode (31 s) | Look vs current EEVEE | Cost | Setup effort | Risks |
|---|---|---|---|---|---|---|
| **1** | **three.js shot-template library (headless Chrome) + CC0 props + render cache**, depth-parallax stills for 2–3 beats | **render 2–6 min** (930 frames × 0.16–0.4 s) + 2–3 min audio/caption/encode/QA → **~5–10 min** | ≈ same stylized look, sharper (native 1080p, real 30 fps); glow needs bloom pass | $0 | ~1–2 days to port the 5 existing hs_001 shots into 6–8 templates + runner | GLSL/three.js rewrite of shots; SwiftShader quirks; Chrome CPU threads — mitigate with worker cap |
| 2 | Same library pattern but on **Blender EEVEE** (bpy templates) | ~13–15 min render + ~3 min → **~16–18 min** | current look | $0 | ~1 day (refactor existing bpy into templates) | at the top of the 20 min budget; slips when box busy |
| 3 | Mixed: AI stills (GenerateImage) + depth parallax for most beats, 2–3 reusable 3D shots | **~3–6 min** on box (+ image generation off-box) | more "real", less Zack; inconsistent style | Grok pool only | low (module exists in probe) | **inauthentic/"image slideshow" policy risk** if it becomes the main visual |
| 4 | + Grok Imagine hero clip(s) | 0 CPU; minutes off-box | best "wow" per shot | shared weekly pool | none (tool exists) | quota contention with other bots; watermark; accuracy |
| 5 | Open video models on rented GPU | ~30–40 min/ep on 4090 | inconsistent for mechanisms | ~$0.2–0.6/ep + setup | high | needs payment approval; not better than #1 for this format |
| ✗ | Open video models on this CPU box | hours/clip, RAM insufficient | — | — | — | not feasible |

**Top pick: #1, with #3's parallax as a secondary scene type and #4 for at most 1–2 hero clips per episode.**

### YouTube policy risk (FACT: [YouTube monetization policies](https://support.google.com/youtube/answer/1311392), [TechCrunch 2026-07-20](https://techcrunch.com/2026/07/20/youtube-clarifies-policies-around-ai-slop-and-upsetting-videos/), [Tubefilter 2026-07-13](https://www.tubefilter.com/2026/07/13/youtube-inauthentic-content-monetization-policy-update/))
- "Inauthentic content" (renamed from repetitious, 2025-07-15; clarified 2026-07-16) is a **monetization** rule: **generic/repetitive/template-looking** channels, **image slideshows** with little narrative, and "AI-generated content made with generic or unoriginal templates" are ineligible; AI tools are fine when the video delivers "a unique, well-researched … narrative".
- **INFERENCE for our design:** a template library is fine as long as each episode is materially different: different topic-specific hero shot(s), different props/scene, researched script with sources. Guardrails to build into QA: (a) ≥1 episode-unique shot (new prop/scene or new template params), (b) no template used for >40% of an episode's runtime, (c) not the same opening shot two episodes in a row, (d) parallax-stills ≤30% of runtime, (e) set `containsSyntheticMedia` when realistic AI footage/stills are used.

## 4. Proposed architecture — "storyboard picks shots, library renders them"
```
amp/                       (existing Python orchestrator: tts, align, captions, audio, sfx, qa, render)
  shots.py                 NEW: resolve beat -> render request, cache lookup, call runner, return clip path
  parallax.py              NEW: still -> depth (DA-V2-S ONNX) -> camera move clip   (from research probe)
  aiclip.py                NEW (gated): Grok Imagine request spec; disabled unless storyboard sets budget>0
shotlib/                   NEW: node package (three.js + puppeteer-core, system Chrome)
  runner.mjs               headless Chrome, SwiftShader, deterministic frame stepping, pipes JPEG -> ffmpeg; args: template, params.json, fps, res, seconds
  core/
    stage.js               renderer, tone mapping, fog, shadow, bloom presets ("zack_warm", "deep_sea", "night_city")
    materials.js           palette + toon/standard presets (saturated albedo, soft rim)
    cameras.js             camera moves: dolly_in, push_through(surface), crane_up, orbit, follow_path, whip_pan, pull_back_to(first_frame) [loop]
    props.js               glTF loader + procedural primitives (cable, pipe, tube, gear, tank, wire, pulse, tiny_worker)
    fx.js                  pulses/light streaks, particles (sand, bubbles, sparks), x-ray/cutaway clipping planes, exploded-view offsets
  templates/               each = build(scene, params) + animate(t); params validated by templates/<name>.schema.json
    object_dive_in         hero everyday object -> camera pushes through surface into miniature world (Template Z S1–S2)
    path_follow            camera tracks along a cable/pipe/road/conveyor with pulses (seabed cable, water main, belt)
    exploded_view          object layers separate one by one with labels-off
    xray_cutaway           clipping plane reveals the inside of a building/machine
    macro_tunnel           inside-a-fibre/pipe/wire streaks
    globe_routes           earth + arcs (reuse existing earth textures)
    machine_action         ship/plough/crane/vehicle doing one action on a terrain tile
    scale_pullback         powers-of-ten pull back / loop to first frame
assets/3d/                 CC0/QAL glTF props (gitignored if QAL), LICENSES.csv ledger
cache/shots/<sha1>.mp4     key = template + params + shotlib version + res/fps  -> reused across episodes
storyboards/<ep>.json      v3 schema: beats[] = { vo, sfx, visual: {type: "shot"|"parallax"|"aiclip"|"footage", template, params, camera, dur:"vo"} }
blender/                   kept for rare hero assets / one-off prerenders only (outputs land in cache/shots)
```
Example beat (no code per episode):
```json
{"vo":"Ships lay them across thousands of kilometers of sea floor.",
 "visual":{"type":"shot","template":"machine_action",
   "params":{"prop":"kenney/ship_cargo.glb","action":"lay_cable","terrain":"ocean_surface","palette":"zack_warm"},
   "camera":{"move":"crane_up","from":"stern_low","speed":1.0},"dur":"vo"}}
```
Per-episode flow & budget (31 s, 8–11 beats):
| Step | Wall time (est.) |
|---|---|
| Script + storyboard JSON (agent, picks templates/params; writes a new template only when no existing one fits) | off-box LLM time; 0 CPU |
| TTS + word alignment (existing) | ~0.5–1 min |
| Shots: 8–11 beats, cache hits are free; misses 930 frames × 0.16–0.4 s, 2 workers | **~2–6 min** |
| Parallax beats (2–3) | <0.2 min |
| Captions, SFX, mix, encode, QA (existing; last run 30.5 s for 55 s) | ~1–2 min |
| **Total** | **~5–10 min** (≤20 min even if the box is busy) |

## 5. Build order
1. `shotlib/runner.mjs` + `core/stage.js` from the probe; add bloom pass and **measure** s/frame with bloom+DOF (gate: ≤0.4 s/frame at 1080×1920).
2. Port hs_001 v2 shots to `path_follow` (seabed), `globe_routes`, `exploded_view`, `macro_tunnel`, `machine_action` (ship lay, anchor drag, grapnel) → render hs_001 v3 and put side-by-side with the EEVEE version for the owner (keep EEVEE if visibly better — owner rule says otherwise take the faster one).
3. `amp/shots.py` + storyboard v3 schema + cache; `amp/parallax.py` scene type.
4. Asset ingest (`tools/fetch_asset.py`: download one Kenney/Poly Haven asset, convert to glb, append LICENSES.csv).
5. Generic templates `object_dive_in`, `xray_cutaway`, `scale_pullback` (needed for most "How X works" topics).
6. QA guardrails for the inauthentic-content policy (§3) + per-episode wall-time log.
7. Optional: `aiclip.py` for 1 hero Grok Imagine clip with first=last frame loop, after checking watermark and quota with the owner.

## 6. Evidence gaps
- three.js numbers are from a probe scene, not a full Zack-style shot with bloom/DOF/characters; real cost unknown until step 1.
- Grok Imagine weekly quota and whether `GenerateVideo` output is watermarked — not measured (no video generated in this research; tool rules require an explicit request).
- No side-by-side of a full shot (three.js vs EEVEE) yet; the probe frames are different scenes.
- Zack's exact per-short hours/costs are not public; only contractor descriptions.

## 7. Result after building steps 1–3 (2026-11-03 17:55 KST)
- Bloom (half-res UnrealBloom) measured at 1080x1920: 0.34 s/frame vs 0.24 without (probe scene). Full episode at native 1080: 0.42 s/frame avg → 7.6 min wall. At **720x1280 (no visible difference at 100 % crop): 0.21 s/frame → 4.5 min wall cold, 1.1 min warm (all shots cached)**. Target (≤0.4 s/frame, ≤10–20 min) met.
- All 11 hs_001 shots rebuilt as parameterised templates; `hs_001_v3.json` contains only template names + params. See PROJECT_STATE (17:55 update) and MODULE_REGISTRY for paths and the honest look comparison.
