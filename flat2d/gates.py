"""2D-mode gates. Every failure is a classifier-parsable why string
("qc: beat <i> <id> <check> <metric> <op> <threshold>") mapped to a rule in
tools/episode_fix_rules.py, or to needs_human when it is an authoring /
engine problem (no param can fix it -> root-cause, not retry).

  principle part small/offscreen/hidden at frame 0  (hook must show the principle from 0.0 s)
  lens clipping focus                               (detail lens must hold the focus)
  flow motion low / flow strobe                     (every beat shows the working fluid moving, readably)
  hook event late                                   (the reveal lands in the first ~0.8 s)
  loop state mismatch                               (last frame state == frame 0 state)
  stroke thin                                       (line weight >= 1.25 px at output size)
  aliasing                                          (anti-aliased edges, pixel measure on rendered frames)
"""
from __future__ import annotations

import math

import numpy as np

from .camera2d import LENS_CX, LENS_CY, box_screen, to_screen


def plan_gates_2d(story, scene, plan, style, W, H, line_scale=1.0, cfg=None) -> dict:
    cfg = {"principle_min": 0.035, "flow_min_px": 0.6, "flow_max_frac": 0.035, "hook_event_max_s": 0.8,
           "stroke_min_px": 1.25, "lens_slack": 1.02, **(cfg or {})}
    why, rows = [], {}
    frames = plan["frames"]
    ww = scene.world[0]
    f0 = frames[0]
    pose0 = f0["pose"]
    b0 = story["beats"][0]["id"]
    # 1. principle visible at frame 0
    occluding = [it for it in scene.items(f0["vars"]) if it["style"] in ("cut", "metal", "rubber", "vessel")]
    for pid in (story.get("principle") or {}).get("parts", []):
        bb = scene.bbox([pid], f0["vars"])
        if not bb:
            why.append(f"qc: beat 0 {b0} principle part hidden {pid} opacity 0 at frame 0")
            continue
        sb = box_screen(pose0, bb, W, H, ww)
        size = max(sb[2] - sb[0], (sb[3] - sb[1]) * H / W)
        rows[pid] = {"screen_box": sb, "size_w": round(size, 4)}
        lens = f0.get("lens")
        cx, cy = (sb[0] + sb[2]) / 2, (sb[1] + sb[3]) / 2
        inside = 0 <= sb[0] and sb[2] <= 1 and 0 <= sb[1] and sb[3] <= 0.85
        if lens:
            inside = inside and math.hypot((cx - lens[0]) * W, (cy - lens[1]) * H) / H < lens[2]
        if not inside:
            why.append(f"qc: beat 0 {b0} principle part offscreen {pid} at frame 0")
        elif size < cfg["principle_min"]:
            why.append(f"qc: beat 0 {b0} principle part small {pid} {size:.3f} < {cfg['principle_min']:.3f}")
        pz = scene.by_id[pid].get("z", 0)
        centre = ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)
        for it in occluding:
            if it["z"] > pz and it["opacity"] > 0.5 and any(
                    c and _inside_poly(g, centre) for g, c in it["geo"]):
                why.append(f"qc: beat 0 {b0} principle part hidden {pid} under {it['id']}")
                break
    # 2. detail lens holds the focus
    for bi, b in enumerate(story["beats"]):
        fs = [f for f in frames if f["beat"] == bi and f["phase"] != "burst"]
        if not fs or not b.get("lens", bool(b.get("frame"))):
            continue
        need = 0.0
        for f in fs:
            fb, ln = f["focus_box"], f["lens"]
            for x in (fb[0], fb[2]):
                for y in (fb[1], fb[3]):
                    need = max(need, math.hypot((x - ln[0]) * W, (y - ln[1]) * H) / H / ln[2])
        if need > cfg["lens_slack"]:
            why.append(f"qc: beat {bi} {b['id']} lens clipping focus {need:.3f} > {cfg['lens_slack']:.2f}")
    # 2b. wide beats: the stage lens must not visibly cut the product (only the
    # frame edge may crop it, e.g. a hose leaving the frame)
    for bi, b in enumerate(story["beats"]):
        if b.get("lens", bool(b.get("frame"))):
            continue
        fs = [f for f in frames if f["beat"] == bi and f["phase"] != "burst"]
        worst = 0.0
        for f in (fs[0], fs[-1]) if fs else ():
            ln = f["lens"]
            s_ = f["pose"][2] * W / ww
            for it in scene.items(f["vars"]):
                for g, c in it["geo"]:
                    for x, y in g:
                        sx = ((x - f["pose"][0]) * s_ + W / 2) / W
                        sy = ((y - f["pose"][1]) * s_ + H / 2) / H
                        if 0 <= sx <= 1 and 0 <= sy <= 1:
                            worst = max(worst, math.hypot((sx - ln[0]) * W, (sy - ln[1]) * H) / H / ln[2])
        if worst > 1.0:
            why.append(f"qc: beat {bi} {b['id']} lens clipping product {worst:.3f} > 1.00")
    # 3. flow motion per beat (screen px / frame of the fastest visible flow)
    for bi, b in enumerate(story["beats"]):
        fs = [f for f in frames if f["beat"] == bi]
        best, fastest = 0.0, 0.0
        for a, c in zip(fs, fs[1:]):
            s = c["pose"][2] * W / ww
            for fl in scene.flows:
                rate = float(scene.state(c["vars"]).get(fl.get("rate_var"), 1.0)) if fl.get("rate_var") else 1.0
                if rate < 0.3:
                    continue
                v = (c["flow_d"][fl["id"]] - a["flow_d"][fl["id"]]) * s
                best = max(best, v)
                fastest = max(fastest, v)
        rows[f"flow_{b['id']}"] = round(best, 3)
        if best < cfg["flow_min_px"]:
            why.append(f"qc: beat {bi} {b['id']} flow motion low {best:.2f} < {cfg['flow_min_px']:.2f} px/frame")
        elif fastest > cfg["flow_max_frac"] * W:
            why.append(f"qc: beat {bi} {b['id']} flow strobe {fastest / W:.4f} > {cfg['flow_max_frac']:.4f} W/frame")
    # 4. hook event early
    ht = float((story.get("principle") or {}).get("hook_event_t", 99))
    if ht > cfg["hook_event_max_s"]:
        why.append(f"qc: beat 0 {b0} hook event late {ht:.2f} > {cfg['hook_event_max_s']:.2f} s")
    changed = [k for k in f0["vars"] if any(abs(f["vars"].get(k, 0) - f0["vars"][k]) > 1e-3
                                              for f in frames if f["t"] <= cfg["hook_event_max_s"])]
    if not changed:
        why.append(f"qc: beat 0 {b0} hook event late no state change by {cfg['hook_event_max_s']:.2f} s")
    # 5. loop state
    fl = frames[-1]
    bad = [k for k in f0["vars"] if abs(fl["vars"].get(k, 0) - f0["vars"][k]) > 1e-3]
    if bad:
        why.append(f"qc: episode loop state mismatch {','.join(bad)}")
    # 5b. part snap: a moving part may not jump > snap_max W in one frame as a
    # spike vs its neighbours (the pixel jolt gate would catch it after render)
    movers = [p["id"] for p in scene.parts if p.get("move") or p.get("morph") or p.get("kind") == "spring"]
    track = {}
    for f in frames:
        s_ = f["pose"][2] * W / ww
        for pid in movers:
            bb = scene.bbox([pid], f["vars"])
            if bb:
                track.setdefault(pid, []).append((f["i"], (bb[0] * s_, bb[1] * s_, bb[2] * s_, bb[3] * s_), f["pose"]))
    worst = {}
    for pid, rows_ in track.items():
        for (ia, ba, pa), (ib, bb_, pb) in zip(rows_, rows_[1:]):
            if pa != pb and abs(pa[2] - pb[2]) / pa[2] > 0.01:
                continue  # camera move frames are the plan zoom/jolt gates' job
            if frames[ib].get("scan") is not None:
                continue  # state reset revealed by the signature scan wipe (intended)
            dmove = max(abs(x - y) for x, y in zip(ba, bb_)) / W
            if dmove > cfg.get("snap_max", 0.04):
                fb = frames[ib]
                key = (fb["beat"], fb["beat_id"])
                worst[key] = max(worst.get(key, 0.0), dmove)
    for (bi, bid), d in worst.items():
        why.append(f"qc: beat {bi} {bid} part snap {d:.3f} > {cfg.get('snap_max', 0.04):.3f} W/frame")
    # 6. line weight at output size
    k = W / 1080.0 * line_scale
    thin = min(style["inner_line_px"], style["line_px"]) * k
    rows["stroke_min_px"] = round(thin, 3)
    if thin < cfg["stroke_min_px"]:
        why.append(f"qc: episode stroke thin {thin:.2f} < {cfg['stroke_min_px']:.2f} px")
    return {"ok": not why, "why": why, "rows": rows}


def _inside_poly(poly, pt):
    x, y = pt
    n = len(poly)
    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]; xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi:
            inside = not inside
        j = i
    return inside


def aa_ratio(img) -> float:
    """Share of strong-edge pixels that sit at an intermediate level between
    their 3x3 neighbourhood's min and max. Anti-aliased (subpixel) edges have
    many; hard 1-bit staircase edges have ~none."""
    g = np.asarray(img.convert("L"), np.float32)
    pad = np.pad(g, 1, mode="edge")
    win = np.stack([pad[dy:dy + g.shape[0], dx:dx + g.shape[1]] for dy in range(3) for dx in range(3)], 0)
    lo, hi = win.min(0), win.max(0)
    rng = hi - lo
    strong = rng > 60
    if strong.sum() < 50:
        return 1.0
    u = (g - lo) / np.maximum(rng, 1)
    mid = (u > 0.2) & (u < 0.8)
    return float((mid & strong).sum() / strong.sum())


def frame_gates_2d(frames_png, cfg=None) -> dict:
    from PIL import Image
    cfg = {"aa_min": 0.18, **(cfg or {})}
    vals = [aa_ratio(Image.open(p)) for p in frames_png]
    why = []
    worst = min(vals) if vals else 1.0
    if worst < cfg["aa_min"]:
        why.append(f"qc: episode aliasing edge aa ratio {worst:.3f} < {cfg['aa_min']:.2f}")
    return {"ok": not why, "why": why, "aa_ratio": [round(v, 3) for v in vals]}
