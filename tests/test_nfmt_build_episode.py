#!/usr/bin/env python3
"""nfmt.build addresses an episode id, writes the mp4 into --out, and leaves a QA JSON beside it.

The full chain needs edge-tts (network) and a real ffmpeg/ffprobe, so the end-to-end dry run
runs only when HS_CI_BUILD_DRYRUN=1: narration is replaced by a tone of the same length, while
captions, sfx, master, encode, amp.qa and the style gate all run for real.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

import ci_common as C  # noqa: E402
from nfmt import build as B  # noqa: E402


def test_episode_id_resolves_to_its_format():
    name, episode, meta = B.resolve_target("hs_f1")
    assert (name, episode) == ("paper_diagram", "hs_f1_paper_diagram")
    assert meta["format"] == "paper_diagram"
    # the full publish id and the file stem work too
    assert B.resolve_target("hs_f1_paper_diagram")[1] == "hs_f1_paper_diagram"
    assert B.resolve_target("hs_f1_paper_diagram")[0] == "paper_diagram"


def test_every_one_of_the_six_episodes_resolves():
    for i, fmt in enumerate(["paper_diagram", "spot_ink", "minimal_icon", "doodle_story", "quiz_pe",
                             "kurzgesagt"], start=1):
        name, episode, _ = B.resolve_target(f"hs_f{i}")
        assert name == fmt and episode.startswith(f"hs_f{i}_")


def test_a_plain_format_name_still_works():
    assert B.resolve_target("paper_diagram") == ("paper_diagram", None, None)


def test_unknown_spec_is_a_clear_error():
    with pytest.raises(SystemExit) as e:
        B.resolve_target("no_such_episode")
    assert "unknown format or episode" in str(e.value)


def test_qa_json_is_written_next_to_the_mp4(tmp_path):
    log = {"id": "paper_diagram", "duration_s": 19.8, "qa": {"pass": False, "n": 14, "passed": 13,
                                                             "failed": ["loudness_-14_LUFS"],
                                                             "checks": {"fps_30": True}},
           "style_gate_pass": True, "style_qc": {"worst": {"n90": 2}}, "warnings": [], "lufs_mix": -14.5}
    mp4 = tmp_path / "hs_f1_paper_diagram.mp4"
    mp4.write_bytes(b"\x00")
    p = B.write_qa_json(log, mp4, tmp_path / "hs_f1_paper_diagram.qa.json", {"checks": {"a": True}},
                        episode="hs_f1_paper_diagram")
    doc = json.loads(p.read_text())
    assert doc["schema"] == "nfmt.qa/1.0"
    assert doc["episode"] == "hs_f1_paper_diagram"
    assert doc["qa"]["n"] == 14 and doc["qa"]["pass"] is False
    assert doc["style_gate"] == {"applicable": True, "pass": True, "checks": {"a": True},
                                 "worst": {"n90": 2}}
    v = C.verdict(str(tmp_path), "hs_f1_paper_diagram")
    assert v["status"] == "FAIL" and "loudness_-14_LUFS" in " ".join(v["fails"])


def test_a_style_gate_that_crashed_is_recorded_not_invented(tmp_path):
    log = {"id": "spot_ink", "qa": {"pass": True, "n": 1, "checks": {"fps_30": True}},
           "warnings": ["style gate failed to run: OSError: no frame"]}
    mp4 = tmp_path / "hs_f2.mp4"
    mp4.write_bytes(b"\x00")
    B.write_qa_json(log, mp4, tmp_path / "hs_f2.qa.json")
    doc = json.loads((tmp_path / "hs_f2.qa.json").read_text())
    assert doc["style_gate"]["applicable"] is True and doc["style_gate"]["pass"] is None
    assert C.verdict(str(tmp_path), "hs_f2")["status"] == "WARN"


def test_list_includes_the_episodes():
    r = subprocess.run([sys.executable, "-m", "nfmt.build", "--list"], cwd=REPO,
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    assert "episodes (publish/*.json)" in r.stdout
    for ep in ("hs_f1_paper_diagram", "hs_f6_kurzgesagt"):
        assert ep in r.stdout


needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffprobe") or not shutil.which("ffmpeg"),
                                 reason="needs a real ffmpeg + ffprobe (CI installs them)")
slow = pytest.mark.skipif(os.environ.get("HS_CI_BUILD_DRYRUN") != "1",
                          reason="set HS_CI_BUILD_DRYRUN=1 to run the end-to-end dry run")


@needs_ffmpeg
@slow
def test_dry_run_build_writes_mp4_and_qa_json_into_out(tmp_path, monkeypatch):
    """`python -m nfmt.build hs_f1_paper_diagram --out OUT` end to end, narration stubbed."""
    origin = B.make
    holder = {}

    def make(name):
        holder["name"] = name
        return origin(name)

    def narrate(scenes, work, voice, rate, pads=None):
        fmt = origin(holder["name"])
        words, windows, total = B._fake_timeline(fmt)
        work.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=f=220:d={total:.2f}",
                        "-af", "volume=0.25", "-ar", "48000", str(work / "vo.wav")], check=True)
        return windows, total, words, {}, [{"match": True} for _ in scenes]

    monkeypatch.setattr(B, "make", make)
    monkeypatch.setattr(B.engine, "narrate", narrate)
    monkeypatch.setattr(B.config, "OUT", tmp_path / "out")
    monkeypatch.setattr(B.config, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(B.config, "CACHE", tmp_path / "cache")
    out = tmp_path / "ci_out"

    log, dest = B.build("paper_diagram", out_dir=str(out), episode="hs_f1_paper_diagram")
    assert dest == out / "hs_f1_paper_diagram.mp4" and dest.stat().st_size > 1000
    side = out / "hs_f1_paper_diagram.qa.json"
    assert side.is_file()
    doc = json.loads(side.read_text())
    assert doc["episode"] == "hs_f1_paper_diagram" and doc["format"] == "paper_diagram"
    assert doc["qa"]["n"] == 14 and len(doc["qa"]["checks"]) == 14
    assert doc["style_gate"]["applicable"] is True
    assert log["qa_json"] == str(side)
    v = C.verdict(str(out), "hs_f1_paper_diagram")
    assert v["mp4"] == str(dest) and v["qa_total"] == 14
    assert v["status"] in ("PASS", "WARN", "FAIL")   # a real measurement, not a constant
    assert v["style"] in ("PASS", "FAIL", "N/A")
