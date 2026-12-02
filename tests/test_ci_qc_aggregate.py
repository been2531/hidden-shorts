#!/usr/bin/env python3
"""ci_qc_aggregate: one FAIL anywhere means exit 1, and no retry happens."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / "tools" / "ci_qc_aggregate.py"


def _ep(out: Path, ep: str, *, checks: dict, style=True, mp4=True, duration=20.0) -> None:
    if mp4:
        (out / f"{ep}.mp4").write_bytes(b"\x00" * 32)
    (out / f"{ep}.qa.json").write_text(json.dumps({
        "schema": "nfmt.qa/1.0", "episode": ep, "format": "paper_diagram",
        "mp4": str(out / f"{ep}.mp4"), "duration_s": duration,
        "qa": {"pass": all(checks.values()), "n": len(checks), "passed": sum(checks.values()),
               "failed": [k for k, v in checks.items() if not v], "checks": checks},
        "style_gate": {"applicable": True, "pass": style, "checks": {"colors_n90_le_4": style}},
        "warnings": [],
    }), encoding="utf-8")


def _run(tmp_path: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(TOOL), *args], capture_output=True, text=True, timeout=120)


def test_all_pass_exits_zero(tmp_path):
    out = tmp_path / "ci_out"
    out.mkdir()
    _ep(out, "hs_f1", checks={"resolution_1080x1920": True, "fps_30": True})
    _ep(out, "hs_f2", checks={"resolution_1080x1920": True})
    r = _run(tmp_path, "--dir", str(out), "--out-json", str(out / "qc.json"))
    assert r.returncode == 0, r.stdout + r.stderr
    doc = json.loads((out / "qc.json").read_text())
    assert doc["status"] == "PASS" and len(doc["episodes"]) == 2


def test_a_single_failed_check_exits_one(tmp_path):
    out = tmp_path / "ci_out"
    out.mkdir()
    _ep(out, "hs_f1", checks={"resolution_1080x1920": True})
    _ep(out, "hs_f2", checks={"resolution_1080x1920": True, "loudness_-14_LUFS": False})
    r = _run(tmp_path, "--dir", str(out), "--out-json", str(out / "qc.json"))
    assert r.returncode == 1, r.stdout
    doc = json.loads((out / "qc.json").read_text())
    assert doc["status"] == "FAIL"
    bad = [e for e in doc["episodes"] if e["status"] == "FAIL"]
    assert bad and bad[0]["episode"] == "hs_f2"
    assert "loudness_-14_LUFS" in " ".join(bad[0]["fails"])


def test_failed_style_gate_exits_one(tmp_path):
    out = tmp_path / "ci_out"
    out.mkdir()
    _ep(out, "hs_f3", checks={"fps_30": True}, style=False)
    r = _run(tmp_path, "--dir", str(out))
    assert r.returncode == 1
    assert "style gate" in r.stdout


def test_missing_sidecar_exits_one(tmp_path):
    out = tmp_path / "ci_out"
    out.mkdir()
    r = _run(tmp_path, "--dir", str(out), "--episode", "hs_f1")
    assert r.returncode == 1
    assert "missing" in r.stdout.lower()


def test_missing_directory_exits_one(tmp_path):
    r = _run(tmp_path, "--dir", str(tmp_path / "nope"), "--episode", "hs_f1")
    assert r.returncode == 1


def test_style_gate_that_could_not_run_warns_but_passes(tmp_path):
    out = tmp_path / "ci_out"
    out.mkdir()
    _ep(out, "hs_f1", checks={"fps_30": True})
    p = out / "hs_f1.qa.json"
    doc = json.loads(p.read_text())
    doc["style_gate"] = {"applicable": True, "pass": None, "checks": None}
    doc["warnings"] = ["style gate failed to run: RuntimeError: ffmpeg missing"]
    p.write_text(json.dumps(doc))
    r = _run(tmp_path, "--dir", str(out), "--out-json", str(out / "qc.json"))
    assert r.returncode == 0, r.stdout
    assert json.loads((out / "qc.json").read_text())["status"] == "WARN"


def test_no_retry_and_no_second_attempt_is_recorded(tmp_path):
    """The aggregate only reads; it must not rewrite, move or re-render anything."""
    out = tmp_path / "ci_out"
    out.mkdir()
    _ep(out, "hs_f1", checks={"fps_30": False})
    before = (out / "hs_f1.qa.json").read_text()
    _run(tmp_path, "--dir", str(out))
    assert (out / "hs_f1.qa.json").read_text() == before


def test_sidecar_pointing_at_the_render_runner_still_passes_after_download(tmp_path):
    """The publish job sees ci_out/<ep>.mp4 locally but the sidecar records another machine's path."""
    out = tmp_path / "ci_out"
    out.mkdir()
    _ep(out, "hs_f1", checks={"fps_30": True})
    doc = json.loads((out / "hs_f1.qa.json").read_text())
    doc["mp4"] = "/home/runner/work/hidden-shorts/hidden-shorts/ci_out/hs_f1.mp4"
    (out / "hs_f1.qa.json").write_text(json.dumps(doc))
    r = _run(tmp_path, "--dir", str(out), "--out-json", str(out / "qc.json"))
    assert r.returncode == 0, r.stdout
    assert json.loads((out / "qc.json").read_text())["status"] == "PASS"
