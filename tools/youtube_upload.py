"""Hidden Systems YouTube uploader (channel UCVmFq5azypW651i7pZJdcUg ONLY).

  python3 tools/youtube_upload.py publish/hs_001.json --variant pen --dry-run
  python3 tools/youtube_upload.py publish/hs_001.json --variant pen --confirm-upload   # real upload (owner approval first!)

- Credentials: ONLY /home/box/.hiddensystems/youtube_token.json (+ its OAuth client in the same folder).
  No env/CLI override on purpose (never touch other channels' tokens). Secrets are never printed.
- Before any upload: refresh token -> channels.list(mine) -> abort (exit 4) unless id == UCVmFq5azypW651i7pZJdcUg.
- Upload: privacyStatus=private, optional status.publishAt (metadata "publish_at_kst" or --publish-at-kst, KST -> UTC Z),
  selfDeclaredMadeForKids=false, containsSyntheticMedia=true (YouTube Data API status field; re-applied via
  videos.update(status) after insert only if the token has youtube/force-ssl), resumable upload in 8 MiB chunks.
- Captions: only if metadata has "captions_srt" AND the token has youtube.force-ssl (captions.insert needs it).
  Current token = upload+readonly -> captions are SKIPPED (reported, not an error).
- Record: publish/<id>.<variant>.upload.json (video id, url, publishAt, verify). Never schedules twice: refuses if a record exists.
Exit: 0 ok · 2 validation failed · 3 token/refresh failed · 4 wrong channel · 5 upload/API error.
Settings parity with the Shorts Studio (GlobeFlip) uploader (read-only reference, 2026-11-03): category 27, en/en,
private+publishAt, not-for-kids, synthetic flag, embeddable, publicStatsViewable, license youtube, optional 20-language
`localizations` (part=snippet,status,localizations), no-URL description with Sources + 'Narration: AI voice' + 4-5 hashtags.
Pattern reused from wt-pair1/packages/upload (resumable chunks) and GlobeFlip upload_one_v14.py (private+publishAt, synthetic flag)."""
import argparse, datetime as dt, json, os, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path as _TitlesPath
import sys as _sys
_sys.path.insert(0, str(_TitlesPath(__file__).resolve().parent))
from titles import check_title, kind_from_meta

# Settings the Data API cannot set (or this token cannot): done by hand in YouTube Studio, same as Shorts Studio does
STUDIO_ONLY = ["auto-dubbing: Settings > Channel > Advanced settings > 'Allow automatic dubbing' ON (+ optional 'Review before publishing') - channel-wide, not in the API",
               "thumbnail / Shorts frame: set in Studio (never thumbnails.set)",
               "first comment: post + pin after the video is public",
               "Remixing (Shorts remix) default ON: leave as is - no API field",
               "Altered/synthetic content: verify 'Yes' in Studio > Details (sent as status.containsSyntheticMedia; token lacks force-ssl for re-apply)"]
HOME = "/home/box/.hiddensystems"
TOKEN = os.path.join(HOME, "youtube_token.json")
CLIENT = os.path.join(HOME, "client_secret.json")
EXPECT_CHANNEL_ID = "UCVmFq5azypW651i7pZJdcUg"
API = "https://www.googleapis.com/youtube/v3"
UPLOAD_API = "https://www.googleapis.com/upload/youtube/v3"
KST = dt.timezone(dt.timedelta(hours=9))
CHUNK = 8 * 1024 * 1024
SCOPE_FORCE_SSL = "https://www.googleapis.com/auth/youtube.force-ssl"
VALID_CATEGORIES = {"1", "2", "10", "15", "17", "19", "20", "22", "23", "24", "25", "26", "27", "28", "29"}
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Fail(Exception):
    def __init__(self, code, msg): super().__init__(msg); self.code = code


def log(*a): print(*a, flush=True)


# ---------- auth (no secret ever printed) ----------
def _http(method, url, params=None, body=None, headers=None, raw=None, timeout=60):
    if params: url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    h = dict(headers or {})
    if body is not None and raw is None: h.setdefault("content-type", "application/json; charset=UTF-8")
    r = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            txt = resp.read(); return resp.status, dict(resp.headers), (json.loads(txt) if txt else {})
    except urllib.error.HTTPError as e:
        txt = e.read()
        try: j = json.loads(txt)
        except Exception: j = {"raw": txt[:300].decode("utf-8", "replace")}
        return e.code, dict(e.headers), j


def access_token():
    if not os.path.exists(TOKEN): raise Fail(3, f"token missing: {TOKEN}")
    if not os.path.exists(CLIENT): raise Fail(3, f"OAuth client missing: {CLIENT}")
    t = json.load(open(TOKEN)); j = json.load(open(CLIENT)); c = j.get("installed") or j.get("web") or j
    if "refresh_token" not in t: raise Fail(3, "token file has no refresh_token")
    form = urllib.parse.urlencode({"client_id": c["client_id"], "client_secret": c["client_secret"],
                                   "refresh_token": t["refresh_token"], "grant_type": "refresh_token"}).encode()
    st, _, r = _http("POST", "https://oauth2.googleapis.com/token", raw=form,
                     headers={"content-type": "application/x-www-form-urlencoded"})
    if st != 200 or "access_token" not in r:
        raise Fail(3, f"token refresh failed: {r.get('error')} {r.get('error_description', '')} (re-auth: python3 tools/youtube_auth.py url)")
    scopes = (r.get("scope") or t.get("scope") or "").split()
    info = {"saved_at": t.get("savedAt"), "refresh_token_expires_in_days_at_save":
            (int(t["refresh_token_expires_in"]) // 86400 if t.get("refresh_token_expires_in") else None)}
    return r["access_token"], scopes, info


def check_channel(at):
    st, _, r = _http("GET", f"{API}/channels", {"part": "snippet", "mine": "true"}, headers={"authorization": "Bearer " + at})
    if st != 200: raise Fail(5, f"channels.list failed: {st} {str(r)[:200]}")
    ids = [(i["id"], i["snippet"]["title"]) for i in r.get("items", [])]
    if not ids or ids[0][0] != EXPECT_CHANNEL_ID or len(ids) != 1:
        raise Fail(4, f"CHANNEL CHECK FAIL: expected {EXPECT_CHANNEL_ID}, token has {ids} - aborting, nothing uploaded")
    return ids[0]


# ---------- validation ----------
def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate",
                          "-of", "json", path], capture_output=True, text=True)
    if out.returncode: raise Fail(2, f"ffprobe failed on {path}: {out.stderr.strip()[:200]}")
    return json.loads(out.stdout)


def validate_video(path, errors, warns):
    if not os.path.isfile(path): errors.append(f"video file missing: {path}"); return {}
    p = probe(path); v = [s for s in p["streams"] if s.get("codec_type") == "video"]; a = [s for s in p["streams"] if s.get("codec_type") == "audio"]
    dur = float(p["format"].get("duration", 0)); size = int(p["format"].get("size", 0))
    info = {"duration_s": round(dur, 2), "size_mb": round(size / 1e6, 1)}
    if not v: errors.append("no video stream"); return info
    v = v[0]; fps = v.get("r_frame_rate", "0/1"); n, d = (fps.split("/") + ["1"])[:2]; fps_v = float(n) / float(d or 1)
    info.update(codec=v.get("codec_name"), size=f"{v.get('width')}x{v.get('height')}", fps=round(fps_v, 2), audio=a[0].get("codec_name") if a else None)
    if (v.get("width"), v.get("height")) != (1080, 1920): errors.append(f"resolution {info['size']} != 1080x1920")
    if abs(fps_v - 30) > 0.01: warns.append(f"fps {fps_v} != 30")
    if v.get("codec_name") != "h264": warns.append(f"video codec {v.get('codec_name')} (expected h264)")
    if not a: errors.append("no audio stream")
    if not (1 <= dur <= 180): errors.append(f"duration {dur:.1f}s outside Shorts range (<=180 s)")
    return info


def parse_publish_at(kst_str, errors):
    """'2026-11-05T22:00' (KST, no offset) or any ISO with offset -> UTC 'YYYY-MM-DDTHH:MM:SSZ'."""
    if not kst_str: return None, None
    try: t = dt.datetime.fromisoformat(kst_str.replace("Z", "+00:00"))
    except ValueError: errors.append(f"publish_at not ISO: {kst_str!r}"); return None, None
    if t.tzinfo is None: t = t.replace(tzinfo=KST)
    utc = t.astimezone(dt.timezone.utc)
    if utc < dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=30):
        errors.append(f"publish_at {t.astimezone(KST):%Y-%m-%d %H:%M} KST is not >=30 min in the future")
    return utc.strftime("%Y-%m-%dT%H:%M:%SZ"), t.astimezone(KST).strftime("%Y-%m-%d %H:%M KST")


def validate_meta(m, errors, warns):
    title = m.get("title", ""); desc = m.get("description", ""); tags = m.get("tags", [])
    if not title.strip(): errors.append("title empty")
    if len(title) > 100: errors.append(f"title {len(title)} chars > 100 (API limit)")
    elif len(title) > 60: warns.append(f"title {len(title)} chars > 60 (house rule: keyword-first, <= ~60)")
    te, tw = check_title(title, kind=kind_from_meta(m), keywords=m.get("title_keywords"))
    # upload path warns on the new everyday pattern so already-scheduled titles still publish
    warns += [f"title rule: {e}" for e in te] + [f"title rule: {w}" for w in tw]
    # house rule (owner 2026-11-03 22:52 KST): front-load the core search keywords, e.g. "Foldable iPhone Hinge: Why ... 🤔".
    # metadata "title_keywords": ["Foldable iPhone", "Hinge"] -> every keyword must sit in the first 30 chars of the title.
    for kw in m.get("title_keywords", []):
        p = title.lower().find(kw.lower())
        if p < 0 or p + len(kw) > 30: warns.append(f"title keyword '{kw}' not in the first 30 chars (house rule: keyword-first)")
    if not m.get("title_keywords"): warns.append("no title_keywords in metadata (house rule: keyword-first titles)")
    for f, s in (("title", title), ("description", desc)):
        if "<" in s or ">" in s: errors.append(f"{f} contains < or > (rejected by API)")
    if len(desc.encode()) > 5000: errors.append("description > 5000 bytes")
    if not isinstance(tags, list) or not all(isinstance(x, str) for x in tags): errors.append("tags must be a list of strings")
    else:
        tl = sum(len(x) + (2 if " " in x else 0) for x in tags) + max(0, len(tags) - 1)
        if tl > 500: errors.append(f"tags total {tl} chars > 500")
    hashtags = [w for w in desc.split() if w.startswith("#")]
    if len(hashtags) > 15: errors.append("more than 15 hashtags -> YouTube ignores all of them")
    # house rules mirrored from the Shorts Studio (GlobeFlip) uploader: no links in the description, 4-5 hashtags,
    # an "Sources:" line and an explicit "Narration: AI voice" disclosure line
    if "http" in desc.lower() or "www." in desc.lower(): errors.append("description contains a URL (house rule: source names only)")
    if not 3 <= len(hashtags) <= 5: warns.append(f"{len(hashtags)} hashtags (house rule 4-5)")
    if "Sources:" not in desc and "Source:" not in desc: warns.append("description has no 'Sources:' line")
    if "Narration: AI voice" not in desc: errors.append("description lacks the 'Narration: AI voice' disclosure line")
    loc = m.get("localizations") or {}
    if not isinstance(loc, dict): errors.append("localizations must be {lang: {title, description}}")
    else:
        for lg, v in loc.items():
            if not v.get("title") or len(v["title"]) > 100: errors.append(f"localizations.{lg}.title empty or > 100 chars")
            if len(v.get("description", "").encode()) > 5000: errors.append(f"localizations.{lg}.description > 5000 bytes")
            if "<" in v.get("title", "") + v.get("description", "") or ">" in v.get("title", "") + v.get("description", ""): errors.append(f"localizations.{lg} contains < or >")
            if "http" in v.get("description", "").lower(): errors.append(f"localizations.{lg}.description contains a URL")
        if loc and m.get("defaultLanguage", "en") in loc: errors.append("localizations must not repeat defaultLanguage")
    if str(m.get("categoryId", "")) not in VALID_CATEGORIES: errors.append(f"categoryId {m.get('categoryId')!r} not in {sorted(VALID_CATEGORIES)}")


def build_body(m, publish_utc):
    status = {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True,
              "embeddable": True, "publicStatsViewable": True, "license": "youtube"}
    if publish_utc: status["publishAt"] = publish_utc
    snippet = {"title": m["title"], "description": m.get("description", ""), "tags": m.get("tags", []),
               "categoryId": str(m["categoryId"]), "defaultLanguage": m.get("defaultLanguage", "en"),
               "defaultAudioLanguage": m.get("defaultAudioLanguage", "en")}
    body = {"snippet": snippet, "status": status}
    if m.get("localizations"): body["localizations"] = m["localizations"]   # localized title/description (same set as the auto-dub languages)
    return body


# ---------- upload ----------
def resumable_insert(at, path, body):
    size = os.path.getsize(path)
    st, h, r = _http("POST", f"{UPLOAD_API}/videos", {"uploadType": "resumable", "part": "snippet,status" + (",localizations" if "localizations" in body else "")}, body=body,
                     headers={"authorization": "Bearer " + at, "x-upload-content-length": str(size), "x-upload-content-type": "video/mp4"})
    loc = {k.lower(): v for k, v in h.items()}.get("location")
    if st != 200 or not loc: raise Fail(5, f"upload init failed: {st} {str(r)[:300]}")
    offset, attempt = 0, 0
    with open(path, "rb") as f:
        while True:
            f.seek(offset); chunk = f.read(CHUNK)
            st, h, r = _http("PUT", loc, raw=chunk, timeout=600, headers={
                "authorization": "Bearer " + at, "content-length": str(len(chunk)),
                "content-range": f"bytes {offset}-{offset + len(chunk) - 1}/{size}"})
            if st in (200, 201): return r
            if st == 308:
                rng = {k.lower(): v for k, v in h.items()}.get("range")
                offset = int(rng.split("-")[1]) + 1 if rng else 0; attempt = 0
                log(f"  uploaded {100 * offset // size}%"); continue
            if st >= 500 and attempt < 5:
                attempt += 1; time.sleep(2 ** attempt)
                st2, h2, _ = _http("PUT", loc, raw=b"", headers={"authorization": "Bearer " + at, "content-range": f"bytes */{size}"})
                rng = {k.lower(): v for k, v in h2.items()}.get("range")
                offset = int(rng.split("-")[1]) + 1 if (st2 == 308 and rng) else 0; continue
            raise Fail(5, f"upload failed: {st} {str(r)[:300]}")


def upload_captions(at, vid, srt_path, lang):
    import uuid
    bd = uuid.uuid4().hex; meta = json.dumps({"snippet": {"videoId": vid, "language": lang, "name": "English" if lang == "en" else lang, "isDraft": False}}).encode()
    payload = (f"--{bd}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode() + meta +
               f"\r\n--{bd}\r\nContent-Type: application/x-subrip\r\n\r\n".encode() + open(srt_path, "rb").read() + f"\r\n--{bd}--\r\n".encode())
    st, _, r = _http("POST", f"{UPLOAD_API}/captions", {"uploadType": "multipart", "part": "snippet"}, raw=payload,
                     headers={"authorization": "Bearer " + at, "content-type": f"multipart/related; boundary={bd}"})
    return r.get("id") if st == 200 else f"ERROR {st} {str(r)[:200]}"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("metadata"); ap.add_argument("--variant", help="key in metadata 'variants' (e.g. v3, pen)")
    ap.add_argument("--publish-at-kst", help="override publish time, e.g. 2026-11-05T22:00 (KST)")
    ap.add_argument("--no-schedule", action="store_true", help="upload private without publishAt")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true", help="validate file, metadata, token and channel; upload nothing")
    g.add_argument("--confirm-upload", action="store_true", help="really upload (only after owner approval in chat)")
    a = ap.parse_args()
    errors, warns = [], []
    m = json.load(open(a.metadata)); mid = m.get("id", os.path.splitext(os.path.basename(a.metadata))[0])
    variants = m.get("variants", {})
    if a.variant:
        if a.variant not in variants: raise Fail(2, f"variant {a.variant!r} not in {sorted(variants)}")
        m = {**m, **variants[a.variant]}
    elif variants: raise Fail(2, f"--variant required, one of {sorted(variants)}")
    video = m.get("file"); video = video if not video or os.path.isabs(video) else os.path.join(REPO, video)
    vinfo = validate_video(video, errors, warns) if video else (errors.append("no 'file' in metadata") or {})
    validate_meta(m, errors, warns)
    pub_utc, pub_kst = (None, None) if a.no_schedule else parse_publish_at(a.publish_at_kst or m.get("publish_at_kst"), errors)
    body = build_body(m, pub_utc)
    rec_path = os.path.join(os.path.dirname(os.path.abspath(a.metadata)), f"{mid}.{a.variant or 'main'}.upload.json")
    if os.path.exists(rec_path) and a.confirm_upload: errors.append(f"already uploaded per {rec_path} - refusing to upload twice")
    log(f"== {mid} [{a.variant or '-'}] {'DRY RUN' if a.dry_run else 'UPLOAD'} ==")
    log("video:", os.path.relpath(video, REPO) if video else None, json.dumps(vinfo))
    log("title:", m.get("title"), f"({len(m.get('title', ''))} chars)")
    log("publishAt:", f"{pub_utc} (= {pub_kst})" if pub_utc else "none (stays private)")
    log("snippet:", json.dumps({k: v for k, v in body["snippet"].items() if k not in ("title", "description")}, ensure_ascii=False))
    log("status:", json.dumps(body["status"]))
    log("localizations:", f"{len(body.get('localizations', {}))} languages {sorted(body.get('localizations', {}))}" if body.get("localizations") else "none")
    log("description:", json.dumps(body["snippet"]["description"], ensure_ascii=False))
    log("first comment:", (json.dumps(m["firstComment"], ensure_ascii=False) + " -> NOT posted by this tool (pin it in Studio after the video is public)") if m.get("firstComment") else "none")
    log("Studio-only (manual):", "; ".join(STUDIO_ONLY))
    at, scopes, tinfo = access_token()
    log("token: refresh OK | scopes:", [s.rsplit("/", 1)[-1] for s in scopes], "| saved", tinfo["saved_at"],
        f"| refresh-token lifetime at save {tinfo['refresh_token_expires_in_days_at_save']} d" if tinfo["refresh_token_expires_in_days_at_save"] else "")
    cid, ctitle = check_channel(at); log(f"CHANNEL CHECK: OK {cid} ({ctitle})")
    srt = m.get("captions_srt"); can_caps = SCOPE_FORCE_SSL in scopes
    cap_plan = "none in metadata" if not srt else ("will upload" if can_caps else "SKIP (token lacks youtube.force-ssl)")
    if srt and not os.path.isfile(srt if os.path.isabs(srt) else os.path.join(REPO, srt)): warns.append(f"captions_srt missing: {srt}")
    log("captions:", cap_plan)
    for w in warns: log("WARN:", w)
    if errors:
        for e in errors: log("ERROR:", e)
        raise Fail(2, f"validation failed ({len(errors)} error(s)) - nothing uploaded")
    if a.dry_run: log("DRY RUN OK - nothing uploaded"); return 0
    # ---- real upload ----
    log("uploading (private) ...")
    v = resumable_insert(at, video, body); vid = v["id"]
    rec = {"id": vid, "url": f"https://youtube.com/shorts/{vid}", "studio": f"https://studio.youtube.com/video/{vid}/edit",
           "file": video, "variant": a.variant, "title": m["title"], "publishAt": pub_utc, "publishAt_kst": pub_kst,
           "uploaded_kst": dt.datetime.now(KST).isoformat(timespec="seconds"), "channel": cid}
    json.dump(rec, open(rec_path, "w"), ensure_ascii=False, indent=1)
    log("uploaded ->", vid)
    if SCOPE_FORCE_SSL in scopes or "https://www.googleapis.com/auth/youtube" in scopes:   # videos.update needs youtube/force-ssl
        st, _, r = _http("PUT", f"{API}/videos", {"part": "status"}, body={"id": vid, "status": body["status"]}, headers={"authorization": "Bearer " + at})
        rec["synthetic_update"] = r.get("status", {}).get("containsSyntheticMedia") if st == 200 else f"ERROR {st} {str(r)[:200]}"
    else:
        rec["synthetic_update"] = "skipped (token is upload+readonly; flag sent in videos.insert body; check Studio > Details > Altered content)"
    if srt and can_caps: rec["caption"] = upload_captions(at, vid, srt if os.path.isabs(srt) else os.path.join(REPO, srt), m.get("defaultLanguage", "en"))
    elif srt: rec["caption"] = "skipped: token lacks youtube.force-ssl"
    st, _, r = _http("GET", f"{API}/videos", {"part": "status,snippet", "id": vid}, headers={"authorization": "Bearer " + at})
    it = (r.get("items") or [{}])[0]; s = it.get("status", {})
    rec["verify"] = {"privacy": s.get("privacyStatus"), "publishAt": s.get("publishAt"), "madeForKids": s.get("madeForKids"),
                     "selfDeclaredMadeForKids": s.get("selfDeclaredMadeForKids"), "title": it.get("snippet", {}).get("title"),
                     "uploadStatus": s.get("uploadStatus")}
    json.dump(rec, open(rec_path, "w"), ensure_ascii=False, indent=1)
    log("VERIFY", json.dumps(rec["verify"], ensure_ascii=False)); log("record:", rec_path)
    return 0


RZ_UPLOADER = "/home/box/routinizer/rz_youtube_upload.py"


def unified_main():
    """Upload step -> routinizer unified uploader (2026-11-04, owner pt19u). Same CLI as before; the merged per-variant meta is written to
    publish/<id>.<variant|main>.unified.json and handed to rz_youtube_upload.py (channel profile "hidden": topic approval, QC pass
    (out/<id>/summary.json), local thumbnail_file, channel guard, private-first + publish gate, localizations, captions_srt, never twice).
    Legacy in-file uploader: RZ_LEGACY_UPLOAD=1 (main())."""
    ap = argparse.ArgumentParser(description="Hidden Systems upload -> rz_youtube_upload.py")
    ap.add_argument("metadata"); ap.add_argument("--variant"); ap.add_argument("--publish-at-kst"); ap.add_argument("--no-schedule", action="store_true")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true"); g.add_argument("--confirm-upload", action="store_true")
    a = ap.parse_args()
    m = json.load(open(a.metadata, encoding="utf-8")); mid = m.get("id", os.path.splitext(os.path.basename(a.metadata))[0])
    variants = m.get("variants", {})
    if a.variant:
        if a.variant not in variants: raise Fail(2, f"variant {a.variant!r} not in {sorted(variants)}")
        m = {**m, **variants[a.variant]}
    elif variants: raise Fail(2, f"--variant required, one of {sorted(variants)}")
    m.pop("variants", None)
    old_rec = os.path.join(os.path.dirname(os.path.abspath(a.metadata)), f"{mid}.{a.variant or 'main'}.upload.json")
    if os.path.exists(old_rec) and a.confirm_upload: raise Fail(2, f"already uploaded per {old_rec} - refusing to upload twice")
    m.setdefault("topic_id", mid)
    if a.publish_at_kst: m["publish_at_kst"] = a.publish_at_kst
    if a.no_schedule: m.pop("publish_at_kst", None); m.pop("publishAt", None); m["privacyStatus"] = "private"
    for k in ("file", "thumbnail_file", "captions_srt"):
        if m.get(k) and not os.path.isabs(m[k]): m[k] = os.path.join(REPO, m[k])
    um = os.path.join(os.path.dirname(os.path.abspath(a.metadata)), f"{mid}.{a.variant or 'main'}.unified.json")
    json.dump(m, open(um, "w"), ensure_ascii=False, indent=1)
    cmd = [sys.executable, RZ_UPLOADER, "upload", "--channel", "hidden", "--meta", um] + (["--video", m["file"]] if m.get("file") else [])
    if a.dry_run: cmd.append("--dry-run")
    log("-> unified uploader:", " ".join(cmd[1:]))
    return subprocess.run(cmd).returncode


if __name__ == "__main__":
    try: sys.exit(main() if os.environ.get("RZ_LEGACY_UPLOAD") == "1" else unified_main())
    except Fail as e: log("ABORT:", e); sys.exit(e.code)
