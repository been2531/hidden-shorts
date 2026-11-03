import json
from pathlib import Path

VISUAL_TYPES = {"title", "flow"}

def load(path):
    sb = json.loads(Path(path).read_text())
    errs = []
    for k in ("id", "brand", "lang", "scenes"):
        if k not in sb: errs.append(f"missing {k}")
    if sb.get("brand") not in ("hidden_systems", "failure_autopsy"):
        errs.append("brand must be hidden_systems|failure_autopsy")
    for i, s in enumerate(sb.get("scenes", [])):
        if not s.get("narration", "").strip(): errs.append(f"scene {i}: empty narration")
        v = s.get("visual", {})
        if v.get("type") not in VISUAL_TYPES: errs.append(f"scene {i}: visual.type must be one of {VISUAL_TYPES}")
        if v.get("type") == "flow" and len(v.get("nodes", [])) < 2: errs.append(f"scene {i}: flow needs >=2 nodes")
    if errs: raise ValueError("storyboard invalid: " + "; ".join(errs))
    sb.setdefault("voice", "M1"); sb.setdefault("speed", 1.05)
    return sb
