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
sys.path.insert(0, str(REPO / "longform"))

import ci_common as C  # noqa: E402
import ci_sheet as S  # noqa: E402
import ci_yt_private_upload as U  # noqa: E402
from engine import captions as CAP  # noqa: E402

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


# ---------------------------------------------------------- captions (SRT) ---
NARRATION = [
    dict(id="v1", cut="C0", start=1.2, text="In nineteen sixty, these two countries earned the "
                                            "same money: two hundred and sixty-nine dollars a person.",
         dur_hint=5.6648, sub=[1.1, 7.145],
         words=[{"word": w, "a": i * 0.33, "b": i * 0.33 + 0.27}
                for i, w in enumerate("In nineteen sixty, these two countries earned the same money: "
                                      "two hundred and sixty-nine dollars a person.".split())]),
    dict(id="v2", cut="C1", start=7.6, text="Same start. Different ground.", dur_hint=1.9,
         sub=[7.5, 9.4],
         words=[{"word": w, "a": i * 0.45, "b": i * 0.45 + 0.38}
                for i, w in enumerate("Same start. Different ground.".split())]),
]
CUTS = [dict(id="C0", t0=1.1, t1=7.145), dict(id="C1", t0=7.5, t1=9.4)]


def _srt(tmp_path: Path, ep: str = EP) -> Path:
    """The caption file engine.ci_run writes: the narration clock, nothing else."""
    cues = CAP.cues_for_lines(NARRATION, CUTS)
    return CAP.write_srt(tmp_path / f"{ep}.en.srt", cues)


def test_the_caption_file_is_the_narration_clock_cut_into_readable_cues(tmp_path):
    p = _srt(tmp_path)
    cues = CAP.parse_srt(p.read_text(encoding="utf-8"))
    assert len(cues) == len(NARRATION) + 1            # the long line needs two cues
    assert cues[0]["start"] == pytest.approx(1.1, abs=1e-3)
    assert cues[-1]["end"] == pytest.approx(9.4, abs=1e-3)
    assert " ".join(c["text"] for c in cues).split() == " ".join(n["text"] for n in NARRATION).split()
    for c in cues:                                    # inside its shot, two lines at most
        assert len(CAP.wrap(c["text"]).splitlines()) <= 2
        assert len(c["text"]) <= CAP.MAX_CUE_CHARS


def test_the_uploader_finds_the_caption_file_the_run_wrote(tmp_path):
    _sidecar(tmp_path)
    _srt(tmp_path)
    assert U.caption_files(str(tmp_path), EP) == [("en", str(tmp_path / f"{EP}.en.srt"))]


def test_a_dry_run_shows_the_caption_that_would_go_up(tmp_path, monkeypatch):
    _sidecar(tmp_path)
    _srt(tmp_path)
    meta = dict(title="Libya", description="d", categoryId="27", tags=[])
    monkeypatch.setattr(U, "load_meta", lambda e: dict(meta))

    def never(*a, **k):
        raise AssertionError("dry-run must not touch the network")

    res = U.run(str(tmp_path), [EP], version="v3", dry_run=True, http_fn=never)
    cap = res["videos"][EP]["captions"][0]
    assert cap["lang"] == "en" and cap["state"].startswith("dry-run: would upload")
    assert f"{EP}.en.srt" in cap["state"]


def test_the_notify_message_names_the_caption_track(tmp_path):
    import ci_notify as N
    _sidecar(tmp_path)
    (tmp_path / "upload_results.json").write_text(json.dumps({
        "videos": {EP: {"id": "vid1", "state": "uploaded PRIVATE",
                        "captions": [{"lang": "en", "file": f"{EP}.en.srt", "id": "cap1",
                                       "state": "uploaded (en)"}]}},
        "blocked": [], "skipped": [], "error": None, "caption_errors": []}), encoding="utf-8")
    text, _ok = N.build_text(str(tmp_path), [EP], env={"JOB_STATUS": "success"})
    assert "caption en: uploaded (en)" in text


def test_a_caption_failure_is_in_the_notify_message(tmp_path):
    import ci_notify as N
    _sidecar(tmp_path)
    (tmp_path / "upload_results.json").write_text(json.dumps({
        "videos": {EP: {"id": "vid1", "state": "uploaded PRIVATE",
                        "captions": [{"lang": "en", "file": f"{EP}.en.srt",
                                       "state": "ERROR 500 Backend Error"}]}},
        "blocked": [], "skipped": [], "error": None,
        "caption_errors": [f"{EP} en: ERROR 500 Backend Error"]}), encoding="utf-8")
    text, _ok = N.build_text(str(tmp_path), [EP], env={"JOB_STATUS": "success"})
    assert "caption problem:" in text and "force-ssl" not in text
    assert "Backend Error" in text


def test_a_caption_scope_shortage_is_a_warning_in_the_notify_message(tmp_path):
    """The run is green; the missing track is one readable warning line, not a failure."""
    import ci_notify as N
    _sidecar(tmp_path)
    (tmp_path / "upload_results.json").write_text(json.dumps({
        "videos": {EP: {"id": "vid1", "state": "uploaded PRIVATE",
                        "captions": [{"lang": "en", "file": f"{EP}.en.srt", "warning": True,
                                       "error": "ERROR 403 insufficientPermissions",
                                       "state": "skipped - the token lacks the youtube.force-ssl "
                                                "scope, add the track in Studio (ERROR 403)"}]}},
        "blocked": [], "skipped": [], "error": None, "caption_errors": [],
        "caption_warnings": [f"{EP} en: ERROR 403 insufficientPermissions"]}), encoding="utf-8")
    text, ok = N.build_text(str(tmp_path), [EP], env={"JOB_STATUS": "success"})
    assert ok is True
    assert "done (caption warning)" in text   # green run, flagged
    assert "caption warning (not fatal):" in text
    assert "insufficientPermissions" in text
    assert "caption problem:" not in text
    assert "caption en: skipped -" in text
