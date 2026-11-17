"""Rule-based self-fix for Hidden Systems finishes (Fitness Studio pipeline pattern).

QA why-string -> check {name, shot, metric, fix, delta}. apply_rules() steps
clamped params on the failed shots only (shot cache keys change only there),
logs every step to fixes.json, and stops on the root-cause guard:

  * no rule for a failing check            -> needs_human
  * every applicable param already clamped -> exhausted
  * the new param set was already tried    -> repeat params
  * last fix did not move its metric       -> metric unchanged

Nothing here renders. tools/finish_episode.py drives the 540 preview loop.
"""
from __future__ import annotations

import copy
import json
import re
import time
from pathlib import Path

# param -> (default, lo, hi). Paths are inside visual.params of a scene.
PARAMS = {
    "framer_dist_scale": (1.0, 0.82, 1.28),
    "fill_aim": (0.72, 0.62, 0.82),
    "target_lift": (0.0, 0.0, 0.12),
    "heat_emit_scale": (1.0, 0.7, 1.8),
    "heat_light_scale": (1.0, 0.2, 1.0),
    "stage.exposure": (0.9, 0.55, 1.1),
    "timeline.ghost_alpha0": (0.30, 0.08, 0.40),
    "loop_use_hook_camera": (True, None, None),
    # Per-shot push-in distance scale (engine pushScaleOf). Never zero: still a
    # one-way push; the start pose (t=0) is unchanged so it stays framed.
    "push_scale": (1.0, 0.15, 1.0),
    # --- story engine (hs_story_v1, spec 2026-11-17). Paths are beat params
    # (tools/story_episode.BEAT_PARAM); "episode" overrides hit every beat.
    "story_fill_aim": (0.68, 0.50, 0.80),
    "story_target_lift": (0.0, -0.10, 0.15),
    "story_burst_s": (0.7, 0.6, 0.8),
    "story_ease_smooth": (0, 0, 1),
    "story_creep_zoom": (0.018, 0.004, 0.06),
    "story_creep_orbit": (1.2, -4.0, 4.0),
    "label_slot": (-1, -1, 7),
    "label_lead_s": (0.0, 0.0, 0.45),
    "plate_pad_scale": (1.0, 1.0, 1.6),
    "story_bottom_margin": (0.02, 0.0, 0.10),
    # 2D mode (flat2d): flow particle speed, line weight, supersampling
    "story2d_flow_speed": (1.0, 0.5, 2.0),
    "story2d_line_scale": (1.0, 1.0, 1.6),
    "story2d_supersample": (3, 2, 4),
    "story2d_snap_attack_s": (0.05, 0.05, 0.2),
}

# fix id -> ordered alternatives; each alternative is [(param, delta|("set", v))].
# The first alternative that changes something wins (e.g. raise target, then pull back).
RULES = {
    "framer_closer": [[("framer_dist_scale", -0.05)], [("fill_aim", +0.03)]],
    "framer_farther": [[("framer_dist_scale", +0.05)], [("fill_aim", -0.03)]],
    "caption_clear": [[("target_lift", +0.03)], [("framer_dist_scale", +0.05)]],
    "exposure_down": [[("heat_light_scale", -0.25), ("stage.exposure", -0.06)]],
    "exposure_up": [[("stage.exposure", +0.05)]],
    "heat_emit_up": [[("heat_emit_scale", +0.25)]],
    "ghost_opacity_down": [[("timeline.ghost_alpha0", -0.06)]],
    "loop_hook_camera": [[("loop_use_hook_camera", ("set", True))]],
    # Proportional: rate ~ push distance, so scale by threshold/measured with a
    # 10% margin, landing just under the reference limit in one step.
    "push_slower": [[("push_scale", ("ratio", 0.9))]],
    # story engine rules (one bounded step per iteration)
    "story_closer": [[("story_fill_aim", +0.05)]],
    "story_farther": [[("story_fill_aim", -0.05)]],
    "story_lift": [[("story_target_lift", +0.04)]],
    # Product in the bottom 15 %: widen the clear margin (framing lifts the
    # product), then frame wider if it is taller than the clear band.
    "story_clear_bottom": [[("story_bottom_margin", +0.03)], [("story_fill_aim", -0.05)]],
    "label_reslot": [[("label_slot", +1)]],
    "label_lead": [[("label_lead_s", +0.15)]],
    "plate_pad_up": [[("plate_pad_scale", +0.15)]],
    "burst_soften": [[("story_ease_smooth", ("set", 1))], [("story_burst_s", +0.1)]],
    "creep_up": [[("story_creep_zoom", +0.01)], [("story_creep_orbit", +0.8)]],
    # 2D mode
    "flow_faster": [[("story2d_flow_speed", +0.25)]],
    "flow_slower": [[("story2d_flow_speed", -0.2)]],
    "line_thicker": [[("story2d_line_scale", +0.15)]],
    "supersample_up": [[("story2d_supersample", +1)], [("story2d_line_scale", +0.15)]],
    "snap_soften": [[("story2d_snap_attack_s", +0.04)]],
}

# metric direction each fix should move (+1 up, -1 down) for the guard.
FIX_EXPECT = {
    "framer_closer": +1, "framer_farther": -1, "caption_clear": -1,
    "exposure_down": -1, "exposure_up": +1, "heat_emit_up": +1,
    "ghost_opacity_down": -1, "loop_hook_camera": -1, "push_slower": -1,
    "story_closer": +1, "story_farther": -1, "story_lift": -1, "story_clear_bottom": -1, "label_reslot": -1,
    "label_lead": +1, "plate_pad_up": +1, "burst_soften": -1, "creep_up": -1,
    "flow_faster": +1, "flow_slower": -1, "line_thicker": +1, "supersample_up": +1, "snap_soften": -1,
}

# Framing changes must hit every shot that shares the camera (hook <-> loop).
LINKED_SHOTS = {"hook_latch": ["loop_reassembled"], "loop_reassembled": ["hook_latch"]}
FRAMING_FIXES = {"framer_closer", "framer_farther", "caption_clear", "loop_hook_camera"}

KNOWN_LABELS = ("hook_latch", "shell_fade", "cells_focus", "heat_spread", "pcm_hold", "loop_reassembled")

# (needles, fix id, kind). First match wins; order matters.
MATCHERS = (
    # --- 2D mode (flat2d.gates) - before the generic story matchers.
    (("principle part small",), "story_closer", "principle_small"),
    (("principle part offscreen", "lens clipping"), "story_farther", "lens_clip"),
    (("principle part hidden", "hook event late", "loop state mismatch", "chain part offscreen", "idle hold",
      "opening real"),
     None, "struct2d"),
    (("flow motion low",), "flow_faster", "flow_motion"),
    (("flow strobe",), "flow_slower", "flow_strobe"),
    (("stroke thin",), "line_thicker", "stroke"),
    (("aliasing",), "supersample_up", "aliasing"),
    (("part snap",), "snap_soften", "part_snap"),
    # --- story engine QC (overlay_qc.qc) - matched first; strings start "qc:".
    (("occupancy high",), "story_farther", "occupancy_high"),
    (("occupancy",), "story_closer", "occupancy"),
    (("offscreen clipping",), "story_farther", "offscreen"),
    (("product bottom band",), "story_clear_bottom", "product_bottom"),
    (("bottom band intrusion",), "story_lift", "bottom_band"),
    (("label overlap", "label safe margin", "label bottom band", "marker bottom band"), "label_reslot", "label_place"),
    (("text dwell",), "label_lead", "text_dwell"),
    (("plate pad",), "plate_pad_up", "plate_pad"),
    (("jolt frame",), "burst_soften", "jolt"),
    (("frozen",), "creep_up", "frozen"),
    # Structural / editorial / probable bugs: no param rule -> needs_human.
    (("text lock moved", "label jump", "labels per screen", "label words", "label width"), None, "label_struct"),
    (("background missing", "empty frames"), None, "background"),
    (("loop seam",), None, "loop_seam"),
    (("loudness", "true peak", "narration present", "audio stream missing"), None, "audio"),
    (("duration", "size "), None, "format"),
    (("render failed",), None, "render"),
    # Pacing vs the reference short is editorial (cuts, shot lengths) or capped by
    # the house safe-area rule (coverage): no param rule, always needs_human.
    (("push-in rate",), "push_slower", "push_rate"),
    (("pacing ",), None, "pacing"),
    (("loop_first_last", "loop end pose", "loop_reassembled y0", "hook_camera mismatch",
      "loop end fill"), "loop_hook_camera", "loop"),
    (("clipped-white", "clip_white"), "exposure_down", "clipped_white"),
    (("hot-cell emissive",), "heat_emit_up", "hot_cell_emissive"),
    (("warm tint",), "heat_emit_up", "neighbor_warm"),
    (("focus contrast", "ghost contrast", "unoccluded area", "haze"), "ghost_opacity_down", "ghost_contrast"),
    (("caption band", "caption y=", "intersects caption", "crosses caption", "product bottom"),
     "caption_clear", "caption"),
    (("above", "may clip", "fill too high", "exceeds fill"), "framer_farther", "fill_high"),
    (("focus fill", "hook still fill", "fill ", "too small", "below"), "framer_closer", "fill_low"),
    (("likeness luma high",), "exposure_down", "likeness_luma"),
    (("likeness luma low",), "exposure_up", "likeness_luma"),
)
_NUM = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?")


def _strip_prefix(w: str) -> str:
    return re.sub(r"^(qa|postrender|prerender|bar|truth|qc):\s*", "", str(w).strip())


def shot_of(why: str) -> str | None:
    m = re.search(r"\bbeat \d+ ([a-z][a-z0-9_]*)", why)
    if m:
        return m.group(1)
    for lab in KNOWN_LABELS:
        if lab in why:
            return lab
    if "hook still" in why or "hook-to-next" in why:
        return "hook_latch"
    return None


def metric_of(why: str) -> float | None:
    body = re.sub(r"\bbeat \d+ [a-z0-9_]+", "", why)
    m = _NUM.search(body)
    return float(m.group(0)) if m else None


# A metric this many times off its threshold is a measurement/engine bug,
# not something a bounded param nudge can close: escalate instead.
PROBABLE_BUG_RATIO = 3.0
# Positional or signed checks where a ratio means nothing.
NO_RATIO_KINDS = {"caption", "loop", "likeness_luma", "offscreen", "bottom_band", "product_bottom", "label_place",
                  "jolt", "frozen", "text_dwell", "plate_pad"}

_THR = (  # (regex, higher_better)
    (re.compile(r"\(min ([0-9]*\.?[0-9]+)\)"), True),
    (re.compile(r"< bar ([0-9]*\.?[0-9]+)"), True),
    (re.compile(r"> bar ([0-9]*\.?[0-9]+)"), False),
    (re.compile(r"exceeds ([0-9]*\.?[0-9]+)"), False),
    (re.compile(r"above ([0-9]*\.?[0-9]+)"), False),
    (re.compile(r"[0-9]*\.?[0-9]+\s*<\s*([0-9]*\.?[0-9]+)"), True),
    (re.compile(r"[0-9]*\.?[0-9]+\s*>\s*([0-9]*\.?[0-9]+)"), False),
)


def threshold_of(why: str):
    """(threshold, higher_better) parsed from a why string, or (None, None)."""
    body = re.sub(r"\bbeat \d+ [a-z0-9_]+", "", why)
    for rx, hb in _THR:
        m = rx.search(body)
        if m:
            return float(m.group(1)), hb
    return None, None


def off_ratio(metric, thr, higher_better) -> float | None:
    """How many times worse than the threshold (1 = at the line)."""
    if metric is None or thr is None or higher_better is None:
        return None
    if higher_better:
        return float("inf") if metric <= 0 else thr / metric
    return float("inf") if thr <= 0 else metric / thr


def classify(why_list) -> list[dict]:
    """QA why strings -> machine-readable checks (fix id or None)."""
    out, seen = [], set()
    for raw in why_list or []:
        w = _strip_prefix(raw)
        low = w.lower()
        fix = kind = None
        for needles, f, k in MATCHERS:
            if any(n in low for n in needles):
                fix, kind = f, k
                break
        if "loop" in low and kind in ("caption", "fill_low", "fill_high") and "subject clips" in low:
            fix, kind = "loop_hook_camera", "loop"
        if low.startswith("video review fail") or low.startswith("frame strip missing"):
            continue  # summary rows, not checks
        shot = shot_of(w)
        name = f"{shot or 'episode'}:{kind or 'other'}"
        if kind == "pacing":
            m = re.search(r"pacing ([a-z ]+?) [0-9]", low)
            name += ":" + (m.group(1).strip().replace(" ", "_") if m else "other")
        if name in seen:
            continue
        seen.add(name)
        metric = metric_of(w)
        thr, hb = threshold_of(w)
        ratio = None if kind in NO_RATIO_KINDS else off_ratio(metric, thr, hb)
        bug = ratio is not None and ratio > PROBABLE_BUG_RATIO
        out.append({"name": name, "why": w, "shot": shot, "kind": kind,
                    "metric": metric, "threshold": thr,
                    "off_ratio": None if ratio is None else round(min(ratio, 1e6), 2),
                    "probable_bug": bug, "fix": fix,
                    "delta": RULES.get(fix, [[]])[0] if fix else None})
    return out


def needs_human(checks) -> list[str]:
    """No rule, or so far off that a nudge cannot be the answer (probable bug)."""
    return [c["name"] for c in checks if not c.get("fix") or c.get("probable_bug")]


def probable_bugs(checks) -> list[dict]:
    return [c for c in checks if c.get("probable_bug")]


def _get(params: dict, path: str):
    d = params
    for k in path.split("."):
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def _set(params: dict, path: str, val):
    keys = path.split(".")
    d = params
    for k in keys[:-1]:
        d = d.setdefault(k, {})
    d[keys[-1]] = val


def _step(path: str, old, delta, check=None):
    dflt, lo, hi = PARAMS[path]
    if isinstance(delta, tuple) and delta and delta[0] == "set":
        return delta[1]
    base = dflt if old is None else float(old)
    if isinstance(delta, tuple) and delta and delta[0] == "ratio":
        m, thr = (check or {}).get("metric"), (check or {}).get("threshold")
        if not m or not thr or m <= 0:
            return round(base, 4)
        new = base * min(1.0, thr / m) * float(delta[1])
    else:
        new = base + float(delta)
    if lo is not None:
        new = max(lo, min(hi, new))
    return round(new, 4)


OBJECTS = Path(__file__).resolve().parents[1] / "shotlib" / "objects"


def _object_json(name) -> dict:
    if not name:
        return {}
    f = OBJECTS / f"{name}.json"
    try:
        return json.loads(f.read_text())
    except (OSError, ValueError):
        return {}


class FixState:
    """Per-shot param overrides plus the guard history for one finish run."""

    def __init__(self, shots=None, max_iter: int = 3, angles=None):
        self.shots = list(shots or [])
        self.angles = dict(angles or {})  # shot -> camera angle (blocks = same-angle runs)
        self.max_iter = max_iter
        self.overrides: dict[str, dict] = {}
        self.fixes: list[dict] = []
        self.seen: list[str] = [self._snapshot()]
        self.last_applied: list[dict] = []
        self.stop_reason: str | None = None
        self.needs_human: list[str] = []

    def _snapshot(self) -> str:
        return json.dumps(self.overrides, sort_keys=True)

    def current(self, shot: str, path: str):
        return _get(self.overrides.get(shot, {}), path)

    def targets(self, check) -> list[str]:
        shot = check.get("shot")
        if not shot and check.get("kind") == "loop":
            shot = "loop_reassembled"
        if not shot:
            return list(self.shots)
        if check.get("fix") == "push_slower":
            return self.block_of(shot)  # keep one continuous push across the block's cuts
        out = [shot]
        if check.get("fix") in FRAMING_FIXES:
            out += [s for s in LINKED_SHOTS.get(shot, []) if s in self.shots or not self.shots]
        return out

    def _target_pairs(self, cs):
        """(shot, check) pairs; a shot reached by several checks takes the worst one."""
        best = {}
        for c in cs:
            for s in self.targets(c):
                prev = best.get(s)
                if prev is None or (c.get("off_ratio") or 0) > (prev.get("off_ratio") or 0):
                    best[s] = c
        return list(best.items())

    def block_of(self, shot) -> list[str]:
        """Same-angle run around shot, minus hook (first) and loop (last): those use
        their own beat window, the rest share one continuous block push."""
        if shot not in self.shots or not self.angles:
            return [shot]
        i = self.shots.index(shot)
        ends = {0, len(self.shots) - 1}
        if i in ends:
            return [shot]
        ang = self.angles.get(shot)
        out = [shot]
        for step in (-1, 1):
            j = i + step
            while 0 <= j < len(self.shots) and j not in ends and self.angles.get(self.shots[j]) == ang:
                out.append(self.shots[j]); j += step
        return [s for s in self.shots if s in out]

    def metric_guard(self, checks) -> str | None:
        """Stop if a fix applied last iteration did not move its own metric."""
        by_name = {c["name"]: c for c in checks}
        for d in self.last_applied:
            for name in d["for"]:
                now = by_name.get(name)
                if not now:
                    continue  # that check passes now
                before, after = d.get("metric_before", {}).get(name), now.get("metric")
                if before is None or after is None:
                    continue
                sign = FIX_EXPECT.get(d["rule"], 0)
                moved = (after - before) * sign if sign else abs(after - before)
                if moved < max(1e-3, 0.02 * abs(before)):
                    return f"fix {d['rule']} did not change {name} ({before} -> {after})"
        return None

    def apply_rules(self, checks, it: int, phase: str = "preview") -> list[dict]:
        """One clamped step per (shot, param) per iteration. Returns applied steps."""
        did, touched = [], set()
        pending = {}
        for c in checks:
            if not c.get("fix"):
                continue
            pending.setdefault(c["fix"], []).append(c)
        for fix, cs in pending.items():
            for alt in RULES.get(fix, []):
                steps = []
                for shot, c in self._target_pairs(cs):
                    for path, delta in alt:
                        if (shot, path) in touched:
                            continue
                        old = self.current(shot, path)
                        new = _step(path, old, delta, c)
                        eff_old = PARAMS[path][0] if old is None else old
                        if new == eff_old:
                            continue  # clamped / exhausted
                        steps.append((shot, path, old, new))
                if steps:
                    for shot, path, old, new in steps:
                        _set(self.overrides.setdefault(shot, {}), path, new)
                        touched.add((shot, path))
                    d = {"iter": it, "phase": phase, "rule": fix,
                         "changes": [{"shot": s, "path": p, "old": o, "new": n} for s, p, o, n in steps],
                         "for": [c["name"] for c in cs],
                         "metric_before": {c["name"]: c.get("metric") for c in cs},
                         "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
                    did.append(d)
                    break
        snap = self._snapshot()
        if did and snap in self.seen:
            self.stop_reason = "repeat params"
            for d in did:
                for ch in d["changes"]:
                    _set(self.overrides[ch["shot"]], ch["path"], ch["old"] if ch["old"] is not None else PARAMS[ch["path"]][0])
            return []
        self.seen.append(snap)
        self.fixes.extend(did)
        self.last_applied = did
        return did

    def step(self, checks, it: int, phase: str = "preview") -> tuple[bool, list[dict]]:
        """Guard + apply. Returns (continue_loop, applied)."""
        self.needs_human = needs_human(checks)
        g = self.metric_guard(checks)
        if g:
            self.stop_reason = g
            return False, []
        bugs = probable_bugs(checks)
        if bugs:
            self.stop_reason = "probable bug: " + "; ".join(
                f"{c['name']} {c['metric']} vs {c['threshold']} ({c['off_ratio']}x off)" for c in bugs)
            return False, []
        if it > self.max_iter:
            self.stop_reason = f"exhausted max_iter={self.max_iter}"
            return False, []
        # No-rule checks (editorial pacing, geometry) do not block fixing the rest;
        # the preview cannot pass while they remain, so no final render, and the
        # loop stops with "needs human" once nothing fixable is left.
        did = self.apply_rules(checks, it, phase)
        if not did:
            self.stop_reason = self.stop_reason or (
                "needs human: " + ", ".join(self.needs_human) if self.needs_human else "rules exhausted (clamped)")
            return False, []
        return True, did

    def failed_shots(self) -> list[str]:
        return sorted(self.overrides)

    def apply_to(self, sb: dict) -> dict:
        """Copy of storyboard with overrides on the matching scenes' visual.params."""
        sb = copy.deepcopy(sb)
        for sc in sb.get("scenes") or []:
            vis = sc.get("visual") or {}
            lab = vis.get("label")
            ov = self.overrides.get(lab)
            if not ov:
                continue
            params = vis.setdefault("params", {})
            obj = _object_json(vis.get("object"))
            for path in PARAMS:
                v = _get(ov, path)
                if v is None:
                    continue
                top = path.split(".")[0]
                if "." in path and top not in params and isinstance(obj.get(top), dict):
                    # amp.shots merges object+raw shallowly: seed the whole dict so a
                    # raw timeline/stage override does not drop the object's other keys.
                    params[top] = copy.deepcopy(obj[top])
                _set(params, path, v)
        return sb

    def apply_to_story(self, story: dict) -> dict:
        """Overrides dict for tools/story_episode.run_story (beat id -> params)."""
        return copy.deepcopy(self.overrides)

    def write(self, path: Path, extra: dict | None = None) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {"max_iter": self.max_iter, "overrides": self.overrides, "fixes": self.fixes,
                "stop_reason": self.stop_reason, "needs_human": self.needs_human,
                "clamps": {k: [v[1], v[2]] for k, v in PARAMS.items()}}
        if extra:
            data.update(extra)
        path.write_text(json.dumps(data, indent=1, default=str))
        return path
