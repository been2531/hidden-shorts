"""review_1117c (hs_103 = 3/10 with all gates green) structural gates:
causal_change (each link + payoff readout visibly changes in its beat),
trace_shape (no lumpy housings / scribbled lines), audio salience (drone-masked
mixes fail), loop state (2D end state == photo state), canonical housings."""
import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from flat2d import formula  # noqa: E402
from overlay_qc import richness  # noqa: E402
from overlay_qc.ff import ffmpeg as _ffmpeg  # noqa: E402

F = formula.load_formula()
SP = ROOT / "stories/hs_103_exam_ai_cheat.json"


def _plan(story):
    from tools.story_2d import run_story_2d
    with tempfile.TemporaryDirectory() as d:
        return run_story_2d(story, str(SP), d, 1080, 1920, plan_only=True)


def test_hs103_rewrite_passes_causal_and_shape():
    log = _plan(json.loads(SP.read_text()))
    fq = log["formula_qc"]
    assert fq["ok"], fq["why"]
    rows = fq["rows"]
    kinds = {r["part"]: r for r in rows["causal_change"]}
    assert kinds["meter"]["kind"] == "payoff" and kinds["meter"]["delta"] >= 10.0, rows["causal_change"]
    assert all(r["delta"] >= 10.0 for r in rows["causal_change"]), rows["causal_change"]
    assert all(v.get("hull_dev_px", 0) <= 2.0 for v in rows["trace_shape"].values()), rows["trace_shape"]


def test_static_payoff_meter_fails_causal():
    s = json.loads(SP.read_text())
    s["tracks"]["meter"] = [[0.0, 1.0, "step"]]          # dead screen, like the 3/10 render
    s["tracks"]["alert"] = [[0.0, 1.0, "step"]]
    why = " ".join(_plan(s)["formula_qc"]["why"])
    assert "causal: payoff meter does not visibly change" in why, why


def test_label_must_point_at_payoff_and_payoff_must_be_readout():
    s = json.loads(SP.read_text())
    s["principle"]["payoff_part"] = "detector_face"
    why = " ".join(_plan(s)["formula_qc"]["why"])
    assert "is not a readout/effect part" in why, why


def test_loop_state_requires_photo_vars():
    s = json.loads(SP.read_text())
    s["opening_real"].pop("photo_vars", None)
    why = " ".join(_plan(s)["formula_qc"]["why"])
    assert "loop state" in why, why
    s = json.loads(SP.read_text())
    s["opening_real"]["photo_vars"] = {"meter": 0.0, "alert": 0.0}   # photo shows a spike; 2D ends dead
    why = " ".join(_plan(s)["formula_qc"]["why"])
    assert "loop state" in why, why


def test_hull_and_inflection_metrics():
    th = np.linspace(0, 2 * np.pi, 200, endpoint=False)
    clean = np.c_[100 * np.cos(th), 60 * np.sin(th)]
    lumpy = clean * (1 + 0.15 * np.sin(7 * th))[:, None]
    assert formula._hull_dev(clean) < 0.5
    assert formula._hull_dev(lumpy) > 5.0
    x = np.linspace(0, 300, 300)
    line = np.c_[x, 0.002 * (x - 150) ** 2]
    scrib = np.c_[x, 6 * np.sin(x / 4)]
    n0, L0 = formula._inflections(line, 6.0)
    n1, L1 = formula._inflections(scrib, 6.0)
    assert n0 / (L0 / 100) <= 1.0 and n1 / (L1 / 100) > 1.0


def _wav(x, path, sr=32000):
    x = np.clip(x, -1, 1)
    raw = (x * 32767).astype("<i2").tobytes()
    subprocess.run([_ffmpeg(), "-v", "error", "-y", "-f", "s16le", "-ar", str(sr), "-ac", "1", "-i", "-", path],
                   input=raw, check=True)


def test_salience_fails_drone_masked_mix():
    g = formula.gate(F, "audio_richness")
    sr, n = 32000, 32000 * 12
    t = np.arange(n) / sr
    rng = np.random.default_rng(3)
    with tempfile.TemporaryDirectory() as d:
        drone = 0.5 * np.sin(2 * np.pi * 55 * t) + 0.03          # loud 55 Hz drone + DC offset
        hiss = 0.01 * rng.standard_normal(n)
        beeps = np.zeros(n)
        for c in (1.0, 2.0, 10.5):                                 # isolated beeps, empty middle
            i = int(c * sr); beeps[i:i + 1600] += 0.02 * np.sin(2 * np.pi * 1800 * t[:1600])
        _wav(drone + hiss + beeps, f"{d}/old103.wav")
        m = richness.measure(f"{d}/old103.wav")
        why = " ".join(richness.gate(m, g))
        assert m["low_share"] > g["max_low_share"] and why, m


def test_canonical_housing_is_registered_not_traced():
    for topic, hid in (("exam_ai_uplink", "detector"), ("exam_countermeasures", "thermal_cam")):
        d = json.loads((ROOT / f"assets/2d/{topic}/parts.json").read_text())
        p = next(q for q in d["parts"] if q["id"] == hid)
        assert p.get("registered") and not p.get("traced") and p.get("convex"), p
        assert not any(q["id"] == "hand" for q in d["parts"] if q.get("traced"))


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_"):
            v()
            print("ok", k)
