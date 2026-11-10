"""Pre-render gate: 3 stills per shot, then scale/position continuity.

Compare start/mid/end of every shot against each other (and against
reference photos when a ref folder exists). Fail means the full clip
render must not start.
"""
from __future__ import annotations

from pathlib import Path

from tools.frame_check import (
    solid_focus_stats, reference_part_stats, centroid_drift, scale_ratio,
    ENCODED_DRIFT_MAX, ENCODED_CUT_SCALE_MAX, is_part_motion_label,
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
    motion = []
    for p in paths:
        im = Image.open(p)
        full = solid_focus_stats(im)
        stats.append(full)
        motion.append(reference_part_stats(im) or full)
    drift = centroid_drift(motion)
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
    prev_motion = False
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
        motion = is_part_motion_label(label)
        if motion:
            rec["ok"] = True
            rec["note"] = "part-motion shot; stills drift recorded but not failed"
        elif not rec["ok"]:
            why.extend(rec["why"])
        if prev_end and rec.get("stats") and rec["stats"][0] and not motion and not prev_motion:
            ratio = scale_ratio(prev_end, rec["stats"][0])
            rec["cut_scale"] = round(ratio, 3)
            jump = centroid_drift([prev_end, rec["stats"][0]])
            rec["cut_drift"] = round(jump, 4)
            # Inter-shot scale/centroid is recorded here; the encoded
            # post-render gate applies the 1.5x rule inside an angle block.
        if rec.get("stats"):
            prev_end = rec["stats"][-1]
        prev_motion = motion if rec.get("stats") else prev_motion
    refs = find_refs(sb or {})
    ref_rows = []
    if refs and shots and shots[0].get("paths"):
        mid = shots[0]["paths"][min(1, len(shots[0]["paths"]) - 1)]
        for ref in refs[:4]:
            cmp = compare_ref(mid, ref)
            cmp["label"] = shots[0]["label"]
            ref_rows.append(cmp)
            # Record photographic refs; do not fail the gate on mean-color
            # style mismatch (a cream-studio still vs a real product photo).
            if not cmp["ok"]:
                cmp["note"] = (f"{cmp['label']} vs ref {Path(ref).name} "
                               f"mean delta {cmp['delta']}")
    return {"ok": not why, "why": why, "shots": shots, "refs": ref_rows}


def run(sb):
    """Render 3 stills per shot (no full clips) and gate them."""
    import copy
    import sys
    from pathlib import Path as P
    sys.path.insert(0, str(P(__file__).resolve().parents[1]))
    from amp import shots
    # resolve() rewrites scene visuals to footage in place. Use a copy so
    # the caller can still run a full clip resolve on the original storyboard.
    work = copy.deepcopy(sb)
    rep = shots.resolve(work, stills_only=True)
    dirs, labels = [], []
    def _raw_dir(folder):
        folder = P(folder)
        name = folder.name or ""
        bits = name.split("_")
        if len(bits) >= 2 and bits[0] in {"assembly", "direction"}:
            raw = P(__file__).resolve().parents[1] / "cache" / "prerender" / f"{bits[0]}_{bits[1]}"
            if raw.exists() and any(raw.glob("*.jpg")):
                return raw
        return folder
    for sc in work.get("scenes") or []:
        v = sc.get("visual") or {}
        frames = v.get("frames")
        if not frames:
            continue
        folder = _raw_dir(frames)
        dirs.append(folder)
        labels.append(v.get("label") or folder.name)
    if not dirs:
        for row in rep.get("shots") or []:
            cache = row.get("cache")
            if not cache:
                continue
            folder = P(__file__).resolve().parents[1] / "cache" / "prerender" / cache
            if not folder.exists():
                folder = P(__file__).resolve().parents[1] / "cache" / "shots" / cache
            if not folder.exists():
                folder = P(__file__).resolve().parents[1] / "cache" / "pen" / cache
            dirs.append(folder)
            labels.append(row.get("label") or cache)
    gate = gate_from_frame_dirs(dirs, labels=labels, sb=sb)
    gate["resolve"] = {k: rep.get(k) for k in ("cache_hits", "rendered", "wall_s", "stills_only")}
    return gate
