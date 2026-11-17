# Hidden Systems 2D cross-section mode (owner decision 2026-11-17)

Default format: 2D cross-section explainers. 3D only when a good free model exists
and depth is essential.

## One episode = one story.json + one vector part file

    stories/<id>.json            "mode": "2d", "style": "brand/hs2d_signature.json"
    assets/2d/<topic>/parts.json vector parts (format hs_parts2d_v1)

Run exactly like the 3D stories (same self-fix loop, gates, flags):

    python3 tools/finish_episode.py <id> --preview --no-upload --no-telegram --no-wait [--keep-frames]
    python3 tools/finish_episode.py <id> --plan-only        # gates only, no render (~0.3 s)

## Locked signature look: "HS Signal" (brand/hs2d_signature.json)

- Ink-blue blueprint ground, world-locked grid that moves with the camera, static paper grain.
- Ivory line art at ONE screen-space weight (never scales with zoom).
- Cut faces graphite + ivory 45-degree hatch; moving parts brushed steel.
- Exactly ONE signal-red KEY part (the principle). It glows and pings when it acts.
- Energy colours glow: amber = working fluid/force, cyan = air/signal, violet = vacuum/absence.
- Stage lens: everything sits inside a soft circle whose bottom is the bottom-band line
  (the product can never enter the bottom 15 %). Detail beats ("frame") shrink it into a
  ringed magnifier.
- Signature transition: a cyan scan line sweeps the subject at each beat start; the new
  state is revealed behind it (state resets hide behind the wipe).
- Labels: dark pill, ivory mono uppercase, amber leader (overlay_qc, styled from the file).

Change the look only with owner approval; every episode reads it from this file.

## Part file (flat2d/scene.py)

- kinds: path (mini-SVG M L H V C Q Z), rect (+r), circle, tube (centre-line + width
  + offset), spring (p0 fixed, p1 follows moves).
- styles: cut, cavity, fluid (fuel/air/vacuum colour, optional colour mix by var),
  metal, rubber, key, vessel, line; "stroke" = world-width stroke.
- animation: "move" [{var, base, dx, dy, rot, pivot}], "morph" {var, path},
  "opacity" {var, lo, hi}, "clip_below_var" (liquid level), "surface".
- flows: particles on a path, "rate_var", "speed" (world/s at hook zoom - on-screen
  speed is kept constant across zooms), "hide_below_var".

## Story (2D keys)

- "tracks": {var: [[t, value, ease], ...]}; equal t = instant step (put steps at a beat
  start, the scan wipe hides them). eases: snap, smootherstep, linear, step.
- beats: "frame" (world box, detail lens) or "focus" (part ids); "label": {"text", "at"}.
- "principle": {"parts": [...], "hook_event_t": s}; "pings": [{t, at, color}].
- The last beat creeps INTO the frame-0 pose; tracks must end in the frame-0 state.

## 2D gates (flat2d/gates.py) -> fix rules (tools/episode_fix_rules.py)

| gate | rule |
|---|---|
| principle part small at frame 0 | story_closer (hook) |
| principle part offscreen / lens clipping focus | story_farther |
| principle hidden / hook event late / loop state mismatch | needs_human (authoring) |
| flow motion low / flow strobe | flow_faster / flow_slower |
| stroke thin (< 1.25 px) | line_thicker |
| aliasing (edge AA ratio < 0.18, measured pre-JPEG) | supersample_up |

Plus all existing story gates (occupancy, bottom band, product bottom band, jolts,
frozen, labels, loudness, true peak, loop seam, encode).
