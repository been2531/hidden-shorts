"""Style gate for SPOT INK (style 2).

The format is a cream paper page, heavy ink and exactly one red accent, so the numbers that
matter are: the page still owns most of the frame, nothing glows, the flat-colour count stays
tiny, and red never spreads past an accent. Reference frames measured in
`work/format_research/EXPRESSION_STYLES_REPORT.md` sit at sat_hi 0.00-0.03, background
occupancy >= 0.35 and <= 4 flat colours; anything brighter is the old neon look leaking back in.
"""
import numpy as np

from ..style_qc import frame_at


def metrics(im):
    from . import ink
    a = np.asarray(im.convert("RGB"), np.float32)
    flat = a.reshape(-1, 3)
    q = (flat // 16).astype(np.int32)
    codes = q[:, 0] * 256 + q[:, 1] * 16 + q[:, 2]
    vals, cnt = np.unique(codes, return_counts=True)
    order = np.argsort(-cnt)
    cum = np.cumsum(cnt[order]) / len(codes)
    n90 = int(np.searchsorted(cum, 0.90) + 1)
    mx = flat.max(1)
    mn = flat.min(1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0)
    paper = np.abs(flat - np.array(ink.PAPER, np.float32)).max(1) < 6
    red = (flat[:, 0] > 120) & (flat[:, 1] < 100) & (flat[:, 2] < 100)
    inkish = (flat.max(1) < 90)
    return {"colors_n90": n90, "bg_frac": round(float(paper.mean()), 3),
            "sat_mean": round(float(sat.mean()), 3), "sat_hi": round(float((sat > 0.55).mean()), 4),
            "red_frac": round(float(red.mean()), 4), "ink_frac": round(float(inkish.mean()), 4)}


def gate(rows):
    checks = {
        "bg_frac>=0.35": all(r["bg_frac"] >= 0.35 for r in rows),
        "glow(sat_hi)<=0.03": all(r["sat_hi"] <= 0.03 for r in rows),
        "colors_n90<=4": all(r["colors_n90"] <= 4 for r in rows),
        "red_frac<=0.04": all(r["red_frac"] <= 0.04 for r in rows),
        "ink_frac<=0.20": all(r["ink_frac"] <= 0.20 for r in rows),
    }
    return {"pass": all(checks.values()), "checks": checks}


def report(mp4, times):
    rows = []
    for t in times:
        im = frame_at(mp4, t)
        if im is None:
            continue
        m = metrics(im)
        m["t"] = round(float(t), 2)
        rows.append(m)
    res = {"frames": rows, **gate(rows)}
    hdr = f"{'t':>6}{'bg':>7}{'satHi':>7}{'n90':>5}{'red':>7}{'ink':>7}"
    print(hdr)
    for r in rows:
        print(f"{r['t']:>6.2f}{r['bg_frac']:>7.2f}{r['sat_hi']:>7.3f}{r['colors_n90']:>5}"
              f"{r['red_frac']:>7.3f}{r['ink_frac']:>7.3f}")
    print("GATES", "PASS" if res["pass"] else "FAIL",
          {k: v for k, v in res["checks"].items() if not v} or "")
    return res
