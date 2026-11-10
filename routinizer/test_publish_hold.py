"""Dry tests for Hidden publish hold + new-READY-revision re-upload. No YouTube writes."""
import json, os, sys, tempfile, time
T = tempfile.mkdtemp()
os.environ["ROUTINIZER_HOME"] = T
os.makedirs(T + "/state")
os.makedirs(T + "/uploads/hidden")
os.makedirs(T + "/flipcut")
json.dump({"items": {}}, open(T + "/flipcut/publish_queue.json", "w"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rz_common as rz
import rz_publish_hold as ph
import hidden_slot_cascade as hsc

fails = []
def check(lbl, got, want=True):
    ok = got == want
    print(("ok " if ok else "BAD") + f" {lbl}: {got!r}" + ("" if ok else f" (want {want!r})"))
    if not ok:
        fails.append(lbl)

# --- hold file ---
ph.place_topic_hold("hs_016", ["kcUrilC8tdo"], "garbled captions", slot_kst="2026-11-13T22:00")
ph.place_topic_hold("hs_017", ["8WVWJDuOvPQ"], "garbled captions", slot_kst="2026-11-14T10:00")
check("hs_016 topic held", ph.topic_is_held("hs_016"))
check("hs_017 topic held", ph.topic_is_held("hs_017"))
check("old hs_016 video permanently held", ph.video_is_held("kcUrilC8tdo"))
check("old hs_017 video permanently held", ph.video_is_held("8WVWJDuOvPQ"))
check("unknown video not held", ph.video_is_held("AAAAAAAAAAA"), False)
check("other topic not held", ph.topic_is_held("hs_018"), False)

d = ph.load()
d["video_ids"]["expiredVid"] = dict(channel="hidden", topic_id="x", permanent=False, until=1)
ph.save(d)
check("expired until is not held", ph.video_is_held("expiredVid"), False)

# --- newer_revision ---
old_mp4 = T + "/old.mp4"; open(old_mp4, "wb").write(b"OLDVIDEO")
new_mp4 = T + "/new.mp4"; open(new_mp4, "wb").write(b"NEWVIDEO")
sha_old = ph.sha256(old_mp4)
os.utime(old_mp4, (time.time() - 3600, time.time() - 3600))
os.utime(new_mp4, (time.time(), time.time()))
rec = dict(video_id="kcUrilC8tdo", video_sha256=sha_old, topic_id="hs_016",
           uploaded_at="2026-11-10T14:07:52+09:00", state="uploaded")
# uploaded_at is in the past relative to new_mp4 mtime (now)
check("same sha is not a new revision", ph.newer_revision(old_mp4, rec), False)
check("newer different sha is a new revision", ph.newer_revision(new_mp4, rec), True)
check("no record is not a revision", ph.newer_revision(new_mp4, None), False)
older = T + "/older.mp4"; open(older, "wb").write(b"OLDERXX")
os.utime(older, (1_700_000_000, 1_700_000_000))  # 2023, before uploaded_at
check("older different sha is not newer", ph.newer_revision(older, rec), False)

# --- upload action ---
act, why = ph.hidden_upload_action("hs_016", old_mp4, rec)
check("held same sha -> skip", act, "skip")
check("held same sha reason mentions revision hold", "revision hold" in why)
act, why = ph.hidden_upload_action("hs_016", new_mp4, rec)
check("held new sha -> revision_upload", act, "revision_upload")
act, why = ph.hidden_upload_action("hs_004", old_mp4, dict(rec, topic_id="hs_004", video_id="KJoU2-f_5VM"))
check("unheld existing -> already uploaded", act, "skip")
check("unheld existing reason is already uploaded", why.startswith("already uploaded"))
act, why = ph.hidden_upload_action("hs_018", new_mp4, None)
check("no record -> upload", act, "upload")
act, why = ph.hidden_upload_action("hs_004", new_mp4, None, upload_json_exists=True)
check("upload.json without hold -> skip", act, "skip")
act, why = ph.hidden_upload_action("hs_016", new_mp4, rec, upload_json_exists=True)
check("held new sha even with upload.json -> revision_upload", act, "revision_upload")

# --- paused topic (manual pause survives a newer mp4 until owner-bot / gate clears it) ---
d = ph.load()
d["topics"]["hs_099"] = dict(channel="hidden", reason="rejected revision", paused=True,
                             paused_reason="test pause", old_video_ids=["PAUSEVID099"])
ph.save(d)
rec99 = dict(video_id="PAUSEVID099", video_sha256=sha_old, topic_id="hs_099",
             uploaded_at="2026-11-10T14:07:52+09:00", state="uploaded")
act, why = ph.hidden_upload_action("hs_099", new_mp4, rec99)
check("paused topic skips even with newer mp4", act, "skip")
check("paused reason mentions pause", "paused" in why)
check("clear_topic_pause true", ph.clear_topic_pause("hs_099"))
check("clear_topic_pause idempotent false", ph.clear_topic_pause("hs_099"), False)
t99 = ph.load()["topics"]["hs_099"]
check("paused flag removed", t99.get("paused") in (None, False))
check("topic hold remains after clearing pause", ph.topic_is_held("hs_099"))
act, why = ph.hidden_upload_action("hs_099", new_mp4, rec99)
check("after pause clear, newer mp4 is revision_upload", act, "revision_upload")
check("release leftover test topic", ph.release_topic_hold("hs_099"))
check("hs_099 gone after release", ph.topic_is_held("hs_099"), False)

# --- supersede (no live queue writes) ---
sha = sha_old
rec_path = f"{T}/uploads/hidden/{sha}.json"
json.dump(dict(rec, channel="hidden"), open(rec_path, "w"))
legacy = T + "/publish"
os.makedirs(legacy)
legacy_p = legacy + "/hs_016.main.upload.json"
json.dump({"id": "kcUrilC8tdo"}, open(legacy_p, "w"))
ph.HS = legacy.rsplit("/", 1)[0] if False else T
# HS should be parent of publish/; set module HS to T so publish/hs_016.main.upload.json resolves
ph.HS = T
called = []
ph._gate_update = lambda vid, **kw: called.append((vid, kw))
# avoid reading a real queue: dry path first
got = ph.supersede_hidden("hs_016", reason="test", dry=True)
check("dry supersede returns old video id", got, ["kcUrilC8tdo"])
check("dry does not rename record", os.path.isfile(rec_path))
got = ph.supersede_hidden("hs_016", reason="test", dry=False, public_ids=set())
# _gate_update was patched; still loads pq from T/flipcut (empty items) so gs is None, not FLIPPED
check("live supersede returns old video id", got, ["kcUrilC8tdo"])
check("old record file was renamed, not deleted", os.path.isfile(rec_path), False)
renamed = f"{T}/uploads/hidden/{sha}.superseded_kcUrilC8tdo.json"
check("superseded record exists under new name", os.path.isfile(renamed))
r2 = json.load(open(renamed))
check("record state superseded", r2["state"], "superseded")
check("legacy upload.json moved, not deleted", os.path.isfile(legacy_p), False)
check("legacy upload.json kept as superseded", os.path.isfile(T + "/publish/hs_016.main.superseded_kcUrilC8tdo.upload.json"))
check("old video still permanently held after supersede", ph.video_is_held("kcUrilC8tdo"))

# public refuse
json.dump(dict(rec, video_id="PUBLICVID", video_sha256="abc", topic_id="hs_016", state="uploaded"),
          open(T + "/uploads/hidden/abc.json", "w"))
refused = False
try:
    ph.supersede_hidden("hs_016", public_ids={"PUBLICVID"})
except RuntimeError as e:
    refused = "public" in str(e)
check("refuses to supersede a public video", refused)
check("public record file still present", os.path.isfile(T + "/uploads/hidden/abc.json"))
os.remove(T + "/uploads/hidden/abc.json")

# --- release topic only ---
ph.after_revision_uploaded("hs_016", "NEWVID016")
check("topic hold released after new upload", ph.topic_is_held("hs_016"), False)
check("old videoId stays held after release", ph.video_is_held("kcUrilC8tdo"))
check("new videoId is not held", ph.video_is_held("NEWVID016"), False)
# hs_017 still held
check("hs_017 topic still held", ph.topic_is_held("hs_017"))

# --- cascade honors hold ---
# re-place a hold and a current occupancy source
ph.place_topic_hold("hs_016", ["kcUrilC8tdo"], "garbled")
json.dump({"items": {
    "kcUrilC8tdo": dict(channel="hidden", state="held", intended_publishAt="2026-11-13T13:00:00Z",
                        meta="/x/hs_016.main.unified.json"),
    "OTHER": dict(channel="hidden", state="pending", intended_publishAt="2026-11-15T23:00:00Z",
                  meta="/x/hs_018.main.unified.json"),
}}, open(T + "/flipcut/publish_queue.json", "w"))
json.dump(dict(topic_id="hs_016", video_id="kcUrilC8tdo", state="uploaded",
               intended_publishAt="2026-11-13T13:00:00Z"),
          open(T + "/uploads/hidden/cur.json", "w"))
cur = hsc.current_from_state()
check("cascade occupancy skips held hs_016", "hs_016" not in cur)
check("cascade occupancy keeps unheld hs_018", "hs_018" in cur)
ids = hsc.known_video_ids(hsc.load_plan())
check("known_video_ids skips held kcUrilC8tdo", ids.get("hs_016") != "kcUrilC8tdo")
raised = False
try:
    hsc.put_publish_at("kcUrilC8tdo", "2026-11-13T22:00", dry=True)
except RuntimeError as e:
    raised = "hold" in str(e).lower()
check("put_publish_at refuses held video even on dry-run", raised)

print("FAIL" if fails else "ALL OK", fails)
sys.exit(1 if fails else 0)
