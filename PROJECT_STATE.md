# PROJECT_STATE — Autonomous Media Pipeline (AMP)

Repo: **github.com/been2531/hidden-shorts** (private; remote `origin`, branch `main`; push with `HIDDEN_SHORTS_GH_TOKEN` via `http.extraheader`, never in URL/config). Local folder stays `/workspace/autonomous-media-pipeline`.

_Last updated: 2026-11-04 08:15 KST (Asia/Seoul) · resume from this file in any new session; re-verify before trusting._

## Update 2026-11-04 08:15 KST — hs_008 undersea cable v1 RENDERED, QA PASS (NOT uploaded)
- `out/hs_008_undersea_cable/hs_008_undersea_cable.mp4` 39.23 s, QA 16/16 PASS, contact sheet `..._contact_sheet.jpg`. Ending = own `undersea_seabed` object (cable on sand + anchor fault), hs_001 shots no longer used.
- `publish/hs_008.json` draft (title "Undersea Cables: What's Inside The Internet's Lifeline? 🤔", 20 loc, cat 28, altered true, publish 2026-11-10 22:00 KST) dry-run OK; thumbnail draft `out/thumbs/hs_008_v5.jpg` (not set). Upload needs owner approval. Token refresh-token lifetime 6 d from 2026-11-04 08:05 KST -> upload (scheduled) before ~11/10 08:00 KST or re-auth.

## Update 2026-11-04 08:00 KST — hs_008 undersea cable remake: PRE-PRODUCTION done (stills only, NOT rendered, NOT uploaded)
- Owner t111u approved remaking hs_001. Target Tue 2026-11-10 22:00 KST (upload needs separate approval). Full render deferred (Wed-morning box rule).
- New reusable objects `shotlib/objects/undersea_cable.json` (deep-sea LW cable, real layer order PE→copper→steel wires→gel tube→fibres; snap/peel/reassemble timeline) + `undersea_repeater.json` (EDFA: pulse fades, pump laser + erbium coil, pulse leaves stronger; copper powered from shore) — builder `tools/obj_undersea_cable.py`.
- `tools/tts_measure.py` = TTS-only length check (same pads/mechanism speed as make_episode) → `cache/tts_measure_<id>/windows.json`; `tools/hs008_common.py` (narration), `tools/sb_hs008.py` (storyboard), `tools/stills_hs008.py` (look-lock stills + contact sheet, out/ local).
- VO measured 39.23 s / 120 words. Research + sources + checklist: `research/trends/2026-11-04_undersea_cable.md` (+ `.sources.json`).

## STANDING RULE — render cost (owner, 2026-11-03 17:17 / 17:25 KST)
- Visual render budget: **<=10-20 min wall per episode on the box** (nice 19, <=3 cores via `taskset`; yield to Shorts Manager). Never 1-2 h renders.
- Always pick the **cheapest/fastest setting whose result looks about the same**. If quality is similar but production is much faster, go that way **and structure the pipeline for it** (owner 17:25 KST).
- **Default 3D engine (since 17:50 KST): three.js shot templates in headless Chrome (SwiftShader), 720x1280 @ 30 fps, half-res bloom → 1080x1920 encode.** Measured 0.21 s/frame avg (970 frames, 3 cores, busy box) vs EEVEE 4spp 540x960 1.8 s/frame. 720 vs native 1080: no visible difference at 100 % crop, 37 % cheaper. Blender EEVEE is kept only for one-off hero prerenders.
- Minimise bot/token use: the deterministic chain is ONE command (below); the bot only does judgment steps (topic, script/storyboard JSON, final review, upload approval) and reads `out/<id>/SUMMARY.md`.

## ONE COMMAND per episode (owner 17:26 KST)
```
cd /workspace/autonomous-media-pipeline && nice -n 19 python3 -m amp.make_episode storyboards/<id>.json
```
validate → shots (`shotlib` templates + cache) + parallax → TTS → word timings → captions → voice FX/SFX mix → visuals+encode → QA → contact sheet → `out/<id>/summary.json` + `SUMMARY.md` + row in `out/episode_timings.csv`. Prints only the summary.
Exit codes: **0** QA pass · **2** QA fail (video written; failed checks listed) · **10** storyboard invalid · **11** shot/parallax render failed · **12** other error (`out/<id>/error.txt`).
Bot workflow: write `storyboards/<id>.json` (pick templates + params from MODULE_REGISTRY "Shot templates"; new JS template only if nothing fits) → run the command → read SUMMARY.md + look at the contact sheet → owner review → upload only with approval.

## Goal
Autonomous pipeline: discover → research → script → produce → QA → publish → analyse → improve.
Brands: **Hidden Systems** (how real-world infrastructure works, 2/week) and **Failure Autopsy** (why systems failed, 1/week).
Output spec: 9:16, 1080×1920, 30 fps, 45–90 s, for YouTube Shorts / IG Reels / TikTok / FB Reels. Free/local first; no paid APIs, purchases, public posting or account-permission changes without explicit approval.

## PRIORITY (user, 2026-11-03 15:22 KST)
**Visual-first.** Text-on-screen infographics won't be watched. Every scene needs a real visual subject (3D, images, animated graphics); on-screen text = captions + an occasional key number only. Benchmark: Jared Owen / Branch Education / Real Engineering (3D cutaways, isometric, camera moves, exploded views). The infographic scene types (`stats/route/timeline/cause_effect/flow/title`) remain in code but are **not to be used as primary visuals**.
- fa_001 (I-35W, NTSB) research **PARKED** → `research/fa_001/NOTES.md`. Music bed **PARKED** (CC0 track downloaded, not applied).
- Style test delivered for approval: `out/style_test/clip/style_test_hs_visual.mp4` + `out/style_test/style_test_contact_sheet_v2.jpg`. **Waiting for the user's look approval before re-rendering hs_001 (55 s).**

## Update 2026-11-03 21:25 KST — assembly look = PREMIUM CLEAN 3D (owner feedback: background weird, captions block the object, washed-out/blurry, not premium)
- 3-way test on 6 frames (`out/hs_003_ballpoint_pen/compare_3way_options.jpg`): A clean crisp 3D / B + thin ink outline / C watercolor. B's Canny lines were uneven (one side of the brass tip only, outlines around speculars) -> not clearly better -> **A chosen = assembly default**.
- `amp/pen.py` new styles (additive; v1 "ink" + v2 "watercolor" unchanged): **`pen_style:"clean"`** = 3D untouched (720->1080 bicubic + light unsharp 0.35, very fine static grain 1.2 %, soft vignette 10 %); `"outline"` = same + 2 px Canny ink lines. Cost 13 s for 900 frames (watercolor was 157 s). Note: pen.py VERSION hash changed -> hs_001 pen caches re-filter on next run; branch wip/pen3-water touches the same file (merge carefully).
- Template/object: warm cream backdrop (bg linear [0.90,0.865,0.80]), soft radial **contact shadow** (only in wide shots, alpha keys), `view_offset` 0.12 (object sits higher, clear of captions), restrained palette (teal + brass/amber + ink-blue + chrome), hook = tight on the button + click, then burst (no title card), last frame == first frame (loop diff 0.21), hard camera cut at the cam->tip shot boundary, **"it writes" payoff** (paper sheet + growing ink stroke, `extras` + `root.move`).
- Captions: new **`caption_style:"premium"`** (`amp/captions.py`): phrase-aware chunks (clause punctuation, no chunk ending on a function word), <=2 balanced lines (font-measured), Pretendard ExtraBold 66 px ink text + thin paper edge, bottom at ~82 % (MarginV 345 px). Storyboard `"scrim":0`.
- Sharpness: `"frame_blend": false` (nearest frame instead of blending neighbours when a fit shot is time-stretched — blending ghosted motion), `"encode":{"crf":17,"preset":"medium"}` (was crf 20 veryfast; now 3.8 Mbit/s vs 1.7). Master limiter attack 2 -> 0.5 ms (click transients overshot true peak).
- Output `out/hs_003_ballpoint_pen/hs_003_ballpoint_pen.mp4` (28.6 s, **QA 16/16 PASS**, -14.6 LUFS, TP -1.3), contact sheet `hs_003_ballpoint_pen_contact_sheet.jpg`, before/after `compare_before_after.jpg` (old v1 kept at `dev/before_v1.mp4`). **3.9 min cold** (3D 900 frames 0.175 s/frame on a box at load 7-9 with FlipCut; filter 13 s; encode 25 s) / 0.5 min warm.
- Weak spots: key label "1 PRESS = 2 CLICKS" box overlaps the pen in the writing shot (visuals key position is fixed at the top); brass still reads pale (ACES); burst at 0.6 s has the rear barrel very close to the lens for a few frames; contact shadow blob sits behind captions in two wide frames; SFX still generic CC0.

## Update 2026-11-03 20:58 KST — MAIN FORMAT "assembly" (disassembled -> assembles -> works) + hs_003 click pen test
- Owner decision 20:22 KST: Hidden Systems main format = finished object + its sound -> bursts apart -> parts snap back in real build order -> mechanism works; pen watercolor look; mix hype (Tesla etc.) with everyday objects.
- Research: `research/assembly_format/BENCHMARK.md` + `TOPICS.md` (other worker, techniques/hook/pacing/loop rules) and `research/assembly_topics.md` (15 topics scored: hook, clarity, parts, sources, IP). Raw yt-dlp search metadata `research/assembly/*.jsonl`. Order: click pen (done) -> Tesla 4680 (draft) -> padlock -> Tesla key card -> tape measure -> stapler.
- New template `shotlib/templates/assembly.js` (see MODULE_REGISTRY): parts = JSON primitives (cyl/lathe/box/sphere/torus/helix/extrude/gear/array + sub-parts), intro burst, per-part seat time with ease-out-back overshoot + scale pulse + camera micro-shake, actions (move/rotate/scale/alpha x-ray/emit highlight keys), outro, camera keys. Objects live in `shotlib/objects/<name>.json`; storyboard shot `"object":"<name>"` + `params.window` slices one master timeline per scene (`amp/shots.py` merges it).
- `shotlib/objects/ballpoint_pen.json` (generator `tools/obj_ballpoint_pen.py`, master T=30 s): generic click pen, 8 visible parts (tip+ball, refill, spring, clear front barrel, cam, teal rear barrel, clip, button), Parker US2971283A-style cam (45 deg per click event; not stated in VO), 2 press/release cycles, barrels fade to x-ray for the mechanism, last frame = first frame.
- `storyboards/hs_003_ballpoint_pen.json`: "What's Inside A Clicky Pen? 🤔", 8 scenes / 9 beats, sentence loop ("…So now you know why" -> "this pen makes two clicks every time you press it."), key "1 PRESS = 2 CLICKS", click SFX at 0.06 s, whoosh on burst, dry hit per seated part, switch click per press/release, no music; 5 sources.
- Output `out/hs_003_ballpoint_pen/hs_003_ballpoint_pen.mp4` (27.7 s, QA 16/16 PASS, loop diff 0.36, -14.6 LUFS) + `hs_003_ballpoint_pen_contact_sheet.jpg` + `dev/review_sheet.jpg` (15 frames). **Wall 6.0 min cold** (3D 900 frames @0.178 s/frame ≈ 170 s + pen filter 157 s, 3 cores nice 19, box load 4-6 with a FlipCut build) / **0.5 min warm**.
- Pipeline fixes: `amp/align.py` **snap_to_script** — captions now show the script words with ASR timings (ASR had produced "the the the the tips it", "roles"); `amp/sfx.py` `at_frac` (SFX at a fraction of the scene window = template timeline for fit shots).
- Weak spots: wide/hook frame shows a thin pen small in frame (exploded layout needs the whole 18 cm view); tip close-up still smallish; cam turn is subtle on a phone; no ink-on-paper "it writes" payoff; procedural SFX library is generic (no real pen click recording; CC0 switch_01 stands in). Not owner-reviewed, not uploaded.
- `storyboards/hs_004_tesla_4680.json`: DRAFT (not rendered), needs `shotlib/objects/battery_4680.json`; sources Tesla Battery Day deck, Verge, Ars, Electrek.

## Update 2026-11-03 20:10 KST — pen look v2 "watercolor" (ink + watercolour wash), hs_001_pen2
- Owner: pen v1 too colourless; wants it clearer/more polished (could beat 3D: faster + distinctive) and **bold, crisp ink lines + colour wash**.
- `amp/pen.py` `stylize_wc` (params `WC`): half-res bilateral flattening -> Lab wash (soft 5-level value posterise, lift 0.24, chroma 0.95) multiplied onto paper with static low-freq granulation + pigment pooling at colour edges; **bold ink lines** (Lab colour-edge Sobel + luminance DoG at half res, dilated, extra weight on strong silhouettes, ~6-8 px at 1080); **one sparse 45° hatch layer only in deep shadow (L<0.36), inked in a dark tint of the wash** (shower-door much weaker than v1); teal glow kept. v1 ("ink") unchanged = default.
- Switch: storyboard `"look":"pen"` + `"pen_style":"watercolor"` (shots.py merges it into the per-shot pen params -> separate cache key). Use `"scrim": 60` with pen2 (150 paper scrim fogged the lower half); captions stay pen style.
- Stills A (light wash 0.7/chroma 0.65) vs B (0.95/1.0) tried on all 11 shots: B pops far better on a phone; final defaults are B-ish (`out/hs_001_pen2/dev/A.jpg`, `B.jpg`, `C.jpg`, `check.jpg`).
- Output `out/hs_001_pen2/hs_001_pen2.mp4` (31.5 s, 1080x1920/30, **QA 16/16 PASS**), `hs_001_pen2_contact_sheet.jpg`, `compare_v3_pen1_pen2.jpg` (8.3 lay ship / 10.9 plough / 17.4 xsecB / 28.0 repair ship). **3.4 Mbit/s** (v3 2.7, pen v1 8.0). Timing: **3.0 min cold** (pen filter 143 s for 970 frames, 3 procs, nice 19, ~0.5 s/frame/proc; 3D shots cache hits) / **0.7 min warm**. `publish/hs_001.json` variant `pen2` added; dry-run OK (13.4 MB, CHANNEL CHECK OK). Not uploaded.
- Weak spots: repair-ship white upper hull vs pale sky still low contrast; navy hull drifts lavender (Lab lift); cross-section inner layers small (copper/fibres readable but fine fibre colours lost in flattening); thin false teal fringes on bright top edges (glow detector); paper granulation is screen-fixed (reads as paper, not as motion artefact); fibre tunnel near pulses = big flat cyan blobs. Status: **IMPLEMENTED (look test v2)**, not owner-reviewed.

## Update 2026-11-03 20:05 KST — Hidden Systems uploader + hs_001 publish metadata (NOT uploaded)
- `tools/youtube_upload.py <meta.json> --variant <v> (--dry-run | --confirm-upload) [--publish-at-kst ISO] [--no-schedule]`. Credentials hard-wired to `/home/box/.hiddensystems/` (token + its OAuth client; no override). Refresh → channels.list(mine) must be exactly UCVmFq5azypW651i7pZJdcUg else exit 4. Validates file (ffprobe 1080x1920, h264+audio, <=180 s), metadata (title <=100/warn >70, no <>, tags <=500, <=15 hashtags, categoryId), publishAt (KST→UTC Z, >=30 min ahead). Upload = private + publishAt, selfDeclaredMadeForKids=false, containsSyntheticMedia=true, resumable 8 MiB chunks; record `publish/<id>.<variant>.upload.json` (refuses a second upload). Captions only with youtube.force-ssl → currently SKIPPED; videos.update(status) re-apply also skipped (needs youtube scope).
- `publish/hs_001.json`: title "How Your Internet Crosses The Ocean 🤔" (kept), 4-line description w/ TeleGeography + ICPC sources, #shorts #internet #submarinecable #howitworks, 8 tags, category 27, publish 2026-11-05 22:00 KST; variants v3 / pen.
- Dry-run 20:0x KST: v3 OK (10.6 MB) and pen OK (31.5 MB); token refresh OK, CHANNEL CHECK OK. Negative tests: past publishAt → exit 2; wrong expected channel → exit 4.
- Token refresh-token lifetime was 6 d at save (18:10 KST 11/3) → **re-auth before ~11/9 18:00 KST** (or publish the OAuth app).
- Upload command (only after owner approval of variant): `nice -n 19 python3 tools/youtube_upload.py publish/hs_001.json --variant <v3|pen|pen2> --confirm-upload`
- **Since 2026-11-04 (owner pt19u) the same command delegates to the routinizer unified uploader** `/home/box/routinizer/rz_youtube_upload.py` (profile `hidden`): needs `approvals/hidden/<id>.approved.json` (topic approval), QC pass `out/<id>/summary.json`, `thumbnail_file` in the publish meta (local file the publish gate compares), ≥20 real localizations; uploads private-first, the routinizer publish gate applies publishAt after the Studio thumbnail is confirmed. Legacy path: `RZ_LEGACY_UPLOAD=1`. Backup: tools/youtube_upload.py.bak_20261104_unified.

## Update 2026-11-03 19:50 KST — pen-ink look test (brand style) as a one-flag pipeline option
- Owner asked how the Shorts would look in the channel's pen-line engraving brand style. Built `amp/pen.py` = per-frame numpy/OpenCV post-process (outlines + cross-hatch by tone + stipple + paper grain, ink-dark everything, emissive pulses/routes stay **teal** (30,150,156) on paper (247,246,242)). Switch per episode: `"look":"pen"` + `"caption_style":"pen"` + `"scrim_color":[247,246,242]` in the storyboard; per-shot `visual.pen` overrides (`glow_white:true` for macro_tunnel). Key-number label also switches to paper/ink/teal in pen look.
- `storyboards/hs_001_pen.json` = hs_001_v3 + those flags. Output `out/hs_001_pen/hs_001_pen.mp4` (31.5 s, 1080x1920/30, QA 16/16 PASS, loop diff 8.3), `hs_001_pen_contact_sheet.jpg`, `compare_v3_vs_pen.jpg` (1.5 / 19.7 / 22.8 s). Audio byte-identical to v3 (new TTS cache seeded with v3 wavs).
- Measured (box load ~2.4): **3.4 min cold** (pen filter 160 s for 970 frames at 1080x1920, 3 procs, nice 19; 3D shots were cache hits) / **0.7 min warm**. Cold episode incl. fresh 3D ≈ 4.4 + 2.7 ≈ 7 min — inside the 10-20 min budget.
- Look notes: works best on seabed/cable, globe, anchors, fibre tunnel (with glow_white); weaker on ship scenes (white hull vs pale sea merge, thin teal fringes on highlights) and cross-sections (layer colours lost → layers read the same). Hatching is screen-space (static) → moving objects slide through the hatch ("shower door"); file is ~8 Mbit/s vs 2.7 for v3 (grain/hatch detail). Status: **IMPLEMENTED (look test)**, not owner-reviewed, not uploaded.
- Upload readiness (not uploaded): token `/home/box/.hiddensystems/youtube_token.json` refresh OK, channel check OK (UCVmFq5azypW651i7pZJdcUg), scopes upload+readonly. uploader added 20:05 (see above); reusable code: `/workspace/wt-pair1/packages/upload` (TS CLI, `--privacy`, `--publish-at`) and the FlipCut `upload_one_v14.py` pattern (private + status.publishAt) — copy the pattern only, never its tokens. Title exists in storyboard; description/tags/synthetic-media flag draft missing.

## Update 2026-11-03 17:55 KST — v3 production path: shot-template library + one-command episodes
- **hs_001_v3** `out/hs_001_v3/hs_001_v3.mp4` (~31.5 s) + `hs_001_v3_contact_sheet.jpg`; side-by-side vs EEVEE v2 (same 11 shots, 10/50/90 %): `out/hs_001_v3/compare_v3_vs_v2.jpg`. QA PASS (all checks). Status: **IMPLEMENTED (preview-grade look, accepted engine)**; not reviewed by owner; not uploaded.
- Wall time per episode (measured, `make_episode`, shared box load 5-9): **4.5 min cold** (shots 209 s = 970 frames @ 0.21 s/frame at 720x1280; TTS 6 s; align 5 s; mix 3 s; visuals+encode 42 s; QA 2 s) vs **15.5 min** EEVEE v2. **Warm (all shots cached): 1.1 min.** First 1080-native attempt: 7.6 min (0.42 s/frame). Bloom costs ~+40 % per frame at 1080 (0.34 vs 0.24 s/frame).
- Shot library `shotlib/` (Z-up, Blender coords ported 1:1): templates `path_follow`, `globe_routes`, `exploded_view`, `macro_tunnel`, `machine_action` (cable_ship / repair_ship / plough / anchor_drag), `prop_turntable` (glTF hero prop). Storyboard `hs_001_v3.json` only selects/parameterises templates — **no per-episode code**.
- `amp/shots.py` render cache `cache/shots/<template>_<key>` (key = template+params+seconds+size+fps+hash of the template's own imported modules). Cross-episode reuse verified: `hs_demo_parallax` reused hs_001_v3's seabed shot (cache hit) + one parallax beat → 18 s wall.
- `amp/parallax.py` (Depth-Anything-V2-Small ONNX, CPU 2 threads) wired as visual type `parallax`. `tools/fetch_asset.py` (Poly Haven API / URL + licence ledger `assets/3d/LICENSES.csv`; raw assets gitignored) — fetched `rock_moss_set_01` (CC0), rendered via `prop_turntable` OK (use `stage.bloom=false` there; with bloom it washes out).
- Honest look comparison v3 vs EEVEE v2: same compositions/camera/colour design; v3 has crisper edges (more real pixels), real cast shadows from props, glow on pulses; v2 softer/brighter ambient light, slightly more saturated sea and fibre colours. v3 differences/known issues: fibre pulses read whiter/less colourful; shallow-water plough scene darker than v2; caustics subtle; xsecB uses no bloom (bloom bloomed the white jacket); globe and ship shots ≈ identical. No motion blur/DOF in either.
- Re-verified 18:11–18:12 KST on final code: cold **4.4 min** (970 frames @ 0.20 s/frame), warm **1.1 min**; history in `out/episode_timings.csv`. One run under load avg ~37 (other bots' jobs) hit a puppeteer protocol timeout → exit 11, partial cache kept; the re-run rendered only the 9 missing shots (6.2 min). Fixed: `protocolTimeout` 15 min, tolerant page/browser close; cache hash ignores `runner.mjs` (doesn't change pixels).
- Next cost cut: `visuals+encode` (Pillow compositing, 42 s) is now the largest fixed step; parallax/AI-still beats and new templates (`object_dive_in`, `xray_cutaway`, `scale_pullback`) next; inauthentic-content QA guardrails (docs/PRODUCTION_METHODS_RESEARCH.md §3).

## Update 2026-11-03 17:49 KST — YouTube upload target changed (owner)
- Target channel **UCVmFq5azypW651i7pZJdcUg** (https://www.youtube.com/channel/UCVmFq5azypW651i7pZJdcUg), Google account **daily25311@gmail.com** — NOT @hiddensystemsx. `tools/youtube_auth.py` now checks the token's channel id == UCVmFq5azypW651i7pZJdcUg (`status` exits 4 on mismatch). Token path unchanged: `/home/box/.hiddensystems/`. Still BLOCKED on owner consent.

## Update 2026-11-03 17:35 KST — hs_001 v2 FAST-LOOK build (EEVEE) + YouTube auth prep
- `out/hs_001_v2_eevee/hs_001_v2_eevee.mp4` (31.3 s) + `contact_sheet_v2.jpg`. Render 870 s (14.5 min, 485 frames, EEVEE 4spp 540x960, avg 1.8 s/frame) + assembly ~60 s => ~15.5 min wall. QA 16/16 (new: captions_cover_narration). Status: PARTIALLY IMPLEMENTED (preview-grade look, accepted engine).
- Bug fixed: whisper dropped 3/4 of the narration on one run (24/102 words) and QA still passed -> per-scene coverage patch in align + caption coverage QA check.
- YouTube (superseded target @hiddensystemsx; see 17:49 update): auth PREPARED, BLOCKED on owner (add test user + consent). See docs/YOUTUBE_AUTH_hiddensystems.md, tools/youtube_auth.py. Token target /home/box/.hiddensystems/youtube_token.json (600), backup in store backups/hiddensystems. shorts-studio token untouched.

## Update 2026-11-03 17:08 KST — hs_001 v2 PREVIEW built (Template Z clone)
- Output: `out/hs_001_v2/hs_001_v2.mp4` (31.1 s, 1080x1920/30fps, upscaled from 540x960@15fps Cycles previews, frame-blended) + `out/hs_001_v2/hs_001_v2_contact_sheet.jpg`. Status: **PARTIALLY IMPLEMENTED (preview quality)**.
- QA 15/15: -14.5 LUFS, -1.7 dBTP, VO onset 0.07 s, 11 beats 2.06-3.59 s, loop first/last diff 12.4 (<=14), no black/silence, captions no overflow.
- New: `blender/shot_ocean.py` (seabed/dive/anchorA/anchorB/plough/lay/repair), `blender/shot_fiber_macro.py`, globe `palette=bright`, cross-section `style=v2`; `amp` sequence visual (cue-word hard cuts), footage `fit`, zack captions, `amp/sfx.py` (CC0 SFX + own synth), Shorts QA checks; 13 unit tests pass.
- SFX: 3 OpenGameArt CC0 packs by rubberduck (licence recorded in `assets/sfx/LICENSES.md`) + own synthesized whooshes/ambience. Music bed not used.
- Final 1080x1920 renders: brief prepared, NOT launched -> `docs/CLOUD_RENDER_BRIEF_hs_001_v2.md` (needs repo access + owner OK).
- GitHub push BLOCKED (17:07 KST) — RESOLVED 17:39 KST: repo is `been2531/hidden-shorts` (private).
- Known issues: preview softness (upscaled 540p, 8 spp); voronoi caustics disabled in anchorB (blew sand white after f45), barely visible elsewhere; xsecB opening frame has cable left of centre; sand puffs read as translucent rocks; TTS timing varies ~0.2 s per run; loop seam diff 7.8-12.4 depending on TTS length.

## Update 2026-11-03 16:15 KST — Phase 2 benchmark DONE (YouTube Shorts first)
- User: style test approved as direction ("much better than infographic"); copy formats aggressively (never footage/audio/verbatim text); YouTube Shorts first.
- `BENCHMARK_DATABASE.md` + `benchmark.json/.csv`: 20 videos / 12 channels, 10 frame-analysed (media deleted). Primary clone format = **Template Z (Zack D. Films stylized 3D inside-world, 25–40 s, sentence loop)**; median 10M views on 400 shorts.
- Revised plan: `storyboards/hs_001_v2_shotplan.json` (8 beats, ~32 s, loop). Status: PLAN — 5 Blender shots TODO.
- YouTube API: unverified projects no longer forced private; 100 uploads/day bucket; need our own OAuth client/channel.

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
| Visual-first scene types `footage` (pre-rendered frame sequences) + `still` (Ken Burns) + `key` overlay + caption scrim | IMPLEMENTED | unit test + style test clip |
| Blender 3D shot scripts (globe+cables, exploded cable) on CPU Cycles | IMPLEMENTED at preview res (540x960, 15 fps rendered) | style test; full-res UNVERIFIED (too heavy for box) |
| AI still via GenerateImage (1 image used) | IMPLEMENTED (preview quality: 720x1280 source) | style test |
| Pilot hs_001 (Hidden Systems) — infographic version | PARTIALLY IMPLEMENTED: rendered + QA pass; human-level quality review, music, thumbnail, platform metadata pending; not published | TEST_REPORT |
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

## 3D render budget (measured)
- Box (shared, CPU-only, 3 threads, nice 19): 4.9–7.8 s per frame at **540x960**, 10 spp. Full 55 s at 30 fps = 1,650 frames → ~2.5–3.5 h at preview res, roughly **4x that (10+ h) at 1080x1920** → **too heavy for the shared box**; final-quality 3D must move to a cloud agent (or a machine with a GPU). Preview style tests (≤15 s, 15 fps rendered + frame blending) are OK on the box.

## Known issues
- hs_001 look/feel: functional infographic style, no music/SFX, plain title cards; some 1-word caption chunks ("AS"); "Human hair" stat holds only ~1.4 s; route seabed is a simple V; count-up of "1.7M" reads oddly mid-animation (e.g. "1.5M"). Not yet benchmark-driven.
- Narration voice is synthetic (Supertonic M1); naturalness not reviewed by a human.
- Intermittent empty ASR result (see audit §7 #4). Next: retry once on empty, then fall back to TTS-text + proportional timing.
- Visual style is functional but plain (big empty lower-middle area, single diagram type); not yet benchmark-driven.
- Box RAM only ~3.4 GiB free at 15:06 KST; Shorts Manager has CPU priority → keep `nice -n 19`, 2 threads, short renders.

## Blocked / needs user
- Platform accounts for Hidden Systems / Failure Autopsy (YouTube, IG, TikTok, FB) + OAuth app approval → required for Phase 10/11.
- GitHub remote: RESOLVED — `origin` = github.com/been2531/hidden-shorts (private), branch `main`.

## Done this session (15:13–15:21 KST)
1. ASR retry + script-spread fallback. 2. Scene types stats/route (HS) and timeline/cause_effect (FA) + 6 new unit tests (10/10). 3. hs_001 undersea-cables storyboard (ICPC + TeleGeography sources), 3 render iterations, final QA pass at 54.67 s.

## Next task (exact) — superseded 15:22 by visual-first priority
0. **Get look approval** on the style test. Then: (a) more 3D shots for hs_001 (cable ship laying cable / plough burying cable near shore, seabed cutaway, landing station, fault + repair ship grapnel), (b) move full-res 3D rendering to a cloud agent, (c) re-assemble the 55 s hs_001 with footage/still scenes only, (d) music bed (CC0 track ready).
Old list (parked):
1. **Failure Autopsy pilot fa_001**: pick a case with an official investigation report (e.g. NTSB/CSB/national board), record sources + fact classes (confirmed / official finding / opinion / unverified), render 45–60 s using `timeline` + `cause_effect`, QA, log.
2. **Music bed**: find one CC0 ambient track (record licence URL + date), add optional `music` to storyboard with sidechain ducking under VO, keep −14 LUFS; QA.
3. Quality pass from hs_001 notes (caption chunk min 2 words, stat hold time, count-up format, hook title animation), then Phase 2 benchmark (≥30 channels) to drive the visual upgrade.

## Update 2026-11-03 20:10 KST — W45 topic picks (topics_ready alert)
- Picked **hs_002 Elevators** (why they can't just fall; Otis sources) and **fa_002 Francis Scott Key Bridge** (NTSB MIR-25-40 final report). Toledo 2026 collision skipped: no official report yet.
- Research: `research/hs_002/NOTES.md`, `research/fa_002/NOTES.md`. DRAFT storyboards: `storyboards/hs_002_elevators.json`, `storyboards/fa_002_key_bridge.json` (validate OK; NOT approved, no sidecar, so the render watcher ignores them).
- PLACEHOLDER visuals marked `todo`: need new reusable templates `elevator_shaft` and `container_ship` machine + truss-bridge world; Otis 1854 image needs a licensed PD source.

## Update 2026-11-03 21:55 KST — hs_003 v3 (owner pt61u: fix weak spots, Shorts Studio upload parity, slower mechanism)
- **hs_003 v3** `out/hs_003_ballpoint_pen/hs_003_ballpoint_pen.mp4`: 39.5 s (was 28.6), QA 16/16 pass, −14.5 LUFS, TP −1.5 dB, loop diff 0.21. Cold render 4.3 min (shots 215 s), warm 0.7 min. Contact sheet `..._contact_sheet.jpg`; v2 kept at `out/hs_003_ballpoint_pen/dev/hs_003_v2_28s.mp4`.
  - Mechanism no longer rushes: first click cycle in slow motion with a hold on every state (press → cam turns → rises → drops onto ledge), push-in on the cam; then "Now at real speed" second cycle in a whole-pen view (tip retracts visibly). Clicks land on the exact visual frame (`sfx at_master`).
  - **Template default**: scenes tagged `"beat":"mechanism"` read 12% slower + hold 0.45 s (`amp/run.py MECH_SPEED/MECH_PAUSE`); object authoring constants `MECH_STROKE/MECH_TURN/MECH_HOLD/REAL_STROKE`.
  - Key label "1 PRESS = 2 CLICKS" now auto-avoids the object (`visuals._place_key`), shown on the whole-pen real-speed shot.
  - Burst: rear/front barrels fly away from the hook camera (no lens pass). Brass deeper/more saturated. Contact shadow smaller/lighter, only in wide shots.
  - Known: in the whole-pen shot the tip sits just above the caption block (touching on 1–2 frames); SFX still generic CC0; 20 localizations written by the bot (not native-reviewed).
- **Upload parity with Shorts Studio** (read-only reference: next6 GlobeFlip uploader + GROWTH_DIRECTION_1020/RUNBOOK): `tools/youtube_upload.py` now also sends optional 20-language `localizations` and enforces description house rules (no URL, Sources line, "Narration: AI voice", 4–5 hashtags); prints the Studio-only checklist. `publish/hs_003.json` (variants v3/v2, publish 2026-11-05 22:00 KST) dry-run OK, channel check OK. **Not uploaded.**
  - Schedule conflict: `publish/hs_001.json` also targets 2026-11-05 22:00 KST.
  - Studio-only (manual): Allow automatic dubbing (channel setting), thumbnail, first comment pin, verify Altered content = Yes.

## Update 2026-11-03 21:53 KST — hs_003 UPLOADED + scheduled
- hs_003 (click pen, v3 39.5 s) uploaded to Hidden Systems and scheduled: video **p7deZ63Ws3M**, publishes **Thu 2026-11-05 22:00 KST** (private until then). Studio-only checklist (auto-dubbing allow, thumbnail, pin first comment after public, verify Altered content) per publish/hs_003.json notes.

## Update 2026-11-03 22:05 KST — trend scan for next episode (owner pt63u)
- `research/trends/2026-11-03_trend_scan.md`: top 3 = foldable iPhone hinge (22/25), Tesla Roadster cold-gas thrusters (18), Optimus V3 tendon hand (17); 4680 dropped to 15 (no trend).
- Pick: **hs_005 foldable iPhone hinge** — DRAFT `storyboards/hs_005_foldable_hinge.json` (11 scenes, 126 words ≈ 39 s, 4 mechanism beats; validates). NOT rendered. TODO before render: `tools/obj_foldable_hinge.py` -> `shotlib/objects/foldable_hinge.json` (plan in the storyboard `object_plan`).

## Update 2026-11-03 23:05 KST — hs_005 "iPhone Duo Crackgate" (owner steering 22:01 → 22:55)
- Style rules now: **hs_003 default** (full ~120-word script, ~35-42 s, slow mechanism holds, premium lower-third script captions) + big plain key labels (no box/underline), no camera shake. The 22:01 "5-6 short sentences / keyword-only captions" rule is REVERTED (owner 22:28).
- **Titles: keyword-first** (core search keywords lead, ≤ ~60 chars), metadata `title_keywords` checked by tools/youtube_upload.py.
- Product named in narration/title (nominative use); 3D model generic, **no Apple logo**, no Apple photos/footage; opening = photoreal-look 3D hero (lit wallpaper, camera bump) held ~1 s, then burst.
- Angle (owner 22:55): crackgate — hook on cracked inner screens, hinge anatomy, slow fold, iFixit-suspected support-bar hot spot, CuriousHagi snapped link; cause stated as suspected/not confirmed. Sources in storyboard + publish/hs_005.json (names only in description).
- Model Y gigacasting: research notes committed (research/trends/2026-11-03_model_y_gigacast.md), parked, not built. Roadster (#2) / Optimus hand (#3) NOT started — owner reviews hs_005 first.
- hs_005 NOT uploaded; publish/hs_005.json is a draft.

## 2026-11-04 00:00 KST update
- hs_005 iPhone Duo Crackgate UPLOADED private + scheduled: S9cHzJWA23I, publishAt 2026-11-04 13:00Z (22:00 KST), cat 28, 20 localizations, synthetic flag sent in insert (verify 'Altered content' in Studio). Thumbnail NOT set (drafts out/thumbs + publish/thumbs/hs_005_v*.jpg; v5 = owner-chosen style; awaiting approval).
- hs_003 thumbnails: owned by another worker (tools/make_thumbs_v2.py). hs_003 made public by owner in Studio.
- hs_006 Tesla Roadster thrusters v1 rendered, QA PASS, 43.0 s, NOT uploaded: out/hs_006_roadster_thrusters/hs_006_roadster_thrusters.mp4; title 'Tesla Roadster Thrusters: How It Flies On Air 🤔'.
