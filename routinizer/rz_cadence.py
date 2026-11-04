#!/usr/bin/env python3
"""Posting cadence per channel (channels.json "cadence") + slot picker. No network.
  rz_cadence.py next --channel hidden|globeflip [--exclude-topic T]   # next free on-cadence slot (KST + UTC)
  rz_cadence.py taken --channel C                                     # known booked slots and their sources
Booked slots come from: publish gate queue (intended_publishAt), routinizer upload records, Hidden publish/*.json +
*.upload.json, GlobeFlip country/*/meta.json + upload.json, and the last live read-back (dryrun/live_settings_*.json)."""
import argparse, datetime as dt, glob, json, os, sys
HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = "/home/box/routinizer"
CHANNELS = os.environ.get("RZ_CHANNELS", os.path.join(HERE, "channels.json"))
KST = dt.timezone(dt.timedelta(hours=9)); UTC = dt.timezone.utc
HS = os.environ.get("HS_REPO", "/workspace/autonomous-media-pipeline")
GF = "/workspace/next6/eng_test/country"


def _j(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return None


def cadence(ch):
    return (_j(CHANNELS) or {}).get(ch, {}).get("cadence")


def parse(s):
    """UTC 'Z' / offset ISO, or naive KST 'YYYY-MM-DDTHH:MM' -> aware UTC datetime."""
    if not s:
        return None
    t = dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    return (t if t.tzinfo else t.replace(tzinfo=KST)).astimezone(UTC)


def on_cadence(ch, when):
    c = cadence(ch); t = parse(when) if isinstance(when, str) else when
    if not c or not t:
        return True
    k = t.astimezone(KST)
    return k.isoweekday() in c["days_iso"] and k.strftime("%H:%M") == c["time_kst"] and k.second == 0


def taken(ch):
    """{utc_iso: [(topic, source)]}"""
    out = {}
    def add(when, topic, src):
        t = parse(when) if when else None
        if t:
            out.setdefault(t.strftime("%Y-%m-%dT%H:%M:%SZ"), []).append((str(topic), src))
    q = (_j(f"{ROOT}/flipcut/publish_queue.json") or {}).get("items", {})
    for vid, it in q.items():
        if it.get("channel", "globeflip") == ch and it.get("state") not in ("missing",):
            add(it.get("intended_publishAt"), (it.get("meta") or vid), f"gate queue {vid}")
    for p in glob.glob(f"{ROOT}/uploads/{ch}/*.json"):
        r = _j(p) or {}
        if r.get("state") not in ("failed",):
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
    for p in sorted(glob.glob(f"{ROOT}/dryrun/live_settings_*.json"))[-1:]:
        for v in ((_j(p) or {}).get(ch) or {}).get("videos", []):
            add((v.get("status") or {}).get("publishAt"), v.get("id"), "live read-back")
    return out


def topic_matches(entries, topic):
    return topic and all(topic in t for t, _ in entries)


def next_slot(ch, exclude_topic=None, now=None):
    c = cadence(ch)
    if not c:
        return None
    now = (now or dt.datetime.now(UTC)).astimezone(KST)
    t0 = now + dt.timedelta(hours=c.get("min_lead_hours", 48))
    hh, mm = map(int, c["time_kst"].split(":"))
    booked = taken(ch)
    d = t0.date()
    for _ in range(120):
        cand = dt.datetime(d.year, d.month, d.day, hh, mm, tzinfo=KST)
        key = cand.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        if cand >= t0 and d.isoweekday() in c["days_iso"] and (key not in booked or topic_matches(booked[key], exclude_topic)):
            return cand
        d += dt.timedelta(days=1)
    return None


def check(ch, when, topic=None):
    """-> None if ok, else a reason string (off-cadence or slot already booked by another topic)."""
    t = parse(when)
    if not t:
        return None
    if not on_cadence(ch, t):
        c = cadence(ch)
        return (f"publish time {t.astimezone(KST):%a %Y-%m-%d %H:%M} KST is off-cadence for {ch} "
                f"({'/'.join('MonTueWedThuFriSatSun'[3*(d-1):3*d] for d in c['days_iso'])} {c['time_kst']} KST); next free slot "
                f"{next_slot(ch, topic):%a %Y-%m-%dT%H:%M} KST")
    other = [(tp, src) for tp, src in taken(ch).get(t.strftime("%Y-%m-%dT%H:%M:%SZ"), []) if not (topic and topic in tp)]
    if other:
        return f"slot {t.astimezone(KST):%a %Y-%m-%d %H:%M} KST already booked by {other[:3]}; next free slot {next_slot(ch, topic):%a %Y-%m-%dT%H:%M} KST"
    return None


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["next", "taken", "check"]); ap.add_argument("--channel", required=True)
    ap.add_argument("--exclude-topic"); ap.add_argument("--when")
    a = ap.parse_args()
    if a.cmd == "next":
        s = next_slot(a.channel, a.exclude_topic); print(f"{s:%a %Y-%m-%dT%H:%M} KST = {s.astimezone(UTC):%Y-%m-%dT%H:%M:%SZ}")
    elif a.cmd == "check":
        print(check(a.channel, a.when, a.exclude_topic) or "ok")
    else:
        for k, v in sorted(taken(a.channel).items()):
            print(f"{parse(k).astimezone(KST):%a %Y-%m-%d %H:%M} KST  {v}")
