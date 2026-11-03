"""Quick stills of an assembly object at master times: python3 tools/preview_obj.py <object> t1 t2 ... -> /workspace/prev_<object>.jpg"""
import json, subprocess, sys, pathlib, shutil
from PIL import Image
R = pathlib.Path(__file__).resolve().parents[1]
name, ts = sys.argv[1], [float(x) for x in sys.argv[2:]]
o = json.loads((R / f"shotlib/objects/{name}.json").read_text()); T = o["master_seconds"]
d = R / f"cache/preview_{name}"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
jobs = [dict(template="assembly", params={**o, "window": [t / T, t / T + 0.0001]}, width=360, height=640, fps=30, seconds=0.04, out=str(d / f"t{i:02d}")) for i, t in enumerate(ts)]
(d / "jobs.json").write_text(json.dumps(jobs))
subprocess.run(["taskset", "-c", "0-2", "nice", "-n", "19", "node", "runner.mjs", str(d / "jobs.json")], cwd=R / "shotlib", check=True, stdout=subprocess.DEVNULL)
ims = [Image.open(sorted((d / f"t{i:02d}").glob("*.png"))[0] if list((d / f"t{i:02d}").glob("*.png")) else sorted((d / f"t{i:02d}").glob("*.jpg"))[0]) for i in range(len(ts))]
cols = min(6, len(ims)); rows = (len(ims) + cols - 1) // cols
sheet = Image.new("RGB", (360 * cols, 640 * rows))
for i, im in enumerate(ims): sheet.paste(im.convert("RGB"), (360 * (i % cols), 640 * (i // cols)))
import time; p = f"/workspace/prev_{name}_{int(time.time())}.jpg"; sheet.save(p, quality=85); print(p)
