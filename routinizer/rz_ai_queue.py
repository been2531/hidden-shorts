#!/usr/bin/env python3
"""AI-step queue: wake the owning bot only for AI-only work, batched (owner pt21u: "각각 할일만 해서 토큰 최소화").
No AI, no network. Scripts do everything else (TTS, subtitles/srt, render, QC, upload, publish gate).

  rz_ai_queue.py scan [--dry-run]        # for every approved topic: which AI-only artifacts are missing -> enqueue/dedupe; done when they appear
  rz_ai_queue.py pending --bot hidden_systems|shorts_studio   # compact batch brief = the ONE message to send that bot
  rz_ai_queue.py status --channel hidden|globeflip --topic-id ID   # readiness dict (used by the render/upload watchers)
  rz_ai_queue.py loop --interval 1800    # supervisor watcher (scan every 30 min)

Queue: /home/box/routinizer/ai_queue/<bot>.jsonl, one line per item
Items stay until status is done/dropped (never expired or deleted; keep at least 8 days so a Tuesday 11:40 KST usage reset can retry a failed wake).
  {id, bot, channel, topic_id, step, needs:[...], paths:{...}, created_at, done_marker, status: pending|done, done_at}
AI-only steps: script (narration/storyboard text), assets (new 3D object JSON the storyboard references, Hidden), metadata
(title/description/tags), translations (GlobeFlip 24 / Hidden 20, real, title+description), thumbnail (image file).
"""
import argparse, datetime as dt, glob, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import rz_common as rz  # noqa: E402

ROOT = rz.ROOT
QDIR = os.path.join(ROOT, "ai_queue")
APPROVALS = os.path.join(ROOT, "approvals")
HS = os.environ.get("HS_REPO", "/workspace/autonomous-media-pipeline")
GF = os.environ.get("GF_EP_ROOT", "/workspace/next6/eng_test/country")
GF_SRT = GF + "/upload"
BOT = {"hidden": "hidden_systems", "globeflip": "shorts_studio"}
NLOC = {"hidden": 20, "globeflip": 24}
GF_LANGS = "ar de de-DE es es-US fr fr-FR hi id it ja ko ms nl pl pt pt-BR ru th tr uk vi zh-Hans zh-Hant".split()
HS_LANGS = "ar bn de es fr he hi id it ja ko ml nl pa pl pt ru ta te uk".split()
# fields geo_template/fc_post.py meta stage requires (flipcut.py build fails its meta stage without them)
FC_META_REQ = ("title", "description", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage", "containsSyntheticMedia", "playlistId", "firstComment")
GF_PLAYLIST = "PLPieavUuLBEo"
KST = dt.timezone(dt.timedelta(hours=9))


def _j(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return None


def real_locs(meta, n):
    locs = (meta or {}).get("localizations") or {}
    t = (meta or {}).get("title")
    real = [k for k, v in locs.items() if v.get("title") and v.get("description") and (k.startswith("en") or v["title"] != t)]
    return len(real) >= n, len(real)


def hidden_storyboard(tid):
    c = [p for p in glob.glob(f"{HS}/storyboards/{tid}_*.json") + glob.glob(f"{HS}/storyboards/{tid}.json")
         if not re.search(r"\.(approved|ready)\.json$|_shotplan\.json$", p)]
    return sorted(c)[0] if c else None


import rz_cadence  # noqa: E402


def next_slot(channel, tid):
    """Next free on-cadence slot (channels.json cadence), ignoring the topic's own booking."""
    s = rz_cadence.assigned(channel, tid) or rz_cadence.next_slot(channel, tid)
    s = s.astimezone(rz_cadence.KST) if s else None
    return (s.strftime("%Y-%m-%dT%H:%M") if channel == "hidden" else s.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")) if s else "?"


def slot_problem(channel, when, tid):
    if not when or rz_cadence.retired_wait(channel, when):   # retired hour far from publish: owner bot is already told; no wake
        return None
    return rz_cadence.check(channel, when, tid)


def hidden_status(tid):
    sb = hidden_storyboard(tid)
    s = _j(sb) if sb else None
    sid = (s or {}).get("id") or (os.path.basename(sb)[:-5] if sb else f"{tid}_<slug>")
    mp = f"{HS}/publish/{tid}.json"
    m = _j(mp)
    mp4 = f"{HS}/out/{sid}/{sid}.mp4"
    need, why = [], {}
    if not s or not str(s.get("status", "")).upper().startswith("READY") or not all(sc.get("narration") for sc in s.get("scenes", [])):
        need.append("script"); why["script"] = "storyboard missing / status not READY / scene without narration"
    objs = sorted({sc.get("visual", {}).get("object") for sc in (s or {}).get("scenes", []) if sc.get("visual", {}).get("object")})
    miss = [o for o in objs if not os.path.exists(f"{HS}/shotlib/objects/{o}.json")]
    if miss:
        need.append("assets"); why["assets"] = "missing shotlib objects: " + ", ".join(miss)
    if not m or not all(m.get(k) for k in ("title", "description", "tags", "categoryId", "publish_at_kst", "file")):
        need.append("metadata")
    elif slot_problem("hidden", m.get("publish_at_kst"), tid):
        need.append("metadata"); why["metadata"] = slot_problem("hidden", m.get("publish_at_kst"), tid)
    ok, n = real_locs(m, NLOC["hidden"])
    if not ok:
        need.append("translations"); why["translations"] = f"{n}/{NLOC['hidden']} real localizations"
    th = (m or {}).get("thumbnail_file")
    if not th or not os.path.exists(th if os.path.isabs(th) else os.path.join(HS, th)):
        need.append("thumbnail")
    return dict(channel="hidden", topic_id=tid, needs=need, why=why, storyboard=sb or f"{HS}/storyboards/{tid}_<slug>.json", storyboard_id=sid,
                meta=mp, mp4=mp4, objects=miss, render_ready=not ({"script", "assets"} & set(need)),
                upload_inputs_ready=not need, rendered=os.path.exists(mp4))


GGT_META_REQ = dict(categoryId="27", defaultLanguage="en", defaultAudioLanguage="en", containsSyntheticMedia=True, playlistId=GF_PLAYLIST,
                    privacyStatus="private")   # = ggt_build.py validate REQ_META (meta must NOT carry thumbnail_file)
GGT_SPEC = ("episode.json", "lines.json", "FACTCHECK.json", "scenes.py")


def is_ggt(ep):
    """GeoGlobeTales episode (ggt_template/ggt_build.py) = default for every GlobeFlip topic since 11/04 (t836u/t842u);
    only an episode with the old flipcut ep_ggt.py shim is not GGT (and that render path is disabled)."""
    return not os.path.exists(f"{ep}/ggt/ep_ggt.py") and not glob.glob(f"{ep}/render_*.py")


def ggt_mp4(ep):
    """The mp4 ggt_build's package stage reported (package.json), else build_summary.json, else None."""
    for f in (f"{ep}/package.json", f"{ep}/ggt/build_summary.json"):
        mp = (_j(f) or {}).get("mp4")
        if mp:
            return mp
    return None


def approval_slot_utc(ch, tid):
    s = rz_cadence.approval_slot(ch, tid)
    return rz_cadence.parse(s).strftime("%Y-%m-%dT%H:%M:%SZ") if s else None


def ggt_status(tid):
    """GGT: AI writes ggt/{episode,lines,FACTCHECK}.json + scenes.py + props/ + meta.json (24 loc, no thumbnail_file, no file,
    publishAt optional). Cover = hero video frame (thumb/cover_<slug>.jpg, written by the build) -> no thumbnail AI step.
    publishAt = meta.publishAt or the topic approval's planned_slot_kst (owner-approved plan)."""
    ep = f"{GF}/{tid}"; g = f"{ep}/ggt"
    m = _j(f"{ep}/meta.json"); e = _j(f"{g}/episode.json") or {}
    need, why = [], {}
    miss = [f for f in GGT_SPEC if not os.path.isfile(f"{g}/{f}")] + [f"props/{p}" for p in e.get("props", []) if not os.path.exists(f"{g}/props/{p}")]
    if miss:
        need.append("script"); why["script"] = "missing " + ", ".join(miss)
    pa = (m or {}).get("publishAt") or approval_slot_utc("globeflip", tid)
    bad = [k for k in ("title", "description", "tags", "firstComment") if not (m or {}).get(k)] + \
          [f"{k}={v!r}" for k, v in GGT_META_REQ.items() if (m or {}).get(k) != v] + (["thumbnail_file (not allowed)"] if "thumbnail_file" in (m or {}) else [])
    if not m or bad:
        need.append("metadata"); why["metadata"] = "meta.json " + (", ".join(bad) if m else "missing")
    elif not pa:
        need.append("metadata"); why["metadata"] = "no publishAt (meta) and no approval planned_slot_kst"
    elif slot_problem("globeflip", pa, tid):
        need.append("metadata"); why["metadata"] = slot_problem("globeflip", pa, tid)
    ok, n = real_locs(m, NLOC["globeflip"])
    if not ok:
        need.append("translations"); why["translations"] = f"{n}/{NLOC['globeflip']} real localizations"
    mp4 = ggt_mp4(ep)
    cover = f"{ep}/thumb/cover_{tid}.jpg"
    return dict(channel="globeflip", topic_id=tid, family="ggt", needs=need, why=why, meta=f"{ep}/meta.json", mp4=mp4, cover=cover,
                publish_at=pa, rendered=bool(mp4 and os.path.exists(mp4)), upload_inputs_ready=not need)


def globeflip_status(tid):
    ep = f"{GF}/{tid}"
    if is_ggt(ep):
        return ggt_status(tid)
    m = _j(f"{ep}/meta.json")
    need, why = [], {}
    if not (glob.glob(f"{ep}/lines.json") or glob.glob(f"{ep}/ggt/lines.json")):
        need.append("script")
    if not m or not all(m.get(k) for k in ("title", "description", "tags", "publishAt", "thumbnail_file", "firstComment", "file")):
        need.append("metadata")
    elif slot_problem("globeflip", m.get("publishAt"), tid):
        need.append("metadata"); why["metadata"] = slot_problem("globeflip", m.get("publishAt"), tid)
    elif os.path.exists(f"{ep}/ggt/ep_ggt.py") and [k for k in FC_META_REQ if not m.get(k) and m.get(k) is not False]:
        need.append("metadata"); why["metadata"] = "flipcut meta stage needs " + str([k for k in FC_META_REQ if not m.get(k) and m.get(k) is not False])
    ok, n = real_locs(m, NLOC["globeflip"])
    if not ok:
        need.append("translations"); why["translations"] = f"{n}/{NLOC['globeflip']} real localizations"
    th = (m or {}).get("thumbnail_file")
    if not th or not os.path.exists(th):
        need.append("thumbnail")
    mp4 = (m or {}).get("file")
    return dict(channel="globeflip", topic_id=tid, needs=need, why=why, meta=f"{ep}/meta.json", mp4=mp4,
                rendered=bool(mp4 and os.path.exists(mp4)), upload_inputs_ready=not need)


def status(channel, tid):
    return (hidden_status if channel == "hidden" else globeflip_status)(tid)


def approved_topics():
    for ch in ("hidden", "globeflip"):
        for p in sorted(glob.glob(f"{APPROVALS}/{ch}/*.approved.json")):
            a = _j(p) or {}
            if a.get("approved_by") and a.get("topic_id"):
                yield ch, a["topic_id"], a


def qpath(bot):
    return os.path.join(QDIR, bot + ".jsonl")


def load(bot):
    items = {}
    try:
        for line in open(qpath(bot), encoding="utf-8"):
            if line.strip():
                it = json.loads(line); items[it["id"]] = it
    except OSError:
        pass
    return items


def save(bot, items):
    os.makedirs(QDIR, exist_ok=True)
    tmp = qpath(bot) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for it in items.values():
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    os.replace(tmp, qpath(bot))


def scan(dry=False):
    out = {}
    for bot in BOT.values():
        out[bot] = load(bot)
    changes = []
    for ch, tid, a in approved_topics():
        bot = BOT[ch]; st = status(ch, tid); iid = f"{ch}:{tid}"
        it = out[bot].get(iid)
        if st["needs"]:
            paths = {k: st[k] for k in ("storyboard", "meta", "mp4") if st.get(k)}
            new = dict(id=iid, bot=bot, channel=ch, topic_id=tid, step="ai_batch", needs=st["needs"], why=st["why"], paths=paths,
                       topic=a.get("topic"), created_at=(it or {}).get("created_at") or rz.iso(),
                       done_marker="rz_ai_queue.py status reports needs=[] (all artifacts present)", status="pending")
            if not it or it.get("needs") != st["needs"] or it.get("status") != "pending":
                changes.append(f"{iid}: pending {st['needs']}")
            out[bot][iid] = new
        elif it and it.get("status") != "done":
            it.update(status="done", needs=[], done_at=rz.iso()); changes.append(f"{iid}: done")
    gq = (_j(os.path.join(ROOT, "flipcut", "publish_queue.json")) or {}).get("items", {})
    for it in out["shorts_studio"].values():   # cover items: done once the gate confirmed the Studio cover
        if it.get("step") == "cover" and it.get("status") == "pending":
            gs = (gq.get(it.get("videoId") or "") or {}).get("state")
            if gs in ("confirmed", "flipping", "scheduled", "published", "done_private", "done_external"):
                it.update(status="done", done_at=rz.iso(), gate_state=gs); changes.append(f"{it['id']}: done")
    if not dry:
        for bot, items in out.items():
            save(bot, items)
    return out, changes


def add_cover_item(tid, vid, cover, title=None, cover_t=None):
    """After a GlobeFlip GGT upload: one pending 'cover' item so Shorts Studio sets the hero-frame cover in Studio."""
    items = load("shorts_studio"); iid = f"globeflip:{tid}:cover:{vid}"   # one item per video (a re-upload gets its own)
    if iid in items:
        return items[iid]
    it = dict(id=iid, bot="shorts_studio", channel="globeflip", topic_id=tid, step="cover", videoId=vid, needs=["cover"],
              paths=dict(cover=cover), cover_t=cover_t, title=title, studio_edit=f"https://studio.youtube.com/video/{vid}/edit",
              created_at=rz.iso(), status="pending",
              done_marker="publish gate confirms the served thumbnail matches the cover file (flipcut/publish_queue.json state confirmed+)")
    items[iid] = it; save("shorts_studio", items)
    return it


def drop_items(bot, ids, reason):
    """Mark queue items dropped (never deleted; keep >= 8 days for usage-week retries)."""
    items = load(bot); n = 0
    for i in ids:
        if i in items and items[i].get("status") != "dropped":
            items[i].update(status="dropped", dropped_at=rz.iso(), dropped_reason=reason, prev_status=items[i].get("status")); n += 1
    save(bot, items); return n


SPEC = {
 "hidden": {
  "script": "Finish {storyboard}: every scene has final 'narration' (spoken text, ~140-160 wpm total 30-45 s), visual specs without 'todo'; set top-level \"status\": \"READY ...\". Same schema as storyboards/hs_008_undersea_cable.json.",
  "assets": "Create shotlib/objects/<name>.json for: {objects} (same schema as shotlib/objects/undersea_cable.json; parts/materials only).",
  "metadata": "Write {meta} (schema = publish/hs_008.json): id \"{tid}\", title (if {meta} already has a title, copy that exact string and do not expand it into a longer sentence; otherwise keyword-first, <=60 chars, emoji end), title_keywords, description (no URL, Sources line, 'Narration: AI voice', 4-5 hashtags), hashtags, tags, categoryId \"28\", defaultLanguage/defaultAudioLanguage \"en\", made_for_kids false, altered_content true, publish_at_kst \"{slot}\" (next free Tue/Thu/Sat cadence slot; the hour rotates 22:00/10:00/08:00/19:00 KST, never 03:00/06:00 - use exactly this), file \"out/{sid}/{sid}.mp4\".",
  "translations": "In {meta} add \"localizations\": 20 REAL translations (title+description) for " + " ".join(HS_LANGS) + " (no English copies).",
  "thumbnail": "Make the 9:16 thumbnail JPG (e.g. out/thumbs/{tid}_final.jpg, builder like tools/thumb_hs008.py) and set \"thumbnail_file\" in {meta}.",
 },
 "globeflip_ggt": {
  "script": "Write the GGT episode inputs ONLY (no render, no TTS run): {ep}/ggt/episode.json (with \"variant\", \"props\", \"length\" {{min 60,max 80}}, check_ignore pairs only for intended touches), {ep}/ggt/lines.json, {ep}/ggt/FACTCHECK.json (lines_sha = sha1(lines.json sorted)[:12], every claim verified/approx/fixed with an http source), {ep}/ggt/scenes.py (imports ggt_template/engine.py) and every prop in {ep}/ggt/props/. globeflip_render_watch runs `ggt_build.py build {tid}` and QCs it.",
  "metadata": "Fill {meta}: title (<=100, 'Why <place> <strange fact> + flag emojis'), description (no URL, Sources, 'Narration: AI voice', 4-5 hashtags), tags, firstComment, categoryId \"27\", defaultLanguage/defaultAudioLanguage \"en\", containsSyntheticMedia true, playlistId \"" + GF_PLAYLIST + "\", privacyStatus \"private\". NO thumbnail_file, NO file (the build's package.json gives the mp4); publishAt optional (default = approved slot {slot}).",
  "translations": "In {meta} add \"localizations\": 24 REAL translations (title+description) for " + " ".join(GF_LANGS) + " (no English copies).",
 },
 "globeflip": {
  "script": "Write the FlipCut GGT episode spec ONLY (no render, no TTS run): {ep}/ggt/ep_ggt.py (3-line shim, copy from almost-touch-countdown/ggt) + {ep}/ggt/episode.json + {ep}/ggt/lines.json + {ep}/ggt/FACTCHECK.json (every claim verified with a source URL; --release fails otherwise). globeflip_render_watch runs `flipcut.py build {tid} --release` (never --sync) and writes the QC file; lean render_*.py episodes are not auto-rendered.",
  "metadata": "Fill {meta}: topic_id \"{tid}\", title (<=100), description (no URL, Sources, 'Narration: AI voice', 4-5 hashtags), tags, categoryId \"27\", defaultLanguage/defaultAudioLanguage \"en\", madeForKids/selfDeclaredMadeForKids false, containsSyntheticMedia true, playlistId \"" + GF_PLAYLIST + "\", privacyStatus \"private\", publishAt \"{slot}\" (next free Mon/Wed/Fri 10:00 KST cadence slot, UTC - use exactly this), thumbnail_file, firstComment, file = the mp4 flipcut's package stage writes (normally \"{ep}/{tid}.mp4\"; QC is bound to that file), doNotUpload false when final.",
  "translations": "In {meta} add \"localizations\": 24 REAL translations (title+description) for " + " ".join(GF_LANGS) + " (no English copies).",
  "thumbnail": "Make {ep}/thumb/thumb_{tid}.jpg (1080x1920, v5 style; reference script /workspace/research/thumbs_v5/mk_c.py): cream background, Anton black keyword + teal hook line, ONE subject, keywords only (no sentences); flag-filled countries drawn large enough that the flag pattern reads at phone size. Set thumbnail_file in {meta}. Shorts Studio sets it in YouTube Studio after upload (never thumbnails.set; channels.json thumbnail_set stays null).",
 }}


def brief(bot):
    items = [it for it in load(bot).values() if it.get("status") == "pending"]
    if not items:
        return f"[{bot}] no pending AI steps."
    L = [f"[Routinizer → {bot}] AI-only batch ({len(items)} item(s)). Do ONLY these steps; scripts do TTS/srt/render/QC/upload/publish gate automatically after.",
         "Write files exactly at these paths; no uploads, no renders, no thumbnails.set, no xAI API. Done = `python3 /home/box/routinizer/rz_ai_queue.py status --channel C --topic-id T` shows needs [].", ""]
    for it in items:
        if it.get("step") == "cover":
            L.append(f"■ {it['channel']}/{it['topic_id']} — cover for {it.get('videoId')}")
            L.append(f"  - cover: in YouTube Studio ({it.get('studio_edit')}) upload EXACTLY {it['paths']['cover']} as the thumbnail "
                     f"(hero frame at {it.get('cover_t')} s). Never thumbnails.set. The publish gate compares the served thumbnail to this file "
                     "and schedules the Mon/Wed/Fri 10:00 KST publish only after it matches.")
            continue
        st = status(it["channel"], it["topic_id"])
        fmt = dict(storyboard=st.get("storyboard"), meta=st.get("meta"), tid=it["topic_id"], sid=st.get("storyboard_id", ""),
                   objects=", ".join(st.get("objects") or []), slot=next_slot(it["channel"], it["topic_id"]),
                   ep=os.path.dirname(st.get("meta", "")))
        L.append(f"■ {it['channel']}/{it['topic_id']} — {it.get('topic') or ''}")
        spec = SPEC["globeflip_ggt" if st.get("family") == "ggt" else it["channel"]]
        for n in st["needs"]:
            L.append(f"  - {n}: " + spec[n].format(**fmt) + (f"  ({st['why'][n]})" if n in st["why"] else ""))
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan"); s.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("pending"); p.add_argument("--bot", required=True)
    t = sub.add_parser("status"); t.add_argument("--channel", required=True); t.add_argument("--topic-id", required=True)
    lp = sub.add_parser("loop"); lp.add_argument("--interval", type=int, default=1800)
    a = ap.parse_args()
    if a.cmd == "scan":
        _, ch = scan(a.dry_run); print("\n".join(ch) or "no changes")
    elif a.cmd == "pending":
        print(brief(a.bot))
    elif a.cmd == "status":
        print(json.dumps(status(a.channel, a.topic_id), ensure_ascii=False, indent=1))
    else:
        st = rz.State("rz_ai_queue")
        while True:
            try:
                _, ch = scan()
                for c in ch:
                    if c.endswith("done"):
                        rz.log("rz_ai_queue", c)
                    else:
                        rz.alert(st, "ai_step_pending", c.split(":")[0] + ":" + c.split(":")[1], c, severity="info", repeat_hours=24)
                st.data["last_scan"] = rz.iso(); st.save()
                st.heartbeat(result="scanned", changes=len(ch))
            except Exception as e:  # noqa: BLE001
                rz.log("rz_ai_queue", f"scan error {type(e).__name__}: {e}")
                st.heartbeat(result="error", error=rz.scrub(str(e)[:200]))
            time.sleep(a.interval)


if __name__ == "__main__":
    main()
