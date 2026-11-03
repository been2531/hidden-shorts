"""Resolve storyboard visuals of type `shot` (shotlib three.js templates) and `parallax` (still -> 2.5D move)
into cached frame directories, then rewrite them as `footage` so visuals.py needs no changes.
Cache key = template + params + seconds + size/fps + shotlib code version -> unchanged shots are free on re-runs/other episodes.
CLI: python3 -m amp.shots storyboards/x.json   (renders/caches only, prints JSON summary)"""
import hashlib, json, os, subprocess, sys, time
from pathlib import Path
from .config import ROOT, NICE

SHOTLIB = ROOT / "shotlib"; CACHE = ROOT / "cache"
CPUS = os.environ.get("AMP_CPUS", "0-2")          # pin Chrome to 3 cores; nice 19 yields to Shorts Manager

def _code_version(template):
    """Hash of the template + every shotlib module it imports (recursively) + the always-loaded page/stage/runner.
    Editing an unrelated core file does not invalidate other templates' caches."""
    import re
    seen, stack = set(), [SHOTLIB / "templates" / f"{template}.js", SHOTLIB / "core" / "page.js", SHOTLIB / "core" / "stage.js"]
    while stack:
        f = stack.pop().resolve()
        if f in seen or not f.exists(): continue
        seen.add(f)
        for m in re.findall(r"from\s+['\"](\.{1,2}/[^'\"]+)['\"]", f.read_text()): stack.append(f.parent / m)
    h = hashlib.sha1()   # runner.mjs excluded: it does not change pixels
    for f in sorted(seen) + [SHOTLIB / "stage.html"]: h.update(f.name.encode()); h.update(f.read_bytes())
    return h.hexdigest()[:10]

def _walk(sb):
    for s in sb["scenes"]:
        v = s["visual"]
        if v.get("type") == "sequence":
            for k, x in enumerate(v["shots"]): yield v["shots"], k, x
        else: yield s, "visual", v

def _key(d): return hashlib.sha1(json.dumps(d, sort_keys=True).encode()).hexdigest()[:12]

def resolve(sb, log=print):
    d = sb.get("shot_defaults", {}); W, H, FPS = d.get("width", 1080), d.get("height", 1920), d.get("fps", 30)
    jobs, rep, t0 = [], {"shots": [], "cache_hits": 0, "rendered": 0}, time.time()
    todo = []
    for owner, slot, v in list(_walk(sb)):
        if v.get("type") == "shot":
            if v.get("object"):   # reusable object/scene JSON (e.g. shotlib/objects/<name>.json for `assembly`); inline params override
                v["params"] = {**json.loads((SHOTLIB / "objects" / f"{v['object']}.json").read_text()), **v.get("params", {})}
            spec = {"template": v["template"], "params": v.get("params", {}), "seconds": v.get("seconds", 3.0), "width": v.get("width", W), "height": v.get("height", H), "fps": v.get("fps", FPS)}
            spec["version"] = _code_version(v["template"]); out = CACHE / "shots" / f"{v['template']}_{_key(spec)}"
            hit = (out / "shot.json").exists() and json.loads((out / "shot.json").read_text())["timing"].get("ok")
            if not hit and not any(j["out"] == str(out) for j in jobs): jobs.append({**spec, "out": str(out)})
            todo.append((owner, slot, v, out, spec["fps"], hit))
        elif v.get("type") == "parallax":
            from . import parallax
            out, hit, info = parallax.render_cached(v, W, H, FPS, CACHE / "parallax")
            todo.append((owner, slot, v, out, FPS, hit)); rep.setdefault("parallax", []).append(info)
    if jobs:
        jf = CACHE / "jobs.json"; jf.parent.mkdir(parents=True, exist_ok=True); jf.write_text(json.dumps(jobs))
        cmd = NICE + (["taskset", "-c", CPUS] if CPUS else []) + ["node", str(SHOTLIB / "runner.mjs"), str(jf)]
        p = subprocess.run(cmd, capture_output=True, text=True, cwd=SHOTLIB)
        lines = [json.loads(l) for l in p.stdout.splitlines() if l.startswith("{")]
        bad = [l for l in lines if not l.get("summary") and not l.get("ok")]
        if p.returncode or bad: raise RuntimeError(f"shot render failed rc={p.returncode}: {bad or p.stderr[-800:]}")
        rep["runner"] = [l for l in lines if not l.get("summary")]
    pen_on = sb.get("look") == "pen"
    if pen_on:
        from . import pen
        from .config import W as OW, H as OH
        rep["pen"] = {"shots": 0, "hits": 0, "seconds": 0.0, "frames": 0}
    for owner, slot, v, out, fps, hit in todo:
        if pen_on:   # look "pen": swap rendered frames for pen-ink frames (cached separately; the 3D render cache is reused)
            pout, phit, pdt = pen.cached(out, CACHE / "pen", OW, OH, params=({"style": sb["pen_style"]} if sb.get("pen_style") else {}) | (v.get("pen") or {}) or None)
            rep["pen"]["shots"] += 1; rep["pen"]["hits"] += int(phit); rep["pen"]["seconds"] += pdt
            if not phit: rep["pen"]["frames"] += json.loads((pout / "pen.json").read_text())["frames"]
            out = pout
        nv = {"type": "footage", "frames": str(out), "src_fps": fps, "fit": v.get("fit", True), "label": v.get("label", out.name)}
        for k in ("cue", "key", "offset", "speed"):
            if k in v: nv[k] = v[k]
        nv["_from"] = {"type": v["type"], "template": v.get("template"), "cache": out.name, "hit": bool(hit),
                       "object": v.get("object"), "window": (v.get("params") or {}).get("window")}   # kept for sfx at_master mapping
        owner[slot] = nv
        rep["shots"].append({"label": nv["label"], "type": v["type"], "template": v.get("template"), "cache": out.name, "hit": bool(hit)})
        rep["cache_hits" if hit else "rendered"] += 1
    rep["wall_s"] = round(time.time() - t0, 2)
    return rep

if __name__ == "__main__":
    from . import storyboard
    sb = storyboard.load(sys.argv[1]); r = resolve(sb); r.pop("runner", None); print(json.dumps(r, indent=1))
