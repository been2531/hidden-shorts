"""Side-by-side look check: shotlib (three.js) shots vs Blender v2 shots, same labels, frames at 10/50/90 %.
  python3 tools/compare_shots.py out/hs_001_v3/render_log.json out/hs_001_v3/compare_v3_vs_v2.jpg
Blender source per label: out/hs_001_v2_eevee/shots/<label> if complete, else out/hs_001_v2/shots/<label> (Cycles preview)."""
import glob, json, os, sys
from PIL import Image, ImageDraw, ImageFont
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TW, TH = 160, 284
def frames(d): return sorted(glob.glob(os.path.join(d, "*.png")) or glob.glob(os.path.join(d, "*.jpg")))
def tile(path):
    im = Image.open(path).convert("RGB"); k = max(TW / im.width, TH / im.height); im = im.resize((round(im.width * k), round(im.height * k)))
    x, y = (im.width - TW) // 2, (im.height - TH) // 2; return im.crop((x, y, x + TW, y + TH))
log = json.load(open(sys.argv[1])); shots = log["shots"]["shots"]; out = sys.argv[2]
rows = []; seen = set()
for s in shots:
    if s["label"] in seen: continue
    seen.add(s["label"]); v3 = frames(os.path.join(ROOT, "cache", "shots" if s["type"] == "shot" else "parallax", s["cache"]))
    cyc, eev = frames(os.path.join(ROOT, "out/hs_001_v2/shots", s["label"])), frames(os.path.join(ROOT, "out/hs_001_v2_eevee/shots", s["label"]))
    v2, src = (eev, "EEVEE") if eev and len(eev) >= len(cyc) else (cyc, "Cycles")
    rows.append((s["label"], s.get("template"), v3, v2, src))
pad = 22; W = 6 * TW + 8; sheet = Image.new("RGB", (W, pad + len(rows) * (TH + pad)), (16, 16, 20)); d = ImageDraw.Draw(sheet); f = ImageFont.load_default(15)
d.text((6, 3), "LEFT 3 = v3 three.js shotlib (10/50/90%)   |   RIGHT 3 = v2 Blender", fill=(255, 255, 255), font=f)
for r, (lab, tpl, v3, v2, src) in enumerate(rows):
    y = pad + r * (TH + pad); d.text((6, y + 2), f"{lab}  [{tpl}]", fill=(255, 220, 80), font=f); d.text((3 * TW + 14, y + 2), f"v2 {src}", fill=(160, 200, 255), font=f)
    for j, fs in enumerate((v3, v2)):
        for k, q in enumerate((0.1, 0.5, 0.9)):
            if fs: sheet.paste(tile(fs[min(len(fs) - 1, int(q * (len(fs) - 1)))]), (j * (3 * TW + 8) + k * TW, y + pad - 4))
sheet.save(out, quality=88); print(json.dumps({"ok": True, "out": out, "rows": len(rows), "v2_sources": {r[0]: r[4] for r in rows}}))
