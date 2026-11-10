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
- Shots in the block share that base camera; only a constant push-in is added, capped so the end frame still fits and every shot stays at fill ≥ 0.65.
- No stacked translucent ghosts: non-focus parts slide out of frame or fade to 0. A PCM/BMS isolate keeps the cell module as dimmed but opaque context so the board reads large.
- No camera or object rotation inside a shot except authored explode translations. Encoded motion is measured on a reference part that stays visible (base/rail), not the changing silhouette.
- The last reassembled shot must match the first frame (reverse the Blender hook 2D push, or the matching start crop).
- Heat is detected as yellow-white and orange-red emissive; the heat beat must actually glow.
- Clear stale per-shot files in a reused encoded-motion work directory at the start of every run.
