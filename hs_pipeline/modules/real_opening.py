"""2. real_opening: the episode's first shot is a REAL photo.

done    story.opening_real.media exists with a license (restored from the
        backups store if a box restart wiped the gitignored file).
paused  no photo yet: writes runs/<ep>/opening_request.json with the exact
        generation prompt + pose spec (from the mechanism template) and up to
        N CC0 candidates (Openverse, anonymous, no key), then ONE wake
        'needs opening photo'.  Other episodes are never blocked.
A CC0 photo is accepted when the episode spec names it (opening_cc0: {url,
license in CC0/PDM, author}); it is downloaded with curl, recorded in
assets/real/LICENSES.csv and mirrored to the backups store."""
from __future__ import annotations

import csv
import importlib
import json
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path

from ..common import DONE, FAILED, PAUSED, ROOT, Module, rel, mirror, restore, run_dir

LIC_CSV = ROOT / "assets" / "real" / "LICENSES.csv"
CC0_OK = {"cc0", "pdm", "publicdomain", "public domain"}


def cc0_candidates(query: str, n: int = 5, timeout: int = 15) -> list[dict]:
    """Openverse anonymous search (no key), CC0 / public-domain only."""
    url = "https://api.openverse.org/v1/images/?" + urllib.parse.urlencode(
        {"q": query, "license": "cc0,pdm", "page_size": n, "mature": "false"})
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "hidden-systems-pipeline/1"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read())
    except Exception as e:  # network is optional: the request still goes out
        return [{"error": f"openverse: {e}"}]
    return [{"url": it.get("url"), "page": it.get("foreign_landing_url"), "license": it.get("license"),
             "author": it.get("creator"), "title": it.get("title"), "w": it.get("width"), "h": it.get("height")}
            for it in data.get("results", [])]


def record_license(fname: str, source: str, author: str, lic: str, used_in: str, status: str):
    rows = list(csv.reader(LIC_CSV.open())) if LIC_CSV.exists() else [["file", "source_url", "author", "license", "used_in", "status"]]
    rows = [r for r in rows if r and r[0] != fname]
    rows.append([fname, source, author, lic, used_in, status])
    with LIC_CSV.open("w", newline="") as f:
        csv.writer(f).writerows(rows)


class RealOpening(Module):
    name = "real_opening"
    version = 1

    def inputs(self, ctx):
        st = ctx["story"]()
        m = (st.get("opening_real") or {}).get("media")
        return [ctx["spec_path"], ctx["story_path"]] + ([ROOT / m] if m else [])

    def outputs(self, ctx):
        m = (ctx["story"]().get("opening_real") or {}).get("media")
        return [ROOT / m] if m else []

    def run(self, ctx):
        cfg, spec, st = ctx["cfg"], ctx["spec"], ctx["story"]()
        op = st.get("opening_real") or {}
        if op.get("media"):
            p = ROOT / op["media"]
            if not restore(p, cfg, "real"):
                return {"state": FAILED, "why": [f"opening photo missing and no backup: {op['media']}"],
                        "needs": {"who": "human", "what": "re-supply the opening photo"}, "wake_reason": "opening photo lost"}
            if not (op.get("license") and op.get("url")):
                return {"state": FAILED, "why": ["opening photo has no license/url"], "wake_reason": "opening license"}
            mirror([p], cfg, "real") and None
            return {"state": DONE, "outputs": [p], "info": {"license": op.get("license")}}
        cc = spec.get("opening_cc0")
        if cc:
            if str(cc.get("license", "")).lower() not in CC0_OK:
                return {"state": FAILED, "why": [f"opening_cc0 license {cc.get('license')!r} is not CC0/PDM"],
                        "wake_reason": "cc0 license"}
            fname = f"{ctx['ep']}_opening_cc0" + (Path(urllib.parse.urlparse(cc["url"]).path).suffix or ".jpg")
            dst = ROOT / "assets" / "real" / fname
            if not dst.exists():
                r = subprocess.run(["curl", "-fsSL", "--max-time", "60", "-o", str(dst), cc["url"]], capture_output=True)
                if r.returncode != 0:
                    return {"state": "retry", "why": [f"cc0 download failed ({r.returncode})"]}
            record_license(fname, cc["url"], cc.get("author", "unknown"), cc["license"], ctx["ep"], "opening_real (cc0)")
            mirror([dst], cfg, "real")
            sp = ctx["story_path"]
            s2 = json.loads(sp.read_text())
            s2.setdefault("opening_real", {}).update({"media": rel(dst), "license": cc["license"],
                                                      "url": cc.get("page") or cc["url"]})
            sp.write_text(json.dumps(s2, indent=1, ensure_ascii=False))
            return {"state": DONE, "outputs": [dst]}
        tpl = importlib.import_module(f"hs_pipeline.templates.{spec['mechanism']}")
        req = {"ep": ctx["ep"], "topic": spec.get("topic"), "prompt": tpl.OPENING_PROMPT, "pose": tpl.POSE_SPEC,
               "save_as": f"assets/real/{ctx['ep']}_opening_real_gen.jpg",
               "then": "set story.opening_real {media, license, url} (or episode opening_cc0) and re-run",
               "license_options": ["own generated asset (owner-commissioned)", "CC0 / public domain (opening_cc0)"]}
        if (cfg.get("opening") or {}).get("cc0_search"):
            req["cc0_candidates"] = cc0_candidates(spec.get("opening_query") or spec.get("topic", ""),
                                                   int(cfg["opening"].get("cc0_max", 5)))
        p = run_dir(ctx["ep"]) / "opening_request.json"
        p.write_text(json.dumps(req, indent=1, ensure_ascii=False))
        return {"state": PAUSED, "why": ["no opening photo"], "outputs": [p],
                "needs": {"who": "human/ai", "what": "opening photo (generate from prompt or pick a CC0 candidate)",
                          "request": rel(p)},
                "wake_reason": "needs opening photo",
                "brief": f"{ctx['ep']}: needs opening photo - see {rel(p)}"}
