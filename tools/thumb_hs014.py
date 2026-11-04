"""hs_014 thumbnail (v5 house style via tools/make_thumbs_v2.py): own 3D still of the padlock asset at a fixed time (default: plates
fanned apart with the brass plug + pin stacks showing), fixed camera, 1080x1920 -> reframe + headline. No brand/logo.
Run: /workspace/venv-cv/bin/python tools/thumb_hs014.py 0.86 [t] -> out/thumbs/hs_014_final.jpg (NOT set on YouTube)."""
import json, pathlib, shutil, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from PIL import ImageEnhance
import make_thumbs_v2 as M
R = pathlib.Path(__file__).resolve().parents[1]
o = json.loads((R / "shotlib/objects/padlock.json").read_text())
import hs014_common as C
W = C.windows(); T = o["master_seconds"]; t = float(sys.argv[2]) if len(sys.argv) > 2 else W[C.KEYS.index("plates")] + 1.8
GLOW = {"plug": 0.2}
o["parts"] = [dict(p, emitStrength=GLOW.get(p["name"], p.get("emitStrength", 0))) for p in o["parts"]]
CAM = [[-6.0, -30.0, 6.0], [0, 0, 3.6]]
o.update(camera=dict(keys=[[0, *CAM], [1, *CAM]], ease="sine", lens=[[0, 34], [1, 34]]))
d = R / "cache/thumb_hs014"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
(d / "jobs.json").write_text(json.dumps([dict(template="assembly", params={**o, "window": [t / T, t / T + 0.0001]}, width=1080, height=1920, fps=30, seconds=0.04, out=str(d / "f"))]))
subprocess.run(["taskset", "-c", "0-2", "nice", "-n", "19", "node", "runner.mjs", str(d / "jobs.json")], cwd=R / "shotlib", check=True, stdout=subprocess.DEVNULL)
src = sorted(list((d / "f").glob("*.png")) + list((d / "f").glob("*.jpg")))[0]
scale = float(sys.argv[1]) if len(sys.argv) > 1 else 0.92
im, y0 = M.reframe(str(src), scale)
im = ImageEnhance.Contrast(im).enhance(1.04)
im, tb = M.headline(im, "PADLOCK", "WHAT'S INSIDE?", top=250)
out = R / "out/thumbs/hs_014_final.jpg"; out.parent.mkdir(parents=True, exist_ok=True); im.save(out, quality=92, optimize=True)
print(out, "text_box", [round(v) for v in tb], "scene_top", y0, "src", src)
