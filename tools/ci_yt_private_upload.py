#!/usr/bin/env python3
"""Private-only YouTube upload for the nfmt shorts CI (stdlib; reuses ytupload/).

    python3 tools/ci_yt_private_upload.py --dir ci_out --episodes "hs_f5_quiz" --version v2
    python3 tools/ci_yt_private_upload.py --dir ci_out --dry-run      # plan only, no network

Credentials come from env only: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN,
EXPECTED_CHANNEL_ID. Nothing is read from disk and no credential is printed.

Hard rules (the six shorts already scheduled 12/03-12/15 are untouchable):
  * hs_f1..hs_f6 (any id that starts with them) are refused here, before any network call.
  * status.privacyStatus is always "private"; status.publishAt is never sent.
  * videos.update is never called: an existing video is never edited or replaced.
  * a title that already exists on the channel's uploads playlist (version tag included) is
    skipped, so a re-run cannot upload the same short twice.
Writes OUT_DIR/upload_results.json for tools/ci_notify.py. Exit 0 when nothing went wrong,
1 when the upload reported an error (the notify step runs with `if: always()` either way).
"""
from __future__ import annotations

import argparse
import json
import os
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
HTTP = yt.http          # tests replace this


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


def titled(meta: dict, version: str) -> str:
    title = str(meta["title"]).strip()
    version = (version or "").strip()
    return f"{title} ({version})" if version else title


def video_body(meta: dict, version: str, credits: list[str] | None = None) -> dict:
    """videos.insert body: private, never scheduled, never public."""
    body = yt.build_video_body(meta, None, include_publish_at=False)
    body["snippet"]["title"] = titled(meta, version)
    if credits:
        body["snippet"]["description"] = with_credits(meta, credits)
    status = body["status"]
    status.pop("publishAt", None)
    status["privacyStatus"] = "private"
    assert status["privacyStatus"] == "private" and "publishAt" not in status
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


def uploads_titles(token: str, http_fn=None) -> set[str]:
    """Every title on the channel's uploads playlist (paged), so a re-run can see itself."""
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
    titles, page = set(), None
    for _ in range(MAX_UPLOAD_PAGES):
        q = {"part": "snippet", "playlistId": playlist, "maxResults": 50}
        if page:
            q["pageToken"] = page
        st, _, d = do("GET", f"{Y}/playlistItems", q, headers=hdr)
        if st != 200:
            raise RuntimeError(f"playlistItems.list failed ({st})")
        for it in d.get("items") or []:
            t = ((it.get("snippet") or {}).get("title") or "").strip()
            if t:
                titles.add(t)
        page = d.get("nextPageToken")
        if not page:
            break
    return titles


def run(out: str, eps: list[str], version: str = "", upload: bool = True, dry_run: bool = False,
        http_fn=None) -> dict:
    res = {"videos": {}, "blocked": [], "skipped": [], "error": None,
           "dry_run": bool(dry_run), "version": version or None}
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
    if not upload:
        for ep, _mp4, _meta in todo:
            res["videos"][ep] = {"id": None, "state": "not uploaded (upload disabled for this run)",
                                 "credits": credits_for(out, ep)}
        return res
    if dry_run:
        for ep, mp4, meta in todo:
            res["videos"][ep] = {"id": None, "state": f"dry-run: would upload {titled(meta, version)!r} PRIVATE ({mp4})"}
            print(res["videos"][ep]["state"])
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
        existing = uploads_titles(token, api)
        for ep, mp4, meta in todo:
            title = titled(meta, version)
            if title in existing:
                res["skipped"].append(ep)
                res["videos"][ep] = {"id": None, "state": "already on the channel (same title), not uploaded again"}
                print(f"{ep}: already on the channel as {title!r}; skipped")
                continue
            body = video_body(meta, version, credits_for(out, ep))
            doc = yt.resumable_insert(token, mp4, body, expected_channel_id=expected,
                                      http_fn=api, bot_name="Hidden Systems CI", task=ep)
            vid = doc.get("id")
            if not vid:
                raise RuntimeError(f"upload returned no video id for {ep}")
            res["videos"][ep] = {"id": vid, "state": "uploaded PRIVATE",
                                 "studio": f"https://studio.youtube.com/video/{vid}/edit",
                                 "watch": f"https://youtu.be/{vid}"}
            print(f"{ep}: uploaded PRIVATE {vid}")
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
    ap.add_argument("--no-upload", action="store_true", help="record the plan, upload nothing")
    ap.add_argument("--dry-run", action="store_true", help="plan only; no network call")
    args = ap.parse_args(argv)
    eps = args.episodes.split()
    if not eps:
        eps = sorted({p.name[: -len(C.SIDECAR_SUFFIX)] for p in Path(args.dir).glob(f"*{C.SIDECAR_SUFFIX}")})
    res = run(args.dir, eps, args.version, upload=not args.no_upload, dry_run=args.dry_run)
    path = Path(args.dir) / "upload_results.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("results", path)
    return 1 if res["error"] else 0


if __name__ == "__main__":
    sys.exit(main())
