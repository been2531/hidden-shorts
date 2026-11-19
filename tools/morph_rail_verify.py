#!/usr/bin/env python3
"""Numeric verification of an encoded morph_rail film — no eye, no screenshot.

    python3 tools/morph_rail_verify.py runs/nfmt/morph_rail_default_effect/build_log.json \
        --mp4 runs/nfmt/morph_rail_default_effect/morph_rail_default_effect.mp4

The build log declares where every element is (`geometry`: badge centre and radius, the name
row's text box, the number box, each bar column's top). This tool decodes the delivered mp4 and
measures those exact places, then reports what it found:

  badge      a disc of the right size and place, round (paper in the window's corners), and its
             coloured pixels all on the one red hue
  name row   ink inside the declared text box, glyph height ~= 0.72 * font size, full width
  bars       the live column's fill top and the reference column's top, against their declared
             heights; the live column's interior is a pictogram texture, not a flat block
  frame      ink coverage in range; n90 / sat_hi / bg on a dense grid; no still stretch

Exit code 0 only if every check passes.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import av
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from nfmt import style_qc                                    # noqa: E402

BG = np.array([251, 251, 248], dtype=np.int16)
RED = (230, 57, 70)


# ---------------------------------------------------------------- decoding
def decode(path, times):
    want = {}
    for t in times:
        want.setdefault(int(round(float(t) * 30)), float(t))
    out = {}
    with av.open(str(path)) as c:
        for i, f in enumerate(c.decode(video=0)):
            if i in want:
                out[i] = np.asarray(f.to_image().convert("RGB")).astype(np.int16)
            if len(out) == len(want):
                break
    return out


def nonpaper(a, thr=24):
    return np.abs(a - BG).max(2) > thr


def hue_sat(px):
    f = np.asarray(px).astype(np.float32)
    flat = f.ndim == 2
    if flat:
        f = f[None, :, :]
    mx, mn = f.max(2), f.min(2)
    d = mx - mn
    sat = np.where(mx > 0, d / np.maximum(mx, 1), 0)
    h = np.zeros_like(mx)
    r, g, b = f[:, :, 0], f[:, :, 1], f[:, :, 2]
    m = d > 1e-6
    ir = m & (mx == r)
    ig = m & (mx == g) & ~ir
    ib = m & (mx == b) & ~ir & ~ig
    h[ir] = (60 * ((g[ir] - b[ir]) / d[ir])) % 360
    h[ig] = 60 * ((b[ig] - r[ig]) / d[ig]) + 120
    h[ib] = 60 * ((r[ib] - g[ib]) / d[ib]) + 240
    return (h[0], sat[0]) if flat else (h, sat)


def red_hue_share(px):
    """Share of the visibly coloured pixels whose hue is the brand red's (355.5 deg)."""
    arr = np.asarray(px).reshape(-1, 3)
    h, s = hue_sat(arr)
    col = (s > 0.30) & (arr.max(1) > 70)
    if col.sum() == 0:
        return 1.0
    d = np.abs(((h[col] - 355.5 + 180) % 360) - 180)
    return float((d <= 14).mean())


# ---------------------------------------------------------------- per-element checks
def check_badge(fr, g):
    b = g["badge"]
    cx, cy, r = b["c"][0], b["c"][1], b["r"]
    pad = 6
    x0, x1 = int(cx - r - pad), int(cx + r + pad)
    y0, y1 = int(cy - r - pad), int(cy + r + pad)
    win = fr[max(0, y0):y1, max(0, x0):x1]
    m = nonpaper(win)
    yy, xx = np.mgrid[0:win.shape[0], 0:win.shape[1]]
    d = np.hypot(xx - (cx - max(0, x0)), yy - (cy - max(0, y0)))
    inside = (d <= r * 0.90)
    cover = float(m[inside].mean())
    ys, xs = np.where(m)
    if len(xs) == 0:
        return {"ok": False, "why": "nothing drawn in the badge window"}
    bw, bh = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
    # paper in the corners of the drawing's own box: a disc, not a square
    corner = 0.0
    k = 5
    for (cx0, cy0) in ((xs.min(), ys.min()), (xs.max() - k + 1, ys.min()),
                       (xs.min(), ys.max() - k + 1), (xs.max() - k + 1, ys.max() - k + 1)):
        corner = max(corner, float(m[cy0:cy0 + k, cx0:cx0 + k].mean()))
    hue = red_hue_share(win[m])
    ok = (cover >= 0.25 and abs(bw - bh) <= max(4, 0.10 * bw)
          and 1.55 * r <= max(bw, bh) <= 2.25 * r + 2 and corner <= 0.45 and hue >= 0.96)
    return {"ok": bool(ok), "cover": round(cover, 3), "w": int(bw), "h": int(bh),
            "sum_ok": f"{1.55*r:.0f}-{2.25*r+2:.0f}", "corner_paper": round(corner, 2),
            "red_hue_share": round(hue, 3), "code": b["code"]}


def check_label(fr, spec):
    x0, y0, x1, y1 = [int(v) for v in spec["text_box"]]
    x0, x1 = max(0, x0), min(fr.shape[1], x1)
    y0, y1 = max(0, y0), min(fr.shape[0], y1)
    sub = fr[y0:y1, x0:x1]
    m = nonpaper(sub)
    cov = float(m.mean())
    rows = np.where(m.any(1))[0]
    cols = np.where(m.any(0))[0]
    h = 0 if not len(rows) else int(rows[-1] - rows[0] + 1)
    w = 0 if not len(cols) else int(cols[-1] - cols[0] + 1)
    size = spec["size_px"]
    ok = (cov >= 0.10 and 0.58 * size <= h <= 1.05 * size
          and w >= 0.80 * (x1 - x0))
    return {"ok": bool(ok), "text": spec["text"], "cov": round(cov, 3), "glyph_h": h,
            "size_px": round(size, 1), "w": w, "box_w": x1 - x0}


def check_number(fr, g):
    x0, y0, x1, y1 = [int(v) for v in g["number"]]
    sub = fr[max(0, y0):y1, max(0, x0):x1]
    m = nonpaper(sub)
    cov = float(m.mean())
    rows = np.where(m.any(1))[0]
    h = 0 if not len(rows) else int(rows[-1] - rows[0] + 1)
    size = g.get("number_size") or 190
    ok = cov >= 0.12 and 0.50 * size <= h <= 1.00 * size
    return {"ok": bool(ok), "cov": round(cov, 3), "glyph_h": h, "size_px": round(size, 1)}


def check_crowd(fr, g):
    x0, y0, x1, y1 = [int(v) for v in g["crowd"]]
    sub = fr[max(0, y0):y1, max(0, x0):x1]
    cov = float(nonpaper(sub).mean())
    return {"ok": bool(0.08 <= cov <= 0.85), "cov": round(cov, 3)}


def _top_row(fr, x0, x1, y0, y1, dark=150, frac=0.55):
    """Topmost row (within y0..y1) whose pixels across the column are darker than `dark` for
    most of the width — the top edge of a bar's border, not the bar's empty track."""
    sub = fr[y0:y1, x0:x1].max(2) < dark
    share = sub.mean(1)
    hit = np.where(share >= frac)[0]
    return None if not len(hit) else y0 + int(hit[0])


def check_bars(fr, g):
    L = g["live"]
    x0, y0, x1, y1 = [int(v) for v in L["box"]]
    top = _top_row(fr, x0 + 2, x1 - 2, max(0, y0 - 14), y1)
    out = {"ok": True, "live_top": top, "expect": L["top_px"], "val": L["val"]}
    if top is None or abs(top - (L["top_px"] - 2)) > 7:
        out["ok"] = False
        out["why"] = "live column's top edge is not where the geometry says"
    # interior: a texture of bodies, not a flat block and not empty
    e = int(math.ceil(L.get("edge_px", 3))) + 1
    inner = fr[top + e:y1 - e, x0 + e:x1 - e] if top is not None else fr[y0:y0, x0:x0]
    if inner.size and (y1 - top) > 60:
        ink = float((inner.max(2) < 150).mean())
        out["ink_in_bar"] = round(ink, 3)
        if not (0.14 <= ink <= 0.80):
            out["ok"] = False
            out["why"] = "the column's interior is not a pictogram texture"
    R = g.get("ref")
    if R:
        rx0, ry0, rx1, ry1 = [int(v) for v in R["box"]]
        rtop = _top_row(fr, rx0 + 2, rx1 - 2, max(0, ry0 - 14), ry1, dark=218)
        out["ref_top"] = rtop
        out["ref_expect"] = R["top_px"]
        out["ref_val"] = R["val"]
        if rtop is None or abs(rtop - (R["top_px"] - 2)) > 7:
            out["ok"] = False
            out["why"] = "reference column's top edge is not where the geometry says"
        else:
            out["heights_px"] = [y1 - top, ry1 - rtop]
    return out


def frame_style(fr):
    m = style_qc.metrics(Image.fromarray(fr.astype(np.uint8)))
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("log")
    ap.add_argument("--mp4", default=None)
    ap.add_argument("--grid", type=float, default=0.5, help="seconds between style frames")
    ap.add_argument("--json-out", default=None)
    a = ap.parse_args()
    log = json.loads(Path(a.log).read_text())
    mp4 = a.mp4 or log["mp4"]
    geo = log["geometry"]
    dur = float(log["duration_s"])

    times = sorted({round(g["t"], 2) for g in geo})
    grid = [round(0.05 + a.grid * i, 2) for i in range(int(dur / a.grid) + 1) if 0.05 + a.grid * i < dur - 0.05]
    all_t = sorted(set(times) | set(grid))
    frames = decode(mp4, all_t)
    print(f"decoded {len(frames)}/{len(all_t)} frames from {mp4} ({dur:.2f} s)")

    res = {"stations": [], "style": [], "pass": True}

    for g in geo:
        idx = int(round(round(g["t"], 2) * 30))
        fr = frames.get(idx)
        if fr is None:
            res["stations"].append({"i": g["i"], "t": g["t"], "ok": False, "why": "no frame"})
            res["pass"] = False
            continue
        row = {"i": g["i"], "mode": g["mode"], "t": g["t"], "ink": None}
        row["ink"] = round(float(nonpaper(fr, 26).mean()), 4)
        if g.get("badge"):
            row["badge"] = check_badge(fr, g)
        if g.get("ref_badge"):
            row["ref_badge"] = check_badge(fr, {"badge": g["ref_badge"]})
        if g.get("label"):
            row["label"] = check_label(fr, g["label"])
        if g.get("ref_label"):
            row["ref_label"] = check_label(fr, g["ref_label"])
        if g.get("number"):
            row["number"] = check_number(fr, g)
        if g.get("crowd"):
            row["crowd"] = check_crowd(fr, g)
        if g.get("live"):
            row["bars"] = check_bars(fr, g)
        oks = [v["ok"] for k, v in row.items() if isinstance(v, dict) and "ok" in v]
        row["ok"] = bool(all(oks)) and (0.02 <= row["ink"] <= 0.35)
        res["pass"] = res["pass"] and row["ok"]
        res["stations"].append(row)

    # dense frame metrics
    worst = {"n90": 0, "sat_hi": 0.0, "bg": 1.0}
    for t in grid:
        fr = frames.get(int(round(t * 30)))
        if fr is None:
            continue
        m = frame_style(fr)
        res["style"].append({"t": t, **{k: m[k] for k in ("n90", "sat_hi", "bg", "neutral")}})
        worst["n90"] = max(worst["n90"], m["n90"])
        worst["sat_hi"] = max(worst["sat_hi"], m["sat_hi"])
        worst["bg"] = min(worst["bg"], m["bg"])
    res["style_worst"] = worst
    res["style_ok"] = worst["n90"] <= 2 and worst["sat_hi"] <= 0.03 and worst["bg"] >= 0.35
    res["pass"] = res["pass"] and res["style_ok"]

    # a still stretch, measured on the encoded file itself
    diffs, still, longest = [], 0.0, 0.0
    prev = None
    for t in grid:
        fr = frames.get(int(round(t * 30)))
        if fr is None:
            continue
        cur = fr[::8, ::8]
        if prev is not None:
            d = float(np.abs(cur - prev).mean())
            diffs.append((t, round(d, 3)))
            if d < 0.08:
                still += a.grid
                longest = max(longest, still)
            else:
                still = 0.0
        prev = cur
    res["longest_still_s"] = round(longest, 2)
    res["min_diff"] = min((d for _, d in diffs), default=0)
    res["pass"] = res["pass"] and longest <= 2.2

    print(f"\n{'st':>3}{'mode':>7}{'t':>7}{'ink':>7}  checks")
    for r in res["stations"]:
        bits = []
        if "badge" in r:
            b = r["badge"]
            bits.append(f"badge {b.get('code')} cover={b.get('cover')} {b.get('w')}x{b.get('h')}"
                        f" corner={b.get('corner_paper')} hue={b.get('red_hue_share')}"
                        f" {'OK' if b['ok'] else 'FAIL ' + str(b.get('why'))}")
        if "label" in r:
            l = r["label"]
            bits.append(f"label '{l.get('text')}' cov={l.get('cov')} h={l.get('glyph_h')}/{l.get('size_px')}"
                        f" w={l.get('w')}/{l.get('box_w')} {'OK' if l['ok'] else 'FAIL'}")
        if "ref_label" in r:
            l = r["ref_label"]
            bits.append(f"ref '{l.get('text')}' cov={l.get('cov')} h={l.get('glyph_h')}/{l.get('size_px')}"
                        f" {'OK' if l['ok'] else 'FAIL'}")
        if "ref_badge" in r:
            b = r["ref_badge"]
            bits.append(f"refbadge {b.get('code')} cover={b.get('cover')} {b.get('w')}x{b.get('h')}"
                        f" {'OK' if b['ok'] else 'FAIL'}")
        if "number" in r:
            n = r["number"]
            bits.append(f"num cov={n.get('cov')} h={n.get('glyph_h')}/{n.get('size_px')}"
                        f" {'OK' if n['ok'] else 'FAIL'}")
        if "crowd" in r:
            c = r["crowd"]
            bits.append(f"crowd cov={c.get('cov')} {'OK' if c['ok'] else 'FAIL'}")
        if "bars" in r:
            b = r["bars"]
            bits.append(f"live({b.get('val')}%) top={b.get('live_top')}~{b.get('expect')}"
                        + (f" ink={b.get('ink_in_bar')}" if "ink_in_bar" in b else "")
                        + (f" | ref({b.get('ref_val')}%) top={b.get('ref_top')}~{b.get('ref_expect')}"
                           f" h={b.get('heights_px')}" if "ref_top" in b else "")
                        + f" {'OK' if b['ok'] else 'FAIL ' + str(b.get('why'))}")
        print(f"{r['i']:>3}{r['mode']:>7}{r['t']:>7.2f}{r['ink']:>7.3f}  " + " | ".join(bits))
    print(f"\nstyle worst over {len(res['style'])} frames: {worst} -> {'OK' if res['style_ok'] else 'FAIL'}")
    print(f"longest still {res['longest_still_s']} s · smallest frame diff {res['min_diff']}")
    print("\nVERIFY", "PASS" if res["pass"] else "FAIL")
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(res, indent=1))
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
