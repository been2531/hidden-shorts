"""Hour rotation: any listed hour ok, one Hidden video per KST date, least-used hour picked; GlobeFlip unchanged; stats summary."""
import datetime as dt, json, os, sys, tempfile, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rz_cadence as c, hidden_slot_stats as hss
T = tempfile.mkdtemp(); c.HS = T; c.ROOT = T; c.GF = T + "/gf"; os.makedirs(T + "/publish")
def meta(tid, kst): json.dump(dict(id=tid, publish_at_kst=kst), open(f"{T}/publish/{tid}.json", "w"))
meta("hs_004", "2026-11-12T22:00")
assert c.check("hidden", "2026-11-14T10:00", "hs_009") is None
assert c.check("hidden", "2026-11-14T22:00", "hs_009") is None            # stale-but-listed hour still accepted
assert c.check("hidden", "2026-11-14T03:00", "hs_009") is None
assert "off-cadence" in c.check("hidden", "2026-11-14T13:00", "hs_009")   # unlisted hour
assert "off-cadence" in c.check("hidden", "2026-11-13T10:00", "hs_009")   # Friday
assert "already booked" in c.check("hidden", "2026-11-12T03:00", "hs_009")  # same KST date as hs_004
assert c.check("hidden", "2026-11-12T22:00", "hs_004") is None            # own booking
now = dt.datetime(2026, 11, 8, tzinfo=c.UTC)
s = c.next_slot("hidden", "hs_009", now=now); assert s.strftime("%m-%d %H:%M") == "11-12 10:00" or s.strftime("%m-%d %H:%M") == "11-14 10:00", s
plan = [("hs_009", "2026-11-14T10:00"), ("hs_010", "2026-11-17T03:00"), ("hs_011", "2026-11-19T06:00")]
for tid, k in plan: meta(tid, k)
assert c.pick_hour("hidden") == "22:00", c.hour_usage("hidden")           # 22,10,03,06 each 1 -> after 06 comes 22
meta("hs_012", "2026-11-21T22:00"); assert c.pick_hour("hidden") == "10:00"
assert c.next_slot("hidden", "hs_013", now=now).strftime("%a %m-%d %H:%M") == "Tue 11-24 10:00"
assert c.check("globeflip", "2026-11-11T01:00:00Z") is None and "off-cadence" in c.check("globeflip", "2026-11-11T03:00:00Z")
# stats
rot = {"a": "22:00", "b": "22:00", "c": "10:00", "d": "10:00", "e": "03:00", "f": "03:00", "g": "06:00", "h": "06:00"}
vids = {k: dict(hour_kst=h, v72=dict(views=v)) for (k, h), v in zip(rot.items(), [10, 30, 100, 200, 5, 5, 50, 70])}
line = hss.summarize(vids, c.times(c.cadence("hidden"))); assert line and line.index("10:00") < line.index("06:00") < line.index("22:00") < line.index("03:00"), line
del vids["h"]; assert hss.summarize(vids, c.times(c.cadence("hidden"))) is None
hss.ROOT = T; os.makedirs(T + "/uploads/hidden")
json.dump(dict(video_id="V1", topic_id="hs_009", intended_publishAt="2026-11-14T01:00:00Z", state="uploaded"), open(T + "/uploads/hidden/x.json", "w"))
json.dump(dict(video_id="V0", topic_id="hs_005", intended_publishAt="2026-11-04T13:00:00Z", state="uploaded"), open(T + "/uploads/hidden/y.json", "w"))
st = types.SimpleNamespace(data={"history": []}, heartbeat=lambda **k: None)
calls = []
def fake(ids): calls.append(ids); return {"V1": dict(id="V1", status=dict(privacyStatus="public"), statistics=dict(viewCount="123"))}
a = types.SimpleNamespace(dry_run=False)
hss.run(st, a, now=dt.datetime(2026, 11, 14, 12, tzinfo=c.UTC), fetcher=fake); assert not calls and "V0" not in st.data["videos"]
hss.run(st, a, now=dt.datetime(2026, 11, 15, 2, tzinfo=c.UTC), fetcher=fake); assert st.data["videos"]["V1"]["v24"]["views"] == 123 and not st.data["videos"]["V1"].get("v72")
hss.run(st, a, now=dt.datetime(2026, 11, 15, 3, tzinfo=c.UTC), fetcher=fake); assert len(calls) == 1   # nothing due -> no API call
hss.run(st, a, now=dt.datetime(2026, 11, 17, 2, tzinfo=c.UTC), fetcher=fake); assert st.data["videos"]["V1"]["v72"]["views"] == 123
print("test_cadence_rotation OK")
