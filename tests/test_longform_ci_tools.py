#!/usr/bin/env python3
"""The longform (16:9) side of the CI tooling: verdict, sheet tile, upload credits.

These tests use the sidecar engine/ci_run.py writes (schema longform.qa/1.0) and the
tools that read it, without rendering anything.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))

import ci_common as C  # noqa: E402
import ci_sheet as S  # noqa: E402
import ci_yt_private_upload as U  # noqa: E402

EP = "hidden_systems_polymatter_v3_90s"


def _sidecar(tmp_path: Path, *, checks=None, pass_=True, failed=None, credits=None) -> Path:
    checks = checks if checks is not None else {"1920x1080": True, "size in 70-95 MB": True,
                                                "loudness -14.0 LUFS +- 1": True}
    doc = dict(schema="longform.qa/1.0", id=EP, title="Libya", mp4=str(tmp_path / f"{EP}.mp4"),
               duration_s=90.0, size_mb=74.4, lufs=-14.0, checks=checks,
               failed=failed or [], credits=credits or [])
    doc["pass"] = pass_
    p = tmp_path / f"{EP}.qa.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    (tmp_path / f"{EP}.mp4").write_bytes(b"\x00" * 1024)
    return p


def test_longform_sidecar_passes_when_every_gate_passed(tmp_path):
    _sidecar(tmp_path)
    v = C.verdict(str(tmp_path), EP)
    assert v["status"] == C.PASS, v
    assert v["format"] == "longform"
    assert v["qa_pass"] == 3 and v["qa_total"] == 3
    assert v["duration"] == 90.0 and v["size_mb"] == 74.4


def test_longform_sidecar_fails_on_a_false_gate_and_names_it(tmp_path):
    _sidecar(tmp_path, checks={"1920x1080": True, "size in 70-95 MB": False}, pass_=False,
             failed=["size in 70-95 MB"])
    v = C.verdict(str(tmp_path), EP)
    assert v["status"] == C.FAIL
    assert "size in 70-95 MB" in " ".join(v["fails"])


def test_longform_sidecar_without_checks_is_a_fail_not_a_pass(tmp_path):
    _sidecar(tmp_path, checks={}, pass_=False)
    assert C.verdict(str(tmp_path), EP)["status"] == C.FAIL


def test_shorts_sidecar_path_is_untouched(tmp_path):
    qa = {"pass": True, "checks": {"a": True}, "passed": 1, "n": 1}
    doc = dict(mp4=str(tmp_path / "hs_f5_quiz.mp4"), duration_s=40.4, qa=qa, style_gate_pass=True)
    (tmp_path / "hs_f5_quiz.qa.json").write_text(json.dumps(doc))
    (tmp_path / "hs_f5_quiz.mp4").write_bytes(b"\x00" * 10)
    v = C.verdict(str(tmp_path), "hs_f5_quiz")
    assert v["status"] == C.PASS and v.get("format") != "longform"


def test_sheet_uses_a_16_9_tile_for_a_landscape_file(monkeypatch):
    monkeypatch.setattr(S, "frame_size", lambda p: (1920, 1080))
    assert S.tile_for("x.mp4") == (S.LW, S.LH)
    monkeypatch.setattr(S, "frame_size", lambda p: (1080, 1920))
    assert S.tile_for("x.mp4") == (S.FW, S.FH)
    monkeypatch.setattr(S, "frame_size", lambda p: None)
    assert S.tile_for("missing.mp4") == (S.FW, S.FH)


def test_upload_appends_the_plate_credits_once(tmp_path):
    _sidecar(tmp_path, credits=["IMAGERY: ESRI WORLD IMAGERY",
                                "PHOTO: MOOMKENB3 · WIKIMEDIA COMMONS · CC BY-SA 4.0"])
    meta = dict(title="Libya", description="Same start. Different ground.",
                categoryId="27", tags=[])
    body = U.video_body(meta, "v3", U.credits_for(str(tmp_path), EP))
    desc = body["snippet"]["description"]
    assert desc.startswith("Same start. Different ground.")
    assert "IMAGERY: ESRI WORLD IMAGERY" in desc
    assert desc.count("IMAGERY: ESRI WORLD IMAGERY") == 1
    # a second call cannot duplicate it
    assert U.with_credits(dict(meta, description=desc), U.credits_for(str(tmp_path), EP)) == desc


def test_longform_episode_may_not_take_an_hs_f_id():
    meta = dict(title="x", format="longform")
    assert U.longform_conflict("hs_f7_new", meta)
    assert not U.longform_conflict(EP, meta)
    assert not U.longform_conflict("hs_f7_new", dict(meta, format="nfmt"))


def test_upload_always_private_and_never_scheduled_even_with_credits():
    meta = dict(title="Libya", description="d", categoryId="27", tags=[],
                publish_at_utc="2026-01-01T00:00:00Z")
    body = U.video_body(meta, "v3", ["IMAGERY: ESRI WORLD IMAGERY"])
    assert body["status"]["privacyStatus"] == "private"
    assert "publishAt" not in body["status"]


def test_notify_message_says_longform_for_a_longform_sidecar(tmp_path):
    import ci_notify as N
    _sidecar(tmp_path)
    text, ok = N.build_text(str(tmp_path), [EP], env={"JOB_STATUS": "success", "RUN_EVENT": "workflow_dispatch"})
    assert ok and "longform" in text.lower()
    assert "nfmt" not in text.lower()
