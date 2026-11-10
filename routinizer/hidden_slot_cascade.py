#!/usr/bin/env python3
"""Hidden Systems one-off trending-batch slot cascade (no AI).

Plan file: hidden_slot_plan.json (not hard-coded). This batch may use non-Tue/Thu/Sat
days listed there; global Hidden cadence stays Tue/Thu/Sat.

  hidden_slot_cascade.py --simulate   # dry-run on-time + not-ready fallback (never writes YouTube)
  hidden_slot_cascade.py --once [--dry-run]

Rules:
  - Move an evergreen publishAt only after its trending replacement is uploaded AND scheduled.
  - Then ripple remaining evergreens tail-first so no KST date ends with two videos.
  - Never clear an evergreen publishAt; never touch a public video; never delete.
  - Status PUT keeps privacy=private, selfDeclaredMadeForKids, containsSyntheticMedia;
    snippet is not sent. If the API omits containsSyntheticMedia, send true so a PUT
    does not reset the AI-content label (same as flipcut_publish_gate).
  - Readiness cutoff = plan.readiness_cutoff_hours (6): if the trending video is not
    uploaded+scheduled by (slot - 6h), the evergreen keeps the date and the trending
    episode takes the next free day (any day through batch_daily_until_kst, then Tue/Thu/Sat).
  - Do not apply a move unless a trending video is already uploaded+scheduled.
"""
from __future__ import annotations

import argparse, datetime as dt, json, os, sys
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import rz_common as rz  # noqa: E402
import rz_cadence as cad  # noqa: E402
import rz_publish_hold as ph  # noqa: E402

NAME = "hidden_slot_cascade"
PLAN_PATH = os.environ.get("HS_SLOT_PLAN", os.path.join(HERE, "hidden_slot_plan.json"))
KST, UTC = cad.KST, cad.UTC
STATUS_READ_ONLY = ("uploadStatus", "failureReason", "rejectionReason", "madeForKids")


def _j(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return None


def load_plan(path=None):
    return _j(path or PLAN_PATH) or {}


def plan_items(plan=None):
    plan = plan if plan is not None else load_plan()
    out = {}
    for tid, sl in (plan.get("keep") or {}).items():
        out[tid] = dict(topic_id=tid, kind="keep", slot_kst=sl, displaces=None)
    for it in plan.get("trending") or []:
        out[it["topic_id"]] = dict(it, kind="trending")
    for it in plan.get("evergreen") or []:
        out[it["topic_id"]] = dict(it, kind="evergreen")
    return out


def slot_dt(kst):
    return cad.parse(kst)


def kdate(when):
    return cad.parse(when).astimezone(KST).date() if not isinstance(when, dt.date) or isinstance(when, dt.datetime) else when


def _kdate(when):
    t = cad.parse(when) if not isinstance(when, dt.datetime) else when
    return t.astimezone(KST).date()


def cutoff_hours(plan=None):
    return int((plan or load_plan()).get("readiness_cutoff_hours") or 6)


def daily_until(plan=None):
    s = (plan or load_plan()).get("batch_daily_until_kst") or "2026-11-18"
    return dt.date.fromisoformat(s[:10])


def holders_by_date(current):
    """current: {topic_id: slot_kst} -> {date: topic_id} (one_per_date)."""
    by = {}
    for tid, sl in current.items():
        if sl:
            by[_kdate(sl)] = tid
    return by


def displace_chain(trending_id, current, plan=None):
    """Evergreen moves needed after `trending_id` is scheduled, tail-first.

    Walk: holder of T's target date must move to its plan dest; if that dest date is
    held by someone else, they must move too. Returned last-to-first so the empty
    destination (e.g. 12/01 or 11/26) is filled before we vacate the previous date.
    """
    items = plan_items(plan)
    t = items.get(trending_id) or {}
    target = t.get("slot_kst")
    if not target:
        return []
    dest_of = {tid: it["slot_kst"] for tid, it in items.items() if it.get("kind") == "evergreen"}
    by = holders_by_date({k: v for k, v in current.items() if k != trending_id})
    moves, seen = [], set()
    holder = by.get(_kdate(target))
    while holder and holder != trending_id:
        if holder in seen:
            raise RuntimeError(f"slot-plan cycle involving {holder}")
        seen.add(holder)
        dest = dest_of.get(holder)
        if not dest:
            break
        moves.append(dict(topic_id=holder, from_kst=current.get(holder), to_kst=dest,
                          reason=f"make room for cascade after {trending_id}"))
        holder = by.get(_kdate(dest))
        if holder in {m["topic_id"] for m in moves}:
            holder = None
    moves.reverse()
    return moves


def reserved_dates(plan, skip_topics=(), kinds=("keep", "trending")):
    """Dates still reserved by the plan. Evergreen destinations are omitted — they
    only count once someone actually sits there (`current`)."""
    out = set()
    for tid, it in plan_items(plan).items():
        if tid in skip_topics or not it.get("slot_kst"):
            continue
        if kinds and it.get("kind") not in kinds:
            continue
        out.add(_kdate(it["slot_kst"]))
    return out


def next_free_day(after_kst, current, plan=None, extra_skip=()):
    """Next free KST date after after_kst: daily through batch_daily_until, then Tue/Thu/Sat."""
    plan = plan or load_plan()
    after = cad.parse(after_kst).astimezone(KST)
    occupied = {_kdate(sl) for sl in current.values() if sl}
    occ = occupied | reserved_dates(plan, skip_topics=extra_skip)
    hours = cad.times(cad.cadence("hidden") or {"times_kst": ["22:00", "10:00", "08:00", "19:00"]})
    d = after.date() + dt.timedelta(days=1)
    until = daily_until(plan)
    for n in range(120):
        daily = d <= until
        if daily or d.isoweekday() in (2, 4, 6):
            if d not in occ:
                hh, mm = map(int, hours[n % len(hours)].split(":"))
                return dt.datetime(d.year, d.month, d.day, hh, mm, tzinfo=KST)
        d += dt.timedelta(days=1)
    return None


def too_late(slot_kst, now, plan=None):
    t = cad.parse(slot_kst)
    return (t - now).total_seconds() < cutoff_hours(plan) * 3600


def simulate(current, ready, now=None, plan=None):
    """Return {actions: [...], current: final occupancy} without writing.

    ready: set of trending topic_ids that are uploaded AND scheduled (or treated as
    becoming so in this dry-run step, for the on-time scenario).
    """
    plan = plan or load_plan()
    items = plan_items(plan)
    now = now or dt.datetime.now(UTC)
    cur = dict(current)
    actions = []
    late = []
    for it in plan.get("trending") or []:
        tid = it["topic_id"]
        slot = it["slot_kst"]
        if tid in ready:
            # `ready` means uploaded+scheduled in time for this scenario (even if `now` is later).
            moves = displace_chain(tid, cur, plan)
            actions.append(dict(op="schedule_trending", topic_id=tid, to_kst=slot,
                                note="trending uploaded+scheduled at planned slot"))
            cur[tid] = slot
            for mv in moves:
                if mv["from_kst"] == mv["to_kst"]:
                    continue
                actions.append(dict(op="move_evergreen", **mv))
                cur[mv["topic_id"]] = mv["to_kst"]
        elif too_late(slot, now, plan):
            late.append(it)
        else:
            actions.append(dict(op="wait", topic_id=tid, slot_kst=slot,
                                note="trending not yet uploaded; no publishAt moves"))
    # Fallbacks after on-track placements so we do not land on a date another ready
    # trending cascade just filled (e.g. 11/26 after hs_019).
    for it in late:
        tid, slot = it["topic_id"], it["slot_kst"]
        fb = next_free_day(slot, cur, plan, extra_skip=(tid,))
        fb_s = fb.strftime("%Y-%m-%dT%H:%M") if fb else None
        actions.append(dict(op="fallback_trending", topic_id=tid, missed_kst=slot, to_kst=fb_s,
                            note=f"not uploaded+scheduled {cutoff_hours(plan)}h before slot; evergreen keeps the date"))
        if fb_s:
            cur[tid] = fb_s
    return dict(actions=actions, current=cur)


def known_video_ids(plan=None):
    plan = plan or load_plan()
    ids = {}
    for it in plan.get("evergreen") or []:
        if it.get("video_id"):
            ids[it["topic_id"]] = it["video_id"]
    for p in __import__("glob").glob(os.path.join(rz.ROOT, "uploads", "hidden", "*.json")):
        r = _j(p) or {}
        if r.get("topic_id") and r.get("video_id") and r.get("state") != "superseded" and not ph.video_is_held(r["video_id"]):
            ids.setdefault(r["topic_id"], r["video_id"])
    q = (_j(os.path.join(rz.ROOT, "flipcut", "publish_queue.json")) or {}).get("items") or {}
    for vid, it in q.items():
        if ph.video_is_held(vid) or it.get("state") in ("held", "superseded"):
            continue
        if it.get("channel") == "hidden":
            meta = os.path.basename(str(it.get("meta") or ""))
            tid = meta.split(".")[0] if meta.startswith("hs_") else None
            if tid:
                ids.setdefault(tid.replace("hs_", "hs_")[:6] if False else (it.get("topic_id") or tid), vid)
            # meta like hs_009.main.unified.json
            if meta.startswith("hs_"):
                ids.setdefault(meta.split(".")[0], vid)
    return ids


def current_from_state():
    """Occupancy from gate + upload records + plan video ids. API overlay applied by current_from_youtube when available."""
    cur = {}
    q = (_j(os.path.join(rz.ROOT, "flipcut", "publish_queue.json")) or {}).get("items") or {}
    for vid, it in q.items():
        if it.get("channel") != "hidden" or it.get("state") in ("missing", "superseded", "done_external", "held"):
            continue
        if ph.video_is_held(vid):
            continue
        pa = it.get("intended_publishAt")
        meta = os.path.basename(str(it.get("meta") or ""))
        tid = meta.split(".")[0] if meta.startswith("hs_") else None
        if tid and pa:
            cur[tid] = cad.parse(pa).astimezone(KST).strftime("%Y-%m-%dT%H:%M")
    for p in __import__("glob").glob(os.path.join(rz.ROOT, "uploads", "hidden", "*.json")):
        r = _j(p) or {}
        if r.get("state") in ("failed", "superseded") or ph.video_is_held(r.get("video_id")):
            continue
        tid, pa = r.get("topic_id"), r.get("intended_publishAt")
        if tid and pa and tid not in cur:
            cur[tid] = cad.parse(pa).astimezone(KST).strftime("%Y-%m-%dT%H:%M")
    return cur


def current_from_youtube(ids_by_topic):
    """Read-only videos.list; private+publishAt become occupancy. Public videos are omitted (not scheduled)."""
    sys.path.insert(0, "/home/box/routinizer/repos/flipcut-archive-routinizer/routinizer")
    import flipcut_publish_gate as gate  # noqa: E402
    at, _ = gate.channel_auth("hidden")
    inv = {v: k for k, v in ids_by_topic.items()}
    vids = gate.list_videos(at, list(ids_by_topic.values()))
    cur, public = {}, {}
    for vid, v in vids.items():
        tid = inv.get(vid)
        st = v.get("status") or {}
        priv = st.get("privacyStatus")
        if priv == "public":
            pub = (v.get("snippet") or {}).get("publishedAt")
            public[tid or vid] = dict(privacy="public", publishedAt=pub, video_id=vid)
            continue
        pa = st.get("publishAt")
        if tid and priv == "private" and pa:
            cur[tid] = cad.parse(pa).astimezone(KST).strftime("%Y-%m-%dT%H:%M")
    return cur, public


def uploaded_scheduled(tid, ids_by_topic, youtube_cur):
    return tid in youtube_cur or (tid in ids_by_topic and tid in youtube_cur)


def put_publish_at(video_id, new_kst, dry=True):
    """Change only publishAt. Refuses public videos. dry=True never writes."""
    if ph.video_is_held(video_id):
        raise RuntimeError(f"{video_id} is on publish hold - will not change publishAt")
    if dry:
        return dict(ok=True, dry_run=True, video_id=video_id, publishAt=new_kst)
    sys.path.insert(0, "/home/box/routinizer/repos/flipcut-archive-routinizer/routinizer")
    import flipcut_publish_gate as gate  # noqa: E402
    at, _ = gate.channel_auth("hidden")
    got = gate.list_videos(at, [video_id]).get(video_id)
    if not got:
        raise RuntimeError(f"video {video_id} not found")
    st = dict(got.get("status") or {})
    if st.get("privacyStatus") == "public":
        raise RuntimeError(f"{video_id} is public - will not change publishAt")
    keep = {k: v for k, v in st.items() if k not in STATUS_READ_ONLY and k not in ("privacyStatus", "publishAt")}
    keep["privacyStatus"] = "private"
    keep["selfDeclaredMadeForKids"] = st.get("selfDeclaredMadeForKids", st.get("madeForKids", False))
    if "containsSyntheticMedia" in st:
        keep["containsSyntheticMedia"] = st["containsSyntheticMedia"]
    else:
        keep["containsSyntheticMedia"] = True  # list omits it; omitting on PUT would reset the label
    pa = cad.parse(new_kst).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    keep["publishAt"] = pa
    gate.api_put_status(at, video_id, keep)
    return dict(ok=True, video_id=video_id, publishAt=pa)


def live_ready(plan=None):
    """Trending topic_ids that already have a YouTube video scheduled (publishAt set)."""
    plan = plan or load_plan()
    ids = known_video_ids(plan)
    try:
        cur, _pub = current_from_youtube(ids)
    except Exception:
        cur = current_from_state()
    return {it["topic_id"] for it in (plan.get("trending") or []) if it["topic_id"] in cur}, cur


def run(dry=True, now=None, plan=None):
    """Apply moves only for trending episodes already uploaded+scheduled. Default dry=True."""
    plan = plan or load_plan()
    ids = known_video_ids(plan)
    try:
        cur, public = current_from_youtube(ids)
    except Exception as e:
        rz.log(NAME, f"youtube read failed ({type(e).__name__}); using local state")
        cur, public = current_from_state(), {}
    ready = {it["topic_id"] for it in (plan.get("trending") or []) if it["topic_id"] in cur}
    sim = simulate(cur, ready, now=now or dt.datetime.now(UTC), plan=plan)
    applied = []
    if not ready:
        rz.log(NAME, "no trending video uploaded+scheduled yet; no publishAt moves")
        return dict(sim, applied=applied, dry_run=dry, public=public)
    if dry:
        rz.log(NAME, f"dry-run {len(sim['actions'])} action(s), ready={sorted(ready)}")
        return dict(sim, applied=applied, dry_run=True, public=public)
    # live writes: only move_evergreen after a schedule_trending for an already-ready topic
    for act in sim["actions"]:
        if act["op"] != "move_evergreen":
            continue
        tid = act["topic_id"]
        vid = ids.get(tid)
        if not vid:
            rz.log(NAME, f"skip move {tid}: no video_id"); continue
        if tid in public or (public.get(tid) or {}).get("privacy") == "public":
            rz.log(NAME, f"skip move {tid}: video is public"); continue
        applied.append(put_publish_at(vid, act["to_kst"], dry=False))
        rz.log(NAME, f"moved {tid} {vid} {act.get('from_kst')} -> {act['to_kst']}")
    return dict(sim, applied=applied, dry_run=False, public=public)


def _print_sim(title, result):
    print("==", title)
    for a in result["actions"]:
        print(" ", json.dumps(a, ensure_ascii=False))
    print(" occupancy:")
    for tid, sl in sorted(result["current"].items(), key=lambda x: x[1] or ""):
        print(f"  {sl}  {tid}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--simulate", action="store_true", help="dry-run on-time cascade and not-ready fallback; never writes")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--dry-run", action="store_true", default=False)
    a = ap.parse_args()
    plan = load_plan()
    if a.simulate:
        ids = known_video_ids(plan)
        try:
            cur, public = current_from_youtube(ids)
            print("live occupancy (read-only):", json.dumps(cur, ensure_ascii=False))
            if public:
                print("public (not scheduled):", json.dumps({k: v.get("publishedAt") for k, v in public.items()}, ensure_ascii=False))
        except Exception as e:
            cur = current_from_state()
            print("local occupancy (youtube read failed:", type(e).__name__ + "):", json.dumps(cur, ensure_ascii=False))
        trending = [it["topic_id"] for it in plan.get("trending") or []]
        # on-time: pretend each trending becomes ready just before its slot
        now = dt.datetime(2026, 11, 12, 6, 0, tzinfo=UTC)  # well before first trending slot
        _print_sim(f"ON-TIME (all trending ready, now={now.isoformat()}, cutoff={cutoff_hours(plan)}h)",
                   simulate(cur, set(trending), now=now, plan=plan))
        # not-ready: hs_017 misses 11/14 10:00 (cutoff 6h => after 2026-11-14 01:00 UTC = 10:00-6h KST)
        now_late = cad.parse("2026-11-14T10:00").astimezone(UTC) - dt.timedelta(hours=cutoff_hours(plan) - 1)
        ready_except = {t for t in trending if t != "hs_017"}
        _print_sim(f"NOT-READY hs_017 (now={now_late.astimezone(KST).isoformat()} KST, others on time)",
                   simulate(cur, ready_except, now=now_late, plan=plan))
        print("cutoff_hours", cutoff_hours(plan), "(upload+schedule must finish this long before the slot)")
        return
    r = run(dry=a.dry_run or not a.once, now=dt.datetime.now(UTC), plan=plan)
    print(json.dumps({k: r[k] for k in ("actions", "applied", "dry_run") if k in r}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
