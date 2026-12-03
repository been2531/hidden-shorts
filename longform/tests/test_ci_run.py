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
from engine import captions as CAP  # noqa: E402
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


# ----------------------------------------------------------------- captions ---
def _caption_run(monkeypatch, tmp_path):
    """EB.run replaced by the real plan and a real caption pass, but no render."""
    def warm(spec_path, force=False, quiet=False):
        return dict(spec=str(spec_path), id=EP, built=0, missing=[], plates=[])

    def run(spec_path, stage="all", deliver=None, seg=12.0, build=None, quiet=False):
        EB.build_plan(Path(spec_path), out=Path(build) / "plan.json")
        Path(deliver).write_bytes(b"\x00" * 2048)
        return dict(plan=None, audio=dict(mode="synth", path=str(Path(build) / "mix.wav")),
                    render=dict(frames=2700), mux=dict(mb=0.0),
                    qc=dict(ok=True, checks={"1920x1080": True},
                            check_details=[dict(gate="1920x1080", passed=True, detail="")],
                            file=dict(seconds=90.0, mb=74.4),
                            audio=dict(I=-14.0, TP=-2.2, LRA=2.9), cuts=[]))

    monkeypatch.setattr(PL, "warm", warm)
    monkeypatch.setattr(EB, "run", run)


def test_the_caption_track_is_written_beside_the_film(monkeypatch, tmp_path):
    _caption_run(monkeypatch, tmp_path)
    rep = CI.build(SPEC, tmp_path, stage="all")
    srt = tmp_path / f"{EP}.en.srt"
    assert srt.is_file()
    cues = CAP.parse_srt(srt.read_text(encoding="utf-8"))
    assert len(cues) >= 16                       # 16 narration lines, 22 cues
    assert cues[0]["start"] < 1.2                 # the caption leads the first word
    assert cues[-1]["end"] <= 90.0
    assert any(n.startswith("captions en:") for n in rep["notes"])
    # the sidecar is still longform.qa/1.0 and its gates are untouched by the caption pass
    side = json.loads((tmp_path / f"{EP}.qa.json").read_text())
    assert side["checks"] == {"1920x1080": True} and side["pass"] is True


def test_a_caption_problem_is_recorded_and_never_fails_the_film(monkeypatch, tmp_path):
    _caption_run(monkeypatch, tmp_path)

    def boom(*a, **k):
        raise RuntimeError("quantum flux")

    monkeypatch.setattr(CI.CAP, "build_for_run", boom)
    rep = CI.build(SPEC, tmp_path, stage="all")
    assert rep["pass"] is True
    assert not (tmp_path / f"{EP}.en.srt").exists()
    assert any("captions en: not written" in n and "quantum flux" in n for n in rep["notes"])


def test_the_mix_report_wins_over_the_plan_and_keeps_its_word_clock(tmp_path):
    """A synth run writes audio_report.json (the gated `sub` windows) + plan_audio.json."""
    bd = tmp_path / "build"
    bd.mkdir()
    line = dict(id="v1", cut="C0", start=1.2, text="Same start. Different ground.",
                dur_hint=1.9, sub=[1.1, 3.38],
                words=[{"word": w, "a": i * 0.5, "b": i * 0.5 + 0.4}
                       for i, w in enumerate(["Same", "start.", "Different", "ground."])])
    (bd / "audio_report.json").write_text(json.dumps({"lines": [line]}))
    (bd / "plan_audio.json").write_text(json.dumps(dict(
        lines=[dict(line, sub=[1.2, 3.1])],                 # a stale window: must lose
        cuts=[dict(id="C0", t0=1.1, t1=3.38)])))
    st = CAP.build_for_run(bd, tmp_path / "x.en.srt", dict(mode="synth",
                                                            report=str(bd / "audio_report.json")))
    assert st["source"] == "audio report" and st["cues"] == 1
    cue = CAP.parse_srt((tmp_path / "x.en.srt").read_text(encoding="utf-8"))[0]
    assert cue["start"] == pytest.approx(1.1, abs=1e-3)
    assert cue["end"] == pytest.approx(3.38, abs=1e-3)
    assert cue["text"] == "Same start. Different ground."


def _thumb_run(monkeypatch, tmp_path, plan_doc=None):
    """The build path with EB.run/PL.warm faked; the real plan is a file on disk, as a run leaves it."""
    plan_path = tmp_path / "plan.json"
    doc = plan_doc if plan_doc is not None else {
        "episode": {"title": "T", "data": {"thumbnail_hook": "SAME OIL. ONE GOT RICH."}},
        "cuts": [{"id": "C0", "t0": 1.1, "dur": 7.8}], "lines": []}

    def warm(spec_path, force=False, quiet=False):
        return dict(spec=str(spec_path), id=EP, built=0, missing=[], plates=[])

    def run(spec_path, stage="all", deliver=None, seg=12.0, build=None, quiet=False):
        plan_path.write_text(json.dumps(doc))
        Path(deliver).write_bytes(b"\x00" * 4096)
        return dict(plan=str(plan_path), audio=dict(mode="synth"), render={}, mux={},
                    qc=dict(ok=True, checks={"1920x1080": True}, check_details=[],
                            file=dict(seconds=90.0, mb=74.4), audio=dict(I=-14.0, TP=-2.2, LRA=2.9),
                            cuts=[]))

    monkeypatch.setattr(PL, "warm", warm)
    monkeypatch.setattr(EB, "run", run)


def test_the_opening_frame_becomes_the_1280x720_thumbnail(monkeypatch, tmp_path):
    """Engine runs make <id>.thumbnail.png from the plan's first cut, and the sidecar names it."""
    _thumb_run(monkeypatch, tmp_path)
    seen = {}

    def fake_build(mp4, plan, out):
        seen.update(mp4=str(mp4), hook=plan["episode"]["data"]["thumbnail_hook"])
        Path(out).write_bytes(b"png")
        return dict(path=str(out), at=5.4, size=[1280, 720], hook=plan["episode"]["data"]["thumbnail_hook"])

    monkeypatch.setattr(CI.TH, "build_for_run", fake_build)
    rep = CI.build(SPEC, tmp_path, stage="all")
    assert seen["hook"] == "SAME OIL. ONE GOT RICH."
    assert rep["thumbnail"]["size"] == [1280, 720]
    assert Path(rep["thumbnail"]["path"]).name == f"{EP}.thumbnail.png"
    side = json.loads((tmp_path / f"{EP}.qa.json").read_text())
    assert side["thumbnail"]["path"].endswith(f"{EP}.thumbnail.png")
    assert side["pass"] is True


def test_a_thumbnail_problem_is_recorded_and_never_fails_the_film(monkeypatch, tmp_path):
    _thumb_run(monkeypatch, tmp_path)

    def boom(*a, **k):
        raise RuntimeError("no frame at 5.4s")

    monkeypatch.setattr(CI.TH, "build_for_run", boom)
    rep = CI.build(SPEC, tmp_path, stage="all")
    assert rep["pass"] is True and rep["thumbnail"] is None
    assert any("thumbnail: not written" in n and "no frame" in n for n in rep["notes"])


def test_no_plan_means_no_thumbnail_and_a_note(monkeypatch, tmp_path):
    _thumb_run(monkeypatch, tmp_path)

    def run(spec_path, stage="all", deliver=None, seg=12.0, build=None, quiet=False):
        Path(deliver).write_bytes(b"\x00" * 4096)
        return dict(plan=None, audio={}, render={}, mux={},
                    qc=dict(ok=True, checks={"1920x1080": True}, check_details=[],
                            file=dict(seconds=90.0, mb=74.4), audio={}, cuts=[]))

    monkeypatch.setattr(EB, "run", run)
    rep = CI.build(SPEC, tmp_path, stage="all")
    assert rep["pass"] is True and rep["thumbnail"] is None
    assert any("no plan" in n for n in rep["notes"])
