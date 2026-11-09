# Explode / assemble engine

Hidden Systems ships **our own** parametric products. Generators in `tools/obj_*.py`
write reusable shotlib JSON under `shotlib/objects/`. The explode engine loads those
assemblies into a cream 9:16 studio and plays assembled → explode → hold → reassemble
(plus an optional working-motion beat). External catalogs are used only as shape and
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
3. Compute explode vectors radially from the centroid, biased along the primary
   axis, staggered by part size (or `stagger=axis`).
4. Animate assembled → explode → hold → reassemble with eased motion. An optional
   working-motion beat calls the mechanism library (slider travel, gear mesh,
   spring + button, pin tumbler, hinge, ratchet).
5. During the working beat the camera eases from the wide exploded framing in
   onto the named mechanism parts (spring, gear, slider, button, cam, crown,
   hands, …) so the motion is readable, then the clip ends on that close-up.
6. House look: cream world `(0.90, 0.865, 0.80)`, studio key/fill/rim, material
   fallback (steel / brass / teal / chrome), optional thin ink outline (solidify).
   No shake, no boxed labels, no captions.
7. Write `preview.mp4` (unless `stills_only=1`), `stills_contact_sheet.jpg` and
   `report.json`.

### Beats

Every beat must land in **1.5–4.0 s** (the same window as `tools/beat_check.py`,
±0.05 s). Defaults: assembled 1.8, explode 2.2, hold 1.8, reassemble 2.2,
working 2.0. Override with `beats=1.8,2.2,1.8,2.2,2.0` or a JSON spec:

```json
{
  "axis": "z",
  "beats": {"assembled": 1.8, "explode": 2.2, "hold": 1.8, "reassemble": 2.2, "working": 2.0},
  "working": "spring",
  "explode_scale": 1.4,
  "stagger": "size",
  "parts": {"tip": {"explode": [-1.3, -0.4, -0.2]}}
}
```

Pass the file as `spec=path/to/spec.json`. `explode_from=model` (or
`use_model_explode=1`) uses per-part vectors already stored in a shotlib object.

`working=none` drops the last beat. `working=auto` picks slider / gear / spring /
ratchet / hinge / pin-tumbler from part names (`mainspring` is not treated as a
click-pen coil).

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

- Narration, TTS, captions, or the Routinizer READY/HOLD gate
- Likeness / logo stripping on *reference* hits (filter those yourself; they are
  not shipped)
- Auto-dubbing and playlist placement

After a preview looks right, keep using the existing storyboard + object JSON
flow so Routinizer can render the real episode.
