"""hs_012 thumbnail (v5 house style '5번' via tools/make_thumbs_v2.py): own 3D still of the model_y asset in its exploded-stack pose
(glass roof + body lifted, steel cage with the glowing one-piece rear casting, pack lid off showing the cells + coolant), fixed camera,
rendered 2160x3840 (2x supersampled) -> reframe + headline (Anton ink keyword + short teal line, no box/tilt/border). No logo.
Run: /workspace/venv-cv/bin/python tools/thumb_hs012.py -> out/thumbs/hs_012_final.jpg (NOT set on YouTube)."""
import json, pathlib, shutil, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from PIL import ImageEnhance
import make_thumbs_v2 as M
R = pathlib.Path(__file__).resolve().parents[1]
o = json.loads((R / "shotlib/objects/model_y.json").read_text())
T = o["master_seconds"]; t = 35.6
HIDE = {"pack_lid", "die_top", "die_bot", "sleeve", "melt", "gear_front", "gear_rear"} | {f"stamp{g}" for g in range(10)}
GLOW = {"casting": 0.9, "cells": 0.45, **{f"cool{b}{r}": 1.3 for b in range(4) for r in range(2)}}
OFF = {"glass": [0, 0, 1.5], "body": [0, 0, 1.5], "pack_tray": [0, -1.5, -0.05], "cells": [0, -1.5, -0.05], **{f"cool{b}{r}": [0, -1.5, -0.05] for b in range(4) for r in range(2)}}
parts = []
for p in o["parts"]:
    if p["name"] in HIDE: continue
    p = dict(p, emitStrength=GLOW.get(p["name"], p.get("emitStrength", 0))); d = OFF.get(p["name"], [0, 0, 0]); p["pos"] = [a + b for a, b in zip(p["pos"], d)]
    parts.append(p)
o.update(parts=parts, actions=[], root=dict(rot=[[0, [0, 0, 0]], [1, [0, 0, 0]]]))
CAM = [[-6.2, -6.7, 5.0], [-0.1, -0.35, 2.65]]
o.update(camera=dict(keys=[[0, *CAM], [1, *CAM]], ease="sine", lens=[[0, 34], [1, 34]]))
d = R / "cache/thumb_hs012"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
(d / "jobs.json").write_text(json.dumps([dict(template="assembly", params={**o, "window": [t / T, t / T + 0.0001]}, width=2160, height=3840, fps=30, seconds=0.04, out=str(d / "f"))]))
subprocess.run(["taskset", "-c", "0-2", "nice", "-n", "19", "node", "runner.mjs", str(d / "jobs.json")], cwd=R / "shotlib", check=True, stdout=subprocess.DEVNULL)
src = sorted(list((d / "f").glob("*.png")) + list((d / "f").glob("*.jpg")))[0]
scale = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
from PIL import Image, ImageFilter
ss = d / "f_1080.png"; Image.open(src).convert("RGB").resize((1080, 1920), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=2)).save(ss)
im, y0 = M.reframe(str(ss), scale)
im = ImageEnhance.Contrast(im).enhance(1.04)
im, tb = M.headline(im, "MODEL Y", "WHAT'S INSIDE?", top=250)
out = R / "out/thumbs/hs_012_final.jpg"; out.parent.mkdir(parents=True, exist_ok=True); im.save(out, quality=92, optimize=True)
print(out, "text_box", [round(v) for v in tb], "scene_top", y0, "src", src)
