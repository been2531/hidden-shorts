#!/usr/bin/env python3
"""Hidden publish-hour rotation stats (no AI, readonly YouTube Data API, stdlib only).
For every Hidden video whose publishAt >= cadence.rotation_start_kst, record viewCount once >=24h and once >=72h after
publishAt into state/hidden_slot_stats.json ("videos"). When every rotation hour (channels.json hidden.cadence.times_kst)
has >=2 videos with a 72h reading, write "summary": hours ranked by median 72h views (also logged).
API is called only when a reading is due (videos.list part=statistics,status, <=50 ids per call). Alerts only on failure.
  hidden_slot_stats.py --interval 3600   # LIVE loop (supervisor)
  hidden_slot_stats.py --once [--dry-run] | --show
Video sources: routinizer upload records uploads/hidden/*.json, gate queue (channel hidden), HS publish/*.upload.json."""
import argparse, datetime as dt, glob, json, os, statistics, sys, time, urllib.parse
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import rz_common as rz  # noqa: E402
import rz_cadence  # noqa: E402

NAME = "hidden_slot_stats"
ROOT = rz.ROOT
KST = rz_cadence.KST; UTC = dt.timezone.utc
MARKS = (("v24", 24), ("v72", 72))


def _j(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return None


def rotation_videos():
    """{video_id: {topic_id, publishAt(UTC Z), hour_kst}} for Hidden videos scheduled since rotation start."""
    c = rz_cadence.cadence("hidden") or {}
    start = rz_cadence.parse(c.get("rotation_start_kst")) if c.get("rotation_start_kst") else None
    found = {}
    def add(vid, topic, pa):
        t = rz_cadence.parse(pa) if (vid and pa) else None
        if t and (not start or t >= start):
            found[vid] = dict(topic_id=topic, publishAt=t.strftime("%Y-%m-%dT%H:%M:%SZ"), hour_kst=t.astimezone(KST).strftime("%H:%M"))
    for p in glob.glob(f"{ROOT}/uploads/hidden/*.json"):
        r = _j(p) or {}
        if r.get("video_id"):
            add(r["video_id"], r.get("topic_id"), r.get("intended_publishAt"))
    for vid, it in ((_j(f"{ROOT}/flipcut/publish_queue.json") or {}).get("items") or {}).items():
        if it.get("channel") == "hidden":
            add(vid, os.path.basename(str(it.get("meta") or "")).split(".")[0] or None, it.get("intended_publishAt"))
    for p in glob.glob(f"{rz_cadence.HS}/publish/hs_*.upload.json"):
        u = _j(p) or {}
        add(u.get("id") or u.get("videoId"), os.path.basename(p).split(".")[0], u.get("publishAt"))
    return found


def fetch(ids):
    import rz_youtube_upload as up
    p = up.profile("hidden"); at, _ = up.access_token(p)
    out = {}
    for i in range(0, len(ids), 50):
        q = urllib.parse.urlencode(dict(part="statistics,status,snippet", id=",".join(ids[i:i + 50]), maxResults=50))
        st, _, r = up.http("GET", f"{up.Y}/videos?{q}", at=at, ok=(200,))
        if st != 200:
            raise RuntimeError(f"videos.list HTTP {st}")
        for it in r.get("items", []):
            out[it["id"]] = it
    return out


def summarize(videos, hours):
    by = {h: [v["v72"]["views"] for v in videos.values()
              if v.get("hour_kst") == h and v.get("v72") and not v.get("excluded")] for h in hours}
    if not all(len(by[h]) >= 2 for h in hours):
        return None
    rank = sorted(hours, key=lambda h: -statistics.median(by[h]))
    return (f"{rz.iso()[:16]} KST Hidden publish-hour ranking by median 72h views: "
            + " > ".join(f"{h} KST ({statistics.median(by[h]):.0f}, n={len(by[h])})" for h in rank))


def _apply_api_status(rec, it, now, start):
    """Trust YouTube privacyStatus + publishedAt so a public video cannot keep a stale future publishAt."""
    stt = it.get("status") or {}
    priv = stt.get("privacyStatus")
    if priv:
        rec["privacyStatus"] = priv
    if priv == "public":
        published = (it.get("snippet") or {}).get("publishedAt")
        if published:
            rec["publishAt"] = published
            rec["hour_kst"] = rz_cadence.parse(published).astimezone(KST).strftime("%H:%M")
            rec["publishAt_source"] = "youtube_publishedAt"
            rec["listed_at"] = rz.iso(now)
            if start and rz_cadence.parse(published) < start:
                rec["excluded"] = "published_before_rotation_start"
        return
    if priv == "private" and stt.get("publishAt"):
        rec["publishAt"] = stt["publishAt"]
        rec["hour_kst"] = rz_cadence.parse(stt["publishAt"]).astimezone(KST).strftime("%H:%M")
        rec["publishAt_source"] = "youtube_scheduled"


def run(st, a, now=None, fetcher=fetch):
    now = now or dt.datetime.now(UTC)
    vids = st.data.setdefault("videos", {})
    c = rz_cadence.cadence("hidden") or {}
    start = rz_cadence.parse(c.get("rotation_start_kst")) if c.get("rotation_start_kst") else None
    for vid, info in rotation_videos().items():
        cur = vids.setdefault(vid, {})
        if cur.get("privacyStatus") == "public" and cur.get("publishAt_source") == "youtube_publishedAt":
            if not cur.get("topic_id") and info.get("topic_id"):
                cur["topic_id"] = info["topic_id"]
            continue  # do not overwrite an API-confirmed public timestamp with a stale intended_publishAt
        cur.update(info)
    due = {}
    sync = []
    for vid, v in vids.items():
        if v.get("gone"):
            continue
        pa = v.get("publishAt")
        if not pa:
            continue
        age_h = (now - rz_cadence.parse(pa)).total_seconds() / 3600
        if age_h < 0 and v.get("privacyStatus") != "public":
            sync.append(vid)  # future intended slot: confirm it is not already public
        if v.get("excluded"):
            continue
        for k, h in MARKS:
            if age_h >= h and not v.get(k):
                due.setdefault(vid, []).append(k)
    fetch_ids = sorted(set(due) | set(sync))
    if fetch_ids and not a.dry_run:
        items = fetcher(fetch_ids)
        for vid in fetch_ids:
            it = items.get(vid)
            if not it:
                if vid in due:
                    vids[vid]["gone"] = rz.iso(now)
                continue
            _apply_api_status(vids[vid], it, now, start)
            if vids[vid].get("excluded"):
                continue
            if (it.get("status") or {}).get("privacyStatus") != "public":
                continue   # not live yet (gate pending / still private): try again next cycle
            ks = due.get(vid) or []
            if not ks:
                continue
            views = int((it.get("statistics") or {}).get("viewCount", 0))
            for k in ks:
                vids[vid][k] = dict(views=views, at=rz.iso(now),
                                    likes=int((it.get("statistics") or {}).get("likeCount", 0)),
                                    late_h=round((now - rz_cadence.parse(vids[vid]["publishAt"])).total_seconds() / 3600 - dict(MARKS)[k], 1))
    hours = rz_cadence.times(rz_cadence.cadence("hidden"))
    s = summarize(vids, hours)
    if s and s != st.data.get("summary"):
        st.data["summary"] = s; st.data["history"].append(s); rz.log(NAME, s)
    st.heartbeat(result="ok", tracked=len(vids), due=sum(map(len, due.values())), dry_run=a.dry_run)
    rz.log(NAME, f"tracked {len(vids)} rotation videos, readings due {sum(map(len, due.values()))}{' (dry-run)' if a.dry_run else ''}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true"); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--show", action="store_true"); ap.add_argument("--interval", type=int, default=3600)
    a = ap.parse_args()
    if a.show:
        d = _j(os.path.join(ROOT, "state", NAME + ".json")) or {}
        for vid, v in sorted((d.get("videos") or {}).items(), key=lambda x: x[1].get("publishAt", "")):
            extra = (" EXCLUDED "+v["excluded"] if v.get("excluded") else "") + ((" "+v.get("privacyStatus")) if v.get("privacyStatus") else "")
            print(v.get("topic_id"), vid, v.get("hour_kst"), "24h:", (v.get("v24") or {}).get("views"), "72h:", (v.get("v72") or {}).get("views"), extra.strip())
        print(d.get("summary") or "summary: need >=2 videos with 72h views per rotation hour")
        return
    with rz.SingleInstance(NAME + ("_dry" if a.dry_run else "")):
        st = rz.State(NAME + ("_dry" if a.dry_run else ""))
        while True:
            try:
                run(st, a)
            except Exception as ex:  # noqa: BLE001
                rz.alert(st, "watcher_error", "cycle", rz.scrub(f"{type(ex).__name__}: {str(ex)[:300]}"), severity="error",
                         repeat_hours=24, dry_run=a.dry_run)
                st.heartbeat(result="error", error=rz.scrub(str(ex)[:300]))
            st.save()
            if a.once:
                break
            time.sleep(a.interval)


if __name__ == "__main__":
    main()
