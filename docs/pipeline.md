# Hidden Systems pipeline (modular, unattended)

Topic in, READY mp4 plus upload metadata out. It follows the structure GlobeFlip proved out (read-only study, nothing in GlobeFlip was changed):

- per-step file contracts;
- an input hash per step;
- run status `done / retry / failed`;
- a capped number of attempts;
- one alert per reason;
- the shared box load gate;
- an uploader that refuses unless the channel matches.

```
 episodes/<ep>.json  (topic, mechanism, asset_dir, publish_at_kst)
        │
        ▼
 ┌──────────────┐  story_request.json ─► (AI writes story)      PAUSED: 1 wake "needs story"
 │1 topic_story │  validates claims→sources(url,quote), principle, beats
 └──────┬───────┘
        ▼ stories/<ep>.json
 ┌──────────────┐  opening_request.json (exact prompt + pose spec + CC0 candidates)
 │2 real_opening│  ─► human/AI supplies photo, or episode.opening_cc0 → curl + LICENSES.csv
 └──────┬───────┘                                              PAUSED: 1 wake "needs opening photo"
        ▼ assets/real/<photo> (gitignored, mirrored to backups store, auto-restored)
 ┌──────────────┐  silhouette mask → outline (DP, hand-occluded spans hull-bridged)
 │3 trace_2d    │  → auto anchors → internals from templates/<mechanism>.py
 └──────┬───────┘  gate: body edge fit p90 ≤ 1.5 %W, ≥ 90 % within   PAUSED: "needs trace hints"
        ▼ assets/2d/<x>/parts.json + trace_report.json, story.opening_real anchors
 ┌──────────────┐  ◄────────────── overrides.json ───────────────┐
 │4 render      │  preview 540 → (qc pass) → final 1080           │  DEFERRED if box busy
 └──────┬───────┘  rz_loadgate check, never queued, nice 19       │  (no wait, no wake)
        ▼ runs/<ep>/render_<stage>.json + mp4                     │
 ┌──────────────┐  existing gates; fail → episode_fix_rules ──────┘  max 3 fixes
 │5 qc          │  no rule / needs_human / exhausted → FAILED: 1 wake
 └──────┬───────┘
        ▼ out/<ep>/READY.json (qa_pass) + publish/<ep>.json
 ┌──────────────┐  publish.enabled=false → "disabled" (no token read, no network)
 │6 publish     │  enabled → tools/youtube_upload.py --confirm-upload: private + publishAt,
 └──────────────┘  channel UCVmFq5azypW651i7pZJdcUg only, refuses to upload twice, no thumbnails
```

## Running it

```
python3 -m hs_pipeline.run <ep>                  # resume where it stopped (idempotent)
python3 -m hs_pipeline.run --all                 # every episode, each independent
python3 -m hs_pipeline.run <ep> --module trace_2d [--force]   # one module alone
python3 -m hs_pipeline.run <ep> --preview-only   # stop after the 540 preview passes
python3 -m hs_pipeline.run --all --status
```

A cron or routine tick can simply call `--all`.

- A paused episode does not run again until its inputs change.
- A deferred episode retries on the next tick.
- Nothing ever waits in a queue.

## The status contract (`runs/<ep>/<module>.status.json`)

Each status file holds these fields: `state`, `input_hash` (sha of the input files, the module version and its extra settings), `attempts`, `outputs`, `why`, `needs {who, what, request}`, `wake` and `t`.

| state | meaning | wake |
|---|---|---|
| done | outputs are valid for this input hash; a re-run is a no-op | no |
| paused | waiting on outside input (story, photo, hints); it stays paused until the inputs change | once per reason |
| deferred | box busy; the render was not queued | no |
| retry | recoverable; after `max_attempts` (3) it becomes failed | no |
| failed | unrecoverable; a fix is needed | once per reason |
| disabled | publish is turned off by config | no |

`runs/<ep>/pipeline.status.json` summarizes the episode: its state, the trail of module results and what it needs.

Wakes are appended to `runs/wakes.jsonl` and, when `wake.ai_queue` is on, to the Hidden Systems AI queue, deduplicated by `hidden:<ep>:<module>:<reason-hash>`.

`runs/` is gitignored. Generated assets that are gitignored (the photo, READY mp4) are mirrored to the backups store, and the opening photo is restored from there automatically.

## Configuration (`hs_pipeline/config.json`)

- `publish.enabled: false` stays off until the owner has checked the quality. Only the owner's explicit yes turns it on.
- `render.no_wait: true` and `render.nice: 19`.
- `qc.max_fix_iter: 3` and `max_attempts: 3`.
- `opening.cc0_search` runs an anonymous Openverse search (no key), limited to CC0 and public-domain images.

## What still needs a human or the AI, per episode

| step | who | why |
|---|---|---|
| story and sourced facts | AI | authoring; the module only validates it mechanically |
| opening photo | human/AI | generated from the exact prompt in `opening_request.json`, or a CC0 pick (a pose match is a judgement call) |
| trace hints (`templates.REQUIRED_HINTS`) | AI | features the automatic measure cannot be trusted for (nozzle: the hose joint, where the metal ferrule and guard merge in the mask) |
| a new mechanism | AI | one template per mechanism (`measure` + `build` + prompt/pose spec) |
| QC failures with no rule | AI | a root-cause fix in the engine or story; gates are never loosened |
| turning publish on | owner | quality sign-off |

## Real opening, 2D derived from the photo (v3)

The photo defines world coordinates: `world = s·photo_px + t`. Because the housing outline is traced from the photo mask and the template places the internals, the key-anchor residual is about 0 by construction.

That residual therefore proves nothing on its own. The independent check is `trace_2d.outline_fit`: every sample of the drawn body outline is compared with the nearest silhouette edge of the photo mask, in units of W. Two kinds of sample are excluded, each with its reason recorded:

- samples next to a hand (the edge is hidden);
- samples with dark housing on both sides (an interior seam, so the mask has no edge there).

For hs_102 the body scores p90 0.7 %W, with 97 % of samples within 1.5 %W. The guard scores p90 1.8 %W; it is stylised and is reported but not gated.

The plan gate `opening real edge misfit` enforces this check, and `edge fit missing` fails any 2D derived from a photo that has no independent check.

**Sharpness at 1080.** The 720 px photo is shown at 2.09× its native size.

- A bicubic affine at that scale smears edges: Laplacian energy is 53 against the native 603 / 2.09² ≈ 138.
- The renderer therefore resamples the photo once with Lanczos to the on-screen scale (k quantised to 0.25, capped at 3×), then applies UnsharpMask(r = 0.6k, 60 %, threshold 2). Laplacian energy rises to 95, with no visible halos.
- Below 1.25× magnification the photo is used as is.

**Smooth traced outlines.** The traced body outline is no longer simplified to a polygon.

- The top profile is fitted with a C2 smoothing spline. The smoothing budget is s = n·(0.6 px)², which removes pixel quantisation but keeps the neck concavity.
- The front and underside run through the measured points as a centripetal Catmull-Rom curve.
- Each corner-to-corner run is resampled at a resolution-aware world step: 3 px at the episode's max zoom on the final width (0.46 world units for zoom 6 at 1080).
- The object's real sharp edges (back top/bottom, collar step, spout exit) are declared as `corners` in the part.

The gate `outline faceted` checks traced parts at max zoom on the final width and is exempt only at declared corners:

| check | limit |
|---|---|
| segment length wherever the outline bends > 1° | ≤ 6 px |
| radius of curvature, over a ~3 px window | ≥ 4 px |

hs_102 scores 3.1 px and 9.0 px; the old polygon outline had 1900 px facets. The body edge fit remains p90 0.63 %W.


## HS shorts formula

Every episode is held to the formula in `brand/hs_formula.json` (hook in 0–1 s with a question, re-hook <= 3 s, <= 4 shots of single pushes, payoff by 75 %, 12–18 s, loop, text and title rules). Gates and sources: [hs_formula.md](hs_formula.md).
