"""Style QC for the flat-vector (Kurzgesagt) look.

The paper-style gate (low saturation, paper ground) does not apply here: the reference channel
is the most saturated style in the research set. What must NOT appear is the "AI HUD" profile —
thin bright linework, bloom, a near-black field, gradient smear. So the metrics run through the
same functions as `work/format_research/style_metrics.py` (comparable 1:1 with the reference
frame measured there) plus two extra checks for bright-saturated glow and mean luma.

Reference row measured on the channel's live frame (downloads/ref_styles/kurzgesagt/live_frame.png):
    n90 8 · neutral 0.02 · bg 0.39 · sat 0.39 · sat_hi 0.18 · edge 0.054 · soft 0.076
"""
import io
import json
import subprocess

import numpy as np
from PIL import Image

from .style_qc import frame_at, metrics as base_metrics  # noqa: E402  (same functions, same 360x640)


def metrics(im):
    m = dict(base_metrics(im))
    a = np.asarray(im.convert("RGB").resize((360, 640), Image.LANCZOS)).astype(np.float32)
    mx, mn = a.max(2), a.min(2)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0)
    luma = 0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2]
    m["luma"] = round(float(luma.mean()), 1)
    m["neon"] = round(float(((luma > 205) & (sat > 0.55)).mean()), 4)   # bright + saturated = glow
    m["dark"] = round(float((luma < 40).mean()), 3)
    return m


GATES = {
    "colors_n90_le_14": lambda r: max(x["n90"] for x in r) <= 14,
    "detail_edge_le_0.10": lambda r: max(x["edge"] for x in r) <= 0.10,
    "bleed_soft_le_0.13": lambda r: max(x["soft"] for x in r) <= 0.13,
    "saturation_0.15_0.52": lambda r: 0.15 <= min(x["sat"] for x in r) and max(x["sat"] for x in r) <= 0.52,
    "ground_share_0.10_0.80": lambda r: 0.10 <= min(x["bg"] for x in r) and max(x["bg"] for x in r) <= 0.80,
    "no_neon_glow_le_0.02": lambda r: max(x["neon"] for x in r) <= 0.02,
    "no_black_void_le_0.35": lambda r: max(x["dark"] for x in r) <= 0.35,
    "luma_45_220": lambda r: 45 <= min(x["luma"] for x in r) and max(x["luma"] for x in r) <= 220,
}


def gate(rows):
    g = {k: bool(fn(rows)) for k, fn in GATES.items()}
    g["colors_n90_le_14"] = g["colors_n90_le_14"]  # keep key order readable
    return {"pass": all(g.values()), "checks": g}


def report(mp4, times, out_json=None):
    rows = []
    for t in times:
        im = frame_at(mp4, t)
        if im is None:
            continue
        m = metrics(im)
        m["t"] = round(float(t), 2)
        rows.append(m)
    res = {"frames": rows, **gate(rows)}
    if out_json:
        with open(out_json, "w") as f:
            json.dump(res, f, indent=1)
    hdr = f"{'t':>6}{'n90':>5}{'sat':>7}{'satHi':>7}{'bg':>7}{'edge':>8}{'soft':>7}{'neon':>7}{'luma':>7}"
    print(hdr)
    for r in rows:
        print(f"{r['t']:>6.2f}{r['n90']:>5}{r['sat']:>7.2f}{r['sat_hi']:>7.3f}{r['bg']:>7.2f}"
              f"{r['edge']:>8.3f}{r['soft']:>7.3f}{r['neon']:>7.3f}{r['luma']:>7.1f}")
    print("GATES", "PASS" if res["pass"] else "FAIL",
          {k: v for k, v in res["checks"].items() if not v} or "")
    return res
