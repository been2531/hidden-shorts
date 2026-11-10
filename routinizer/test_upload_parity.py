"""Fake-API test of rz_youtube_upload upload + post-steps (no network, no real YouTube calls)."""
import json, os, sys, tempfile, types, shutil
T = tempfile.mkdtemp(prefix="rzt_")
sys.path.insert(0, "/home/box/routinizer/repos/hidden-shorts-routinizer/routinizer")
import rz_youtube_upload as U
U.UPLOADS = os.path.join(T, "uploads"); U.APPROVALS = os.path.join(T, "appr")
import rz_common as rz
rz.alert = lambda *a, **k: calls.append(("ALERT", a[1], a[3][:80]))
calls = []
def fake_http(method, url, body=None, raw=None, headers=None, at=None, tries=4, ok=()):
    assert "thumbnails" not in url
    calls.append((method, url.split("?")[0].rsplit("/", 1)[-1], url, body, raw[:200] if raw else None))
    if "oauth2" in url: return 200, {}, {"access_token": "x", "scope": "https://www.googleapis.com/auth/youtube.force-ssl"}
    if "/channels" in url: return 200, {}, {"items": [{"id": P["channel_id"]}]}
    if "uploadType=resumable" in url: return 200, {"Location": "https://up/sess"}, {}
    if url == "https://up/sess": return 200, {}, {"id": "FAKEVID0001", "status": {"privacyStatus": "private"}}
    if "captions" in url: return 200, {}, {"id": "CAP1"}
    if "playlistItems" in url: return 200, {}, {"id": "PLI1"}
    if "/videos?part=status" in url: return 200, {}, {"status": dict(body["status"])}
    return 404, {}, {}
U.http = fake_http
U.register_gate = lambda *a, **k: calls.append(("GATE", a[0], k))
import rz_cadence; rz_cadence.check = lambda *a, **k: None   # cadence has its own test; fixture date predates the cadence rule
P = U.profile("globeflip")
# sandboxed episode copy (hormuz), pending comments in temp
src = "/workspace/next6/eng_test/country/hormuz-chokepoint"
ep = os.path.join(T, "hormuz-chokepoint"); os.makedirs(ep + "/thumb")
m = json.load(open(src + "/meta.json")); m.update(topic_id="t_hormuz", publishAt="2026-12-01T01:00:00Z", file="v.mp4",
     thumbnail_file="thumb/t.jpg", captions_srt="/workspace/next6/eng_test/country/upload/hormuz-chokepoint.en.srt")
open(ep + "/v.mp4", "wb").write(os.urandom(1000)); open(ep + "/thumb/t.jpg", "wb").write(b"x")
json.dump({"pass": True, "video_sha256": U.sha256(ep + "/v.mp4")}, open(ep + "/v.mp4.qc.json", "w"))
json.dump(m, open(ep + "/meta.json", "w"))
os.makedirs(U.APPROVALS + "/globeflip"); json.dump({"channel": "globeflip", "topic_id": "t_hormuz", "approved_at": "2026-11-04T00:00:00+09:00", "approved_by": "test", "topic": "x"}, open(U.APPROVALS + "/globeflip/t_hormuz.approved.json", "w"))
P["pending_comments"] = os.path.join(T, "pc.json")
U.profile = lambda ch: P
os.makedirs(os.path.join(rz.ROOT, "locks"), exist_ok=True)
a = types.SimpleNamespace(channel="globeflip", meta=ep + "/meta.json", video=None, qc=None, dry_run=False)
rc = U.upload(a)
names = [c[1] for c in calls]
ins = next(c for c in calls if c[0] == "POST" and "resumable" in c[2])
assert ins[3]["status"]["privacyStatus"] == "private" and "publishAt" not in ins[3]["status"] and ins[3]["status"]["containsSyntheticMedia"] is True
assert len(ins[3]["localizations"]) == 25 and ins[3]["snippet"]["categoryId"] == "27"
cap = next(c for c in calls if "captions" in c[2]); assert b'"name": "English"' in cap[4] and b'"videoId": "FAKEVID0001"' in cap[4]
pl = next(c for c in calls if "playlistItems" in c[2]); assert pl[3]["snippet"]["playlistId"] == "PLPieavUuLBEo"
rs = next(c for c in calls if "/videos?part=status" in c[2]); assert rs[3]["status"]["containsSyntheticMedia"] is True
assert json.load(open(P["pending_comments"]))[0]["videoId"] == "FAKEVID0001"
assert not any(c[0] == "ALERT" for c in calls)
assert "thumbnail_set" not in json.load(open(os.path.join(U.UPLOADS, "globeflip", U.sha256(ep + "/v.mp4") + ".json")))  # globeflip: no thumbnails.set
order = [c[1] for c in calls if c[0] in ("POST", "PUT")]
print("rc", rc, "order", order)
# idempotent: second run refuses
try: U.upload(a); raise SystemExit("FAIL no dedupe")
except U.Refuse as e: print("dedupe ok:", str(e)[:60])
# meta override: playlistId null -> skipped
m["playlistId"] = None; m["topic_id"] = "t2"; open(ep + "/v.mp4", "ab").write(b"1")
json.dump({"pass": True, "video_sha256": U.sha256(ep + "/v.mp4")}, open(ep + "/v.mp4.qc.json", "w")); json.dump(m, open(ep + "/meta.json", "w"))
json.dump({"channel": "globeflip", "topic_id": "t2", "approved_at": "2026-11-04T00:00:00+09:00", "approved_by": "t", "topic": "x"}, open(U.APPROVALS + "/globeflip/t2.approved.json", "w"))
calls.clear(); U.upload(a); assert not any("playlistItems" in str(c[2]) for c in calls if len(c) > 2); print("override ok")
# Hidden: never rewrite publish JSON titles into longer sentences
short = "What's Inside A Clicky Pen? 🤔"
body = U.build_body({"categoryId": "28", "lang": "en", "hashtags": [3, 5], "status_defaults": {}},
                    dict(title=short, description="body #one #two #three #four", tags=["t"],
                         categoryId="28", defaultLanguage="en", defaultAudioLanguage="en"))
assert body["snippet"]["title"] == short, repr(body["snippet"]["title"])
assert U.publish_title(dict(title=short)) == short
assert U.publish_title(dict(title="  ")) is None
print("title passthrough ok")
shutil.rmtree(T); print("ALL OK")
