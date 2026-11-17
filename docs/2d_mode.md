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

### review_1117e — hs_103 cutaway chain, hs_104 thermal art, hs_102 labels/hand

* **hs_103 `part snap 0.674`** root cause: the radio-wave fronts (`w1..w3`)
  reset from full size to 0 with a `step` key while `burst` was still 1, i.e.
  a 0.674 W jump in one frame. The reset now lands at 11.9 s where the burst
  has already faded to 0 (invisible), and the fronts grow continuously until
  then. `wv` gates the fronts to the payoff, so the 2.4x camera-beat zoom no
  longer turns the 12 world-unit stroke into a 31 px blob.
* **hs_103 structure**: the three chain nodes were a grey disc, a grey disc
  and a hatched square, and the detector stayed visible in every beat, so each
  shot framed the whole chain (no node above ~150 px). The chain is now one
  vertical cutaway column under the detector's left side — camera module
  (lens barrel, glass, iris, sensor window, chips, ribbon, LED) → AI module
  (opened case, SoC package with pin rows, die, RAM, fins, power header) →
  answer tablet (panel + card + check, opened side with board/battery) — and
  parts belong to per-beat groups `d`/`c`/`a`/`s`, so each middle beat cuts to
  a real close-up (0.78 fill, 4x detail) exactly like hs_104's cam/cut/rfd.
  `tools/upgrade_hs103_structure.py` rebuilds it; `tools/hs103_story_pass.py`
  owns the group tracks.
* **hs_104 thermal view**: heat is drawn as clipped isotherms (Sutherland-
  Hodgman against the body silhouette, so no halo floats on the screen's
  black background) stepping from violet to key red, with a hot core, a
  tracking box, a sensor raster, a temperature scale bar, a cool rim, a REC
  dot and a proper alert tag. `tools/upgrade_hs104_thermal.py`.
* **hs_102 hand**: the traced hand outline returned 0.5 s *before* the reverse
  wipe, drawing the photo's hand over the 2D nozzle as a loose scribble. It
  now arrives with the covering photo (`flat2d/camera2d.py`).
* **audio**: with no CC0 foley library on a bare box the mixes were thin
  (hs_102 third 3 -2.1 LU, hs_103 middle third -1.67 LU). Both are rebalanced
  at story level (drone -14 dB, beds trimmed) and now sit inside
  `audio_richness` on synth only; `overlay_qc/compose.py::probe` falls back to
  PyAV when the box has no `ffprobe`.
* **review**: `tools/hs_rubric.py` scores the 7-item owner rubric from the
  render's own gates plus an independent PyAV decode; `tools/hs_all3_sheet.py`
  writes the 3-episode sheet. All three episodes: `qa.pass True`, 1080x1920,
  30 fps, -14.3 LUFS, loop seam 1.1/255, bottom band clean, rubric 10/10.
