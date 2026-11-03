#!/usr/bin/env python3
"""Unified YouTube uploader for all channels (routinizer-owned, stdlib only, no xAI, never thumbnails.set).

  rz_youtube_upload.py upload --channel globeflip|hidden --meta META.json --video VIDEO.mp4 [--qc QC.json] [--dry-run]
  rz_youtube_upload.py approve-topic --channel C --topic-id ID --topic "..." --by "중현 님" --msg "<chat msg id / quote>"
  rz_youtube_upload.py status --channel C [--topic-id ID]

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


def _abs(base, p):
    return p if not p or os.path.isabs(p) else os.path.join(base, p)


def check_approval(channel, topic_id):
    if not topic_id:
        raise Refuse(2, "meta.json has no topic_id (topic approval required)", key="no_topic_id")
    path = os.path.join(APPROVALS, channel, f"{topic_id}.approved.json")
    try:
        a = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        raise Refuse(2, f"no topic approval {path}", key=f"topic:{topic_id}")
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


def build_body(p, meta):
    desc = meta.get("description") or ""
    errs = []
    if not meta.get("title") or len(meta["title"]) > 100:
        errs.append("title missing or > 100 chars")
    if "http" in desc.lower():
        errs.append("URL in description")
    n = sum(1 for w in desc.split() if w.startswith("#"))
    lo, hi = p.get("hashtags", [3, 5])
    if not lo <= n <= hi:
        errs.append(f"{n} hashtags in description (channel rule {lo}-{hi})")
    if errs:
        raise Refuse(2, "metadata invalid: " + "; ".join(errs), key="meta")
    snip = {"title": meta["title"], "description": desc, "tags": meta.get("tags", []),
            "categoryId": str(meta.get("categoryId", p["categoryId"])),
            "defaultLanguage": meta.get("defaultLanguage", p["lang"]), "defaultAudioLanguage": meta.get("defaultAudioLanguage", p["lang"])}
    body = {"snippet": snip,
            "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True,
                       "embeddable": True, "publicStatsViewable": True, "license": "youtube"}}
    if meta.get("localizations"):
        body["localizations"] = meta["localizations"]
    return body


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
        if r.get("video_sha256") == vsha or (topic_id and r.get("topic_id") == topic_id):
            return r
    return None


def save_rec(r):
    rz.atomic_write_json(os.path.join(rec_dir(r["channel"]), r["video_sha256"] + ".json"), r)


# ---------------- upload ----------------
def resumable(at, body, video, rec):
    size = os.path.getsize(video)
    st, h, r = http("POST", UP + "?uploadType=resumable&part=" + ",".join(k for k in ("snippet", "status", "localizations") if k in body),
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
    video = os.path.abspath(a.video or _abs(meta_dir, meta.get("file")) or "")
    if not os.path.isfile(video):
        raise Refuse(2, f"video not found: {video}", key="video")
    vsha = sha256(video)
    topic_id = meta.get("topic_id")
    try:
        prev = existing(a.channel, vsha, topic_id)
        if prev:
            raise Refuse(0 if prev.get("video_id") else 6,
                         f"already {'uploaded as ' + prev['video_id'] if prev.get('video_id') else 'attempted (' + prev.get('state', '?') + ')'}"
                         f" for this video/topic -> not uploading again ({prev.get('video_sha256', '')[:12]}, topic {prev.get('topic_id')})", key=f"dup:{vsha[:16]}")
        appr = check_approval(a.channel, topic_id)
        qc = check_qc(video, vsha, meta, meta_dir, a.qc)
        thumb = _abs(meta_dir, meta.get("thumbnail_file"))
        if not thumb or not os.path.exists(thumb):
            raise Refuse(2, f"local thumbnail missing ({thumb}); the publish gate needs it", key=f"thumb:{topic_id}")
        pa, pv = intended(meta)
        body = build_body(p, meta)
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
                upload_status=body["status"], parts=list(body), localizations=len(body.get("localizations", {})))
    if a.dry_run:
        print(json.dumps(dict(plan, dry_run=True), ensure_ascii=False, indent=1))
        print("DRY RUN ok (channel verified, approval + QC + thumbnail ok; nothing uploaded)")
        return 0
    rec = dict(channel=a.channel, video_sha256=vsha, topic_id=topic_id, meta=meta_path, video=video, state="claimed",
               claimed_at=rz.iso(), approval=appr["file"], qc=qc, intended_publishAt=pa, intended_privacy=pv)
    save_rec(rec)
    try:
        v = resumable(at, body, video, rec)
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
    try:
        register_gate(vid, meta_path, meta, a.channel, pa, pv, thumb, rec["uploaded_status"])
        rec["gate"] = "registered"
    except Exception as ex:  # noqa: BLE001
        rec["gate"] = f"REGISTER FAILED {type(ex).__name__}: {str(ex)[:150]}"
        rz.alert(st, "gate_register_failed", vid, f"{vid} is private and NOT in the publish queue: {rec['gate']}", severity="error",
                 repeat_hours=24 * 365); st.save()
    if p.get("pending_comments") and meta.get("firstComment"):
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
    print(json.dumps(dict(video_id=vid, url=rec["url"], state="uploaded private", gate=rec["gate"], intended_publishAt=pa,
                          intended_privacy=pv), ensure_ascii=False))
    return 0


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
    t = sub.add_parser("approve-topic"); t.add_argument("--channel", required=True); t.add_argument("--topic-id", required=True)
    t.add_argument("--topic", required=True); t.add_argument("--by", required=True); t.add_argument("--msg", required=True)
    s = sub.add_parser("status"); s.add_argument("--channel", required=True); s.add_argument("--topic-id")
    a = ap.parse_args()
    try:
        sys.exit({"upload": upload, "approve-topic": approve_topic, "status": status}[a.cmd](a))
    except Refuse as e:
        print(("OK (nothing to do): " if e.code == 0 else "REFUSED: ") + str(e), file=sys.stderr)
        sys.exit(e.code)


if __name__ == "__main__":
    main()
