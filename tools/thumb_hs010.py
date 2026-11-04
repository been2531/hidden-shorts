"""hs_010 thumbnail (v5 house style '5번' via tools/make_thumbs_v2.py): own 3D still of the Raptor asset frozen in an exploded pose
(gimbal lifted, turbopumps out to the sides with lit preburners, hot-gas paths into the glowing chamber, nozzle dropped with teal
cooling channels), fixed camera, 1080x1920 -> reframe + headline (Anton ink keyword + short teal line, no box/tilt/border). No logo.
Run: /workspace/venv-cv/bin/python tools/thumb_hs010.py -> out/thumbs/hs_010_final.jpg (NOT set on YouTube)."""
import json, pathlib, shutil, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from PIL import ImageEnhance
import make_thumbs_v2 as M
R = pathlib.Path(__file__).resolve().parents[1]
o = json.loads((R / "shotlib/objects/raptor_engine.json").read_text())
SHOW_GLOW = {"pre_glow_f": 1.3, "pre_glow_o": 1.3, "chamber_core": 1.6, "regen_0": 1.3, "regen_1": 1.3, "regen_2": 1.3, "regen_3": 1.3, "regen_ch": 1.3,
             **{f"hot_{t}{k}": 1.4 for t in "fo" for k in range(5)}}
HIDE = {"legacy_pipes", "legacy_red", "legacy_boxes", "plume", "plume_core", "cluster", "booster_skirt", "duct_glow", "inside_paths"}
OFF = {"gimbal": [0, 0, 1.6], "nozzle": [0, 0, -2.2], "skirt": [0, 0, -2.2], **{f"regen_{i}": [0, 0, -2.2] for i in range(4)}}
for n in ["pump_f", "rotor_f", "pre_f", "pre_glow_f", "fuel_duct"]: OFF[n] = [-1.7, 0, 0]
for n in ["pump_o", "rotor_o", "pre_o", "pre_glow_o"]: OFF[n] = [1.7, 0, 0]
XRAY = {"pump_f": 0.5, "pump_o": 0.5, "pre_f": 0.35, "pre_o": 0.35, "chamber": 0.4, "nozzle": 0.72, "skirt": 0.8}
parts = []
for p in o["parts"]:
    if p["name"] in HIDE: continue
    p = dict(p); d = OFF.get(p["name"], [0, 0, 0]); p["pos"] = [a + b for a, b in zip(p["pos"], d)]
    if p["name"] in SHOW_GLOW: p["emitStrength"] = SHOW_GLOW[p["name"]]
    if p["name"] in XRAY: p["alpha"] = XRAY[p["name"]]
    parts.append(p)
# hot-gas paths were modelled for the 2.2 exploded offset; shift them with the pumps' 1.7 (close enough at thumbnail scale)
CAM = [[-4.5, -30.0, 8.5], [0, 0, 5.2]]
o.update(parts=parts, actions=[], root=dict(rot=[[0, [0, 0, 0]], [1, [0, 0, 0]]]), camera=dict(keys=[[0, *CAM], [1, *CAM]], ease="sine", lens=[[0, 40], [1, 40]]), view_offset=0.0,
         contact_shadow=dict(pos=[0, 0, -2.3], size=[9.5, 9.5], opacity=0.3))
d = R / "cache/thumb_hs010"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
(d / "jobs.json").write_text(json.dumps([dict(template="assembly", params={**o, "window": [0.5, 0.5001]}, width=1080, height=1920, fps=30, seconds=0.04, out=str(d / "f"))]))
subprocess.run(["taskset", "-c", "0-2", "nice", "-n", "19", "node", "runner.mjs", str(d / "jobs.json")], cwd=R / "shotlib", check=True, stdout=subprocess.DEVNULL)
src = sorted(list((d / "f").glob("*.png")) + list((d / "f").glob("*.jpg")))[0]
scale = float(sys.argv[1]) if len(sys.argv) > 1 else 0.86
im, y0 = M.reframe(str(src), scale)
im = ImageEnhance.Contrast(im).enhance(1.04)
im, tb = M.headline(im, "RAPTOR 3", "WHAT'S INSIDE?", top=250)
out = R / "out/thumbs/hs_010_final.jpg"; out.parent.mkdir(parents=True, exist_ok=True); im.save(out, quality=92, optimize=True)
print(out, "text_box", [round(v) for v in tb], "scene_top", y0, "src", src)
