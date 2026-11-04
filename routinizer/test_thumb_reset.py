"""Post-processing thumbnail re-set: once per video+sha, only after processing + 10 min, hidden only, manual-done skipped."""
import os, sys, tempfile, time, json
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import rz_youtube_upload as U
now = time.time(); iso = lambda t: U.dt.datetime.fromtimestamp(t).astimezone().isoformat()
r = dict(video_id="V1", thumbnail_set=dict(result="ok default", sha256="aa", at=iso(now - 3600)))
assert U.thumb_reset_due(r, now)[0]
assert not U.thumb_reset_due(dict(r, thumbnail_set=dict(r["thumbnail_set"], at=iso(now - 60))), now)[0]
assert not U.thumb_reset_due(dict(r, thumbnail_set=dict(result="refused")), now)[0]
assert not U.thumb_reset_due(dict(r, thumbnail_reset=dict(video_id="V1", sha256="aa")), now)[0]
assert U.thumb_reset_due(dict(r, thumbnail_reset=dict(video_id="V1", sha256="bb")), now)[0]
assert U.processed({"processingDetails": {"processingStatus": "succeeded"}}) and U.processed({"status": {"uploadStatus": "processed"}})
assert not U.processed({"processingDetails": {"processingStatus": "processing"}, "status": {"uploadStatus": "uploaded"}})
assert {"hs_004", "hs_009", "hs_010", "hs_011", "hs_012"} == U.MANUAL_RESET_DONE and "hs_013" not in U.MANUAL_RESET_DONE
# end-to-end with fakes
T = tempfile.mkdtemp(); U.UPLOADS = T; os.makedirs(T + "/hidden")
img = T + "/t.jpg"; open(img, "wb").write(b"jpg"); sha = U.sha256(img)
for tid, vid in (("hs_004", "A"), ("hs_013", "B")):
    U.save_rec(dict(channel="hidden", video_sha256=tid, topic_id=tid, video_id=vid, state="uploaded",
                    thumbnail_set=dict(result="ok x", sha256=sha, at=iso(now - 3600))))
P = {"hidden": dict(thumbnail_set="allowlist"), "globeflip": dict(thumbnail_set=None)}
U.profile = lambda ch: P[ch]
U.thumb_decision = lambda p, ch, t: dict(action="set", file=img, sha256=sha)
U.access_token = lambda p: ("x", 0); U.channel_guard = lambda p, at: None
proc = {"s": "processing"}; sets = []
U.http = lambda m, url, **k: (200, {}, {"items": [{"processingDetails": {"processingStatus": proc["s"]}, "status": {}}]})
U.set_allowlisted_thumb = lambda at, vid, dec: sets.append(vid) or "ok d"
A = type("A", (), dict(channel="hidden", dry_run=False))
U.thumb_reset(A); assert sets == []
proc["s"] = "succeeded"; U.thumb_reset(A); U.thumb_reset(A); assert sets == ["B"], sets
rec = lambda t: json.load(open(f"{T}/hidden/{t}.json"))
assert rec("hs_004")["thumbnail_reset"]["result"] == "manual" and rec("hs_013")["thumbnail_reset"]["sha256"] == sha
A.channel = "globeflip"; U.thumb_reset(A); assert sets == ["B"]
print("test_thumb_reset OK")
