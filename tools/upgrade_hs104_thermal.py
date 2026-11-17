#!/usr/bin/env python3
"""hs_104 thermal viewfinder art pass (review_1117e).

The 5-inch thermal screen was a flat violet silhouette with a reticle and one
amber disc: no temperature gradient, no sensor detail, so the hook/payoff shot
(the phone in hand, which IS the thumbnail) said "cartoon" rather than
"thermal camera".  This keeps every id the story drives (th_body, th_head,
th_spot = principle.glow_part / payoff_part, th_alert) and adds:

  gradient | three concentric heat rings around the patch + a hot core, all
             faded by the same ``heat`` var as the patch
  sensor   | a 14-bit-looking raster (scan lines), a tracking box locked on the
             patch, a temperature scale bar, a REC dot, a cool rim on the body
  tag      | the alert tag becomes a tag (rounded plate + mark + pointer)

Replaced parts are prefixed ``x5_`` and rebuilt on every run (idempotent).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "assets/2d/exam_countermeasures/parts.json"
BODY = [(334.47, 1057.81), (345.43, 888.61), (385.61, 814.78), (436.75, 796.32),
        (495.19, 796.32), (546.33, 814.78), (586.51, 888.61), (597.47, 1057.81)]


def _clip_poly(subject, clip):
    """Sutherland-Hodgman: subject polygon clipped to a convex polygon."""
    out = subject

    def inside(p, a, b):
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) >= -1e-9

    def inter(p, q, a, b):
        x1, y1, x2, y2 = p[0], p[1], q[0], q[1]
        x3, y3, x4, y4 = a[0], a[1], b[0], b[1]
        den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
        if abs(den) < 1e-12:
            return q
        t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den
        return (x1 + t * (x2 - x1), y1 + t * (y2 - y1))

    # clip polygon must be counter-clockwise in screen coords (y down) -> use as given
    for i in range(len(clip)):
        a, b = clip[i], clip[(i + 1) % len(clip)]
        inp, out = out, []
        if not inp:
            break
        prev = inp[-1]
        for cur in inp:
            if inside(cur, a, b):
                if not inside(prev, a, b):
                    out.append(inter(prev, cur, a, b))
                out.append(cur)
            elif inside(prev, a, b):
                out.append(inter(prev, cur, a, b))
            prev = cur
    return out


def heat_ring(cx, cy, r, n=64):
    """Circle clipped to the body silhouette: an isotherm that only exists on
    the body, never a halo floating on the screen's black background."""
    pts = [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
    clip = _clip_poly(pts, BODY)
    if len(clip) < 3:
        return None
    return "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in clip) + " Z"


SPOT = (539.03, 873.23)
CAM = "cam"


def rect(i, box, style, z, r=0.0, **kw):
    d = {"id": i, "kind": "rect", "style": style, "z": z, "box": box, "r": r}
    d.update(kw)
    return d


def circ(i, c, r_, style, z, **kw):
    d = {"id": i, "kind": "circle", "style": style, "z": z, "c": c, "r": r_}
    d.update(kw)
    return d


def line(i, path, z, w=2.0, color="air", **kw):
    d = {"id": i, "kind": "path", "style": "line", "z": z, "path": path, "stroke": {"w": w, "color": color}}
    d.update(kw)
    return d


def const(op):
    return {"var": "_one", "lo": op, "hi": op}


def heat(op_lo, op_hi, gain=None, glow=False):
    d = {"opacity": {"var": "heat", "lo": op_lo, "hi": op_hi}, "vis": {"var": CAM, "lo": 0.0, "hi": 1.0}}
    if glow:
        d["glow"] = True
        d["glow_gain"] = gain or 1.0
    return d


def parts():
    sx, sy = SPOT
    out = []
    # ---- temperature gradient: the patch is the hot core of three rings -----
    out += [
        {"id": "x5_th_ring0", "kind": "path", "style": "fluid", "fluid": "vacuum", "z": 10.30,
         "path": heat_ring(sx - 6, sy - 8, 150), **heat(0.01, 0.10)},
        {"id": "x5_th_ringA", "kind": "path", "style": "fluid", "fluid": "vacuum", "z": 10.33,
         "path": heat_ring(sx - 5, sy - 7, 120), **heat(0.01, 0.15)},
        {"id": "x5_th_ringB", "kind": "path", "style": "fluid", "fluid": "fuel", "z": 10.36,
         "path": heat_ring(sx - 4, sy - 5, 95), **heat(0.03, 0.22)},
        {"id": "x5_th_ringC", "kind": "path", "style": "fluid", "fluid": "fuel", "z": 10.39,
         "path": heat_ring(sx - 2, sy - 2, 72), **heat(0.05, 0.30)},
        {"id": "x5_th_ring2", "kind": "path", "style": "fluid", "fluid": "fuel", "z": 10.45,
         "path": heat_ring(sx, sy, 52), **heat(0.08, 0.44)},
        {"id": "x5_th_ring3", "kind": "path", "style": "fluid", "fluid": "key", "z": 10.5,
         "path": heat_ring(sx - 2, sy + 2, 43), **heat(0.10, 0.62)},
        circ("x5_th_core", [sx + 3, sy - 4], 15, "key", 11.4, **heat(0.10, 1.0, 1.6, True)),
    ]
    # ---- tracking box locked on the patch (thermal cameras draw this) ------
    x0, x1, y0, y1, L = sx - 46, sx + 44, sy - 44, sy + 46, 13
    out += [
        line("x5_tb_tl", f"M {x0} {y0 + L} L {x0} {y0} L {x0 + L} {y0}", 11.45, 1.8, "air",
             opacity=const(0.85), vis={"var": CAM, "lo": 0.0, "hi": 1.0}),
        line("x5_tb_tr", f"M {x1 - L} {y0} L {x1} {y0} L {x1} {y0 + L}", 11.45, 1.8, "air",
             opacity=const(0.85), vis={"var": CAM, "lo": 0.0, "hi": 1.0}),
        line("x5_tb_bl", f"M {x0} {y1 - L} L {x0} {y1} L {x0 + L} {y1}", 11.45, 1.8, "air",
             opacity=const(0.85), vis={"var": CAM, "lo": 0.0, "hi": 1.0}),
        line("x5_tb_br", f"M {x1 - L} {y1} L {x1} {y1} L {x1} {y1 - L}", 11.45, 1.8, "air",
             opacity=const(0.85), vis={"var": CAM, "lo": 0.0, "hi": 1.0}),
    ]
    # ---- sensor raster: faint scan lines across the view -------------------
    for k, y in enumerate(range(632, 1050, 52)):
        out.append(line(f"x5_raster{k}", f"M 328 {y} L 604 {y}", 10.2, 1.0, "line",
                        opacity=const(0.07 if k % 2 else 0.11), vis={"var": CAM, "lo": 0.0, "hi": 1.0}))
    # ---- a cool rim down the body's outer edge (reads as a temperature edge)
    out += [
        line("x5_rim_l", "M 340 1050 L 348 892 L 388 818 L 436 800", 11.5, 1.6, "vacuum",
             opacity=const(0.55), vis={"var": CAM, "lo": 0.0, "hi": 1.0}),
        line("x5_rim_r", "M 592 1050 L 584 892 L 546 818 L 496 800", 11.5, 1.6, "vacuum",
             opacity=const(0.40), vis={"var": CAM, "lo": 0.0, "hi": 1.0}),
    ]
    # ---- temperature scale bar (right inside edge) ------------------------
    bar_x = 566
    for k, (col, op) in enumerate((("key", 0.9), ("fuel", 0.85), ("fuel", 0.8), ("vacuum", 0.8), ("vacuum", 0.8))):
        out.append(rect(f"x5_tbar{k}", [bar_x - 4, 686 + k * 58, bar_x + 16, 686 + (k + 1) * 58], "fluid", 11.5,
                        fluid=col, opacity=const(op), vis={"var": CAM, "lo": 0.0, "hi": 1.0}))
    out.append(line("x5_tbar_edge", f"M {bar_x - 5} 684 L {bar_x - 5} 978 M {bar_x + 17} 684 L {bar_x + 17} 978",
                    11.55, 1.1, "line", opacity=const(0.7), vis={"var": CAM, "lo": 0.0, "hi": 1.0}))
    out.append(line("x5_tbar_ticks", f"M {bar_x - 5} 686 L {bar_x - 12} 686 M {bar_x - 5} 744 L {bar_x - 9} 744 "
                                     f"M {bar_x - 5} 802 L {bar_x - 12} 802 M {bar_x - 5} 860 L {bar_x - 9} 860 "
                                     f"M {bar_x - 5} 918 L {bar_x - 12} 918",
                    11.55, 1.1, "line", opacity=const(0.7), vis={"var": CAM, "lo": 0.0, "hi": 1.0}))
    # ---- REC dot (top-right, outside the view) ----------------------------
    out += [
        circ("x5_rec", [588, 601], 3.6, "key", 11.6, opacity=const(0.9), glow=True, glow_gain=1.4,
             vis={"var": CAM, "lo": 0.0, "hi": 1.0}),
    ]
    # ---- the on-screen alert TAG: plate + mark + pointer ------------------
    out += [
        {"id": "th_alert", "kind": "rect", "style": "key", "z": 11.7, "box": [338.1, 611.7, 414.8, 642.5], "r": 5,
         "opacity": {"var": "alert", "lo": 0.0, "hi": 0.55}, "glow": True, "glow_gain": 1.2,
         "readout": True, "note": "on-screen alert tag (var alert)",
         "vis": {"var": CAM, "lo": 0.0, "hi": 1.0}},
        line("x5_tag_mark", "M 352 620 L 352 630 M 352 635 L 352 637", 11.8, 2.6, "line",
             opacity={"var": "alert", "lo": 0.0, "hi": 1.0}, vis={"var": CAM, "lo": 0.0, "hi": 1.0}),
        line("x5_tag_bars", "M 364 621 L 404 621 M 364 628 L 404 628 M 364 635 L 392 635", 11.8, 2.2, "line",
             opacity={"var": "alert", "lo": 0.0, "hi": 0.9}, vis={"var": CAM, "lo": 0.0, "hi": 1.0}),
        line("x5_tag_pointer", "M 376 643 L 382 651 L 388 643", 11.8, 2.0, "key",
             opacity={"var": "alert", "lo": 0.0, "hi": 0.9}, vis={"var": CAM, "lo": 0.0, "hi": 1.0}),
    ]
    return out


def main():
    d = json.loads(P.read_text())
    d["parts"] = [p for p in d["parts"] if not p["id"].startswith("x5_")]
    d["parts"] += parts()
    # the body/head read as one cool mass: keep their fluid fill, add the rim
    for p in d["parts"]:
        if p["id"] == "th_body":
            p["note"] = "thermal view of a back (cool = violet); heat rings on the patch carry the gradient"
    # ids replaced above (th_alert is rebuilt) - drop the old entry
    seen, keep = set(), []
    for p in d["parts"]:
        if p["id"] in seen:
            continue
        seen.add(p["id"])
        keep.append(p)
    d["parts"] = keep
    d["vars"] = {**d.get("vars", {}), **{"_one": d.get("vars", {}).get("_one", 1.0)}}
    d["note"] = (d.get("note", "").rstrip(" .")
                 + " | review_1117e: thermal view art (heat ring gradient + hot core, sensor raster, tracking box, "
                   "temperature scale, cool rim, alert tag).").strip(" |")
    P.write_text(json.dumps(d, indent=1, ensure_ascii=False))
    print("parts:", len(d["parts"]), "->", P)


if __name__ == "__main__":
    main()
