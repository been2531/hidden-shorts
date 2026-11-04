"""hs_009 thumbnail (v5 house style via tools/make_thumbs_v2.py): own 3D still of the Cybertruck teardown asset frozen in an
exploded pose (stainless skin + glass lifted above the truck, inner frame with teal boron-steel A/B pillars, pack slid out
with its 1,344 glowing cells, lid + seats lifted), fixed camera, 1080x1920 -> reframe + headline. No logo.
Run: /workspace/venv-cv/bin/python tools/thumb_hs009.py -> out/thumbs/hs_009_final.jpg (NOT set on YouTube)."""
import json, pathlib, shutil, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from PIL import ImageEnhance
import make_thumbs_v2 as M
R = pathlib.Path(__file__).resolve().parents[1]
o = json.loads((R / "shotlib/objects/cybertruck_teardown.json").read_text())
from obj_cybertruck_teardown import SKIN
HIDE = {"motor_rear2", "sig_wheel", "sig_front", "sig_rear", "wells", "etherloop"}
OFF = {"pack_tray": [0, -1.9, 0], "pack_cells": [0, -1.9, 0]}
EMIT = {"pillars_ab": 1.6, "pack_cells": 0.6}
parts = []
for p in o["parts"]:
    if p["name"] in HIDE: continue
    p = dict(p); d = [0, 0, 2.05] if p["name"] in SKIN else OFF.get(p["name"], [0, 0, 0])
    p["pos"] = [a + b for a, b in zip(p["pos"], d)]
    if p["name"] in EMIT: p["emitStrength"] = EMIT[p["name"]]
    parts.append(p)
CAM = [[-6.2, -8.9, 4.0], [0.0, -0.5, 1.75]]
o.update(parts=parts, actions=[], root=dict(rot=[[0, [0, 0, 0]], [1, [0, 0, 0]]]), camera=dict(keys=[[0, *CAM], [1, *CAM]], ease="sine", lens=[[0, 34], [1, 34]]), view_offset=0.0)
d = R / "cache/thumb_hs009"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
(d / "jobs.json").write_text(json.dumps([dict(template="assembly", params={**o, "window": [0.5, 0.5001]}, width=1080, height=1920, fps=30, seconds=0.04, out=str(d / "f"))]))
subprocess.run(["taskset", "-c", "0-2", "nice", "-n", "19", "node", "runner.mjs", str(d / "jobs.json")], cwd=R / "shotlib", check=True, stdout=subprocess.DEVNULL)
src = sorted(list((d / "f").glob("*.png")) + list((d / "f").glob("*.jpg")))[0]
scale = float(sys.argv[1]) if len(sys.argv) > 1 else 0.86
im, y0 = M.reframe(str(src), scale)
im = ImageEnhance.Contrast(im).enhance(1.04)
im, tb = M.headline(im, "CYBERTRUCK", "WHAT'S INSIDE?", top=250)
out = R / "out/thumbs/hs_009_final.jpg"; out.parent.mkdir(parents=True, exist_ok=True); im.save(out, quality=92, optimize=True)
print(out, "text_box", [round(v) for v in tb], "scene_top", y0, "src", src)
