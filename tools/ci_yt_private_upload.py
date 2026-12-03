#!/usr/bin/env python3
"""Private-only YouTube upload for the nfmt shorts CI (stdlib; reuses ytupload/).

    python3 tools/ci_yt_private_upload.py --dir ci_out --episodes "hs_f5_quiz" --version v2
    python3 tools/ci_yt_private_upload.py --dir ci_out --dry-run      # plan only, no network
    python3 tools/ci_yt_private_upload.py --dir ci_out --publish-at "2026-12-06 10:00"   # long-form only

Credentials come from env only: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN,
EXPECTED_CHANNEL_ID. Nothing is read from disk and no credential is printed.

Captions: engine/ci_run.py writes `ci_out/<id>.en.srt` (the narration clock the film was cut
to), and this tool attaches every `ci_out/<id>.<lang>.srt` to the video it just uploaded -
or to the video it found by title when the re-run skipped the upload. captions.insert needs
the `youtube.force-ssl` scope on the refresh token. When that scope is the only thing
missing YouTube answers 403 (insufficientPermissions / insufficient authentication scopes):
the track is then recorded as a warning in upload_results.json (`caption_warnings`) and the
run stays green, because the film itself is already uploaded and private. A caption error
that is anything else is still a real error and still fails the run.

Thumbnail: engine/ci_run.py also writes `ci_out/<id>.thumbnail.png` (a 1280x720 frame of the
opening cut with the spec's hook). On the upload it just made, this tool attaches it with
`thumbnails.set`. A channel that is not allowed custom thumbnails answers 403 ("doesn't have
permissions to upload and set custom video thumbnails", or the missing scope): that is a
warning in `thumbnail_warnings` and the run stays green - the private film is fine, the owner
sets the still in Studio. Any other thumbnail error still fails the run. A re-run that skips
the upload never touches the thumbnail of the video that is already there (the owner may have
chosen a better one).

Hard rules (the six shorts already scheduled 12/03-12/15 are untouchable):
  * hs_f1..hs_f6 (any id that starts with them) are refused here, before any network call.
  * status.privacyStatus is always "private".  status.publishAt is sent only when the run is
    long-form AND --publish-at/PUBLISH_AT names a time at least 15 minutes ahead (see
    `publish_at_plan`); with no value the request is byte for byte the private one it always
    was.  A 9:16 shorts run is never scheduled, whatever the argument says.
  * videos.update is never called: an existing video is never edited or replaced (a caption
    track is attached with captions.insert and the still with thumbnails.set; neither edits
    the video's snippet or status).
  * a title that already exists on the channel's uploads playlist (version tag included) is
    skipped, so a re-run cannot upload the same short twice.
Writes OUT_DIR/upload_results.json for tools/ci_notify.py. Exit 0 when nothing went wrong
(a caption track or the still skipped for a missing scope/permission is a warning, not a
failure), 1 when the upload, a caption track or the still reported a real error (the notify
step runs with `if: always()` either way).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.parse
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import ci_common as C  # noqa: E402
from ytupload import core as yt  # noqa: E402

Y = "https://www.googleapis.com/youtube/v3"
PROTECTED_IDS = frozenset({"hs_f1", "hs_f2", "hs_f3", "hs_f4", "hs_f5", "hs_f6"})
MAX_UPLOAD_PAGES = 10
# A scheduled release closer than this to "now" is a typo (or a stale dispatch), not an intent:
# it would flip the film public while the owner is still reading the Telegram message.
MIN_PUBLISH_LEAD_MINUTES = 15
# `<id>.<lang>.srt`; a language is `en`, `ko`, `pt-BR` - never `final`, `v2` or `forced`
LANG_RE = re.compile(r"^[a-z]{2,3}(-[A-Za-z]{2})?$")
CAPTION_LANG_DEFAULT = "en"
# The refresh token can lack `youtube.force-ssl`; captions.insert then answers 403 with one
# of these reasons. The film is uploaded and private either way, so this is a warning for the
# owner (add the track in Studio), never a failed run. Any other caption error still fails.
SCOPE_ERROR_RE = re.compile(
    r"insufficientPermissions|insufficient authentication scopes|ACCESS_TOKEN_SCOPE_INSUFFICIENT",
    re.IGNORECASE,
)
HTTP = yt.http          # tests replace this


def caption_scope_error(state) -> bool:
    """True when a caption result failed only because the token is missing a scope (403)."""
    s = str(state or "")
    return s.startswith("ERROR") and bool(SCOPE_ERROR_RE.search(s))


def caption_scope_reason(state) -> str:
    """'ERROR 403 {…insufficientPermissions…}' -> '403 insufficientPermissions' (short, logable)."""
    s = str(state or "")
    low = s.lower()
    if "insufficient authentication scopes" in low:
        why = "insufficient authentication scopes"
    elif "access_token_scope_insufficient" in low:
        why = "ACCESS_TOKEN_SCOPE_INSUFFICIENT"
    else:
        why = "insufficientPermissions"
    m = re.match(r"ERROR\s+(\d{3})", s)
    return f"{m.group(1) if m else '403'} {why}"


def base_id(ep: str) -> str:
    """'hs_f1_paper_diagram' -> 'hs_f1' (the protected id); anything else unchanged."""
    parts = str(ep).split("_")
    return "_".join(parts[:2]) if len(parts) > 1 and parts[0].startswith("hs") else str(ep)


def is_protected(ep: str) -> bool:
    return str(ep) in PROTECTED_IDS or base_id(ep) in PROTECTED_IDS


def longform_conflict(ep: str, meta: dict) -> bool:
    """A long-form episode is never allowed to take an hs_f* id.

    The six scheduled shorts own that namespace; a 16:9 film wearing one of those
    names would land beside them and make the channel's review list ambiguous.
    """
    return str(meta.get("format") or "") == "longform" and str(ep).startswith("hs_f")


def credits_for(out: str, ep: str) -> list[str]:
    """The plate credits the long-form run recorded (imagery + licensed photo)."""
    doc = C.load(os.path.join(out, f"{ep}{C.SIDECAR_SUFFIX}")) or {}
    return [str(c) for c in (doc.get("credits") or []) if c]


def with_credits(meta: dict, credits: list[str]) -> str:
    """The description with every credit the film owes, once, at the end."""
    desc = str(meta.get("description") or "")
    need = [c for c in credits if c and c not in desc]
    return (desc.rstrip() + "\n" + "\n".join(need)).strip() if need else desc


def load_meta(ep: str) -> dict:
    """publish/<ep>.json for the episode; KeyError with a clear message when there is none."""
    pub = REPO / "publish"
    for p in sorted(pub.glob("*.json")):
        try:
            m = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(m, dict) and ep in (p.stem, m.get("id")):
            return m
    raise KeyError(f"no publish/*.json for episode {ep!r}")


def publish_at_plan(raw: str, meta: dict, *, now=None, run_format=None) -> tuple[str | None, str | None]:
    """`--publish-at` -> (UTC 'YYYY-MM-DDTHH:MM:SSZ', 'YYYY-MM-DD HH:MM KST'), or (None, None).

    An empty value is the old behaviour: private, no schedule.  A value is turned down - before
    any network call - when it is not ISO, when it is past or less than MIN_PUBLISH_LEAD_MINUTES
    ahead (a film must not go public by surprise), or when this is not a long-form run: the 9:16
    shorts stay private by hard rule, so scheduling is a long-form feature only.
    """
    raw = str(raw or "").strip()
    if not raw:
        return None, None
    fmt = (os.environ.get("RUN_FORMAT", "") if run_format is None else run_format) or ""
    if fmt.strip().lower() != "longform" and str(meta.get("format") or "").lower() != "longform":
        raise ValueError("--publish-at is long-form only (this meta is not format=longform); "
                         "nothing uploaded")
    errors: list[str] = []
    utc, kst = yt.parse_publish_at(raw, errors, now=now, min_lead_minutes=MIN_PUBLISH_LEAD_MINUTES)
    if errors or not utc:
        raise ValueError("; ".join(errors or ["publish_at did not parse"]) + "; nothing uploaded")
    return utc, kst


def titled(meta: dict, version: str) -> str:
    title = str(meta["title"]).strip()
    version = (version or "").strip()
    return f"{title} ({version})" if version else title


def video_body(meta: dict, version: str, credits: list[str] | None = None,
               publish_at_utc: str | None = None) -> dict:
    """videos.insert body: always private; publishAt only from an explicit, checked schedule.

    A `publish_at_kst` sitting in the metadata never reaches the request: `include_publish_at`
    is off, so only `publish_at_utc` (what `publish_at_plan` returned for this run) can add the
    schedule.  With no value the body is the old private one, field for field.
    """
    body = yt.build_video_body(meta, publish_at_utc, include_publish_at=bool(publish_at_utc))
    body["snippet"]["title"] = titled(meta, version)
    if credits:
        body["snippet"]["description"] = with_credits(meta, credits)
    status = body["status"]
    if not publish_at_utc:
        status.pop("publishAt", None)
    status["privacyStatus"] = "private"
    assert status["privacyStatus"] == "private" and ("publishAt" in status) == bool(publish_at_utc)
    return body


def access_token(http_fn=None) -> str:
    """Refresh token from env -> access token. Missing env is a clear error, not a crash."""
    need = ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")
    missing = [k for k in need if not os.environ.get(k)]
    if missing:
        raise RuntimeError("missing YouTube env: " + ", ".join(missing))
    form = urllib.parse.urlencode({"client_id": os.environ["YT_CLIENT_ID"],
                                   "client_secret": os.environ["YT_CLIENT_SECRET"],
                                   "refresh_token": os.environ["YT_REFRESH_TOKEN"],
                                   "grant_type": "refresh_token"}).encode()
    do = http_fn or HTTP
    st, _, r = do("POST", "https://oauth2.googleapis.com/token", raw=form,
                  headers={"content-type": "application/x-www-form-urlencoded"})
    if st != 200 or not r.get("access_token"):
        raise RuntimeError(f"token refresh failed ({st}): {str(r.get('error') or '')[:80]}")
    return r["access_token"]


def uploads_index(token: str, http_fn=None) -> dict[str, str]:
    """The channel's uploads playlist as `{title: video_id}` (paged).

    The title is what the duplicate guard compares; the id is what lets a re-run attach a
    caption track to the film it did not upload today.
    """
    do = http_fn or HTTP
    hdr = {"authorization": "Bearer " + token}
    st, _, r = do("GET", f"{Y}/channels", {"part": "contentDetails", "mine": "true"}, headers=hdr)
    if st != 200:
        raise RuntimeError(f"channels.list failed ({st})")
    items = r.get("items") or []
    if len(items) != 1:
        raise RuntimeError(f"token sees {len(items)} channels, expected exactly 1")
    playlist = ((items[0].get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads")
    if not playlist:
        raise RuntimeError("channel has no uploads playlist")
    index, page = {}, None
    for _ in range(MAX_UPLOAD_PAGES):
        q = {"part": "snippet", "playlistId": playlist, "maxResults": 50}
        if page:
            q["pageToken"] = page
        st, _, d = do("GET", f"{Y}/playlistItems", q, headers=hdr)
        if st != 200:
            raise RuntimeError(f"playlistItems.list failed ({st})")
        for it in d.get("items") or []:
            sn = it.get("snippet") or {}
            t = (sn.get("title") or "").strip()
            vid = (sn.get("resourceId") or {}).get("videoId")
            if t and vid and t not in index:
                index[t] = vid
        page = d.get("nextPageToken")
        if not page:
            break
    return index


def uploads_titles(token: str, http_fn=None) -> set[str]:
    """Every title on the channel's uploads playlist (paged), so a re-run can see itself."""
    return set(uploads_index(token, http_fn).keys())


# ------------------------------------------------------------------ captions ---
def caption_files(out: str, ep: str) -> list[tuple[str, str]]:
    """`[(lang, path)]` for `OUT/<ep>.<lang>.srt`, English first."""
    files = []
    try:
        for p in sorted(Path(out).glob(f"{ep}.*.srt")):
            if not p.is_file():
                continue
            lang = p.name[len(ep) + 1:-len(".srt")]
            if LANG_RE.match(lang):
                files.append((lang, str(p)))
    except Exception:
        return []
    return sorted(files, key=lambda x: (x[0] != CAPTION_LANG_DEFAULT, x[0]))


def caption_langs(token: str, video_id: str, http_fn=None) -> set[str] | None:
    """The languages already on this video (captions.list), or None when unreadable."""
    do = http_fn or HTTP
    st, _, r = do("GET", f"{Y}/captions", {"part": "snippet", "videoId": video_id},
                  headers={"authorization": "Bearer " + token})
    if st != 200:
        return None
    out = set()
    for it in r.get("items") or []:
        lang = ((it.get("snippet") or {}).get("language") or "").strip()
        if lang:
            out.add(lang)
    return out


def attach_captions(token: str, video_id: str, out: str, ep: str, expected: str,
                    http_fn=None, dry_run: bool = False) -> list[dict]:
    """Upload every `<ep>.<lang>.srt` this video does not already carry.

    One record per file: `{lang, file, id|state}`. A track that already exists is left alone
    (a re-run cannot stack English on English); an error is recorded and does not touch the
    film - the video is already private and correct without it.
    """
    rows: list[dict] = []
    files = caption_files(out, ep)
    have = None if (dry_run or not files) else caption_langs(token, video_id, http_fn)
    for lang, path in files:
        row = {"lang": lang, "file": os.path.basename(path)}
        if dry_run:
            row["state"] = f"dry-run: would upload {os.path.basename(path)} ({lang}) to {video_id}"
            rows.append(row)
            print(row["state"])
            continue
        if have is not None and lang in have:
            row["state"] = f"already on the video ({lang})"
            rows.append(row)
            print(f"{ep}: caption {lang} already on {video_id}; not uploaded again")
            continue
        name = "English" if lang == CAPTION_LANG_DEFAULT else lang
        try:
            got = yt.upload_captions(token, video_id, path, lang, expected_channel_id=expected,
                                     name=name, http_fn=http_fn, bot_name="Hidden Systems CI",
                                     task=f"{ep}:{lang}")
        except Exception as ex:  # noqa: BLE001 - a caption must never lose the film's record
            got = f"ERROR {type(ex).__name__}: {str(ex)[:180]}"
        if str(got).startswith("ERROR"):
            row["error"] = str(got)
            if caption_scope_error(got):
                # non-fatal: the film is already uploaded; only the track is missing
                reason = caption_scope_reason(got)
                row["warning"] = True
                row["state"] = (f"skipped - the token lacks the youtube.force-ssl scope ({reason}); "
                                "add the track in Studio")
                print(f"::warning::{ep}: caption {lang} skipped on {video_id} - token scope "
                      f"({reason}); the private film is uploaded")
            else:
                row["state"] = str(got)
                print(f"{ep}: caption {lang} FAILED on {video_id}: {got}")
        else:
            row["id"], row["state"] = got, f"uploaded ({lang})"
            print(f"{ep}: caption {lang} uploaded to {video_id} ({got})")
        rows.append(row)
    return rows


def _caption_rows(res: dict, ep: str, rows: list[dict]) -> None:
    """Keep the caption result with the episode; only real failures reach the exit code.

    A missing `youtube.force-ssl` scope (403 insufficientPermissions) is a warning: the film
    is uploaded and private, the track is the only thing missing, so the run stays green.
    """
    if not rows:
        return
    res["videos"].setdefault(ep, {})["captions"] = rows
    for r in rows:
        state = str(r.get("state", ""))
        if r.get("warning") or caption_scope_error(r.get("error")):
            # short and actionable in the Telegram message; the raw 403 stays in row['error']
            why = caption_scope_reason(r.get("error") or state)
            res["caption_warnings"].append(f"{ep} {r['lang']}: {why} - caption skipped, film uploaded")
        elif state.startswith("ERROR"):
            res["caption_errors"].append(f"{ep} {r['lang']}: {state}")


# --------------------------------------------------------------- thumbnail ---
# What engine/ci_run.py writes: a 1280x720 frame of the opening cut, hook drawn on it.
THUMB_SUFFIXES = (".png", ".jpg", ".jpeg")
MAX_THUMB_BYTES = 2_000_000        # YouTube refuses a custom thumbnail above 2 MB
# A channel that is not verified / not allowed custom stills answers 403 with one of these
# wordings. The film is uploaded and private either way, so this is a warning for the owner
# (set the still in Studio), never a failed run. Any other thumbnail error still fails.
THUMB_PERMISSION_RE = re.compile(
    r"forbidden|insufficient|permission|unauthorized|not.*(verify|verif)", re.IGNORECASE)


def thumbnail_file(out: str, ep: str) -> str | None:
    """`OUT/<ep>.thumbnail.png|jpg` when the run wrote one (PNG first; the CI writes PNG)."""
    for suf in THUMB_SUFFIXES:
        p = Path(out) / f"{ep}.thumbnail{suf}"
        if p.is_file():
            return str(p)
    return None


def thumbnail_permission_error(state) -> bool:
    """True when a still failed only because this channel may not set custom thumbnails."""
    s = str(state or "")
    return s.startswith("ERROR") and bool(THUMB_PERMISSION_RE.search(s))


def set_still(token: str, video_id: str, out: str, ep: str, expected: str,
              http_fn=None, dry_run: bool = False) -> dict | None:
    """Attach `OUT/<ep>.thumbnail.*` to the video this run just uploaded.

    One record: `{file, bytes, state|error}`. Never called for a video the run did not upload
    today - the owner may have chosen a different still for it, and there is no API that says
    whether the current one is custom or automatic.
    """
    path = thumbnail_file(out, ep)
    if not path:
        return None
    row: dict = {"file": os.path.basename(path), "bytes": os.path.getsize(path)}
    if dry_run:
        row["state"] = f"dry-run: would set {os.path.basename(path)} on the new video"
        print(f"{ep}: {row['state']}")
        return row
    if row["bytes"] > MAX_THUMB_BYTES:
        row["state"] = (f"ERROR 0 too large for YouTube ({row['bytes']} bytes > "
                        f"{MAX_THUMB_BYTES}); set it in Studio")
        print(f"{ep}: thumbnail FAILED: {row['state']}")
        return row
    try:
        yt.set_thumbnail(token, video_id, path, expected_channel_id=expected,
                         http_fn=http_fn, bot_name="Hidden Systems CI", task=f"{ep}:thumbnail")
        row["state"] = "set"
        print(f"{ep}: thumbnail set on {video_id} ({row['file']}, {round(row['bytes'] / 1000)} KB)")
    except Exception as ex:  # noqa: BLE001 - a still must never lose the film's record
        got = f"ERROR {getattr(ex, 'code', type(ex).__name__)} {str(ex)[:200]}"
        row["error"] = got
        if thumbnail_permission_error(got):
            # non-fatal: the film is uploaded and private; only the still is missing
            row["warning"] = True
            row["state"] = ("skipped - this channel cannot set custom thumbnails yet "
                            "(403); set the still in Studio")
            print(f"::warning::{ep}: thumbnail skipped on {video_id} - the channel may not set "
                  "custom thumbnails; the private film is uploaded")
        else:
            row["state"] = got
            print(f"{ep}: thumbnail FAILED on {video_id}: {got}")
    return row


def _thumbnail_row(res: dict, ep: str, row: dict | None) -> None:
    """Keep the still's result with the episode; a permission 403 is a warning, not a failure."""
    if not row:
        return
    res["videos"].setdefault(ep, {})["thumbnail"] = row
    state = str(row.get("state", ""))
    if row.get("warning") or thumbnail_permission_error(row.get("error")):
        res["thumbnail_warnings"].append(
            f"{ep}: this channel cannot set custom thumbnails (403) - film uploaded, set the still in Studio")
    elif state.startswith("ERROR"):
        res["thumbnail_errors"].append(f"{ep}: {state}")


def run(out: str, eps: list[str], version: str = "", upload: bool = True, dry_run: bool = False,
        http_fn=None, publish_at: str = "") -> dict:
    res = {"videos": {}, "blocked": [], "skipped": [], "error": None,
           "caption_errors": [], "caption_warnings": [],
           "thumbnail_errors": [], "thumbnail_warnings": [],
           "publish_at": None, "dry_run": bool(dry_run), "version": version or None}
    todo = []
    for ep in eps:
        if is_protected(ep):
            res["blocked"].append(ep)
            print(f"{ep}: BLOCKED - protected episode id ({base_id(ep)}); nothing uploaded")
            continue
        v = C.verdict(out, ep)
        if v["status"] == "FAIL":
            print(f"{ep}: QC FAIL, upload skipped")
            continue
        mp4 = v.get("mp4") or os.path.join(out, f"{ep}.mp4")
        if not os.path.isfile(mp4):
            print(f"{ep}: no mp4, upload skipped")
            continue
        try:
            meta = load_meta(ep)
        except KeyError as e:
            res["error"] = str(e)[:200]
            print("upload error:", res["error"])
            return res
        if longform_conflict(ep, meta):
            res["blocked"].append(ep)
            print(f"{ep}: BLOCKED - a long-form episode may not use the hs_f* id namespace")
            continue
        todo.append((ep, mp4, meta))
    if not todo:
        return res
    # The schedule is settled here, before any network call: a bad time uploads nothing at all,
    # and every episode in the run must be long-form for a schedule to be allowed at all.
    pub_utc = pub_kst = None
    for _ep, _mp4, _meta in todo:
        try:
            pub_utc, pub_kst = publish_at_plan(publish_at, _meta)
        except ValueError as e:
            res["error"] = str(e)[:300]
            print("upload error:", res["error"])
            return res
    if pub_utc:
        res["publish_at"] = {"utc": pub_utc, "kst": pub_kst}
        print(f"publishAt: {pub_utc} (= {pub_kst})")
    if not upload:
        for ep, _mp4, _meta in todo:
            state = "not uploaded (upload disabled for this run)"
            res["videos"][ep] = {"id": None, "state": state, "credits": credits_for(out, ep)}
            rows = [{"lang": lang, "file": os.path.basename(path), "state": state}
                    for lang, path in caption_files(out, ep)]
            _caption_rows(res, ep, rows)
            still = thumbnail_file(out, ep)
            if still:
                _thumbnail_row(res, ep, {"file": os.path.basename(still),
                                         "bytes": os.path.getsize(still), "state": state})
        return res
    if dry_run:
        for ep, mp4, meta in todo:
            plan = f"scheduled {pub_kst}" if pub_utc else "PRIVATE"
            res["videos"][ep] = {"id": None,
                                 "state": f"dry-run: would upload {titled(meta, version)!r} {plan} ({mp4})"}
            print(res["videos"][ep]["state"])
            # which .srt would go up, and to what: the plan a human reviews before dispatching
            rows = attach_captions("", "the new video", out, ep, "", dry_run=True)
            if not rows:
                print(f"{ep}: dry-run: no captions ({ep}.<lang>.srt not in {out})")
            _caption_rows(res, ep, rows)
            still = set_still("", "the new video", out, ep, "", dry_run=True)
            if not still:
                print(f"{ep}: dry-run: no thumbnail ({ep}.thumbnail.png not in {out})")
            _thumbnail_row(res, ep, still)
        return res

    expected = os.environ.get("EXPECTED_CHANNEL_ID", "").strip()
    api = http_fn or HTTP
    try:
        if not expected:
            raise RuntimeError("EXPECTED_CHANNEL_ID is not set; nothing uploaded")
        token = access_token(api)
        # channel guard first: a wrong token aborts before any write, and ytupload's own
        # notifier tries Telegram without depending on a box-only script.
        yt.check_channel(token, expected, http_fn=api, bot_name="Hidden Systems CI",
                         task="nfmt private upload")
        existing = uploads_index(token, api)
        for ep, mp4, meta in todo:
            title = titled(meta, version)
            if title in existing:
                res["skipped"].append(ep)
                vid = existing.get(title)
                res["videos"][ep] = {"id": None,
                                     "state": "already on the channel (same title), not uploaded again"
                                     + (f" - its release schedule was NOT changed (asked: {pub_kst})"
                                        if pub_utc else "")}
                print(f"{ep}: already on the channel as {title!r}; skipped"
                      + (f" (schedule not changed; asked {pub_kst})" if pub_utc else ""))
                # the film is not uploaded twice - but a caption track it does not have yet
                # can still be attached to the video that is already there.
                _caption_rows(res, ep, attach_captions(token, vid, out, ep, expected, api) if vid else [])
                # its still is NOT touched: the owner may have chosen a different one, and the
                # API cannot say whether the current thumbnail is custom or automatic.
                still = thumbnail_file(out, ep)
                if still:
                    _thumbnail_row(res, ep, {"file": os.path.basename(still),
                                             "bytes": os.path.getsize(still),
                                             "state": "not touched - the video was already on the "
                                                      "channel; set this still in Studio if wanted"})
                continue
            body = video_body(meta, version, credits_for(out, ep), publish_at_utc=pub_utc)
            doc = yt.resumable_insert(token, mp4, body, expected_channel_id=expected,
                                      http_fn=api, bot_name="Hidden Systems CI", task=ep)
            vid = doc.get("id")
            if not vid:
                raise RuntimeError(f"upload returned no video id for {ep}")
            res["videos"][ep] = {"id": vid,
                                 "state": "uploaded PRIVATE" + (f", scheduled {pub_kst}" if pub_utc
                                                                else ""),
                                 "studio": f"https://studio.youtube.com/video/{vid}/edit",
                                 "watch": f"https://youtu.be/{vid}"}
            print(f"{ep}: uploaded PRIVATE {vid}" + (f" (publishes {pub_kst})" if pub_utc else ""))
            _caption_rows(res, ep, attach_captions(token, vid, out, ep, expected, api))
            _thumbnail_row(res, ep, set_still(token, vid, out, ep, expected, api))
    except Exception as ex:  # report once; never retry through another route
        res["error"] = str(ex)[:300]
        print("upload error:", res["error"])
        # tools/ci_notify.py sends this run's one message, error included, with `if: always()`.
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Private-only upload of rendered nfmt shorts.")
    ap.add_argument("--dir", default=os.environ.get("OUT_DIR") or "ci_out")
    ap.add_argument("--episodes", default=os.environ.get("EPISODES") or "",
                    help="space separated episode ids (default: EPISODES env)")
    ap.add_argument("--version", default=os.environ.get("TITLE_VERSION") or "",
                    help="version tag appended to the title, e.g. v2")
    ap.add_argument("--publish-at", default=os.environ.get("PUBLISH_AT") or "",
                    help="long-form only: public release time, KST 'YYYY-MM-DD HH:MM' or ISO-8601 "
                         "with an offset, at least 15 min ahead (empty = stays private)")
    ap.add_argument("--no-upload", action="store_true", help="record the plan, upload nothing")
    ap.add_argument("--dry-run", action="store_true", help="plan only; no network call")
    args = ap.parse_args(argv)
    eps = args.episodes.split()
    if not eps:
        eps = sorted({p.name[: -len(C.SIDECAR_SUFFIX)] for p in Path(args.dir).glob(f"*{C.SIDECAR_SUFFIX}")})
    res = run(args.dir, eps, args.version, upload=not args.no_upload, dry_run=args.dry_run,
              publish_at=args.publish_at)
    path = Path(args.dir) / "upload_results.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("results", path)
    return 1 if (res["error"] or res.get("caption_errors") or res.get("thumbnail_errors")) else 0


if __name__ == "__main__":
    sys.exit(main())
