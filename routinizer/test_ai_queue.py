"""Dry test: AI queue + render readiness + auto-upload decision on a sandbox Hidden repo (no network, no uploads)."""
import json, os, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rz_ai_queue as aiq, rz_auto_upload as au
T = tempfile.mkdtemp(); H = T + "/hs"; aiq.HS = H; aiq.rz_cadence.HS = H; aiq.APPROVALS = T + "/appr"; aiq.QDIR = T + "/q"
for d in ("storyboards", "shotlib/objects", "publish", "out/hs_009_x", "out/thumbs"): os.makedirs(f"{H}/{d}")
os.makedirs(T + "/appr/hidden"); json.dump(dict(channel="hidden", topic_id="hs_009", approved_by="T", topic="x"), open(T + "/appr/hidden/hs_009.approved.json", "w"))
sb = dict(id="hs_009_x", status="DRAFT", scenes=[dict(narration="a", visual=dict(object="widget"))])
json.dump(sb, open(f"{H}/storyboards/hs_009_x.json", "w"))
def show(lbl):
    _, ch = aiq.scan(); st = aiq.hidden_status("hs_009"); c = au.candidates()
    print(f"{lbl:28} needs={st['needs']} render_ready={st['render_ready']} auto_upload={[x[3] for x in c]} q={ch}")
show("draft storyboard")
sb["status"] = "READY"; json.dump(sb, open(f"{H}/storyboards/hs_009_x.json", "w")); json.dump({}, open(f"{H}/shotlib/objects/widget.json", "w"))
show("script+asset done")
m = dict(id="hs_009", title="T", description="d", tags=["a"], categoryId="28", publish_at_kst="2026-11-14T22:00", file="out/hs_009_x/hs_009_x.mp4",
         localizations={k: {"title": f"t-{k}", "description": "d"} for k in aiq.HS_LANGS}, thumbnail_file="out/thumbs/hs_009_final.jpg")
json.dump(m, open(f"{H}/publish/hs_009.json", "w")); open(f"{H}/out/thumbs/hs_009_final.jpg", "w").write("x")
show("meta+loc+thumb done")
mp4 = f"{H}/out/hs_009_x/hs_009_x.mp4"; open(mp4, "w").write("v"); json.dump(dict(qa_pass=True, mp4=mp4), open(f"{H}/out/hs_009_x/summary.json", "w"))
show("rendered + QC pass")
print(aiq.brief("hidden_systems")); shutil.rmtree(T)
