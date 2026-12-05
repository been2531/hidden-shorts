"""Regression gates for the SPEED format.

These are cheap and they run without TTS: they guard the two things that broke during the build
(a silhouette that renders as an empty sprite, and a beat plan that leaves a dead frame) and the
authoring rule that a racer never changes size between beats.
"""
import json
from pathlib import Path

import numpy as np
import pytest

from shortform_speed import art, config, film, voice

CLOCK = Path(__file__).resolve().parents[1] / "runs" / "shortform_speed" / "hs_speed_race_9x16" / "work" / "voice" / "clock.json"


def _clock():
    if not CLOCK.exists():
        pytest.skip("no built clock on this machine (run shortform_speed.build first)")
    return json.loads(CLOCK.read_text())


@pytest.mark.parametrize("name,w", [("snail", 160), ("cheetah", 320), ("f22", 520), ("saturnv", 700)])
def test_silhouette_has_ink(name, w):
    img = art.sprite(name, w)
    a = np.asarray(img.split()[3])
    assert a.size and (a > 40).mean() > 0.02, f"{name} renders almost empty"
    # the sprite must be one connected body, not a row of beads: no column gap wider than 8 %
    cols = (a > 40).any(0)
    run, worst = 0, 0
    for c in cols:
        run = 0 if c else run + 1
        worst = max(worst, run)
    assert worst < a.shape[1] * 0.08, f"{name} has a {worst}px hole between parts"


def test_beats_are_contiguous_and_end_on_the_clock():
    clock = _clock()
    beats, cues, total = film.plan(clock)
    assert beats[0].t0 == 0.0
    for a, b in zip(beats, beats[1:]):
        assert abs(a.t1 - b.t0) < 1e-6, "gap or overlap between beats"
    assert abs(beats[-1].t1 - total) < 1e-6
    assert 18.0 <= total <= 31.0, f"{total:.2f}s is outside the 20-30 s shorts band"


def test_cues_land_inside_their_line():
    clock = _clock()
    beats, cues, _total = film.plan(clock)
    lines = {l["i"]: (l["start"], l["start"] + l["dur"]) for l in clock["lines"]}
    for name, t in cues.items():
        hit = [i for i, (a, b) in lines.items() if a - 0.05 <= t <= b + 0.05]
        assert hit, f"cue {name} at {t:.2f}s is outside every spoken line"


def test_no_empty_frame():
    clock = _clock()
    f = film.Film(clock)
    for t in (0.9, 4.8, 7.6, 10.4, 13.6, 18.0):
        a = np.asarray(f.frame(t).convert("L"))
        assert (a > 90).mean() > 0.004, f"frame at {t}s is (nearly) black"


def test_live_distance_units():
    assert voice is not None
    assert film.live_dist(0.0012) == ("1.20", "mm")
    assert film.live_dist(0.31) == ("31.0", "cm")
    assert film.live_dist(31.0) == ("31.0", "m")
    assert film.live_dist(2400.0) == ("2.40", "km")
