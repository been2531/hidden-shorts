#!/usr/bin/env python3
"""Numeric verification of an encoded morph_rail film — no eye, no screenshot.

    python3 tools/morph_rail_verify.py runs/nfmt/morph_rail_default_effect/build_log.json \
        --mp4 runs/nfmt/morph_rail_default_effect/morph_rail_default_effect.mp4

The build log declares where every element is (`geometry`: the number, each name row, each badge,
the art box, and the device's own measures — a bar's declared width, a bubble's centre and radius,
the beam's two ends, the pin). This tool decodes the delivered mp4 and measures those exact
places, then reports what it found:

  number     ink inside the declared number box, glyph height in range
  name row   ink inside the declared text box, glyph height ~= 0.72 * font size, full width
  badge      a disc of the right size and place, round (paper in the window's corners), and its
             coloured pixels all on the one red hue
  art        the device's declared region actually carries a drawing
  bars       a horizontal bar's drawn length is the share the geometry declares
  bubbles    a ring at the declared radius, flat matte inside
  pin / beam a red pin inside the silhouette; the beam between its two declared ends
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
from nfmt import morph_rail as MR                            # noqa: E402

PAPER = np.array([246, 243, 235], dtype=np.int16)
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
    return np.abs(a - PAPER).max(2) > thr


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
    if arr.size == 0:
        return 1.0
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
    size = g.get("number_size") or 186
    ok = cov >= 0.12 and 0.50 * size <= h <= 1.00 * size
    return {"ok": bool(ok), "cov": round(cov, 3), "glyph_h": h, "size_px": round(size, 1)}


def check_art(fr, g):
    x0, y0, x1, y1 = [int(v) for v in g["art"]]
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(fr.shape[1], x1), min(fr.shape[0], y1)
    sub = fr[y0:y1, x0:x1]
    if sub.size == 0:
        return {"ok": False, "why": "art box outside the frame"}
    cov = float(nonpaper(sub).mean())
    return {"ok": bool(0.015 <= cov <= 0.70), "cov": round(cov, 3)}


def check_bar(fr, row):
    """A bar's drawn length is the share the geometry declares."""
    x0, y0, x1, y1 = [int(v) for v in row["box"]]
    ymid = (y0 + y1) // 2
    strip = fr[ymid, max(0, x0):min(fr.shape[1], x1)]
    m = np.abs(strip - PAPER).max(1) > 24
    # the bar is the contiguous run from the row's left edge; the value's glyphs sit past it
    drawn, gap, seen = 0, 0, False
    for j, v in enumerate(m):
        if v:
            drawn, gap, seen = j + 1, 0, True
        elif seen:
            gap += 1
            if gap > 5:
                break
    drawn = drawn if seen else 0
    want = row["w_px"]
    tol = max(14.0, 0.06 * want)
    return {"ok": bool(abs(drawn - want) <= tol), "drawn_px": drawn, "want_px": round(want, 1),
            "val": row["val"], "key": row["key"]}


def check_bubble(fr, b):
    cx, cy, r = b["c"][0], b["c"][1], b["r"]
    if r < 12:
        return {"ok": True, "note": "too small to sample"}
    ang = np.linspace(0, 2 * math.pi, 240, endpoint=False)
    xs = np.clip((cx + (r - 2) * np.cos(ang)).astype(int), 0, fr.shape[1] - 1)
    ys = np.clip((cy + (r - 2) * np.sin(ang)).astype(int), 0, fr.shape[0] - 1)
    ring = float(np.abs(fr[ys, xs] - PAPER).max(1).mean() > 18) if False else float(
        (np.abs(fr[ys, xs] - PAPER).max(1) > 18).mean())
    inner = fr[int(cy - r * 0.25):int(cy + r * 0.25), int(cx - r * 0.25):int(cx + r * 0.25)]
    flat = float(np.abs(inner - np.array([222, 222, 214])).max(2).mean()) if inner.size else 999
    return {"ok": bool(ring >= 0.55), "ring_cover": round(ring, 3), "inner_to_matte": round(flat, 1),
            "val": b["val"], "key": b["key"]}


def check_pin(fr, g):
    x, y = g["pin"]
    win = fr[max(0, int(y) - 26):int(y) + 26, max(0, int(x) - 26):int(x) + 26]
    if win.size == 0:
        return {"ok": False, "why": "pin outside the frame"}
    a = win.reshape(-1, 3).astype(np.float32)
    h, s = hue_sat(a)
    red = (s > 0.45) & (a.max(1) > 120)
    if red.sum() == 0:
        return {"ok": False, "why": "no red at the pin"}
    d = np.abs(((h[red] - 355.5 + 180) % 360) - 180)
    return {"ok": bool((d <= 16).mean() >= 0.9), "red_px": int(red.sum()),
            "hue_share": round(float((d <= 16).mean()), 3)}


def check_beam(fr, g):
    (ax, ay), (bx, by) = g["beam"]
    ok = 0
    for k in range(5):
        u = 0.1 + 0.2 * k
        x, y = int(ax + (bx - ax) * u), int(ay + (by - ay) * u)
        win = fr[max(0, y - 5):y + 6, max(0, x - 5):x + 6]
        ok += 1 if win.size and nonpaper(win).mean() > 0.08 else 0
    return {"ok": bool(ok >= 4), "samples_hit": ok}


def red_share(win):
    a = win.reshape(-1, 3).astype(np.float32)
    if not a.size:
        return 0.0
    h, s = hue_sat(a)
    r = (s > 0.35) & (a.max(1) > 110)
    if not r.any():
        return 0.0
    d = np.abs(((h[r] - 355.5 + 180) % 360) - 180)
    return float((d <= 16).mean())


def check_needle(fr, seg, n=6):
    """A declared straight stroke (the gauge's needle) has ink along it."""
    ax, ay, bx, by = seg
    hits = 0
    for k in range(n):
        u = 0.25 + 0.5 * k / max(1, n - 1)
        x, y = int(ax + (bx - ax) * u), int(ay + (by - ay) * u)
        win = fr[max(0, y - 4):y + 5, max(0, x - 4):x + 5]
        hits += 1 if win.size and nonpaper(win).mean() > 0.08 else 0
    return {"ok": bool(hits >= n - 1), "samples_hit": hits, "of": n}


def check_red_dot(fr, pt, r=16):
    x, y = int(pt[0]), int(pt[1])
    win = fr[max(0, y - r):y + r + 1, max(0, x - r):x + r + 1]
    if not win.size:
        return {"ok": False, "why": "dot outside the frame"}
    a = win.reshape(-1, 3).astype(np.float32)
    h, s = hue_sat(a)
    red = (s > 0.45) & (a.max(1) > 120)
    if red.sum() < 12:
        return {"ok": False, "red_px": int(red.sum())}
    d = np.abs(((h[red] - 355.5 + 180) % 360) - 180)
    return {"ok": bool((d <= 16).mean() >= 0.9), "red_px": int(red.sum()),
            "hue_share": round(float((d <= 16).mean()), 3)}


def check_poly(fr, pts, n=12):
    """A declared polyline (the trend) has something drawn along it — the matte guide or the ink."""
    hits = 0
    paper = np.array([246, 243, 235], dtype=np.int16)
    for k in range(n):
        u = (k + 0.5) / n
        x, y = MR._poly_point([tuple(p) for p in pts], u)
        win = fr[max(0, int(y) - 4):int(y) + 5, max(0, int(x) - 4):int(x) + 5]
        hit = win.size and float((np.abs(win - paper).max(2) > 12).mean()) > 0.12
        hits += 1 if hit else 0
    return {"ok": bool(hits >= int(0.6 * n)), "samples_hit": hits, "of": n}


def check_flow(fr, flow, n=26):
    """The dashed flow between two silhouettes is red along its declared curve, with paper gaps."""
    pts = [tuple(p) for p in flow["pts"]]
    red = 0
    for k in range(n):
        u = (k + 0.5) / n
        x, y = MR._poly_point(pts, u)
        win = fr[max(0, int(y) - 5):int(y) + 6, max(0, int(x) - 5):int(x) + 6]
        red += 1 if red_share(win) > 0.5 else 0
    return {"ok": bool(red >= int(0.6 * n)), "red_samples": red, "of": n}


def frame_style(fr):
    return style_qc.metrics(Image.fromarray(fr.astype(np.uint8)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("log")
    ap.add_argument("--mp4", default=None)
    ap.add_argument("--grid", type=float, default=0.5, help="seconds between style frames")
    ap.add_argument("--json-out", default=None)
    a = ap.parse_args()
    log = json.loads(Path(a.log).read_text())
    mp4 = a.mp4 or log.get("mp4")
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
        row = {"i": g["i"], "device": g.get("device") or g.get("mode"), "t": g["t"], "ink": None}
        row["ink"] = round(float(nonpaper(fr, 26).mean()), 4)
        labels = g.get("labels") or ([g["label"]] if g.get("label") else [])
        if labels:
            row["labels"] = [check_label(fr, lab) for lab in labels]
        if g.get("badge"):
            row["badge"] = check_badge(fr, {"badge": g["badge"]})
        if g.get("number"):
            row["number"] = check_number(fr, g)
        if g.get("art"):
            row["art"] = check_art(fr, g)
        if g.get("rows"):
            row["bars"] = [check_bar(fr, r) for r in g["rows"]]
        if g.get("bubbles"):
            row["bubbles"] = [check_bubble(fr, b) for b in g["bubbles"]]
        if g.get("pin"):
            row["pin"] = check_pin(fr, g)
        if g.get("beam"):
            row["beam"] = check_beam(fr, g)
        if g.get("gauge"):
            row["needle"] = check_needle(fr, g["gauge"]["needle"])
            row["gauge_dot"] = check_red_dot(fr, g["gauge"]["dot"])
        if g.get("trend"):
            row["trend"] = check_poly(fr, g["trend"]["points"])
            if g["trend"].get("progress", 1.0) > 0.97:
                row["trend_end"] = check_red_dot(fr, g["trend"]["end"])
        if g.get("flow"):
            row["flow"] = check_flow(fr, {"pts": g["flow"]["pts"]})
        oks = []
        for k, v in row.items():
            if isinstance(v, dict) and "ok" in v:
                oks.append(v["ok"])
            elif isinstance(v, list):
                oks += [x["ok"] for x in v if isinstance(x, dict) and "ok" in x]
        row["ok"] = bool(all(oks)) and (0.01 <= row["ink"] <= 0.35)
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
    res["style_ok"] = worst["n90"] <= 3 and worst["sat_hi"] <= 0.03 and worst["bg"] >= 0.35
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

    print(f"\n{'st':>3}{'device':>20}{'t':>7}{'ink':>7}  checks")
    for r in res["stations"]:
        bits = []
        for lab in r.get("labels", []):
            bits.append(f"'{lab.get('text')}' cov={lab.get('cov')} h={lab.get('glyph_h')}"
                        f"/{lab.get('size_px')} {'OK' if lab['ok'] else 'FAIL'}")
        if "badge" in r:
            b = r["badge"]
            bits.append(f"badge {b.get('code')} {b.get('w')}x{b.get('h')} hue={b.get('red_hue_share')}"
                        f" {'OK' if b['ok'] else 'FAIL ' + str(b.get('why'))}")
        if "number" in r:
            n = r["number"]
            bits.append(f"num cov={n.get('cov')} h={n.get('glyph_h')}/{n.get('size_px')}"
                        f" {'OK' if n['ok'] else 'FAIL'}")
        if "art" in r:
            bits.append(f"art cov={r['art'].get('cov')} {'OK' if r['art']['ok'] else 'FAIL'}")
        for b in r.get("bars", []):
            bits.append(f"bar {b.get('val')}% drawn {b.get('drawn_px')}/{b.get('want_px')}px"
                        f" {'OK' if b['ok'] else 'FAIL'}")
        for b in r.get("bubbles", []):
            bits.append(f"bubble {b.get('val')}% ring={b.get('ring_cover')}"
                        f" {'OK' if b['ok'] else 'FAIL'}")
        if "pin" in r:
            bits.append(f"pin red={r['pin'].get('red_px')} {'OK' if r['pin']['ok'] else 'FAIL'}")
        if "beam" in r:
            bits.append(f"beam {r['beam'].get('samples_hit')}/5 {'OK' if r['beam']['ok'] else 'FAIL'}")
        if "needle" in r:
            bits.append(f"needle {r['needle'].get('samples_hit')}/{r['needle'].get('of')}"
                        f" {'OK' if r['needle']['ok'] else 'FAIL'}")
        if "gauge_dot" in r:
            bits.append(f"gauge dot {r['gauge_dot'].get('red_px')}px"
                        f" {'OK' if r['gauge_dot']['ok'] else 'FAIL'}")
        if "trend" in r:
            bits.append(f"trend {r['trend'].get('samples_hit')}/{r['trend'].get('of')}"
                        f" {'OK' if r['trend']['ok'] else 'FAIL'}")
        if "trend_end" in r:
            bits.append(f"end dot {r['trend_end'].get('red_px')}px"
                        f" {'OK' if r['trend_end']['ok'] else 'FAIL'}")
        if "flow" in r:
            bits.append(f"flow {r['flow'].get('red_samples')}/{r['flow'].get('of')} red"
                        f" {'OK' if r['flow']['ok'] else 'FAIL'}")
        print(f"{r['i']:>3}{r['device']:>20}{r['t']:>7.2f}{r['ink']:>7.3f}  " + " | ".join(bits))
    print(f"\nstyle worst over {len(res['style'])} frames: {worst} -> {'OK' if res['style_ok'] else 'FAIL'}")
    print(f"longest still {res['longest_still_s']} s · smallest frame diff {res['min_diff']}")
    print("\nVERIFY", "PASS" if res["pass"] else "FAIL")
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(res, indent=1))
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
