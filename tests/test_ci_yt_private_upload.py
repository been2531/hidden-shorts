#!/usr/bin/env python3
"""The private-upload guard: hs_f1-hs_f6 blocked, private+no publishAt, no videos.update, no repeats.

Every network call is a fake HTTP function, so nothing here touches YouTube.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

import ci_yt_private_upload as U  # noqa: E402

CHANNEL = "UCVmFq5azypW651i7pZJdcUg"
PROTECTED = ["hs_f1", "hs_f2", "hs_f3", "hs_f4", "hs_f5", "hs_f6"]
FULL = ["hs_f1_paper_diagram", "hs_f2_spot_ink", "hs_f3_minimal_icon",
        "hs_f4_doodle_story", "hs_f5_quiz", "hs_f6_kurzgesagt"]


def _py() -> list[str]:
    return sorted(p.stem for p in (REPO / "publish").glob("*.json"))


class FakeYT:
    """channels.list / playlistItems.list / resumable insert, recorded."""

    def __init__(self, channel=CHANNEL, titles=(), upload_id="vidNEW"):
        self.channel, self.titles, self.upload_id = channel, list(titles), upload_id
        self.calls = []
        self.upload_body = None

    def __call__(self, method, url, params=None, body=None, headers=None, raw=None, timeout=60):
        self.calls.append((method, url, params))
        if "oauth2" in url:
            return 200, {}, {"access_token": "tok"}
        if url.endswith("/channels"):
            return 200, {}, {"items": [{"id": self.channel,
                                        "contentDetails": {"relatedPlaylists": {"uploads": "UU"}}}]}
        if url.endswith("/playlistItems"):
            return 200, {}, {"items": [{"snippet": {"title": t}} for t in self.titles]}
        if "/upload/youtube/v3/videos" in url:
            self.upload_body = body
            return 200, {"location": "https://upload.example/session"}, {}
        if url.startswith("https://upload.example/"):
            return 200, {}, {"id": self.upload_id}
        raise AssertionError(f"unexpected call {method} {url}")


def _out(tmp_path: Path, ep: str, qa_pass: bool = True) -> Path:
    """An output dir holding one rendered episode: mp4 + QA sidecar (as nfmt.build writes them)."""
    out = tmp_path / "ci_out"
    out.mkdir(exist_ok=True)
    (out / f"{ep}.mp4").write_bytes(b"\x00" * 64)
    checks = {"resolution_1080x1920": True, "fps_30": True, "loudness_-14_LUFS": qa_pass}
    (out / f"{ep}.qa.json").write_text(json.dumps({
        "schema": "nfmt.qa/1.0", "episode": ep, "format": "paper_diagram",
        "mp4": str(out / f"{ep}.mp4"), "duration_s": 20.0,
        "qa": {"pass": qa_pass, "n": len(checks), "passed": sum(checks.values()),
               "failed": [k for k, v in checks.items() if not v], "checks": checks},
        "style_gate": {"applicable": True, "pass": True, "checks": {"colors_n90_le_4": True}},
        "warnings": [],
    }), encoding="utf-8")
    return out


META = {"id": "hs_x_demo", "title": "A Fresh Short: How It Works",
        "description": "d", "tags": ["t"], "categoryId": "28"}


def _env(monkeypatch, channel=CHANNEL):
    monkeypatch.setenv("YT_CLIENT_ID", "cid")
    monkeypatch.setenv("YT_CLIENT_SECRET", "csecret")
    monkeypatch.setenv("YT_REFRESH_TOKEN", "rtok")
    if channel is None:
        monkeypatch.delenv("EXPECTED_CHANNEL_ID", raising=False)
    else:
        monkeypatch.setenv("EXPECTED_CHANNEL_ID", channel)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    monkeypatch.setenv("YTUPLOAD_NOTIFY_TELEGRAM", "/opt/test/notify_telegram.py")


def test_protected_ids_are_hard_blocked_even_with_upload_enabled(tmp_path, monkeypatch):
    """The six shorts already scheduled 12/03-12/15 never reach the network."""
    _env(monkeypatch)
    out = tmp_path / "ci_out"
    out.mkdir()

    def never(*a, **k):
        raise AssertionError("a protected episode must not make any HTTP call")

    res = U.run(str(out), PROTECTED + FULL, version="v9", upload=True, http_fn=never)
    assert sorted(res["blocked"]) == sorted(PROTECTED + FULL)
    assert res["videos"] == {} and res["error"] is None


def test_protected_id_is_recognised_through_a_version_suffix():
    for ep in PROTECTED + FULL:
        assert U.is_protected(ep), ep
        assert U.is_protected(f"{ep}_v3"), ep
    for ep in ("hs_016", "hs_f7_new", "hs_102_fuel_nozzle"):
        assert not U.is_protected(ep), ep


def test_body_is_private_and_never_scheduled():
    meta = json.loads((REPO / "publish" / "hs_f1_paper_diagram.json").read_text(encoding="utf-8"))
    body = U.video_body(meta, "v2")
    assert body["status"]["privacyStatus"] == "private"
    assert "publishAt" not in body["status"]
    assert body["snippet"]["title"].endswith("(v2)")
    # a scheduling field in the metadata must not leak into the request
    meta["publish_at_kst"] = "2026-12-20T19:00"
    assert "publishAt" not in U.video_body(meta, "")["status"]


def test_upload_is_private_and_skips_a_title_already_on_the_channel(tmp_path, monkeypatch):
    _env(monkeypatch)
    ep = "hs_x_demo"
    out = _out(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))
    title = U.titled(META, "v2")
    fake = FakeYT(titles=[title])
    res = U.run(str(out), [ep], version="v2", http_fn=fake)
    assert res["videos"][ep]["state"].startswith("already on the channel")
    assert ep in res["skipped"]
    assert not any("/upload/youtube" in c[1] for c in fake.calls)


def test_upload_sends_private_body_and_never_updates_a_video(tmp_path, monkeypatch):
    _env(monkeypatch)
    ep = "hs_x_demo"
    out = _out(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))
    fake = FakeYT(titles=[])
    res = U.run(str(out), [ep], version="v2", http_fn=fake)
    assert res["error"] is None
    assert res["videos"][ep]["id"] == "vidNEW"
    assert fake.upload_body["status"]["privacyStatus"] == "private"
    assert "publishAt" not in fake.upload_body["status"]
    # no videos.update and no metadata edit: only the resumable upload may be a PUT
    puts = [(m, u) for m, u, _ in fake.calls if m == "PUT"]
    assert all(u.startswith("https://upload.example/") for _, u in puts), puts


def test_qc_fail_never_uploads(tmp_path, monkeypatch):
    _env(monkeypatch)
    ep = "hs_x_demo"
    out = _out(tmp_path, ep, qa_pass=False)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))
    fake = FakeYT()
    res = U.run(str(out), [ep], http_fn=fake)
    assert res["videos"] == {}
    assert fake.calls == []


def test_channel_mismatch_aborts_before_any_upload(tmp_path, monkeypatch):
    _env(monkeypatch, channel=CHANNEL)
    ep = "hs_x_demo"
    out = _out(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))
    fake = FakeYT(channel="UC_WRONG")
    res = U.run(str(out), [ep], http_fn=fake)
    assert res["error"] and "CHANNEL CHECK FAIL" in res["error"]
    assert not any("/upload/youtube" in c[1] for c in fake.calls)


def test_missing_expected_channel_id_uploads_nothing(tmp_path, monkeypatch):
    _env(monkeypatch, channel=None)
    ep = "hs_x_demo"
    out = _out(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))
    fake = FakeYT()
    res = U.run(str(out), [ep], http_fn=fake)
    assert res["error"] and "EXPECTED_CHANNEL_ID" in res["error"]
    assert fake.calls == []


def test_missing_credentials_uploads_nothing(tmp_path, monkeypatch):
    _env(monkeypatch)
    monkeypatch.delenv("YT_REFRESH_TOKEN")
    ep = "hs_x_demo"
    out = _out(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))
    fake = FakeYT()
    res = U.run(str(out), [ep], http_fn=fake)
    assert res["error"] and "YT_REFRESH_TOKEN" in res["error"]


def test_dry_run_makes_no_network_call(tmp_path, monkeypatch):
    _env(monkeypatch)
    ep = "hs_x_demo"
    out = _out(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))

    def never(*a, **k):
        raise AssertionError("dry-run must not touch the network")

    res = U.run(str(out), [ep], version="v2", dry_run=True, http_fn=never)
    assert res["videos"][ep]["state"].startswith("dry-run")
    assert res["dry_run"] is True


def test_cli_writes_upload_results_and_exits_clean(tmp_path, monkeypatch, capsys):
    _env(monkeypatch)
    ep = "hs_x_demo"
    out = _out(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))
    fake = FakeYT()
    monkeypatch.setattr(U, "HTTP", fake)
    assert U.main(["--dir", str(out), "--episodes", ep, "--version", "v2"]) == 0
    doc = json.loads((out / "upload_results.json").read_text(encoding="utf-8"))
    assert doc["videos"][ep]["id"] == "vidNEW"


def test_no_publish_at_literal_in_the_module():
    src = Path(U.__file__).read_text(encoding="utf-8")
    assert "videos.update(" not in src and "yt.update_video_status" not in src   # never edits a video
    assert "/videos\"" not in src               # no videos.* endpoint at all
    assert "/home/box" not in src
