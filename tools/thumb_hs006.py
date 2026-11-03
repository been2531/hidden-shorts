"""hs_006 thumbnail draft (v5 house style via tools/make_thumbs_v2.py): own 3D still (Roadster hovering on cold-gas plumes,
loop_hero window) rendered at 1080x1920, then reframe + headline.
Run: /workspace/venv-cv/bin/python tools/thumb_hs006.py [window]  -> out/thumbs/hs_006_v5.jpg (NOT set on YouTube)."""
import json, pathlib, shutil, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from PIL import ImageEnhance
import make_thumbs_v2 as M
R = pathlib.Path(__file__).resolve().parents[1]
w = float(sys.argv[1]) if len(sys.argv) > 1 else 0.96
o = json.loads((R / "shotlib/objects/roadster_thrusters.json").read_text())
d = R / "cache/thumb_hs006"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
(d / "jobs.json").write_text(json.dumps([dict(template="assembly", params={**o, "window": [w, w + 0.0001]}, width=1080, height=1920, fps=30, seconds=0.04, out=str(d / "f"))]))
subprocess.run(["taskset", "-c", "0-2", "nice", "-n", "19", "node", "runner.mjs", str(d / "jobs.json")], cwd=R / "shotlib", check=True, stdout=subprocess.DEVNULL)
src = sorted(list((d / "f").glob("*.png")) + list((d / "f").glob("*.jpg")))[0]
im, y0 = M.reframe(str(src), 0.80)
im = ImageEnhance.Contrast(im).enhance(1.04)
im, tb = M.headline(im, "TESLA ROADSTER", "FLIES ON AIR?", top=250)
out = R / "out/thumbs/hs_006_v5.jpg"; out.parent.mkdir(parents=True, exist_ok=True); im.save(out, quality=92, optimize=True)
print(out, "text_box", [round(v) for v in tb], "scene_top", y0, "src", src)
