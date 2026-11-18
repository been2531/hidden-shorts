"""Style QC for the paper look, measured with the SAME functions that graded the reference
frames (work/format_research/style_metrics.py), so the numbers are comparable 1:1 with
MinutePhysics / MinuteEarth / Revers Hub and with our earlier AI-looking prototypes.

Gates (EXPRESSION_STYLES_REPORT.md §5):
    colours n90 <= 4 · glow (sat_hi) <= 0.03 · bleed (soft) <= 0.05 · background >= 0.35
The edges/detail figure is reported, not gated (a diagram is supposed to have ink on it).
"""
import io
import json
import subprocess

import numpy as np
from PIL import Image


def metrics(im, thumb=(360, 640)):
    im = im.convert("RGB")
    im.thumbnail(thumb)
    a = np.asarray(im).astype(np.float32)
    mx = a.max(2)
    mn = a.min(2)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0)
    neutral = float((sat < 0.12).mean())
    q = (a // 32).astype(np.int32)
    key = q[:, :, 0] * 64 + q[:, :, 1] * 8 + q[:, :, 2]
    vals, counts = np.unique(key, return_counts=True)
    order = np.argsort(-counts)
    cum = np.cumsum(counts[order]) / key.size
    n90 = int(np.searchsorted(cum, 0.90) + 1)
    bg = float(counts[order][0] / key.size)
    luma = (0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2])
    gx = np.abs(np.diff(luma, axis=1))[:-1, :]
    gy = np.abs(np.diff(luma, axis=0))[:, :-1]
    g = np.sqrt(gx ** 2 + gy ** 2)
    edge = float((g > 18).mean())
    soft = float(((g > 1) & (g < 6)).mean())
    top = []
    for i in order[:5]:
        idx = vals[i]
        r, gg, b = (idx // 64) * 32 + 16, ((idx // 8) % 8) * 32 + 16, (idx % 8) * 32 + 16
        top.append([f"#{r:02x}{gg:02x}{b:02x}", round(float(counts[i] / key.size), 3)])
    return dict(n90=n90, neutral=round(neutral, 3), bg=round(bg, 3),
                sat=round(float(sat.mean()), 3), sat_hi=round(float((sat > 0.55).mean()), 3),
                edge=round(edge, 4), soft=round(soft, 4), top=top)


def frame_at(mp4, t):
    p = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(mp4),
                        "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"],
                       capture_output=True)
    if not p.stdout:
        return None
    return Image.open(io.BytesIO(p.stdout)).convert("RGB")


def gate(rows):
    def worst(key, fn):
        return fn([r[key] for r in rows])
    g = {
        "colors_n90_le_4": max(r["n90"] for r in rows) <= 4,
        "glow_sat_hi_le_0.03": max(r["sat_hi"] for r in rows) <= 0.03,
        "bleed_soft_le_0.05": max(r["soft"] for r in rows) <= 0.05,
        "paper_ground_ge_0.35": min(r["bg"] for r in rows) >= 0.35,
    }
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
    hdr = f"{'t':>6}{'n90':>5}{'neutral':>9}{'bg':>7}{'sat':>7}{'satHi':>7}{'edge':>8}{'soft':>7}"
    print(hdr)
    for r in rows:
        print(f"{r['t']:>6.2f}{r['n90']:>5}{r['neutral']:>9.2f}{r['bg']:>7.2f}{r['sat']:>7.2f}"
              f"{r['sat_hi']:>7.3f}{r['edge']:>8.3f}{r['soft']:>7.3f}")
    print("GATES", "PASS" if res["pass"] else "FAIL",
          {k: v for k, v in res["checks"].items() if not v} or "")
    return res
