"""hs_011 thumbnail (v5 house style '5번' via tools/make_thumbs_v2.py): own 3D still of the generic key_fob asset at its exploded
board beat (back shell off, battery + hidden blade out, green board with chip/antenna, front shell with buttons), non-fob parts
hidden, fixed camera, 1080x1920 -> reframe + headline (Anton ink keyword + short teal line, no box/tilt/border). No logo.
Run: /workspace/venv-cv/bin/python tools/thumb_hs011.py -> out/thumbs/hs_011_final.jpg (NOT set on YouTube)."""
import json, pathlib, shutil, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from PIL import ImageEnhance
import make_thumbs_v2 as M
R = pathlib.Path(__file__).resolve().parents[1]
o = json.loads((R / "shotlib/objects/key_fob.json").read_text())
KEEP = {"shell_front", "shell_back", "trim", "btn_lock", "btn_unlock", "btn_trunk", "btn_panic", "ring", "blade", "pcb", "chip", "antenna", "coil", "battery", "clip"}
T = 10.2 / o["T"] if "T" in o else None
o["parts"] = [p for p in o["parts"] if p["name"] in KEEP]
acts = []
for a in o["actions"]:
    ps = [n for n in a["parts"] if n in KEEP]
    if ps: acts.append(dict(a, parts=ps))
o["actions"] = acts
CAM = [[-25.0, -31.0, 10.0], [0, -1.0, 3.2]]
o.update(camera=dict(keys=[[0, *CAM], [1, *CAM]], ease="sine", lens=[[0, 40], [1, 40]]))
o["contact_shadow"] = dict(o["contact_shadow"]); o["contact_shadow"].pop("alpha", None)
w = float(sys.argv[2]) if len(sys.argv) > 2 else 0.25
d = R / "cache/thumb_hs011"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
(d / "jobs.json").write_text(json.dumps([dict(template="assembly", params={**o, "window": [w, w + 0.0001]}, width=1080, height=1920, fps=30, seconds=0.04, out=str(d / "f"))]))
subprocess.run(["taskset", "-c", "0-2", "nice", "-n", "19", "node", "runner.mjs", str(d / "jobs.json")], cwd=R / "shotlib", check=True, stdout=subprocess.DEVNULL)
src = sorted(list((d / "f").glob("*.png")) + list((d / "f").glob("*.jpg")))[0]
scale = float(sys.argv[1]) if len(sys.argv) > 1 else 0.86
im, y0 = M.reframe(str(src), scale)
im = ImageEnhance.Contrast(im).enhance(1.04)
im, tb = M.headline(im, "KEY FOB", "WHAT'S INSIDE?", top=250)
out = R / "out/thumbs/hs_011_final.jpg"; out.parent.mkdir(parents=True, exist_ok=True); im.save(out, quality=92, optimize=True)
print(out, "text_box", [round(v) for v in tb], "scene_top", y0, "src", src)
