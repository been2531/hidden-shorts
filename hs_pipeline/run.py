"""Hidden Systems pipeline orchestrator: topic in -> READY mp4 + metadata out.

  python3 -m hs_pipeline.run hs_102_fuel_nozzle          # one episode, resume where it stopped
  python3 -m hs_pipeline.run --all                        # every episodes/*.json, independently
  python3 -m hs_pipeline.run hs_102_fuel_nozzle --module trace_2d [--force]   # one module alone
  python3 -m hs_pipeline.run hs_102_fuel_nozzle --status   # print module states, run nothing

Episodes are independent: one paused (e.g. 'needs opening photo') or deferred
(box busy) episode never blocks the others.  Modules are idempotent (input
hash), so re-running is always safe; the AI is woken only by a module that
pauses for outside input or fails unrecoverably, once per reason."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .common import (DEFERRED, DONE, EPISODES, ROOT, be_nice, load_cfg, load_episode, read_status, run_dir,
                     run_module, write_status)
from .modules import BY_NAME, ORDER


def make_ctx(ep: str, cfg: dict, **kw) -> dict:
    spec = load_episode(ep)
    sp = ROOT / spec.get("story", f"stories/{ep}.json")
    return {"ep": ep, "cfg": cfg, "spec": spec, "spec_path": EPISODES / f"{ep}.json", "story_path": sp,
            "story": lambda: json.loads(sp.read_text()) if sp.exists() else {}, **kw}


def run_episode(ep: str, cfg: dict, force: bool = False, preview_only: bool = False, keep_frames: bool = False,
                log=print) -> dict:
    ctx = make_ctx(ep, cfg, keep_frames=keep_frames)
    if (ctx["story"]() or {}).get("mode") == "hybrid":
        return run_hybrid_episode(ctx, force=force, preview_only=preview_only, log=log)
    trail = []
    for mod in ORDER[:3]:
        r = run_module(mod, ctx, force=force)
        trail.append((mod.name, r["state"]))
        if r["state"] != DONE:
            return finish(ep, trail, r)
    rounds = int(cfg["qc"]["max_fix_iter"]) + 2          # fixes + preview pass + final
    from .modules.render import stage as render_stage
    for _ in range(rounds):
        ctx["force_stage"] = None
        ctx["force_stage"] = render_stage(ctx)      # pinned for this render+qc pair
        r = run_module(BY_NAME["render"], ctx, force=force)
        trail.append(("render", r["state"] + ("/" + str((r.get("info") or {}).get("stage")) if r.get("info") else "")))
        if r["state"] != DONE:
            return finish(ep, trail, r)
        q = run_module(BY_NAME["qc"], ctx, force=force)
        v = (q.get("info") or {}).get("verdict")
        trail.append(("qc", f"{q['state']}/{v}"))
        if q["state"] != DONE:
            return finish(ep, trail, q)
        if v == "ready":
            break
        if v == "preview_pass" and preview_only:
            return finish(ep, trail, {"state": "preview_pass", "why": []})
        force = False
    else:
        return finish(ep, trail, {"state": "failed", "why": ["render/qc rounds exhausted"]})
    p = run_module(BY_NAME["publish"], ctx)
    trail.append(("publish", p["state"]))
    return finish(ep, trail, {"state": "READY" if p["state"] in ("disabled", DONE) else p["state"],
                              "why": p.get("why", []), "needs": p.get("needs")})


def run_hybrid_episode(ctx: dict, force: bool = False, preview_only: bool = False, log=print) -> dict:
    """mode "hybrid": topic -> real opening -> hybrid (stock+2D+TTS+captions) -> publish.
    The hybrid module runs its own preview/final stages and QC, so the render/qc
    round loop of the 2D path does not apply here."""
    ep, cfg = ctx["ep"], ctx["cfg"]
    from .modules import BY_NAME
    trail = []
    for mod in (BY_NAME["topic_story"], BY_NAME["real_opening"]):
        r = run_module(mod, ctx, force=force)
        trail.append((mod.name, r["state"]))
        if r["state"] != DONE:
            return finish(ep, trail, r)
    h = BY_NAME["hybrid"]
    for stage_name in ("preview", "final"):
        ctx["force_stage"] = stage_name
        r = run_module(h, ctx, force=force)
        info = r.get("info") or {}
        trail.append(("hybrid", f"{r['state']}/{info.get('stage')}:{info.get('verdict')}"))
        if r["state"] != DONE:
            return finish(ep, trail, r)
        if not info.get("pass"):
            return finish(ep, trail, {"state": "failed", "why": r.get("why") or ["hybrid QC failed"],
                                      "needs": r.get("needs"), "info": info})
        if info.get("stage") == "preview" and preview_only:
            return finish(ep, trail, {"state": "preview_pass", "why": [], "info": info})
        if info.get("stage") == "final" and info.get("verdict") != "ready":
            return finish(ep, trail, {"state": "failed", "why": ["final pass not recorded"], "info": info})
    ctx.pop("force_stage", None)
    p = run_module(BY_NAME["publish"], ctx)
    trail.append(("publish", p["state"]))
    return finish(ep, trail, {"state": "READY" if p["state"] in ("disabled", DONE) else p["state"],
                              "why": p.get("why", []), "needs": p.get("needs")})


def finish(ep, trail, last) -> dict:
    st = {"state": last["state"], "trail": trail, "why": last.get("why", []), "needs": last.get("needs"),
          "wake": last.get("wake")}
    write_status(ep, "pipeline", st)
    return st


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("episode", nargs="?")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--module", choices=sorted(BY_NAME))
    ap.add_argument("--force", action="store_true", help="re-run even if inputs are unchanged")
    ap.add_argument("--preview-only", action="store_true", help="stop after the 540 preview passes QC")
    ap.add_argument("--keep-frames", action="store_true")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--config")
    a = ap.parse_args(argv)
    cfg = load_cfg(Path(a.config) if a.config else None)
    be_nice(int(cfg["render"].get("nice", 19)))
    eps = sorted(p.stem for p in EPISODES.glob("*.json")) if a.all else [a.episode]
    if not eps or eps == [None]:
        ap.error("episode or --all")
    rc = 0
    for ep in eps:
        if a.status:
            print(ep, {m.name: (read_status(ep, m.name) or {}).get("state") for m in ORDER},
                  (read_status(ep, "pipeline") or {}).get("state"))
            continue
        try:
            if a.module:
                r = run_module(BY_NAME[a.module], make_ctx(ep, cfg, keep_frames=a.keep_frames), force=a.force)
                print(json.dumps({"ep": ep, "module": a.module, "state": r["state"], "why": r.get("why")}, ensure_ascii=False))
                rc |= r["state"] not in (DONE, "disabled", DEFERRED)
            else:
                r = run_episode(ep, cfg, force=a.force, preview_only=a.preview_only, keep_frames=a.keep_frames)
                print(json.dumps({"ep": ep, **r}, ensure_ascii=False, default=str))
                rc |= r["state"] not in ("READY", "preview_pass", DEFERRED, "paused")
        except Exception as e:          # one broken episode never stops the others
            print(json.dumps({"ep": ep, "state": "error", "why": [f"{type(e).__name__}: {e}"]}))
            rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
