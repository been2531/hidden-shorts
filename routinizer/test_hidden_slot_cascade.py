"""Dry tests (no YouTube writes): slot-plan cadence exceptions, cascade order, not-ready fallback, stats API public correction."""
import datetime as dt, json, os, sys, tempfile, types
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hidden_slot_cascade as hsc
import rz_cadence as c
import hidden_slot_stats as hss

fails = []
def check(lbl, got, want=True):
    ok = got == want
    print(("ok " if ok else "BAD") + f" {lbl}: {got!r}" + ("" if ok else f" (want {want!r})"))
    if not ok:
        fails.append(lbl)

# --- live plan file ---
plan = hsc.load_plan()
check("cutoff is 6h", hsc.cutoff_hours(plan), 6)
check("daily until 11/18", hsc.daily_until(plan).isoformat(), "2026-11-18")
check("hs_016 Friday allowed via plan", c.check("hidden", "2026-11-13T22:00", "hs_016") is None, True)
check("hs_009 still cannot use a random Friday", "off-cadence" in (c.check("hidden", "2026-11-13T10:00", "hs_009") or ""), True)
check("hs_018 Sunday allowed via plan", c.check("hidden", "2026-11-15T08:00", "hs_018") is None, True)
check("hs_016 wrong hour on Friday still off-cadence", "off-cadence" in (c.check("hidden", "2026-11-13T10:00", "hs_016") or ""), True)

# --- cascade fixture matching live YouTube as of 2026-11-10 ---
current = {
    "hs_004": "2026-11-12T22:00",
    "hs_009": "2026-11-14T10:00",
    "hs_010": "2026-11-17T08:00",
    "hs_011": "2026-11-19T19:00",
    "hs_012": "2026-11-21T22:00",
    "hs_013": "2026-11-24T10:00",
    "hs_015": "2026-11-28T19:00",
}
# hs_014 is public, not in current
check("11/26 empty in fixture", "2026-11-26" not in "".join(current.values()), True)

ch017 = hsc.displace_chain("hs_017", current, plan)
check("hs_017 chain tail-first first move is hs_015 to 12/01",
      (ch017[0]["topic_id"], ch017[0]["to_kst"]), ("hs_015", "2026-12-01T19:00"))
check("hs_017 chain last move is hs_009 off 11/14",
      (ch017[-1]["topic_id"], ch017[-1]["from_kst"], ch017[-1]["to_kst"]),
      ("hs_009", "2026-11-14T10:00", "2026-11-19T08:00"))
check("hs_017 chain length 4", len(ch017), 4)

ch019 = hsc.displace_chain("hs_019", current, plan)
check("hs_019 chain first is hs_012 to empty 11/26",
      (ch019[0]["topic_id"], ch019[0]["to_kst"]), ("hs_012", "2026-11-26T10:00"))
check("hs_019 chain last is hs_010 off 11/17",
      (ch019[-1]["topic_id"], ch019[-1]["to_kst"]), ("hs_010", "2026-11-21T19:00"))

ch016 = hsc.displace_chain("hs_016", current, plan)
check("hs_016 empty Friday has no evergreen moves", ch016, [])

now = dt.datetime(2026, 11, 12, 6, 0, tzinfo=c.UTC)
trending = [it["topic_id"] for it in plan["trending"]]
on_time = hsc.simulate(current, set(trending), now=now, plan=plan)
ops = [(a["op"], a["topic_id"], a.get("to_kst")) for a in on_time["actions"]]
check("on-time schedules hs_016 at 11/13 22:00",
      ("schedule_trending", "hs_016", "2026-11-13T22:00") in ops, True)
check("on-time schedules hs_017 at 11/14 10:00",
      ("schedule_trending", "hs_017", "2026-11-14T10:00") in ops, True)
check("on-time moves hs_009 after hs_017 is scheduled",
      ops.index(("schedule_trending", "hs_017", "2026-11-14T10:00"))
      < ops.index(("move_evergreen", "hs_009", "2026-11-19T08:00")), True)
# one video per final KST date
dates = {}
dup = False
for tid, sl in on_time["current"].items():
    d = sl[:10]
    if d in dates:
        dup = True
    dates[d] = tid
check("on-time final occupancy is one video per KST date", dup, False)
check("hs_004 stays 11/12 22:00", on_time["current"]["hs_004"], "2026-11-12T22:00")
check("hs_015 ends at 12/01 19:00", on_time["current"]["hs_015"], "2026-12-01T19:00")
check("hs_012 ends at 11/26 10:00", on_time["current"]["hs_012"], "2026-11-26T10:00")

# not-ready: hs_017 missing, now inside the 6h cutoff (11/14 10:00 KST - 5h = 11/14 05:00 KST = 11/13 20:00 UTC)
now_late = dt.datetime(2026, 11, 13, 20, 0, tzinfo=c.UTC)
ready_except = {t for t in trending if t != "hs_017"}
late = hsc.simulate(current, ready_except, now=now_late, plan=plan)
check("late hs_017: evergreen hs_009 keeps 11/14", late["current"]["hs_009"], "2026-11-14T10:00")
fb = next(a for a in late["actions"] if a["topic_id"] == "hs_017" and a["op"] == "fallback_trending")
check("late hs_017 gets a fallback slot", bool(fb.get("to_kst")), True)
check("late fallback is after 11/14", fb["to_kst"] > "2026-11-14T10:00", True)
# reserved on-track days 15-18 should not be stolen
check("late fallback does not steal hs_018's 11/15", fb["to_kst"][:10] != "2026-11-15", True)
check("late fallback does not leave hs_009 without a slot", bool(late["current"].get("hs_009")), True)

# wait path: nothing ready, now well before first slot — no moves
waiting = hsc.simulate(current, set(), now=now, plan=plan)
check("no ready trending => no evergreen moves",
      [a for a in waiting["actions"] if a["op"] == "move_evergreen"], [])
check("occupancy unchanged when waiting", waiting["current"], current)

# --- stats: public video with stale future intended_publishAt ---
T = tempfile.mkdtemp(); hss.ROOT = T; os.makedirs(T + "/uploads/hidden")
json.dump(dict(video_id="P-fHdBOYnxA", topic_id="hs_014",
               intended_publishAt="2026-11-25T23:00:00Z", state="uploaded"),
          open(T + "/uploads/hidden/x.json", "w"))
st = types.SimpleNamespace(data={"history": [], "videos": {
    "P-fHdBOYnxA": dict(topic_id="hs_014", publishAt="2026-11-25T23:00:00Z", hour_kst="08:00")
}}, heartbeat=lambda **k: None)
calls = []
def fake(ids):
    calls.append(list(ids))
    return {"P-fHdBOYnxA": dict(
        id="P-fHdBOYnxA",
        status=dict(privacyStatus="public"),
        snippet=dict(publishedAt="2026-11-05T08:22:00Z"),
        statistics=dict(viewCount="99"))}
a = types.SimpleNamespace(dry_run=False)
hss.run(st, a, now=dt.datetime(2026, 11, 10, 1, tzinfo=c.UTC), fetcher=fake)
rec = st.data["videos"]["P-fHdBOYnxA"]
check("stats fetched future-slot video to sync privacy", bool(calls), True)
check("stats recorded public publishedAt not 11/26", rec["publishAt"], "2026-11-05T08:22:00Z")
check("stats marked excluded (before rotation start)", rec.get("excluded"), "published_before_rotation_start")
check("stats privacyStatus public", rec.get("privacyStatus"), "public")

print("FAIL" if fails else "ALL OK", fails)
sys.exit(1 if fails else 0)
