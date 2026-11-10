#!/usr/bin/env python3
"""Posting cadence per channel (channels.json "cadence") + slot picker. No network.
  rz_cadence.py next --channel hidden|globeflip [--exclude-topic T]   # next free on-cadence slot (KST + UTC)
  rz_cadence.py taken --channel C                                     # known booked slots and their sources
  rz_cadence.py hours --channel C                                     # hour-rotation usage (times_kst channels)
cadence keys: days_iso, time_kst (single hour) OR times_kst (hour rotation, any listed hour accepted), one_per_date
(one video per KST date), rotation_start_kst (bookings from here count toward rotation balance), min_lead_hours.
Booked slots come from: publish gate queue (intended_publishAt), routinizer upload records, Hidden publish/*.json +
*.upload.json, topic approvals' planned_slot_kst, GlobeFlip country/*/meta.json + upload.json, and the last live read-back (dryrun/live_settings_*.json)."""
import argparse, datetime as dt, glob, json, os, sys
HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.environ.get("ROUTINIZER_HOME", "/home/box/routinizer")
CHANNELS = os.environ.get("RZ_CHANNELS", os.path.join(HERE, "channels.json"))
KST = dt.timezone(dt.timedelta(hours=9)); UTC = dt.timezone.utc
HS = os.environ.get("HS_REPO", "/workspace/autonomous-media-pipeline")
GF = os.environ.get("GF_EP_ROOT", "/workspace/next6/eng_test/country")
PLAN_PATH = os.environ.get("HS_SLOT_PLAN", os.path.join(HERE, "hidden_slot_plan.json"))


def _j(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return None


def cadence(ch):
    return (_j(CHANNELS) or {}).get(ch, {}).get("cadence")


def load_slot_plan():
    return _j(os.environ.get("HS_SLOT_PLAN", PLAN_PATH)) or {}


def plan_item(topic):
    p = load_slot_plan()
    if not topic:
        return None
    keep = p.get("keep") or {}
    if topic in keep:
        return {"topic_id": topic, "kind": "keep", "slot_kst": keep[topic], "displaces": None}
    for group in ("trending", "evergreen"):
        for it in p.get(group) or []:
            if it.get("topic_id") == topic:
                return it
    return None


def plan_slot(ch, topic):
    p = load_slot_plan()
    if (p.get("channel") or "hidden") != ch:
        return None
    it = plan_item(topic)
    return parse(it["slot_kst"]) if it and it.get("slot_kst") else None


def plan_displaces(ch, topic):
    """If topic is a planned trending item, the evergreen it replaces (or None)."""
    if (load_slot_plan().get("channel") or "hidden") != ch:
        return None
    return (plan_item(topic) or {}).get("displaces")


def plan_displaced_by(ch, topic):
    """If topic is an evergreen that a trending item will replace, that trending id."""
    p = load_slot_plan()
    if (p.get("channel") or "hidden") != ch:
        return None
    for it in p.get("trending") or []:
        if it.get("displaces") == topic:
            return it.get("topic_id")
    return None


def parse(s):
    """UTC 'Z' / offset ISO, or naive KST 'YYYY-MM-DDTHH:MM' -> aware UTC datetime."""
    if not s:
        return None
    t = dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    return (t if t.tzinfo else t.replace(tzinfo=KST)).astimezone(UTC)


def times(c):
    return list(c.get("times_kst") or [c["time_kst"]])


def on_cadence(ch, when):
    c = cadence(ch); t = parse(when) if isinstance(when, str) else when
    if not c or not t:
        return True
    k = t.astimezone(KST)
    return k.isoweekday() in c["days_iso"] and k.strftime("%H:%M") in times(c) and k.second == 0


def retired(ch, when):
    """True if `when` is on a posting day at a retired (no longer allowed) hour, e.g. Hidden 03:00/06:00 before the meta is fixed."""
    c = cadence(ch); t = parse(when) if isinstance(when, str) else when
    if not c or not t:
        return False
    k = t.astimezone(KST)
    return k.isoweekday() in c["days_iso"] and k.strftime("%H:%M") in (c.get("retired_times_kst") or [])


def retired_wait(ch, when, now=None):
    """Retired hour AND publish is still more than retired_alert_within_hours away -> just wait (no alert, no upload)."""
    if not retired(ch, when):
        return False
    t = parse(when) if isinstance(when, str) else when
    lim = (cadence(ch) or {}).get("retired_alert_within_hours", 24)
    return (t - (now or dt.datetime.now(UTC))).total_seconds() > lim * 3600


def approval_slot(ch, topic):
    """planned_slot_kst from approvals/<ch>/<topic>.approved.json (owner-approved plan, e.g. GlobeFlip t819s3388), or None."""
    if not topic:
        return None
    a = _j(os.path.join(ROOT, "approvals", ch, f"{topic}.approved.json")) or {}
    s = a.get("planned_slot_kst") if a.get("approved_by") else None
    return s if s and "T" in str(s) else None


def assigned(ch, topic):
    """Planned slot: hidden_slot_plan.json, else cadence.rotation_assign, else the topic approval's planned_slot_kst."""
    ps = plan_slot(ch, topic)
    if ps:
        return ps
    a = ((cadence(ch) or {}).get("rotation_assign") or {}).get(str(topic or "")) if topic else None
    a = a or approval_slot(ch, topic)
    return parse(a) if a and "T" in a else None


def _kdate(key):
    return parse(key).astimezone(KST).date()


def conflicts(ch, t, topic=None, booked=None):
    """Bookings by OTHER topics that clash with t: same exact slot, or (one_per_date) same KST date."""
    c = cadence(ch) or {}; booked = taken(ch) if booked is None else booked
    keyt = t.strftime("%Y-%m-%dT%H:%M:%SZ"); d = t.astimezone(KST).date(); out = []
    for k, ents in booked.items():
        if k == keyt or (c.get("one_per_date") and _kdate(k) == d):
            if topic and topic_matches(ents, topic):
                continue
            disp = plan_displaces(ch, topic)
            replaced_by = plan_displaced_by(ch, topic)
            out += [(tp, src, k) for tp, src in ents
                    if not (topic and topic in tp)
                    and not (disp and disp in tp)
                    and not (replaced_by and replaced_by in tp)]
    return out


def hour_usage(ch, exclude_topic=None, booked=None):
    """-> ({hour: n}, last_hour) over bookings since rotation_start_kst (one count per booked slot)."""
    c = cadence(ch) or {}; booked = taken(ch) if booked is None else booked
    hs = times(c); start = parse(c.get("rotation_start_kst")) if c.get("rotation_start_kst") else None
    use = {h: 0 for h in hs}; last = None
    for k in sorted(booked):
        if exclude_topic and topic_matches(booked[k], exclude_topic):
            continue
        t = parse(k)
        if start and t < start:
            continue
        h = t.astimezone(KST).strftime("%H:%M")
        if h in use:
            use[h] += 1; last = h
    return use, last


def pick_hour(ch, exclude_topic=None, booked=None):
    """Least-used rotation hour; ties -> next in rotation order after the most recently booked hour."""
    hs = times(cadence(ch))
    use, last = hour_usage(ch, exclude_topic, booked)
    i0 = (hs.index(last) + 1) if last in hs else 0
    order = hs[i0:] + hs[:i0]
    return min(order, key=lambda h: (use[h], order.index(h)))


def taken(ch):
    """{utc_iso: [(topic, source)]}"""
    out = {}
    def add(when, topic, src):
        t = parse(when) if when else None
        if t:
            out.setdefault(t.strftime("%Y-%m-%dT%H:%M:%SZ"), []).append((str(topic), src))
    q = (_j(f"{ROOT}/flipcut/publish_queue.json") or {}).get("items", {})
    for vid, it in q.items():
        if it.get("channel", "globeflip") == ch and it.get("state") not in ("missing", "superseded", "done_external"):
            add(it.get("intended_publishAt"), (it.get("meta") or vid), f"gate queue {vid}")
    for p in glob.glob(f"{ROOT}/uploads/{ch}/*.json"):
        r = _j(p) or {}
        if r.get("state") not in ("failed", "superseded"):
            add(r.get("intended_publishAt"), r.get("topic_id"), "rz upload record")
    if ch == "hidden":
        for p in glob.glob(f"{HS}/publish/hs_*.json"):
            m = _j(p) or {}
            if p.endswith(".upload.json"):
                add(m.get("publishAt"), os.path.basename(p).split(".")[0], "hidden upload record")
            elif not p.endswith((".thumbnail.json", ".unified.json")) and "DRAFT" not in str(m.get("status", "")):
                add(m.get("publish_at_kst"), m.get("id"), "hidden publish meta")
    else:
        for p in glob.glob(f"{GF}/*/meta.json"):
            m = _j(p) or {}; slug = os.path.basename(os.path.dirname(p))
            add(m.get("publishAt"), slug, "globeflip meta")
            u = _j(os.path.join(os.path.dirname(p), "upload.json")) or {}
            add(u.get("intended_publishAt") or u.get("publishAt"), slug, "globeflip upload.json")
    for p in glob.glob(f"{ROOT}/approvals/{ch}/*.approved.json"):   # approved plan slots are booked before any meta exists
        a = _j(p) or {}
        if a.get("approved_by") and a.get("planned_slot_kst"):
            add(a["planned_slot_kst"], a.get("topic_id"), "topic approval planned slot")
    for p in sorted(glob.glob(f"{ROOT}/dryrun/live_settings_*.json"))[-1:]:
        for v in ((_j(p) or {}).get(ch) or {}).get("videos", []):
            add((v.get("status") or {}).get("publishAt"), v.get("id"), "live read-back")
    p = load_slot_plan()
    if (p.get("channel") or "hidden") == ch:
        for tid, sl in (p.get("keep") or {}).items():
            add(sl, tid, "hidden slot plan keep")
        for group in ("trending", "evergreen"):
            for it in p.get(group) or []:
                add(it.get("slot_kst"), it.get("topic_id"), "hidden slot plan")
    return out


def topic_matches(entries, topic):
    return topic and all(topic in t for t, _ in entries)


def next_slot(ch, exclude_topic=None, now=None):
    c = cadence(ch)
    if not c:
        return None
    now = (now or dt.datetime.now(UTC)).astimezone(KST)
    t0 = now + dt.timedelta(hours=c.get("min_lead_hours", 48))
    booked = taken(ch)
    hh, mm = map(int, pick_hour(ch, exclude_topic, booked).split(":"))
    d = t0.date()
    for _ in range(120):
        cand = dt.datetime(d.year, d.month, d.day, hh, mm, tzinfo=KST)
        if cand >= t0 and d.isoweekday() in c["days_iso"] and not conflicts(ch, cand.astimezone(UTC), exclude_topic, booked):
            return cand
        d += dt.timedelta(days=1)
    return None


def check(ch, when, topic=None):
    """-> None if ok, else a reason string (off-cadence or slot already booked by another topic)."""
    t = parse(when)
    if not t:
        return None
    if retired(ch, t):
        a = assigned(ch, topic)
        return (f"publish time {t.astimezone(KST):%a %Y-%m-%d %H:%M} KST uses a retired hour for {ch} (no dawn hours); "
                f"set it to {(a or next_slot(ch, topic)).astimezone(KST):%a %Y-%m-%dT%H:%M} KST")
    if not on_cadence(ch, t):
        ps = plan_slot(ch, topic)
        if not (ps and abs((ps - t).total_seconds()) < 60):
            c = cadence(ch)
            return (f"publish time {t.astimezone(KST):%a %Y-%m-%d %H:%M} KST is off-cadence for {ch} "
                    f"({'/'.join('MonTueWedThuFriSatSun'[3*(d-1):3*d] for d in c['days_iso'])} {'|'.join(times(c))} KST); next free slot "
                    f"{next_slot(ch, topic):%a %Y-%m-%dT%H:%M} KST")
    other = conflicts(ch, t, topic)
    if other:
        return f"slot {t.astimezone(KST):%a %Y-%m-%d %H:%M} KST already booked (one per {'date' if (cadence(ch) or {}).get('one_per_date') else 'slot'}) by {other[:3]}; next free slot {next_slot(ch, topic):%a %Y-%m-%dT%H:%M} KST"
    return None


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["next", "taken", "check", "hours"]); ap.add_argument("--channel", required=True)
    ap.add_argument("--exclude-topic"); ap.add_argument("--when")
    a = ap.parse_args()
    if a.cmd == "next":
        s = next_slot(a.channel, a.exclude_topic); print(f"{s:%a %Y-%m-%dT%H:%M} KST = {s.astimezone(UTC):%Y-%m-%dT%H:%M:%SZ}")
    elif a.cmd == "hours":
        u, last = hour_usage(a.channel, a.exclude_topic); print(f"usage since rotation start {u}; last {last}; next hour {pick_hour(a.channel, a.exclude_topic)}")
    elif a.cmd == "check":
        print(check(a.channel, a.when, a.exclude_topic) or "ok")
    else:
        for k, v in sorted(taken(a.channel).items()):
            print(f"{parse(k).astimezone(KST):%a %Y-%m-%d %H:%M} KST  {v}")
