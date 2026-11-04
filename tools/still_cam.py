"""Single still of an assembly object at master time t with an optional fixed camera (look-dev, no episode render):
python3 tools/still_cam.py <object> <t> [cx cy cz tx ty tz lens] [--hide a,b] -> /workspace/still_<object>.jpg (540x960)"""
import json, subprocess, sys, pathlib, shutil
R = pathlib.Path(__file__).resolve().parents[1]
args = sys.argv[1:]; hide = set()
if "--hide" in args: i = args.index("--hide"); hide = set(args[i + 1].split(",")); args = args[:i] + args[i + 2:]
name, t = args[0], float(args[1])
o = json.loads((R / f"shotlib/objects/{name}.json").read_text()); T = o["master_seconds"]
if len(args) >= 9:
    c = [float(x) for x in args[2:9]]; o["camera"] = dict(keys=[[0, c[0:3], c[3:6]], [1, c[0:3], c[3:6]]], ease="sine", lens=[[0, c[6]], [1, c[6]]])
if hide: o["parts"] = [p for p in o["parts"] if p["name"] not in hide]; o["actions"] = [a for a in o["actions"] if not set(a["parts"]) & hide]
d = R / f"cache/still_{name}"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
(d / "jobs.json").write_text(json.dumps([dict(template="assembly", params={**o, "window": [min(t / T, 0.9998), min(t / T, 0.9998) + 0.0001]}, width=540, height=960, fps=30, seconds=0.04, out=str(d / "f"))]))
subprocess.run(["taskset", "-c", "0-2", "nice", "-n", "19", "node", "runner.mjs", str(d / "jobs.json")], cwd=R / "shotlib", check=True, stdout=subprocess.DEVNULL)
src = sorted(list((d / "f").glob("*.png")) + list((d / "f").glob("*.jpg")))[0]
out = f"/workspace/still_{name}.jpg"; from PIL import Image; Image.open(src).convert("RGB").save(out, quality=88); print(out)
