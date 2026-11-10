# Reusing existing 3D models (tokenless, commercial-OK)

Accessed 2026-11-10, 19:20 KST (Asia/Seoul). Every source claim below was checked with a live HTTP request this session. Goal: reuse a high-quality mesh when a licence allows it in a YouTube video, and only build from scratch when nothing usable exists.

Tool: `python3 tools/import_model.py`. Ledger: `assets/third_party/LICENSES.json`. Binaries are gitignored.

## Source verdicts (FACT)

- **Poly Haven** — usable. Public API, no key, unique User-Agent required. Every asset is CC0; commercial use with no attribution. Live catalog (521 models) and 1k glTF downloads confirmed (`api.polyhaven.com/assets?t=models`, `dl.polyhaven.org`). If a product is in this library, take it first. The live API itself asks for a "Powered by Poly Haven" credit when an app surfaces the catalog; the downloaded CC0 files do not.
- **Printables** — usable. Undocumented public GraphQL at `api.printables.com/graphql/` works with no account. Licence IDs: 7 = CC0, 1 = CC-BY (CC-BY-SA / NC / ND rejected). `getDownloadLink` returns a direct `files.printables.com` STL URL; a padlock body STL (93,584 bytes) downloaded with HTTP 200 and no token. Most hits are 3D-printed functional parts, not photoreal product shots. Best for separated-part mechanisms, then we still have to put real materials on them.
- **Smithsonian 3D** — usable for CC0 scans, but not for this product list. `api.si.edu/openaccess` is 403 without a key (`API_KEY_MISSING`). The 3D API `https://3d-api.si.edu/api/v1.0/content/file/search` works without a key. A 2.2 MB stereoscope thumb GLB downloaded with HTTP 200. Searches for watch, floppy, charger, laptop, padlock, USB returned nothing useful; "pencil" and "glasses" hit unrelated specimens (gorilla bones, a stereoscope, Jefferson's desk). Keep for future historical objects, not for these everyday products.
- **NASA 3D Resources** — usable (US government work, public domain), GitHub tree 200 without a key. No consumer-product matches for this list.
- **Wikimedia Commons** — usable when the file is CC0 / CC-BY / public domain (reject SA / NC / ND). `filetype:3d` search works without a key; file URLs are public. What we found is low quality: a grey faceted "Stift", a low-poly "Schloss", a 3dicons.co stylized pencil. The Pilot G2 pen on Commons is CC BY-SA 4.0 — do not use.
- **Sketchfab** — discovery only. Search (`api.sketchfab.com/v3/search`) works without a key and can be filtered to CC0 / CC-BY downloadable models. Official download `GET /v3/models/{uid}/download` returned **401** without a token ("Authentication credentials were not provided."). Do not use unofficial rippers. If we ever want a Sketchfab mesh, the owner would have to approve a user OAuth token; that is out of scope here.
- **Thingiverse** — not usable without a key. API 401 `NO_TOKEN_PROVIDED`. A file-download URL returned 403 and a robots/scraping block.
- **GrabCAD** — not usable here. Library HTML 403 from this box; the site normally needs a login.
- **Objaverse / Hugging Face** — metadata is public (dataset API and README 200, no key). Licences are mixed (many Sketchfab origins). Not a default source for a commercial video unless a specific item is independently verified as CC0 or CC-BY.
- **BlenderKit** — search works without a key and includes a `cc_zero` filter (often Poly Haven mirrors). Downloads are not a tokenless URL: `GET /api/v1/downloads/{uuid}/` returned **403** `Parameter scene_uuid not set`. The official add-on supplies that scene id. Most other hits are BlenderKit `royalty_free`, which is not CC0 or CC-BY — skip. Prefer Poly Haven for the same CC0 models.
- **Kenney** — CC0, "Continue without donating" ZIP, no account (confirmed on kenney.nl/support). Low-poly game packs, not photoreal product teardowns. Not a fit for this channel's bar.
- **Quaternius** — free ZIP packs, no account. Licence (quaternius.com/license.html, QAL): OK inside a finished commercial video, attribution not required, **do not redistribute the raw files** (our cache is gitignored). Also stylized game kits, not a fit for photoreal teardowns.

## Product findings

Quality is 1–5 from official or author preview images opened this session, judged for a Hidden Systems photoreal teardown (materials + likeness), not for 3D printing.

- **Pencil.** Best reusable: Poly Haven *Stationery Supplies* (CC0, glTF, https://polyhaven.com/a/stationery_supplies, 1k pack ~2.0 MB). Import listed nine named objects: `pencil_new_a`, `pencil_new_b`, `pencil_used`, `pencil_old`, `pen_red`, `pen_blue`, `pen_fancy`, `eraser`, `pencilcup` (quality 5 as a set). No dedicated single-pencil CC0 model with separated lead / ferrule / eraser was found. Wikimedia `3dicons.co pencil.stl` (CC0) is a stylized icon (quality 2). Wikimedia `3D-Modell Stift` (CC0) is a faceted grey stick (quality 1). Printables results were almost all holders and cases. Recommendation: reuse the Poly Haven pencil (isolate that object) for a hero, or keep building the parametric pencil when we need a teardown of lead and ferrule.

- **Ballpoint pen.** Best photoreal reusable: the same Poly Haven *Stationery Supplies* set — a black click-style pen and a yellow/blue ballpoint are in the scene (quality 5 as exteriors, parts not a click mechanism). Best mechanism: Printables *Ballpoint pen's click mechanism (Latch mechanism V3)* (CC0, 10 STLs, https://www.printables.com/model/695673-ballpoint-pens-click-mechanism-latch-mechanism-v3) — a cutaway latch, quality 3 as a mechanism, 2 as a finished pen. Printables *Ballpoint Pen* (CC-BY, Tip + Shaft only, https://www.printables.com/model/166969-ballpoint-pen) is a crude printed barrel (quality 2). Sketchfab has much better retractable pens (e.g. "Retractable ballpoint pen(click pen)", CC-BY) but they need a token to download. Recommendation: reuse Poly Haven for the hero shell; keep our parametric click-pen for the teardown, or borrow the CC0 latch as a proportion reference, not as the published look.

- **Padlock.** Best mechanism: Printables *Cutaway pin tumbler lock (easy print, no supports)* (CC0, 14 separate STLs: housing, bible, plug, key, pins, tensioner, https://www.printables.com/model/975759-cutaway-pin-tumbler-lock-easy-print-no-supports). Preview is a colourful 3D print (quality 3 mechanism / 2 photoreal). Best lock-shaped assembly: Printables *Combination Padlock* (CC-BY, 11 STLs, credit BCaron_901356, https://www.printables.com/model/490983-combination-padlock), a working combo lock (quality 3). Wikimedia *Schloss 20230620* (CC0) is a single low-poly body (quality 1). No photoreal CC0 padlock with a pin tumbler was found. Recommendation: reuse the CC0 cutaway for the pin-tumbler episode (hs_014 is already built — do not touch it), after swapping print plastic for metal materials. For a closed hero, build or re-shade; do not ship the FDM look.

- **Zipper.** Best reusable: Printables *Printable Zipper* (CC-BY, 7 files including slider body / hook / tab, chain lengths, and a STEP, credit on the model page, https://www.printables.com/model/955749-printable-zipper). Preview shows a chunky printed zipper that actually zips (quality 3 mechanism / 2 cloth-zipper likeness). Other Printables hits were zipper pulls only. Recommendation: reuse the CC-BY slider + teeth as the assembly, retopologize or re-materialize for cloth/metal, and credit the author in the description.

- **Mechanical watch.** Best photoreal exterior: Poly Haven *Vintage Pocket Watch* (CC0, glTF, 4,200 tris, https://polyhaven.com/a/vintage_pocket_watch, 1k pack ~2.0 MB) — engraved brass, glass, quality 5. *Pocket Watch* (CC0, https://polyhaven.com/a/pocket_watch, quality 5) is a plainer polished case. Both are exteriors; the faces carry fictional names ("AVVENTURA", "Lorox") that we should hide or replace. *Digital Wrist Watch* (CC0, https://polyhaven.com/a/digital_wrist_watch, quality 5) is a Casio-like quartz watch, not a mechanical movement, and is close to a well-known trade dress — do not use it as a "mechanical watch." Best mechanism: Printables *Watch movement - Going train & Motion work* (CC-BY, 7 STLs, https://www.printables.com/model/1818119-watch-movement-going-train-motion-work) is a blue printed gear train in a frame (quality 3 as a clock train, not a wristwatch movement). Recommendation: reuse a Poly Haven pocket-watch shell for the hero (cover the logo), and either keep our parametric movement or use the CC-BY gear train as a parts reference.

- **USB-C charger.** No good reusable model. Printables is almost all stands, wraps and mounts. The only product-shaped hit, *20W Apple USB-C charger Basic Model* (CC0, body only as 3MF/STEP, https://www.printables.com/model/458573-20w-apple-usb-c-charger-basic-model), is an Apple brick — trade dress, no internals. Recommendation: keep building our own generic charger (hs_019 is already in progress — this research does not touch that work).

- **Floppy disk.** Best separated parts: Printables *Miniature 3.5" Floppy Disk* (CC-BY, 16 files including shutter front/back, hub, base variants, https://www.printables.com/model/1049404-miniature-35-floppy-disk). It is a jewellery-scale print (quality 3). Better full-size look, fewer parts: *3.5" Floppy Disk* (CC-BY, 2 STLs, 1,218 downloads, https://www.printables.com/model/510115-35-floppy-disk), a printed disk with a silver shutter and hub (quality 3–4 as a shell). No photoreal CC0 floppy with a liner, disk and shutter as separate objects was found. Recommendation: reuse the CC-BY multi-part miniature as a parts breakdown (credit the author), then re-shade; or keep our own floppy if likeness against a real 3.5" disk still fails. Do not touch the hs_020 work in progress.

- **E-bike battery.** No photoreal pack. Closest: Printables *36v 10s4p 18650 battery pack for ebike with no welding connection* (CC0, 6 files, https://www.printables.com/model/1387432-36v-10s4p-18650-battery-pack-for-ebike-with-no-wel) — a printed cell holder wrapping real 18650s (quality 3 as a cell layout, 2 as a finished Hailong-style pack). Other hits are mounts and radio packs. Recommendation: reuse only as a cell-spacing reference; keep building the pack shell and BMS. Do not touch the hs_021 work in progress.

- **Smart glasses.** No reusable Ray-Ban-Meta-level model. Poly Haven *Round Spectacles* (CC0, https://polyhaven.com/a/round_spectacles, quality 5 as vintage round glasses) is the wrong silhouette. Printables *Vuzix Blade Smart Glasses* (CC0, STL + frames, https://www.printables.com/model/977841-vuzix-blade-smart-glasses) is a decent looking sport frame with a "VUZIX" mark (quality 4 as that product, 1 as a Wayfarer). Recommendation: keep building our own Wayfarer (hs_018 is in progress — this research does not touch that work). Do not drop a Vuzix mesh into that episode.

- **Power bank.** No photoreal commercial pack. Printables *Fast charging power bank* (CC0, 11 STLs, https://www.printables.com/model/41230-fast-charging-power-bank) is a printed brown shell with an LED window, box/lid size variants rather than cells + BMS (quality 3 as a shell, 2 as a teardown). Other hits are DIY 18650 cases. Recommendation: reuse a CC0 case only if we re-shade it and add our own cells and board; otherwise keep the parametric pack already used for hs_016 (READY — do not touch).

- **MacBook.** No reusable MacBook. Poly Haven *Classic Laptop* (CC0, https://polyhaven.com/a/classic_laptop, quality 5) is a 1990s beige trackball notebook, not a unibody MacBook. Printables results were stands, covers and docks. Wikimedia *Cube Diorama – Laptop* (CC0) is a toy-scale diorama piece. Recommendation: keep our own laptop. Do not substitute the beige classic laptop in hs_017 (READY — do not touch).

- **Elevator (hs_002, still DRAFT).** No usable model. Printables hits were a doll-house lift, a Warhammer lift, and unrelated "elevator" hardware. Recommendation: keep building.

Bonus, not asked for but worth parking: Poly Haven *Measuring Tape 01* (CC0, https://polyhaven.com/a/measuring_tape_01, quality 5) and *Vintage Stapler* (CC0, https://polyhaven.com/a/vintage_stapler, quality 5, the staple tray is already a separate piece). Both are on the everyday-assembly shortlist.

## Tool

```
python3 tools/import_model.py polyhaven vintage_pocket_watch --res 1k
python3 tools/import_model.py printables 975759
python3 tools/import_model.py https://example.com/model.glb --name NAME \
  --license CC0 --source-page URL --author NAME
python3 tools/import_model.py inspect assets/third_party/vintage_pocket_watch
```

The command downloads into `assets/third_party/<name>/` (gitignored), appends `assets/third_party/LICENSES.json`, writes `inspect.json` (sub-meshes, materials, node list) and `normalize.json` (Y-up → Z-up, sit on z=0, longest axis = 1), and renders a four-view contact still through `shotlib/templates/import_preview.js`.

Tested this session on Poly Haven *Vintage Pocket Watch* (CC0, 1k), Printables *Cutaway pin tumbler lock* (CC0, 14 STLs), and Poly Haven *Stationery Supplies* (CC0, 1k).

## Recommendations

1. Search order for a new product: Poly Haven (photoreal CC0) → Printables CC0/CC-BY with separated STLs (mechanism) → Wikimedia CC0/CC-BY → build. Sketchfab is a discovery list only until the owner approves a token.
2. A Printables assembly is a starting mesh, not a finished shot. It almost always needs real materials (metal, gloss, glass) and a likeness check against product photos. "It has 14 parts" is not a pass.
3. Hide or replace third-party logos and near-trade-dress shapes (watch faces, Apple bricks, Vuzix marks, Casio-like digitals).
4. Credit every CC-BY mesh in the YouTube description using the `credit_line` stored in the ledger. CC0 does not require it; we can still name Poly Haven in the description.
5. Do not replace meshes on READY episodes, and do not drop any of these files into the hs_018–021 work in progress.

## Gaps

- No tokenless photoreal USB-C charger, MacBook, Wayfarer smart glasses, Hailong-style e-bike pack, or elevator.
- Sketchfab almost certainly has better pens, padlocks and glasses; they stay out of reach without a user OAuth token.
- STEP/3MF from Printables are listed but not converted here (FreeCAD / cadquery are not installed).
- Part separation on Poly Haven assets is only confirmed after import (inspect.json), not from the catalog.
