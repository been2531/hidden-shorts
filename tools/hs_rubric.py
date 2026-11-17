#!/usr/bin/env python3
"""Upload-readiness rubric for a 2D episode (the 7-item checklist the owner
reviews with), scored from the render's own gates plus an independent decode.

    python3 tools/hs_rubric.py hs_103_exam_ai_cheat [out/render_log_*.json]

Items (owner rubric): 0.5 s hook event / zero dead air / sound density /
zero fill pops / KEY glow / cuts + lens / loop + payoff.  Each item is PASS,
PARTIAL or FAIL from measured numbers, never from a claim; the score is
10 * (pass + 0.6 * partial) / 7.
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.verify_render import decode, lufs  # noqa: E402


def _log(ep):
    cands = sorted(glob.glob(str(ROOT / f"out/render_log_{ep}_*.json")), key=lambda p: Path(p).stat().st_mtime)
    if not cands:
        cands = sorted(glob.glob(str(ROOT / f"out/**/render_log_{ep}_*.json")), key=lambda p: Path(p).stat().st_mtime)
    d = json.loads(Path(cands[-1]).read_text())
    if not d.get("mp4"):
        raise SystemExit(f"latest log for {ep} has no mp4: {cands[-1]}")
    return d


def item(name, state, detail):
    return {"name": name, "state": state, "detail": detail}


def main():
    ep = sys.argv[1]
    log = _log(ep)
    mp4 = Path(log["mp4"])
    F = (log.get("formula_qc") or {}).get("rows") or {}
    fq_why = (log.get("formula_qc") or {}).get("why") or []
    aq = log.get("audio_richness") or {}
    fqc = log.get("frame_qc") or {}
    glow = log.get("glow_qc") or {}
    m = log.get("metrics") or {}
    first, last, n, meta, low, ref = decode(mp4)
    LU, TP = lufs(mp4)
    seam = float(abs(first.astype(float) - last.astype(float)).mean())
    band = float(low.mean())
    items = []
    # 1. hook: visible + audible event by 0.5 s
    he = float(F.get("hook_event_s", 99))
    pv = float(F.get("principle_visible_s", 99))
    sfx0 = min([e["t"] for b in json.loads((ROOT / f"stories/{ep}.json").read_text())["beats"]
                for e in (b.get("sfx") or [])] or [99])
    items.append(item("0.5 s hook event", "pass" if he <= 0.5 and pv <= 1.2 and sfx0 <= 0.5 else
                      ("partial" if he <= 0.8 else "fail"),
                      f"principle event {he:.2f} s, part visible {pv:.2f} s, first SFX {sfx0:.2f} s"))
    # 2. dead air
    gap = float(F.get("rehook_max_gap_s", 99))
    silent = float(F.get("silent_max_s", 99))
    tail = float(F.get("static_tail_s", 99))
    items.append(item("no dead air", "pass" if gap <= 2.5 and silent <= 1.0 and tail <= 1.5 else
                      ("partial" if gap <= 3.0 else "fail"),
                      f"salient gap {gap:.2f} s, silent {silent:.2f} s, static tail {tail:.2f} s"))
    # 3. sound density
    thirds = aq.get("thirds_dev_lu") or [9, 9, 9]
    ok_audio = (not [w for w in fq_why if "audio" in w] and
                all(abs(t) <= 1.5 for t in thirds) and aq.get("event_contrast_db", 0) >= 9.0)
    items.append(item("sound density", "pass" if ok_audio else "fail",
                      f"thirds {thirds} LU, bands min {aq.get('bands_min')}, events {aq.get('event_contrast_db')} dB, "
                      f"onsets/s {aq.get('onset_rate')}"))
    # 4. fill pops / jolts
    jolts = int(m.get("story_jolts") or 0)
    fj = len((fqc.get("jolts") or []))
    fc = (glow.get("frame_change") or {})
    items.append(item("zero fill pops", "pass" if jolts == 0 and fj == 0 and not fqc.get("why") else "fail",
                      f"plan jolts {jolts}, encoded jolts {fj}, max frame change "
                      f"{fc.get('max_frame_change')} at {fc.get('at_s')} s"))
    # 5. KEY glow
    gok = bool(glow.get("ok"))
    con = [r.get("contrast") for r in (glow.get("rows") or []) if isinstance(r, dict)]
    items.append(item("KEY part glow", "pass" if gok and con and min(con) >= 0.2 else ("partial" if gok else "fail"),
                      f"glow contrasts {con}"))
    # 6. cuts + lens
    shots = F.get("shots") or {}
    lens_ok = not [w for w in fq_why if "lens" in w]
    cam_ok = not [w for w in fq_why if "camera" in w or "shot" in w]
    items.append(item("cuts + lens", "pass" if lens_ok and cam_ok else "fail",
                      f"shots {json.dumps(shots)[:140]}, lens gate {'ok' if lens_ok else 'failed'}"))
    # 7. loop + payoff
    seam_lim = 6.0
    items.append(item("loop + payoff", "pass" if seam <= seam_lim and m.get("story_loop_seam", 9) <= 6.0 else "fail",
                      f"decoded loop seam {seam:.2f}/255, render seam {m.get('story_loop_seam')}, "
                      f"payoff at {F.get('payoff_t')} s"))
    score = round(10.0 * (sum(1 for i in items if i["state"] == "pass")
                          + 0.6 * sum(1 for i in items if i["state"] == "partial")) / len(items), 1)
    print(json.dumps({"episode": ep, "mp4": str(mp4), "size": f"{meta['width']}x{meta['height']}",
                      "frames": n, "fps": meta["fps"], "duration_s": meta["duration"],
                      "lufs": LU, "true_peak": TP, "loop_seam": round(seam, 2),
                      "bottom_band_mean": round(band, 1), "score": score,
                      "items": items}, indent=1))
    print(f"\nSCORE {score}/10  ({ep})")


if __name__ == "__main__":
    main()
