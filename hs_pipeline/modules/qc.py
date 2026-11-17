"""5. qc + fix rules: render result -> verdict.

Existing gates (plan/overlay/frame/audio, run inside the render) decide pass.
On fail each reason is classified by tools/episode_fix_rules; a rule with a
clamped delta is applied to runs/<ep>/overrides.json (verdict 'fix_applied',
the orchestrator re-renders).  Max cfg.qc.max_fix_iter fixes per episode;
no rule / needs_human / exhausted -> 'failed' with ONE wake.  Gates are never
loosened here.  A passing FINAL render writes out/<ep>/READY.json and the
upload metadata publish/<ep>.json (from the story's localization)."""
from __future__ import annotations

import json
from pathlib import Path

from ..common import DONE, FAILED, PAUSED, ROOT, Module, rel, mirror, now, run_dir
from .render import overrides_path, result_path, stage, story_hash


def fix_state_path(ctx) -> Path:
    return run_dir(ctx["ep"]) / "fix_state.json"


def write_publish_meta(ctx, mp4: str) -> Path:
    st = ctx["story"]()
    loc = st.get("localization") or {}
    en = loc.get("en") or {}
    meta = {"id": ctx["ep"], "brand": "hidden_systems", "status": "READY (pipeline) - upload only when publish.enabled",
            "title": en.get("title") or st.get("topic"), "description": en.get("description", ""),
            "categoryId": "28", "defaultLanguage": "en", "defaultAudioLanguage": "en", "made_for_kids": False,
            "altered_content": True, "file": rel(Path(mp4)) if Path(mp4).is_absolute() else mp4,
            "localizations": {k: v for k, v in loc.items() if k != "en"},
            "publish_at_kst": ctx["spec"].get("publish_at_kst") or ctx["cfg"]["publish"].get("default_publish_at_kst"),
            "credits": st.get("credits"), "sources": st.get("sources")}
    for k in ("pinned_comment", "firstComment", "title_keywords", "tags"):
        if st.get(k):
            meta[k] = st[k]
    p = ROOT / "publish" / f"{ctx['ep']}.json"
    # MERGE: keys only the publish JSON carries (pinned_comment / firstComment
    # added by hand or by another tool, variants, tags ...) survive a re-run.
    old = {}
    if p.exists():
        try:
            old = json.loads(p.read_text())
        except ValueError:
            old = {}
    p.write_text(json.dumps({**old, **meta}, indent=1, ensure_ascii=False))
    return p


class QC(Module):
    name = "qc"
    version = 1

    def inputs(self, ctx):
        from .. import review as RV
        return [result_path(ctx), fix_state_path(ctx), RV.score_path(ctx["ep"])]

    def outputs(self, ctx):
        return []

    def run(self, ctx):
        from tools.episode_fix_rules import FixState, classify, needs_human
        stg = stage(ctx)
        rp = result_path(ctx, stg)
        if not rp.exists():
            return {"state": FAILED, "why": [f"no render result for stage {stg}"], "wake_reason": "qc without render"}
        r = json.loads(rp.read_text())
        sh = story_hash(ctx)
        if r.get("story_hash") != sh:
            return {"state": "retry", "why": ["render result is stale for current inputs"]}
        if r["pass"]:
            if stg == "preview":
                return {"state": DONE, "info": {"verdict": "preview_pass", "story_hash": sh}}
            # independent review gate: automatic gates passed, but READY needs
            # a recorded videoReview score >= min for THIS mp4 (hs_pipeline.review)
            from .. import review as RV
            rq = ctx["cfg"].get("review") or {}
            if rq.get("enabled", True):
                min_s = float(rq.get("min_score", RV.MIN_SCORE))
                rec = RV.recorded(ctx["ep"], Path(r["mp4"]))
                if rec is None or rec["score"] < min_s:
                    # an older READY (previous render) must not survive a new, unreviewed mp4
                    old_ready = ROOT / "out" / ctx["ep"] / "READY.json"
                    if old_ready.exists():
                        old_ready.replace(old_ready.with_name("READY.superseded.json"))
                if rec is None:
                    req_p = RV.request_path(ctx["ep"])
                    old = json.loads(req_p.read_text()) if req_p.exists() else {}
                    if old.get("sha256") != RV.sha256(Path(r["mp4"])):
                        RV.make_request(ctx["ep"], Path(r["mp4"]), sh, min_s)
                        mirror([RV.review_dir(ctx["ep"]) / "contact_sheet.png", RV.review_dir(ctx["ep"]) / "audio.png"],
                               ctx["cfg"], "pipeline")
                    return {"state": PAUSED, "why": ["awaiting independent videoReview score >= %.0f" % min_s],
                            "needs": {"who": "ai", "what": "videoReview", "request": rel(req_p),
                                      "record": f"python3 -m hs_pipeline.review {ctx['ep']} --score X --by videoReview"},
                            "info": {"verdict": "review_pending", "story_hash": sh, "mp4": r["mp4"]},
                            "wake_reason": "review pending " + RV.sha256(Path(r["mp4"]))[:10]}
                if rec["score"] < min_s:
                    return {"state": FAILED, "why": [f"qc: episode review score {rec['score']:.1f} < {min_s:.1f}: {rec.get('notes', '')}"[:400]],
                            "needs": {"who": "ai", "what": "root-cause fix from review notes", "review": rel(RV.score_path(ctx["ep"]))},
                            "info": {"verdict": "review_failed", "story_hash": sh, "mp4": r["mp4"]},
                            "wake_reason": "review failed " + rec["sha256"][:10]}
            ready = ROOT / "out" / ctx["ep"] / "READY.json"
            meta = write_publish_meta(ctx, r["mp4"])
            ready.write_text(json.dumps({"ep": ctx["ep"], "mp4": r["mp4"], "meta": rel(meta),
                                         "qa_pass": True, "t": now(), "metrics": r.get("metrics"),
                                         "review": RV.recorded(ctx["ep"], Path(r["mp4"])) if rq.get("enabled", True) else None}, indent=1, default=str))
            mirror([Path(r["mp4"]), ready], ctx["cfg"], "pipeline")
            return {"state": DONE, "outputs": [ready, meta], "info": {"verdict": "ready", "story_hash": sh, "mp4": r["mp4"]}}
        story = ctx["story"]()
        checks = classify(r["why"])
        fs = FixState([b["id"] for b in story["beats"]], max_iter=int(ctx["cfg"]["qc"]["max_fix_iter"]))
        fp = fix_state_path(ctx)
        prev = json.loads(fp.read_text()) if fp.exists() else {}
        fs.overrides = prev.get("overrides", {})
        fs.fixes = prev.get("fixes", [])
        fs.seen = prev.get("seen", [fs._snapshot()])
        it = int(prev.get("iter", 0))
        if stg == "final":       # no loop at final size (same as finish_episode): a final-only failure is a root cause
            cont, did = False, []
            fs.stop_reason = "final render failed after preview pass"
        else:
            cont, did = fs.step(checks, it + 1)
        if cont and did:
            overrides_path(ctx).write_text(json.dumps(fs.apply_to_story(story), indent=1))
            fp.write_text(json.dumps({"iter": it + 1, "overrides": fs.overrides, "fixes": fs.fixes, "seen": fs.seen}, indent=1))
            return {"state": DONE, "info": {"verdict": "fix_applied", "iter": it + 1,
                                            "changes": [d["rule"] for d in did]}}
        who = needs_human(checks)
        return {"state": FAILED, "why": r["why"],
                "needs": {"who": "ai", "what": "root-cause fix (engine/story)", "needs_human": who,
                          "stop": fs.stop_reason or "no rule"},
                "wake_reason": "qc " + stg + ": " + ",".join(sorted(c["name"] for c in checks))[:200]}
