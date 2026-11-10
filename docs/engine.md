# Explode / assemble engine

Hidden Systems ships **our own** parametric products. Generators in `tools/obj_*.py`
write reusable shotlib JSON under `shotlib/objects/`. The explode engine loads those
assemblies into a cream 9:16 studio and plays in-use hook → ghost explode → hold → reassemble
(plus a working-motion zoom that loops back to the opening). External catalogs are used only as shape and
dimension *references* — never as the published mesh.

The Routinizer render watcher is unchanged. These tools sit in front of an episode:
refresh or preview one of our objects, then author the storyboard as usual.

## Our product library (primary path)

| Product | Generator | Shipped asset |
|---|---|---|
| pen | `tools/obj_ballpoint_pen.py` | `shotlib/objects/ballpoint_pen.json` |
| pencil | `tools/obj_pencil.py` | `shotlib/objects/pencil.json` |
| padlock | `tools/obj_padlock.py` | `shotlib/objects/padlock.json` |
| zipper | `tools/obj_zipper.py` | `shotlib/objects/zipper.json` |
| watch | `tools/obj_watch.py` | `shotlib/objects/watch.json` |

The index lives in `tools/product_library.json`. Rebuild an object by running its
generator (units are centimetres, axis +Z, tip / bottom at z = 0 unless the file
says otherwise). Part primitives come from `tools/mechanisms/` — springs, gears,
hinges, ratchets, pin tumblers, plus screw / pin / shell / tube / clip / bearing
helpers used to assemble a new product from our own parts.

```bash
python3 tools/obj_pencil.py
python3 tools/obj_zipper.py
python3 tools/obj_watch.py
python3 tools/explode_engine.py -- builtin=watch out=out/engine_test preview=1 stills_only=1
python3 tools/explode_engine.py -- model=shotlib/objects/zipper.json out=out/engine_test preview=1
```

`builtin=pen|pencil|padlock|zipper|watch` resolves to the matching shotlib JSON.
`builtin=gears` still builds a tiny stand-in pair for hook tests.

## Reference finder (lookup only)

```bash
python3 tools/model_finder.py pencil
python3 tools/model_finder.py zipper --limit 12
python3 tools/model_finder.py inspect path/to/reference.glb
```

Writes `assets/models/<product>/candidates.json`. Each row is a **reference**:
source URL, licence, author, credit line, and a score (named parts, polycount,
materials, assembly hints). The payload also records:

- `ours` — the shipped generator + shotlib path for that product
- `source_status` — which catalogs responded without a key
- `policy` — downloads are never the Hidden Systems asset

No API keys or tokens are used anywhere in this path (YouTube upload is the only
pipeline step that needs one, and it is outside these tools).

| Source | Works without a key | Role |
|---|---|---|
| Sketchfab Data API search | yes | discovery / proportions only; downloads need a token and are disabled |
| Poly Haven models | yes (all CC0) | reference; public file URLs |
| NASA 3D Resources (GitHub) | yes (public domain) | reference; skip Git LFS pointers and files > 200 MB |
| Wikimedia Commons (`filetype:3d`) | yes | reference; public file URLs |
| Khronos glTF Sample Assets | yes | reference catalog (rarely product-specific) |
| FreeCAD-library (GitHub raw) | yes | dimension reference; README reachable |
| BOLTS | no (README 404 on the probed path) | skipped |
| Thingiverse | HTML public; API 401 without a key | skipped (downloads typically need a login) |
| Smithsonian Open Access | keyless API 403 | skipped |
| FreeCAD / cadquery CLI | not installed | no STEP conversion |

Licence filter: **CC0** and **CC-BY** only (plus NASA / Commons public domain,
treated like CC0). CC-BY needs the recorded `credit_line` if a still is ever
shown for comparison. Rejected: NC, ND, SA, editorial, Sketchfab Standard.

`--download` may cache a *public* reference mesh for inspection. Sketchfab is
never fetched. Cached files are gitignored and must not replace `shotlib/objects/`.
`--inspect` imports glTF / GLB / FBX / OBJ / STL in Blender and rewrites
`part_count`, names and bounding boxes from the real objects.

## Explode engine

Runs via the repo's bpy module (or `blender -b -P`):

```bash
python3 tools/explode_engine.py -- builtin=pencil out=out/engine_test preview=1 stills_only=1
python3 tools/explode_engine.py -- model=shotlib/objects/ballpoint_pen.json out=out/engine_test preview=1
python3 tools/explode_engine.py -- model=shotlib/objects/watch.json axis=z outline=1 working=auto
```

`preview=1` forces a cheap look: Eevee, 360×640, 15 fps, 4 samples, 2 threads.
`stills_only=1` renders one midpoint frame per beat (the working still is taken
after the camera has pushed in) and writes the contact sheet without encoding a
full mp4. A full Shorts frame is `width=1080 height=1920 fps=30`.

What it does:

1. Load our shotlib assembly (`cyl` / `lathe` / `helix` / `box` / `sphere` /
   `torus` / `extrude` / `poly` / `gear` / `array`), or import a multi-object
   file if you explicitly pass one.
2. Normalise scale and stand the longest (or requested) axis up so the assembly
   fits a 9:16 frame.
3. Default `explode_mode=ghost`: short, mostly-radial travel so parts stay near
   home, plus a semi-transparent outer shell (barrel / case / housing / …).
   `explode_mode=burst` restores the old fly-away.
4. Animate in-use (1.5 s click / key / slider on cream, then a slow push-in) →
   ghost explode → hold → reassemble → working zoom. The last frame matches
   frame 1 (loop). No camera shake.
5. Camera framing keeps the subject near 70% of the frame height and centred
   (the old 0.18·dist X offset was cropping subjects to the left). A working
   beat still pushes in on named mechanism parts, then eases back for the loop.
   `tools/frame_check.py` warns if a still’s subject is under 60% tall.
6. House look: cream world `#F4EFE4` / `(0.957, 0.937, 0.894)`, stronger cooler rim, silver below cream, default small bevels + mild roughness (no scratches/DoF), short-shutter motion blur on explode/reassemble only, named
   materials (brushed steel, chrome, anodized aluminum, ABS, glass, rubber,
   brass — set `"material": "brass"` on a shotlib part), optional thin ink
   outline. No boxed labels, no captions in the engine itself.
7. Write `preview.mp4` (unless `stills_only=1`), `stills_contact_sheet.jpg` and
   `report.json` (includes `frame_fill`).

Storyboard, title, caption and likeness rules that sit *around* the engine are
in `docs/storyboard.md`.

### Beats

Every beat must land in **1.5–4.0 s** (the same window as `tools/beat_check.py`,
±0.05 s). Defaults: in_use 1.5, explode 2.2, hold 1.8, reassemble 2.2,
working 2.0. Override with `beats=1.5,2.2,1.8,2.2,2.0` or a JSON spec:

```json
{
  "axis": "z",
  "beats": {"in_use": 1.5, "explode": 2.2, "hold": 1.8, "reassemble": 2.2, "working": 2.0},
  "working": "spring",
  "explode_mode": "ghost",
  "explode_scale": 0.55,
  "stagger": "size",
  "parts": {"tip": {"explode": [-0.4, -0.1, -0.1]}}
}
```

Pass the file as `spec=path/to/spec.json`. `explode_from=model` (or
`use_model_explode=1`) uses per-part vectors already stored in a shotlib object.

`working=none` drops the last beat. `working=auto` picks slider / gear / spring /
ratchet / hinge / pin-tumbler from part names (`mainspring` is not treated as a
click-pen coil). The same hook also plays during `in_use`.

## Mechanism library (`tools/mechanisms/`)

| Module | Build | Working motion |
|---|---|---|
| `spring` | coil (curve + bevel) | compress / extend on Z |
| `gear` | spur pair | inverse-ratio mesh rotation |
| `ratchet` | wheel + pawl | stepped clicks, pawl dip |
| `hinge` | two leaves + pin | swing and return |
| `pin_tumbler` | key pins, drivers, springs | lift splits onto the shear line |
| `screw` | head + shaft + helix thread (shotlib parts) | — |
| `pin` | cylindrical dowel / axle | — |
| `shell` | outer housing + liner | — |
| `tube` | thin-walled barrel / refill | — |
| `clip` | pocket clip strip | — |
| `bearing` | inner / outer race + ball ring | — |

The engine calls the animated modules for the working-motion beat. Product
generators reuse the part helpers so a new object is assembled from our library
instead of a downloaded mesh.

## House constraints this does *not* handle

- Narration, TTS, and burned-in captions (see `docs/storyboard.md`; caption spec is `keyword_chunks`)
- The Routinizer READY/HOLD gate (likeness is checked by `tools/storyboard_check.py`)
- Likeness / logo stripping on *reference* hits (filter those yourself; they are
  not shipped)
- Auto-dubbing and playlist placement

After a preview looks right, keep using the existing storyboard + object JSON
flow so Routinizer can render the real episode.

## Visible-state block framing

Each angle block uses one camera framed from the union of object states that
are actually visible in the shots of that block. The isolate/focus-dominant
shot sets the scale. A PCM focus keeps the cell module dimmed but opaque
instead of hiding it, so fill stays ≥ 0.65 and in-block encoded cut scale
stays ≤ 1.5×.

Encoded in-plane rotation and scale are measured on a stable reference part
(the dark base/rail), not the whole silhouette. The last shot is a reverse
2D push of the Blender hook still so the first and last frames match.

## Post-render retries

When encoded-frame or QA gates fail, do not retry the same render blindly and do not patch the failing check.

1. Write `out/<episode>/root_cause.md` before any retry. It groups failing checks by shared cause (per-beat framing, opacity stacking, state leak, missing heat) and names the structural fix.
2. Retry only when the next attempt changes something other than the last attempt's parameters.
3. If the same check fails twice, stop, mark the episode `DRAFT`, and keep the root-cause note.

See `AGENTS.md` and `amp.qa.write_root_cause` / `amp.qa.retry_is_allowed`.

