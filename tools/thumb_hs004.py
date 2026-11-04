"""hs_004 thumbnail (v5 house style via tools/make_thumbs_v2.py): own 3D still of an exploded 4680-format cell (can lifted,
Al disk above the shingled roll end, sheet half-unwound, Cu disk + cap below), fixed thumbnail camera, 1080x1920 -> reframe +
headline. Generic can, no logo. Run: /workspace/venv-cv/bin/python tools/thumb_hs004.py -> out/thumbs/hs_004_final.jpg (NOT set on YouTube)."""
import json, pathlib, shutil, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from PIL import ImageEnhance
import make_thumbs_v2 as M
R = pathlib.Path(__file__).resolve().parents[1]
o = json.loads((R / "shotlib/objects/battery_4680.json").read_text())
KEEP = {"can": 9.4, "disk_al": 0.95, "tabs_top": 0, "end_glow": 0, "roll": 0, "tabs_bot": 0, "disk_cu": -0.85, "cap": -1.75,
        "sheet_cath": 0, "sheet_sep1": 0, "sheet_anode": 0, "sheet_sep2": 0}
parts = []
for p in o["parts"]:
    if p["name"] not in KEEP: continue
    p = dict(p); p["pos"] = [p["pos"][0], p["pos"][1], p["pos"][2] + KEEP[p["name"]]]
    if p["geo"]["type"] == "ribbon":                       # freeze the sheet ~20 % unwound (key 5 of the unwind ramp)
        k = p["geo"]["keys"][5][1]; p["geo"] = {**p["geo"], "keys": [[0, k], [1, k]]}
    if p["name"] == "end_glow": p["emitStrength"] = 0.8
    parts.append(p)
CAM = [[13.0, -30.0, 17.0], [0.6, 0, 6.9]]
o.update(parts=parts, actions=[], root=dict(rot=[[0, [0, 0, 0]], [1, [0, 0, 0]]]), camera=dict(keys=[[0, *CAM], [1, *CAM]], ease="sine", lens=[[0, 40], [1, 40]]),
         contact_shadow=dict(pos=[0, 0, -2.0], size=[7.5, 7.5], opacity=0.24), view_offset=0.0)
d = R / "cache/thumb_hs004"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
(d / "jobs.json").write_text(json.dumps([dict(template="assembly", params={**o, "window": [0.5, 0.5001]}, width=1080, height=1920, fps=30, seconds=0.04, out=str(d / "f"))]))
subprocess.run(["taskset", "-c", "0-2", "nice", "-n", "19", "node", "runner.mjs", str(d / "jobs.json")], cwd=R / "shotlib", check=True, stdout=subprocess.DEVNULL)
src = sorted(list((d / "f").glob("*.png")) + list((d / "f").glob("*.jpg")))[0]
scale = float(sys.argv[1]) if len(sys.argv) > 1 else 0.80
im, y0 = M.reframe(str(src), scale)
im = ImageEnhance.Contrast(im).enhance(1.04)
im, tb = M.headline(im, "TESLA 4680", "WHAT'S INSIDE?", top=250)
out = R / "out/thumbs/hs_004_final.jpg"; out.parent.mkdir(parents=True, exist_ok=True); im.save(out, quality=92, optimize=True)
print(out, "text_box", [round(v) for v in tb], "scene_top", y0, "src", src)
