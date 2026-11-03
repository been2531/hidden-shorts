"""Look-lock stills for hs_008 (no episode render): key frames of both objects at 540x960 -> out/hs_008_undersea_cable/stills/
+ labelled contact sheet stills_contact_sheet.jpg. Cheap: ~15 single frames, taskset 0-2, nice 19."""
import json, subprocess, sys, pathlib, shutil
from PIL import Image, ImageDraw, ImageFont
R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / "tools")); from hs008_common import windows
B = windows()
SHOTS = [("undersea_cable", 0.0, "0.0s hook: intact cable (seam glows)"), ("undersea_cable", 0.55, "0.6s snap"), ("undersea_cable", 3.4, "3.4s cut face, light out"),
         ("undersea_cable", B[1] + 1.6, "cut face close"), ("undersea_cable", B[2] + 1.6, "peel 1: polyethylene"), ("undersea_cable", B[3] + 2.4, "peel 2: copper (power glow)"),
         ("undersea_cable", B[4] + 1.5, "peel 3: steel wires"), ("undersea_cable", B[5] - 0.2, "EXPLODED: gel tube + fibres"),
         ("undersea_repeater", B[5] + 0.8, "repeater wide: light fades"), ("undersea_repeater", B[5] + 4.9, "x-ray: weak pulse arrives"),
         ("undersea_repeater", B[6] + 1.6, "SLOW: laser pumps erbium coil"), ("undersea_repeater", B[6] + 4.0, "SLOW: light leaves stronger"),
         ("undersea_repeater", B[7] + 1.9, "copper powers it from shore"), ("undersea_cable", B[8] + 1.3, "ASSEMBLED"), ("undersea_cable", B[9] - 0.1, "assembled + garden hose")]
out = R / "out/hs_008_undersea_cable/stills"; shutil.rmtree(out, ignore_errors=True); out.mkdir(parents=True)
work = R / "cache/stills_hs008"; shutil.rmtree(work, ignore_errors=True); work.mkdir(parents=True)
objs = {n: json.loads((R / f"shotlib/objects/{n}.json").read_text()) for n in {s[0] for s in SHOTS}}
jobs = []
for i, (n, t, _) in enumerate(SHOTS):
    o = objs[n]; T = o["master_seconds"]; a = min(t / T, 0.9998)
    jobs.append(dict(template="assembly", params={**o, "window": [a, a + 0.0001]}, width=540, height=960, fps=30, seconds=0.04, out=str(work / f"s{i:02d}")))
(work / "jobs.json").write_text(json.dumps(jobs))
subprocess.run(["taskset", "-c", "0-2", "nice", "-n", "19", "node", "runner.mjs", str(work / "jobs.json")], cwd=R / "shotlib", check=True, stdout=subprocess.DEVNULL)
try: F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
except Exception: F = ImageFont.load_default()
ims = []
for i, (n, t, lab) in enumerate(SHOTS):
    f = sorted(list((work / f"s{i:02d}").glob("*.png")) + list((work / f"s{i:02d}").glob("*.jpg")))[0]
    im = Image.open(f).convert("RGB"); im.save(out / f"{i:02d}_{lab.split(':')[0].replace(' ', '_').replace('.', '')}.jpg", quality=92)
    th = im.resize((270, 480)); d = ImageDraw.Draw(th); d.rectangle([0, 0, 270, 30], fill=(20, 20, 20)); d.text((6, 4), f"{t:.1f}s {lab}"[:30], fill=(255, 230, 120), font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14) if hasattr(F, "path") else F)
    ims.append(th)
cols = 5; rows = (len(ims) + cols - 1) // cols
sheet = Image.new("RGB", (270 * cols, 480 * rows), (0, 0, 0))
for i, im in enumerate(ims): sheet.paste(im, (270 * (i % cols), 480 * (i // cols)))
p = R / "out/hs_008_undersea_cable/stills_contact_sheet.jpg"; sheet.save(p, quality=88); print(p)
