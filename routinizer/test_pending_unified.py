"""Fake-API harness: one pending episode per channel through rz_youtube_upload.upload (no network, no YouTube writes)."""
import json, os, shutil, sys, tempfile, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rz_youtube_upload as U, rz_common as rz
T = tempfile.mkdtemp(prefix="rzp_"); U.UPLOADS = T + "/uploads"; U.APPROVALS = T + "/appr"
calls = []; rz.alert = lambda st, kind, key, msg, **k: calls.append(("ALERT", kind, msg[:160]))
REAL_PROFILE = U.profile
def fake_http(method, url, body=None, raw=None, headers=None, at=None, tries=4, ok=()):
    assert "thumbnails" not in url
    calls.append((method, url, body, raw[:300] if raw else None))
    if "oauth2" in url: return 200, {}, {"access_token": "x", "scope": "https://www.googleapis.com/auth/youtube.force-ssl"}
    if "/channels" in url: return 200, {}, {"items": [{"id": P["channel_id"]}]}
    if "uploadType=resumable" in url: return 200, {"Location": "https://up/sess"}, {}
    if url == "https://up/sess": return 200, {}, {"id": "FAKE_" + CH, "status": {"privacyStatus": "private"}}
    if "captions" in url: return 200, {}, {"id": "CAP"}
    if "playlistItems" in url: return 200, {}, {"id": "PLI"}
    if "/videos?part=status" in url: return 200, {}, {"status": dict(body["status"])}
    return 404, {}, {}
U.http = fake_http
U.register_gate = lambda vid, mp, meta, ch, pa, pv, th, st: calls.append(("GATE", vid, ch, pa, pv))

def run(ch, meta, approve=True, label=""):
    global P, CH
    CH = ch; P = dict(REAL_PROFILE(ch)); P["pending_comments"] = T + "/pc.json" if P.get("pending_comments") else None
    U.profile = lambda c: P
    ep = tempfile.mkdtemp(dir=T); mp = ep + "/meta.json"
    open(ep + "/v.mp4", "wb").write(os.urandom(4000)); open(ep + "/t.jpg", "wb").write(b"x")
    meta = dict(meta, file=ep + "/v.mp4", thumbnail_file=ep + "/t.jpg")
    json.dump({"pass": True, "video_sha256": U.sha256(ep + "/v.mp4")}, open(ep + "/v.mp4.qc.json", "w"))
    json.dump(meta, open(mp, "w"), ensure_ascii=False)
    tid = U.topic_of(meta, mp)
    if approve:
        os.makedirs(f"{U.APPROVALS}/{ch}", exist_ok=True)
        json.dump(dict(channel=ch, topic_id=tid, approved_by="TEST", approved_at="2026-11-04T09:00:00+09:00", topic="t"), open(f"{U.APPROVALS}/{ch}/{tid}.approved.json", "w"))
    calls.clear()
    try:
        U.upload(types.SimpleNamespace(channel=ch, meta=mp, video=None, qc=None, dry_run=False)); res = "UPLOADED(fake)"
    except U.Refuse as e:
        res = f"REFUSED({e.code}): {str(e)[:170]}"
    ins = next((c for c in calls if c[0] == "POST" and "resumable" in c[1]), None)
    print(f"[{ch}] {label}: {res}")
    if ins:
        b = ins[2]
        print("   insert status:", b["status"], "| cat", b["snippet"]["categoryId"], "| loc", len(b.get("localizations", {})))
        print("   calls:", [c[1].split("?")[0].rsplit("/", 1)[-1] if c[0] not in ("GATE", "ALERT") else c[0] for c in calls if c[0] != "GET"])
        print("   gate:", [c for c in calls if c[0] == "GATE"])
    print("   alerts:", [c[1:] for c in calls if c[0] == "ALERT"] or "none")

if __name__ == "__main__":
    os.makedirs(os.path.join(rz.ROOT, "locks"), exist_ok=True)
    br = json.load(open("/workspace/next6/eng_test/country/brasilia-capital/meta.json"))
    br["topic_id"] = "brasilia-capital"
    run("globeflip", br, approve=False, label="brasilia-capital as-is, no approval file")
    run("globeflip", br, label="brasilia-capital as-is (doNotUpload)")
    b2 = dict(br, doNotUpload=False); run("globeflip", b2, label="brasilia-capital, doNotUpload=false, meta has 0 localizations")
    b3 = dict(b2, localizations={k: {"title": f"[{k}] translated title", "description": f"[{k}] translated description"} for k in
          "ar de de-DE es es-US fr fr-FR hi id it ja ko ms nl pl pt pt-BR ru th tr uk vi zh-Hans zh-Hant".split()},
          captions_srt="/workspace/next6/eng_test/country/upload/hormuz-chokepoint.en.srt")
    run("globeflip", b3, label="brasilia-capital 11/06 slot (already booked by Ilj4GNY2oSw)")
    run("globeflip", dict(b3, publishAt="2026-11-11T01:00:00Z"), label="brasilia-capital Wed 11/11 10:00 KST + 24 translations + srt")
    hs = json.load(open("/workspace/autonomous-media-pipeline/publish/hs_008.json")); hs["topic_id"] = "hs_009_test"
    run("hidden", hs, approve=False, label="hs_008-style meta, no approval")
    run("hidden", dict(hs, publish_at_kst="2026-11-15T22:00"), label="hs meta, approved, Sun 22:00 (off-cadence)")
    run("hidden", dict(hs, publish_at_kst="2026-11-14T22:00"), label="hs meta, approved, Sat 11/14 22:00")
    shutil.rmtree(T)
