"""review_1117b (hs_102 v5 = 5/10) structural gates: frame change, thickness,
continuity, audio richness, trapezoid peel ease, CC0 foley."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from flat2d import formula  # noqa: E402
from overlay_qc.ff import ffmpeg as _ffmpeg  # noqa: E402
from flat2d.real_open import _EASES  # noqa: E402
from overlay_qc import foley, richness  # noqa: E402

F = formula.load_formula()


def _frames(dirp, vals):
    for i, v in enumerate(vals):
        Image.fromarray(np.full((96, 54), v, np.uint8)).save(Path(dirp) / f"{i + 1:04d}.jpg")
    return {"frames": [{"t": i / 30, "cut": False} for i in range(len(vals))]}


def test_frame_change_gate_catches_sudden_peel():
    with tempfile.TemporaryDirectory() as d:
        plan = _frames(d, [20] * 5 + [200] * 5 + [20])     # one-frame jump = v5-style sudden peel
        r = formula.frame_change_gate(plan, d, F)
        assert not r["ok"] and any("frame change" in w for w in r["why"])
    with tempfile.TemporaryDirectory() as d:
        ramp = [int(20 + 4 * i) for i in range(46)] + [int(200 - 4 * i) for i in range(46)]
        r = formula.frame_change_gate(_frames(d, ramp), d, F)
        assert r["ok"], r


def test_cut_is_exempt():
    with tempfile.TemporaryDirectory() as d:
        plan = _frames(d, [20] * 5 + [200] * 5)
        plan["frames"][5]["cut"] = True
        r = formula.frame_change_gate(plan, d, F)
        assert r["rows"]["max_frame_change"] < 1.0


def test_thickness_bar():
    bar = [([(0, 0), (100, 0), (100, 10), (0, 10)], True)]
    assert abs(formula.part_thickness({}, bar) - 10 * 100 / 110 * 2 / 2 * 1.1) < 1.5
    assert formula.part_thickness({"stroke": {"w": 7}}, [([(0, 0), (50, 0)], False)]) == 7.0
    assert formula.gate(F, "thickness")["min_px"] >= 12.0


def test_hs102_plan_has_thick_moving_parts_and_anchor():
    from tools.story_2d import run_story_2d
    sp = ROOT / "stories/hs_102_fuel_nozzle.json"
    with tempfile.TemporaryDirectory() as d:
        log = run_story_2d(json.loads(sp.read_text()), str(sp), d, 1080, 1920, plan_only=True)
    rows = log["formula_qc"]["rows"]
    assert log["formula_qc"]["ok"], log["formula_qc"]["why"]
    assert min(rows["moving_thickness_px"].values()) >= 12.0, rows["moving_thickness_px"]
    assert rows["continuity"] and all(c["anchors"] for c in rows["continuity"]), rows["continuity"]


def test_trapezoid_ease():
    e = _EASES["trapezoid"]
    us = np.linspace(0, 1, 101)
    v = [e(u) for u in us]
    assert v[0] == 0 and abs(v[-1] - 1) < 1e-9 and all(b >= a for a, b in zip(v, v[1:]))
    sl = np.diff(v)[30:70]
    assert sl.max() - sl.min() < 1e-6          # constant speed in the middle
    assert max(np.diff(v)) < 1.3 / 100          # peak speed far below sine's pi/2


def _wav(x, path, sr=32000):
    st = np.stack([x, x], 1)
    pcm = (np.clip(st, -1, 1) * 32767).astype("<i2").tobytes()
    subprocess.run([_ffmpeg(), "-v", "error", "-y", "-f", "s16le", "-ar", str(sr), "-ac", "2", "-i", "-", path],
                   input=pcm, check=True)


def test_richness_gate():
    g = formula.gate(F, "audio_richness")
    sr, n = 32000, 32000 * 9
    t = np.arange(n) / sr
    with tempfile.TemporaryDirectory() as d:
        thin = 0.3 * np.sin(2 * np.pi * 220 * t)
        thin[2 * n // 3:] *= 0.3                    # thin, quiet final third
        _wav(thin, f"{d}/thin.wav")
        assert richness.gate(richness.measure(f"{d}/thin.wav"), g)
        rng = np.random.default_rng(1)
        w = rng.standard_normal(n)
        pink = np.fft.irfft(np.fft.rfft(w) / np.sqrt(np.maximum(1, np.arange(n // 2 + 1))), n)
        pink = pink - pink.mean()
        pink = 0.12 * pink / np.abs(pink).max()
        # 1117c salience: a rich mix also has distinct events above the bed in every third
        for c in np.arange(0.4, 8.8, 0.45):
            i = int(c * sr); k = np.arange(2400)
            pink[i:i + 2400] += 0.3 * np.exp(-k / 500) * rng.standard_normal(2400)
        _wav(pink, f"{d}/rich.wav")
        assert not richness.gate(richness.measure(f"{d}/rich.wav"), g)


def test_cc0_foley_present_and_licensed():
    assert foley.available()
    lic = json.loads((ROOT / "assets/audio/cc0/LICENSES.json").read_text())
    assert lic
    x = foley.sfx("clack", seed=3)
    assert x.size > 0 and np.isfinite(x).all()
    b = foley.bed("gurgle", 32000, np.ones(32000))
    assert b.shape[0] == 32000 and np.abs(b).max() > 0


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
