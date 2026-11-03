# Cloud-agent brief — hs_001 v2 final renders (PREPARED, NOT LAUNCHED)
_Prepared 2026-11-03 KST. Launch only after the owner approves (cloud agent usage) and the repo is reachable._

## Goal
Re-render the 11 hs_001 v2 Blender shots at **1080x1920, true 30 fps, 64 samples** (no frame blending, no upscaling) and
assemble the final MP4 with the existing pipeline. Look/animation are already approved via the box preview
(`out/hs_001_v2/hs_001_v2.mp4`, 540x960 @15 fps blended); do **not** change scripts, timing or narration.

## Prerequisites (what is needed)
1. **Repo access**: `been2531/autonomous-media-pipeline` must exist and contain this commit (currently NOT visible to the box token → push blocked). Alternative: a `git bundle` uploaded by the owner.
2. Python 3.11 + `bpy` 5.2.x (`pip install bpy==5.2.*`) — CPU Cycles is fine; a GPU (OptiX/CUDA) cuts time ~10x: set `sc.cycles.device="GPU"` only if present.
3. Regenerate gitignored textures: `python3 blender/make_earth_texture.py && python3 blender/make_earth_texture.py bright` (needs Pillow; source `assets/textures/ne_110m_land.geojson`, Natural Earth public domain — committed).
4. SFX packs (gitignored): download the 3 CC0 zips listed in `assets/sfx/LICENSES.md` into `assets/sfx/src/` and unzip (verify sha256).
5. Pipeline deps for assembly: ffmpeg ≥ 6, Supertonic TTS venv, faster-whisper small.en venv (see ENVIRONMENT_AUDIT.md §3); or render shots only and hand frames back to the box for assembly (preferred: keeps TTS identical).

## Shot commands (all from repo root; `tscale=2` = 30 fps via time remap; `res=1080x1920 samples=64`)
```
F="res=1080x1920 samples=64 tscale=2"; O=out/hs_001_v2_final/shots
for m in seabed dive anchorA plough lay repair; do python blender/shot_ocean.py -- mode=$m $F out=$O/$m; done
python blender/shot_ocean.py -- mode=anchorB $F f0=36 f1=70 out=$O/anchorB
python blender/shot_fiber_macro.py -- $F out=$O/fiber
python blender/shot_globe_cables.py -- palette=bright frames=60 $F out=$O/globe
python blender/shot_cable_crosssection.py -- style=v2 frames=75 $F f0=1 f1=30 out=$O/xsecA
python blender/shot_cable_crosssection.py -- style=v2 frames=75 $F f0=31 f1=75 out=$O/xsecB
```
Frame totals @30 fps: seabed 90, dive 80, anchorA 70, anchorB 70, plough 90, lay 110, repair 80, fiber 110, globe 120, xsecA 60, xsecB 90 = **970 frames**.
Box measurement: 4–8.5 s/frame at 540x960/8 spp/3 threads → at 1080x1920/64 spp expect roughly 4x pixels × ~3x samples (adaptive+denoise) ≈ 50–100 s/frame on 8 CPU cores ≈ 13–27 h CPU, or ~1–3 h on one mid GPU. Split per shot across workers.

## Assembly
Copy `storyboards/hs_001_v2.json` → `storyboards/hs_001_v2_final.json`, replace `out/hs_001_v2/shots/` with `out/hs_001_v2_final/shots/` and `"src_fps": 15` with `30`, then
`python3 -m amp.run storyboards/hs_001_v2_final.json --min 25 --max 40`. QA must stay all-green (incl. vo_onset, beats 1.5–4 s, loop match).

## Must-check before handing back
- Frame inspection: first frame of `seabed` == last frame of `dive` (loop seam), no black/blown frames, cyan pulses visible, fibres not clipped to white.
- No secrets, no media committed (frames stay in `out/`, gitignored). Return: MP4 + contact sheet + QA json.
- Do NOT upload/publish anywhere; YouTube upload needs the owner's channel OAuth + explicit approval.
