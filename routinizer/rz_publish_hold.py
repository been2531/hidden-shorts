#!/usr/bin/env python3
"""Per-video / per-topic publish hold (Hidden caption revision hold, reusable).

state/publish_hold.json:
  topics.<id>     hold the episode until a new READY revision is uploaded (then released)
  video_ids.<id>  permanent (or until) hold: never schedule, publish, or thumbnails.set this videoId

Old private videos are never deleted. A new READY revision of a held topic is uploaded as a new
private video; the old videoId stays on permanent hold and its upload record is marked superseded.
"""
from __future__ import annotations

import hashlib, json, os, sys, time
import rz_common as rz

NAME = "rz_publish_hold"
HS = os.environ.get("HS_REPO", "/workspace/autonomous-media-pipeline")
FLIPPED = ("scheduled", "published", "done_external", "flip_uncertain", "flipping")


def hold_path():
    return os.path.join(rz.ROOT, "state", "publish_hold.json")


def _j(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return None


def load():
    d = _j(hold_path()) or {}
    d.setdefault("topics", {})
    d.setdefault("video_ids", {})
    return d


def save(d):
    rz.atomic_write_json(hold_path(), d)


def _vid_active(h, now=None):
    if not h:
        return False
    if h.get("permanent"):
        return True
    try:
        return float(h.get("until") or 0) > (now or time.time())
    except (TypeError, ValueError):
        return True


def video_is_held(vid, data=None, now=None):
    """True if this videoId must never be scheduled or published."""
    if not vid:
        return False
    return _vid_active((data or load())["video_ids"].get(vid), now)


def topic_is_held(tid, channel="hidden", data=None):
    """True while the topic is waiting for a new READY revision (released after that upload)."""
    h = (data or load())["topics"].get(tid) or {}
    return bool(h) and h.get("channel", "hidden") == channel


def place_topic_hold(tid, video_ids, reason, channel="hidden", slot_kst=None):
    d = load()
    vids = [v for v in (video_ids or []) if v]
    d["topics"][tid] = dict(channel=channel, reason=reason, set_at=rz.iso(),
                            release_on_new_revision=True, old_video_ids=vids)
    if slot_kst:
        d["topics"][tid]["slot_kst"] = slot_kst
    for vid in vids:
        d["video_ids"][vid] = dict(channel=channel, topic_id=tid, permanent=True,
                                   reason=reason, set_at=rz.iso())
    save(d)
    return d


def add_permanent_video_hold(vid, tid, reason, channel="hidden"):
    if not vid:
        return
    d = load()
    d["video_ids"][vid] = dict(channel=channel, topic_id=tid, permanent=True,
                               reason=reason, set_at=rz.iso())
    t = d["topics"].setdefault(tid, dict(channel=channel, reason=reason, set_at=rz.iso(),
                                         release_on_new_revision=True, old_video_ids=[]))
    if vid not in (t.get("old_video_ids") or []):
        t.setdefault("old_video_ids", []).append(vid)
    save(d)


def release_topic_hold(tid, channel="hidden"):
    """Drop the topic hold only. Permanent video_ids stays."""
    d = load()
    h = d["topics"].get(tid)
    if h and h.get("channel", "hidden") == channel:
        d["topics"].pop(tid, None)
        save(d)
        return True
    return False


def clear_topic_pause(tid, channel="hidden"):
    """Drop only topics.<tid>.paused. The topic hold itself stays so a newer mp4 can revision-upload."""
    d = load()
    t = d["topics"].get(tid) or {}
    if not t or t.get("channel", "hidden") != channel or not t.get("paused"):
        return False
    t.pop("paused", None)
    t.pop("paused_reason", None)
    t.pop("paused_at", None)
    t["pause_cleared_at"] = rz.iso()
    d["topics"][tid] = t
    save(d)
    return True


def after_revision_uploaded(tid, new_video_id, channel="hidden"):
    """Release the topic hold so the new private video can take the normal slot schedule.
    The new videoId is never added to the permanent hold; old ids stay."""
    d = load()
    if not topic_is_held(tid, channel, d):
        return False
    if new_video_id:
        d["video_ids"].pop(new_video_id, None)
    d["topics"].pop(tid, None)
    save(d)
    return True


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _ts(s):
    t = rz.parse_time(s) if s else None
    return t.timestamp() if t else 0


def newer_revision(mp4, rec):
    """True when mp4 is a different sha than the uploaded record and is newer than uploaded_at."""
    if not rec or not rec.get("video_sha256") or not mp4 or not os.path.isfile(mp4):
        return False
    try:
        cur = sha256(mp4)
    except OSError:
        return False
    if cur == rec.get("video_sha256"):
        return False
    up = _ts(rec.get("uploaded_at"))
    try:
        mt = os.path.getmtime(mp4)
    except OSError:
        return False
    return (not up) or mt > up


def hidden_upload_action(tid, mp4, rec, upload_json_exists=False, channel="hidden"):
    """Decide auto-upload for a Hidden topic. -> (action, reason)
    action: skip | upload | revision_upload
    """
    held = topic_is_held(tid, channel)
    t = (load().get("topics") or {}).get(tid) or {}
    if held and t.get("paused"):
        return "skip", "paused: rejected revision; waiting for owner bot to clear the pause"
    newer = newer_revision(mp4, rec)
    if held and rec and not newer:
        return "skip", "revision hold (waiting for new READY storyboard/mp4)"
    if rec and not newer:
        return "skip", f"already uploaded {rec.get('video_id')}"
    if upload_json_exists and not (held and newer):
        return "skip", "already uploaded"
    if held and newer:
        return "revision_upload", "new READY revision of a held episode"
    return "upload", "ready"


def _gate_update(vid, **kw):
    lib = os.environ.get("RZ_GATE_LIB", "/home/box/routinizer/repos/flipcut-archive-routinizer/routinizer")
    if lib not in sys.path:
        sys.path.insert(0, lib)
    import fc_publish_queue as pq
    with pq.Locked() as q:
        if vid in q["items"]:
            q["items"][vid].update(kw)


def _current_records(tid, ch="hidden"):
    import glob
    out = []
    for p in glob.glob(os.path.join(rz.ROOT, "uploads", ch, "*.json")):
        r = _j(p) or {}
        if r.get("topic_id") == tid and r.get("video_id") and r.get("state") != "superseded":
            out.append((p, r))
    return out


def _legacy_upload_json(tid):
    return os.path.join(HS, "publish", f"{tid}.main.upload.json")


def supersede_hidden(tid, reason="new READY revision after publish hold", dry=False, public_ids=None):
    """Mark current Hidden upload records + gate items superseded and permanently hold old videoIds.

    Never deletes the YouTube video or the record file (renames to <sha>.superseded_<videoId>.json).
    Refuses if public_ids contains the video (caller should pass live privacy, or empty in tests).
    public_ids: set of videoIds known to be public. Scheduled private videos are unschedulable
    by the caller first; this function will still supersede a private record.
    """
    public_ids = set(public_ids or [])
    done = []
    for p, r in _current_records(tid):
        vid = r["video_id"]
        if vid in public_ids:
            raise RuntimeError(f"REFUSED: {tid} {vid} is public - not superseding")
        done.append(vid)
        if dry:
            continue
        lib = os.environ.get("RZ_GATE_LIB", "/home/box/routinizer/repos/flipcut-archive-routinizer/routinizer")
        if lib not in sys.path:
            sys.path.insert(0, lib)
        import fc_publish_queue as pq
        gs = ((pq.load().get("items") or {}).get(vid) or {}).get("state")
        if gs in FLIPPED:
            raise RuntimeError(f"REFUSED: {tid} {vid} gate state {gs} - not superseding")
        _gate_update(vid, state="superseded", prev_state=gs, superseded_at=rz.iso(),
                     superseded_reason=reason)
        r.update(state="superseded", superseded_at=rz.iso(), superseded_reason=reason,
                 prev_state=r.get("state"))
        sha = r.get("video_sha256") or os.path.splitext(os.path.basename(p))[0]
        new = os.path.join(os.path.dirname(p), f"{sha}.superseded_{vid}.json")
        os.replace(p, new)
        rz.atomic_write_json(new, r)
        add_permanent_video_hold(vid, tid, reason, channel="hidden")
        legacy = _legacy_upload_json(tid)
        if os.path.isfile(legacy):
            dest = legacy.replace(".upload.json", f".superseded_{vid}.upload.json")
            os.replace(legacy, dest)
    return done
