"""hs_015 thumbnail (v5 house style via tools/make_thumbs_v2.py): own 3D still of the ai_rack asset with the hero compute tray
pulled out, copper cold plates on the chips and the coolant tubes glowing, fixed camera, 1080x1920 -> reframe + headline. No logo.
Run: /workspace/venv-cv/bin/python tools/thumb_hs015.py 0.74 [t] -> out/thumbs/hs_015_final.jpg (NOT set on YouTube)."""
import json, pathlib, shutil, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from PIL import ImageEnhance
import make_thumbs_v2 as M
R = pathlib.Path(__file__).resolve().parents[1]
o = json.loads((R / "shotlib/objects/ai_rack.json").read_text())
import hs015_common as C
W = C.windows(); T = o["master_seconds"]; t = float(sys.argv[2]) if len(sys.argv) > 2 else W[C.KEYS.index("cold")] + 7.0
GLOW = {}
o["parts"] = [dict(p, emitStrength=GLOW.get(p["name"], p.get("emitStrength", 0))) for p in o["parts"]]
CAM = [[-9.0, -25.0, 22.0], [0, -5.0, 13.2]]
o.update(camera=dict(keys=[[0, *CAM], [1, *CAM]], ease="sine", lens=[[0, 34], [1, 34]]))
d = R / "cache/thumb_hs015"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
(d / "jobs.json").write_text(json.dumps([dict(template="assembly", params={**o, "window": [t / T, t / T + 0.0001]}, width=1080, height=1920, fps=30, seconds=0.04, out=str(d / "f"))]))
subprocess.run(["taskset", "-c", "0-2", "nice", "-n", "19", "node", "runner.mjs", str(d / "jobs.json")], cwd=R / "shotlib", check=True, stdout=subprocess.DEVNULL)
src = sorted(list((d / "f").glob("*.png")) + list((d / "f").glob("*.jpg")))[0]
scale = float(sys.argv[1]) if len(sys.argv) > 1 else 0.92
im, y0 = M.reframe(str(src), scale)
im = ImageEnhance.Contrast(im).enhance(1.04)
im, tb = M.headline(im, "AI RACK", "WHAT'S INSIDE?", top=250)
out = R / "out/thumbs/hs_015_final.jpg"; out.parent.mkdir(parents=True, exist_ok=True); im.save(out, quality=92, optimize=True)
print(out, "text_box", [round(v) for v in tb], "scene_top", y0, "src", src)
