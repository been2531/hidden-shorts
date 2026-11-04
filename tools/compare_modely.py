"""Likeness check for shotlib/objects/model_y.json vs Tesla's official 2025 Model Y press photos (no episode render):
renders the closed exterior at t=0.5 from fixed side / 3-4 front / 3-4 rear cameras and pastes them next to the references.
python3 tools/compare_modely.py <out.jpg> [ref_dir]   (refs: side, front34, rear34 jpgs; downloaded to the box, not committed)"""
import json, pathlib, shutil, subprocess, sys
from PIL import Image, ImageDraw
R = pathlib.Path(__file__).resolve().parents[1]
out = pathlib.Path(sys.argv[1]); refd = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else "/workspace/my_ref")
o = json.loads((R / "shotlib/objects/model_y.json").read_text()); T = o["master_seconds"]; t = 0.5
o.update(root=dict(rot=[[0, [0, 0, 0]], [1, [0, 0, 0]]]), bg=[0.97, 0.97, 0.97])
VIEWS = [("side", [[0.15, -13.5, 0.95], [0.15, 0, 0.78]], 38), ("front34", [[-6.6, -4.9, 1.75], [0.0, 0, 0.72]], 34), ("rear34", [[6.2, -5.4, 1.9], [0.0, 0, 0.78]], 34)]
REFS = dict(side="2025-Tesla-Model-Y_Juniper_Glacier-Blue-2-e1736475523714.jpg", front34="2025-Tesla-Model-Y_Juniper_Quicksilver-e1736475914633.jpg",
            rear34="2025-Tesla-Model-Y_Juniper-3-e1736473276786.jpg")
d = R / "cache/compare_modely"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
jobs = []
for i, (nm, cam, lens) in enumerate(VIEWS):
    q = dict(o, camera=dict(keys=[[0, *cam], [1, *cam]], ease="sine", lens=[[0, lens], [1, lens]]))
    jobs.append(dict(template="assembly", params={**q, "window": [t / T, t / T + 0.0001]}, width=1200, height=1200, fps=30, seconds=0.04, out=str(d / nm)))
(d / "jobs.json").write_text(json.dumps(jobs))
subprocess.run(["taskset", "-c", "0-2", "nice", "-n", "19", "node", "runner.mjs", str(d / "jobs.json")], cwd=R / "shotlib", check=True, stdout=subprocess.DEVNULL)
W, H = 900, 470
sheet = Image.new("RGB", (2 * W, len(VIEWS) * H + 40), "white"); dr = ImageDraw.Draw(sheet)
dr.text((10, 12), "LEFT: official Tesla 2025 Model Y press photo (reference)    RIGHT: our model_y asset (own geometry)", fill=(0, 0, 0))
for i, (nm, _, _) in enumerate(VIEWS):
    ref = Image.open(refd / REFS[nm]).convert("RGB"); ref.thumbnail((W, H)); sheet.paste(ref, ((W - ref.width) // 2, 40 + i * H + (H - ref.height) // 2))
    f = sorted(list((d / nm).glob("*.png")) + list((d / nm).glob("*.jpg")))[0]
    im = Image.open(f).convert("RGB"); bb = im.point(lambda v: 255 if v < 236 else 0).convert("L").getbbox() or (0, 0, im.width, im.height)
    pad = 40; im = im.crop((max(0, bb[0] - pad), max(0, bb[1] - pad), min(im.width, bb[2] + pad), min(im.height, bb[3] + pad))); im.thumbnail((W, H))
    sheet.paste(im, (W + (W - im.width) // 2, 40 + i * H + (H - im.height) // 2))
out.parent.mkdir(parents=True, exist_ok=True); sheet.save(out, quality=88); print(out)
