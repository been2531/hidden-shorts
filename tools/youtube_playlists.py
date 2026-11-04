"""Hidden Systems playlist helper (channel UCVmFq5azypW651i7pZJdcUg ONLY).

Reuses tools/youtube_upload.py auth (same token file, same channel guard; secrets never printed).
Needs youtube.force-ssl (or youtube) scope for writes.

  python3 tools/youtube_playlists.py list                       # read-only
  python3 tools/youtube_playlists.py ensure [--dry-run]         # create missing series playlists from publish/playlists.json (dedupe by title)
  python3 tools/youtube_playlists.py add <series> <videoId>     # add a video (skips if already in it)
  python3 tools/youtube_playlists.py add-publish publish/hs_XXX.json   # add using the publish JSON's "playlist" field + video id
Playlist ids are written back to publish/playlists.json -> playlist_ids.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import youtube_upload as Y

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAP = os.path.join(ROOT, "publish", "playlists.json")
WRITE_SCOPES = {"https://www.googleapis.com/auth/youtube.force-ssl", "https://www.googleapis.com/auth/youtube"}


def api(at, method, path, params=None, body=None):
    st, _, r = Y._http(method, f"{Y.API}/{path}", params, body=body, headers={"authorization": "Bearer " + at})
    if st >= 300:
        raise Y.Fail(5, f"{method} {path} failed: {st} {json.dumps(r)[:300]}")
    return r


def auth(write):
    at, scopes, _ = Y.access_token()
    if write and not WRITE_SCOPES & set(scopes):
        raise Y.Fail(3, "token lacks youtube.force-ssl/youtube scope - not writing (re-auth needed)")
    cid, title = Y.check_channel(at)          # raises Fail(4) unless Hidden Systems
    print(f"CHANNEL CHECK: OK {cid} ({title})")
    return at


def my_playlists(at):
    out, tok = [], None
    while True:
        p = {"part": "snippet,status,contentDetails", "mine": "true", "maxResults": "50"}
        if tok: p["pageToken"] = tok
        r = api(at, "GET", "playlists", p)
        out += r.get("items", []); tok = r.get("nextPageToken")
        if not tok: return out


def load(): return json.load(open(MAP))
def save(m): json.dump(m, open(MAP, "w"), ensure_ascii=False, indent=2); open(MAP, "a").write("\n")


def ensure(at, dry):
    m = load(); existing = {p["snippet"]["title"]: p["id"] for p in my_playlists(at)}
    for key, s in m["series"].items():
        if s["title"] in existing:
            m["playlist_ids"][key] = existing[s["title"]]; print(f"exists  {key}: {existing[s['title']]}"); continue
        if dry: print(f"would create {key}: {s['title']}"); continue
        body = {"snippet": {"title": s["title"], "description": s["description"], "defaultLanguage": "en"},
                "status": {"privacyStatus": "public"},
                "localizations": {lang: {"title": t, "description": d} for lang, (t, d) in s.get("localizations", {}).items()}}
        r = api(at, "POST", "playlists", {"part": "snippet,status,localizations"}, body)
        m["playlist_ids"][key] = r["id"]; print(f"created {key}: {r['id']}")
    if not dry: save(m)


def items(at, pid):
    out, tok = [], None
    while True:
        p = {"part": "snippet", "playlistId": pid, "maxResults": "50"}
        if tok: p["pageToken"] = tok
        r = api(at, "GET", "playlistItems", p)
        out += [i["snippet"]["resourceId"]["videoId"] for i in r.get("items", [])]; tok = r.get("nextPageToken")
        if not tok: return out


def add(at, key, vid):
    pid = load()["playlist_ids"].get(key)
    if not pid: raise Y.Fail(2, f"no playlist id for series '{key}' (run ensure)")
    if vid in items(at, pid): print(f"already {key} <- {vid}"); return
    api(at, "POST", "playlistItems", {"part": "snippet"},
        {"snippet": {"playlistId": pid, "resourceId": {"kind": "youtube#video", "videoId": vid}}})
    print(f"added   {key} <- {vid}")


def main():
    a = sys.argv[1:]
    if not a: print(__doc__); return 2
    try:
        if a[0] == "list":
            at = auth(False)
            for p in my_playlists(at):
                print(p["id"], p["status"]["privacyStatus"], p["contentDetails"]["itemCount"], p["snippet"]["title"])
        elif a[0] == "ensure":
            ensure(auth("--dry-run" not in a), "--dry-run" in a)
        elif a[0] == "add" and len(a) == 3:
            add(auth(True), a[1], a[2])
        elif a[0] == "add-publish" and len(a) == 2:
            m = json.load(open(a[1])); vid = m.get("video_id")
            keys = m.get("playlist") or []; keys = [keys] if isinstance(keys, str) else keys
            if not vid or not keys: print("nothing to add (needs video_id and playlist)"); return 0
            at = auth(True)
            for k in keys: add(at, k, vid)
        else:
            print(__doc__); return 2
    except Y.Fail as e:
        print("FAIL:", e); return e.code
    return 0


if __name__ == "__main__":
    sys.exit(main())
