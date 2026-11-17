"""4. render (flat2d): story + parts + self-fix overrides -> mp4 + story_log.

Stage: 'preview' (540x960, motion QA) until qc passes the preview for these
exact inputs, then 'final' (1080x1920).  Box-load aware: if the shared load
gate says busy the module returns 'deferred' (never queued, never waits, no
wake); the next orchestrator tick retries.  Runs at nice 19."""
from __future__ import annotations

import glob
import json
from pathlib import Path

from ..common import DEFERRED, DONE, RETRY, ROOT, Module, be_nice, box_free, read_status, run_dir

ENGINE = sorted(glob.glob(str(ROOT / "flat2d" / "*.py"))) + sorted(glob.glob(str(ROOT / "overlay_qc" / "*.py"))) + [str(ROOT / "tools" / "story_2d.py"),
                                                               str(ROOT / "tools" / "story_episode.py")]


def stage(ctx) -> str:
    if ctx.get("force_stage"):
        return ctx["force_stage"]
    q = read_status(ctx["ep"], "qc") or {}
    info = q.get("info") or {}
    return "final" if info.get("verdict") in ("preview_pass", "ready", "review_pending", "review_failed") and info.get("story_hash") == story_hash(ctx) else "preview"


def story_hash(ctx) -> str:
    from ..common import input_hash
    return input_hash([ctx["story_path"], ROOT / ctx["spec"]["asset_dir"] / "parts.json", overrides_path(ctx)])


def overrides_path(ctx) -> Path:
    return run_dir(ctx["ep"]) / "overrides.json"


def result_path(ctx, stg=None) -> Path:
    return run_dir(ctx["ep"]) / f"render_{stg or stage(ctx)}.json"


class Render(Module):
    name = "render"
    version = 1

    def inputs(self, ctx):
        return [ctx["story_path"], ROOT / ctx["spec"]["asset_dir"] / "parts.json", overrides_path(ctx)] + \
            [Path(p) for p in ENGINE]

    def extra(self, ctx):
        return {"stage": stage(ctx), "size": ctx["cfg"]["render"][stage(ctx)]}

    def outputs(self, ctx):
        return [result_path(ctx)]

    def run(self, ctx):
        from tools import story_episode as SE
        stg = stage(ctx)
        ok, why = box_free()
        if not ok and ctx["cfg"]["render"].get("no_wait", True):
            return {"state": DEFERRED, "why": [f"box busy ({why}): not queued"]}
        be_nice(int(ctx["cfg"]["render"].get("nice", 19)))
        W, H = ctx["cfg"]["render"][stg]
        ov = json.loads(overrides_path(ctx).read_text()) if overrides_path(ctx).exists() else None
        out_dir = ROOT / "out" / ctx["ep"]
        tag = f"preview_{ctx['ep']}_{W}" if stg == "preview" else ctx["ep"]
        log = SE.run_story(ctx["story_path"], out_dir, W, H, overrides=ov, tag=tag, final=(stg == "final"),
                           keep_png=bool(ctx.get("keep_frames")))
        res = {"stage": stg, "size": [W, H], "mp4": log.get("mp4"), "pass": bool(log["qa"]["pass"]),
               "why": log["qa"]["why"], "metrics": log.get("metrics"), "story_hash": story_hash(ctx),
               "frames_png": log.get("frames_png")}
        result_path(ctx, stg).write_text(json.dumps(res, indent=1, default=str))
        if not log.get("mp4") and not log["qa"]["why"]:
            return {"state": RETRY, "why": ["render produced no mp4"]}
        return {"state": DONE, "outputs": [result_path(ctx, stg)], "info": {"stage": stg, "pass": res["pass"]}}
