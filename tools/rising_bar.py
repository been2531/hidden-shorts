"""Rising QA bar: per-metric thresholds that only move up as episodes pass.

History: research/metrics/qa_history.jsonl (numbers + episode ids only, no secrets).

threshold = clamp(rolling mean of PASSED episodes -/+ margin) between the fixed
floor and an achievable cap, direction-aware:
  higher-better: max(floor, min(cap, mean - margin))
  lower-better:  min(floor, max(cap, mean + margin))
Fewer than MIN_SAMPLES passed episodes -> the floor. Every threshold returns
its source (floor / rolling / cap) so the report logs which one applied.
"""
from __future__ import annotations

import json
import statistics
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / "research" / "metrics" / "qa_history.jsonl"
WINDOW = 10
MIN_SAMPLES = 3

def _ref_push() -> tuple[float, float]:
    """(fastest, median) per-shot push-in of the reference short, log-scale/s."""
    import json as _json
    try:
        p = _json.loads((Path(__file__).resolve().parents[1] / "research/reference/V7-KnUtGAa4_profile.json").read_text())
        pos = [x for x in p.get("push_rates_s") or [] if x is not None and x > 0]
        if pos:
            return round(max(pos), 4), round(statistics.median(pos), 4)
    except (OSError, ValueError):
        pass
    return 0.0682, 0.0231


_REF_PUSH = _ref_push()

# Logged + thresholded for the record but never blocking.
# push_rate_max retired 2026-11-17 (Snap-Burst + Creep camera supersedes the
# one-slow-push-in rule): still logged for legacy runs, never blocking.
ADVISORY = {"pacing_distance", "pacing_cut_count", "pacing_mean_shot_s", "pacing_fill_median", "push_rate_max"}

# name -> (higher_better, floor, cap, margin). floor = today's fixed gate.
SPEC = {
    "focus_fill_min": (True, 0.65, 0.80, 0.02),
    "hot_cell_emissive": (True, 0.60, 0.85, 0.03),
    "neighbor_warm": (True, 1.0, 3.0, 0.0),
    "clipped_white": (False, 0.02, 0.005, 0.003),
    "loop_first_last_diff": (False, 12.0, 4.0, 1.0),
    "likeness_iou_min": (True, 0.70, 0.90, 0.02),
    # Calibrated on hs_021 (render vs real photos: color 0.13, edge 0.26 at worst
    # view while IoU passes); the rising bar lifts these as passed episodes accrue.
    "likeness_color_sim": (True, 0.10, 0.60, 0.03),
    "likeness_edge_sim": (True, 0.20, 0.70, 0.03),
    # Pacing vs the reference is ADVISORY (owner fixed story order + safe area,
    # so cuts / shot length / full-bleed coverage are template choices): logged
    # with thresholds for the record, never blocking. 0.50 = a-priori line.
    "pacing_distance": (False, 0.50, 0.20, 0.03),
    # Push-in speed: RETIRED as a gate 2026-11-17 (see ADVISORY); kept for the record.
    "push_rate_max": (False, _REF_PUSH[0], _REF_PUSH[1], 0.003),
}


def load_history(path: Path = HISTORY) -> list[dict]:
    if not Path(path).is_file():
        return []
    rows = []
    for line in Path(path).read_text().splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return rows


def thresholds(history=None, path: Path = HISTORY) -> dict:
    rows = load_history(path) if history is None else history
    passed = [r for r in rows if r.get("passed")]
    out = {}
    for name, (hi, floor, cap, margin) in SPEC.items():
        vals = [float(r["metrics"][name]) for r in passed
                if isinstance(r.get("metrics"), dict) and r["metrics"].get(name) is not None][-WINDOW:]
        if len(vals) < MIN_SAMPLES:
            out[name] = {"value": floor, "source": "floor", "n": len(vals), "higher_better": hi}
            continue
        mean = statistics.fmean(vals)
        if hi:
            raw = mean - margin
            val, src = (floor, "floor") if raw <= floor else ((cap, "cap") if raw >= cap else (raw, "rolling"))
        else:
            raw = mean + margin
            val, src = (floor, "floor") if raw >= floor else ((cap, "cap") if raw <= cap else (raw, "rolling"))
        out[name] = {"value": round(val, 4), "source": src, "n": len(vals),
                     "passed_mean": round(mean, 4), "higher_better": hi}
    return out


def extract_metrics(log: dict, truth: dict | None = None) -> dict:
    """Pull episode-level metrics from a produce log (+ optional ground-truth scores)."""
    qa = (log or {}).get("qa") or {}
    em = qa.get("encoded_motion") or (log or {}).get("encoded_motion") or {}
    beats = em.get("shots") or em.get("beats") or em.get("records") or []
    m = {}
    fills = [b.get("fill") for b in beats if isinstance(b, dict) and b.get("fill")]
    if fills:
        m["focus_fill_min"] = round(min(fills), 4)
    hot = [b.get("hot_cell_emissive") for b in beats if isinstance(b, dict) and b.get("hot_cell_emissive") is not None]
    if hot:
        m["hot_cell_emissive"] = round(max(hot), 4)
    warm = [b.get("neighbor_warm") for b in beats if isinstance(b, dict) and b.get("neighbor_warm") is not None]
    if warm:
        m["neighbor_warm"] = float(max(warm))
    clip = [b.get("clipped_white") for b in beats if isinstance(b, dict) and b.get("clipped_white") is not None]
    if clip:
        m["clipped_white"] = round(max(clip), 4)
    if qa.get("loop_first_last_diff") is not None:
        m["loop_first_last_diff"] = float(qa["loop_first_last_diff"])
    for k, v in (truth or {}).items():
        if (k in SPEC or k in ADVISORY) and v is not None:
            m[k] = round(float(v), 4)
    return m


LABEL = {
    "focus_fill_min": "focus fill", "hot_cell_emissive": "hot-cell emissive",
    "neighbor_warm": "neighbor warm tint", "clipped_white": "clipped-white",
    "loop_first_last_diff": "loop_first_last diff", "likeness_iou_min": "likeness iou",
    "likeness_color_sim": "likeness color", "likeness_edge_sim": "likeness edge",
    "pacing_distance": "pacing distance", "push_rate_max": "push-in rate",
}


def gate(metrics: dict, th: dict) -> list[str]:
    """Why strings for metrics that miss the (possibly raised) bar.
    Words match tools/episode_fix_rules.MATCHERS so fixes still apply."""
    why = []
    for name, v in metrics.items():
        t = th.get(name)
        if not t or v is None or name in ADVISORY:
            continue
        hi, lim = t["higher_better"], t["value"]
        bad = v < lim - 1e-9 if hi else v > lim + 1e-9
        if bad:
            op = "<" if hi else ">"
            why.append(f"bar: {LABEL.get(name, name)} {v:.4f} {op} bar {lim:.4f} "
                       f"({t['source']}, n={t['n']})")
    return why


def append(ep: str, metrics: dict, passed: bool, th: dict, extra: dict | None = None,
           path: Path = HISTORY) -> dict:
    row = {"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "episode": ep, "passed": bool(passed),
           "metrics": metrics,
           "thresholds": {k: {"value": v["value"], "source": v["source"]} for k, v in th.items()}}
    if extra:
        row.update({k: v for k, v in extra.items() if k not in ("token", "secret", "key")})
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row
