"""ytupload unit + dry-run tests. No videos.insert/update.

  python3 tests/test_ytupload.py
"""
import datetime as dt
import io
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest import mock

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

from ytupload import (  # noqa: E402
    Client, Fail, QuotaExceeded, add_to_playlist, build_video_body, check_channel,
    is_quota_error, parse_publish_at, require_expected_channel_id, resolve_credential_paths,
    resumable_insert, upload_captions,
)
import youtube_upload as hidden  # noqa: E402


# Snapshot of tools/youtube_upload.py:build_body from commit 8555a01 (pre-extraction).
def old_build_body(m, publish_utc):
    status = {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True,
              "embeddable": True, "publicStatsViewable": True, "license": "youtube"}
    if publish_utc:
        status["publishAt"] = publish_utc
    snippet = {"title": m["title"], "description": m.get("description", ""), "tags": m.get("tags", []),
               "categoryId": str(m["categoryId"]), "defaultLanguage": m.get("defaultLanguage", "en"),
               "defaultAudioLanguage": m.get("defaultAudioLanguage", "en")}
    body = {"snippet": snippet, "status": status}
    if m.get("localizations"):
        body["localizations"] = m["localizations"]
    return body


HS016 = REPO / "publish" / "hs_016.json"
HIDDEN_CHANNEL = "UCVmFq5azypW651i7pZJdcUg"
HIDDEN_TOKEN = "/home/box/.hiddensystems/youtube_token.json"
HIDDEN_CLIENT = "/home/box/.hiddensystems/client_secret.json"


def _hs016():
    return json.loads(HS016.read_text(encoding="utf-8"))


def _pub(m, now=None):
    errors = []
    pub, kst = parse_publish_at(m.get("publish_at_kst"), errors, now=now)
    return pub, kst, errors


# hs_016's own publish time is 2026-11-13 22:00 KST.  Pin the clock a few days before it, or the
# "get a token, then parse" test turns red by itself once that date passes.
BEFORE_HS016 = dt.datetime(2026, 11, 10, 0, 0, tzinfo=dt.timezone.utc)


def test_build_body_matches_old_hs016():
    m = _hs016()
    pub, _, errors = _pub(m, now=BEFORE_HS016)
    assert not errors and pub == "2026-11-13T13:00:00Z"
    old = old_build_body(m, pub)
    assert hidden.build_body(m, pub) == old
    assert build_video_body(m, publish_at_utc=pub) == old
    assert old["status"]["publishAt"] == "2026-11-13T13:00:00Z"
    assert old["status"]["selfDeclaredMadeForKids"] is False
    assert old["status"]["containsSyntheticMedia"] is True
    assert old["snippet"]["categoryId"] == "28"
    assert len(old["localizations"]) == 20
    # Hidden build_body ignores made_for_kids (hs_016 has the field)
    assert "made_for_kids" in m
    aliased = build_video_body(m, publish_at_utc=pub, apply_made_for_kids_alias=True)
    assert aliased["status"]["selfDeclaredMadeForKids"] == bool(m["made_for_kids"])


def test_build_body_schedule_and_globe_defaults():
    meta = {"title": "X", "description": "d", "tags": ["t"], "categoryId": "27",
            "localizations": {"ko": {"title": "엑스", "description": "설명"}}}
    body = build_video_body(meta, publish_at_utc="2026-11-13T13:00:00Z")
    assert body["status"]["publishAt"] == "2026-11-13T13:00:00Z"
    assert body["localizations"]["ko"]["title"] == "엑스"
    private_first = build_video_body(meta, publish_at_utc="2026-11-13T13:00:00Z", include_publish_at=False)
    assert "publishAt" not in private_first["status"]
    assert private_first["status"]["privacyStatus"] == "private"
    no_cat = {"title": "X"}
    gf = build_video_body(no_cat, default_category_id="27")
    assert gf["snippet"]["categoryId"] == "27"


def _cred_dir():
    d = tempfile.TemporaryDirectory()
    tok = Path(d.name) / "token.json"
    cli = Path(d.name) / "client.json"
    tok.write_text(json.dumps({"refresh_token": "r", "scope": "https://www.googleapis.com/auth/youtube.upload",
                               "savedAt": "test"}))
    cli.write_text(json.dumps({"installed": {"client_id": "cid", "client_secret": "csec"}}))
    return d, str(tok), str(cli)


class FakeYouTube:
    def __init__(self, channel_id=HIDDEN_CHANNEL, title="Hidden Systems"):
        self.channel_id = channel_id
        self.title = title
        self.calls = []
        self.upload_body = None
        self.playlist_body = None
        self.caption_raw = None

    def __call__(self, method, url, params=None, body=None, headers=None, raw=None, timeout=60):
        rec = {"method": method, "url": url, "params": params, "body": body,
               "has_raw": raw is not None, "timeout": timeout}
        self.calls.append(rec)
        if "oauth2.googleapis.com/token" in url:
            return 200, {}, {"access_token": "fake-at", "scope": "https://www.googleapis.com/auth/youtube.upload"}
        if url.rstrip("/").endswith("/channels") or "/channels?" in url or url.endswith("/channels"):
            return 200, {}, {"items": [{"id": self.channel_id, "snippet": {"title": self.title}}]}
        if "/upload/youtube/v3/videos" in url and method == "POST":
            self.upload_body = body
            return 200, {"Location": "https://upload.example/session"}, {}
        if url.startswith("https://upload.example/") and method == "PUT":
            return 200, {}, {"id": "vid123", "status": {"privacyStatus": "private"}}
        if "/upload/youtube/v3/captions" in url and method == "POST":
            self.caption_raw = raw
            return 200, {}, {"id": "cap1"}
        if url.rstrip("/").endswith("/playlistItems") or "/playlistItems" in url:
            self.playlist_body = body
            return 200, {}, {"id": "plitem1"}
        if "/videos" in url and method == "PUT":
            return 200, {}, {"id": "vid123", "status": body.get("status") if body else {}}
        if "/videos" in url and method == "GET":
            return 200, {}, {"items": [{"id": "vid123", "status": {"privacyStatus": "private"}}]}
        return 500, {}, {"error": "unhandled " + url}

    def write_urls(self):
        return [c["url"] for c in self.calls
                if c["method"] in ("POST", "PUT") and "oauth2" not in c["url"]]


def test_mocked_upload_schedule_playlist_localizations():
    http = FakeYouTube()
    td, tok, cli = _cred_dir()
    try:
        client = Client(tok, cli, HIDDEN_CHANNEL, http_fn=http)
        cid, title = client.authenticate()
        assert cid == HIDDEN_CHANNEL and title == "Hidden Systems"
        meta = {"title": "T", "description": "D #a #b #c #d", "tags": ["t"], "categoryId": "28",
                "localizations": {"ko": {"title": "제목", "description": "설명"}}}
        body = build_video_body(meta, publish_at_utc="2026-11-13T13:00:00Z")
        with tempfile.NamedTemporaryFile(suffix=".mp4") as vf, tempfile.NamedTemporaryFile(suffix=".srt") as sf:
            vf.write(b"fake-mp4"); vf.flush()
            sf.write(b"1\n00:00:00,000 --> 00:00:01,000\nHi\n"); sf.flush()
            result = client.upload_video(vf.name, body)
            cap = client.upload_captions(result["id"], sf.name, "en")
            pl = client.add_to_playlist(result["id"], "PLTEST")
        assert result["id"] == "vid123"
        assert cap == "cap1" and pl == "plitem1"
        assert http.upload_body["status"]["publishAt"] == "2026-11-13T13:00:00Z"
        assert http.upload_body["localizations"]["ko"]["title"] == "제목"
        assert http.upload_body["snippet"]["categoryId"] == "28"
        assert http.playlist_body["snippet"]["playlistId"] == "PLTEST"
        assert http.playlist_body["snippet"]["resourceId"]["videoId"] == "vid123"
        # no thumbnail endpoint
        assert not any("thumbnails" in c["url"] for c in http.calls)
        parts = http.calls[[i for i, c in enumerate(http.calls) if "/upload/youtube/v3/videos" in c["url"]][0]]["params"]["part"]
        assert "localizations" in parts and "snippet" in parts and "status" in parts
    finally:
        td.cleanup()


def test_channel_guard_blocks_writes(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    monkeypatch.setenv("YTUPLOAD_NOTIFY_TELEGRAM", "/opt/test/notify_telegram.py")
    http = FakeYouTube(channel_id="UC_WRONG")
    td, tok, cli = _cred_dir()
    try:
        with mock.patch("ytupload.core.subprocess.run") as run:
            run.return_value = mock.Mock(returncode=0)
            client = Client(tok, cli, HIDDEN_CHANNEL, http_fn=http)
            try:
                client.authenticate()
                raise AssertionError("expected Fail 4")
            except Fail as e:
                assert e.code == 4
            assert client._guarded is False
            try:
                client.upload_video("/dev/null", {"snippet": {}, "status": {}})
                raise AssertionError("expected unguarded write to fail")
            except Fail as e:
                assert e.code == 4
            assert not any("/upload/youtube" in c["url"] or "playlistItems" in c["url"] for c in http.calls)
            assert run.called  # mismatch alert attempted, mocked (no real Telegram)
    finally:
        td.cleanup()


def test_channel_guard_helper_and_quota(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    monkeypatch.setenv("YTUPLOAD_NOTIFY_TELEGRAM", "/opt/test/notify_telegram.py")

    def wrong(method, url, *a, **kw):
        return 200, {}, {"items": [{"id": "UC_OTHER", "snippet": {"title": "x"}}]}
    with mock.patch("ytupload.core.subprocess.run") as run:
        run.return_value = mock.Mock(returncode=0)
        try:
            check_channel("tok", HIDDEN_CHANNEL, http_fn=wrong)
            raise AssertionError("expected Fail 4")
        except Fail as e:
            assert e.code == 4
        assert run.called

    payload = {"error": {"errors": [{"reason": "quotaExceeded"}], "code": 403}}
    assert is_quota_error(403, payload)
    assert is_quota_error(429, {})
    assert not is_quota_error(403, {"error": {"errors": [{"reason": "forbidden"}]}})

    def quota_http(method, url, *a, **kw):
        if "oauth2" in url:
            return 200, {}, {"access_token": "x", "scope": ""}
        if "/channels" in url:
            return 200, {}, {"items": [{"id": HIDDEN_CHANNEL, "snippet": {"title": "H"}}]}
        return 403, {}, payload

    td, tok, cli = _cred_dir()
    try:
        client = Client(tok, cli, HIDDEN_CHANNEL, http_fn=quota_http)
        client.authenticate()
        with tempfile.NamedTemporaryFile(suffix=".mp4") as vf:
            vf.write(b"x"); vf.flush()
            try:
                client.upload_video(vf.name, build_video_body({"title": "t", "categoryId": "28"}))
                raise AssertionError("expected QuotaExceeded")
            except QuotaExceeded as e:
                assert e.code == 5
    finally:
        td.cleanup()


def test_cli_dry_run_body_matches_old(tmp_path):
    """RZ_LEGACY_UPLOAD=1 --dry-run of hs_016: request body identical, no insert/update."""
    import subprocess
    if not (os.path.exists(HIDDEN_TOKEN) and os.path.exists(HIDDEN_CLIENT)):
        pytest.skip("Hidden token not present: the dry run refreshes it, so this is box-only")
    # hs_016's published date has passed; the same metadata with a future release time keeps this
    # test about the request body instead of about today's clock
    m = {**_hs016(), "publish_at_kst": "2099-01-01T22:00"}
    meta_path = tmp_path / "hs_016_future.json"
    meta_path.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    pub, _, errors = _pub(m, now=BEFORE_HS016)
    assert not errors
    old = old_build_body(m, pub)
    env = os.environ.copy()
    env["RZ_LEGACY_UPLOAD"] = "1"
    # never inherit a confirm flag
    proc = subprocess.run(
        [sys.executable, str(REPO / "tools" / "youtube_upload.py"), str(meta_path), "--dry-run"],
        cwd=str(REPO), env=env, capture_output=True, text=True,
    )
    out = proc.stdout + proc.stderr
    assert proc.returncode == 0, out[-2000:]
    assert "DRY RUN OK - nothing uploaded" in out
    assert "nothing uploaded" in out
    assert f"CHANNEL CHECK: OK {HIDDEN_CHANNEL}" in out
    # logged status/snippet/description match the old body
    status_line = next(l for l in out.splitlines() if l.startswith("status: "))
    logged_status = json.loads(status_line[len("status: "):])
    assert logged_status == old["status"]
    snippet_line = next(l for l in out.splitlines() if l.startswith("snippet: "))
    logged_snippet = json.loads(snippet_line[len("snippet: "):])
    expected_snip = {k: v for k, v in old["snippet"].items() if k not in ("title", "description")}
    assert logged_snippet == expected_snip
    desc_line = next(l for l in out.splitlines() if l.startswith("description: "))
    assert json.loads(desc_line[len("description: "):]) == old["snippet"]["description"]
    assert f"{len(old['localizations'])} languages" in out
    assert old["snippet"]["title"] in out
    assert "videos.insert" not in out.lower()
    assert "--confirm-upload" not in " ".join(sys.argv)


def test_readonly_channels_list():
    """Real channels.list(mine) with Hidden's token. No write calls."""
    if not (os.path.exists(HIDDEN_TOKEN) and os.path.exists(HIDDEN_CLIENT)):
        print("SKIP test_readonly_channels_list: Hidden token not present")
        return
    recorded = []

    def wrapping(method, url, params=None, body=None, headers=None, raw=None, timeout=60):
        recorded.append((method, url))
        from ytupload.core import http as real_http
        return real_http(method, url, params=params, body=body, headers=headers, raw=raw, timeout=timeout)

    client = Client(HIDDEN_TOKEN, HIDDEN_CLIENT, HIDDEN_CHANNEL, http_fn=wrapping)
    cid, title = client.authenticate()
    assert cid == HIDDEN_CHANNEL
    assert title
    write_urls = [u for m, u in recorded if m in ("POST", "PUT", "DELETE") and "oauth2.googleapis.com/token" not in u]
    assert write_urls == [], write_urls
    assert any(m == "GET" and "/channels" in u for m, u in recorded)
    assert not any("/videos" in u for _, u in recorded)


def _notify_cmd(run_mock):
    assert run_mock.called
    args, kwargs = run_mock.call_args
    cmd = args[0]
    assert kwargs.get("stdout") is not None  # captured, secrets not printed
    return cmd


def test_mismatch_alerts_and_aborts(monkeypatch):
    """Mismatch must abort before any write and call the Telegram notifier (mocked).

    The notifier script is an env choice ($YTUPLOAD_NOTIFY_TELEGRAM), never a baked-in home path;
    this pins it so the test behaves the same on a box and on a clean runner.
    """
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    script = "/opt/test/notify_telegram.py"
    monkeypatch.setenv("YTUPLOAD_NOTIFY_TELEGRAM", script)
    http = FakeYouTube(channel_id="UC_WRONG")
    td, tok, cli = _cred_dir()
    try:
        with mock.patch("ytupload.core.subprocess.run") as run:
            run.return_value = mock.Mock(returncode=0)
            client = Client(tok, cli, HIDDEN_CHANNEL, http_fn=http,
                            bot_name="Hidden Systems", task="publish/hs_016.json")
            try:
                client.authenticate()
                raise AssertionError("expected Fail 4")
            except Fail as e:
                assert e.code == 4
            assert client._guarded is False
            assert not any("/upload/youtube" in c["url"] or "playlistItems" in c["url"]
                           or "/videos" in c["url"] for c in http.calls)
            cmd = _notify_cmd(run)
            assert cmd[0] == "python3"
            assert cmd[1] == script
            assert cmd[cmd.index("--status") + 1] == "❌"
            assert cmd[cmd.index("--title") + 1] == "채널 불일치로 업로드 중단"
            assert cmd[cmd.index("--bot") + 1] == "Hidden Systems"
            assert cmd[cmd.index("--task") + 1] == "publish/hs_016.json"
            assert cmd[cmd.index("--result") + 1] == f"token channel UC_WRONG != expected {HIDDEN_CHANNEL}"
            assert "--immediate" in cmd
    finally:
        td.cleanup()


def test_mismatch_notifier_failure_still_aborts(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    monkeypatch.setenv("YTUPLOAD_NOTIFY_TELEGRAM", "/opt/test/notify_telegram.py")
    http = FakeYouTube(channel_id="UC_WRONG")
    td, tok, cli = _cred_dir()
    try:
        with mock.patch("ytupload.core.subprocess.run", side_effect=OSError("notifier down")) as run:
            client = Client(tok, cli, HIDDEN_CHANNEL, http_fn=http, bot_name="Hidden Systems")
            try:
                client.authenticate()
                raise AssertionError("expected Fail 4")
            except Fail as e:
                assert e.code == 4
            assert run.called
            assert client._guarded is False
    finally:
        td.cleanup()


def test_missing_expected_id_raises():
    td, tok, cli = _cred_dir()
    try:
        for bad in (None, "", "   "):
            try:
                Client(tok, cli, bad)
                raise AssertionError(f"Client accepted {bad!r}")
            except Fail as e:
                assert e.code == 4
            try:
                require_expected_channel_id(bad)
                raise AssertionError(f"require accepted {bad!r}")
            except Fail as e:
                assert e.code == 4
            try:
                check_channel("tok", bad)
                raise AssertionError(f"check_channel accepted {bad!r}")
            except Fail as e:
                assert e.code == 4
        try:
            Client(tok, cli)
            raise AssertionError("Client() without expected_channel_id should raise")
        except Fail as e:
            assert e.code == 4
        # write helpers refuse a missing expected id (keyword-only, no default)
        import inspect
        for fn in (resumable_insert, upload_captions, add_to_playlist):
            assert "expected_channel_id" in inspect.signature(fn).parameters
            param = inspect.signature(fn).parameters["expected_channel_id"]
            assert param.default is inspect.Parameter.empty
    finally:
        td.cleanup()


def test_no_default_paths():
    import inspect
    import ytupload.core as core
    src = inspect.getsource(core)
    assert "/home/box/.hiddensystems" not in src
    assert "shorts-labs" not in src
    assert "UCVmFq5azypW651i7pZJdcUg" not in src
    assert "UCnHLNv3MZ3WuPRThbD5q8gA" not in src
    saved_tok, saved_cli = os.environ.pop("YTUPLOAD_TOKEN", None), os.environ.pop("YTUPLOAD_CLIENT_SECRET", None)
    try:
        try:
            resolve_credential_paths()
            raise AssertionError("expected Fail 3 without paths")
        except Fail as e:
            assert e.code == 3
        try:
            resolve_credential_paths(None, None)
            raise AssertionError("expected Fail 3")
        except Fail as e:
            assert e.code == 3
        try:
            resolve_credential_paths("", "")
            raise AssertionError("expected Fail 3")
        except Fail as e:
            assert e.code == 3
        # env is honored only when explicitly set
        os.environ["YTUPLOAD_TOKEN"] = "/tmp/fake-token.json"
        os.environ["YTUPLOAD_CLIENT_SECRET"] = "/tmp/fake-client.json"
        assert resolve_credential_paths() == ("/tmp/fake-token.json", "/tmp/fake-client.json")
        # but expected_channel_id is still required
        try:
            Client(expected_channel_id=None)
            raise AssertionError("Client must require expected_channel_id even with env creds")
        except Fail as e:
            assert e.code == 4
    finally:
        if saved_tok is None:
            os.environ.pop("YTUPLOAD_TOKEN", None)
        else:
            os.environ["YTUPLOAD_TOKEN"] = saved_tok
        if saved_cli is None:
            os.environ.pop("YTUPLOAD_CLIENT_SECRET", None)
        else:
            os.environ["YTUPLOAD_CLIENT_SECRET"] = saved_cli


def test_hidden_wrapper_pins_channel():
    home = str(Path.home() / ".hiddensystems")
    assert hidden.TOKEN == os.path.join(home, "youtube_token.json")
    assert hidden.CLIENT == os.path.join(home, "client_secret.json")
    assert hidden.EXPECT_CHANNEL_ID == HIDDEN_CHANNEL
    import inspect
    assert list(inspect.signature(hidden.access_token).parameters) == []
    # check_channel only accepts an optional task, not a channel override
    params = inspect.signature(hidden.check_channel).parameters
    assert list(params) == ["at", "task"]


def run():
    tests = [
        test_build_body_matches_old_hs016,
        test_build_body_schedule_and_globe_defaults,
        test_mocked_upload_schedule_playlist_localizations,
        test_channel_guard_blocks_writes,
        test_channel_guard_helper_and_quota,
        test_mismatch_alerts_and_aborts,
        test_mismatch_notifier_failure_still_aborts,
        test_missing_expected_id_raises,
        test_no_default_paths,
        test_hidden_wrapper_pins_channel,
        test_cli_dry_run_body_matches_old,
        test_readonly_channels_list,
    ]
    failed = 0
    for fn in tests:
        try:
            if "tmp_path" in fn.__code__.co_varnames[:fn.__code__.co_argcount]:
                fn(Path(tempfile.mkdtemp()))
            else:
                fn()
            print("OK", fn.__name__)
        except pytest.skip.Exception as e:        # box-only: reported, not a failure
            print("SKIP", fn.__name__, e)
        except Exception as e:
            failed += 1
            print("FAIL", fn.__name__, type(e).__name__, e)
            import traceback
            traceback.print_exc()
    if failed:
        raise SystemExit(failed)
    print(f"all {len(tests)} tests passed")


if __name__ == "__main__":
    run()
