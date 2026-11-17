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

## Real opening (HS Signal, locked) — `opening_real`

0.0 – ~1.0 s shows a **real photo/still of the everyday moment** (e.g. a hand
holding a fuel nozzle in a car filler), registered to the 2D world; at `t1`
the teal scan line peels it top → bottom into the same-framing cutaway.

```json
"opening_real": {
  "media": "assets/real/<topic>/<file>.jpg",   // null + "pending" while not sourced
  "license": "CC0 1.0", "url": "https://…", "author": "…",
  "crop": [x0, y0, x1, y1], "flip": false,
  "anchors": [[[px, py], [wx, wy]], …],       // >= 3, photo px (before flip) <-> world
  "t1": 1.0, "max_resid_w": 0.015
}
```

* Map photo → world = least-squares similarity (scale/rotation/translation);
  `flat2d/real_open.py`. The renderer draws the photo with the frame's camera
  pose (it creeps with the world), clipped to the stage lens; the plan marks
  `frames[i].real` = peel progress (0 = full photo).
* Gates (`flat2d/gates.py::_real_gates`, all → needs_human):
  `opening real missing` (style requires it; preview with `media: null` only
  warns, a final render fails), `not at frame 0`, `misaligned <resid> > 0.015 W`
  (anchor residual at the peel), `coverage gap` (photo must fill the visible
  lens), `license/url missing`, and after render `not visible at frame 0`
  (frame 0 must differ from the 2D-only render, mean diff ≥ 12).
* Sourcing order: CC0 / no-login / no-key (Wikimedia Commons, Pexels, Pixabay);
  record license + URL in `assets/real/LICENSES.csv`. A 3/4-perspective photo
  will not register to a true side-view cutaway (Commons "Gas Nozzle
  (14319856710)", CC BY 2.0, measured 0.070 W residual) — then request a
  photoreal still generated to the 2D reference framing.
* Authoring: the hook's first `cam_keys` pose must be the photo framing and
  hold (creep) until `t1 + scan` before diving to the cause.

### Fitting the 2D to the photo (camera key from the photo)

* `cam_keys` entries `[t, "opening_real", zoom_mul?]` derive the camera pose
  from the photo fit (`real_open.opening_pose`): the photo's real-content
  `crop` (letterbox removed) covers the visible stage lens, centred on
  `focus_px`. The photo is never warped; the 2D is fitted to it.
* Anchors carry a name and role: `"key"` (object being peeled, fitted and
  gated) or `"ref"` (context such as the filler face, reported only). The
  gate lists every failing key anchor with its residual.
* `"fit": "scale_translate"` keeps the photo upright (pure camera fit);
  `"similarity"` also rotates the photo.
* `loop_back` (default on): the last scan duration re-covers the 2D with the
  photo, so the last frame equals frame 0.
* Camera keys use a monotone (Fritsch-Carlson limited) Hermite: no zoom
  overshoot between a slow hold key and a fast dive key.
* Dissolve-assisted wipe: not enabled. A principled bound would be ~1/3 of
  the object's body thickness (crossfaded contours inside the object read as
  a morph, about 0.045 W here); hs_102's generated photo exceeds even that (0.069 W).
