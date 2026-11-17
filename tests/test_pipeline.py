"""Pipeline contract tests (no render, no network, no upload).
Run: python3 tests/test_pipeline.py"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["HS_PIPELINE_NO_AIQ"] = "1"          # never touch the real AI queue from tests

from hs_pipeline import common as C  # noqa: E402


def _sandbox():
    d = Path(tempfile.mkdtemp())
    C.RUNS = d / "runs"
    return d


def _cfg(**kw):
    cfg = json.loads(C.CONFIG.read_text())
    cfg["opening"]["cc0_search"] = False
    cfg["opening"]["backup_store"] = ""
    cfg.update(kw)
    return cfg


class Dummy(C.Module):
    name = "dummy"

    def __init__(self, f, result):
        self.f, self.result, self.calls = f, result, 0

    def inputs(self, ctx):
        return [self.f]

    def run(self, ctx):
        self.calls += 1
        return dict(self.result)


def test_idempotent_and_rehash():
    d = _sandbox()
    f = d / "in.txt"
    f.write_text("a")
    m = Dummy(f, {"state": C.DONE})
    ctx = {"ep": "t1", "cfg": _cfg()}
    C.run_module(m, ctx)
    r = C.run_module(m, ctx)
    assert r.get("skipped") and m.calls == 1
    f.write_text("b")
    C.run_module(m, ctx)
    assert m.calls == 2


def test_pause_wakes_once_and_never_spins():
    d = _sandbox()
    f = d / "in.txt"
    f.write_text("a")
    m = Dummy(f, {"state": C.PAUSED, "why": ["no photo"], "wake_reason": "needs opening photo"})
    ctx = {"ep": "t2", "cfg": _cfg()}
    for _ in range(3):
        C.run_module(m, ctx)
    C.run_module(m, ctx, force=True)
    wakes = [json.loads(x) for x in (C.RUNS / "wakes.jsonl").read_text().splitlines()]
    assert len(wakes) == 1 and wakes[0]["reason"] == "needs opening photo", wakes
    assert m.calls == 2       # paused + same inputs = skipped until something changes


def test_retry_then_failed_one_wake():
    d = _sandbox()
    f = d / "in.txt"
    f.write_text("a")
    m = Dummy(f, {"state": C.RETRY, "why": ["flaky"]})
    ctx = {"ep": "t3", "cfg": _cfg(max_attempts=3)}
    states = [C.run_module(m, ctx)["state"] for _ in range(4)]
    assert states == ["retry", "retry", "failed", "failed"], states
    assert len((C.RUNS / "wakes.jsonl").read_text().splitlines()) == 1


def test_render_deferred_when_busy_no_wake():
    from hs_pipeline.modules import render as R
    _sandbox()
    R.box_free = lambda: (False, "load 9 >= 6")
    ctx = {"ep": "hs_102_fuel_nozzle", "cfg": _cfg(), "spec": json.loads((ROOT / "episodes/hs_102_fuel_nozzle.json").read_text()),
           "story_path": ROOT / "stories/hs_102_fuel_nozzle.json"}
    ctx["story"] = lambda: json.loads(ctx["story_path"].read_text())
    r = C.run_module(R.Render(), ctx)
    assert r["state"] == "deferred" and not (C.RUNS / "wakes.jsonl").exists()
    assert r["attempts"] == 0


def test_real_opening_request_when_no_photo():
    from hs_pipeline.modules.real_opening import RealOpening
    d = _sandbox()
    sp = d / "story.json"
    sp.write_text(json.dumps({"opening_real": {}}))
    ctx = {"ep": "t5", "cfg": _cfg(), "spec": {"mechanism": "fuel_nozzle_autoshutoff", "topic": "x"},
           "spec_path": sp, "story_path": sp, "story": lambda: json.loads(sp.read_text())}
    r = C.run_module(RealOpening(), ctx)
    assert r["state"] == "paused"
    req = json.loads((C.RUNS / "t5" / "opening_request.json").read_text())
    assert "SIDE-ON" in req["prompt"] and req["pose"]["view"].startswith("side-on")


def test_publish_disabled_touches_nothing():
    import subprocess
    from hs_pipeline.modules import publish as P
    _sandbox()

    def boom(*a, **k):
        raise AssertionError("publish ran a subprocess while disabled")
    orig_run = subprocess.run          # (P.subprocess IS subprocess: save before patching)
    P.subprocess.run = boom
    ctx = {"ep": "t6", "cfg": _cfg()}
    assert ctx["cfg"]["publish"]["enabled"] is False          # shipped config: disabled
    r = C.run_module(P.Publish(), ctx)
    assert r["state"] == "disabled", r
    cfg = _cfg()
    cfg["publish"] = {**cfg["publish"], "enabled": True, "channel_id": "UCwrong"}
    r = C.run_module(P.Publish(), {"ep": "t6b", "cfg": cfg})
    assert r["state"] == "failed" and "channel" in r["why"][0]
    P.subprocess.run = orig_run


def test_story_validation():
    from hs_pipeline.modules.topic_story import validate_story
    st = json.loads((ROOT / "stories/hs_102_fuel_nozzle.json").read_text())
    assert validate_story(st) == []
    st["claims"][0]["source"] = "nope"
    assert any("unknown source" in w for w in validate_story(st))


def test_trace_edge_fit_hs102():
    """The committed v3 drawing follows the photo: body edge p90 <= 1.5 %W."""
    rep = json.loads((ROOT / "assets/2d/fuel_nozzle_v3/trace_report.json").read_text())
    b = rep["edge_fit"]["body"]
    assert b["p90_w"] <= 0.015 and b["within_tol"] >= 0.9, b


def test_running_status_keeps_info():
    """A module reading another's verdict mid-run (render stage <- qc) must not
    see it wiped by the 'running' marker (the bug that looped final->preview)."""
    d = _sandbox()
    f = d / "in.txt"
    f.write_text("a")
    ctx = {"ep": "t9", "cfg": _cfg()}
    C.run_module(Dummy(f, {"state": C.DONE, "info": {"verdict": "preview_pass"}}), ctx)
    f.write_text("b")
    seen = {}

    class Peek(Dummy):
        def run(self, ctx):
            seen.update(C.read_status("t9", "dummy").get("info") or {})
            return {"state": C.DONE, "info": {"verdict": "ready"}}
    C.run_module(Peek(f, {}), ctx)
    assert seen.get("verdict") == "preview_pass", seen


def test_bg_tolerance_covers_grid():
    import json as _j
    from tools.story_2d import bg_tolerance
    sty = _j.loads((ROOT / "brand/hs2d_signature.json").read_text())
    t = bg_tolerance(sty)
    assert 40 < t < 80, t                    # grid line (~26) tolerated, real content (>100) still caught




def test_publish_meta_merges_and_keeps_pinned_comment():
    """write_publish_meta must MERGE: a pinned_comment/firstComment/variants
    already in publish/<ep>.json survive a QC re-run; story fields refresh."""
    from hs_pipeline.modules import qc as Q
    d = _sandbox()
    (d / "publish").mkdir()
    old_root = Q.ROOT
    Q.ROOT = d
    try:
        p = d / "publish" / "ep_x.json"
        p.write_text(json.dumps({"id": "ep_x", "title": "old", "firstComment": "keep me?", "variants": {"a": {}}}))
        st = {"topic": "t", "localization": {"en": {"title": "Thing: Why It Works 🤔", "description": "d"}},
              "pinned_comment": "Which one would you trust? 👇"}
        ctx = {"ep": "ep_x", "story": lambda: st, "spec": {}, "cfg": {"publish": {}}}
        Q.write_publish_meta(ctx, "out/ep_x/ep_x.mp4")
        m = json.loads(p.read_text())
        assert m["title"] == "Thing: Why It Works 🤔"
        assert m["firstComment"] == "keep me?" and m["variants"] == {"a": {}}
        assert m["pinned_comment"] == "Which one would you trust? 👇"
    finally:
        Q.ROOT = old_root


def test_post_comment_inserts_verifies_and_never_claims_pin():
    import ytupload
    calls = []

    def fake(method, url, params=None, body=None, headers=None, **kw):
        calls.append((method, url.rsplit("/", 1)[-1], params, body))
        if url.endswith("/channels"):
            return 200, {}, {"items": [{"id": "UCVmFq5azypW651i7pZJdcUg", "snippet": {"title": "HS"}}]}
        if method == "POST":
            return 200, {}, {"id": "T1", "snippet": {"topLevelComment": {"id": "C1"}}}
        return 200, {}, {"items": [{"snippet": {"topLevelComment": {"snippet": {
            "videoId": "V1", "textOriginal": body or "hi", "authorChannelId": {"value": "UCVmFq5azypW651i7pZJdcUg"}}}}}]}
    r = ytupload.post_comment("at", "V1", "hi", expected_channel_id="UCVmFq5azypW651i7pZJdcUg", http_fn=fake)
    post = [c for c in calls if c[0] == "POST"][0]
    assert post[1] == "commentThreads" and post[3]["snippet"]["videoId"] == "V1"
    assert post[3]["snippet"]["topLevelComment"]["snippet"]["textOriginal"] == "hi"
    assert r["verified"] and r["thread_id"] == "T1" and r["pinned"] is False and "Studio" in r["pin"]


def test_review_gate_blocks_ready_until_score():
    """A passing FINAL render is not READY: qc writes a review pack + request
    and pauses (one wake); a score < 7 fails; >= 7 for the same mp4 -> READY."""
    import subprocess
    from hs_pipeline import review as RV
    from hs_pipeline.modules import qc as Q
    d = _sandbox()
    for sub in ("publish", "out/ep_r"):
        (d / sub).mkdir(parents=True)
    mp4 = d / "out/ep_r/ep_r.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=108x192:d=2:r=10", "-f", "lavfi",
                    "-i", "sine=f=440:d=2", "-shortest", "-pix_fmt", "yuv420p", str(mp4)], check=True)
    saved = (Q.ROOT, RV.ROOT, Q.story_hash, Q.mirror)
    Q.ROOT = RV.ROOT = d
    Q.story_hash = lambda ctx: "h1"
    Q.mirror = lambda *a, **k: None
    try:
        ctx = {"ep": "ep_r", "force_stage": "final", "spec": {}, "cfg": _cfg(), "story": lambda: {"beats": [{"id": "a"}]}}
        rp = C.run_dir("ep_r") / "render_final.json"
        rp.write_text(json.dumps({"pass": True, "story_hash": "h1", "mp4": str(mp4), "why": []}))
        (d / "out/ep_r/READY.json").write_text("{}")         # stale READY of an older render
        r = C.run_module(Q.QC(), ctx)
        assert r["state"] == C.PAUSED and r["info"]["verdict"] == "review_pending", r
        assert (d / "out/ep_r/READY.superseded.json").exists()
        req = json.loads(RV.request_path("ep_r").read_text())
        assert req["sha256"] == RV.sha256(mp4) and req["min_score"] == 7
        assert (d / req["contact_sheet"]).exists() and (d / req["audio_plot"]).exists()
        assert not (d / "out/ep_r/READY.json").exists()
        r2 = C.run_module(Q.QC(), ctx)                      # same inputs: stays paused, no new wake
        assert r2.get("skipped") or r2["state"] == C.PAUSED
        RV.record("ep_r", 5, "test", "dead air")
        r3 = C.run_module(Q.QC(), ctx)
        assert r3["state"] == C.FAILED and "review score 5.0 < 7.0" in r3["why"][0]
        assert not (d / "out/ep_r/READY.json").exists()
        RV.record("ep_r", 8, "test", "ok")
        r4 = C.run_module(Q.QC(), ctx)
        assert r4["state"] == C.DONE and r4["info"]["verdict"] == "ready", r4
        rd = json.loads((d / "out/ep_r/READY.json").read_text())
        assert rd["review"]["score"] == 8
        mp4.write_bytes(mp4.read_bytes() + b"x")                # a different mp4 needs its own review
        assert RV.recorded("ep_r", mp4) is None
    finally:
        Q.ROOT, RV.ROOT, Q.story_hash, Q.mirror = saved


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f()
            print("ok", n)
