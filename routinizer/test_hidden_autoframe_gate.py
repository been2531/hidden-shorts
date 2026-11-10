"""Unit tests for Hidden autoframe-gate constants and QC decision (no render, no Telegram)."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rz_hidden_autoframe_gate as g

fails = []

def check(lbl, got, want=True):
    ok = got == want
    print(("ok " if ok else "BAD") + f" {lbl}: {got!r}" + ("" if ok else f" (want {want!r})"))
    if not ok:
        fails.append(lbl)

# constants are fixed (Hidden 2026-11-10)
check("safe x0", g.SAFE_X0, 0.08)
check("safe x1", g.SAFE_X1, 0.92)
check("safe y0", g.SAFE_Y0, 0.08)
check("safe y1", g.SAFE_Y1, 0.64)
check("long axis min", g.LONG_AXIS_MIN, 0.60)
check("clip max", g.CLIP_MAX, 0)
check("empty max", g.EMPTY_MAX, 0)
check("caption overlap max", g.CAPTION_OVERLAP_MAX, 0)
check("caption y0", g.CAPTION_Y0, 1282)
check("caption y1", g.CAPTION_Y1, 1376)
check("order starts with hs_021", g.EPISODES[0]["tid"], "hs_021")
check("order", [e["tid"] for e in g.EPISODES], ["hs_021", "hs_018", "hs_019", "hs_020", "hs_016", "hs_017"])
check("render_only default", g.RENDER_ONLY, True)
check("engine pin", g.ENGINE_COMMIT[:7], "0608c40")
check("old job without engine_commit is not done", g.job_done_for_engine({"status": "fail"}), False)
check("job for this engine is done", g.job_done_for_engine({"status": "fail", "engine_commit": g.ENGINE_COMMIT[:12]}), True)
check("hold path", os.path.basename(g.HOLD_PATH), "hidden_render_hold")
rows, src = g.select_qc_rows([{"focus_fill": 0.76, "ok": True}], [{"focus_fill": 0.2, "why": ["focus bottom 1370 > safe 1228"]}])
check("select prefers engine source", src, "engine")
check("select prefers engine count", len(rows), 1)
rows, src = g.select_qc_rows([], [{"focus_fill": 0.2}])
check("select falls back to samples", src, "sampled")

# passing row: tall product filling 70% of safe height, inside the box
safe_h = (g.SAFE_Y1 - g.SAFE_Y0) * g.FRAME_H
ok_row = dict(
    focus_bbox=[200, 200, 500, 200 + 0.70 * safe_h],
    focus_fill=0.70,
    empty_ratio=0.55,
    why=[],
)
r = g.evaluate_qc([ok_row])
check("ok row passes", r["ok"], True)
check("ok row no kind", r["kind"], None)

small = dict(focus_bbox=[400, 400, 520, 520], focus_fill=0.35, empty_ratio=0.80, why=[])
r = g.evaluate_qc([small])
check("too small fails long_axis", r["ok"], False)
check("too small kind", r["kind"], "long_axis")
check("too small public", r["public_reason"], "제품이 화면에서 너무 작아요")

clipped = dict(ok_row, why=["focus bottom 1300 > safe 1228 (caption band)"],
               focus_bbox=[200, 200, 500, 1300], focus_fill=0.80)
r = g.evaluate_qc([clipped])
check("clipped kind", r["kind"], "clipped")
check("clipped public", r["public_reason"], "제품이 화면 밖으로 잘렸어요")

empty = dict(focus_bbox=None, focus_fill=0.0, empty_ratio=0.95, why=["no focus bbox"])
r = g.evaluate_qc([empty])
check("empty kind", r["kind"], "empty")
check("empty public", r["public_reason"], "빈 화면이 있어요")

# caption overlap: product enters y 1282-1376
cap = dict(focus_bbox=[200, 1100, 700, 1350], focus_fill=0.70, empty_ratio=0.50, why=[])
r = g.evaluate_qc([cap])
check("caption kind", r["kind"], "caption")
check("caption public", r["public_reason"], "자막과 제품이 겹쳤어요")
# burned-in caption glyphs used to inflate the bbox into the strip; caption_touch=False means
# the product mask outside the strip does not actually touch it
r = g.evaluate_qc([dict(ok_row, focus_bbox=[200, 1100, 700, 1350], caption_touch=False)])
check("caption_touch false ignores glyph-inflated bbox", r["ok"], True)
r = g.evaluate_qc([dict(ok_row, caption_touch=True)])
check("caption_touch true fails caption", r["kind"], "caption")

r = g.evaluate_qc([ok_row], caption_rows=[{"ok": False, "why": ["intersects"]}])
check("engine caption row fails caption", r["kind"], "caption")

r = g.evaluate_qc([ok_row], engine_failed=["composition_ok"])
check("composition_ok is superseded when our bar passes", r["ok"], True)

r = g.evaluate_qc([ok_row], engine_failed=["duration_in_target"])
check("other engine check still fails", r["kind"], "engine")
check("other engine public", r["public_reason"], "영상 검사를 통과하지 못했어요")

r = g.evaluate_qc([])
check("no rows is render_fail", r["kind"], "render_fail")

# status rewrite preserves the rest of the file
td = tempfile.mkdtemp()
sb = os.path.join(td, "board.json")
original = '{\n  "id": "hs_021_ebike_battery",\n  "status": "DRAFT - owner-proxy preview review FAILED",\n  "title": "Keep me",\n  "fact_notes": ["do not touch"]\n}\n'
open(sb, "w").write(original)
g.set_status_preserve(sb, "READY")
got = open(sb).read()
check("status became READY", '"status": "READY"' in got)
check("title preserved", '"title": "Keep me"' in got)
check("facts preserved", '"fact_notes": ["do not touch"]' in got)
check("id preserved", '"id": "hs_021_ebike_battery"' in got)
g.set_status_preserve(sb, "DRAFT - autoframe QC failed: 제품이 화면에서 너무 작아요")
got = open(sb).read()
check("draft reason written", "제품이 화면에서 너무 작아요" in got)
check("title still preserved", '"title": "Keep me"' in got)

check("public_reason render", g.public_reason("render_fail"), "영상을 만들지 못했어요")

print("FAIL" if fails else "ALL OK", fails)
sys.exit(1 if fails else 0)
