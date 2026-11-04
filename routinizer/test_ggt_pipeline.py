"""Dry test (no real render, no network, no upload) of the GlobeFlip GGT path: globeflip_render_watch ggt family + auto-QC,
captions, ai_queue ggt status / cover items / dropped items, auto-upload hold + cover/notify, GlobeFlip never thumbnails.set.
Runs in a temp ROUTINIZER_HOME / GF_EP_ROOT with a fake ggt_build.py."""
import json, os, sys, tempfile, time
T = tempfile.mkdtemp(); os.environ["ROUTINIZER_HOME"] = T; EP_ROOT = T + "/country"; os.environ["GF_EP_ROOT"] = EP_ROOT
os.environ["GF_RENDER_RETRY_DELAY"] = "0"; os.environ["GF_SRT_DIR"] = EP_ROOT + "/upload"
BUILD = T + "/ggt_template/ggt_build.py"
json.dump(dict(ep_root=EP_ROOT, ggt_build=BUILD, ggt_length_s=[60, 80], flipcut_enabled=False, blackout_kst=[]), open(T + "/cfg.json", "w"))
os.environ["GF_RENDER_CONFIG"] = T + "/cfg.json"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rz_common as rz
import globeflip_render_watch as w
import rz_ai_queue as aiq
import rz_auto_upload as au
import rz_youtube_upload as yu
import rz_ggt
TPL = dict(ok=True, commit="a" * 40, source="test", drift=[], reason=None)
rz_ggt.template_state = lambda: dict(TPL)
fails = []
def check(lbl, got, want):
    ok = got == want; print(f"{'ok ' if ok else 'BAD'} {lbl}: {got!r}" + ("" if ok else f" (want {want!r})")); ok or fails.append(lbl)

slug = "ggt-ep"; EP = f"{EP_ROOT}/{slug}"; G = EP + "/ggt"
os.makedirs(G + "/props"); os.makedirs(T + "/approvals/globeflip"); os.makedirs(T + "/ggt_template"); open(T + "/ggt_template/engine.py", "w").write("#\n")
json.dump(dict(variant=dict(id="A"), props=["p.jpg"], length=dict(min=60, max=80), check_ignore=[["A", "B"]]), open(G + "/episode.json", "w"))
json.dump({"L01": "Why is it like that, and why does it matter so much?", "L02": "Because."}, open(G + "/lines.json", "w"))
json.dump(dict(lines_sha="x", claims=[]), open(G + "/FACTCHECK.json", "w")); open(G + "/scenes.py", "w").write("#\n"); open(G + "/props/p.jpg", "w").write("x")
meta = dict(title="Why X 🇺🇸", description="d #a #b #c #d", tags=["a"], firstComment="q?", categoryId="27", defaultLanguage="en", defaultAudioLanguage="en",
            containsSyntheticMedia=True, playlistId="PLPieavUuLBEo", privacyStatus="private",
            localizations={l: dict(title=f"T {l}", description="D") for l in aiq.GF_LANGS})
json.dump(meta, open(EP + "/meta.json", "w"))
st = rz.State("globeflip_render")

check("GGT status before approval: needs metadata (no publishAt anywhere)", aiq.status("globeflip", slug)["needs"], ["metadata"])
json.dump(dict(channel="globeflip", topic_id=slug, approved_by="중현 님", approved_at=rz.iso(), planned_slot_kst="2027-03-01T10:00"),
          open(f"{T}/approvals/globeflip/{slug}.approved.json", "w"))
s = aiq.status("globeflip", slug)
check("GGT status: needs [] with approval planned slot; publish_at from approval", (s["family"], s["needs"], s["publish_at"]), ("ggt", [], "2027-03-01T01:00:00Z"))
json.dump(dict(meta, thumbnail_file="x.jpg"), open(EP + "/meta.json", "w"))
check("meta with thumbnail_file -> metadata step (builder forbids it)", aiq.status("globeflip", slug)["needs"], ["metadata"])
json.dump(meta, open(EP + "/meta.json", "w"))


DUR = [70.0]; AUD = [70.0]
w.probe = lambda mp4: (DUR[0], ["video", "audio"] if AUD[0] else ["video"])
w.probe_audio = lambda mp4: AUD[0]
GOOD_FRAMES = [dict(t=0.0, items=[dict(name="A", kind="label", bbox=[100, 100, 300, 200]), dict(name="B", kind="label", bbox=[150, 150, 350, 250]),
                                  dict(name="CAP:x", kind="subtitle", bbox=[100, 1380, 900, 1450]), dict(name="f.png", kind="badge", bbox=[120, 120, 200, 200])])]
def fake(code=0, fail=None, note="boom", blocking=(), frames=None, lines=None, write_mp4=True, summary=True):
    stages = list(w.GGT_STAGES)
    st_ = {k: dict(ok=True, note="ok") for k in stages}
    if fail:
        st_[fail] = dict(ok=False, note=note)
        for k in stages[stages.index(fail) + 1:]: st_.pop(k)
    mp4 = f"{EP}/{slug}.mp4"; cover = f"{EP}/thumb/cover_{slug}.jpg"
    S = dict(slug=slug, stages=st_, ok=fail is None, mp4=mp4 if write_mp4 else None, duration=DUR[0], hero_cover_t=1.15, cover=cover)
    L = dict(frame_size=[1080, 1920], lines=lines or {"L01": [0.3, 5.0], "L02": [5.2, 66.0]}, frames=frames if frames is not None else GOOD_FRAMES)
    src = f'''import json,os,sys
EP={EP!r}; G=EP+"/ggt"; os.makedirs(EP+"/thumb",exist_ok=True)
if {write_mp4}: open({mp4!r},"wb").write(b"v"*100); open({cover!r},"wb").write(b"jpg")
json.dump(dict(issues=[], blocking={list(blocking)!r}),open(G+"/check.json","w"))
json.dump({json.dumps(L)},open(G+"/layout.json","w"))
json.dump(dict(mp4={mp4!r},cover={cover!r},cover_t=1.15,title="Why X"),open(EP+"/package.json","w"))
if {summary}: json.dump({json.dumps(S)},open(G+"/build_summary.json","w"))
sys.exit({code})'''
    open(BUILD, "w").write(src.replace("true", "True").replace("false", "False").replace("null", "None"))
def rerun(tag):
    open(G + "/lines.json", "w").write(json.dumps({"L01": "Why is it like that, and why does it matter so much?", "L02": tag}))
    r, sk = w.candidates(st); return r[0]

fake()
r, sk = w.candidates(st)
check("approved GGT episode -> ready (ggt)", [x["fam"] for x in r], ["ggt"])
item = r[0]
check("cmd = python3 ggt_build.py build <slug> (nice 19)", w.commands(item, w.cfg())[0][1], ["nice", "-n", "19", "python3", BUILD, "build", slug])
check("good build -> episode_ready", w.render(st, item), "episode_ready")
MP4 = f"{EP}/{slug}.mp4"; q = json.load(open(MP4 + ".qc.json"))
check("qc.json qa_pass + sha256 bound + family ggt", (q["qa_pass"], q["video_sha256"] == w.sha256(MP4), q["family"]), (True, True, "ggt"))
check("check_ignore pair overlap allowed and reported", q["checks"]["layout"]["text_overlaps_allowed_by_check_ignore"], ["A / B"])
srt = EP_ROOT + "/upload/" + slug + ".en.srt"
check("EN captions written from lines + layout times", (os.path.exists(srt), open(srt).read().startswith("1\n00:00:00,300 --> ")), (True, True))
check("auto-upload QC gate accepts it", au.qc_pass_globeflip(dict(mp4=MP4)), True)
r, sk = w.candidates(st)
check("same inputs never re-rendered", r, [])

fake(code=1, fail="validate", note="FACTCHECK lines_sha x != y"); it = rerun("v2")
check("validate fail -> qa_fail, no retry", (w.render(st, it), st.data["runs"][it["sha"]]["status"]), ("qa_fail", "done"))
check("qa_fail revokes the old pass on that mp4", json.load(open(MP4 + ".qc.json"))["qa_pass"], False)
fake(code=1, fail="render", note="render failed", write_mp4=False); it = rerun("v3")
check("render stage fail -> render_fail retry_wait 1/3", (w.render(st, it), st.data["runs"][it["sha"]]["status"]), ("render_fail", "retry_wait"))
r, sk = w.candidates(st); check("retry_wait -> ready again", len(r), 1)
w.render(st, r[0]); r, sk = w.candidates(st)
check("third render_fail -> done + one alert", (w.render(st, r[0]), st.data["runs"][it["sha"]]["status"], st.data["runs"][it["sha"]]["attempts"]), ("render_fail", "done", 3))
fake(summary=False); it = rerun("v4"); os.utime(G + "/build_summary.json", (time.time() - 3600,) * 2)
check("exit 0 but stale build_summary -> render_fail", w.render(st, it), "render_fail")
fake(blocking=["(1.0, 'UI', 'X', '')"]); it = rerun("v5")
check("check.json blocking -> qa_fail", w.render(st, it), "qa_fail")
DUR[0] = 85.0; fake(); it = rerun("v6")
check("duration 85 s -> qa_fail", w.render(st, it), "qa_fail"); DUR[0] = 70.0
AUD[0] = 0.0; fake(); it = rerun("v7")
check("no audio -> qa_fail", w.render(st, it), "qa_fail"); AUD[0] = 70.0
fake(frames=[dict(t=1.0, items=[dict(name="X", kind="prop", bbox=[1000, 100, 1100, 200])])]); it = rerun("v8")
check("bbox outside the frame -> qa_fail", (w.render(st, it), "outside the frame" in st.data["runs"][it["sha"]]["reason"]), ("qa_fail", True))
fake(frames=[dict(t=1.0, items=[dict(name="C", kind="label", bbox=[0, 0, 200, 200]), dict(name="CAP:y", kind="subtitle", bbox=[100, 100, 300, 300])])]); it = rerun("v9")
check("overlapping text bboxes (not in check_ignore) -> qa_fail", (w.render(st, it), "overlapping text" in st.data["runs"][it["sha"]]["reason"]), ("qa_fail", True))
fake(frames=[dict(t=1.0, items=[dict(name="C", kind="label", bbox=[0, 0, 200, 200]), dict(name="p", kind="prop", bbox=[100, 100, 300, 300])])]); it = rerun("v10")
check("label over a prop is not a text overlap -> pass", w.render(st, it), "episode_ready")
AUD[0] = 60.0; fake(); it = rerun("v11")
check("audio ends before the last line -> qa_fail", (w.render(st, it), "before the last line" in st.data["runs"][it["sha"]]["reason"]), ("qa_fail", True)); AUD[0] = 70.0
fake(); it = rerun("v12")
check("fixed inputs -> pass again", w.render(st, it), "episode_ready")

# flipcut path disabled
E2 = f"{EP_ROOT}/fc-ep"; os.makedirs(E2 + "/ggt")
for f in ("ep_ggt.py", "episode.json", "lines.json"): open(f"{E2}/ggt/{f}", "w").write("{}")
json.dump(dict(channel="globeflip", topic_id="fc-ep", approved_by="x", approved_at=rz.iso()), open(f"{T}/approvals/globeflip/fc-ep.approved.json", "w"))
fam, why = w.family(E2)
check("flipcut.py path disabled", (fam, "disabled" in why), (None, True))

# GlobeFlip never thumbnails.set
check("globeflip thumb decision = skip", yu.thumb_decision(yu.profile("globeflip"), "globeflip", slug)["action"], "skip")

# auto-upload: hold, then candidate command, then cover item + notify after upload
import json as _j
open(T + "/state/upload_hold.json", "w").write(_j.dumps({"globeflip": {"until": time.time() + 600, "reason": "test"}}))
c = [x for x in au.candidates() if x[1] == slug][0]
check("upload hold blocks GlobeFlip uploads", c[3].startswith("upload hold"), True)
open(T + "/state/upload_hold.json", "w").write(_j.dumps({"globeflip": {"until": time.time() - 1, "reason": "test"}}))
import rz_cadence
rz_cadence.check = lambda ch, when, tid=None: None   # temp HOME has no real bookings; cadence itself is tested elsewhere
c = [x for x in au.candidates() if x[1] == slug][0]
check("expired hold -> ready via the template uploader", (c[3], os.path.basename(c[2]["cmd"][1]) if c[2] else None), ("ready", "globeflip_upload_scheduled.py"))
os.makedirs(T + "/uploads/globeflip"); json.dump(dict(topic_id=slug, video_id="VID123", state="uploaded", uploaded_at=rz.iso(), intended_publishAt="2027-03-01T01:00:00Z", video_sha256="abc"),
                                                open(T + "/uploads/globeflip/abc.json", "w"))
line = au.after_globeflip_upload(rz.State("rz_auto_upload"), slug, aiq.status("globeflip", slug))
items = aiq.load("shorts_studio")
ci = items.get(f"globeflip:{slug}:cover:VID123") or {}
check("pending cover item for slug+videoId", (ci.get("status"), ci.get("videoId"), ci.get("paths", {}).get("cover")), ("pending", "VID123", f"{EP}/thumb/cover_{slug}.jpg"))
nl = [_j.loads(l) for l in open(T + "/state/notify_globeflip.jsonl")]
check("notify_globeflip.jsonl line", (nl[-1]["videoId"], nl[-1]["kind"]), ("VID123", "cover_needed"))
check("brief shows the cover step", "cover:" in aiq.brief("shorts_studio") and "Never thumbnails.set" in aiq.brief("shorts_studio"), True)
c = [x for x in au.candidates() if x[1] == slug][0]
check("after upload -> never uploaded again", "already uploaded VID123" in c[3], True)
r, sk = w.candidates(st)
check("after upload -> never re-rendered", any(t == slug and "already uploaded" in why for t, why in sk), True)
os.makedirs(T + "/flipcut"); json.dump(dict(items={"VID123": dict(state="scheduled")}), open(T + "/flipcut/publish_queue.json", "w"))
aiq.scan()
check("cover item done once the gate confirmed", aiq.load("shorts_studio")[f"globeflip:{slug}:cover:VID123"]["status"], "done")
items = aiq.load("shorts_studio"); items["globeflip:old"] = dict(id="globeflip:old", status="paused"); aiq.save("shorts_studio", items)
check("drop_items marks (never deletes)", (aiq.drop_items("shorts_studio", ["globeflip:old"], "t"), aiq.load("shorts_studio")["globeflip:old"]["status"]), (1, "dropped"))

# ---------- template pin, holds, release ----------
check("qc.json records the template commit", json.load(open(MP4 + ".qc.json")).get("template_commit"), "a" * 40)
st_up = aiq.status("globeflip", slug)
check("auto-upload: QC on the current template is accepted", au.ggt_qc_current(st_up, dict(TPL)), None)
check("auto-upload: QC from an older template is refused", "waiting for the rebuild" in (au.ggt_qc_current(st_up, dict(TPL, commit="b" * 40)) or ""), True)
# release supersedes the uploaded video (VID123 is 'scheduled' in the gate above -> refused), then with a pending gate item
try:
    rz_ggt.release([slug]); check("release refuses a video the gate already scheduled", False, True)
except SystemExit as e:
    check("release refuses a video the gate already scheduled", "REFUSED" in str(e), True)
json.dump(dict(items={"VID123": dict(state="held")}), open(T + "/flipcut/publish_queue.json", "w"))
rz_ggt.set_hold("build", time.time() + 600, "test"); rz_ggt.set_hold("upload", time.time() + 600, "test")
r, sk = w.candidates(st)
check("build hold -> nothing built", any(t_ == slug and "build hold" in why for t_, why in sk), True)
out = rz_ggt.release([slug])
check("release supersedes the old upload", out["superseded"], {slug: ["VID123"]})
check("gate item -> superseded (never flipped)", json.load(open(T + "/flipcut/publish_queue.json"))["items"]["VID123"]["state"], "superseded")
check("old upload record moved, not deleted", (os.path.exists(T + "/uploads/globeflip/abc.json"), any("superseded_VID123" in f for f in os.listdir(T + "/uploads/globeflip"))), (False, True))
check("old cover item superseded", aiq.load("shorts_studio")[f"globeflip:{slug}:cover:VID123"]["status"], "superseded")
check("holds cleared", (rz_ggt.held("build")[0], rz_ggt.held("upload")[0]), (False, False))
check("old QC pass (pre-release) never uploads", "predates the last rz_ggt release" in (au.ggt_qc_current(aiq.status("globeflip", slug), dict(TPL)) or ""), True)
r, sk = w.candidates(st)
check("release -> rebuild on the same inputs", [x["tid"] for x in r], [slug])
check("superseded record does not block a re-upload", yu.existing("globeflip", "zzz", slug), None)
it = r[0]; fake(); check("rebuild passes", w.render(st, it), "episode_ready")
check("new QC pass accepted after release", au.ggt_qc_current(aiq.status("globeflip", slug), dict(TPL)), None)
TPL["commit"] = "c" * 40
r, sk = w.candidates(st)
check("new template commit -> new input hash -> rebuild", [x["tid"] for x in r], [slug])
TPL.update(ok=False, drift=["engine.py: /workspace copy != ccccccc"], reason="drift")
r, sk = w.candidates(st)
check("template drift -> no build + alert", (r, any("template check failed" in why for _, why in sk),
      any(k.startswith("ggt_template_drift") for k in st.data["alerts_sent"])), ([], True, True))
TPL.update(ok=True, drift=[], reason=None)
au.after_globeflip_upload(rz.State("rz_auto_upload"), slug, aiq.status("globeflip", slug)) if False else None
json.dump(dict(topic_id=slug, video_id="VID456", state="uploaded", uploaded_at=rz.iso(), video_sha256="n"), open(T + "/uploads/globeflip/n.json", "w"))
au.after_globeflip_upload(rz.State("rz_auto_upload"), slug, aiq.status("globeflip", slug))
ii = aiq.load("shorts_studio")
check("new video gets its own pending cover item; old stays superseded",
      (ii[f"globeflip:{slug}:cover:VID456"]["status"], ii[f"globeflip:{slug}:cover:VID123"]["status"]), ("pending", "superseded"))

# real drift() against a temp git repo
import subprocess as sp
R = T + "/gitrepo"; os.makedirs(R + "/next6/eng_test/ggt_template")
open(R + "/next6/eng_test/ggt_template/engine.py", "w").write("v1\n")
for c in (["init", "-q", "-b", "box/ggt-template-v2"], ["add", "-A"], ["-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "v1"]):
    sp.run(["git", "-C", R] + c, check=True)
CP = T + "/tplcopy"; os.makedirs(CP); open(CP + "/engine.py", "w").write("v1\n")
rz_ggt.GIT_DIR, rz_ggt.TPL_DIR = R, CP
head = sp.run(["git", "-C", R, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
check("branch head resolved (local branch fallback)", rz_ggt.branch_head()[0], head)
check("identical copy -> no drift", rz_ggt.drift(head), [])
open(CP + "/engine.py", "w").write("v2\n")
check("edited copy -> drift reported", rz_ggt.drift(head), ["engine.py: /workspace copy != " + head[:7]])
print("FAIL" if fails else "ALL OK", fails)
sys.exit(1 if fails else 0)
