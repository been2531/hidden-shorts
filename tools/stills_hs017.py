"""1080 captioned look-lock stills for hs_017 (house look applied)."""
import json, shutil, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from amp.shots import apply_house_look
from amp.captions import KEYWORDS, MARGIN_X, MARGIN_R, estimate_bboxes
from amp.config import FONT_TITLE, W, H
from tools.frame_check import composition_check, focus_clear_of_caption

OUT = ROOT / "out/hs_017_macbook_logo/stills_1080"
NAMED = OUT / "named"
CAP = OUT / "captioned"
for d in (NAMED, CAP):
    d.mkdir(parents=True, exist_ok=True)

sb = json.loads((ROOT / "storyboards/hs_017_macbook_logo.json").read_text())
obj = json.loads((ROOT / "shotlib/objects/laptop.json").read_text())
T = float(obj["master_seconds"])

SHOTS = [
    {"idx": 0, "t": 1.00, "label": "01_hook", "caption": "glowing lid again"},
    {"idx": 1, "t": 8.00, "label": "02_explode", "caption": "new MacBook Pro"},
    {"idx": 5, "t": 22.0, "label": "03_oled", "caption": "OLED makes its light"},
    {"idx": 6, "t": 27.2, "label": "04_lamp", "caption": "lamp behind cutout"},
    {"idx": 7, "t": 37.2, "label": "05_end", "caption": "so now you know why"},
]

work = ROOT / "cache/stills_hs017"
shutil.rmtree(work, ignore_errors=True)
work.mkdir(parents=True)
jobs = []
for s in SHOTS:
    scene = sb["scenes"][s["idx"]]
    visual = scene["visual"]
    u = min(s["t"] / T, 0.9997)
    raw = {"window": [u, u + 0.00015]}
    params = apply_house_look(dict(obj), scene, s["idx"], visual, raw, sb)
    params["window"] = raw["window"]
    jobs.append({
        "template": "assembly",
        "params": params,
        "width": W, "height": H, "fps": 30, "seconds": 0.04,
        "out": str(work / s["label"]),
    })
(work / "jobs.json").write_text(json.dumps(jobs))
subprocess.run(
    ["taskset", "-c", "0-2", "nice", "-n", "19", "node", "runner.mjs", str(work / "jobs.json")],
    cwd=ROOT / "shotlib", check=True,
)

INK = (0x22, 0x1E, 0x1C)
PAPER = (0xF3, 0xF0, 0xEA)

def burn(im: Image.Image, text: str) -> tuple[Image.Image, list]:
    boxes = estimate_bboxes([(text, 0, 1)])
    bbox = boxes[0]["bbox"] if boxes else [150, 1250, 930, 1380]
    fs = KEYWORDS["size"]
    while fs > 70 and ImageFont.truetype(FONT_TITLE, fs).getlength(text) > KEYWORDS["max_px"]:
        fs -= 4
    font = ImageFont.truetype(FONT_TITLE, fs)
    # draw stroke on a transparent layer
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x0, y0, x1, y1 = bbox
    # use actual text bbox bottom-aligned to y1
    tb = d.textbbox((0, 0), text, font=font)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    x = max(MARGIN_X, min((W - tw) / 2, W - MARGIN_R - tw)) - tb[0]
    y = y1 - th - tb[1]
    # paper edge
    for dx in range(-4, 5):
        for dy in range(-4, 5):
            if dx*dx + dy*dy <= 20:
                d.text((x + dx, y + dy), text, font=font, fill=PAPER + (255,))
    d.text((x, y), text, font=font, fill=INK + (255,))
    out = im.convert("RGBA")
    out = Image.alpha_composite(out, layer).convert("RGB")
    return out, [x0, y0, x1, y1]

results = []
for s in SHOTS:
    src = sorted(list((work / s["label"]).glob("*.png")) + list((work / s["label"]).glob("*.jpg")))[0]
    im = Image.open(src).convert("RGB")
    named = NAMED / f"{s['label']}.jpg"
    im.save(named, quality=92)
    cap_im, cb = burn(im, s["caption"])
    capped = CAP / f"{s['label']}_captioned.jpg"
    cap_im.save(capped, quality=92)
    comp = composition_check(named)
    focus = focus_clear_of_caption(named, cb)
    rec = {
        "label": s["label"], "t": s["t"], "named": str(named), "captioned": str(capped),
        "caption_bbox": cb, "composition": comp, "focus": focus,
    }
    results.append(rec)
    print(s["label"], "comp", comp.get("ok"), comp.get("why"),
          "ocy", comp.get("occupied_center_y"), "empty", comp.get("empty_ratio"),
          "focus", focus.get("ok"), focus.get("reason"), "fb", focus.get("focus"))

# thumbnail candidate = secret-part cells (not *_final)
thumbs = ROOT / "out/thumbs"
thumbs.mkdir(parents=True, exist_ok=True)
secret = Image.open(NAMED / "04_lamp.jpg")
# crop a punchier 9:16 around the upper-middle (cells), keep 9:16
w, h = secret.size
# slight center crop / no text
secret.save(thumbs / "hs_017_secret.jpg", quality=92)
print("thumb", thumbs / "hs_017_secret.jpg")
(OUT / "qa.json").write_text(json.dumps(results, indent=2, default=str))
print("wrote", OUT)
