"""Look-lock stills for hs_009 (no episode render): key frames of shotlib/objects/cybertruck_teardown.json at 540x960 ->
out/hs_009_cybertruck_teardown/stills/ + labelled contact sheet stills_contact_sheet.jpg. Cheap: single frames, taskset 0-2, nice 19."""
import json, subprocess, sys, pathlib, shutil
from PIL import Image, ImageDraw, ImageFont
R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / "tools")); from hs009_common import windows
B = windows()
SHOTS = [(1.0, "hero assembled"), (3.0, "skin lifting"), (B[1] + 1.2, "exploded view"), (B[2] + 2.0, "panels off: frame"), (B[2] + 4.8, "boron A/B pillars"),
         (B[3] + 1.8, "giant castings out"), (B[4] + 1.8, "pack slides out"), (B[4] + 4.8, "cells + seats on lid"), (B[5] + 2.2, "motors + Cyberbeast 3rd"),
         (B[6] + 2.3, "signal, no shaft"), (B[6] + 4.2, "4 wheels steer"), (B[7] + 2.4, "48 V loop"), (B[8] + 1.2, "reassembling"), (B[9] - 0.05, "reassembled")]
if len(sys.argv) > 1: SHOTS = [(float(a), "t") for a in sys.argv[1:]]
out = R / "out/hs_009_cybertruck_teardown/stills"; shutil.rmtree(out, ignore_errors=True); out.mkdir(parents=True)
work = R / "cache/stills_hs009"; shutil.rmtree(work, ignore_errors=True); work.mkdir(parents=True)
o = json.loads((R / "shotlib/objects/cybertruck_teardown.json").read_text()); T = o["master_seconds"]
jobs = [dict(template="assembly", params={**o, "window": [min(t / T, 0.9998), min(t / T, 0.9998) + 0.0001]}, width=540, height=960, fps=30, seconds=0.04, out=str(work / f"s{i:02d}"))
        for i, (t, _) in enumerate(SHOTS)]
(work / "jobs.json").write_text(json.dumps(jobs))
subprocess.run(["taskset", "-c", "0-2", "nice", "-n", "19", "node", "runner.mjs", str(work / "jobs.json")], cwd=R / "shotlib", check=True, stdout=subprocess.DEVNULL)
F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14)
ims = []
for i, (t, lab) in enumerate(SHOTS):
    f = sorted(list((work / f"s{i:02d}").glob("*.png")) + list((work / f"s{i:02d}").glob("*.jpg")))[0]
    im = Image.open(f).convert("RGB"); im.save(out / f"{i:02d}_{t:05.1f}s.jpg", quality=92)
    th = im.resize((270, 480)); d = ImageDraw.Draw(th); d.rectangle([0, 0, 270, 22], fill=(20, 20, 20)); d.text((6, 3), f"{t:.1f}s {lab}"[:34], fill=(255, 230, 120), font=F)
    ims.append(th)
cols = 5; rows = (len(ims) + cols - 1) // cols
sheet = Image.new("RGB", (270 * cols, 480 * rows), (0, 0, 0))
for i, im in enumerate(ims): sheet.paste(im, (270 * (i % cols), 480 * (i // cols)))
p = R / "out/hs_009_cybertruck_teardown/stills_contact_sheet.jpg"; sheet.save(p, quality=88); print(p)
