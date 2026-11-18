"""4h. hybrid: story (mode "hybrid") -> stock + 2D cutaway + TTS + captions -> mp4.

Runs the whole hybrid path in one module (its sub-modules live in
``hs_pipeline/hybrid``): stock resolve + license record, voice, timeline,
cutaway render, audio mix, frame encode, QC and the review sheet.

Stage: 'preview' (540x960) until the hybrid QC passes for these exact inputs,
then 'final' (1080x1920) - the same two-stage contract the 2D render module
uses, so a broken story never burns a full-size render.

Outputs: runs/<ep>/render_hybrid.json, out/<ep>/<tag>.mp4, out/<ep>/<tag>_sheet.png
"""
from __future__ import annotations

import glob
import json
from pathlib import Path

from ..common import DEFERRED, DONE, RETRY, ROOT, Module, be_nice, box_free, input_hash, read_status, run_dir

ENGINE = (sorted(glob.glob(str(ROOT / "hs_pipeline" / "hybrid" / "*.py")))
          + sorted(glob.glob(str(ROOT / "overlay_qc" / "*.py")))
          + sorted(glob.glob(str(ROOT / "flat2d" / "*.py")))
          + [str(ROOT / "tools" / "story_2d.py")])


def _story(ctx) -> dict:
    return ctx["story"]()


def _parts(ctx) -> Path:
    c = (_story(ctx).get("cutaway") or {})
    p = c.get("parts") or (ROOT / ctx["spec"]["asset_dir"] / "parts.json")
    return Path(p) if Path(p).is_absolute() else ROOT / p


def _src_story(ctx) -> Path:
    c = (_story(ctx).get("cutaway") or {})
    p = c.get("story")
    return (ROOT / p) if p else ctx["story_path"]


def story_hash(ctx) -> str:
    files = [ctx["story_path"], _parts(ctx), _src_story(ctx)]
    for seg in (_story(ctx).get("segments") or []):
        for st in (seg.get("stills") or ([seg["still"]] if seg.get("still") else [])):
            if st.get("file"):
                f = ROOT / st["file"]
                if f.exists():
                    files.append(f)
    return input_hash(files)


def stage(ctx) -> str:
    if ctx.get("force_stage"):
        return ctx["force_stage"]
    q = read_status(ctx["ep"], "hybrid") or {}
    info = q.get("info") or {}
    ok = info.get("pass") and info.get("story_hash") == story_hash(ctx)
    return "final" if ok else "preview"


def result_path(ctx, stg=None) -> Path:
    return run_dir(ctx["ep"]) / f"render_hybrid_{stg or stage(ctx)}.json"


class Hybrid(Module):
    name = "hybrid"
    version = 1

    def inputs(self, ctx):
        return [ctx["spec_path"], ctx["story_path"], _parts(ctx), _src_story(ctx)] + [Path(p) for p in ENGINE] + \
            [ROOT / s["file"] for seg in (_story(ctx).get("segments") or [])
             for s in (seg.get("stills") or ([seg["still"]] if seg.get("still") else []))
             if s.get("file") and (ROOT / s["file"]).exists()]

    def extra(self, ctx):
        return {"stage": stage(ctx), "size": ctx["cfg"]["render"][stage(ctx)]}

    def outputs(self, ctx):
        return [result_path(ctx)]

    def run(self, ctx):
        from hs_pipeline.hybrid.pipeline import run_hybrid
        from hs_pipeline.hybrid import qc as HQ
        stg = stage(ctx)
        ok, why = box_free()
        if not ok and ctx["cfg"]["render"].get("no_wait", True):
            return {"state": DEFERRED, "why": [f"box busy ({why}): not queued"]}
        be_nice(int(ctx["cfg"]["render"].get("nice", 19)))
        W, H = ctx["cfg"]["render"][stg]
        out_dir = ROOT / "out" / ctx["ep"]
        tag = f"preview_{ctx['ep']}_{W}" if stg == "preview" else ctx["ep"]
        r = run_hybrid(ctx["story_path"], out_dir, W, H, tag=tag, final=(stg == "final"),
                       keep_frames=bool(ctx.get("keep_frames")), log=lambda s: print(s, flush=True))
        band = tuple((_story(ctx).get("captions") or {}).get("band") or (0.665, 0.820))
        n_frames = int(round(float(r["timeline"]["duration_s"]) * int(_story(ctx).get("fps", 30))))
        times = [0.4 + i * (float(r["timeline"]["duration_s"]) - 0.8) / 11 for i in range(12)]
        sheet = HQ.sheet(Path(r["mp4"]), out_dir / f"{tag}_sheet.png", W, H, band=band, times=times)
        res = {"stage": stg, "size": [W, H], "mp4": r["mp4"], "pass": bool(r["qc"]["pass"]),
               "why": r["qc"]["why"], "qc": r["qc"], "timeline": r["timeline"], "probe": r["probe"],
               "sheet": sheet["png"], "story_hash": story_hash(ctx), "captions": r["captions"],
               "voice": r["steps"].get("voice"), "license_qc": r.get("license_qc"),
               "cutaway": r["steps"].get("cutaway")}
        result_path(ctx, stg).write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str))
        info = {"stage": stg, "pass": res["pass"], "story_hash": res["story_hash"],
                "verdict": "ready" if (stg == "final" and res["pass"]) else ("preview_pass" if res["pass"] else "qa_fail"),
                "mp4": res["mp4"], "sheet": sheet["png"]}
        return {"state": DONE, "outputs": [result_path(ctx, stg)], "info": info,
                "why": [] if res["pass"] else res["why"],
                "needs": None if res["pass"] else {"who": "ai", "what": "fix the hybrid story/gates"}}
