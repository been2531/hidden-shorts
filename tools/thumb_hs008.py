"""hs_008 thumbnail draft (v5 house style via tools/make_thumbs_v2.py): own 3D still of the peeled (stepped-cutaway) cable,
fibres glowing, fixed thumbnail camera, 1080x1920 -> reframe + headline.
Run: /workspace/venv-cv/bin/python tools/thumb_hs008.py [master_t]  -> out/thumbs/hs_008_v5.jpg (NOT set on YouTube)."""
import json, pathlib, shutil, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from PIL import ImageEnhance
import make_thumbs_v2 as M
R = pathlib.Path(__file__).resolve().parents[1]
t = float(sys.argv[1]) if len(sys.argv) > 1 else 17.4
o = json.loads((R / "shotlib/objects/undersea_cable.json").read_text()); T = o["master_seconds"]
CAM = [[3.2, -9.6, 3.6], [0, 0, -1.3]]
o["camera"] = dict(keys=[[0, *CAM], [1, *CAM]], ease="sine", lens=[[0, 55], [1, 55]])
d = R / "cache/thumb_hs008"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
(d / "jobs.json").write_text(json.dumps([dict(template="assembly", params={**o, "window": [t / T, t / T + 0.0001]}, width=1080, height=1920, fps=30, seconds=0.04, out=str(d / "f"))]))
subprocess.run(["taskset", "-c", "0-2", "nice", "-n", "19", "node", "runner.mjs", str(d / "jobs.json")], cwd=R / "shotlib", check=True, stdout=subprocess.DEVNULL)
src = sorted(list((d / "f").glob("*.png")) + list((d / "f").glob("*.jpg")))[0]
im, y0 = M.reframe(str(src), 0.80)
im = ImageEnhance.Contrast(im).enhance(1.04)
im, tb = M.headline(im, "UNDERSEA CABLES", "WHAT'S INSIDE?", top=250)
out = R / "out/thumbs/hs_008_v5.jpg"; out.parent.mkdir(parents=True, exist_ok=True); im.save(out, quality=92, optimize=True)
print(out, "text_box", [round(v) for v in tb], "scene_top", y0, "src", src)
