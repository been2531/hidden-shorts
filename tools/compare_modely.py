"""Likeness check for the Model Y asset vs Tesla's official 2025 Model Y press photos (no episode render).
Renders the closed exterior (t=0.5) of one or more model_y.json versions from fixed side / 3-4 front / 3-4 rear cameras
(supersampled 2x) and lays them out in columns next to the references.
python3 tools/compare_modely.py <out.jpg> [label=path/to/model_y.json ...]   (default: NEW=shotlib/objects/model_y.json)
References (side, 3/4 front, 3/4 rear jpgs) are read from $MODELY_REFS (default /workspace/my_ref; not committed)."""
import json, os, pathlib, shutil, subprocess, sys
from PIL import Image, ImageDraw, ImageFont
R = pathlib.Path(__file__).resolve().parents[1]
out = pathlib.Path(sys.argv[1]); refd = pathlib.Path(os.environ.get("MODELY_REFS", "/workspace/my_ref"))
models = [a.split("=", 1) for a in sys.argv[2:]] or [["NEW", str(R / "shotlib/objects/model_y.json")]]
VIEWS = [("side", [[0.15, -13.5, 0.95], [0.15, 0, 0.78]], 38), ("front34", [[-6.6, -4.9, 1.6], [-0.2, 0, 0.70]], 34), ("rear34", [[5.6, -5.6, 1.75], [0.2, 0, 0.78]], 34)]
REFS = dict(side="2025-Tesla-Model-Y_Juniper_Glacier-Blue-2-e1736475523714.jpg", front34="2025-Tesla-Model-Y_Juniper_Quicksilver-e1736475914633.jpg",
            rear34="2025-Tesla-Model-Y_Juniper-3-e1736473276786.jpg")
d = R / "cache/compare_modely"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
jobs = []
for mi, (_, mp) in enumerate(models):
    o = json.loads(pathlib.Path(mp).read_text()); T = o["master_seconds"]; t = 0.5
    o.update(root=dict(rot=[[0, [0, 0, 0]], [1, [0, 0, 0]]]), bg=[0.97, 0.97, 0.97])
    for nm, cam, lens in VIEWS:
        q = dict(o, camera=dict(keys=[[0, *cam], [1, *cam]], ease="sine", lens=[[0, lens], [1, lens]]))
        jobs.append(dict(template="assembly", params={**q, "window": [t / T, t / T + 0.0001]}, width=2000, height=2000, fps=30, seconds=0.04, out=str(d / f"m{mi}_{nm}")))
(d / "jobs.json").write_text(json.dumps(jobs))
subprocess.run(["taskset", "-c", "0-2", "nice", "-n", "19", "node", "runner.mjs", str(d / "jobs.json")], cwd=R / "shotlib", check=True, stdout=subprocess.DEVNULL)
W, H = 760, 430; cols = 1 + len(models)
sheet = Image.new("RGB", (cols * W, len(VIEWS) * H + 46), "white"); dr = ImageDraw.Draw(sheet)
try: font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
except Exception: font = None
for c, lab in enumerate(["OFFICIAL Tesla 2025 Model Y (press photo)"] + [m[0] for m in models]): dr.text((c * W + 14, 12), lab, fill=(0, 0, 0), font=font)
for i, (nm, _, _) in enumerate(VIEWS):
    ref = Image.open(refd / REFS[nm]).convert("RGB"); ref.thumbnail((W - 20, H - 10), Image.LANCZOS); sheet.paste(ref, ((W - ref.width) // 2, 46 + i * H + (H - ref.height) // 2))
    for mi in range(len(models)):
        f = sorted(list((d / f"m{mi}_{nm}").glob("*.png")) + list((d / f"m{mi}_{nm}").glob("*.jpg")))[0]
        im = Image.open(f).convert("RGB"); bb = im.point(lambda v: 255 if v < 236 else 0).convert("L").getbbox() or (0, 0, im.width, im.height)
        pad = 60; im = im.crop((max(0, bb[0] - pad), max(0, bb[1] - pad), min(im.width, bb[2] + pad), min(im.height, bb[3] + pad))); im.thumbnail((W - 20, H - 10), Image.LANCZOS)
        sheet.paste(im, ((mi + 1) * W + (W - im.width) // 2, 46 + i * H + (H - im.height) // 2))
out.parent.mkdir(parents=True, exist_ok=True); sheet.save(out, quality=90); print(out)
