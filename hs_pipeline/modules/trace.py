"""3. trace_2d: real photo -> parts.json (2D derived FROM the photo).

Silhouette extraction (dark low-saturation mask, hand = occluder), outline
simplification (Douglas-Peucker, occluded spans bridged by the upper hull),
automatic anchors, internals placed by the per-mechanism template
(hs_pipeline/templates/<mechanism>.py).  Writes the opening_real anchors back
into the story.  Gate: independent edge fit of the key housing (drawn outline
vs the photo's silhouette edge) p90 <= 1.5 %W and >= 90 % within tolerance.
Pauses (one wake) when the template lists per-photo hints the automatic
measure cannot be trusted for and trace_inputs.json does not supply them."""
from __future__ import annotations

import importlib
import json
from pathlib import Path

from ..common import DONE, FAILED, PAUSED, ROOT, Module, rel, mirror, run_dir

TOL_W, MIN_WITHIN = 0.015, 0.9


class Trace2D(Module):
    name = "trace_2d"
    version = 1

    def _dir(self, ctx) -> Path:
        return ROOT / ctx["spec"]["asset_dir"]

    def inputs(self, ctx):
        spec = ctx["spec"]
        op = ctx["story"]().get("opening_real") or {}
        tpl = ROOT / "hs_pipeline" / "templates" / f"{spec['mechanism']}.py"
        return ([ROOT / op["media"]] if op.get("media") else []) + [
            self._dir(ctx) / "trace_inputs.json", tpl, ROOT / "hs_pipeline" / "trace_2d.py"]

    def outputs(self, ctx):
        d = self._dir(ctx)
        return [d / "parts.json", d / "trace_report.json"]

    def run(self, ctx):
        from ..trace_2d import trace
        spec, st = ctx["spec"], ctx["story"]()
        op = st.get("opening_real") or {}
        if not op.get("media"):
            return {"state": PAUSED, "why": ["waiting for the opening photo"], "wake_reason": "needs opening photo"}
        tpl = importlib.import_module(f"hs_pipeline.templates.{spec['mechanism']}")
        d = self._dir(ctx)
        ti = json.loads((d / "trace_inputs.json").read_text()) if (d / "trace_inputs.json").exists() else {}
        hints = ti.get("hints") or {}
        missing = [h for h in getattr(tpl, "REQUIRED_HINTS", ()) if h not in (hints.get("features") or {})]
        if missing:
            guess = run_dir(ctx["ep"]) / "trace_guess"
            r = trace(ROOT / op["media"], spec["mechanism"], guess, hints=hints)
            req = {"ep": ctx["ep"], "missing_hints": missing, "auto_guess_px": {k: r["report"]["features_px"].get(k) for k in missing},
                   "write_to": rel((d / "trace_inputs.json")),
                   "format": {"hints": {"features": {m: "[x, y] in photo CONTENT px (after crop)" for m in missing}}}}
            p = run_dir(ctx["ep"]) / "trace_request.json"
            p.write_text(json.dumps(req, indent=1))
            return {"state": PAUSED, "why": [f"trace hints needed: {missing}"], "outputs": [p],
                    "needs": {"who": "ai", "what": f"confirm {missing} on the photo", "request": rel(p)},
                    "wake_reason": "needs trace hints"}
        r = trace(ROOT / op["media"], spec["mechanism"], d, hints=hints)
        ef = r["report"]["edge_fit"]
        bad = [k for k in getattr(tpl, "EDGE_FIT_KEY", ("body",))
               if ef.get(k, {}).get("p90_w", 1) > TOL_W or ef.get(k, {}).get("within_tol", 0) < MIN_WITHIN]
        sp = ctx["story_path"]
        s2 = json.loads(sp.read_text())
        o2 = s2.setdefault("opening_real", {})
        o2.update({k: r["opening_real"][k] for k in ("crop", "anchors", "fit")})
        o2.update({"trace_report": rel((d / "trace_report.json")), "derived_from_photo": True,
                   "edge_fit_key": list(getattr(tpl, "EDGE_FIT_KEY", ("body",)))})
        s2.setdefault("asset", {})["path"] = rel((d / "parts.json"))
        new = json.dumps(s2, indent=1, ensure_ascii=False)
        if new != sp.read_text():
            sp.write_text(new)
        mirror(self.outputs(ctx), ctx["cfg"], "pipeline")
        info = {"edge_fit": ef, "silhouette_iou": r["report"]["silhouette_iou"], "notes": r["report"]["notes"]}
        shp = r["report"].get("shape_class")
        if shp and (shp["iou_icon"] < shp["iou_icon_min"] or shp["solidity"] < shp["solidity_min"]):
            bad.append("shape_class")
            ef = {**ef, "shape_class": shp}
        if bad:
            return {"state": FAILED, "why": [f"edge misfit {b}: {ef.get(b)}" for b in bad], "info": info,
                    "needs": {"who": "ai", "what": "template/hints: housing does not follow the photo"},
                    "wake_reason": "trace edge misfit " + ",".join(bad)}
        return {"state": DONE, "info": info}
