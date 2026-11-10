import json
from pathlib import Path

VISUAL_TYPES = {"title", "flow", "stats", "route", "timeline", "cause_effect", "footage", "still", "sequence", "shot", "parallax"}
ACTION_TAGS = {"click", "key_insert", "key_turn", "crack", "fold", "cutaway", "xray", "explode", "in_use", "press", "peel", "cut_face"}

REQ = {"flow": ("nodes", 2, 8), "stats": ("items", 1, 3), "route": ("points", 2, 7), "timeline": ("events", 2, 6), "cause_effect": ("causes", 1, 3)}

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
        if v.get("type") in REQ:
            key, lo, hi = REQ[v["type"]]; items = v.get(key, [])
            if not lo <= len(items) <= hi: errs.append(f"scene {i}: {v['type']} needs {lo}-{hi} {key}")
            if any(not str(x.get("label", "")).strip() for x in items): errs.append(f"scene {i}: every {key[:-1]} needs a label")
            if v["type"] == "stats" and any(not x.get("value") for x in items): errs.append(f"scene {i}: stats items need value")
            if v["type"] == "route" and any(not (0 <= x.get("x", -1) <= 1 and 0 <= x.get("y", -1) <= 1) for x in items):
                errs.append(f"scene {i}: route points need x,y in 0..1")
            if v["type"] == "cause_effect" and not str(v.get("effect", {}).get("label", "")).strip():
                errs.append(f"scene {i}: cause_effect needs effect.label")
    for i, s in enumerate(sb.get("scenes", [])):
        v = s.get("visual", {})
        if v.get("type") == "footage" and not v.get("frames"): errs.append(f"scene {i}: footage needs frames (dir or glob)")
        if v.get("type") == "still" and not v.get("image"): errs.append(f"scene {i}: still needs image")
        for x in [v] + list(v.get("shots", [])):
            if x.get("type") == "shot" and not x.get("template"): errs.append(f"scene {i}: shot needs template")
            if x.get("type") == "parallax" and not x.get("image"): errs.append(f"scene {i}: parallax needs image")
        if v.get("type") == "sequence":
            shots = v.get("shots", [])
            if not 1 <= len(shots) <= 4: errs.append(f"scene {i}: sequence needs 1-4 shots")
            if any(x.get("type") not in ("footage", "still", "shot", "parallax") for x in shots): errs.append(f"scene {i}: sequence shots must be footage|still|shot|parallax")
    if errs: raise ValueError("storyboard invalid: " + "; ".join(errs))
    sb.setdefault("voice", "M1"); sb.setdefault("speed", 1.05)
    return sb
