# Agent rules

Standing rules for anyone (human or agent) changing this repo or rendering an episode.

## Finishing an episode

`python3 tools/finish_episode.py <ep> [--dry-run]` is the single entrypoint: render, pre/post gates, frame-strip check, `tools/video_review.py`, at most one root-cause-guarded re-render, then (if everything passed) private/scheduled Hidden Systems upload and a short Telegram notify with no paths. Wake/immediate notify only on FAIL. `--dry-run` never uploads or sends Telegram.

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
- The last reassembled shot must match the first frame (reverse the Blender hook 2D push, or the matching start crop).
- Each library model declares a `category`. The plan fails if a focus part's model category does not match the caption subject (caption "A protection board" requires category `bms`, not a generic `pcb`).
- No part's opacity or visibility may change by more than ~0.15 per encoded frame. A shell turns translucent over at least 0.8 s and only then translates; the encoded gate flags a product-mask occupancy jump above ~15%.
- Parts declared attached (nickel strips on cell tops, components on a board) must touch within 0.3 mm at model-load and assembly time. Hovering busbars fail the plan.
- Heat is a capped 3D emissive on the hot cell plus a small point light that colors neighbors — not a 2D additive halo sprite. Cream outside the dilated product bbox must stay within ΔE ~ 4 of cream; the hot-cell region may not exceed 2% clipped-white pixels.
- Heat is judged by story intent, not raw frame area: at heat mid the hot cell's projected area must be at least 60% emissive, and by heat end at least one neighbor cell must show a warm tint. Keep the no-clip and cream ΔE gates. Emissive area must ramp continuously — a one-frame pop to flat white/orange fails. Appearance scales with keyed emit; do not binary-threshold heat or overlay alive-breath on cells during a heat beat.
- Cell caps are a metal can with a + terminal ring, crimp bead, and shrink-wrap lip — not a tiled roughness-noise texture. A cells_focus frame whose cap interiors look like TV static fails. Stamped vents, lettering, and crimp rings on a licensed cap are structured metal, not static.
- Prefer a licensed glTF from the model library (GLTFLoader, assets/models/<slug>/) over a new procedural mesh. Credit CC-BY authors in the YouTube description without raw URLs.
- Library models normalize on load: +Y up, bbox centered at the origin, uniform scale to the declared real-world millimetres, principal axes snapped to XYZ. Thin boards snap in-plane yaw to the visual min-area rectangle (3D/2D covariance is degenerate on a near-square and would leave Sketchfab yaw in the mesh). Record up/front/size in a per-model manifest.
- The product's principal edges must be axis-aligned to the frame (dominant hull edge within ±3° of 0/90) in every shot unless the plan sets an explicit in-plane rotation (`camera.inplane_deg` or `allow_inplane_rotation`).
- Angle presets (front, top, side, 45°) are defined in the product's normalized frame (front axis + up axis from the posed root / manifest). `front` is azimuth 0; `top` looks straight down with image-up along the product's front/back axis. Exploded parts may translate but must not pick up yaw unless the plan authors it. A pre-render check projects the focus part's principal axes through the planned camera and fails the plan if any shot is more than 3° off 0/90 without an authored in-plane angle. The encoded edge gate remains the image-space cross-check.
- The Blender hook loads the same assembly geometry as the video: export the Three.js hook pose to `assembly_hook.glb` and import that into Blender. Keep the 180s budget and fall back to the Three.js hook on any failure.
- One framer computes the hook camera at fill aim 0.72. Blender consumes exactly that exported camera (position, target, FOV, vertical 36 mm sensor fit for 9:16). A pre-render check fails if Blender's camera does not equal the framer's camera. A post-hook-render fill check runs on the still before any encode.
- Annotation and decoration objects declare their owning beat(s) and are hidden outside them (explode guides only in `shell_fade`). Exclude declared annotations from the product bbox. Visible annotations must stay clear of the caption band. The plan check fails if any object is visible outside its declared beats.
- Contact shadows must be a smooth blur, never a grainy dithered speckle. A background-region noise check fails a noisy cream void.
- Clear stale per-shot files in a reused encoded-motion work directory at the start of every run.
