"""Fake-API test of the hidden-only approved-thumbnail allowlist (no network, no real YouTube calls).
  allowlisted + sha match -> thumbnails.set once (private, before gate) and the gate gets that exact file
  sha mismatch            -> not set, one thumb_changed_needs_reapproval alert, upload/gate still proceed
  429                     -> one thumb_set_quota alert, no retry loop
  globeflip               -> never set (flag null), even if an allowlist file exists"""
import hashlib, json, os, sys, tempfile, types, shutil, io, urllib.error
T = tempfile.mkdtemp(prefix="rzthumb_")
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import rz_youtube_upload as U
import rz_common as rz
U.UPLOADS = os.path.join(T, "uploads"); U.APPROVALS = os.path.join(T, "appr")
calls = []
rz.alert = lambda st, kind, key, msg, **k: calls.append(("ALERT", kind, key, msg[:90]))
os.makedirs(os.path.join(rz.ROOT, "locks"), exist_ok=True)
PROF = {ch: U.profile(ch) for ch in ("hidden", "globeflip")}
assert PROF["hidden"]["thumbnail_set"] == "allowlist" and PROF["globeflip"]["thumbnail_set"] is None
U.profile = lambda ch: PROF[ch]
vid_n = [0]

def fake_http(method, url, body=None, raw=None, headers=None, at=None, tries=4, ok=()):
    assert "thumbnails" not in url
    calls.append((method, url.split("?")[0].rsplit("/", 1)[-1]))
    if "oauth2" in url: return 200, {}, {"access_token": "x", "scope": "https://www.googleapis.com/auth/youtube.force-ssl"}
    if "/channels" in url: return 200, {}, {"items": [{"id": CUR["channel_id"]}]}
    if "uploadType=resumable" in url: return 200, {"Location": "https://up/sess"}, {}
    if url == "https://up/sess":
        vid_n[0] += 1; return 200, {}, {"id": f"FAKEVID{vid_n[0]:04d}", "status": {"privacyStatus": "private"}}
    if "/videos?part=status" in url: return 200, {}, {"status": dict(body["status"])}
    return 200, {}, {"id": "X"}
U.http = fake_http
U.register_gate = lambda vid, mp, meta, ch, pa, pv, thumb, status: calls.append(("GATE", vid, thumb))
import rz_cadence; rz_cadence.check = lambda *a, **k: None

THUMB_HTTP = {"code": 200}
def fake_urlopen(req, timeout=None):
    calls.append(("THUMBSET", req.full_url, req.get_method(), req.headers.get("Content-type"), hashlib.sha256(req.data).hexdigest()))
    if THUMB_HTTP["code"] != 200:
        raise urllib.error.HTTPError(req.full_url, THUMB_HTTP["code"], "x", {}, io.BytesIO(b'{"error":{"errors":[{"reason":"rateLimitExceeded"}]}}'))
    return io.BytesIO(b'{"items":[{"default":{},"high":{}}]}')
U.urllib.request.urlopen = fake_urlopen

def episode(ch, tid, n_loc):
    ep = os.path.join(T, ch, tid); os.makedirs(ep, exist_ok=True)
    open(ep + "/v.mp4", "wb").write(os.urandom(2000))
    json.dump({"pass": True, "video_sha256": U.sha256(ep + "/v.mp4")}, open(ep + "/v.mp4.qc.json", "w"))
    thumb = ep + "/thumb.jpg"; open(thumb, "wb").write(b"\xff\xd8\xff" + os.urandom(500))
    locs = {l: {"title": f"T {l}", "description": f"D {l}"} for l in [f"x{i}" for i in range(n_loc)]}
    m = dict(topic_id=tid, title="Test " + tid, description="a b #one #two #three #four", tags=["t"], file="v.mp4",
             thumbnail_file="thumb.jpg", publish_at_kst="2027-01-05T22:00", localizations=locs, captions_srt=None)
    json.dump(m, open(ep + "/meta.json", "w"))
    os.makedirs(os.path.join(U.APPROVALS, ch), exist_ok=True)
    json.dump(dict(channel=ch, topic_id=tid, topic="x", approved_by="test", approved_at="2026-11-04T00:00:00+09:00"),
              open(os.path.join(U.APPROVALS, ch, tid + ".approved.json"), "w"))
    return ep, thumb

def allowlist(ch, items):
    json.dump(dict(channel=ch, channel_id=PROF[ch]["channel_id"], approved_by="중현 님", source="test",
                   items={t: dict(file=f, sha256=U.sha256(f)) for t, f in items.items()}),
              open(os.path.join(U.APPROVALS, ch, "thumbnails.approved.json"), "w"), ensure_ascii=False)

def run(ch, ep, dry=False):
    global CUR
    CUR = PROF[ch]; calls.clear()
    return U.upload(types.SimpleNamespace(channel=ch, meta=ep + "/meta.json", video=None, qc=None, dry_run=dry))

def rec(ch, ep):
    return json.load(open(os.path.join(U.UPLOADS, ch, U.sha256(ep + "/v.mp4") + ".json")))

# 1) hidden, allowlisted + match -> set once, before gate, gate gets the same file
ep1, th1 = episode("hidden", "hs_901", 20)
ep2, th2 = episode("hidden", "hs_902", 20)
ep3, th3 = episode("hidden", "hs_903", 20)
allowlist("hidden", {"hs_901": th1, "hs_902": th2, "hs_903": th3})
run("hidden", ep1, dry=True)
assert not any(c[0] == "THUMBSET" for c in calls), "dry-run must not set"
run("hidden", ep1)
ts = [c for c in calls if c[0] == "THUMBSET"]
assert len(ts) == 1 and "videoId=FAKEVID0001" in ts[0][1] and ts[0][2] == "POST" and ts[0][3] == "image/jpeg" and ts[0][4] == U.sha256(th1)
kinds = [c[0] for c in calls]; assert kinds.index("THUMBSET") < kinds.index("GATE")
assert next(c for c in calls if c[0] == "GATE")[2] == th1
assert rec("hidden", ep1)["thumbnail_set"]["result"].startswith("ok") and not any(c[0] == "ALERT" for c in calls)
print("1 allowlisted+match -> set once before gate: OK")

# 2) sha mismatch -> refuse, one alert, still uploaded + gate registered
open(th2, "ab").write(b"edited")
run("hidden", ep2)
assert not any(c[0] == "THUMBSET" for c in calls)
al = [c for c in calls if c[0] == "ALERT"]; assert len(al) == 1 and al[0][1] == "thumb_changed_needs_reapproval", al
assert rec("hidden", ep2)["thumbnail_set"]["result"] == "refused" and any(c[0] == "GATE" for c in calls)
print("2 sha mismatch -> refused + 1 alert: OK")

# 3) 429 -> one quota alert, exactly one attempt
THUMB_HTTP["code"] = 429
run("hidden", ep3)
assert len([c for c in calls if c[0] == "THUMBSET"]) == 1
al = [c for c in calls if c[0] == "ALERT"]; assert len(al) == 1 and al[0][1] == "thumb_set_quota", al
assert rec("hidden", ep3)["thumbnail_set"]["result"].startswith("ERROR 429") and any(c[0] == "GATE" for c in calls)
THUMB_HTTP["code"] = 200
print("3 429 -> 1 attempt + 1 alert: OK")

# 4) hidden topic not in allowlist -> skipped silently (gate waits as before)
ep4, th4 = episode("hidden", "hs_904", 20)
run("hidden", ep4)
assert not any(c[0] in ("THUMBSET", "ALERT") for c in calls) and rec("hidden", ep4)["thumbnail_set"]["result"] == "skipped"
print("4 not allowlisted -> skip: OK")

# 5) globeflip never sets, even with an allowlist present
PROF["globeflip"] = dict(PROF["globeflip"], captions_required=False, captions_srt_pattern=None, playlistId=None, pending_comments=None)
ep5, th5 = episode("globeflip", "g_905", 24)
allowlist("globeflip", {"g_905": th5})
run("globeflip", ep5, dry=True); run("globeflip", ep5)
assert not any(c[0] == "THUMBSET" for c in calls) and "thumbnail_set" not in rec("globeflip", ep5)
print("5 globeflip never sets: OK")

# 6) meta cannot enable it
d = U.thumb_decision(dict(PROF["globeflip"]), "globeflip", "g_905"); assert d["action"] == "skip"
shutil.rmtree(T); print("ALL OK")
