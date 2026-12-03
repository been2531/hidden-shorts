#!/usr/bin/env python3
"""The private-upload guard: hs_f1-hs_f6 blocked, private (+ publish_at only when asked), no
videos.update, no repeats.

Every network call is a fake HTTP function, so nothing here touches YouTube.
"""
from __future__ import annotations

import datetime as dt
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
    """channels.list / playlistItems.list / resumable insert / captions.list+insert, recorded."""

    def __init__(self, channel=CHANNEL, titles=(), upload_id="vidNEW", captions=None,
                 caption_status=200, caption_error=None, thumb_status=200, thumb_body=None):
        self.channel, self.titles, self.upload_id = channel, list(titles), upload_id
        self.calls = []
        self.upload_body = None
        # an entry may be a bare title or (title, video_id) - as the uploads playlist gives both
        self.videos = {}
        for t in self.titles:
            name, vid = (t, "vid" + str(abs(hash(t)) % 10000)) if isinstance(t, str) else t
            self.videos[name] = vid
        self.captions = dict(captions or {})      # video_id -> [language, ...]
        self.caption_status = caption_status
        self.caption_error = caption_error        # body returned when caption_status != 200
        self.caption_posts = []                   # (url, params, raw bytes)
        self.thumb_status = thumb_status
        self.thumb_body = thumb_body              # body returned when thumb_status != 200
        self.thumb_posts = []                     # (url, params, headers, raw bytes)

    def __call__(self, method, url, params=None, body=None, headers=None, raw=None, timeout=60):
        self.calls.append((method, url, params))
        if "oauth2" in url:
            return 200, {}, {"access_token": "tok"}
        if url.endswith("/channels"):
            return 200, {}, {"items": [{"id": self.channel,
                                        "contentDetails": {"relatedPlaylists": {"uploads": "UU"}}}]}
        if url.endswith("/playlistItems"):
            return 200, {}, {"items": [{"snippet": {"title": t,
                                                     "resourceId": {"kind": "youtube#video",
                                                                    "videoId": v}}}
                                       for t, v in self.videos.items()]}
        if "/upload/youtube/v3/videos" in url:
            self.upload_body = body
            return 200, {"location": "https://upload.example/session"}, {}
        if url.startswith("https://upload.example/"):
            return 200, {}, {"id": self.upload_id}
        if "/upload/youtube/v3/thumbnails/set" in url:
            self.thumb_posts.append((url, params, headers, raw))
            if self.thumb_status != 200:
                return self.thumb_status, {}, (self.thumb_body or
                                               {"error": {"code": 403, "errors": [{
                                                   "reason": "forbidden",
                                                   "message": "The authenticated user doesn't have "
                                                              "permissions to upload and set custom "
                                                              "video thumbnails."}]}})
            return 200, {}, {"kind": "youtube#thumbnailSetResponse",
                             "items": [{"default": {"url": "https://i.ytimg.com/vi/x/hqdefault.jpg"}}]}
        if "/upload/youtube/v3/captions" in url:
            self.caption_posts.append((url, params, raw))
            if self.caption_status != 200:
                return self.caption_status, {}, (self.caption_error or
                                                 {"error": {"errors": [{"reason": "insufficientPermissions"}],
                                                            "message": "insufficientPermissions"}})
            return 200, {}, {"id": f"cap{len(self.caption_posts)}"}
        if url.endswith("/captions"):
            if self.caption_status != 200:
                return self.caption_status, {}, {"error": {"message": "insufficientPermissions"}}
            langs = self.captions.get((params or {}).get("videoId"), [])
            return 200, {}, {"items": [{"snippet": {"language": l}} for l in langs]}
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


# ---------------------------------------------------------------- captions ---
SRT = ("1\n00:00:01,100 --> 00:00:04,216\n"
       "In nineteen sixty, these two\ncountries earned the same money:\n\n"
       "2\n00:00:04,356 --> 00:00:07,145\n"
       "two hundred and sixty-nine\ndollars a person.\n")


def _with_srt(tmp_path: Path, ep: str, lang: str = "en", body: str = SRT, **kw) -> Path:
    out = _out(tmp_path, ep, **kw)
    (out / f"{ep}.{lang}.srt").write_text(body, encoding="utf-8")
    return out


def test_an_uploaded_film_carries_its_english_caption_track(tmp_path, monkeypatch):
    _env(monkeypatch)
    ep = "hs_x_demo"
    out = _with_srt(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))
    fake = FakeYT()
    res = U.run(str(out), [ep], version="v2", http_fn=fake)
    assert res["error"] is None and res["caption_errors"] == []
    cap = res["videos"][ep]["captions"][0]
    assert cap["lang"] == "en" and cap["id"] == "cap1" and cap["state"] == "uploaded (en)"
    url, params, raw = fake.caption_posts[0]
    assert params["uploadType"] == "multipart" and params["part"] == "snippet"
    assert b'"videoId": "vidNEW"' in raw and b'"language": "en"' in raw
    assert b'"name": "English"' in raw and b"application/x-subrip" in raw
    assert SRT.encode() in raw
    # the video itself is still a private insert; no metadata edit came with the captions
    assert fake.upload_body["status"]["privacyStatus"] == "private"
    assert "publishAt" not in fake.upload_body["status"]
    assert not any(c[0] == "PUT" and "upload.example" not in c[1] for c in fake.calls)


def test_dry_run_names_the_caption_file_it_would_upload(tmp_path, monkeypatch):
    _env(monkeypatch)
    ep = "hs_x_demo"
    out = _with_srt(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))

    def never(*a, **k):
        raise AssertionError("dry-run must not touch the network")

    res = U.run(str(out), [ep], version="v2", dry_run=True, http_fn=never)
    cap = res["videos"][ep]["captions"][0]
    assert cap["file"] == f"{ep}.en.srt" and cap["state"].startswith("dry-run: would upload")
    assert "en" in cap["state"]


def test_every_language_srt_is_found_and_english_comes_first(tmp_path):
    ep = "hs_x_demo"
    out = _with_srt(tmp_path, ep, "ko")
    (out / f"{ep}.en.srt").write_text(SRT, encoding="utf-8")
    (out / f"{ep}.final.srt").write_text(SRT, encoding="utf-8")     # not a language code
    (out / f"{ep}.en.forced.srt").write_text(SRT, encoding="utf-8")  # not the contract
    got = [lang for lang, _p in U.caption_files(str(out), ep)]
    assert got == ["en", "ko"], got


def test_a_video_that_already_has_that_language_is_not_given_it_again(tmp_path, monkeypatch):
    _env(monkeypatch)
    ep = "hs_x_demo"
    out = _with_srt(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))
    title = U.titled(META, "v2")
    fake = FakeYT(titles=[(title, "vidOLD")], captions={"vidOLD": ["en"]})
    res = U.run(str(out), [ep], version="v2", http_fn=fake)
    assert res["videos"][ep]["captions"][0]["state"] == "already on the video (en)"
    assert fake.caption_posts == []


def test_a_re_run_attaches_the_track_to_the_video_it_found_by_title(tmp_path, monkeypatch):
    _env(monkeypatch)
    ep = "hs_x_demo"
    out = _with_srt(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))
    title = U.titled(META, "v2")
    fake = FakeYT(titles=[(title, "vidOLD")])
    res = U.run(str(out), [ep], version="v2", http_fn=fake)
    assert ep in res["skipped"] and res["videos"][ep]["id"] is None
    assert res["videos"][ep]["captions"][0]["id"] == "cap1"
    assert b'"videoId": "vidOLD"' in fake.caption_posts[0][2]


def test_a_re_run_without_the_caption_scope_is_green_too(tmp_path, monkeypatch):
    """The film is already on the channel; only the track is attempted, and a 403 is a warning."""
    _env(monkeypatch)
    ep = "hs_x_demo"
    out = _with_srt(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))
    title = U.titled(META, "v2")
    fake = FakeYT(titles=[(title, "vidOLD")], caption_status=403)
    monkeypatch.setattr(U, "HTTP", fake)
    res = U.run(str(out), [ep], version="v2", http_fn=fake)
    assert ep in res["skipped"] and res["videos"][ep]["id"] is None
    assert res["caption_errors"] == [] and res["caption_warnings"]
    assert res["videos"][ep]["captions"][0]["warning"] is True
    assert fake.caption_posts and b'"videoId": "vidOLD"' in fake.caption_posts[0][2]
    assert U.main(["--dir", str(out), "--episodes", ep, "--version", "v2"]) == 0


def test_no_srt_means_no_caption_call(tmp_path, monkeypatch):
    _env(monkeypatch)
    ep = "hs_x_demo"
    out = _out(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))
    fake = FakeYT()
    res = U.run(str(out), [ep], version="v2", http_fn=fake)
    assert res["videos"][ep]["id"] == "vidNEW"
    assert "captions" not in res["videos"][ep]
    assert fake.caption_posts == []


def test_a_403_scope_shortage_is_a_warning_and_the_run_stays_green(tmp_path, monkeypatch):
    """The refresh token can lack youtube.force-ssl: the film is fine, the track is skipped."""
    _env(monkeypatch)
    ep = "hs_x_demo"
    out = _with_srt(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))
    fake = FakeYT(caption_status=403)
    monkeypatch.setattr(U, "HTTP", fake)
    res = U.run(str(out), [ep], version="v2", http_fn=fake)
    # the film went up private and is untouched by the caption failure
    assert res["videos"][ep]["id"] == "vidNEW"
    assert res["videos"][ep]["state"] == "uploaded PRIVATE"
    # not an error: a warning, kept with its raw 403 for the log
    assert res["caption_errors"] == []
    assert len(res["caption_warnings"]) == 1 and ep in res["caption_warnings"][0]
    assert "insufficientPermissions" in res["caption_warnings"][0]
    cap = res["videos"][ep]["captions"][0]
    assert cap["warning"] is True and cap["state"].startswith("skipped")
    assert cap["error"].startswith("ERROR 403")
    # exit 0: a caption-scope shortage never turns the upload job red
    assert U.main(["--dir", str(out), "--episodes", ep, "--version", "v2"]) == 0
    doc = json.loads((out / "upload_results.json").read_text(encoding="utf-8"))
    assert doc["caption_errors"] == [] and doc["caption_warnings"]
    assert doc["videos"][ep]["captions"][0]["warning"] is True


@pytest.mark.parametrize("state", [
    'ERROR 403 {"error": {"errors": [{"reason": "insufficientPermissions"}], '
    '"message": "insufficientPermissions"}}',
    'ERROR 403 {"error": {"code": 403, "errors": [{"reason": "insufficientPermissions", '
    '"message": "Request had insufficient authentication scopes."}]}}',
    "ERROR 403 ACCESS_TOKEN_SCOPE_INSUFFICIENT",
    "ERROR 401 insufficient authentication scopes",
])
def test_a_missing_scope_is_recognised_in_every_403_wording(state):
    assert U.caption_scope_error(state) is True


@pytest.mark.parametrize("state", [
    "ERROR 403 quota dailyLimitExceeded",
    "ERROR 500 Backend Error",
    'ERROR 400 {"error": {"message": "The video does not exist"}}',
    "ERROR 403 forbidden (captions.insert is disabled for this channel)",
    "uploaded (en)",
    "already on the video (en)",
    "skipped - the token lacks the youtube.force-ssl scope, add the track in Studio",
])
def test_any_other_caption_result_is_not_a_scope_warning(state):
    assert U.caption_scope_error(state) is False


def test_a_real_caption_error_still_fails_the_run(tmp_path, monkeypatch):
    """Only the scope shortage is non-fatal; a 500 on captions.insert is a real error."""
    _env(monkeypatch)
    ep = "hs_x_demo"
    out = _with_srt(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))
    fake = FakeYT(caption_status=500, caption_error={"error": {"message": "Backend Error"}})
    monkeypatch.setattr(U, "HTTP", fake)
    res = U.run(str(out), [ep], version="v2", http_fn=fake)
    assert res["videos"][ep]["id"] == "vidNEW"
    assert res["caption_warnings"] == []
    assert res["caption_errors"] and ep in res["caption_errors"][0]
    assert res["videos"][ep]["captions"][0]["state"].startswith("ERROR 500")
    assert U.main(["--dir", str(out), "--episodes", ep, "--version", "v2"]) == 1


def test_protected_ids_never_reach_the_caption_endpoint(tmp_path, monkeypatch):
    _env(monkeypatch)
    out = _with_srt(tmp_path, "hs_f5_quiz")

    def never(*a, **k):
        raise AssertionError("a protected episode must not make any HTTP call")

    res = U.run(str(out), ["hs_f5_quiz"], http_fn=never)
    assert res["blocked"] == ["hs_f5_quiz"] and res["caption_errors"] == []


# --------------------------------------------------------------- thumbnail ---
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 512      # bytes only: the tool reads size and ships them


def _with_thumb(tmp_path: Path, ep: str, name: str | None = None, blob: bytes = PNG, **kw) -> Path:
    """The output dir engine/ci_run.py leaves: mp4 + QA sidecar + the 1280x720 still."""
    out = _out(tmp_path, ep, **kw)
    (out / (name or f"{ep}.thumbnail.png")).write_bytes(blob)
    return out


def test_the_still_of_the_new_upload_is_set_with_thumbnails_set(tmp_path, monkeypatch):
    """A private film goes up, then its 1280x720 opening frame is attached to that video."""
    _env(monkeypatch)
    ep = "hs_x_demo"
    out = _with_thumb(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))
    fake = FakeYT()
    monkeypatch.setattr(U, "HTTP", fake)
    res = U.run(str(out), [ep], version="v2", http_fn=fake)
    assert res["error"] is None and res["thumbnail_errors"] == [] and res["thumbnail_warnings"] == []
    th = res["videos"][ep]["thumbnail"]
    assert th["state"] == "set" and th["file"] == f"{ep}.thumbnail.png" and th["bytes"] == len(PNG)
    url, params, headers, raw = fake.thumb_posts[0]
    assert params == {"videoId": "vidNEW", "uploadType": "media"}
    assert headers["content-type"] == "image/png" and raw == PNG
    # the still is attached to the video this run made, and nothing else is edited
    assert fake.upload_body["status"]["privacyStatus"] == "private"
    assert U.main(["--dir", str(out), "--episodes", ep, "--version", "v2"]) == 0


def test_a_jpeg_still_is_accepted_too_and_sent_as_image_jpeg(tmp_path, monkeypatch):
    _env(monkeypatch)
    ep = "hs_x_demo"
    out = _with_thumb(tmp_path, ep, name=f"{ep}.thumbnail.jpg", blob=b"\xff\xd8\xff" + b"\x00" * 64)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))
    fake = FakeYT()
    res = U.run(str(out), [ep], version="v2", http_fn=fake)
    assert res["videos"][ep]["thumbnail"]["state"] == "set"
    assert fake.thumb_posts[0][2]["content-type"] == "image/jpeg"


def test_a_channel_without_thumbnail_permission_is_a_warning_and_the_run_is_green(tmp_path, monkeypatch):
    """The owner's channel answers 403 on thumbnails.set: the private film is fine."""
    _env(monkeypatch)
    ep = "hs_x_demo"
    out = _with_thumb(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))
    fake = FakeYT(thumb_status=403)
    monkeypatch.setattr(U, "HTTP", fake)
    res = U.run(str(out), [ep], version="v2", http_fn=fake)
    assert res["videos"][ep]["id"] == "vidNEW" and res["videos"][ep]["state"] == "uploaded PRIVATE"
    assert res["thumbnail_errors"] == [] and len(res["thumbnail_warnings"]) == 1
    th = res["videos"][ep]["thumbnail"]
    assert th["warning"] is True and th["state"].startswith("skipped")
    assert th["error"].startswith("ERROR")
    assert U.main(["--dir", str(out), "--episodes", ep, "--version", "v2"]) == 0
    doc = json.loads((out / "upload_results.json").read_text(encoding="utf-8"))
    assert doc["thumbnail_errors"] == [] and doc["thumbnail_warnings"]


def test_a_real_thumbnail_error_still_fails_the_run(tmp_path, monkeypatch):
    _env(monkeypatch)
    ep = "hs_x_demo"
    out = _with_thumb(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))
    fake = FakeYT(thumb_status=500, thumb_body={"error": {"code": 500, "message": "Backend Error"}})
    monkeypatch.setattr(U, "HTTP", fake)
    res = U.run(str(out), [ep], version="v2", http_fn=fake)
    assert res["videos"][ep]["thumbnail"]["state"].startswith("ERROR 5")
    assert res["thumbnail_warnings"] == [] and res["thumbnail_errors"]
    assert U.main(["--dir", str(out), "--episodes", ep, "--version", "v2"]) == 1


def test_a_re_run_never_overwrites_the_still_of_a_video_already_on_the_channel(tmp_path, monkeypatch):
    """The owner may have chosen a better still; the API cannot say if the current one is custom."""
    _env(monkeypatch)
    ep = "hs_x_demo"
    out = _with_thumb(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))
    fake = FakeYT(titles=[(U.titled(META, "v2"), "vidOLD")])
    monkeypatch.setattr(U, "HTTP", fake)
    res = U.run(str(out), [ep], version="v2", http_fn=fake)
    assert ep in res["skipped"] and fake.thumb_posts == []
    th = res["videos"][ep]["thumbnail"]
    assert th["state"].startswith("not touched") and "thumbnail" not in th
    assert res["thumbnail_errors"] == [] and res["thumbnail_warnings"] == []


def test_no_still_means_no_thumbnails_call(tmp_path, monkeypatch):
    _env(monkeypatch)
    ep = "hs_x_demo"
    out = _out(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))
    fake = FakeYT()
    res = U.run(str(out), [ep], version="v2", http_fn=fake)
    assert "thumbnail" not in res["videos"][ep] and fake.thumb_posts == []


def test_a_still_over_two_megabytes_is_refused_before_the_call(tmp_path, monkeypatch):
    _env(monkeypatch)
    ep = "hs_x_demo"
    out = _with_thumb(tmp_path, ep, blob=PNG + b"\x00" * U.MAX_THUMB_BYTES)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))
    fake = FakeYT()
    res = U.run(str(out), [ep], version="v2", http_fn=fake)
    assert fake.thumb_posts == []
    assert res["videos"][ep]["thumbnail"]["state"].startswith("ERROR 0 too large")
    assert res["thumbnail_errors"] and res["thumbnail_warnings"] == []


def test_a_dry_run_says_which_still_would_be_set(tmp_path, monkeypatch):
    _env(monkeypatch)
    ep = "hs_x_demo"
    out = _with_thumb(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))
    fake = FakeYT()
    res = U.run(str(out), [ep], version="v2", dry_run=True, http_fn=fake)
    th = res["videos"][ep]["thumbnail"]
    assert th["state"].startswith("dry-run") and fake.thumb_posts == []


@pytest.mark.parametrize("state", [
    "ERROR 5 thumbnails.set failed: 403 {\"error\": {\"code\": 403, \"errors\": [{\"reason\": "
    "\"forbidden\", \"message\": \"The authenticated user doesn't have permissions to upload and "
    "set custom video thumbnails.\"}]}}",
    "ERROR 5 thumbnails.set failed: 403 {\"error\": {\"errors\": [{\"reason\": "
    "\"insufficientPermissions\"}]}}",
    "ERROR 5 thumbnails.set failed: 403 ACCESS_TOKEN_SCOPE_INSUFFICIENT",
    "ERROR 5 thumbnails.set failed: 403 forbidden",
])
def test_every_permission_403_wording_on_the_still_is_a_warning(state):
    assert U.thumbnail_permission_error(state) is True


@pytest.mark.parametrize("state", [
    "ERROR 5 thumbnails.set failed: 500 Backend Error",
    "ERROR 5 thumbnails.set failed: 400 Bad image (the file is not a JPEG or PNG)",
    "ERROR 5 thumbnails.set failed: 403 quota dailyLimitExceeded",
    "ERROR 0 too large for YouTube (2100000 bytes > 2000000); set it in Studio",
    "set",
])
def test_any_other_still_result_is_not_a_permission_warning(state):
    assert U.thumbnail_permission_error(state) is False


# ------------------------------------------------- scheduled release (publish_at) ---
# Empty is the old behaviour, byte for byte.  A value is long-form only, converted KST -> UTC,
# and refused when it is past or closer than 15 minutes, all before any network call.
LONGFORM_META = {"id": "libya_vs_philippines", "format": "longform",
                 "title": "Libya vs Philippines: How Oil Rewrote Two Countries",
                 "description": "d", "tags": ["t"], "categoryId": "27"}
NOW = dt.datetime(2026, 12, 4, 7, 40, tzinfo=dt.timezone.utc)      # 2026-12-04 16:40 KST


def _longform_out(tmp_path: Path, ep: str = "libya_vs_philippines") -> Path:
    """One long-form output dir: mp4 + a longform.qa/1.0 sidecar (engine/ci_run.py's shape)."""
    out = tmp_path / "ci_out"
    out.mkdir(exist_ok=True)
    (out / f"{ep}.mp4").write_bytes(b"\x00" * 64)
    (out / f"{ep}.qa.json").write_text(json.dumps({
        "schema": "longform.qa/1.0", "episode": ep, "mp4": str(out / f"{ep}.mp4"),
        "duration_s": 90.0, "checks": {"size_70_95_mb": True}, "failed": [],
    }), encoding="utf-8")
    return out


def test_empty_publish_at_is_unknown_and_sends_no_schedule():
    for raw in ("", "   ", None):
        assert U.publish_at_plan(raw, LONGFORM_META) == (None, None)
        body = U.video_body(LONGFORM_META, "", publish_at_utc=None)
        assert "publishAt" not in body["status"]
        assert body["status"]["privacyStatus"] == "private"


def test_publish_at_kst_is_converted_to_utc_z():
    utc, kst = U.publish_at_plan("2026-12-06 10:00", LONGFORM_META, now=NOW)
    assert utc == "2026-12-06T01:00:00Z" and kst == "2026-12-06 10:00 KST"
    utc, kst = U.publish_at_plan("2026-12-06T10:00", LONGFORM_META, now=NOW)
    assert utc == "2026-12-06T01:00:00Z" and kst == "2026-12-06 10:00 KST"


@pytest.mark.parametrize("raw", ["2026-12-06T10:00:00+09:00", "2026-12-06T01:00:00Z",
                                 "2026-12-06T01:00:00+00:00"])
def test_publish_at_accepts_an_iso_string_with_an_offset(raw):
    utc, kst = U.publish_at_plan(raw, LONGFORM_META, now=NOW)
    assert utc == "2026-12-06T01:00:00Z" and kst == "2026-12-06 10:00 KST"


def test_a_past_publish_at_is_refused():
    with pytest.raises(ValueError) as e:
        U.publish_at_plan("2026-12-03 10:00", LONGFORM_META, now=NOW)
    assert "nothing uploaded" in str(e.value) and "not >=15 min" in str(e.value)


def test_a_schedule_less_than_fifteen_minutes_ahead_is_refused():
    with pytest.raises(ValueError):
        U.publish_at_plan("2026-12-04 16:54", LONGFORM_META, now=NOW)      # 14 min (KST)
    # exactly 15 minutes is the boundary that is allowed
    utc, _ = U.publish_at_plan("2026-12-04 16:55", LONGFORM_META, now=NOW)
    assert utc == "2026-12-04T07:55:00Z"


def test_a_non_iso_publish_at_is_refused():
    with pytest.raises(ValueError) as e:
        U.publish_at_plan("tomorrow 10am", LONGFORM_META, now=NOW)
    assert "not ISO" in str(e.value)


def test_a_shorts_run_is_never_scheduled():
    """The 9:16 pipeline's hard rule: publishAt is not sent for a short, whatever the argument."""
    with pytest.raises(ValueError) as e:
        U.publish_at_plan("2026-12-06 10:00", META, now=NOW)               # META has no format
    assert "long-form only" in str(e.value)
    with pytest.raises(ValueError):
        U.publish_at_plan("2026-12-06 10:00", META, now=NOW, run_format="nfmt")
    # an explicit long-form run_format is enough even when the meta does not say it
    assert U.publish_at_plan("2026-12-06 10:00", dict(META), now=NOW, run_format="longform")[0] \
        == "2026-12-06T01:00:00Z"


def test_a_long_form_upload_carries_the_schedule_and_stays_private(tmp_path, monkeypatch):
    _env(monkeypatch)
    ep = "libya_vs_philippines"
    out = _longform_out(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(LONGFORM_META))
    fake = FakeYT()
    res = U.run(str(out), [ep], version="v2", http_fn=fake, publish_at="2030-06-01 10:00")
    assert res["error"] is None
    assert res["publish_at"] == {"utc": "2030-06-01T01:00:00Z", "kst": "2030-06-01 10:00 KST"}
    status = fake.upload_body["status"]
    assert status["privacyStatus"] == "private"
    assert status["publishAt"] == "2030-06-01T01:00:00Z"
    assert res["videos"][ep]["state"] == "uploaded PRIVATE, scheduled 2030-06-01 10:00 KST"
    assert not any(c[0] == "PUT" and "upload.example" not in c[1] for c in fake.calls)


def test_a_bad_schedule_uploads_nothing_and_touches_no_network(tmp_path, monkeypatch):
    _env(monkeypatch)
    ep = "libya_vs_philippines"
    out = _longform_out(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(LONGFORM_META))

    def never(*a, **k):
        raise AssertionError("a refused publish_at must not make any HTTP call")

    res = U.run(str(out), [ep], http_fn=never, publish_at="2020-01-01 10:00")
    assert res["error"] and "nothing uploaded" in res["error"]
    assert res["videos"] == {}


def test_a_shorts_upload_with_publish_at_uploads_nothing(tmp_path, monkeypatch):
    _env(monkeypatch)
    ep = "hs_x_demo"
    out = _out(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(META))
    fake = FakeYT()
    res = U.run(str(out), [ep], http_fn=fake, publish_at="2030-06-01 10:00")
    assert res["error"] and "long-form only" in res["error"]
    assert fake.calls == [] and res["videos"] == {}


def test_a_dry_run_names_the_scheduled_time_it_would_set(tmp_path, monkeypatch):
    _env(monkeypatch)
    ep = "libya_vs_philippines"
    out = _longform_out(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(LONGFORM_META))

    def never(*a, **k):
        raise AssertionError("dry-run must not touch the network")

    res = U.run(str(out), [ep], dry_run=True, http_fn=never, publish_at="2030-06-01 10:00")
    assert "scheduled 2030-06-01 10:00 KST" in res["videos"][ep]["state"]
    assert res["dry_run"] is True and res["publish_at"]["utc"] == "2030-06-01T01:00:00Z"


def test_a_video_already_on_the_channel_keeps_its_schedule(tmp_path, monkeypatch):
    """No videos.update: the schedule of a film that is already there is not edited."""
    _env(monkeypatch)
    ep = "libya_vs_philippines"
    out = _longform_out(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(LONGFORM_META))
    fake = FakeYT(titles=[(U.titled(LONGFORM_META, "v2"), "vidOLD")])
    res = U.run(str(out), [ep], version="v2", http_fn=fake, publish_at="2030-06-01 10:00")
    assert ep in res["skipped"] and fake.upload_body is None
    assert "NOT changed" in res["videos"][ep]["state"]
    assert res["publish_at"]["kst"] == "2030-06-01 10:00 KST"


def test_the_cli_takes_publish_at_from_the_flag_or_the_environment(tmp_path, monkeypatch, capsys):
    _env(monkeypatch)
    ep = "libya_vs_philippines"
    out = _longform_out(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(LONGFORM_META))
    monkeypatch.setattr(U, "HTTP", FakeYT())
    assert U.main(["--dir", str(out), "--episodes", ep, "--publish-at", "2030-06-01 10:00"]) == 0
    doc = json.loads((out / "upload_results.json").read_text(encoding="utf-8"))
    assert doc["publish_at"] == {"utc": "2030-06-01T01:00:00Z", "kst": "2030-06-01 10:00 KST"}

    monkeypatch.setenv("PUBLISH_AT", "2031-01-02 10:00")
    monkeypatch.setattr(U, "HTTP", FakeYT())
    assert U.main(["--dir", str(out), "--episodes", ep]) == 0
    doc = json.loads((out / "upload_results.json").read_text(encoding="utf-8"))
    assert doc["publish_at"]["utc"] == "2031-01-02T01:00:00Z"


def test_the_cli_exits_non_zero_and_writes_the_refusal(tmp_path, monkeypatch):
    _env(monkeypatch)
    ep = "libya_vs_philippines"
    out = _longform_out(tmp_path, ep)
    monkeypatch.setattr(U, "load_meta", lambda e: dict(LONGFORM_META))
    monkeypatch.setattr(U, "HTTP", FakeYT())
    assert U.main(["--dir", str(out), "--episodes", ep, "--publish-at", "2030-13-45 99:99"]) == 1
    doc = json.loads((out / "upload_results.json").read_text(encoding="utf-8"))
    assert "nothing uploaded" in doc["error"] and doc["publish_at"] is None
