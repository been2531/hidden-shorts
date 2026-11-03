"""Read-only: last N uploads per channel with all owner-visible parts, playlist membership, caption tracks."""
import json, sys
sys.path.insert(0, "/home/box/routinizer/repos/flipcut-archive-routinizer/routinizer")
import flipcut_publish_gate as g, rz_youtube as yt
out = {}
for ch in ("globeflip", "hidden"):
    at, sc = g.channel_auth(ch)
    c = yt.get(at, yt.Y + "/channels", dict(part="contentDetails,brandingSettings", mine="true"))["items"][0]
    up = c["contentDetails"]["relatedPlaylists"]["uploads"]
    ids = [i["contentDetails"]["videoId"] for i in yt.get(at, yt.Y + "/playlistItems", dict(part="contentDetails", playlistId=up, maxResults=8))["items"]]
    vids = yt.get(at, yt.Y + "/videos", dict(part="snippet,status,localizations,recordingDetails,contentDetails,topicDetails", id=",".join(ids)))["items"]
    pls = yt.get(at, yt.Y + "/playlists", dict(part="snippet,status", mine="true", maxResults=50))["items"]
    mem = {}
    for p in pls:
        for it in yt.get(at, yt.Y + "/playlistItems", dict(part="snippet", playlistId=p["id"], maxResults=50)).get("items", []):
            mem.setdefault(it["snippet"]["resourceId"]["videoId"], []).append(p["snippet"]["title"])
    res = []
    for v in vids:
        try:
            caps = [(x["snippet"]["language"], x["snippet"]["name"], x["snippet"]["trackKind"], x["snippet"].get("isDraft")) for x in yt.get(at, yt.Y + "/captions", dict(part="snippet", videoId=v["id"])).get("items", [])]
        except Exception as e:
            caps = f"ERR {str(e)[:80]}"
        s, sn = v["status"], v["snippet"]
        res.append(dict(id=v["id"], title=sn["title"][:50], published=sn["publishedAt"], categoryId=sn.get("categoryId"),
                        defaultLanguage=sn.get("defaultLanguage"), defaultAudioLanguage=sn.get("defaultAudioLanguage"), tags=len(sn.get("tags", [])),
                        status={k: s.get(k) for k in ("privacyStatus", "publishAt", "license", "embeddable", "publicStatsViewable", "madeForKids", "selfDeclaredMadeForKids", "containsSyntheticMedia")},
                        localizations=len(v.get("localizations", {})), recordingDetails=v.get("recordingDetails"),
                        caption_flag=v["contentDetails"].get("caption"), licensedContent=v["contentDetails"].get("licensedContent"),
                        topicDetails=bool(v.get("topicDetails")), playlists=mem.get(v["id"], []), captions=caps))
    out[ch] = dict(scopes_can_update=any(x in sc for x in g.WRITE_SCOPES), channel_defaults=c.get("brandingSettings", {}).get("channel", {}).get("defaultLanguage"), videos=res)
json.dump(out, open("/home/box/routinizer/dryrun/live_settings_20261104.json", "w"), ensure_ascii=False, indent=1)
for ch, d in out.items():
    print("==", ch, "can_update", d["scopes_can_update"])
    for r in d["videos"]:
        print(json.dumps(r, ensure_ascii=False)[:600])
