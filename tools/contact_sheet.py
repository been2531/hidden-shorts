#!/usr/bin/env python3
"""Render 4–8 key stills of a storyboard into one contact sheet (the inner look loop).

    nice -n 19 python3 tools/contact_sheet.py storyboards/hs_018_ai_glasses.json

Picks hook, explode, evenly spaced middle beats and the loop pose. Applies
amp.shots.apply_house_look. Default size is 540×960 so a sheet finishes in
tens of seconds, not minutes. Writes out/<id>/contact_sheet.jpg plus
individual frames and a manifest JSON.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from amp.shots import apply_house_look  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402


def _object_params(sb: dict, scene: dict) -> dict:
    v = scene.get("visual") or {}
    raw = dict(v.get("params") or {})
    name = v.get("object")
    if name:
        path = ROOT / "shotlib" / "objects" / f"{name}.json"
        base = json.loads(path.read_text())
        return {**base, **raw}, raw
    return raw, raw


def _master_seconds(sb: dict, obj: dict) -> float:
    if obj.get("master_seconds"):
        return float(obj["master_seconds"])
    total = sum(float((sc.get("visual") or {}).get("seconds") or 2.5) for sc in sb["scenes"])
    return total or 40.0


def pick_keys(sb: dict, n: int = 6) -> list[dict]:
    """Return [{t, idx, label}] of 4–8 sample times on the object master clock."""
    n = max(4, min(8, int(n)))
    scenes = sb["scenes"]
    expl = sb.get("explode_starts_s")
    if expl is None:
        expl = (scenes[0] or {}).get("explode_starts_s")
    expl = float(expl if expl is not None else 1.0)
    marks = []
    t = 0.0
    for i, sc in enumerate(scenes):
        sec = float((sc.get("visual") or {}).get("seconds") or 2.5)
        mid = t + min(max(0.3, sec * 0.35), max(0.15, sec - 0.05))
        label = "hook" if i == 0 else ("end" if i == len(scenes) - 1 else f"s{i:02d}")
        marks.append({"t": mid, "idx": i, "label": label})
        t += sec
    marks[0] = {"t": expl if expl > 0 else marks[0]["t"], "idx": 0, "label": "hook"}
    explode_t = expl + 1.2
    explode = next((m for m in marks[1:] if m["t"] >= explode_t), marks[min(1, len(marks) - 1)])
    explode = dict(explode, label="explode")
    chosen = [marks[0]]
    if explode["idx"] != marks[0]["idx"]:
        chosen.append(explode)
    last = dict(marks[-1], label="end")
    middles = [m for m in marks[1:-1] if m["idx"] not in {c["idx"] for c in chosen}]
    slots_left = max(0, n - len(chosen) - 1)
    if middles and slots_left:
        if len(middles) <= slots_left:
            pick = middles
        else:
            step = (len(middles) - 1) / max(1, slots_left - 1) if slots_left > 1 else 0
            pick = [middles[round(i * step)] for i in range(slots_left)]
        for m in pick:
            if m["idx"] not in {c["idx"] for c in chosen}:
                chosen.append(m)
    if last["idx"] not in {c["idx"] for c in chosen}:
        chosen.append(last)
    # stable order by time, cap 8
    seen = set()
    out = []
    for m in sorted(chosen, key=lambda x: (x["t"], x["idx"])):
        if m["idx"] in seen:
            continue
        seen.add(m["idx"])
        out.append(m)
    return out[:8]


def render_stills(sb: dict, keys: list[dict], width: int, height: int, work: Path) -> list[dict]:
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    jobs = []
    meta = []
    for i, key in enumerate(keys):
        scene = sb["scenes"][key["idx"]]
        visual = scene.get("visual") or {}
        obj, raw = _object_params(sb, scene)
        T = _master_seconds(sb, obj)
        u = min(float(key["t"]) / max(T, 0.01), 0.9997)
        raw_window = {"window": [u, u + 0.00015]}
        params = dict(obj)
        if (visual.get("template") or "") == "assembly" or visual.get("object"):
            params = apply_house_look(params, scene, key["idx"], visual, raw, sb)
        params["window"] = raw_window["window"]
        label = f"{i:02d}_{key['label']}"
        out = work / label
        jobs.append({
            "template": visual.get("template") or "assembly",
            "params": params,
            "width": width,
            "height": height,
            "fps": 30,
            "seconds": 0.04,
            "out": str(out),
        })
        meta.append({**key, "label": label, "u": u, "out": str(out)})
    (work / "jobs.json").write_text(json.dumps(jobs))
    cmd = ["taskset", "-c", "0-2", "nice", "-n", "19", "node", "runner.mjs", str(work / "jobs.json")]
    p = subprocess.run(cmd, cwd=ROOT / "shotlib", capture_output=True, text=True)
    if p.returncode != 0:
        tail = (p.stdout or "")[-600:] + (p.stderr or "")[-400:]
        raise RuntimeError(f"still render failed rc={p.returncode}: {tail}")
    for row in meta:
        folder = Path(row["out"])
        frames = sorted(list(folder.glob("*.jpg")) + list(folder.glob("*.png")))
        if not frames:
            raise RuntimeError(f"no frame written in {folder}")
        row["frame"] = str(frames[0])
    return meta


def compose_sheet(meta: list[dict], dest: Path, thumb_w: int = 270) -> Path:
    ims = []
    font = ImageFont.load_default()
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14)
    except OSError:
        pass
    for row in meta:
        im = Image.open(row["frame"]).convert("RGB")
        th = round(thumb_w * im.size[1] / im.size[0])
        thumb = im.resize((thumb_w, th), Image.LANCZOS)
        d = ImageDraw.Draw(thumb)
        tag = f"{row['t']:.1f}s {row['label']}"
        d.rectangle([0, 0, thumb_w, 22], fill=(20, 20, 20))
        d.text((6, 3), tag[:36], fill=(255, 230, 120), font=font)
        ims.append(thumb)
        row["thumb_size"] = list(thumb.size)
    cols = min(4, len(ims) or 1)
    rows = (len(ims) + cols - 1) // cols
    tw, th = ims[0].size
    sheet = Image.new("RGB", (cols * tw, rows * th), (244, 239, 228))
    for i, im in enumerate(ims):
        sheet.paste(im, ((i % cols) * tw, (i // cols) * th))
    dest.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(dest, quality=88)
    return dest


def run(sb_path: Path, n: int = 6, width: int = 540, height: int = 960, out: Path | None = None) -> dict:
    sb = json.loads(sb_path.read_text())
    keys = pick_keys(sb, n=n)
    oid = sb.get("id") or sb_path.stem
    dest_dir = ROOT / "out" / oid
    dest_dir.mkdir(parents=True, exist_ok=True)
    work = dest_dir / "contact_sheet_work"
    frames_dir = dest_dir / "contact_sheet_frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True)
    meta = render_stills(sb, keys, width, height, work)
    saved = []
    for row in meta:
        dest = frames_dir / f"{row['label']}.jpg"
        Image.open(row["frame"]).convert("RGB").save(dest, quality=90)
        row["saved"] = str(dest)
        saved.append(str(dest))
    sheet = Path(out) if out else dest_dir / "contact_sheet.jpg"
    if not sheet.is_absolute():
        sheet = ROOT / sheet
    compose_sheet(meta, sheet)
    report = {
        "id": oid,
        "sheet": str(sheet),
        "frames": saved,
        "keys": [{"t": m["t"], "idx": m["idx"], "label": m["label"]} for m in meta],
        "size": [width, height],
    }
    (dest_dir / "contact_sheet.json").write_text(json.dumps(report, indent=1))
    report["report"] = str(dest_dir / "contact_sheet.json")
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("storyboard")
    ap.add_argument("--n", type=int, default=6, help="number of stills, 4–8 (default 6)")
    ap.add_argument("--width", type=int, default=540)
    ap.add_argument("--height", type=int, default=960)
    ap.add_argument("--out", help="path for the combined sheet JPEG")
    args = ap.parse_args(argv)
    path = Path(args.storyboard)
    if not path.is_absolute():
        path = (ROOT / path) if (ROOT / path).exists() else path
    try:
        rep = run(path, n=args.n, width=args.width, height=args.height,
                  out=Path(args.out) if args.out else None)
    except Exception as e:
        print(json.dumps({"exit": 11, "error": str(e)[:800]}))
        return 11
    print(f"{rep['id']}: CONTACT_SHEET  {len(rep['frames'])} stills  {rep['sheet']}")
    for k in rep["keys"]:
        print(f"  {k['label']:16s}  t={k['t']:.2f}s  scene {k['idx']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
