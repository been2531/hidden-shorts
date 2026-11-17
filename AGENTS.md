# Agent rules

Standing rules for anyone (human or agent) changing this repo or rendering an episode.

## Story engine (owner spec 2026-11-17) — new episodes

A new episode is ONE `stories/<id>.json` (`format: hs_story_v1`): licensed asset (CC0/CC-BY + credit), procedural inserts for hidden internals, explode vectors, 12–18 s of beats (hook sentence + cutaway from 0.0 s, no empty intro), 1–2-word English labels, SFX events, drone bed, `localization` en/hi/es/pt. No narration.

- Module 1 `explainer/asset_normalizer.py`: glTF/GLB → +Z up, front faces −Y, centred, longest side = 1 unit, per-part bbox + hull sample index, license block.
- Module 2 `explainer/camera.py`: per-beat key pose auto-framed so the focus fills 0.50–0.80 of W or H; Snap-Burst + Creep (0.6–0.8 s burst: `snap` = expo-out with a smootherstep attack, zoom changes > 2.5x ride `smootherstep`; then hold with micro-creep dolly + orbit, never static ≥ 2 s); explode, cutaway clip plane, spin; seamless loop (last beat creeps into hook frame 0, spin aligned to symmetry). The Three.js template `shotlib/templates/explainer.js` only replays the plan.
- Modules 3/4 `overlay_qc/` (channel-agnostic, see its README): labels, audio, compose, QC gates.
- Bottom 15 % (owner 2026-11-17): labels AND the whole visible product stay out of it. `camera.clear_bottom` lifts the framing (then frames wider, fill floor 0.50) checked at key pose and creep end; plan gate `product bottom band`, pixel gate `product bottom band pixels` (raw render); rule `story_clear_bottom` (+0.03 `story_bottom_margin`, then −0.05 fill). Parts that fade out do so in the last `fade_s` of the previous beat and fade-ins wait for half the burst, so nothing ghosts through a burst; the plan gate checks every frame, bursts included.
- Audio: linear loudnorm only stays under −1 dBTP if true peak − LUFS ≤ 13 dB, so `audio.mix` soft-limits SFX transients until that fits, then normalizes.
- Every factual claim in a story lives in `claims[]` with a `sources{}` id + quote; internals that are stand-ins go in `visual_notes`.
- `python3 tools/story_episode.py stories/<id>.json [--plan-only]` renders one story; `tools/finish_episode.py <id>` routes story specs through the same self-fix rule loop (plan + label gates first, no render; then 540 preview; rules in `tools/episode_fix_rules.py`: `story_closer/farther`, `story_lift`, `label_reslot`, `label_lead`, `plate_pad_up`, `burst_soften`, `creep_up`; structural/editorial failures go to AI). `--no-wait` stops instead of queueing when the box is busy. Story upload is not wired yet (owner decision).
- SUPERSEDED for story episodes: "one slow push-in per shot", "hard cuts only", "front default, ≤ 1 excursion", the push-in-speed gate and the V7-KnUtGAa4 pacing distance. Both gates are retired everywhere (`--legacy-camera-gates` re-enables them for the record; `push_rate_max` is advisory in the rising bar). The legacy rules below still describe `assembly.js` storyboards only.
- Topic queue: `research/topics/queue_20261117.json` (two tracks, 10 topics, ranked by source tier: no-login CC0/local/procedural first; `needs_sketchfab_login` marked per topic).

## Finishing an episode

`python3 tools/finish_episode.py <ep> [--dry-run]` is the single entrypoint: render, pre/post gates, frame-strip check, `tools/video_review.py`, ground-truth + rising-bar gates, the self-fix loop below, then (if everything passed) private/scheduled Hidden Systems upload and a short Telegram notify with no paths. `--dry-run` never uploads or sends Telegram. `--no-upload` / `--no-telegram` stop just before those steps on a real render. The script detaches by default under `nice -n 19` (writes `<out>/finish_episode.log`, `<out>/finish_episode_report.json`, `<out>/fixes.json` on exit); use `--foreground` to stay attached. Every render waits on the box load gate (`/home/box/routinizer/rz_loadgate.py`, imported read-only; `--no-gate` to skip, `--gate-timeout` seconds).

### Self-fix loop (scripted, no AI)

Each failing check is classified by `tools/episode_fix_rules.py` into `shot:kind` + a fix id + a bounded param delta:

| check | fix | param (clamp) |
|---|---|---|
| fill low / high | `framer_closer` / `framer_farther` | `framer_dist_scale` 0.82–1.28, then `fill_aim` 0.62–0.82 |
| caption-band cross | `caption_clear` | raise `target_lift` 0–0.12, then pull back `framer_dist_scale` |
| clipped-white | `exposure_down` | `heat_light_scale` 0.2–1.0 + `stage.exposure` 0.55–1.1 |
| hot-cell emissive low | `heat_emit_up` | `heat_emit_scale` 0.7–1.8 |
| ghost contrast | `ghost_opacity_down` | `timeline.ghost_alpha0` 0.08–0.40 |
| loop mismatch | `loop_hook_camera` | already structural (loop pose = `hook_camera`), so it is exhausted -> AI |
| likeness luma, all views the same sign | `exposure_up` / `exposure_down` | `stage.exposure` |

Overrides go only on the failed shots' `visual.params` (framing fixes also hit the linked hook/loop shots), so the other shots are shot-cache hits. The loop re-renders at 540 preview (`preview_<ep>_540.mp4`) up to `--max-iter` (3). The final size renders once, only after a preview passes, with the winning params. A failure at the final size is not looped. A metric more than 3× off its threshold (`PROBABLE_BUG_RATIO`, e.g. hot-cell emissive 0.014 vs 0.60) is a probable bug, not tuning: the loop makes no nudge, stops, and escalates it as needs_human. Find the cause with a single still (`python3 tools/heat_still.py <ep>` renders one 540 frame and saves still | hot-cell mask | emissive overlay to `out/<ep>/heat_debug/`). The loop stops (root-cause guard) when a fix did not move its own metric in the expected direction, when params repeat, when every rule is clamped, or when max_iter is reached. Checks with no rule (editorial pacing, geometry) do not block fixing the rest, but the preview cannot pass while they remain, so there is no final render, and the loop stops with `needs human` once nothing fixable is left. On stop it writes `root_cause.md`. `--no-retry` evaluates once.

AI is woken (Telegram 🙋 `--immediate` + one deduped `finish_qc_review` item in `/home/box/routinizer/ai_queue/hidden_systems.jsonl`) only for no-rule failures or an exhausted/stopped loop. A pass resolves that episode's pending item. `--no-ai-queue` skips the queue.

### Rising bar

Every finished run appends its QA metrics to `research/metrics/qa_history.jsonl` (`tools/rising_bar.py`; no paths or secrets; `--no-history` to skip; dry-runs do not append). Per metric, direction-aware: threshold = max(fixed floor, mean of the last 10 PASSED episodes minus a margin), capped at the achievable `cap`, and the rolling value needs at least 3 passes. The report's `thresholds` records the value and `source` (floor/rolling/cap) that applied. Do not lower floors to clear a failure.

### Ground truth (`tools/ground_truth.py`)

- Likeness: per `likeness.views` angle, the rendered still (`likeness_check.render_view_stills`, gated) vs the real reference photo gives silhouette IoU (likeness_check masks + alignment), a masked colour histogram, and Canny edge F1. IoU/edge misses are geometry, so they go to needs_human. `--no-truth` / `--no-likeness-render` to skip.
- Pacing (RETIRED 2026-11-17, see Story engine): distance (0 = same, 1 = far) of cut count, mean shot length, push-in rate and median fill (capped at 1) to the reference short V7-KnUtGAa4. Its profile was measured once into `research/reference/V7-KnUtGAa4_profile.json` (`python3 tools/ground_truth.py profile <mp4>`; `--stored` falls back to hs_008 storyboard stats). Our cuts come from the produce-log spans. The floor is 0.50, fixed a priori: features average within half the reference's own scale. Never set it to fit an episode. Every pacing gap goes to needs_human: cuts and shot length are editorial, and coverage is capped by the house safe-area rule, since the reference runs full-bleed while `fill_aim` stops at 0.82.

### Variants (specs only)

`python3 tools/variant_specs.py <object> --n 5` writes `research/variants/<object>_<date>.json`: N specs, each with a different focus part group (with its model-library category) and story angle, status `awaiting_owner_pick`. Every narration/source carries `__SOURCED_FACT_REQUIRED__`; `finish_episode.py` refuses to render a storyboard that still contains it. No renders or uploads until the owner picks one.

## When a render fails gates, do not retry blindly

Never re-render the same episode with the same parameters hoping the gates will pass. Do not patch individual gate thresholds, per-beat framing numbers, or other symptoms to clear a check.

1. Before any retry, write `out/<episode>/root_cause.md`. Group the failing checks by their shared cause (for example per-beat framing, opacity stacking, or a state leak) and name the structural engine fix.
2. A retry is allowed only when it changes something other than the last attempt's parameters.
3. If the same check fails twice, stop. Mark the episode `DRAFT` and leave the root-cause note; do not retry again.

The produce loop in `amp/run.py` enforces this through `amp.qa.write_root_cause` and `amp.qa.retry_is_allowed`.

## Engine framing (related)

- One camera per angle block, computed once from the union bounding box of the states that are visible in each shot of that block. The focus-dominant shot sets the scale. Do not include hidden shells or hidden parts in the union.
- Shots in the block share that base camera. The framed pose (fill >= 0.68) is the push-in START; the camera only moves closer. The safe-area constraint is solved at the push END pose for the union of visible parts. Pick the start fill and the push amount so that union stays inside the safe area through the whole push; shrink the push if needed (still a slow one-direction push-in). Only hide a context part for a whole angle block, never per beat. A plan check fails if any part's visibility changes at a cut inside the same angle block, except the focus part's state animation.
- Every part with opacity above ~0.05 must sit inside the safe area, or it is hidden for the whole block. The framer first tries to keep dimmed context (a pack above a board) fully in-frame while the focus stays at fill >= 0.68; if both constraints cannot be met even at the minimum push, the overflowing context is hidden on every beat in the block.
- No camera or object rotation inside a shot except authored explode translations. Camera motion is verified analytically from the planned path plus camera_render_matches_plan for every beat. The image cross-check uses a similarity fit (feature matching / optical flow) or log-polar phase correlation that holds under scale and perspective — not silhouette PCA, which fakes rotation on a perspective push of a symmetric cylinder cluster. The image check fails only when that estimator reads more than 1°.
- A focus beat must be shot from the angle where its focus part is the largest unoccluded part, computed before render. A board under the stack cannot stay on a top view: return that isolate to front and slide the board out as the hero (fill >= 0.65, readable traces), with the pack dimmed behind it. front -> top[cells, heat] -> front[pcm, loop] is still one excursion.
- In every isolate beat, non-focus visible parts must have lower local contrast than the focus. A pre-render still auto-tunes context materials (desaturate, lift toward the cream background, lower opacity) until focus contrast is at least 1.2× ghost contrast; if that cannot be met, hide the context for the whole angle block. The hero's own anti-aliased cream-blend rim is not context. Encoded isolate frames keep the same dominance check.
- Clamp every part-state keyframe track to the beat that owns its active keys at plan-compile time. Force rest at both the owning beat u0 and u1 so the previous shot's last frame and this shot's first frame match (no pre-warm at the cut). Sample encoded beat starts one frame after the shared cut.
- The last reassembled shot must match the first frame. The loop end pose is always the framer `hook_camera` (same pose as hook frame 0), computed in the plan independent of which renderer made the hook. A plan check fails if the loop's last pose is not `hook_camera` or if that pose leaves the assembled pack outside the safe fill area.
- Each library model declares a `category`. The plan fails if a focus part's model category does not match the caption subject (caption "A protection board" requires category `bms`, not a generic `pcb`).
- No part's opacity or visibility may change by more than ~0.15 per encoded frame. A shell turns translucent over at least 0.8 s and only then translates; the encoded gate flags a product-mask occupancy jump above ~15%.
- Parts declared attached (nickel strips on cell tops, components on a board) must touch within 0.3 mm at model-load and assembly time. Hovering busbars fail the plan.
- Heat is emission on the visible cell body (wrapper and cap meshes), plus a dim point light that only tints neighbors — not a blown-out light or a 2D additive halo. Cream outside the dilated product bbox must stay within ΔE ~ 4 of cream; the hot-cell region may not exceed 2% clipped-white pixels. Keep tone mapping on.
- Heat is judged by story intent, not raw frame area: measure on visible-cell pixels (an ID/mask of the hot cell, not a disk grown through neighbors or the tray). At heat mid at least 60% of those visible pixels must be emissive, and by heat end at least one neighbor cell must show a warm tint. Keep the no-clip and cream ΔE gates. Emissive area must ramp continuously — a one-frame pop to flat white/orange fails. Appearance scales with keyed emit; do not binary-threshold heat or overlay alive-breath on cells during a heat beat.
- Cell caps are a metal can with a + terminal ring, crimp bead, and shrink-wrap lip — not a tiled roughness-noise texture. A cells_focus frame whose cap interiors look like TV static fails. Stamped vents, lettering, and crimp rings on a licensed cap are structured metal, not static.
- Prefer a licensed glTF from the model library (GLTFLoader, assets/models/<slug>/) over a new procedural mesh. Credit CC-BY authors in the YouTube description without raw URLs.
- Library models normalize on load: +Y up, bbox centered at the origin, uniform scale to the declared real-world millimetres, principal axes snapped to XYZ. Thin boards snap in-plane yaw to the visual min-area rectangle (3D/2D covariance is degenerate on a near-square and would leave Sketchfab yaw in the mesh). Record up/front/size in a per-model manifest.
- The product's principal edges must be axis-aligned to the frame (dominant hull edge within ±3° of 0/90) in every shot unless the plan sets an explicit in-plane rotation (`camera.inplane_deg` or `allow_inplane_rotation`).
- Angle presets (front, top, side, 45°) are defined in the product's normalized frame (front axis + up axis from the posed root / manifest). `front` is azimuth 0; `top` looks straight down with image-up along the product's front/back axis. Exploded parts may translate but must not pick up yaw unless the plan authors it. A pre-render check projects the focus part's principal axes through the planned camera and fails the plan if any shot is more than 3° off 0/90 without an authored in-plane angle. The encoded edge gate remains the image-space cross-check.
- The Blender hook loads the same assembly geometry as the video: export the Three.js hook pose to `assembly_hook.glb` and import that into Blender (follow the file into the pen-look cache; do not rebuild from JSON parts against the framer camera). Undo Blender's glTF Y-up conversion so the projected bbox matches Three.js within ±0.03 fill on the same pose. Keep the 180s budget and fall back to the Three.js hook on any failure.
- One framer computes the hook camera at fill aim 0.72. Blender consumes exactly that exported camera (position, target, FOV, vertical 36 mm sensor fit for 9:16). A pre-render check fails if Blender's camera does not equal the framer's camera. A post-hook-render fill check runs on the still before any encode.
- Annotation and decoration objects declare their owning beat(s) and are hidden outside them (explode guides only in `shell_fade`). Exclude declared annotations from the product bbox. Visible annotations must stay clear of the caption band. The plan check fails if any object is visible outside its declared beats.
- Contact shadows must be a smooth blur, never a grainy dithered speckle. A background-region noise check fails a noisy cream void.
- Clear stale per-shot files in a reused encoded-motion work directory at the start of every run.
