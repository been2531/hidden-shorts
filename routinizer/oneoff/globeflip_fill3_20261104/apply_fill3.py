"""One-off (approved by 중현 님 2026-11-04 08:37/08:40 KST): fill playlist + EN captions + localizations on 3 GlobeFlip videos.
Never touches status (no status part sent), never calls thumbnails.set. Idempotent: skips what already exists."""
import json, os, sys, urllib.parse
sys.path.insert(0, "/home/box/routinizer/repos/hidden-shorts-routinizer/routinizer")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rz_youtube_upload as U, translations as TR
D = os.path.dirname(os.path.abspath(__file__))
PL = "PLPieavUuLBEo"
SRT = {"Ilj4GNY2oSw": "almost-touch-countdown", "E_DEiZHWxK8": "greenland-real-size", "hoxrMGGBlhs": "midterm-2022-map"}
p = U.profile("globeflip"); at, _ = U.access_token(p); U.channel_guard(p, at)
def get(path, **q):
    st, _, r = U.http("GET", U.Y + path + "?" + urllib.parse.urlencode(q), at=at, ok=(200,)); assert st == 200, (path, st, r); return r
res = {}
for vid, slug in SRT.items():
    out = res[vid] = {}
    v = get("/videos", part="snippet,status,localizations", id=vid)["items"][0]
    json.dump(v, open(f"{D}/before/{vid}.prewrite_20261104.json", "w"), ensure_ascii=False, indent=1)
    st0 = {k: v["status"].get(k) for k in ("privacyStatus", "publishAt")}
    # 1 playlist
    if get("/playlistItems", part="id", playlistId=PL, videoId=vid).get("items"):
        out["playlist"] = "already"
    else:
        s, _, r = U.http("POST", U.Y + "/playlistItems?part=snippet", body={"snippet": {"playlistId": PL, "resourceId": {"kind": "youtube#video", "videoId": vid}}}, at=at, tries=1, ok=(200,))
        out["playlist"] = r.get("id") if s == 200 else f"ERROR {s} {str(r)[:200]}"
    # 2 captions
    caps = [c["snippet"] for c in get("/captions", part="snippet", videoId=vid)["items"]]
    if any(c["trackKind"] != "asr" and c["language"] == "en" and c["name"] == "English" for c in caps):
        out["captions"] = "already"
    else:
        r = U.run_post_steps(at, vid, {"status": {}}, {"captions": {"file": f"{D}/{slug}.en.srt", "snippet": {"language": "en", "name": "English", "isDraft": False}}}, {})
        out["captions"] = r["captions"]
    # 3 localizations: keep every existing entry as-is, add only missing languages
    cur = v.get("localizations", {}); new = TR.localizations(vid)
    add = {k: x for k, x in new.items() if k not in cur}
    if not add:
        out["localizations"] = "already"
    else:
        sn = {k: v["snippet"][k] for k in ("title", "description", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage") if k in v["snippet"]}
        body = {"id": vid, "snippet": sn, "localizations": dict(cur, **add)}
        s, _, r = U.http("PUT", U.Y + "/videos?part=snippet,localizations", body=body, at=at, tries=2, ok=(200,))
        out["localizations"] = f"added {len(add)} ({' '.join(sorted(add))}); kept {len(cur)}" if s == 200 else f"ERROR {s} {str(r)[:300]}"
    out["status_before"] = st0
print(json.dumps(res, ensure_ascii=False, indent=1))
json.dump(res, open(f"{D}/apply_result_20261104.json", "w"), ensure_ascii=False, indent=1)
