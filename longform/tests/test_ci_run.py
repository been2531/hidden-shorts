#!/usr/bin/env python3
"""engine.ci_run: the sidecar, the exit code, and the sheet - without a render.

The heavy path (plates, audio, 2 700 frames) is exercised by the workflow itself;
what is tested here is the contract every reader depends on: a longform.qa/1.0
sidecar whose `checks` are the gates, `pass` false when any of them is false, and
no render at all when a declared plate is missing.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import engine  # noqa: E402,F401
from engine import ci_run as CI  # noqa: E402
from engine import episode_builder as EB  # noqa: E402
from engine import plates as PL  # noqa: E402

SPEC = ROOT / "episodes" / "libya_vs_philippines.json"
EP = "hidden_systems_polymatter_v3_90s"


@pytest.fixture()
def fake_run(monkeypatch, tmp_path):
    """EB.run and PL.warm replaced: the sidecar logic is what is under test."""
    calls = {}

    def fake_warm(spec_path, force=False, quiet=False):
        calls["warm"] = dict(spec=str(spec_path), force=force)
        return dict(spec=str(spec_path), id=EP, built=0, missing=[],
                    plates=[dict(scene="open", where="background", kind="photo", key="k1",
                                 params={}, path=str(tmp_path / "p.png"), cached=True,
                                 credit="PHOTO: TEST")])

    def fake_run(spec_path, stage="all", deliver=None, seg=12.0, build=None, quiet=False):
        calls["run"] = dict(stage=stage, build=str(build))
        Path(deliver).write_bytes(b"\x00" * 4096)
        return dict(plan=None, audio=dict(mode="synth"), render=dict(frames=2700),
                    mux=dict(mb=0.0),
                    qc=dict(ok=True, checks={"1920x1080": True, "size in 70-95 MB": True},
                            check_details=[dict(gate="1920x1080", passed=True, detail="1920x1080"),
                                           dict(gate="size in 70-95 MB", passed=True, detail="74 MB")],
                            file=dict(seconds=90.0, mb=74.4),
                            audio=dict(I=-14.0, TP=-2.2, LRA=2.9),
                            cuts=[]))

    monkeypatch.setattr(PL, "warm", fake_warm)
    monkeypatch.setattr(EB, "run", fake_run)
    return calls


def test_sidecar_is_longform_qa_1_0_and_carries_every_gate(fake_run, tmp_path):
    rep = CI.build(SPEC, tmp_path, stage="all")
    side = json.loads((tmp_path / f"{EP}.qa.json").read_text())
    assert side["schema"] == "longform.qa/1.0"
    assert side["id"] == EP and side["duration_s"] == 90.0 and side["size_mb"] == 74.4
    assert side["lufs"] == -14.0
    assert side["checks"] == {"1920x1080": True, "size in 70-95 MB": True}
    assert side["pass"] is True and side["failed"] == []
    assert side["credits"] == ["PHOTO: TEST"]
    assert rep["pass"] is True
    assert fake_run["run"]["stage"] == "all"


def test_a_failed_gate_makes_the_run_fail_and_names_it(fake_run, monkeypatch, tmp_path):
    real = EB.run

    def failing(spec_path, stage="all", deliver=None, seg=12.0, build=None, quiet=False):
        out = real(spec_path, stage, deliver, seg, build, quiet)
        out["qc"].update(ok=False, checks={"1920x1080": True, "size in 70-95 MB": False},
                         check_details=[dict(gate="size in 70-95 MB", passed=False,
                                             detail="164 MB")])
        return out

    monkeypatch.setattr(EB, "run", failing)
    rep = CI.build(SPEC, tmp_path, stage="all")
    side = json.loads((tmp_path / f"{EP}.qa.json").read_text())
    assert rep["pass"] is False
    assert side["failed"] == ["size in 70-95 MB"]
    assert CI.main(["--spec", str(SPEC), "--out", str(tmp_path)]) == 1


def test_a_missing_plate_stops_before_any_render(monkeypatch, tmp_path):
    def missing(spec_path, force=False, quiet=False):
        return dict(spec=str(spec_path), id=EP, built=0,
                    plates=[], missing=[dict(scene="rank", where="background", kind="globe",
                                             error="NetError: HTTP 503")])

    monkeypatch.setattr(PL, "warm", missing)
    monkeypatch.setattr(EB, "run", lambda *a, **k: pytest.fail("render must not start"))
    rep = CI.build(SPEC, tmp_path, stage="all")
    side = json.loads((tmp_path / f"{EP}.qa.json").read_text())
    assert rep["pass"] is False and rep["mp4"] is None
    assert "plate rank/background" in side["failed"][0]
    assert side["checks"] == {}


def test_plates_stage_writes_the_plate_report_and_stops(fake_run, tmp_path):
    rep = CI.build(SPEC, tmp_path, stage="plates")
    assert rep["pass"] is True and rep["mp4"] is None
    assert (tmp_path / f"{EP}.plates.json").is_file()
    assert "run" not in fake_run, "stage=plates must not render"


def test_cut_sheet_is_written_from_the_stills(tmp_path):
    stills = []
    for i in range(9):
        p = tmp_path / f"cut_{i:02d}.png"
        Image.new("RGB", (192, 108), (20 + i * 10, 30, 40)).save(p)
        stills.append(str(p))
    out = CI.cut_sheet(stills, tmp_path / "sheet.jpg", "Libya")
    im = Image.open(out)
    assert im.size[0] > 3 * 600 and im.size[1] > 3 * 350


def test_cut_sheet_survives_a_missing_still(tmp_path):
    p = tmp_path / "ok.png"
    Image.new("RGB", (192, 108), (40, 40, 40)).save(p)
    out = CI.cut_sheet([str(p), str(tmp_path / "gone.png")], tmp_path / "sheet.jpg", "x")
    assert out is not None and out.is_file()
