# Explode / assemble engine

Find an existing commercially reusable 3D model, then turn it into a Hidden Systems-style
assembled → explode → hold → reassemble Shorts clip (cream studio, 9:16, no captions).

The Routinizer render watcher is unchanged. This pair of tools sits *in front* of an
episode: pick a model, preview the motion, then author the storyboard as usual.

## Model finder

```bash
python3 tools/model_finder.py "ballpoint pen"
python3 tools/model_finder.py "padlock" --download --inspect --limit 12
python3 tools/model_finder.py inspect path/to/model.glb
```

Writes `assets/models/<product>/candidates.json`. Each row has source URL, licence,
author, credit line, and a score (separate named parts, polycount, materials,
assembly/internals hints, licence).

| Source | Search | Download |
|---|---|---|
| Sketchfab Data API | no token | needs `SKETCHFAB_API_TOKEN` |
| Poly Haven models | no token, all CC0 | no token |
| NASA 3D Resources (GitHub) | no token, public domain | no token (skip Git LFS pointers and files > 200 MB) |
| Wikimedia Commons (`filetype:3d`) | no token | no token |
| Smithsonian 3D / Open Access | recorded if the keyless API 403s | not signed up here |

Licence filter: **CC0** and **CC-BY** only (plus NASA / Commons public domain, treated
like CC0). CC-BY needs the recorded `credit_line` in the video description.
Rejected: NC, ND, SA, editorial, Sketchfab Standard.

`--download` fetches anything that is publicly fetchable. Sketchfab is skipped
without a token (the finder never creates an account). `--inspect` imports
glTF / GLB / FBX / OBJ / STL in Blender and rewrites `part_count`, names and
bounding boxes from the real objects.

Downloaded meshes are gitignored; the candidates JSON is tracked.

## Explode engine

Runs via the repo's bpy module (or `blender -b -P`):

```bash
python3 tools/explode_engine.py -- model=shotlib/objects/ballpoint_pen.json out=out/engine_test preview=1
python3 tools/explode_engine.py -- model=assets/models/padlock/foo.glb axis=z outline=1 working=auto
python3 tools/explode_engine.py -- builtin=padlock out=out/engine_test preview=1
```

`preview=1` forces a cheap look: Eevee, 360×640, 15 fps, 4 samples, 2 threads.
A full Shorts frame is `width=1080 height=1920 fps=30`.

What it does:

1. Import a multi-object file, a shotlib assembly JSON (`cyl` / `lathe` / `helix` /
   `box` / `sphere` / `torus` / `extrude` / `poly` / `gear` / `array`), or a
   `builtin=pen|padlock|gears` stand-in.
2. Normalise scale and stand the longest (or requested) axis up so the assembly
   fits a 9:16 frame.
3. Compute explode vectors radially from the centroid, biased along the primary
   axis, staggered by part size (or `stagger=axis`).
4. Animate assembled → explode → hold → reassemble with eased motion. An optional
   working-motion beat calls the mechanism library.
5. House look: cream world `(0.90, 0.865, 0.80)`, studio key/fill/rim, material
   fallback (steel / brass / teal / chrome), optional thin ink outline (solidify).
   Fixed camera, no shake, no boxed labels, no captions.
6. Write `preview.mp4`, `stills_contact_sheet.jpg` and `report.json`.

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

`working=none` drops the last beat. `working=auto` picks spring / gear / ratchet /
hinge / pin-tumbler from part names.

## Mechanism library (`tools/mechanisms/`)

| Module | Build | Working motion |
|---|---|---|
| `spring` | coil (curve + bevel) | compress / extend on Z |
| `gear` | spur pair | inverse-ratio mesh rotation |
| `ratchet` | wheel + pawl | stepped clicks, pawl dip |
| `hinge` | two leaves + pin | swing and return |
| `pin_tumbler` | key pins, drivers, springs | lift splits onto the shear line |

The engine calls these for the working-motion beat. Episode builders can import
them the same way to reuse a spring or pin stack across Shorts.

## House constraints this does *not* handle

- Narration, TTS, captions, or the Routinizer READY/HOLD gate
- Likeness / logo stripping (filter candidates yourself)
- Auto-dubbing and playlist placement

After a preview looks right, keep using the existing storyboard + object JSON
flow so Routinizer can render the real episode.
