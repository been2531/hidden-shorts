"""Shared look-lock stills + contact sheet for assembly objects (no episode render). contact(object, out_id, [(t, label)])."""
import json, subprocess, pathlib, shutil
from PIL import Image, ImageDraw, ImageFont
R = pathlib.Path(__file__).resolve().parents[1]
def contact(obj, oid, shots, cols=5):
    out = R / f"out/{oid}/stills"; shutil.rmtree(out, ignore_errors=True); out.mkdir(parents=True)
    work = R / f"cache/stills_{oid}"; shutil.rmtree(work, ignore_errors=True); work.mkdir(parents=True)
    o = json.loads((R / f"shotlib/objects/{obj}.json").read_text()); T = o["master_seconds"]
    jobs = [dict(template="assembly", params={**o, "window": [min(t / T, 0.9998), min(t / T, 0.9998) + 0.0001]}, width=540, height=960, fps=30, seconds=0.04, out=str(work / f"s{i:02d}"))
            for i, (t, _) in enumerate(shots)]
    (work / "jobs.json").write_text(json.dumps(jobs))
    subprocess.run(["taskset", "-c", "0-2", "nice", "-n", "19", "node", "runner.mjs", str(work / "jobs.json")], cwd=R / "shotlib", check=True, stdout=subprocess.DEVNULL)
    F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14); ims = []
    for i, (t, lab) in enumerate(shots):
        f = sorted(list((work / f"s{i:02d}").glob("*.png")) + list((work / f"s{i:02d}").glob("*.jpg")))[0]
        im = Image.open(f).convert("RGB"); im.save(out / f"{i:02d}_{t:05.1f}s.jpg", quality=92)
        th = im.resize((270, 480)); d = ImageDraw.Draw(th); d.rectangle([0, 0, 270, 22], fill=(20, 20, 20)); d.text((6, 3), f"{t:.1f}s {lab}"[:34], fill=(255, 230, 120), font=F)
        ims.append(th)
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (270 * cols, 480 * rows), (0, 0, 0))
    for i, im in enumerate(ims): sheet.paste(im, (270 * (i % cols), 480 * (i // cols)))
    p = R / f"out/{oid}/stills_contact_sheet.jpg"; sheet.save(p, quality=88); return p
