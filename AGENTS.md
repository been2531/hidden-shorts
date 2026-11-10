# Agent rules

Standing rules for anyone (human or agent) changing this repo or rendering an episode.

## When a render fails gates, do not retry blindly

Never re-render the same episode with the same parameters hoping the gates will pass. Do not patch individual gate thresholds, per-beat framing numbers, or other symptoms to clear a check.

1. Before any retry, write `out/<episode>/root_cause.md`. Group the failing checks by their shared cause (for example per-beat framing, opacity stacking, or a state leak) and name the structural engine fix.
2. A retry is allowed only when it changes something other than the last attempt's parameters.
3. If the same check fails twice, stop. Mark the episode `DRAFT` and leave the root-cause note; do not retry again.

The produce loop in `amp/run.py` enforces this through `amp.qa.write_root_cause` and `amp.qa.retry_is_allowed`.

## Engine framing (related)

- One camera per angle block, computed once from the union bounding box of every object state in that block (assembled, exploded translations, authored slides), with a caption-safe margin.
- Shots in the block share that base camera; only a constant push-in is added, capped so the end frame still fits.
- No stacked translucent ghosts: non-focus parts slide out of frame or fade to 0.
- No camera or object rotation inside a shot except authored explode translations.
- Heat is detected as yellow-white and orange-red emissive; the heat beat must actually glow.
