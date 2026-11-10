"""Pre-render gate: 3 stills per shot, then scale/position continuity.

Compare start/mid/end of every shot against each other (and against
reference photos when a ref folder exists). Fail means the full clip
render must not start.
"""
from __future__ import annotations

from pathlib import Path

from tools.frame_check import (
    solid_focus_stats, centroid_drift, scale_ratio,
    ENCODED_DRIFT_MAX, ENCODED_CUT_SCALE_MAX,
)


def _shot_stills(folder: Path):
    frames = sorted(folder.glob("*.jpg"))
    if len(frames) < 2:
        return []
    if len(frames) == 3:
        return frames
    return [frames[0], frames[len(frames) // 2], frames[-1]]


def check_shot_stills(paths, label="shot", drift_max=ENCODED_DRIFT_MAX):
    from PIL import Image
    stats = []
    for p in paths:
        stats.append(solid_focus_stats(Image.open(p)))
    drift = centroid_drift(stats)
    why = []
    if drift > drift_max + 1e-9:
        why.append(f"{label} stills centroid drifts {drift:.3f} (max {drift_max})")
    return {"ok": not why, "why": why, "drift": round(drift, 4), "label": label, "stats": stats}


def compare_ref(still_path, ref_path, max_mean_delta=48.0):
    """Loose photographic check: mean color of the still vs a reference image."""
    from PIL import Image
    import numpy as np
    a = np.asarray(Image.open(still_path).convert("RGB").resize((128, 128))).astype(float)
    b = np.asarray(Image.open(ref_path).convert("RGB").resize((128, 128))).astype(float)
    delta = float(np.abs(a - b).mean())
    return {"ok": delta <= max_mean_delta, "delta": round(delta, 2), "ref": str(ref_path)}


def find_refs(sb):
    refs = []
    raw = sb.get("ref_dir") or sb.get("reference_dir")
    if raw:
        d = Path(raw)
        if not d.is_absolute():
            d = Path(__file__).resolve().parents[1] / d
        refs.extend(sorted(d.glob("*.jpg")) + sorted(d.glob("*.png")))
    sid = sb.get("id")
    if sid:
        d = Path(__file__).resolve().parents[1] / "storyboards" / sid
        if d.is_dir():
            refs.extend(sorted(d.glob("ref*.jpg")) + sorted(d.glob("ref*.png")))
    return refs


def gate_from_frame_dirs(dirs, labels=None, sb=None,
                         drift_max=ENCODED_DRIFT_MAX,
                         cut_scale_max=ENCODED_CUT_SCALE_MAX):
    why = []
    shots = []
    prev_end = None
    for i, folder in enumerate(dirs):
        folder = Path(folder)
        label = (labels[i] if labels and i < len(labels) else folder.name)
        paths = _shot_stills(folder)
        if len(paths) < 2:
            why.append(f"{label}: need start/mid/end stills")
            continue
        rec = check_shot_stills(paths, label, drift_max=drift_max)
        rec["paths"] = [str(p) for p in paths]
        shots.append(rec)
        if not rec["ok"]:
            why.extend(rec["why"])
        if prev_end and rec.get("stats") and rec["stats"][0]:
            ratio = scale_ratio(prev_end, rec["stats"][0])
            rec["cut_scale"] = round(ratio, 3)
            if ratio > cut_scale_max + 1e-9:
                why.append(f"cut into {label} stills scale {ratio:.2f}x (max {cut_scale_max}x)")
            jump = centroid_drift([prev_end, rec["stats"][0]])
            rec["cut_drift"] = round(jump, 4)
            if jump > 0.05 + 1e-9:
                why.append(f"cut into {label} stills centroid jumps {jump:.3f}")
        if rec.get("stats"):
            prev_end = rec["stats"][-1]
    refs = find_refs(sb or {})
    ref_rows = []
    if refs and shots and shots[0].get("paths"):
        mid = shots[0]["paths"][min(1, len(shots[0]["paths"]) - 1)]
        for ref in refs[:4]:
            cmp = compare_ref(mid, ref)
            cmp["label"] = shots[0]["label"]
            ref_rows.append(cmp)
            if not cmp["ok"]:
                why.append(f"{cmp['label']} vs ref {Path(ref).name} mean delta {cmp['delta']}")
    return {"ok": not why, "why": why, "shots": shots, "refs": ref_rows}


def run(sb):
    """Render 3 stills per shot (no full clips) and gate them."""
    import sys
    from pathlib import Path as P
    sys.path.insert(0, str(P(__file__).resolve().parents[1]))
    from amp import shots
    rep = shots.resolve(sb, stills_only=True)
    dirs, labels = [], []
    for row in rep.get("shots") or []:
        cache = row.get("cache")
        if not cache:
            continue
        folder = P(__file__).resolve().parents[1] / "cache" / "prerender" / cache
        if not folder.exists():
            folder = P(__file__).resolve().parents[1] / "cache" / "shots" / cache
        dirs.append(folder)
        labels.append(row.get("label") or cache)
    gate = gate_from_frame_dirs(dirs, labels=labels, sb=sb)
    gate["resolve"] = {k: rep.get(k) for k in ("cache_hits", "rendered", "wall_s", "stills_only")}
    return gate
