"""Dry test (no real render, no network, no upload): globeflip_render_watch candidates/classify/QC file + auto-upload QC gate,
supervisor stale-code detection and error-alert mirror. Everything runs in a temp ROUTINIZER_HOME / GF_EP_ROOT."""
import json, os, subprocess, sys, tempfile, time
T = tempfile.mkdtemp(); os.environ["ROUTINIZER_HOME"] = T; EP_ROOT = T + "/country"; os.environ["GF_EP_ROOT"] = EP_ROOT
os.environ["GF_RENDER_RETRY_DELAY"] = "0"
FAKE = T + "/fake_flipcut.py"
json.dump(dict(ep_root=EP_ROOT, flipcut=T + "/geo_template/flipcut.py", py_map=sys.executable, release=True, length_s=[10, 180], blackout_kst=[], flipcut_enabled=True),
          open(T + "/cfg.json", "w"))
os.environ["GF_RENDER_CONFIG"] = T + "/cfg.json"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rz_common as rz
import globeflip_render_watch as w
import rz_auto_upload as au
fails = []
def check(lbl, got, want):
    ok = got == want; print(f"{'ok ' if ok else 'BAD'} {lbl}: {got!r}" + ("" if ok else f" (want {want!r})")); ok or fails.append(lbl)

slug = "test-ep"; EP = f"{EP_ROOT}/{slug}"; G = EP + "/ggt"
os.makedirs(G + "/qc"); os.makedirs(T + "/approvals/globeflip"); os.makedirs(T + "/geo_template")
for f in ("ep_ggt.py", "episode.json", "lines.json"):
    open(f"{G}/{f}", "w").write("{}" if f.endswith(".json") else "# shim\n")
meta = dict(title="t", description="d", tags=["a"], categoryId="27", defaultLanguage="en", defaultAudioLanguage="en", containsSyntheticMedia=True,
            playlistId="PLPieavUuLBEo", firstComment="q?", file=f"{EP}/{slug}.mp4", thumbnail_file=f"{EP}/thumb/x.jpg", publishAt="2026-12-02T01:00:00Z")
st = rz.State("globeflip_render")

r, s = w.candidates(st)
check("no approval -> idle", (r, s), ([], []))
json.dump(dict(channel="globeflip", topic_id=slug, approved_by="중현 님 tTEST", approved_at=rz.iso()), open(f"{T}/approvals/globeflip/{slug}.approved.json", "w"))
r, s = w.candidates(st)
check("flipcut without meta waits for AI metadata", s and s[0][1].startswith("waiting for AI step ['metadata']"), True)
json.dump(meta, open(EP + "/meta.json", "w"))
r, s = w.candidates(st)
check("approved + spec + meta -> ready (flipcut)", [x["fam"] for x in r], ["flipcut"])
item = r[0]
check("cmd = flipcut.py build <slug> --release, never --sync", w.commands(item, w.cfg())[0][1][4:], [T + "/geo_template/flipcut.py", "build", slug, "--release"])

w.probe = lambda mp4: (42.0, ["video", "audio"])
def fake_build(stage_ok=True, fc_note="12 claims", write_mp4=True, code=0, fail_stage=None, out="out/pkg.mp4", extra_fail=None):
    """Emulate flipcut.py build: writes flipcut_stages.json (package note = mp4 path relative to the episode) + mp4, exits code."""
    src = f'''import json,os,sys,time
S={{}}; stages={list(w.FC_STAGES)}+["cleanup"]
for k in stages: S[k]=dict(key="",ok={stage_ok},note=("PASS" if k=="preflight" else {fc_note!r} if k=="factcheck" else {out!r}+" x_qc_12up.jpg" if k=="package" else ""))
if {extra_fail!r}: S[{extra_fail!r}]=dict(ok=False,note="boom")
S["_last_build"]=dict(stages=[dict(stage=k,s=0,status="ok") for k in stages])
json.dump(S,open("{G}/qc/flipcut_stages.json","w"))
os.makedirs(os.path.dirname("{EP}/"+{out!r}),exist_ok=True)
if {write_mp4}: open("{EP}/"+{out!r},"wb").write(b"v"*100)
if {fail_stage!r}: print("stage {fail_stage} failed: x"); sys.exit(1)
sys.exit({code})'''
    open(T + "/geo_template/flipcut.py", "w").write(src)

PKG = f"{EP}/out/pkg.mp4"
fake_build()
check("render -> episode_ready", w.render(st, item), "episode_ready")
check("QC bound to the mp4 the package stage wrote (no fixed pattern)", st.data["runs"][item["sha"]]["qc_file"], PKG + ".qc.json")
q = json.load(open(PKG + ".qc.json"))
check("qc file qa_pass + sha bound", (q["qa_pass"], q["video_sha256"] == w.sha256(PKG)), (True, True))
check("auto-upload QC gate accepts it", au.qc_pass_globeflip(dict(mp4=PKG)), True)
open(PKG, "ab").write(b"x")
check("auto-upload QC gate refuses a changed mp4", au.qc_pass_globeflip(dict(mp4=PKG)), False)
r, s = w.candidates(st)
check("same inputs never re-rendered", r, [])

open(G + "/lines.json", "w").write('{"L01": "new"}')   # edited spec -> new input hash
r, s = w.candidates(st); item = r[0]
fake_build(fc_note="WARN draft: 2 issue(s)")
check("factcheck draft WARN -> qa_fail (no retry)", w.render(st, item), "qa_fail")
check("qa_fail overwrites qc file with qa_pass false", json.load(open(PKG + ".qc.json"))["qa_pass"], False)

open(G + "/lines.json", "w").write('{"L01": "v3"}')
r, s = w.candidates(st); item = r[0]
fake_build(code=1, write_mp4=False)
check("crash -> render_fail, retry_wait (attempt 1/3)", (w.render(st, item), st.data["runs"][item["sha"]]["status"]), ("render_fail", "retry_wait"))
r, s = w.candidates(st)
check("retry_wait with delay 0 -> ready again", len(r), 1)
fake_build(code=0, write_mp4=False)
os.utime(PKG, (time.time() - 3600, time.time() - 3600))
check("exit 0 but stale mp4 -> render_fail (never trust exit code)", w.render(st, r[0]), "render_fail")
fake_build(fail_stage="preflight")
r, s = w.candidates(st)
check("preflight stage failure -> qa_fail on last attempt", w.render(st, r[0]), "qa_fail")

open(G + "/lines.json", "w").write('{"L01": "v3b"}')
r, s = w.candidates(st)
fake_build(extra_fail="cleanup")
check("ANY failed stage in flipcut_stages.json -> qa_fail", w.render(st, r[0]), "qa_fail")

json.dump(dict(id="VIDEOID"), open(EP + "/upload.json", "w"))
open(G + "/lines.json", "w").write('{"L01": "v4"}')
r, s = w.candidates(st)
check("already uploaded -> never re-rendered", (r, "already uploaded" in s[0][1]), ([], True))
os.remove(EP + "/upload.json")
m2 = dict(meta, file="/elsewhere/x.mp4"); json.dump(m2, open(EP + "/meta.json", "w"))
r, s = w.candidates(st)
check("meta.file is not pattern-checked any more", len(r), 1)
E2 = f"{EP_ROOT}/no-entry"; os.makedirs(E2); open(E2 + "/lines.json", "w").write("{}")
json.dump(dict(channel="globeflip", topic_id="no-entry", approved_by="x", approved_at=rz.iso()), open(f"{T}/approvals/globeflip/no-entry.approved.json", "w"))
r, s = w.candidates(st)
check("no spec -> idle with reason (GGT default: waits for the AI script step)", any(t == "no-entry" and (why.startswith("no render entrypoint") or "['script']" in why) for t, why in s), True)

E3 = f"{EP_ROOT}/lean-ep"; os.makedirs(E3)
for f in ("lines.json", "episode.json"): open(f"{E3}/{f}", "w").write("{}")
open(E3 + "/render_x.py", "w").write("# --preflight --render --sheet\n")
json.dump(dict(channel="globeflip", topic_id="lean-ep", approved_by="x", approved_at=rz.iso()), open(f"{T}/approvals/globeflip/lean-ep.approved.json", "w"))
r, s = w.candidates(st)
check("lean render_*.py episode is never auto-run", (any(x["tid"] == "lean-ep" for x in r), any(t == "lean-ep" and "not auto-run" in why for t, why in s)), (False, True))

# no approval file -> auto-upload never even considers a GlobeFlip episode
for f in os.listdir(T + "/approvals/globeflip"): os.rename(f"{T}/approvals/globeflip/{f}", f"{T}/{f}.unapproved")
check("auto-upload: no approval file -> no GlobeFlip candidate", [c for c in au.candidates() if c[0] == "globeflip"], [])

# approval planned_slot_kst -> rz_cadence assigns it and books it for everyone else
import rz_cadence as cad, datetime as dt
json.dump(dict(channel="globeflip", topic_id="plan-a", approved_by="중현 님", approved_at=rz.iso(), planned_slot_kst="2027-03-01T10:00"),
          open(f"{T}/approvals/globeflip/plan-a.approved.json", "w"))
check("assigned() = approval planned slot", cad.assigned("globeflip", "plan-a").strftime("%Y-%m-%dT%H:%M:%SZ"), "2027-03-01T01:00:00Z")
now = dt.datetime(2027, 2, 26, 9, 0, tzinfo=cad.KST)   # Fri; +48h lead -> first candidate Mon 03-01 10:00
check("another topic never gets that slot", cad.next_slot("globeflip", "other", now=now).strftime("%Y-%m-%d"), "2027-03-03")
check("the planned topic itself passes the slot check", cad.check("globeflip", "2027-03-01T01:00:00Z", "plan-a"), None)
check("another topic on that slot is refused", bool(cad.check("globeflip", "2027-03-01T01:00:00Z", "other")), True)
os.remove(f"{T}/approvals/globeflip/plan-a.approved.json")

# error alerts mirror
rz.alert(st, "watcher_error", "t", "boom", severity="error"); rz.alert(st, "x_info", "t", "fine", severity="info")
lines = [json.loads(l) for l in open(T + "/state/alerts_for_routinizer.jsonl")]
check("only severity=error mirrored to alerts_for_routinizer.jsonl", sorted({l["severity"] for l in lines}), ["error"])

# supervisor stale-code detection
import supervisor as sup
D = T + "/wdir"; os.makedirs(D); open(D + "/x_watch.py", "w").write("import time\ntime.sleep(60)\n"); open(D + "/rz_y.py", "w").write("")
open(T + "/channels.json", "w").write("{}"); sup.CHANNELS = T + "/channels.json"
os.utime(D + "/x_watch.py", (time.time() - 100,) * 2); os.utime(D + "/rz_y.py", (time.time() - 100,) * 2); os.utime(T + "/channels.json", (time.time() - 100,) * 2)
p = subprocess.Popen([sys.executable, D + "/x_watch.py"]); time.sleep(1.5)
wcfg = dict(argv=["python3", "-u", D + "/x_watch.py"], cwd=T)
check("fresh process not stale", sup.stale(wcfg, p.pid), None)
os.utime(D + "/rz_y.py", None)
check("sibling rz_*.py changed -> stale", os.path.basename((sup.stale(wcfg, p.pid) or ["-"])[0]), "rz_y.py")
os.utime(D + "/rz_y.py", (time.time() - 100,) * 2); os.utime(T + "/channels.json", None)
check("channels.json changed -> stale", os.path.basename((sup.stale(wcfg, p.pid) or ["-"])[0]), "channels.json")
p.kill()
print("FAIL" if fails else "ALL OK", fails)
sys.exit(1 if fails else 0)
