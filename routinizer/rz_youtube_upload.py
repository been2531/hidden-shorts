#!/usr/bin/env python3
"""Unified YouTube uploader for all channels (routinizer-owned, stdlib only, no xAI).
thumbnails.set: ONLY for a channel whose profile has thumbnail_set="allowlist" (hidden) and ONLY for an owner-approved file
in approvals/<channel>/thumbnails.approved.json whose sha256 still matches (see set_allowlisted_thumb). Never anywhere else.

  rz_youtube_upload.py upload --channel globeflip|hidden --meta META.json --video VIDEO.mp4 [--qc QC.json] [--thumb COVER.jpg] [--publish-at Z] [--dry-run]
  rz_youtube_upload.py approve-topic --channel C --topic-id ID --topic "..." --by "중현 님" --msg "<chat msg id / quote>"
  rz_youtube_upload.py status --channel C [--topic-id ID]
  rz_youtube_upload.py diff --channel C --meta META.json [--video-id LIVE_ID]   (read-only settings-parity check)
  rz_youtube_upload.py thumb-backfill --channel hidden [--dry-run]   (allowlisted thumb once for already-uploaded private videos)
  rz_youtube_upload.py thumb-reset --channel hidden [--dry-run]   (once per video+sha: re-send allowlisted thumb after processing)
  rz_youtube_upload.py thumb-check --channel hidden   (READ-ONLY: live thumbnail vs local hs_NNN thumb by dhash, every upload)
    Note: upload records keep the thumbnail result under "thumbnail_set", not "post_steps" (post_steps = playlist/status/...).

Contract (all must hold, else REFUSE + one `upload_refused` alert in /home/box/routinizer/alerts.jsonl):
  1. Topic approval  /home/box/routinizer/approvals/<channel>/<topic_id>.approved.json
       {channel, topic_id, topic, approved_by, approved_at, approved_msg}  written when 중현 님 picks the topic
       (replaces per-episode upload approval). meta.json must carry "topic_id".
  2. Automatic QC pass for THIS video file: --qc, meta "qc_file", <video>.qc.json, or <video dir>/summary.json
       pass  = qa_pass is true  or  pass is true
       bound = video_sha256 == sha256(video)  or  (mp4 == video path and QC file newer than the video)  [amp.make_episode summary.json]
  3. Local thumbnail (meta thumbnail_file) exists - the publish gate needs it to confirm the Studio thumbnail.
  4. Channel guard: token's channels.list(mine) id == profile channel_id (checked before any write; also in --dry-run).
  5. Token can update videos (youtube or youtube.force-ssl scope), else the gate could never publish it.
  6. Never twice: one record per video sha256 AND per topic_id (/home/box/routinizer/uploads/<channel>/).
Upload: resumable, 8 MiB chunks, retries 5xx/network with resume; status private, NO publishAt, selfDeclaredMadeForKids
false, containsSyntheticMedia true (always). Then the video is registered in the publish gate queue with the intended
publishAt / privacy, and the gate schedules/publishes it only after the custom thumbnail is confirmed live.
meta.json (both channels' current files work): title, description, tags, categoryId, defaultLanguage, defaultAudioLanguage,
localizations, topic_id, thumbnail_file, intended time = publishAt (UTC Z) | publish_at_kst ("YYYY-MM-DDTHH:MM") | privacyStatus,
optional firstComment (GlobeFlip: queued in pending_comments.json for the comment watcher).
Exit: 0 ok/dry-run ok, 2 refused (contract), 3 auth, 4 wrong channel, 5 API error, 6 uncertain (needs a human).
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import rz_common as rz  # noqa: E402

ROOT = rz.ROOT
CHANNELS = os.environ.get("RZ_CHANNELS", os.path.join(HERE, "channels.json"))
APPROVALS = os.path.join(ROOT, "approvals")
UPLOADS = os.path.join(ROOT, "uploads")
GATE_LIB = os.environ.get("RZ_GATE_LIB", "/home/box/routinizer/repos/flipcut-archive-routinizer/routinizer")
Y = "https://www.googleapis.com/youtube/v3"
UP = "https://www.googleapis.com/upload/youtube/v3/videos"
CHUNK = 8 * 1024 * 1024
WRITE_SCOPES = ("https://www.googleapis.com/auth/youtube", "https://www.googleapis.com/auth/youtube.force-ssl")
KST = dt.timezone(dt.timedelta(hours=9))
NAME = "rz_youtube_upload"


class Refuse(Exception):
    def __init__(self, code, msg, key=None):
        super().__init__(msg)
        self.code, self.key = code, key


# ---------------- http / auth (no secret is ever printed) ----------------
def http(method, url, body=None, raw=None, headers=None, at=None, tries=4, ok=(200, 201, 204, 308)):
    h = dict(headers or {})
    if at:
        h["Authorization"] = "Bearer " + at
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    if body is not None and raw is None:
        h.setdefault("Content-Type", "application/json; charset=UTF-8")
    assert "thumbnails" not in url, "thumbnails endpoint is forbidden"
    last = None
    for i in range(tries):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, data=data, method=method, headers=h), timeout=300)
            txt = r.read()
            return r.status, dict(r.headers), (json.loads(txt) if txt else {})
        except urllib.error.HTTPError as e:
            txt = e.read()
            if e.code in ok:
                return e.code, dict(e.headers), {}
            if e.code >= 500 and i < tries - 1:
                last = f"HTTP {e.code}"; time.sleep(3 * (i + 1)); continue
            try:
                j = json.loads(txt)
            except ValueError:
                j = {"raw": txt[:300].decode("utf-8", "replace")}
            return e.code, dict(e.headers), j
        except (urllib.error.URLError, OSError) as e:
            last = f"network {type(e).__name__}"
            if i < tries - 1:
                time.sleep(3 * (i + 1)); continue
    raise Refuse(5, f"{method} {url.split('?')[0].rsplit('/', 1)[-1]} failed after retries: {last}")


def profile(channel):
    p = json.load(open(CHANNELS, encoding="utf-8")).get(channel)
    if not p or channel.startswith("_"):
        raise Refuse(2, f"unknown channel {channel!r}")
    return p


def token_info(p):
    try:
        t = json.load(open(os.path.expanduser(p["token"])))
        c = json.load(open(os.path.expanduser(p["client"])))
        c = c.get("installed") or c.get("web") or c
        return t, c
    except (OSError, ValueError) as e:
        raise Refuse(3, f"credential files unreadable ({type(e).__name__})")


def access_token(p):
    t, c = token_info(p)
    form = urllib.parse.urlencode(dict(client_id=c["client_id"], client_secret=c["client_secret"],
                                       refresh_token=t.get("refresh_token", ""), grant_type="refresh_token")).encode()
    st, _, r = http("POST", "https://oauth2.googleapis.com/token", raw=form,
                    headers={"Content-Type": "application/x-www-form-urlencoded"}, ok=(200,))
    if st != 200 or "access_token" not in r:
        raise Refuse(3, f"token refresh failed: {r.get('error')}")
    scopes = (r.get("scope") or t.get("scope") or "").split()
    return r["access_token"], scopes


def channel_guard(p, at):
    st, _, r = http("GET", Y + "/channels?part=id&mine=true", at=at, ok=(200,))
    ids = [i["id"] for i in r.get("items", [])] if st == 200 else []
    if ids != [p["channel_id"]]:
        raise Refuse(4, f"token channel {ids or st} != expected {p['channel_id']} - refusing")


# ---------------- contract ----------------
def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _abs(base, p, alt=None):
    """relative paths: meta dir first, then the channel repo root (hidden meta uses repo-relative out/...)."""
    if not p or os.path.isabs(p):
        return p
    a = os.path.join(base, p)
    if not os.path.exists(a) and alt and os.path.exists(os.path.join(alt, p)):
        return os.path.join(alt, p)
    return a


def topic_of(meta, meta_path):
    """topic_id: meta.topic_id | meta.id (Hidden hs_NNN) | episode folder name (GlobeFlip <slug>/meta.json)."""
    if meta.get("topic_id"):
        return meta["topic_id"]
    if meta.get("id"):
        return str(meta["id"])
    if os.path.basename(meta_path) == "meta.json":
        return os.path.basename(os.path.dirname(meta_path))
    return None


def check_approval(channel, topic_id, meta=None):
    if not topic_id:
        raise Refuse(2, "meta.json has no topic_id (topic approval required)", key="no_topic_id")
    path = os.path.join(APPROVALS, channel, f"{topic_id}.approved.json")
    try:
        a = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        ev = (meta or {}).get("approved_by") or (meta or {}).get("status") or ""
        raise Refuse(2, f"TOPIC APPROVAL MISSING for {channel}/{topic_id}: no {path}. A human must confirm 중현 님 picked this topic, then run: "
                        f"rz_youtube_upload.py approve-topic --channel {channel} --topic-id {topic_id} --topic \"...\" --by \"중현 님\" --msg \"<msg id>\""
                        + (f" (meta claims: {str(ev)[:120]})" if ev else ""), key=f"topic:{topic_id}")
    if a.get("channel") != channel or a.get("topic_id") != topic_id or not a.get("approved_by") or not a.get("approved_at"):
        raise Refuse(2, f"topic approval {path} incomplete (channel/topic_id/approved_by/approved_at)", key=f"topic:{topic_id}")
    return dict(a, file=path)


def find_qc(video, meta, meta_dir, qc_arg):
    cands = [qc_arg, _abs(meta_dir, meta.get("qc_file")), video + ".qc.json",
             os.path.join(os.path.dirname(video), "summary.json")]
    return [c for c in cands if c and os.path.exists(c)]


def check_qc(video, vsha, meta, meta_dir, qc_arg):
    seen = []
    for q in find_qc(video, meta, meta_dir, qc_arg):
        try:
            j = json.load(open(q, encoding="utf-8"))
        except ValueError:
            seen.append(f"{q}: unreadable"); continue
        passed = j.get("qa_pass") is True or j.get("pass") is True
        bound = j.get("video_sha256") == vsha or (
            j.get("mp4") and os.path.realpath(j["mp4"]) == os.path.realpath(video) and os.path.getmtime(q) >= os.path.getmtime(video))
        if passed and bound:
            return dict(file=q, pass_field="qa_pass" if "qa_pass" in j else "pass", bound="sha256" if j.get("video_sha256") else "mp4+mtime",
                        failed=j.get("qa_failed") or j.get("failed") or [])
        seen.append(f"{q}: pass={passed} bound_to_this_video={bool(bound)}")
    raise Refuse(2, "no automatic QC pass bound to this video (" + ("; ".join(seen) or "no QC record found") + ")", key=f"qc:{vsha[:16]}")


def intended(meta):
    pa = meta.get("publishAt")
    if not pa and meta.get("publish_at_kst"):
        t = dt.datetime.fromisoformat(meta["publish_at_kst"])
        t = t.replace(tzinfo=KST) if t.tzinfo is None else t
        pa = t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if pa:
        return pa, "public"
    pv = meta.get("privacyStatus")
    if pv not in ("public", "unlisted", "private"):
        raise Refuse(2, "meta needs publishAt, publish_at_kst or privacyStatus (intended state after the thumbnail gate)", key="no_intended")
    return None, pv


STATUS_KEYS = ("selfDeclaredMadeForKids", "containsSyntheticMedia", "embeddable", "publicStatsViewable", "license")
STATUS_FALLBACK = {"selfDeclaredMadeForKids": False, "containsSyntheticMedia": True, "embeddable": True,
                   "publicStatsViewable": True, "license": "youtube"}


def _pick(p, meta, key, default=None):
    """meta.json overrides the channel profile (an explicit null in meta disables an optional step)."""
    return meta[key] if key in meta else p.get(key, default)


def publish_title(meta):
    """Exact title from the publish/meta JSON. Never rewrite it into a longer sentence."""
    t = meta.get("title")
    return t if isinstance(t, str) and t.strip() else None


def build_body(p, meta):
    desc = meta.get("description") or ""
    errs = []
    title = publish_title(meta)
    if not title or len(title) > 100:
        errs.append("title missing or > 100 chars")
    if "http" in desc.lower():
        errs.append("URL in description")
    n = sum(1 for w in desc.split() if w.startswith("#"))
    lo, hi = p.get("hashtags", [3, 5])
    if not lo <= n <= hi:
        errs.append(f"{n} hashtags in description (channel rule {lo}-{hi})")
    if errs:
        raise Refuse(2, "metadata invalid: " + "; ".join(errs), key="meta")
    snip = {"title": title, "description": desc, "tags": meta.get("tags", []),
            "categoryId": str(meta.get("categoryId", p["categoryId"])),
            "defaultLanguage": meta.get("defaultLanguage", p["lang"]), "defaultAudioLanguage": meta.get("defaultAudioLanguage", p["lang"])}
    sd = dict(STATUS_FALLBACK, **(p.get("status_defaults") or {}))
    status = {"privacyStatus": "private"}   # private-first: NO publishAt here; the gate sets it after the thumbnail check
    for k in STATUS_KEYS:
        status[k] = meta.get(k, sd[k])
    if "madeForKids" in meta and "selfDeclaredMadeForKids" not in meta:   # hidden meta uses made_for_kids / madeForKids
        status["selfDeclaredMadeForKids"] = bool(meta["madeForKids"])
    if "made_for_kids" in meta and "selfDeclaredMadeForKids" not in meta:
        status["selfDeclaredMadeForKids"] = bool(meta["made_for_kids"])
    status["containsSyntheticMedia"] = True   # always (channel rule)
    body = {"snippet": snip, "status": status}
    if meta.get("localizations"):
        body["localizations"] = meta["localizations"]
    return body


def post_steps(p, meta, meta_dir, meta_path=None):
    """Everything the old uploaders did after videos.insert, resolved per channel profile + meta overrides."""
    steps = {}
    nsub = _pick(p, meta, "notifySubscribers")
    if nsub is not None:
        steps["notifySubscribers"] = bool(nsub)   # insert query param; absent = API default (true) = old scripts
    if _pick(p, meta, "reapply_status_after_insert", True):
        steps["reapply_status"] = True            # old scripts: videos.update(status) re-sends containsSyntheticMedia
    srt = meta.get("captions_srt") if "captions_srt" in meta else None
    if srt is None and "captions_srt" not in meta and p.get("captions_srt_pattern"):
        slug = os.path.basename(meta_dir.rstrip("/"))
        cand = p["captions_srt_pattern"].format(slug=slug, topic_id=meta.get("topic_id") or slug, id=meta.get("id") or slug)
        srt = cand if os.path.exists(cand) else None
    if srt:
        steps["captions"] = {"file": _abs(meta_dir, srt, p.get("repo")), "snippet": {"language": meta.get("caption_language", meta.get("defaultLanguage", p["lang"])),
                                                                     "name": meta.get("caption_name", p.get("caption_name", "English")), "isDraft": False}}
    pl = _pick(p, meta, "playlistId")
    if pl:
        steps["playlist"] = {"playlistId": pl}
        if meta.get("playlistPosition") is not None:
            steps["playlist"]["position"] = int(meta["playlistPosition"])
    if p.get("pending_comments") and meta.get("firstComment"):
        steps["first_comment"] = {"queue": p["pending_comments"], "comment": meta["firstComment"]}
    return steps


def validate_extra(p, meta, body, steps):
    warns = []
    locs = body.get("localizations", {})
    nloc = len(locs)
    need = int(p.get("min_localizations_required") or 0)
    en_title = body["snippet"]["title"]
    copies = sorted(k for k, v in locs.items() if not k.startswith("en") and (v.get("title") == en_title))
    if need and nloc < need:
        raise Refuse(2, f"localizations: {nloc} < {need} required real translations (title+description) - wake the owning bot to translate", key="loc")
    if need and len(copies) > max(2, nloc // 4):
        raise Refuse(2, f"localizations are English copies, not translations ({len(copies)}: {' '.join(copies[:8])}...) - translate first", key="loc_copies")
    if nloc < int(p.get("min_localizations_warn") or 0):
        warns.append(f"only {nloc} localizations (channel norm >= {p['min_localizations_warn']})")
    for k, v in body.get("localizations", {}).items():
        if len(v.get("title", "")) > 100 or "<" in v.get("title", "") or ">" in v.get("title", ""):
            warns.append(f"localization {k} title invalid")
        if "http" in (v.get("description") or "").lower():
            warns.append(f"localization {k} has a URL")
    if p.get("captions_srt_pattern") and "captions" not in steps and meta.get("captions_srt", "x") is not None:
        if p.get("captions_required"):
            raise Refuse(2, "no EN .srt (meta captions_srt or " + p["captions_srt_pattern"] + ") - build it from the render first", key="srt")
        warns.append("no EN .srt found -> captions step skipped (old uploader uploaded one)")
    if p.get("playlistId") and "playlist" not in steps:
        warns.append("playlist disabled by meta (old uploader added every video to " + str(p.get("playlist_title")) + ")")
    if "captions" in steps and not os.path.exists(steps["captions"]["file"]):
        raise Refuse(2, f"captions_srt not found: {steps['captions']['file']}", key="srt")
    return warns


# ---------------- approved-thumbnail allowlist (hidden only) ----------------
THUMB_SET_URL = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set"


def thumb_allowlist_path(channel):
    return os.path.join(APPROVALS, channel, "thumbnails.approved.json")


def thumb_decision(p, channel, topic_id):
    """-> dict(action=set|skip|refuse, reason, file, sha256). Pure local check, no network.
    set    : profile thumbnail_set == "allowlist", topic in the owner allowlist, file exists and sha256 unchanged
    refuse : allowlisted but the file changed/missing -> needs re-approval (caller alerts thumb_changed_needs_reapproval)
    skip   : flag off (GlobeFlip) or topic not allowlisted -> Studio/manual path, the gate waits as before"""
    if p.get("thumbnail_set") != "allowlist":
        return dict(action="skip", reason="thumbnail_set disabled for channel")
    try:
        al = json.load(open(thumb_allowlist_path(channel), encoding="utf-8"))
    except (OSError, ValueError):
        return dict(action="skip", reason="no thumbnail allowlist")
    if al.get("channel") != channel or al.get("channel_id") != p.get("channel_id") or not al.get("approved_by"):
        return dict(action="skip", reason="allowlist channel/approval mismatch")
    it = (al.get("items") or {}).get(topic_id)
    if not it or not it.get("file") or not it.get("sha256"):
        return dict(action="skip", reason=f"{topic_id} not in thumbnail allowlist")
    f = it["file"]
    if not os.path.isfile(f):
        return dict(action="refuse", reason=f"allowlisted file missing: {f}", file=f, sha256=it["sha256"])
    cur = sha256(f)
    if cur != it["sha256"]:
        return dict(action="refuse", reason=f"file changed since approval (sha {cur[:12]} != approved {it['sha256'][:12]})",
                    file=f, sha256=it["sha256"], current_sha256=cur)
    return dict(action="set", reason="allowlisted + sha256 match", file=f, sha256=cur, approved_by=al["approved_by"],
                source=al.get("source"))


def set_allowlisted_thumb(at, vid, dec):
    """ONE thumbnails.set attempt (no retry loop). Re-verifies sha256 right before sending. -> result string."""
    if dec.get("action") != "set":
        return "not set: " + dec.get("reason", "")
    data = open(dec["file"], "rb").read()
    if hashlib.sha256(data).hexdigest() != dec["sha256"]:
        return "not set: file changed during upload"
    req = urllib.request.Request(THUMB_SET_URL + "?videoId=" + urllib.parse.quote(vid) + "&uploadType=media", data=data, method="POST",
                                 headers={"Authorization": "Bearer " + at, "Content-Type": "image/jpeg"})
    try:
        r = json.loads(urllib.request.urlopen(req, timeout=120).read() or b"{}")
        return "ok " + ",".join(sorted((r.get("items") or [{}])[0].keys()))
    except urllib.error.HTTPError as e:
        try:
            why = json.loads(e.read()).get("error", {}).get("errors", [{}])[0].get("reason", "")
        except ValueError:
            why = ""
        return f"ERROR {e.code} {why}".strip()
    except (urllib.error.URLError, OSError) as e:
        return f"ERROR network {type(e).__name__}"


def apply_thumb(st, channel, vid, dec, rec, dry=False):
    """Set (or refuse) the allowlisted thumbnail for a private video, record it, alert once on problems."""
    if dec["action"] == "refuse":
        rec["thumbnail_set"] = dict(result="refused", reason=dec["reason"], at=rz.iso())
        if not dry:
            rz.alert(st, "thumb_changed_needs_reapproval", f"{channel}:{rec.get('topic_id')}",
                     f"{rec.get('topic_id')} ({vid}): {dec['reason']}; NOT set. Owner must re-approve the thumbnail "
                     f"(update {thumb_allowlist_path(channel)}); the publish gate keeps it private until a thumb matches.",
                     severity="warn", repeat_hours=24 * 365, videoId=vid, file=dec.get("file")); st.save()
        return rec["thumbnail_set"]
    if dec["action"] != "set":
        rec["thumbnail_set"] = dict(result="skipped", reason=dec["reason"])
        return rec["thumbnail_set"]
    if dry:
        rec["thumbnail_set"] = dict(result="would set", file=dec["file"], sha256=dec["sha256"][:12])
        return rec["thumbnail_set"]
    res = set_allowlisted_thumb(rec["_at"], vid, dec)
    rec["thumbnail_set"] = dict(result=res, file=dec["file"], sha256=dec["sha256"], at=rz.iso(), approved_by=dec.get("approved_by"))
    if not res.startswith("ok"):
        code = res.split()[1] if len(res.split()) > 1 else ""
        kind = "thumb_set_quota" if code == "429" or "quota" in res.lower() or "ratelimit" in res.lower() else "thumb_set_failed"
        rz.alert(st, kind, f"{channel}:{vid}", f"{rec.get('topic_id')} ({vid}) thumbnails.set {res}; not retried. Video stays private; "
                 f"the gate publishes once a matching thumb is live (Studio upload of {dec['file']} also works).",
                 severity="error", repeat_hours=24 * 365, videoId=vid, studio_edit=f"https://studio.youtube.com/video/{vid}/edit"); st.save()
    return rec["thumbnail_set"]


def thumb_backfill(a):
    """Already-uploaded private videos whose topic is allowlisted and that never got a thumbnail_set attempt: set it ONCE."""
    st = rz.State(NAME + ("_dry" if a.dry_run else ""))
    p = profile(a.channel)
    d = rec_dir(a.channel)
    todo = []
    for f in sorted(os.listdir(d)):
        if not f.endswith(".json"):
            continue
        r = json.load(open(os.path.join(d, f), encoding="utf-8"))
        if r.get("video_id") and r.get("state") == "uploaded" and "thumbnail_set" not in r:
            dec = thumb_decision(p, a.channel, r.get("topic_id"))
            if dec["action"] != "skip":
                todo.append((r, dec))
    if not todo:
        print("thumb-backfill: nothing to do"); return 0
    at = None
    if not a.dry_run:
        at, _ = access_token(p); channel_guard(p, at)
    for r, dec in todo:
        if not a.dry_run:
            st_, _, v = http("GET", Y + "/videos?part=status&id=" + r["video_id"], at=at, ok=(200,))
            s = (v.get("items") or [{}])[0].get("status", {})
            if st_ != 200 or s.get("privacyStatus") != "private":
                print(r["topic_id"], r["video_id"], "skip: not private / not found"); continue
        r["_at"] = at
        res = apply_thumb(st, a.channel, r["video_id"], dec, r, dry=a.dry_run)
        r.pop("_at", None)
        if not a.dry_run:
            save_rec(r)
        print(r["topic_id"], r["video_id"], json.dumps(res, ensure_ascii=False))
    return 0



# ---------------- post-processing thumbnail re-set (hidden allowlist only) ----------------
RESET_MIN_AGE_S = 600
MANUAL_RESET_DONE = {"hs_004", "hs_009", "hs_010", "hs_011", "hs_012"}  # re-set by hand 2026-11-04 17:10-17:16 KST (app grid fix)


def thumb_reset_due(r, now=None):
    """-> (due, reason). Exactly once per video+sha, only after a successful first set and >=10 min since upload."""
    ts = r.get("thumbnail_set") or {}
    if not str(ts.get("result", "")).startswith("ok") or not ts.get("sha256"):
        return False, "no successful first set"
    done = r.get("thumbnail_reset") or {}
    if done.get("sha256") == ts["sha256"] and done.get("video_id") == r.get("video_id"):
        return False, "already re-set for this video+sha"
    up = ts.get("at") or r.get("uploaded_at")
    try:
        age = (now or time.time()) - dt.datetime.fromisoformat(up).timestamp()
    except (TypeError, ValueError):
        return False, "no upload time"
    if age < RESET_MIN_AGE_S:
        return False, "too soon after upload"
    return True, "due"


def processed(item):
    pd = (item or {}).get("processingDetails", {}).get("processingStatus")
    us = (item or {}).get("status", {}).get("uploadStatus")
    return pd == "succeeded" or us == "processed"


def thumb_reset(a):
    """Hidden only: once processing finished, re-send the allowlisted thumbnails.set ONCE per video+sha (first set during
    processing can stay a video frame in the app's Shorts grid). Same sha256 allowlist rules as apply_thumb."""
    p = profile(a.channel)
    if p.get("thumbnail_set") != "allowlist":
        print("thumb-reset: thumbnail_set disabled for channel"); return 0
    st = rz.State(NAME + ("_dry" if a.dry_run else ""))
    d = rec_dir(a.channel); at = None
    for f in sorted(os.listdir(d)):
        if not f.endswith(".json"):
            continue
        r = json.load(open(os.path.join(d, f), encoding="utf-8"))
        if not r.get("video_id") or r.get("state") != "uploaded":
            continue
        import rz_publish_hold as ph
        if ph.video_is_held(r["video_id"]):
            continue
        ts = r.get("thumbnail_set") or {}
        if r.get("topic_id") in MANUAL_RESET_DONE and "thumbnail_reset" not in r and ts.get("sha256"):
            r["thumbnail_reset"] = dict(result="manual", video_id=r["video_id"], sha256=ts["sha256"],
                                        at="2026-11-04T17:10/17:16+09:00", note="re-set manually; do not re-send")
            if not a.dry_run:
                save_rec(r)
            continue
        due, why = thumb_reset_due(r)
        if not due:
            continue
        dec = thumb_decision(p, a.channel, r.get("topic_id"))
        if dec["action"] != "set" or dec["sha256"] != ts["sha256"]:
            print(r.get("topic_id"), "skip:", dec.get("reason")); continue
        if at is None and not a.dry_run:
            at, _ = access_token(p); channel_guard(p, at)
        if not a.dry_run:
            sc, _, v = http("GET", Y + "/videos?part=status,processingDetails&id=" + r["video_id"], at=at, ok=(200,))
            if sc != 200 or not processed((v.get("items") or [None])[0]):
                print(r.get("topic_id"), "waiting: still processing"); continue
            res = set_allowlisted_thumb(at, r["video_id"], dec)
        else:
            res = "would re-set"
        r["thumbnail_reset"] = dict(result=res, video_id=r["video_id"], sha256=dec["sha256"], at=rz.iso())
        if not a.dry_run:
            save_rec(r)
            if not res.startswith("ok"):
                rz.alert(st, "thumb_reset_failed", f"{a.channel}:{r['video_id']}", f"{r.get('topic_id')} post-processing thumbnails.set {res}; not retried.",
                         severity="warn", repeat_hours=24 * 365, videoId=r["video_id"]); st.save()
        print(r.get("topic_id"), r["video_id"], res)
    return 0


# ---------------- read-only live thumbnail check ----------------
def _dhash(img, n=8):
    g = img.convert("L").resize((n + 1, n))
    px = list(g.get_flattened_data() if hasattr(g, "get_flattened_data") else g.getdata())
    return [px[r * (n + 1) + c] > px[r * (n + 1) + c + 1] for r in range(n) for c in range(n)]


def _pillar_crop(img):
    """YouTube serves a vertical Short's thumbnail as 16:9 with side bars: cut back the centre 9:16 strip."""
    w, h = img.size
    if h >= w:
        return img
    cw = round(h * 9 / 16)
    x = (w - cw) // 2
    return img.crop((x, 0, x + cw, h))


def thumb_distance(live_img, local_img):
    a, b = _dhash(_pillar_crop(live_img)), _dhash(_pillar_crop(local_img))
    return sum(x != y for x, y in zip(a, b))


THUMB_MATCH_MAX = 8   # measured 11/04: custom matches 0-4 bits, other designs / video frames 13+


def thumb_check(a):
    """READ-ONLY. Lists every upload on the channel and says whether its live thumbnail is our custom file."""
    import io as _io
    from PIL import Image
    p = profile(a.channel)
    at, _ = access_token(p); channel_guard(p, at)
    _, _, c = http("GET", Y + "/channels?part=contentDetails&mine=true", at=at, ok=(200,))
    up = c["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, tok = [], ""
    while True:
        _, _, r = http("GET", Y + f"/playlistItems?part=contentDetails&maxResults=50&playlistId={up}" + (f"&pageToken={tok}" if tok else ""), at=at, ok=(200,))
        ids += [i["contentDetails"]["videoId"] for i in r.get("items", [])]
        tok = r.get("nextPageToken")
        if not tok:
            break
    pub = p.get("publish_dir") or "/workspace/autonomous-media-pipeline/publish"
    root = os.path.dirname(pub)
    titles = {}
    for fn_ in sorted(os.listdir(pub)) if os.path.isdir(pub) else []:
        m = re.match(r"(hs_\d{3})\.json$", fn_)
        if not m:
            continue
        try:
            meta = json.load(open(os.path.join(pub, fn_), encoding="utf-8"))
        except ValueError:
            continue
        tid = m.group(1)
        cands = [os.path.join(root, "out", "thumbs", f"{tid}_final.jpg"), os.path.join(root, "out", "thumbs", f"{tid}_v5.jpg")]
        if meta.get("thumbnail_file"):
            cands.insert(0, _abs(pub, meta["thumbnail_file"], root))
        titles[(meta.get("title") or "").strip()] = (tid, [x for x in cands if x and os.path.isfile(x)])
    bad = 0
    for i in range(0, len(ids), 50):
        _, _, r = http("GET", Y + "/videos?part=snippet,status&id=" + ",".join(ids[i:i + 50]), at=at, ok=(200,))
        for v in r.get("items", []):
            sn, stt = v["snippet"], v["status"]
            tid, cands = titles.get(sn["title"].strip(), (None, []))
            th = sn.get("thumbnails", {})
            url = (th.get("maxres") or th.get("high") or {}).get("url")
            verdict = "no local thumb"
            if url and cands:
                live = Image.open(_io.BytesIO(urllib.request.urlopen(url, timeout=30).read()))
                best = min((thumb_distance(live, Image.open(f)), os.path.basename(f)) for f in cands)
                verdict = (f"custom OK ({best[1]}, d={best[0]})" if best[0] <= THUMB_MATCH_MAX
                           else f"NOT CUSTOM (closest {best[1]} d={best[0]})")
                bad += best[0] > THUMB_MATCH_MAX
            print(v["id"], tid or "?", stt["privacyStatus"], stt.get("publishAt") or "-", verdict)
    return 1 if bad else 0


# ---------------- records ----------------
def rec_dir(channel):
    d = os.path.join(UPLOADS, channel)
    os.makedirs(d, exist_ok=True)
    return d


def existing(channel, vsha, topic_id):
    d = rec_dir(channel)
    for f in os.listdir(d):
        if not f.endswith(".json"):
            continue
        try:
            r = json.load(open(os.path.join(d, f), encoding="utf-8"))
        except ValueError:
            continue
        if r.get("state") == "superseded":   # replaced by a re-upload (rz_ggt release); video kept private, never re-used
            continue
        if r.get("video_sha256") == vsha or (topic_id and r.get("topic_id") == topic_id):
            return r
    return None


def save_rec(r):
    rz.atomic_write_json(os.path.join(rec_dir(r["channel"]), r["video_sha256"] + ".json"), r)


# ---------------- upload ----------------
def insert_query(body, steps):
    q = "?uploadType=resumable&part=" + ",".join(k for k in ("snippet", "status", "localizations") if k in body)
    if "notifySubscribers" in steps:
        q += "&notifySubscribers=" + ("true" if steps["notifySubscribers"] else "false")
    return q


def resumable(at, body, video, rec, steps=None):
    size = os.path.getsize(video)
    st, h, r = http("POST", UP + insert_query(body, steps or {}),
                    body=body, at=at, headers={"X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)}, ok=(200,))
    loc = h.get("Location") or h.get("location")
    if st != 200 or not loc:
        raise Refuse(5, f"upload session init failed: HTTP {st} {str(r)[:200]}")
    rec.update(state="uploading", session_started=rz.iso()); save_rec(rec)  # from here on a failure = uncertain
    off = 0
    with open(video, "rb") as f:
        for _ in range(10000):
            f.seek(off)
            chunk = f.read(CHUNK)
            end = off + len(chunk) - 1
            try:
                st, h, r = http("PUT", loc, raw=chunk, at=at, headers={"Content-Range": f"bytes {off}-{end}/{size}"}, ok=(200, 201, 308))
            except Refuse:
                st, h, r = http("PUT", loc, raw=b"", at=at, headers={"Content-Range": f"bytes */{size}"}, ok=(200, 201, 308))
            if st in (200, 201):
                return r
            if st != 308:
                raise Refuse(6, f"chunk upload HTTP {st} {str(r)[:200]}")
            rng = h.get("Range") or h.get("range")
            off = int(rng.split("-")[1]) + 1 if rng else 0
    raise Refuse(6, "upload did not finish")


def run_post_steps(at, vid, body, steps, rec):
    """Same order as upload_one_v14: captions, playlist, (first comment queued by caller), status re-apply.
    Each step is best-effort: a failure is recorded + alerted, never retried blindly (no duplicates)."""
    out = {}
    if "captions" in steps:
        c = steps["captions"]
        bd = "rzcap" + hashlib.sha1(vid.encode()).hexdigest()[:16]
        payload = (f"--{bd}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode()
                   + json.dumps({"snippet": dict(c["snippet"], videoId=vid)}).encode()
                   + f"\r\n--{bd}\r\nContent-Type: application/x-subrip\r\n\r\n".encode()
                   + open(c["file"], "rb").read() + f"\r\n--{bd}--\r\n".encode())
        st, _, r = http("POST", "https://www.googleapis.com/upload/youtube/v3/captions?uploadType=multipart&part=snippet", raw=payload,
                        at=at, headers={"Content-Type": f"multipart/related; boundary={bd}"}, tries=1, ok=(200,))
        out["captions"] = r.get("id") if st == 200 else f"ERROR {st} {str(r)[:150]}"
    if "playlist" in steps:
        sn = {"playlistId": steps["playlist"]["playlistId"], "resourceId": {"kind": "youtube#video", "videoId": vid}}
        if "position" in steps["playlist"]:
            sn["position"] = steps["playlist"]["position"]
        st, _, r = http("POST", Y + "/playlistItems?part=snippet", body={"snippet": sn}, at=at, tries=1, ok=(200,))
        out["playlist"] = r.get("id") if st == 200 else f"ERROR {st} {str(r)[:150]}"
    if steps.get("reapply_status"):
        sys.path.insert(0, GATE_LIB)
        import fc_publish_queue as pq
        s2 = pq.post_upload_status(dict(body["status"]), vid)   # private / no publishAt while queued; never undoes a gate flip
        s2["containsSyntheticMedia"] = True
        st, _, r = http("PUT", Y + "/videos?part=status", body={"id": vid, "status": s2}, at=at, tries=2, ok=(200,))
        out["reapply_status"] = ("ok synthetic=" + str(r.get("status", {}).get("containsSyntheticMedia"))) if st == 200 else f"ERROR {st} {str(r)[:150]}"
    rec["post_steps"] = out
    return out


def register_gate(vid, meta_path, meta, channel, pa, pv, thumb, status):
    sys.path.insert(0, GATE_LIB)
    import fc_publish_queue as pq
    return pq.register(vid, meta_path, meta, uploaded_status=status, publishAt=pa, privacy=None if pa else pv, thumb=thumb,
                       channel=channel)


def upload(a):
    st = rz.State(NAME + ("_dry" if a.dry_run else ""))
    p = profile(a.channel)
    meta_path = os.path.abspath(a.meta)
    meta_dir = os.path.dirname(meta_path)
    meta = json.load(open(meta_path, encoding="utf-8"))
    video = os.path.abspath(a.video or _abs(meta_dir, meta.get("file"), p.get("repo")) or "")
    if not os.path.isfile(video):
        raise Refuse(2, f"video not found: {video}", key="video")
    vsha = sha256(video)
    topic_id = topic_of(meta, meta_path)
    try:
        prev = existing(a.channel, vsha, topic_id)
        if prev:
            raise Refuse(0 if prev.get("video_id") else 6,
                         f"already {'uploaded as ' + prev['video_id'] if prev.get('video_id') else 'attempted (' + prev.get('state', '?') + ')'}"
                         f" for this video/topic -> not uploading again ({prev.get('video_sha256', '')[:12]}, topic {prev.get('topic_id')})", key=f"dup:{vsha[:16]}")
        if meta.get("doNotUpload"):
            raise Refuse(2, "meta.doNotUpload is true: " + str(meta.get("doNotUploadReason", ""))[:150], key=f"dnu:{topic_id}")
        appr = check_approval(a.channel, topic_id, meta)
        qc = check_qc(video, vsha, meta, meta_dir, a.qc)
        thumb = _abs(meta_dir, meta.get("thumbnail_file"), p.get("repo")) or (os.path.abspath(a.thumb) if getattr(a, "thumb", None) else None)
        if not thumb or not os.path.exists(thumb):
            raise Refuse(2, f"local thumbnail missing ({thumb}); the publish gate needs it", key=f"thumb:{topic_id}")
        tdec = thumb_decision(p, a.channel, topic_id)
        if getattr(a, "publish_at", None) and not (meta.get("publishAt") or meta.get("publish_at_kst")):
            # GGT: meta has no publishAt; the caller passes the topic approval's planned slot (meta wins when it has one)
            meta = dict(meta, publishAt=a.publish_at)
        pa, pv = intended(meta)
        import rz_cadence
        bad = rz_cadence.check(a.channel, pa, topic_id) if pa else None
        if bad:
            raise Refuse(2, bad + " - fix publishAt/publish_at_kst in meta (no question needed: use the next free slot)", key=f"cadence:{topic_id}")
        body = build_body(p, meta)
        steps = post_steps(p, meta, meta_dir, meta_path)
        warns = validate_extra(p, meta, body, steps)
        at, scopes = access_token(p)
        channel_guard(p, at)
        if not any(s in scopes for s in WRITE_SCOPES):
            raise Refuse(2, f"{a.channel} token has no youtube/youtube.force-ssl scope: the gate could not publish it later. "
                            f"Re-auth with youtube.force-ssl first.", key="scope")
    except Refuse as e:
        if e.code != 0 and not a.dry_run:
            rz.alert(st, "upload_refused", f"{a.channel}:{e.key or vsha[:16]}", f"{a.channel} {os.path.basename(meta_path)}: {e}",
                     severity="error" if e.code in (4, 6) else "warn", repeat_hours=24 * 365, meta=meta_path, video=video)
            st.save()
        raise
    plan = dict(channel=a.channel, channel_id=p["channel_id"], topic=appr.get("topic"), topic_id=topic_id,
                approved_by=appr["approved_by"], qc=qc, thumb=thumb, intended_publishAt=pa, intended_privacy=pv,
                upload_status=body["status"], parts=list(body), localizations=len(body.get("localizations", {})),
                post_steps={k: (v if k != "first_comment" else "queued") for k, v in steps.items()}, warnings=warns,
                thumbnail_set={k: tdec.get(k) for k in ("action", "reason", "file")})
    if a.dry_run:
        print(json.dumps(dict(plan, dry_run=True), ensure_ascii=False, indent=1))
        print("DRY RUN ok (channel verified, approval + QC + thumbnail ok; nothing uploaded)")
        return 0
    rec = dict(channel=a.channel, video_sha256=vsha, topic_id=topic_id, meta=meta_path, video=video, state="claimed",
               claimed_at=rz.iso(), approval=appr["file"], qc=qc, intended_publishAt=pa, intended_privacy=pv)
    save_rec(rec)
    try:
        v = resumable(at, body, video, rec, steps)
    except Refuse as e:
        rec.update(state="failed" if rec["state"] == "claimed" else "uncertain", error=str(e)[:300]); save_rec(rec)
        if rec["state"] == "failed":
            os.replace(os.path.join(rec_dir(a.channel), vsha + ".json"), os.path.join(rec_dir(a.channel), vsha + f".failed_{int(time.time())}.log"))
        rz.alert(st, "upload_failed", f"{a.channel}:{vsha[:16]}", f"{a.channel} {meta['title'][:60]}: {e} (state {rec['state']})",
                 severity="error", repeat_hours=24 * 365, meta=meta_path); st.save()
        raise
    vid = v["id"]
    rec.update(state="uploaded", video_id=vid, url=f"https://youtube.com/shorts/{vid}", uploaded_at=rz.iso(),
               uploaded_status=v.get("status", {}).get("privacyStatus"))
    save_rec(rec)
    if tdec["action"] != "skip":   # hidden allowlist: set the approved thumb while still private, before the gate sees it
        rec["_at"] = at
        try:
            apply_thumb(st, a.channel, vid, tdec, rec)
        except Exception as ex:  # noqa: BLE001  never let the thumb step stop gate registration
            rec["thumbnail_set"] = dict(result=f"ERROR {type(ex).__name__}: {str(ex)[:150]}", at=rz.iso())
            rz.alert(st, "thumb_set_failed", f"{a.channel}:{vid}", f"{vid} thumbnail step crashed: {rec['thumbnail_set']['result']}; not retried",
                     severity="error", repeat_hours=24 * 365); st.save()
        finally:
            rec.pop("_at", None)
        if str(rec["thumbnail_set"].get("result", "")).startswith("ok"):
            thumb = tdec["file"]   # the gate must compare against exactly the file that was set
        save_rec(rec)
    elif p.get("thumbnail_set") == "allowlist":
        rec["thumbnail_set"] = dict(result="skipped", reason=tdec["reason"]); save_rec(rec)
    try:
        register_gate(vid, meta_path, meta, a.channel, pa, pv, thumb, rec["uploaded_status"])
        rec["gate"] = "registered"
    except Exception as ex:  # noqa: BLE001
        rec["gate"] = f"REGISTER FAILED {type(ex).__name__}: {str(ex)[:150]}"
        rz.alert(st, "gate_register_failed", vid, f"{vid} is private and NOT in the publish queue: {rec['gate']}", severity="error",
                 repeat_hours=24 * 365); st.save()
    try:
        ps = run_post_steps(at, vid, body, steps, rec)
    except Refuse as e:
        ps = {"error": str(e)[:200]}
        rec["post_steps"] = ps
    bad = {k: v for k, v in ps.items() if not v or str(v).startswith("ERROR") or k == "error"}
    if bad:
        rz.alert(st, "upload_poststep_failed", f"{a.channel}:{vid}", f"{vid} uploaded but post-steps failed: {json.dumps(bad)[:300]}",
                 severity="warn", repeat_hours=24 * 365); st.save()
    if "first_comment" in steps:
        import fcntl
        with open(os.path.join(ROOT, "locks", "pending_comments.write.lock"), "a+") as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            try:
                pc = json.load(open(p["pending_comments"], encoding="utf-8"))
            except (OSError, ValueError):
                pc = []
            if not any(x.get("videoId") == vid for x in pc):
                pc.append(dict(videoId=vid, ep=topic_id, title=meta["title"], status="private", publishAt=pa, comment=meta["firstComment"]))
                rz.atomic_write_json(p["pending_comments"], pc)
        rec["first_comment"] = "queued"
    save_rec(rec)
    print(json.dumps(dict(video_id=vid, url=rec["url"], state="uploaded private", gate=rec["gate"], thumbnail_set=rec.get("thumbnail_set"),
                          intended_publishAt=pa,
                          intended_privacy=pv, post_steps=rec.get("post_steps"), warnings=warns), ensure_ascii=False))
    return 0


# ---------------- diff: new request vs old uploader vs live reference (read-only) ----------------
OLD_GLOBEFLIP_PLAYLIST = "PLPieavUuLBEo"
LANG_ALIAS = {"iw": "he"}


def old_requests(channel, p, meta, meta_dir, pa):
    """What the pre-routinizer uploader sent for this meta (models taken line-by-line from the scripts)."""
    if channel == "hidden":
        sys.path.insert(0, os.path.join(p.get("repo", "/workspace/autonomous-media-pipeline"), "tools"))
        import youtube_upload as old  # tools/youtube_upload.py, imported (not copied), so drift shows up here
        body = old.build_body(meta, pa)
        steps = {"reapply_status": True}
        if meta.get("captions_srt"):
            steps["captions"] = {"file": _abs(meta_dir, meta["captions_srt"], p.get("repo")),
                                 "snippet": {"language": meta.get("defaultLanguage", "en"), "name": "English", "isDraft": False}}
        return "tools/youtube_upload.py build_body()", body, steps
    # globeflip: country/upload/upload_one_v14.py (also replace_batch4_v14 / upload_batch4)
    slug = os.path.basename(meta_dir.rstrip("/"))
    body = {"snippet": {"title": meta["title"], "description": meta["description"], "tags": meta["tags"], "categoryId": "27",
                        "defaultLanguage": "en", "defaultAudioLanguage": "en"},
            "status": {"privacyStatus": "private", "publishAt": pa, "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True,
                       "embeddable": True, "publicStatsViewable": True, "license": "youtube"},
            "localizations": meta.get("localizations", {})}
    steps = {"reapply_status": True, "playlist": {"playlistId": meta.get("playlistId") or OLD_GLOBEFLIP_PLAYLIST}}
    srt = f"/workspace/next6/eng_test/country/upload/{slug}.en.srt"
    if os.path.exists(srt):
        steps["captions"] = {"file": srt, "snippet": {"language": "en", "name": "English", "isDraft": False}}
    if meta.get("firstComment"):
        steps["first_comment"] = {"queue": p.get("pending_comments"), "comment": meta["firstComment"]}
    return "country/upload/upload_one_v14.py", body, steps


def live_reference(p, at, vid):
    def get(path, **q):
        st, _, r = http("GET", Y + path + "?" + urllib.parse.urlencode(q), at=at, ok=(200,))
        if st != 200:
            raise Refuse(5, f"GET {path} HTTP {st}")
        return r
    items = get("/videos", part="snippet,status,localizations,recordingDetails", id=vid).get("items", [])
    if not items:
        raise Refuse(2, f"reference video {vid} not found on this channel")
    v = items[0]
    caps = [c["snippet"] for c in get("/captions", part="snippet", videoId=vid).get("items", []) if c["snippet"].get("trackKind") != "asr"]
    pls = []
    for pl in get("/playlists", part="snippet", mine="true", maxResults=50).get("items", []):
        if get("/playlistItems", part="id", playlistId=pl["id"], videoId=vid).get("items"):
            pls.append(pl["id"])
    comment = None
    if v["status"].get("privacyStatus") == "public":
        st, _, r = http("GET", Y + "/commentThreads?" + urllib.parse.urlencode(dict(part="snippet", videoId=vid, maxResults=100)), at=at, ok=(200,))
        for t in r.get("items", []) if st == 200 else []:
            tl = t["snippet"]["topLevelComment"]["snippet"]
            if tl.get("authorChannelId", {}).get("value") == p["channel_id"]:
                comment = tl.get("textOriginal")
    return v, caps, pls, comment


def _norm_caption(steps):
    c = steps.get("captions")
    return None if not c else {k: c["snippet"][k] for k in ("language", "name")}


def diff(a):
    p = profile(a.channel)
    meta_path = os.path.abspath(a.meta)
    meta_dir = os.path.dirname(meta_path)
    meta = json.load(open(meta_path, encoding="utf-8"))
    pa, pv = intended(meta) if (meta.get("publishAt") or meta.get("publish_at_kst") or meta.get("privacyStatus")) else (None, None)
    new = build_body(p, meta)
    nsteps = post_steps(p, meta, meta_dir, meta_path)
    old_name, old, osteps = old_requests(a.channel, p, meta, meta_dir, pa)
    live, lcaps, lpls, lcomment = (None, [], [], None)
    if a.video_id:
        at, _ = access_token(p)
        channel_guard(p, at)
        live, lcaps, lpls, lcomment = live_reference(p, at, a.video_id)
    auto = set(p.get("auto_dub_languages") or [])
    rows, flagged = [], 0

    def row(field, n, o, lv, intended_diff=None, live_na=False, live_ok=None):
        nonlocal flagged
        eq_old = n == o
        eq_live = True if (live is None or live_na) else (live_ok if live_ok is not None else n == lv)
        if intended_diff:
            tag = "INTENDED (" + intended_diff + ")"
        elif eq_old and eq_live:
            tag = "same"
        else:
            tag = "DIFF " + ("old " if not eq_old else "") + ("live" if not eq_live else "")
            flagged += 1
        sh = lambda x: (json.dumps(x, ensure_ascii=False)[:70] if not isinstance(x, str) else x.replace("\n", " ")[:70])
        rows.append((field, tag, sh(n), sh(o), "n/a (API write-only)" if live_na else ("-" if live is None else sh(lv))))

    for k in ("title", "description", "categoryId", "defaultLanguage", "defaultAudioLanguage"):
        row("snippet." + k, new["snippet"].get(k), old["snippet"].get(k), (live or {}).get("snippet", {}).get(k))
    lt = (live or {}).get("snippet", {}).get("tags", [])
    row("snippet.tags (YouTube reorders)", new["snippet"].get("tags"), old["snippet"].get("tags"), lt,
        live_ok=sorted(new["snippet"].get("tags", [])) == sorted(lt))
    ls = (live or {}).get("status", {})
    row("status.privacyStatus", new["status"]["privacyStatus"], old["status"]["privacyStatus"], ls.get("privacyStatus"),
        intended_diff=f"private-first; gate sets {'private+publishAt' if pa else (pv or 'the intended state')} after thumbnail check")
    row("status.publishAt", new["status"].get("publishAt"), old["status"].get("publishAt"), ls.get("publishAt"),
        intended_diff=f"deferred to gate: {pa or 'n/a'}")
    for k in ("selfDeclaredMadeForKids", "embeddable", "publicStatsViewable", "license"):
        row("status." + k, new["status"].get(k), old["status"].get(k), ls.get(k))
    row("status.containsSyntheticMedia", new["status"].get("containsSyntheticMedia"), old["status"].get("containsSyntheticMedia"), None, live_na=True)
    nl, ol = new.get("localizations", {}), old.get("localizations", {})
    ll = {LANG_ALIAS.get(k, k): v for k, v in ((live or {}).get("localizations", {})).items()}   # YouTube stores he as iw
    extra_live = sorted(set(ll) - set(nl))
    row("localizations (keys)", sorted(nl), sorted(ol), sorted(ll),
        live_ok=(set(nl) <= set(ll) and set(extra_live) <= auto))
    row("localizations (title+desc)", len(nl), len(ol), len(ll),
        live_ok=all(ll.get(k, {}).get("title") == v.get("title") and (ll.get(k, {}).get("description") or "") == (v.get("description") or "")
                    for k, v in nl.items()))
    row("notifySubscribers", nsteps.get("notifySubscribers", "default(true)"), osteps.get("notifySubscribers", "default(true)"), None, live_na=True)
    row("post: status re-apply (synthetic)", bool(nsteps.get("reapply_status")), bool(osteps.get("reapply_status")), None, live_na=True)
    row("post: captions", _norm_caption(nsteps), _norm_caption(osteps),
        [{k: c[k] for k in ("language", "name")} for c in lcaps], live_ok=(_norm_caption(nsteps) in [{k: c[k] for k in ("language", "name")} for c in lcaps]) if nsteps.get("captions") else not lcaps)
    npl = nsteps.get("playlist", {}).get("playlistId"); opl = osteps.get("playlist", {}).get("playlistId")
    row("post: playlist", npl, opl, lpls, live_ok=(npl in lpls) if npl else not lpls)
    nc = nsteps.get("first_comment", {}).get("comment"); oc = osteps.get("first_comment", {}).get("comment")
    row("post: first comment", nc, oc, lcomment, live_na=(live is not None and live["status"].get("privacyStatus") != "public"),
        live_ok=(lcomment == nc) if nc else True)
    print(f"diff {a.channel} {meta_path}\n  old = {old_name}\n  live = {a.video_id or '-'}" +
          (f" (live-only localizations = YouTube auto-dub: {extra_live})" if extra_live else ""))
    w = [max(len(r[i]) for r in rows) for i in range(2)]
    print(f"  {'field'.ljust(w[0])}  {'result'.ljust(w[1])}  new | old | live")
    for r in rows:
        print(f"  {r[0].ljust(w[0])}  {r[1].ljust(w[1])}  {r[2]} | {r[3]} | {r[4]}")
    print(f"  => {'CLEAN (only intended private-first / deferred publishAt)' if not flagged else str(flagged) + ' field(s) differ'}")
    return 0 if not flagged else 1


def approve_topic(a):
    profile(a.channel)
    d = os.path.join(APPROVALS, a.channel)
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, f"{a.topic_id}.approved.json")
    if os.path.exists(path):
        print("already approved:", path); return 0
    rz.atomic_write_json(path, dict(channel=a.channel, topic_id=a.topic_id, topic=a.topic, approved_by=a.by,
                                    approved_at=rz.iso(), approved_msg=a.msg))
    print("approved:", path); return 0


def status(a):
    d = rec_dir(a.channel)
    for f in sorted(os.listdir(d)):
        if f.endswith(".json"):
            r = json.load(open(os.path.join(d, f), encoding="utf-8"))
            if not a.topic_id or r.get("topic_id") == a.topic_id:
                print(r.get("topic_id"), r.get("state"), r.get("video_id"), r.get("intended_publishAt") or r.get("intended_privacy"), r.get("gate"))
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    u = sub.add_parser("upload"); u.add_argument("--channel", required=True); u.add_argument("--meta", required=True)
    u.add_argument("--video"); u.add_argument("--qc"); u.add_argument("--dry-run", action="store_true")
    u.add_argument("--thumb", help="local cover for the publish gate when meta has no thumbnail_file (GGT hero frame); never thumbnails.set unless the channel allowlist says so")
    u.add_argument("--publish-at", help="intended publishAt (UTC Z) when meta has none (GGT: approval planned_slot_kst)")
    t = sub.add_parser("approve-topic"); t.add_argument("--channel", required=True); t.add_argument("--topic-id", required=True)
    t.add_argument("--topic", required=True); t.add_argument("--by", required=True); t.add_argument("--msg", required=True)
    s = sub.add_parser("status"); s.add_argument("--channel", required=True); s.add_argument("--topic-id")
    d = sub.add_parser("diff"); d.add_argument("--channel", required=True); d.add_argument("--meta", required=True)
    d.add_argument("--video-id", help="live reference video (read-only videos/captions/playlistItems/commentThreads.list)")
    b = sub.add_parser("thumb-backfill"); b.add_argument("--channel", required=True); b.add_argument("--dry-run", action="store_true")
    r_ = sub.add_parser("thumb-reset"); r_.add_argument("--channel", required=True); r_.add_argument("--dry-run", action="store_true")
    k = sub.add_parser("thumb-check"); k.add_argument("--channel", required=True)
    a = ap.parse_args()
    try:
        sys.exit({"upload": upload, "approve-topic": approve_topic, "status": status, "diff": diff, "thumb-backfill": thumb_backfill, "thumb-check": thumb_check, "thumb-reset": thumb_reset}[a.cmd](a))
    except Refuse as e:
        print(("OK (nothing to do): " if e.code == 0 else "REFUSED: ") + str(e), file=sys.stderr)
        sys.exit(e.code)


if __name__ == "__main__":
    main()
