# Hidden Systems pipeline: faster loops, higher look — 2026-11-10

Access date: 2026-11-10, about 15:47–15:55 KST (Asia/Seoul).
Method: read engine + Routinizer watcher (read-only), parse `logs/hidden_render/*.log` and `out/*/render_log.json`. No tracked files edited. No heavy render; no YouTube/Routinizer writes.
Related (do not duplicate): `research/benchmark_20261110.md` (competitor look, already measured today ~08:47–09:26 KST).

Labels: **FACT** = measured or read from code this turn. **INFERENCE** = interpretation. **ASSUMPTION** = testable guess.

---

## 1. Where the minutes go

### 1.1 Hardware and capture path (FACT)

Box: 8× Intel Xeon threads, **no GPU / no `/dev/dri`**, 16 GiB RAM, no swap. Headless Chrome via Puppeteer (`shotlib/runner.mjs`) with `--use-angle=swiftshader`. Chrome is pinned to cores `0-2` (`AMP_CPUS`, `amp/shots.py`) and launched under `nice -n 19`. ffmpeg uses 2 threads and `preset=veryfast` / `crf=20` (`amp/config.py`, `amp/render.py`).

Per shot, `runner.mjs` opens a **new page**, `setup()` builds the three.js scene, then for every frame `window.frame(i)` renders and returns a JPEG **data URL** which Node writes to disk (`shotlib/core/page.js`, `runner.mjs` lines 30–32). Jobs run **one after another** in one Chrome. House look also turns on motion blur (`samples: 3`) for intro/outro windows (`amp/shots.py` `apply_house_look`); the blur path does 3 full rasters plus `readPixels` of the whole frame in JS and averages them (`page.js` lines 16–45).

Routinizer will not start a Hidden final (`hidden_render_watch.py`) while `box_busy()` or `rz_loadgate.check()` say the box is loaded — loadavg > cores, or an ungated `ffmpeg` / `amp.make_episode` / `shotlib` process is running (`rz_common.py`, `rz_loadgate.py`). Interactive previews are ungated, so they count as foreground heavy work. That is why uploads yield while we preview.

### 1.2 Final 1080×1920 @ 30 fps (FACT, Routinizer logs)

| Episode | Finished (KST) | Result | Wall | Shots | Encode | QA | Frames | s/frame | Cache |
|---|---|---|---|---|---|---|---|---|---|
| hs_004 | 11/04 14:16 | beats fail | 9.6 min (576 s) | 525 s | 33 s | 3 s | 895 | 0.55 | 4 hit / 10 drawn |
| hs_004 | 11/04 14:32 | pass | 6.6 min (397 s) | 350 s | 32 s | 3 s | 538 | 0.619 | 8 hit / 6 drawn |
| hs_009 Cybertruck | 11/04 15:47 | pass | 10.5 min (629 s) | 577 s | 34 s | 3 s | 1204 | 0.453 | 0/15 |
| hs_010 Raptor | 11/04 15:59 | pass | 9.2 min (550 s) | 503 s | 31 s | 3 s | 1215 | 0.383 | 0/15 |
| hs_011 key fob | 11/04 16:07 | pass | 6.7 min (404 s) | 356 s | 31 s | 3 s | 1206 | 0.260 | 0/15 |
| hs_012 Model Y | 11/04 16:33 | pass | 16.3 min (978 s) | 902 s | 43 s | 3 s | 1207 | 0.704 | 0/16 |
| hs_013 AirPods | 11/04 17:06 | pass | 5.0 min (299 s) | 255 s | 29 s | 3 s | 1145 | 0.186 | 0/16 |
| hs_014 padlock | 11/04 17:20 | pass | 4.3 min (260 s) | 215 s | 29 s | 3 s | 1179 | 0.148 | 0/15 |
| hs_015 AI rack | 11/04 17:38 | pass | 17.0 min (1020 s) | 955 s | 44 s | 5 s | 1211 | 0.757 | 0/15 |
| hs_016 | 11/10 10:53 | 14/19 fail | 8.8 min (530 s) | 454 s | 30 s | 4 s | 1158 | 0.369 | 0/8 (TTS 21 s, align 17 s) |
| hs_016 | 11/10 11:34 | 14/19 fail | 11.8 min (707 s) | 613 s | 28 s | 4 s | 1158 | 0.500 | 0/8 (align 57 s) |
| hs_016 | 11/10 14:07 | 19/19 pass | 9.9 min (592 s) | 527 s | 45 s | 7 s | 1239 | 0.396 | 0/13 |
| hs_017 | 11/10 14:50 | 19/19 pass | 12.4 min (745 s) | 689 s | 36 s | 7 s | 1194 | 0.547 | 0/13 |

Failed checks on both early hs_016 runs: `duration_in_target`, `captions_no_overflow`, `captions_in_safe_zone`, `composition_ok`, `beats_1.5-4.0s` (`hidden_render` alerts 11:34 KST).

On the passing hs_016 final, runner timing (`out/hs_016_power_bank/render_log.json`): **build/setup 16.3 s (3.2%)**, **raster + JPEG 491.0 s (96.8% of shot time)**. hs_017: build 13.8 s (2.1%), raster 653.5 s. First hook shot is slower (hs_016 0.521 s/frame vs later ~0.35) — INFERENCE: intro motion-blur window + fuller assembly.

TTS is ~0 s on a re-run (cached); first hs_016 paid 21 s. Align is usually 5–6 s, once 57 s (box contention). Captions ASS build is 0.1 s. Contact sheet 2–7 s.

Share of wall time that is 3D shots: **83% (hs_014) to 94% (hs_015)**; today's trending finals **89% (hs_016) and 92% (hs_017)**. Encode is 29–45 s (~5–8%). QA is 3–7 s.

Complexity, not length, drives cost: padlock 0.148 s/frame / 4.3 min; Model Y 0.704 / 16.3 min; AI rack 0.757 / 17.0 min. All ~38–40 s / ~1150–1240 frames.

### 1.3 Half-res preview is not reliably cheap (FACT)

`tools/preview_episode.py` already overrides to 540×960 @ 24 fps and still runs the full `produce()` chain (TTS, align, SFX, encode, QA). Cache key includes width/height/fps (`amp/shots.py`), so preview frames **cannot** be reused for the final.

| Preview (540×960 @ 24) | Finished | Shots | Encode | QA | Frames | s/frame | vs matching final |
|---|---|---|---|---|---|---|---|
| hs_016 | 15:22 | 297 s | 41 s | 12 s | 991 | 0.260 | 1.8× fewer shot-seconds than the 527 s final |
| hs_017 | 15:37 | 760 s | 38 s | 12 s | 956 | 0.748 | **slower** than the 689 s final (one job spiked to 3.358 s/frame / 275 s) |
| hs_018 | 15:48 | 160 s | 24 s | 6 s | 969 | 0.129 | no final yet; ~3.3 min when the box was quieter |

Pixel count is 25% of final and frame count is 80%, so a pixel-bound raster would be ~0.20×. Observed hs_016 per-frame ratio is 0.260 / 0.396 = **0.66×**, not 0.25×. INFERENCE: a large share of per-frame time is resolution-independent (Puppeteer `evaluate` + base64 JPEG over CDP, scene `update`, 1024² shadow map, software GL overhead). Load spikes erase the rest of the gain (hs_017 preview).

### 1.4 Cache rarely helps during a fix loop (FACT)

Cache key = template + params + seconds + size/fps + hash of that template's imported JS (`amp/shots.py`). House look rewrites camera keys, explode, intro window, etc., so two scenes of the same object almost never collide. Code edits (today: captions, objects, house look) change the version hash and invalidate everything. Result: every hs_016 / hs_017 final this turn was **0 cache hits**. The one clear cache win is hs_004's second run the same afternoon: 8/14 hits, wall 576 s → 397 s (−31%).

A stills contact-sheet path already exists and is cheap: `tools/stills_common.py`, `tools/stills_hs016.py` (and 017/018), `tools/preview_obj.py`. Four 1080 stills ≈ 8 frames + 4 page setups → roughly 15–40 s (INFERENCE from 0.4 s/frame + ~1.4 s setup). Those scripts already burn captions and call `composition_check` / `focus_clear_of_caption`. They are not a hard gate before a video render.

### 1.5 Order of work makes failed loops expensive (FACT)

`amp/run.py` `produce()` does **shots first**, then TTS, align, captions, encode, QA. Beat lengths and duration come from the TTS track (`audio.build_track` windows). Caption overflow/safe-zone come from ASS layout (`amp/captions.py`). Composition comes from decoded frames (`amp/qa.py` + `tools/frame_check.py`).

So hs_016 spent **530 + 707 = 20.6 minutes** of wall time on two finals that failed duration, beats, captions and composition — checks that TTS+align (~6–40 s when cached) plus a stills sheet (~30 s) plus `storyboard_check.py` (already run by the watcher, and already calls `caption_quality_errors`) could have flagged without 1,158 rasterized frames.

`storyboard_check.py` today checks action tags, explode-by-1.5 s, title length, authored 2–5-word captions, hook SFX, loop line, likeness.checked (a boolean, not a pixel test), firstComment, ending question. It does **not** estimate duration/beats from VO, and `likeness.checked = true` does not compare a still to a reference photo. That is how a flat-rectangle glasses model and an awkward hook angle reached a full preview.

---

## 2. Speed ideas (impact / effort)

Impact = minutes saved per episode or per failed loop. Effort = engineering days on this repo, without breaking cream / no-API-key rules.

### Quick wins (under about a day)

1. **Still-first gate before any video.** Reuse `stills_hs0xx.py` / `stills_common.py`: render hook, explode, one mechanism close-up, loop pose (4–8 frames at 1080 or even 540). Run `composition_check`, fill-ratio 60–80%, caption overlay vs safe zone, and a likeness overlay (see §3). Fail DRAFT here. **Impact:** saves a 5–17 min preview/final per visual miss (hs_018 glasses, hook angle). **Effort:** half a day to make one shared CLI and refuse `preview_episode` / READY until it passes. Highest confidence.

2. **Audio + caption lint before 3D.** Split `produce()` (or add `tools/preflight_episode.py`): TTS → align → caption ASS + `caption_quality_errors` + duration/beat-length check, **then** shots. Watcher already fails closed on `storyboard_check`; add the duration/beats estimate there too (word-count fallback if VO not built yet). **Impact:** would have skipped both 8.8 min and 11.8 min hs_016 fails (~20 min recovered today). **Effort:** half a day. Do not drop the post-encode QA; this is an early exit.

3. **Stop using full `preview_episode.py` as the inner loop.** Default the executor loop to the stills contact sheet. If a moving preview is needed, skip motion blur, skip ebur128/blackdetect QA, and use 360×640 @ 12 fps only after stills pass. **Impact:** today's "preview" was 6.3 min (hs_016) and 13.7 min (hs_017) — often no win vs final. Stills loop ≈ 30–60 s. **Effort:** small (convention + a flag). Also stops most ungated Chrome work that makes Routinizer yield.

4. **Preview/final coordination.** Interactive Chrome is ungated (`rz_loadgate` treats it as foreground heavy). Agree: no full preview/final on this box while Routinizer has a Hidden upload or another channel's render waiting; stills-only is fine. **Impact:** unblocks private re-uploads of hs_016/017 (the current pain). **Effort:** process, not code — document in the watcher comments / our runbook. Optional: set `RZ_GATED=1` on our own finals so loadgate sees them as background, or run them only via the watcher.

5. **Disable motion blur in previews, measure on finals.** The JS `readPixels` average is the most expensive path in `page.js` and Animagraffs product-viz is sharp edge-to-edge (`benchmark_20261110.md` §9.1). INFERENCE: dropping MB saves the extra ~0.15–0.17 s/frame on intro/outro (~30–50 s/episode) and a lot of preview time, with little look loss. **Effort:** a flag, then A/B two contact sheets.

### Bigger (multi-day, or needs a second machine)

6. **Cheaper frame capture.** Keep one page per object (don't `goto` + `setup` per shot — only ~14–16 s today). More important: write JPEG via the existing local HTTP server (`fetch` POST binary) or CDP screenshot-to-file instead of a base64 data URL through `evaluate`. Skip the motion-blur CPU average. **Expected:** INFERENCE 20–40% off s/frame if overhead is half of today's 0.40 s; unknown until a 2-frame probe. **Effort:** 1–2 days in `runner.mjs` / `page.js`. Do this on a branch; it touches every pixel path.

7. **Offload finals, not the feedback loop.** Cursor Cloud Agents run on a separate VM (code-changes skill). An older Hidden note (`docs/CLOUD_RENDER_BRIEF_hs_001_v2.md`, 2026-11-03) said launch only after the owner approves cloud usage; that brief was for Blender Cycles hs_001 (13–27 h CPU), not today's SwiftShader path. A three.js final (~10 min, Chrome + ffmpeg + the two TTS venvs) *can* run off-box so this machine stays free for uploads and stills. Constraints: no tokens/YouTube from the cloud side; frames or mp4 come back to the box; SwiftShader still needs Chrome on that VM; GPU is unknown and not required. **Impact:** removes 10–17 min of box load per final and survives executor interruptions (the cloud run is one shot, not a chat turn). **Effort:** 1–2 days to script a headless `make_episode` brief + artifact hand-back. Get owner OK before launching paid cloud runs.

8. **Parallel chunked rendering — only off-box.** Two or three Chromes on 8 cores could approach 1.5–2× if jobs are independent. On this shared box it would fight the 3-core pin and loadgate on purpose. Do not parallelize here.

9. **Engine freeze during a batch so cache hits.** After house-look/code is stable, leave `shotlib/` alone while finishing 019/020/021 so unchanged shots stay cached (hs_004 demonstrated −31%). Preview/final will still miss each other until capture is resolution-independent (idea 6 does not fix that; a shared 1080 cache with a downscale preview would).

10. **Encoder presets and "GPU/WebGL settings."** Encode is already `veryfast` and only ~40 s — not a lever. There is no GPU on this box; SwiftShader is the only WebGL backend that works (hs_004 11:32 KST failed with `BindToCurrentSequence` / no context). Do not chase MSAA-off or shadow-map cuts until a probe shows they move s/frame more than they hurt the cream look.

Frame-reuse for holds is a weak lever now: house look inserts a camera move every ~1.55 s (`_enrich_camera_rhythm`), which is what killed the 14 s dead hold. Few true duplicate frames remain.

---

## 3. Quality ideas (practical, house-rule compatible)

Source for what top channels actually do: `research/benchmark_20261110.md` (Zack D. Films, Jared Owen, Animagraffs, Branch, Lesics-family, JerryRig). Lesics has no Shorts tab (FACT, same as 11/03). Animagraffs is the closest visual twin: cream-ish seamless void, photoreal explode/x-ray, object stays large, sharp product-viz, little/no thumb type.

Keep: cream `#F4EFE4` void (no floor disk), ghost-shell explode, captions 2–5 words in the upper lower-third safe zone, own parametric assets, no API keys, no boxed/ALL-CAPS labels, no camera shake, 38–40 s narration.

### 3.1 Likeness from stills + silhouette overlay (top quality win)

Pain this turn: hs_018 looked like trapezoid/rectangle lenses and a cream cylinder "finger"; hs_017's logo read as a flat white diamond; hook cameras sat behind or beside the object. `likeness.checked = true` is an honour system.

Method (no APIs):
1. Keep official reference photos in the storyboard folder (already required for READY).
2. Render one assembled hero still and one hook still (`stills_hs0xx.py`).
3. Extract a cream-distance silhouette of our still (`tools/frame_check.subject_bbox` already does this).
4. Threshold / edge the reference (Pillow; optional local rembg if already installed — do not add a cloud API).
5. Overlay the reference silhouette at ~40% opacity, scale-aligned on the long axis; score IoU or edge distance.
6. Fail the still-first gate if IoU is poor, if fill is outside 60–80%, or if the hook pose hides the identifying outline (temples of glasses, MacBook lid mark, power-bank USB-C face).

INFERENCE: this would have caught the glasses and hook-angle misses in ~30 s instead of a 3–13 min preview. It is the pixel version of the existing likeness rule.

### 3.2 Materials and light that read on cream

Current engine (`shotlib/core/kit.js`, `assembly.js`, `stage.js`): `MeshStandardMaterial` ("toon" is a misleading name — it is PBR-ish standard), `RoomEnvironment` PMREM, ACES tone map, three directionals (warm key 2.4, cool fill 1.15, rim 1.7) + hemi 0.5, optional contact-shadow blob (opacity 0.12–0.18, tint `#C4BBAE`), 64px roughness noise, boxes already get a ~4% `RoundedBoxGeometry` bevel, silvery metals are darkened if luma > 0.52, near-cream glass is forced to smoked aqua so it does not vanish.

Gaps vs Animagraffs (FACT from the benchmark + the material code):
- Contrast on silver/cream is too low (padlock 1 s value-contrast 0.21 vs Animagraffs brakes 0.75).
- Cylinders, lathes, extrudes and gears often have **no bevel** (`geometry()` only bevels boxes by default; extrude bevels only if `g.bevel` is set).
- No clearcoat / transmission / IOR path for real lenses (glasses, AirPods case). `MeshPhysicalMaterial` transmission is the right look but is slower on SwiftShader — ASSUMPTION: use it only on hero glass (2–4 meshes), not every part.
- No SSAO. A screen-space AO pass would help contact between parts; it also costs a post process. Prefer a slightly stronger rim and the existing blob over a new composer pass unless stills still look flat.
- DoF: Animagraffs is sharp edge-to-edge; adding DoF would fight the reference *and* cost raster time. **Do not add DoF.**

Practical material kit (compatible):
- Default a small bevel on cyl/lathe/extrude/gear.
- Darker, glossier metals (`metal` 0.8–1.0, `rough` 0.15–0.28, `envMapIntensity` ≥ 1.2) so steel sits below `#F4EFE4`.
- Hero glass: `MeshPhysicalMaterial` with `transmission` 0.7–0.9, `roughness` 0.05, `ior` 1.5, `thickness` set — or, cheaper, dark smoked `alpha` 0.82–0.9 plus a bright rim (already the cream-safe fallback).
- Keep bloom off on cream (house look already forces this unless the storyboard asks; logo glow on hs_017 should be a local emissive + tiny bloom, not a global wash).

### 3.3 Camera language (already specified; still failing in stills)

The benchmark ranking still holds and matches today's pains:

1. Pay off the hook in the first second (object in use, or the claimed defect visible). Explode/x-ray started by 1.0–1.5 s.
2. Ghost the shell and keep the assembly filling ~60–80% — do not spray parts into empty cream.
3. Continuous, slow camera (Animagraffs orbit/push), no shake. House look already inserts eased moves every ~1.55 s to kill dead holds; the remaining failure mode is a *bad* move (camera behind the glasses) rather than a static hold.
4. In-use opener stays on the same cream void (a hand silhouette / key / tap), then push *into* the object. Do not copy Zack's blue wall or Jared's workshop.

Gate these with the still-first sheet (frame 0, 1.0 s, explode, a callout) rather than after a full encode. `frame_check.composition_check` already flags empty centre, edge clipping and off-centre subjects.

What not to copy: Jared/Animagraffs boxed part labels; Zack runtime of 24 s; dark cinematic stages (Branch) as a new default; camera shake; 4K (Zack) — export is already 1080×1920 @ 30, same as Animagraffs/Jared.

---

## 4. Ranked plan

### Do first (under a day, biggest loop win)

| # | Change | Expected impact |
|---|---|---|
| A | Shared still-first CLI + READY/preview blocked until composition + caption overlay + likeness overlay pass | Cuts most 5–17 min "render then see the glasses are wrong" loops |
| B | TTS/align/caption/duration/beats preflight before any 3D | Recovers the ~20 min hs_016 wasted this morning; captions become a 0.1 s check |
| C | Treat contact-sheet stills as the default inner loop; full `preview_episode` only after A+B | 30–60 s feedback vs 6–14 min; Routinizer can upload while we look at stills |
| D | No ungated full Chrome preview/final while an upload is waiting | Directly fixes "renders block Routinizer" |

### Do next (1–2 days)

| # | Change | Expected impact |
|---|---|---|
| E | Material kit: default bevels, darker metals, hero-glass physical material, stronger rim | Closes the Animagraffs contrast gap without leaving cream |
| F | Disable motion blur on previews; A/B it on one final | ~30–50 s/final plus safer previews; look should stay sharp |
| G | JPEG write without base64 `evaluate` (and reuse one page per object) | INFERENCE 20–40% faster raster; needs a short probe |

### Do later / with owner OK

| # | Change | Expected impact |
|---|---|---|
| H | Off-box / CloudAgent **finals only** (owner-approved cloud usage; no YouTube tokens there) | 10–17 min off this box; survives chat interruptions |
| I | Parallel Chromes only on that off-box machine | Up to ~1.5–2× on an 8-core VM |
| J | Freeze `shotlib/` during a publish batch so cache hits | ~30% off a re-run when params are unchanged (measured on hs_004) |

---

## 5. Evidence gaps

- No 2-frame probe of capture methods (base64 vs file write vs MB off) this turn — another worker was using the repo and the brief forbade heavy renders. Gap would change the size, not the direction, of idea G.
- No YouTube Analytics (same 403 as the morning benchmark), so quality ideas are look/retention hypotheses, not CTR proofs.
- Cloud VM GPU / Chrome availability not verified. Do not assume a GPU speedup.
- `look: "pen"` appears in today's render logs as a post-pass (~18–25 s). Not the main cost; confirm whether trending episodes still want that overlay.
- hs_017 preview spike (3.358 s/frame) is explained as load contention (INFERENCE), not as a shader bug.

---

## 6. Pointers

- Engine: `amp/shots.py`, `amp/run.py`, `amp/make_episode.py`, `amp/captions.py`, `amp/qa.py`, `amp/render.py`, `shotlib/runner.mjs`, `shotlib/core/page.js`, `shotlib/core/kit.js`, `shotlib/core/stage.js`, `shotlib/templates/assembly.js`
- Existing cheap preview: `tools/preview_episode.py`, `tools/preview_obj.py`, `tools/stills_common.py`, `tools/stills_hs016.py` (+ 017, 018), `tools/storyboard_check.py`, `tools/frame_check.py`
- Routinizer (read-only): `hidden_render_watch.py`, `rz_loadgate.py`, `rz_common.box_busy`, logs in `/home/box/routinizer/logs/hidden_render/`
- Competitor look: `research/benchmark_20261110.md`
- Older cloud-render note (Blender, owner-gate): `docs/CLOUD_RENDER_BRIEF_hs_001_v2.md`
