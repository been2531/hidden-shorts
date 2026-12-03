#!/usr/bin/env python3
"""ci_notify: exactly one Telegram message per run, sheet attached, sent even when things failed."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from PIL import Image

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))

import ci_notify as N  # noqa: E402


class FakeTG:
    def __init__(self, fail=False):
        self.calls = []
        self.fail = fail

    def __call__(self, req, timeout=60):
        self.calls.append(req)
        if self.fail:
            raise OSError("network down")

        class R:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return b"{}"
        return R()


def _out(tmp_path: Path, ep="hs_f1", qa_pass=True, upload=None, sheet=True) -> Path:
    out = tmp_path / "ci_out"
    out.mkdir()
    (out / f"{ep}.mp4").write_bytes(b"\x00" * 16)
    (out / f"{ep}.qa.json").write_text(json.dumps({
        "schema": "nfmt.qa/1.0", "episode": ep, "format": "paper_diagram",
        "mp4": str(out / f"{ep}.mp4"), "duration_s": 20.0,
        "qa": {"pass": qa_pass, "n": 14, "passed": 13 if not qa_pass else 14,
               "failed": [] if qa_pass else ["loudness_-14_LUFS"],
               "checks": {"fps_30": True}},
        "style_gate": {"applicable": True, "pass": True, "checks": {}},
        "warnings": [],
    }), encoding="utf-8")
    if upload is not None:
        (out / "upload_results.json").write_text(json.dumps(upload), encoding="utf-8")
    if sheet:
        Image.new("RGB", (40, 40), (0, 128, 0)).save(out / "ci_sheet.jpg")
    return out


def _env(monkeypatch, **kw):
    base = {"TELEGRAM_BOT_TOKEN": "123:abc", "TELEGRAM_CHAT_ID": "-100", "OUT_DIR": "", "EPISODES": "",
            "RUN_URL": "https://github.com/been2531/hidden-shorts/actions/runs/1",
            "JOB_STATUS": "success", "RUN_EVENT": "workflow_dispatch", "UPLOAD_ENABLED": "true"}
    base.update(kw)
    for k, v in base.items():
        if v is None:
            monkeypatch.delenv(k, raising=False)
        else:
            monkeypatch.setenv(k, v)


def test_one_photo_message_with_the_sheet(tmp_path, monkeypatch):
    out = _out(tmp_path, upload={"videos": {"hs_f1": {"state": "uploaded PRIVATE", "studio": "https://s/1"}}})
    _env(monkeypatch, OUT_DIR=str(out), EPISODES="hs_f1")
    tg = FakeTG()
    monkeypatch.setattr(N.urllib.request, "urlopen", tg)
    assert N.main() == 0
    assert len(tg.calls) == 1
    body = tg.calls[0].full_url, tg.calls[0].data
    assert "sendPhoto" in body[0]
    text = body[1].decode("utf-8", "replace")
    assert "Hidden Systems nfmt re-render done" in text
    assert "uploaded PRIVATE" in text


def test_failed_run_still_sends_and_reports_the_reason(tmp_path, monkeypatch):
    out = _out(tmp_path, qa_pass=False)
    _env(monkeypatch, OUT_DIR=str(out), EPISODES="hs_f1", JOB_STATUS="failure")
    tg = FakeTG()
    monkeypatch.setattr(N.urllib.request, "urlopen", tg)
    assert N.main() == 0
    assert len(tg.calls) == 1
    text = tg.calls[0].data.decode("utf-8", "replace")
    assert "re-render failed" in text and "loudness_-14_LUFS" in text


def test_channel_mismatch_error_reaches_the_message(tmp_path, monkeypatch):
    out = _out(tmp_path, upload={"videos": {}, "error": "CHANNEL CHECK FAIL: expected UCX, token has UC_WRONG"})
    _env(monkeypatch, OUT_DIR=str(out), EPISODES="hs_f1")
    tg = FakeTG()
    monkeypatch.setattr(N.urllib.request, "urlopen", tg)
    assert N.main() == 0
    text = tg.calls[0].data.decode("utf-8", "replace")
    assert "upload problem" in text and "CHANNEL CHECK FAIL" in text


def test_protected_episode_is_shown_as_blocked(tmp_path, monkeypatch):
    out = _out(tmp_path, ep="hs_f1", upload={"videos": {}, "blocked": ["hs_f1"]})
    _env(monkeypatch, OUT_DIR=str(out), EPISODES="hs_f1")
    tg = FakeTG()
    monkeypatch.setattr(N.urllib.request, "urlopen", tg)
    assert N.main() == 0
    assert "protected episode id" in tg.calls[0].data.decode("utf-8", "replace")


def test_pull_request_run_says_not_uploaded(tmp_path, monkeypatch):
    out = _out(tmp_path)
    _env(monkeypatch, OUT_DIR=str(out), EPISODES="hs_f1", RUN_EVENT="pull_request", UPLOAD_ENABLED="false")
    tg = FakeTG()
    monkeypatch.setattr(N.urllib.request, "urlopen", tg)
    assert N.main() == 0
    assert "not uploaded (pull_request run)" in tg.calls[0].data.decode("utf-8", "replace")


def test_long_text_sends_message_then_photo(tmp_path, monkeypatch):
    out = _out(tmp_path)
    _env(monkeypatch, OUT_DIR=str(out), EPISODES="hs_f1")
    monkeypatch.setattr(N, "CAPTION_LIMIT", 40)          # force the split path
    tg = FakeTG()
    monkeypatch.setattr(N.urllib.request, "urlopen", tg)
    assert N.main() == 0
    urls = [c.full_url for c in tg.calls]
    assert any("sendMessage" in u for u in urls) and any("sendPhoto" in u for u in urls)
    assert len(tg.calls) == 2


def test_no_sheet_sends_text_only(tmp_path, monkeypatch):
    out = _out(tmp_path, sheet=False)
    _env(monkeypatch, OUT_DIR=str(out), EPISODES="hs_f1")
    tg = FakeTG()
    monkeypatch.setattr(N.urllib.request, "urlopen", tg)
    assert N.main() == 0
    assert len(tg.calls) == 1 and "sendMessage" in tg.calls[0].full_url


def test_missing_secrets_is_a_skip_not_a_failure(tmp_path, monkeypatch, capsys):
    out = _out(tmp_path)
    _env(monkeypatch, OUT_DIR=str(out), EPISODES="hs_f1", TELEGRAM_BOT_TOKEN=None, TELEGRAM_CHAT_ID=None)
    tg = FakeTG()
    monkeypatch.setattr(N.urllib.request, "urlopen", tg)
    assert N.main() == 0
    assert tg.calls == []
    assert "not set" in capsys.readouterr().out


def test_telegram_outage_does_not_fail_the_step(tmp_path, monkeypatch):
    out = _out(tmp_path)
    _env(monkeypatch, OUT_DIR=str(out), EPISODES="hs_f1")
    monkeypatch.setattr(N.urllib.request, "urlopen", FakeTG(fail=True))
    monkeypatch.setattr(N.time, "sleep", lambda s: None)
    assert N.main() == 0


def test_token_is_never_printed(tmp_path, monkeypatch, capsys):
    out = _out(tmp_path)
    _env(monkeypatch, OUT_DIR=str(out), EPISODES="hs_f1")
    monkeypatch.setattr(N.urllib.request, "urlopen", FakeTG())
    N.main()
    printed = capsys.readouterr()
    assert "123:abc" not in printed.out + printed.err


def test_a_thumbnail_permission_warning_is_one_line_and_the_run_stays_green(tmp_path):
    """The channel cannot set custom stills: the film is uploaded, the message says so."""
    out = _out(tmp_path, upload={
        "videos": {"hs_f1": {"id": "vid1", "state": "uploaded PRIVATE",
                             "thumbnail": {"file": "hs_f1.thumbnail.png", "bytes": 902000,
                                           "warning": True,
                                           "state": "skipped - this channel cannot set custom "
                                                    "thumbnails yet (403); set the still in Studio"}}},
        "blocked": [], "skipped": [], "error": None, "caption_errors": [], "caption_warnings": [],
        "thumbnail_errors": [],
        "thumbnail_warnings": ["hs_f1: this channel cannot set custom thumbnails (403) - film "
                               "uploaded, set the still in Studio"]})
    text, ok = N.build_text(str(out), ["hs_f1"], env={"JOB_STATUS": "success"})
    assert ok is True
    assert "done (thumbnail warning)" in text
    assert "thumbnail warning (not fatal):" in text and "set the still in Studio" in text
    assert "thumbnail problem:" not in text
    assert "thumbnail hs_f1.thumbnail.png: skipped -" in text


def test_a_set_thumbnail_is_reported_without_a_warning(tmp_path):
    out = _out(tmp_path, upload={
        "videos": {"hs_f1": {"id": "vid1", "state": "uploaded PRIVATE",
                             "thumbnail": {"file": "hs_f1.thumbnail.png", "bytes": 902000,
                                           "state": "set"}}},
        "blocked": [], "skipped": [], "error": None, "caption_errors": [], "caption_warnings": [],
        "thumbnail_errors": [], "thumbnail_warnings": []})
    text, ok = N.build_text(str(out), ["hs_f1"], env={"JOB_STATUS": "success"})
    assert ok is True and "thumbnail hs_f1.thumbnail.png: set" in text
    assert "warning" not in text.split("next:")[0].lower()


def test_a_real_thumbnail_error_is_reported_as_a_problem(tmp_path):
    out = _out(tmp_path, upload={
        "videos": {"hs_f1": {"id": "vid1", "state": "uploaded PRIVATE",
                             "thumbnail": {"file": "hs_f1.thumbnail.png",
                                           "state": "ERROR 5 thumbnails.set failed: 500 Backend Error"}}},
        "blocked": [], "skipped": [], "error": None, "caption_errors": [], "caption_warnings": [],
        "thumbnail_errors": ["hs_f1: ERROR 5 thumbnails.set failed: 500 Backend Error"],
        "thumbnail_warnings": []})
    text, ok = N.build_text(str(out), ["hs_f1"], env={"JOB_STATUS": "success"})
    assert "thumbnail problem:" in text and "Backend Error" in text


def test_caption_and_thumbnail_warnings_are_both_named_in_the_head(tmp_path):
    out = _out(tmp_path, upload={
        "videos": {"hs_f1": {"id": "vid1", "state": "uploaded PRIVATE",
                             "captions": [{"lang": "en", "warning": True, "state": "skipped - token"}],
                             "thumbnail": {"file": "hs_f1.thumbnail.png", "warning": True,
                                           "state": "skipped - 403"}}},
        "blocked": [], "skipped": [], "error": None,
        "caption_errors": [], "caption_warnings": ["hs_f1 en: 403 insufficientPermissions - skipped"],
        "thumbnail_errors": [], "thumbnail_warnings": ["hs_f1: cannot set custom thumbnails"]})
    text, ok = N.build_text(str(out), ["hs_f1"], env={"JOB_STATUS": "success"})
    assert ok is True and "done (caption warning & thumbnail warning)" in text


def test_a_scheduled_release_is_reported_as_publishing_itself(tmp_path):
    """With publishAt set the owner does not have to make it public: say when it happens."""
    out = _out(tmp_path, upload={
        "videos": {"hs_f1": {"id": "vid1", "state": "uploaded PRIVATE, scheduled 2026-12-06 10:00 KST"}},
        "blocked": [], "skipped": [], "error": None, "caption_errors": [], "caption_warnings": [],
        "thumbnail_errors": [], "thumbnail_warnings": [],
        "publish_at": {"utc": "2026-12-06T01:00:00Z", "kst": "2026-12-06 10:00 KST"}})
    text, ok = N.build_text(str(out), ["hs_f1"], env={"JOB_STATUS": "success"})
    assert ok is True
    assert "uploaded PRIVATE, scheduled 2026-12-06 10:00 KST" in text
    assert "next: it publishes itself at 2026-12-06 10:00 KST" in text
    assert "make it public yourself" not in text


def test_a_private_upload_still_asks_the_owner_to_publish_it(tmp_path):
    out = _out(tmp_path, upload={"videos": {"hs_f1": {"id": "vid1", "state": "uploaded PRIVATE"}},
                                 "blocked": [], "skipped": [], "error": None, "caption_errors": [],
                                 "caption_warnings": [], "thumbnail_errors": [], "thumbnail_warnings": [],
                                 "publish_at": None})
    text, _ = N.build_text(str(out), ["hs_f1"], env={"JOB_STATUS": "success"})
    assert "make it public yourself" in text
