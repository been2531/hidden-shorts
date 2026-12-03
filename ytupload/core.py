"""Shared YouTube Data API upload helpers (stdlib only, no channel secrets).

Callers pass token/client-secret paths (or YTUPLOAD_TOKEN / YTUPLOAD_CLIENT_SECRET).
Every write goes through a channel-id guard: authenticate() must see exactly one
channel and it must equal the expected id. Nothing here hardcodes a channel or
calls thumbnails.set unless the caller invokes set_thumbnail() itself.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

API = "https://www.googleapis.com/youtube/v3"
UPLOAD_API = "https://www.googleapis.com/upload/youtube/v3"
KST = dt.timezone(dt.timedelta(hours=9))
CHUNK = 8 * 1024 * 1024
SCOPE_FORCE_SSL = "https://www.googleapis.com/auth/youtube.force-ssl"
VALID_CATEGORIES = {"1", "2", "10", "15", "17", "19", "20", "22", "23", "24", "25", "26", "27", "28", "29"}
TOKEN_ENV = "YTUPLOAD_TOKEN"
CLIENT_ENV = "YTUPLOAD_CLIENT_SECRET"
# Optional box notifier script. Unset here on purpose: the box path is a caller's environment
# variable, not a module default, so a clean checkout (and CI) has no dangling home directory.
NOTIFY_TELEGRAM_ENV = "YTUPLOAD_NOTIFY_TELEGRAM"


class Fail(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


class QuotaExceeded(Fail):
    def __init__(self, msg="YouTube API quota exceeded"):
        super().__init__(5, msg)


def _quota_reason(payload):
    if not isinstance(payload, dict):
        return None
    err = payload.get("error") if isinstance(payload.get("error"), dict) else payload
    bits = []
    if isinstance(err, dict):
        for e in err.get("errors") or []:
            if isinstance(e, dict):
                bits.append(str(e.get("reason") or ""))
                bits.append(str(e.get("message") or ""))
        bits.append(str(err.get("status") or ""))
        bits.append(str(err.get("message") or ""))
    text = " ".join(bits).lower()
    keys = ("quotaexceeded", "dailyLimitexceeded", "dailylimitexceeded",
            "ratelimitexceeded", "usageratelimitexceeded")
    return text if any(k in text for k in keys) else None


def is_quota_error(status, payload):
    return status == 429 or bool(_quota_reason(payload))


def http(method, url, params=None, body=None, headers=None, raw=None, timeout=60):
    """stdlib HTTP helper. Returns (status, headers, json_or_empty). Never prints secrets."""
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    h = dict(headers or {})
    if body is not None and raw is None:
        h.setdefault("content-type", "application/json; charset=UTF-8")
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            txt = resp.read()
            return resp.status, dict(resp.headers), (json.loads(txt) if txt else {})
    except urllib.error.HTTPError as e:
        txt = e.read()
        try:
            j = json.loads(txt)
        except Exception:
            j = {"raw": txt[:300].decode("utf-8", "replace")}
        return e.code, dict(e.headers), j


def _explicit(value):
    """True if the caller or env provided a non-empty path. Empty/whitespace does not count."""
    return bool(value and str(value).strip())


def resolve_credential_paths(token_path=None, client_secret_path=None):
    """No baked-in token or client-secret path. Env is used only when that variable is set and non-empty."""
    token_path = token_path if _explicit(token_path) else os.environ.get(TOKEN_ENV)
    client_secret_path = client_secret_path if _explicit(client_secret_path) else os.environ.get(CLIENT_ENV)
    if not _explicit(token_path):
        raise Fail(3, f"token path required (argument or {TOKEN_ENV})")
    if not _explicit(client_secret_path):
        raise Fail(3, f"OAuth client-secret path required (argument or {CLIENT_ENV})")
    return token_path, client_secret_path


def require_expected_channel_id(expected_channel_id):
    if not _explicit(expected_channel_id):
        raise Fail(4, "expected_channel_id is required before any YouTube write")
    return str(expected_channel_id).strip()


def notify_script():
    """An optional external notifier, from env or the current user's home; None when absent."""
    explicit = os.environ.get(NOTIFY_TELEGRAM_ENV)
    if _explicit(explicit):
        return Path(explicit)
    candidate = Path.home() / "routinizer" / "notify_telegram.py"
    return candidate if candidate.is_file() else None


def _telegram_direct(title, result, bot_name, task) -> bool:
    """Send the alert with the bot token in env. True when it was sent (or attempted)."""
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not (token and chat):
        return False
    text = f"❌ {title}\nbot: {bot_name}\ntask: {task}\n{result}"
    try:
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{token}/sendMessage",
            urllib.parse.urlencode({"chat_id": chat, "text": text,
                                    "disable_web_page_preview": "true"}).encode())
        with urllib.request.urlopen(req, timeout=30) as r:
            return 200 <= r.status < 300
    except Exception:                      # noqa: BLE001 - alerting never blocks the abort
        return True                        # attempted; the caller still aborts with code 4


def notify_channel_mismatch(expected, actual, *, bot_name="ytupload", task=""):
    """Best-effort Telegram ❌ alert. Never prints secrets. Failures are swallowed; caller still aborts.

    Order: the bot token in env (CI), then an optional notifier script (a box), then a warning.
    A CI run with neither still aborts cleanly instead of failing on a missing box path.
    """
    title, result = "채널 불일치로 업로드 중단", f"token channel {actual} != expected {expected}"
    if _telegram_direct(title, result, bot_name, task):
        return
    script = notify_script()
    if script is not None:
        cmd = ["python3", str(script), "--status", "❌", "--title", title,
               "--bot", bot_name or "ytupload", "--task", task or "", "--result", result,
               "--immediate"]
        try:
            subprocess.run(cmd, check=False, timeout=30, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
        except Exception:                  # noqa: BLE001
            pass
    print(f"WARN channel mismatch alert not sent (no TELEGRAM_BOT_TOKEN and no {NOTIFY_TELEGRAM_ENV} "
          f"notifier); aborting anyway", file=sys.stderr)


def refresh_access_token(token_path=None, client_secret_path=None, *, reauth_hint=None, http_fn=None):
    """Refresh an installed/web OAuth token. Returns (access_token, scopes, info)."""
    token_path, client_secret_path = resolve_credential_paths(token_path, client_secret_path)
    do = http_fn or http
    if not os.path.exists(token_path):
        raise Fail(3, f"token missing: {token_path}")
    if not os.path.exists(client_secret_path):
        raise Fail(3, f"OAuth client missing: {client_secret_path}")
    t = json.load(open(token_path))
    j = json.load(open(client_secret_path))
    c = j.get("installed") or j.get("web") or j
    if "refresh_token" not in t:
        raise Fail(3, "token file has no refresh_token")
    form = urllib.parse.urlencode({
        "client_id": c["client_id"], "client_secret": c["client_secret"],
        "refresh_token": t["refresh_token"], "grant_type": "refresh_token",
    }).encode()
    st, _, r = do("POST", "https://oauth2.googleapis.com/token", raw=form,
                  headers={"content-type": "application/x-www-form-urlencoded"})
    if st != 200 or "access_token" not in r:
        hint = f" ({reauth_hint})" if reauth_hint else ""
        raise Fail(3, f"token refresh failed: {r.get('error')} {r.get('error_description', '')}{hint}")
    if is_quota_error(st, r):
        raise QuotaExceeded(f"token refresh quota/rate limit: {str(r)[:200]}")
    scopes = (r.get("scope") or t.get("scope") or "").split()
    info = {
        "saved_at": t.get("savedAt"),
        "refresh_token_expires_in_days_at_save": (
            int(t["refresh_token_expires_in"]) // 86400 if t.get("refresh_token_expires_in") else None
        ),
    }
    return r["access_token"], scopes, info


def list_my_channels(access_token, *, http_fn=None):
    """Read-only channels.list(mine). Returns [(id, title), ...]."""
    do = http_fn or http
    st, _, r = do("GET", f"{API}/channels", {"part": "snippet", "mine": "true"},
                  headers={"authorization": "Bearer " + access_token})
    if st != 200:
        if is_quota_error(st, r):
            raise QuotaExceeded(f"channels.list quota/rate limit: {st} {str(r)[:200]}")
        raise Fail(5, f"channels.list failed: {st} {str(r)[:200]}")
    return [(i["id"], i.get("snippet", {}).get("title", "")) for i in r.get("items", [])]


def check_channel(access_token, expected_channel_id, *, http_fn=None, bot_name="ytupload", task=""):
    """Abort (exit 4) unless the token belongs to exactly one channel == expected_channel_id.

    On mismatch, send a Telegram ❌ alert (best-effort) and raise before any write.
    """
    expected = require_expected_channel_id(expected_channel_id)
    ids = list_my_channels(access_token, http_fn=http_fn)
    if not ids or ids[0][0] != expected or len(ids) != 1:
        actual = ",".join(i[0] for i in ids) if ids else "none"
        notify_channel_mismatch(expected, actual, bot_name=bot_name, task=task)
        raise Fail(4, f"CHANNEL CHECK FAIL: expected {expected}, token has {ids} - aborting, nothing uploaded")
    return ids[0]


def parse_publish_at(kst_str, errors, *, now=None, min_lead_minutes=30):
    """'2026-11-05T22:00' (KST, no offset) or any ISO with offset -> UTC 'YYYY-MM-DDTHH:MM:SSZ'.

    An empty value is (None, None): the caller sends no publishAt at all.  A naive time is read
    as KST.  `now` (an aware datetime) and `min_lead_minutes` let a caller pin the clock in a
    test and choose its own lead; the defaults are the real clock and the 30 minutes every
    existing caller already had.
    """
    if not kst_str:
        return None, None
    try:
        t = dt.datetime.fromisoformat(str(kst_str).strip().replace("Z", "+00:00"))
    except ValueError:
        errors.append(f"publish_at not ISO: {kst_str!r}")
        return None, None
    if t.tzinfo is None:
        t = t.replace(tzinfo=KST)
    utc = t.astimezone(dt.timezone.utc)
    ref = now.astimezone(dt.timezone.utc) if now else dt.datetime.now(dt.timezone.utc)
    if utc < ref + dt.timedelta(minutes=min_lead_minutes):
        errors.append(f"publish_at {t.astimezone(KST):%Y-%m-%d %H:%M} KST is not "
                      f">={min_lead_minutes} min in the future")
    return utc.strftime("%Y-%m-%dT%H:%M:%SZ"), t.astimezone(KST).strftime("%Y-%m-%d %H:%M KST")


def build_video_body(meta, publish_at_utc=None, *, default_category_id=None,
                     default_language="en", privacy_status="private",
                     include_publish_at=True, apply_made_for_kids_alias=False):
    """videos.insert request body (snippet + status [+ localizations]).

    Hidden-compatible defaults: categoryId from meta (KeyError if missing and no
    default_category_id), selfDeclaredMadeForKids=False, containsSyntheticMedia=True,
    publishAt only when publish_at_utc is given and include_publish_at is True.
    Does not set thumbnails or playlists (those are separate post-steps).
    """
    if default_category_id is not None and meta.get("categoryId") is None:
        category = str(default_category_id)
    else:
        category = str(meta["categoryId"])
    status = {
        "privacyStatus": privacy_status,
        "selfDeclaredMadeForKids": False,
        "containsSyntheticMedia": True,
        "embeddable": True,
        "publicStatsViewable": True,
        "license": "youtube",
    }
    if apply_made_for_kids_alias:
        if "selfDeclaredMadeForKids" in meta:
            status["selfDeclaredMadeForKids"] = bool(meta["selfDeclaredMadeForKids"])
        elif "madeForKids" in meta:
            status["selfDeclaredMadeForKids"] = bool(meta["madeForKids"])
        elif "made_for_kids" in meta:
            status["selfDeclaredMadeForKids"] = bool(meta["made_for_kids"])
    status["containsSyntheticMedia"] = True
    if include_publish_at and publish_at_utc:
        status["publishAt"] = publish_at_utc
    snippet = {
        "title": meta["title"],
        "description": meta.get("description", ""),
        "tags": meta.get("tags", []),
        "categoryId": category,
        "defaultLanguage": meta.get("defaultLanguage", default_language),
        "defaultAudioLanguage": meta.get("defaultAudioLanguage", default_language),
    }
    body = {"snippet": snippet, "status": status}
    if meta.get("localizations"):
        body["localizations"] = meta["localizations"]
    return body


def _auth_header(access_token):
    return {"authorization": "Bearer " + access_token}


def resumable_insert(access_token, path, body, *, expected_channel_id, http_fn=None, chunk_size=CHUNK, log=None, bot_name="ytupload", task=""):
    """Resumable videos.insert in 8 MiB chunks, resume on 308 / retry 5xx."""
    check_channel(access_token, expected_channel_id, http_fn=http_fn, bot_name=bot_name, task=task or path)
    do = http_fn or http
    size = os.path.getsize(path)
    parts = "snippet,status" + (",localizations" if "localizations" in body else "")
    st, h, r = do(
        "POST", f"{UPLOAD_API}/videos",
        {"uploadType": "resumable", "part": parts}, body=body,
        headers={**_auth_header(access_token),
                 "x-upload-content-length": str(size),
                 "x-upload-content-type": "video/mp4"},
    )
    if is_quota_error(st, r):
        raise QuotaExceeded(f"upload init quota/rate limit: {st} {str(r)[:200]}")
    loc = {k.lower(): v for k, v in h.items()}.get("location")
    if st != 200 or not loc:
        raise Fail(5, f"upload init failed: {st} {str(r)[:300]}")
    offset, attempt = 0, 0
    with open(path, "rb") as f:
        while True:
            f.seek(offset)
            chunk = f.read(chunk_size)
            st, h, r = do("PUT", loc, raw=chunk, timeout=600, headers={
                **_auth_header(access_token),
                "content-length": str(len(chunk)),
                "content-range": f"bytes {offset}-{offset + len(chunk) - 1}/{size}",
            })
            if st in (200, 201):
                return r
            if st == 308:
                rng = {k.lower(): v for k, v in h.items()}.get("range")
                offset = int(rng.split("-")[1]) + 1 if rng else 0
                attempt = 0
                if log:
                    log(f"  uploaded {100 * offset // size}%")
                continue
            if is_quota_error(st, r):
                raise QuotaExceeded(f"upload quota/rate limit: {st} {str(r)[:200]}")
            if st >= 500 and attempt < 5:
                attempt += 1
                time.sleep(2 ** attempt)
                st2, h2, _ = do("PUT", loc, raw=b"", headers={
                    **_auth_header(access_token),
                    "content-range": f"bytes */{size}",
                })
                rng = {k.lower(): v for k, v in h2.items()}.get("range")
                offset = int(rng.split("-")[1]) + 1 if (st2 == 308 and rng) else 0
                continue
            raise Fail(5, f"upload failed: {st} {str(r)[:300]}")


def upload_captions(access_token, video_id, srt_path, lang, *, expected_channel_id, name=None, http_fn=None, bot_name="ytupload", task=""):
    """captions.insert multipart. Returns caption id or 'ERROR ...' string (Hidden-compatible)."""
    check_channel(access_token, expected_channel_id, http_fn=http_fn, bot_name=bot_name, task=task or srt_path)
    do = http_fn or http
    bd = uuid.uuid4().hex
    label = name or ("English" if lang == "en" else lang)
    meta = json.dumps({"snippet": {"videoId": video_id, "language": lang, "name": label, "isDraft": False}}).encode()
    payload = (
        f"--{bd}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode() + meta
        + f"\r\n--{bd}\r\nContent-Type: application/x-subrip\r\n\r\n".encode()
        + open(srt_path, "rb").read()
        + f"\r\n--{bd}--\r\n".encode()
    )
    st, _, r = do(
        "POST", f"{UPLOAD_API}/captions", {"uploadType": "multipart", "part": "snippet"},
        raw=payload,
        headers={**_auth_header(access_token), "content-type": f"multipart/related; boundary={bd}"},
    )
    if is_quota_error(st, r):
        return f"ERROR {st} quota {str(r)[:200]}"
    return r.get("id") if st == 200 else f"ERROR {st} {str(r)[:200]}"


def add_to_playlist(access_token, video_id, playlist_id, position=None, *, expected_channel_id, http_fn=None, bot_name="ytupload", task=""):
    """playlistItems.insert. Returns item id or raises Fail(5)."""
    check_channel(access_token, expected_channel_id, http_fn=http_fn, bot_name=bot_name, task=task or video_id)
    do = http_fn or http
    snippet = {"playlistId": playlist_id, "resourceId": {"kind": "youtube#video", "videoId": video_id}}
    if position is not None:
        snippet["position"] = int(position)
    st, _, r = do("POST", f"{API}/playlistItems", {"part": "snippet"},
                  body={"snippet": snippet}, headers=_auth_header(access_token))
    if is_quota_error(st, r):
        raise QuotaExceeded(f"playlistItems.insert quota/rate limit: {st} {str(r)[:200]}")
    if st not in (200, 201) or not r.get("id"):
        raise Fail(5, f"playlistItems.insert failed: {st} {str(r)[:200]}")
    return r["id"]


def update_video_status(access_token, video_id, status, *, expected_channel_id, http_fn=None, bot_name="ytupload", task=""):
    """videos.update(part=status). Used to re-apply containsSyntheticMedia after insert."""
    check_channel(access_token, expected_channel_id, http_fn=http_fn, bot_name=bot_name, task=task or video_id)
    do = http_fn or http
    st, _, r = do("PUT", f"{API}/videos", {"part": "status"},
                  body={"id": video_id, "status": status}, headers=_auth_header(access_token))
    if is_quota_error(st, r):
        raise QuotaExceeded(f"videos.update quota/rate limit: {st} {str(r)[:200]}")
    if st != 200:
        raise Fail(5, f"videos.update failed: {st} {str(r)[:200]}")
    return r


PIN_NOT_IN_API = ("pinning a comment is not available in the YouTube Data API v3 (commentThreads/comments have "
                  "no pin field or method): pin it by hand in YouTube Studio > Comments")


def post_comment(access_token, video_id, text, *, expected_channel_id, http_fn=None, bot_name="ytupload", task=""):
    """commentThreads.insert as the channel owner (needs youtube.force-ssl), then
    read it back (commentThreads.list id=...) to verify.  Returns
    {"thread_id", "comment_id", "verified": bool, "text", "pinned": False, "pin": PIN_NOT_IN_API}.
    Pinning is NOT in the API: callers must record a 'pin in Studio' todo."""
    cid = check_channel(access_token, expected_channel_id, http_fn=http_fn, bot_name=bot_name, task=task or video_id)[0]
    do = http_fn or http
    body = {"snippet": {"channelId": cid, "videoId": video_id,
                        "topLevelComment": {"snippet": {"textOriginal": text}}}}
    st, _, r = do("POST", f"{API}/commentThreads", {"part": "snippet"}, body=body, headers=_auth_header(access_token))
    if is_quota_error(st, r):
        raise QuotaExceeded(f"commentThreads.insert quota/rate limit: {st} {str(r)[:200]}")
    if st not in (200, 201):
        raise Fail(5, f"commentThreads.insert failed: {st} {str(r)[:200]}")
    tid = r.get("id")
    top = ((r.get("snippet") or {}).get("topLevelComment") or {})
    st2, _, r2 = do("GET", f"{API}/commentThreads", {"part": "snippet", "id": tid}, headers=_auth_header(access_token))
    item = (r2.get("items") or [{}])[0] if st2 == 200 else {}
    sn = ((item.get("snippet") or {}).get("topLevelComment") or {}).get("snippet") or {}
    ok = bool(item) and sn.get("videoId", video_id) == video_id and (sn.get("authorChannelId") or {}).get("value", cid) == cid
    return {"thread_id": tid, "comment_id": top.get("id"), "verified": ok,
            "text": sn.get("textOriginal", text), "pinned": False, "pin": PIN_NOT_IN_API}


def get_video(access_token, video_id, parts="status,snippet", *, http_fn=None):
    """Read-only videos.list. Returns the first item or {}."""
    do = http_fn or http
    st, _, r = do("GET", f"{API}/videos", {"part": parts, "id": video_id},
                  headers=_auth_header(access_token))
    if st != 200:
        if is_quota_error(st, r):
            raise QuotaExceeded(f"videos.list quota/rate limit: {st} {str(r)[:200]}")
        raise Fail(5, f"videos.list failed: {st} {str(r)[:200]}")
    return (r.get("items") or [{}])[0]


def set_thumbnail(access_token, video_id, image_path, *, expected_channel_id, http_fn=None, bot_name="ytupload", task=""):
    """thumbnails.set. Opt-in only — callers must not invoke this without owner approval.

    The short-form uploaders do not auto-set thumbnails. One path does, by the owner's
    decision (2026-12): tools/ci_yt_private_upload.py attaches the 1280x720 frame
    engine/ci_run.py took of the opening cut, on the private video it just uploaded, and only
    there - a re-run never overwrites the still of a video that already exists.
    """
    check_channel(access_token, expected_channel_id, http_fn=http_fn, bot_name=bot_name, task=task or image_path)
    do = http_fn or http
    data = open(image_path, "rb").read()
    ctype = "image/png" if image_path.lower().endswith(".png") else "image/jpeg"
    st, _, r = do(
        "POST", f"{UPLOAD_API}/thumbnails/set",
        {"videoId": video_id, "uploadType": "media"}, raw=data,
        headers={**_auth_header(access_token), "content-type": ctype}, timeout=120,
    )
    if is_quota_error(st, r):
        raise QuotaExceeded(f"thumbnails.set quota/rate limit: {st} {str(r)[:200]}")
    if st not in (200, 201):
        raise Fail(5, f"thumbnails.set failed: {st} {str(r)[:200]}")
    return r


class Client:
    """Mockable facade: authenticate (channel guard) before any write."""

    def __init__(self, token_path=None, client_secret_path=None, expected_channel_id=None, *,
                 http_fn=None, bot_name="ytupload", task=""):
        self.expected_channel_id = require_expected_channel_id(expected_channel_id)
        self.token_path, self.client_secret_path = resolve_credential_paths(token_path, client_secret_path)
        self.http_fn = http_fn or http
        self.bot_name = bot_name or "ytupload"
        self.task = task or ""
        self.access_token = None
        self.scopes = []
        self.token_info = {}
        self.channel_id = None
        self.channel_title = None
        self._guarded = False

    def _guard_kw(self, task=""):
        return dict(expected_channel_id=self.expected_channel_id, http_fn=self.http_fn,
                    bot_name=self.bot_name, task=task or self.task)

    def authenticate(self):
        self.access_token, self.scopes, self.token_info = refresh_access_token(
            self.token_path, self.client_secret_path, http_fn=self.http_fn)
        self.channel_id, self.channel_title = check_channel(
            self.access_token, self.expected_channel_id, http_fn=self.http_fn,
            bot_name=self.bot_name, task=self.task)
        self._guarded = True
        return self.channel_id, self.channel_title

    def _require_guard(self):
        if not self._guarded or not self.access_token:
            raise Fail(4, "channel guard not passed; call authenticate() before any write")

    def upload_video(self, path, body):
        self._require_guard()
        return resumable_insert(self.access_token, path, body, **self._guard_kw(path))

    def upload_captions(self, video_id, srt_path, lang, name=None):
        self._require_guard()
        return upload_captions(self.access_token, video_id, srt_path, lang, name=name, **self._guard_kw(srt_path))

    def add_to_playlist(self, video_id, playlist_id, position=None):
        self._require_guard()
        return add_to_playlist(self.access_token, video_id, playlist_id, position=position, **self._guard_kw(video_id))

    def update_status(self, video_id, status):
        self._require_guard()
        return update_video_status(self.access_token, video_id, status, **self._guard_kw(video_id))

    def get_video(self, video_id, parts="status,snippet"):
        # read-only: still require the same token, but not a "write"
        if not self.access_token:
            raise Fail(3, "not authenticated")
        return get_video(self.access_token, video_id, parts, http_fn=self.http_fn)

    def set_thumbnail(self, video_id, image_path):
        """Opt-in. Never called by upload_video()."""
        self._require_guard()
        return set_thumbnail(self.access_token, video_id, image_path, **self._guard_kw(image_path))
