"""Sound design for 2D episodes: continuous beds driven by the mechanism's
own state, plus helpers the formula gates use to judge sound coverage.

Wordless shorts need dense, synced sound (videoReview hs_102 v4: "sound too
sparse").  Beds come from the scene itself, so every episode gets them:

  flow with a fuel/fluid colour   -> "gurgle"  envelope = its rate var
  flow with an air colour         -> "whistle" envelope = its rate var
  part with a progress_var        -> "suction" envelope = while the var rises
     (vacuum / signal front)                     (pitch follows the value)

A story may add/override beds in audio.beds: [{"kind","var","mode"?,"gain_db"?}].
"""
from __future__ import annotations

import numpy as np

BED_ACTIVE = 0.15          # envelope above this = the bed is audibly "on"
SFX_SPAN = {"click": 0.25, "tick": 0.25, "snap": 0.3, "clunk": 0.45, "latch": 0.45, "clack": 0.5,
            "pop": 0.3, "drip": 0.35, "slosh": 0.7}


def sfx_span(ev) -> float:
    if ev.get("dur"):
        return float(ev["dur"])
    return SFX_SPAN.get(ev.get("kind"), 0.4)


def default_beds(story, scene) -> list:
    au = story.get("audio") or {}
    if au.get("beds") is not None:
        return list(au["beds"])
    beds = []
    for f in scene.flows:
        if not f.get("rate_var"):
            continue
        col = f.get("color") or f.get("fluid") or ""
        kind = "whistle" if col in ("air", "signal") else "gurgle"
        beds.append({"kind": kind, "var": f["rate_var"], "mode": "level", "gain_db": -11.0 if kind == "gurgle" else -13.0})
    for p in scene.parts:
        if p.get("progress_var"):
            beds.append({"kind": "suction", "var": p["progress_var"], "mode": "rise", "gain_db": -12.0})
    seen, out = set(), []
    for b in beds:
        k = (b["kind"], b["var"])
        if k not in seen:
            seen.add(k)
            out.append(b)
    return out


def bed_envelopes(beds, plan) -> list:
    """Per-frame envelope (0..1) and value track for each bed."""
    fr = plan["frames"]
    fps = plan["fps"]
    out = []
    for b in beds:
        v = np.array([float(f["vars"].get(b["var"], 0.0)) for f in fr])
        lo, hi = float(np.min(v)), float(np.max(v))
        u = (v - lo) / (hi - lo) if hi > lo else np.zeros_like(v)
        if b.get("mode") == "rise":
            d = np.r_[0.0, np.diff(u)] * fps
            env = np.clip(d / 0.4, 0, 1)                      # on while rising (>= 0.4 of range per s = full)
            # short release so the sound does not chop at the end of the rise
            for i in range(1, len(env)):
                env[i] = max(env[i], env[i - 1] - 1.0 / (0.25 * fps))
        else:
            env = u
        out.append({**b, "env": env, "value": u})
    return out


def coverage(story, plan, beds_env, events) -> np.ndarray:
    """Per-frame bool: something salient is sounding (an SFX or an active bed)."""
    fps, n = plan["fps"], len(plan["frames"])
    cov = np.zeros(n, bool)
    for b in beds_env:
        cov |= b["env"] >= BED_ACTIVE
    for e in events:
        i0 = int(round(e["t"] * fps))
        i1 = int(round((e["t"] + sfx_span(e)) * fps))
        cov[max(0, i0):min(n, i1 + 1)] = True
    return cov
