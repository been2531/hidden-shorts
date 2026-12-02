#!/usr/bin/env python3
"""ci_sheet: a sheet always comes out and the step always exits 0 - even for a dead render."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / "tools" / "ci_sheet.py"


def _run(out_dir: Path, episodes: str = "hs_f1") -> subprocess.CompletedProcess:
    env = dict(os.environ, OUT_DIR=str(out_dir), EPISODES=episodes)
    env.pop("PYTHONPATH", None)
    return subprocess.run([sys.executable, str(TOOL)], env=env, capture_output=True,
                          text=True, timeout=180)


def _sidecar(out: Path, ep: str) -> None:
    (out / f"{ep}.qa.json").write_text(json.dumps({
        "schema": "nfmt.qa/1.0", "episode": ep, "format": "paper_diagram",
        "mp4": str(out / f"{ep}.mp4"), "duration_s": 20.0,
        "qa": {"pass": True, "n": 2, "passed": 2, "failed": [], "checks": {"fps_30": True}},
        "style_gate": {"applicable": True, "pass": True, "checks": {"x": True}},
        "warnings": [],
    }), encoding="utf-8")


def test_missing_output_dir_is_created_and_the_sheet_written(tmp_path):
    out = tmp_path / "a" / "b" / "ci_out"
    assert not out.exists()
    r = _run(out)
    assert r.returncode == 0, r.stderr
    path = out / "ci_sheet.jpg"
    assert path.is_file() and path.stat().st_size > 0
    with Image.open(path) as im:
        assert im.width >= 270 and im.height >= 96 + 3 * 480


def test_a_failed_render_without_frames_still_produces_a_sheet(tmp_path):
    out = tmp_path / "ci_out"
    out.mkdir()
    _sidecar(out, "hs_f1")                      # QA JSON but no mp4: FAIL column, "no frame" cells
    r = _run(out, "hs_f1 hs_f2")
    assert r.returncode == 0, r.stderr
    path = out / "ci_sheet.jpg"
    assert path.is_file() and path.stat().st_size > 0
    with Image.open(path) as im:
        assert im.width >= 2 * 270


def test_default_episodes_come_from_the_sidecars(tmp_path):
    out = tmp_path / "ci_out"
    out.mkdir()
    _sidecar(out, "hs_f1")
    _sidecar(out, "hs_f2")
    env = dict(os.environ, OUT_DIR=str(out))
    env.pop("EPISODES", None)
    env.pop("PYTHONPATH", None)
    r = subprocess.run([sys.executable, str(TOOL)], env=env, capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, r.stderr
    with Image.open(out / "ci_sheet.jpg") as im:
        assert im.width >= 2 * 270 + 8


def test_a_write_error_falls_back_instead_of_crashing(tmp_path, monkeypatch):
    sys.path.insert(0, str(REPO / "tools"))
    import ci_sheet as CS

    out = tmp_path / "ci_out"
    out.mkdir()
    calls = {"n": 0}
    real_save = Image.Image.save

    def flaky_save(self, fp, *a, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            raise OSError("Read-only file system")
        return real_save(self, fp, *a, **k)

    monkeypatch.setattr(Image.Image, "save", flaky_save)
    monkeypatch.setenv("OUT_DIR", str(out))
    monkeypatch.setenv("EPISODES", "hs_f1")
    assert CS.main() == 0
    assert calls["n"] >= 1


def test_unexpected_error_writes_an_error_sheet(tmp_path, monkeypatch):
    sys.path.insert(0, str(REPO / "tools"))
    import ci_sheet as CS

    def boom(*a, **k):
        raise RuntimeError("sidecar unreadable")

    monkeypatch.setattr(CS, "C", type("C", (), {"verdict": staticmethod(boom)}))
    out = tmp_path / "ci_out"
    monkeypatch.setenv("OUT_DIR", str(out))
    monkeypatch.setenv("EPISODES", "hs_f1")
    assert CS.main() == 0
    assert (out / "ci_sheet.jpg").is_file()


def test_an_uncreatable_output_dir_still_exits_zero(tmp_path, monkeypatch):
    sys.path.insert(0, str(REPO / "tools"))
    import ci_sheet as CS

    bad = tmp_path / "a_file"
    bad.write_text("not a directory")
    monkeypatch.setenv("OUT_DIR", str(bad / "ci_out"))
    monkeypatch.setenv("EPISODES", "hs_f1")
    assert CS.main() == 0
