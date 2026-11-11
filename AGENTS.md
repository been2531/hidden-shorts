# Agent rules

Standing rules for anyone (human or agent) changing this repo or rendering an episode.

## When a render fails gates, do not retry blindly

Never re-render the same episode with the same parameters hoping the gates will pass. Do not patch individual gate thresholds, per-beat framing numbers, or other symptoms to clear a check.

1. Before any retry, write `out/<episode>/root_cause.md`. Group the failing checks by their shared cause (for example per-beat framing, opacity stacking, or a state leak) and name the structural engine fix.
2. A retry is allowed only when it changes something other than the last attempt's parameters.
3. If the same check fails twice, stop. Mark the episode `DRAFT` and leave the root-cause note; do not retry again.

The produce loop in `amp/run.py` enforces this through `amp.qa.write_root_cause` and `amp.qa.retry_is_allowed`.

## Engine framing (related)

- One camera per angle block, computed once from the union bounding box of the states that are visible in each shot of that block. The focus-dominant shot sets the scale. Do not include hidden shells or hidden parts in the union.
- Shots in the block share that base camera. The framed pose (fill >= 0.68) is the push-in START; the camera only moves closer, and the end frame must still fit.
- Every part with opacity above ~0.05 must sit inside the safe area, or it is hidden. The framer first tries to keep dimmed context (a pack above a board) fully in-frame while the focus stays at fill >= 0.65; if both constraints cannot be met, the overflowing context fades out or slides off-frame.
- No camera or object rotation inside a shot except authored explode translations. Image rotation and scale are measured on a rigid reference after masking emissive bloom (and other parts that animate in that beat). Camera motion is also checked analytically from the planned path; the image measure is a cross-check with tolerance when the silhouette itself changes.
- A focus beat must be shot from the angle where its focus part is the largest unoccluded part, computed before render. A board under the stack cannot stay on a top view: return that isolate to front and slide the board out as the hero (fill >= 0.65, readable traces), with the pack dimmed behind it. front -> top[cells, heat] -> front[pcm, loop] is still one excursion.
- Clamp every part-state keyframe track to the beat that owns its active keys at plan-compile time. A state cannot outlive its beat. Sample encoded beat starts one frame after the shared cut.
- The last reassembled shot must match the first frame (reverse the Blender hook 2D push, or the matching start crop).
- Heat is detected as yellow-white and orange-red emissive; the heat beat must actually glow.
- Contact shadows must be a smooth blur, never a grainy dithered speckle. A background-region noise check fails a noisy cream void.
- Clear stale per-shot files in a reused encoded-motion work directory at the start of every run.
