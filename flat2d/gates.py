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

import json
import math

import numpy as np

from .camera2d import LENS_CX, LENS_CY, box_screen, to_screen


def _closeup(b) -> bool:
    """A framed close-up (frame = world box or part list); "opening_real"
    framing / a shot_pose is the wide establishing shot."""
    return isinstance(b.get("frame"), (list, dict)) and not b.get("shot_pose")


def plan_gates_2d(story, scene, plan, style, W, H, line_scale=1.0, cfg=None, final=False, root=None) -> dict:
    cfg = {"principle_min": 0.035, "flow_min_px": 0.6, "flow_max_frac": 0.035, "hook_event_max_s": 0.8,
           "stroke_min_px": 1.25, "lens_slack": 1.02, **(cfg or {})}
    why, rows = [], {}
    frames = plan["frames"]
    ww = scene.world[0]
    f0 = frames[0]
    # With a registered real opening, frame 0 is the photo (recognition); the
    # cause/hook checks apply to the first 2D frame after the peel instead.
    t_real = 0.0
    if (story.get("opening_real") or {}).get("media"):
        t_real = next((f for f in frames if f.get("real") is None), frames[0])["t"]
        # the cause is checked when it ACTS (first chain link / hook event), not under the photo
        t_c = float((story.get("principle") or {}).get("hook_event_t", t_real))
        f0 = min(frames, key=lambda f: abs(f["t"] - t_c))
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
    # 1b. causal chain: each link part is on screen (inside the stage lens,
    # above the bottom band) at the moment it acts
    for pid, tt in (story.get("principle") or {}).get("chain", []):
        f = min(frames, key=lambda fr: abs(fr["t"] - tt))
        bb = scene.bbox([pid], f["vars"])
        sb = box_screen(f["pose"], bb, W, H, ww) if bb else None
        ok = bool(sb) and 0 <= sb[0] and sb[2] <= 1 and 0 <= sb[1] and sb[3] <= 0.85
        if ok and f.get("lens"):
            cx, cy = (sb[0] + sb[2]) / 2, (sb[1] + sb[3]) / 2
            ok = math.hypot((cx - f["lens"][0]) * W, (cy - f["lens"][1]) * H) / H < f["lens"][2]
        if not ok:
            why.append(f"qc: beat {f['beat']} {f['beat_id']} chain part offscreen {pid} at {tt:.2f} s")
    # 1c. no idle hold: something in the mechanism changes (a var, a moving
    # flow, a ping) at least every idle_max_s - camera creep alone does not count
    idle_max = float(cfg.get("idle_max_s", 1.0))
    fps = plan["fps"]
    pings = [pg["t"] for pg in story.get("pings") or []]
    run, best, best_at = 0, 0, 0
    for a, c in zip(frames, frames[1:]):
        changed = any(abs(c["vars"].get(k, 0) - a["vars"].get(k, 0)) > 1e-4 for k in c["vars"]) or \
            (c.get("real") != a.get("real"))          # the photo peeling / re-covering is visible change
        moving = any((float(scene.state(c["vars"]).get(fl.get("rate_var"), 1.0)) if fl.get("rate_var") else 1.0) >= 0.3
                     for fl in scene.flows)
        pinging = any(0 <= c["t"] - pt <= 0.45 for pt in pings)
        run = 0 if (changed or moving or pinging) else run + 1
        if run > best:
            best, best_at = run, c["i"]
    if best / fps > idle_max:
        f = frames[best_at]
        why.append(f"qc: beat {f['beat']} {f['beat_id']} idle hold {best / fps:.2f} > {idle_max:.2f} s")
    rows["idle_max_s"] = round(best / fps, 3)
    # 2. detail lens holds the focus
    for bi, b in enumerate(story["beats"]):
        fs = [f for f in frames if f["beat"] == bi and f["phase"] != "burst"]
        # close-ups (frame = box / parts) keep the focus inside whichever lens
        # they use - the detail magnifier or, with camera.lens_constant, the
        # stage lens (formula v2); wide shots are judged by 2b instead
        if not fs or not (b.get("lens", bool(b.get("frame"))) or _closeup(b)):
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
        if b.get("lens", bool(b.get("frame"))) or _closeup(b):
            continue
        fs = [f for f in frames if f["beat"] == bi and f["phase"] != "burst"]
        worst, worst_id = 0.0, ""
        for f in (fs[0], fs[-1]) if fs else ():
            ln = f["lens"]
            s_ = f["pose"][2] * W / ww
            for it in scene.items(f["vars"]):
                pts = [(((x - f["pose"][0]) * s_ + W / 2) / W, ((y - f["pose"][1]) * s_ + H / 2) / H)
                       for g, c in it["geo"] for x, y in g]
                if not pts:
                    continue
                # Only parts that sit (mostly) inside the frame are judged: a part
                # that runs off the frame edge is already cropped by the close
                # framing, the circle cutting it is the intended porthole.
                xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                bw, bh = max(xs) - min(xs), max(ys) - min(ys)
                iw = max(0.0, min(1.0, max(xs)) - max(0.0, min(xs)))
                ih = max(0.0, min(1.0, max(ys)) - max(0.0, min(ys)))
                if bw * bh > 1e-9 and iw * ih / (bw * bh) < cfg.get("lens_part_in_frame", 0.7):
                    continue
                for sx, sy in pts:
                    if 0 <= sx <= 1 and 0 <= sy <= 1:
                        d_ = math.hypot((sx - ln[0]) * W, (sy - ln[1]) * H) / H / ln[2]
                        if d_ > worst:
                            worst, worst_id = d_, it["id"]
        if worst > 1.0:
            why.append(f"qc: beat {bi} {b['id']} lens clipping product {worst:.3f} > 1.00 ({worst_id})")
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
    ht = float((story.get("principle") or {}).get("hook_event_t", 99)) - t_real
    if ht > cfg["hook_event_max_s"]:
        why.append(f"qc: beat 0 {b0} hook event late {ht:.2f} > {cfg['hook_event_max_s']:.2f} s")
    changed = [k for k in f0["vars"] if any(abs(f["vars"].get(k, 0) - f0["vars"][k]) > 1e-3
                                              for f in frames if t_real <= f["t"] <= t_real + cfg["hook_event_max_s"])]
    if not changed:
        why.append(f"qc: beat 0 {b0} hook event late no state change by {cfg['hook_event_max_s']:.2f} s")
    # 5. loop state
    fl = frames[-1]
    bad = [k for k in frames[0]["vars"] if abs(fl["vars"].get(k, 0) - frames[0]["vars"][k]) > 1e-3]
    if bad:
        why.append(f"qc: episode loop state mismatch {','.join(bad)}")
    # 5b. part snap: a moving part may not jump > snap_max W in one frame as a
    # spike vs its neighbours (the pixel jolt gate would catch it after render)
    # Part motion is isolated from the camera: both states are projected with
    # the SAME (later) pose, so zoom/creep never counts as a snap; parts that
    # are entirely off screen are ignored.
    movers = [p["id"] for p in scene.parts if p.get("move") or p.get("morph") or p.get("kind") == "spring"]
    worst = {}
    for fa, fb in zip(frames, frames[1:]):
        if fb.get("scan") is not None or fb.get("cut"):
            continue  # state reset revealed by the scan wipe / a hard shot cut (intended)
        if fb.get("real") is not None and fb["real"] <= 1e-4:
            continue  # the photo fully covers the 2D: a reset there is invisible (loop)
        for pid in movers:
            ba, bb_ = scene.bbox([pid], fa["vars"]), scene.bbox([pid], fb["vars"])
            if not ba or not bb_ or ba == bb_:
                continue
            sa, sb = box_screen(fb["pose"], ba, W, H, ww), box_screen(fb["pose"], bb_, W, H, ww)
            if sb[2] < 0 or sb[0] > 1 or sb[3] < 0 or sb[1] > 1:
                continue
            dmove = max(abs(sa[0] - sb[0]), abs(sa[2] - sb[2]), abs(sa[1] - sb[1]) * H / W, abs(sa[3] - sb[3]) * H / W)
            if dmove > cfg.get("snap_max", 0.04):
                key = (fb["beat"], fb["beat_id"])
                worst[key] = max(worst.get(key, 0.0), dmove)
    for (bi, bid), d in worst.items():
        why.append(f"qc: beat {bi} {bid} part snap {d:.3f} > {cfg.get('snap_max', 0.04):.3f} W/frame")
    # 5c. orphan fragments: a drawn part clipped by the lens/frame down to a
    # loose line (< 25 % of its outline visible) that touches no well-visible
    # part reads as a stray line (hs_102 v3, tank top at 3.4 s).
    from .visibility import morph_collapsed, orphans, part_visibility
    orph = {}
    for f in frames[::3]:
        if f.get("real") is not None and f["real"] <= 1e-4:
            continue
        for pid in orphans(part_visibility(scene, f, W, H, hide=tuple(f.get("hide") or ())), W, H,
                           exempt=morph_collapsed(scene, f)):
            orph.setdefault((f["beat"], f["beat_id"], pid), f["t"])
    for (bi, bid, pid), t in orph.items():
        why.append(f"qc: beat {bi} {bid} orphan line fragment {pid} at {t:.2f} s > 0")
    # 6. line weight at output size
    k = W / 1080.0 * line_scale
    thin = min(style["inner_line_px"], style["line_px"]) * k
    rows["stroke_min_px"] = round(thin, 3)
    if thin < cfg["stroke_min_px"]:
        why.append(f"qc: episode stroke thin {thin:.2f} < {cfg['stroke_min_px']:.2f} px")
    # 7. HS Signal real opening (locked): frame 0 is the registered real shot,
    # the photo -> 2D registration holds, the photo fills the lens until peeled
    warn = []
    why += _real_gates(story, scene, plan, style, W, H, final, root, rows, warn)
    return {"ok": not why, "why": why, "rows": rows, "warn": warn}


OUTLINE_MIN_RADIUS_PX = 4.0     # tightest bend away from declared corners, on screen
OUTLINE_MAX_SEG_PX = 6.0        # a bending segment longer than this reads as a facet


def outline_smoothness(story, scene, plan):
    """Traced outlines (parts with "traced": true) checked at the episode's MAX
    zoom on the FINAL width, i.e. what the closest close-up shows:
      facet_px       longest segment that meets its neighbour at > 1 deg (a
                     polygon edge you can see), must be <= 6 px;
      min_radius_px  tightest radius of curvature, measured over a ~3 px
                     window (turning per screen length; a kink = radius ~0),
                     must be >= 4 px.
    Declared corners (part["corners"], real sharp edges of the object) are exempt."""
    ww = scene.world[0]
    Wf = float((story.get("size") or [1080, 1920])[0])
    zmax = max(f["pose"][2] for f in plan["frames"])
    k = zmax * Wf / ww                      # screen px per world unit at max zoom, final size
    out = {}
    for p in scene.parts:
        if not p.get("traced"):
            continue
        it = next(i for i in scene.items(scene.defaults) if i["id"] == p["id"])
        cs = [tuple(c) for c in p.get("corners", [])]
        worst = {"turn_deg": 0.0, "min_radius_px": float("inf"), "facet_px": 0.0}
        for g, closed in it["geo"]:
            P = np.asarray(g, float)
            if closed:
                P = np.vstack([P[-1:], P, P[:1]])
            d = np.diff(P, axis=0)
            L = np.hypot(d[:, 0], d[:, 1]) * k
            ang = np.arctan2(d[:, 1], d[:, 0])
            turn = np.abs((np.diff(ang) + np.pi) % (2 * np.pi) - np.pi)
            V = P[1:-1]
            near = 3.0 / k + 1.0                # exemption: within ~1 world unit (+3 px) of a corner
            free = np.array([all(math.hypot(v[0] - c[0], v[1] - c[1]) > near for c in cs) for v in V])
            if not free.any():
                continue
            worst["turn_deg"] = max(worst["turn_deg"], float(np.degrees(turn[free].max())))
            seg = np.maximum(L[:-1], L[1:])
            bend = free & (turn > math.radians(1.0))
            if bend.any():
                worst["facet_px"] = max(worst["facet_px"], float(seg[bend].max()))
            # windowed curvature: total turning over the vertices within ~3 px
            arc = (L[:-1] + L[1:]) / 2
            w = max(1, int(round(3.0 / max(1e-6, float(np.median(arc))))))
            ker = np.ones(2 * w + 1)
            tsum = np.convolve(turn, ker, "same")
            asum = np.convolve(arc, ker, "same")
            ok = np.convolve(free.astype(float), ker, "same") >= len(ker) - 0.5
            if ok.any():
                r = asum[ok] / np.maximum(tsum[ok], 1e-9)
                worst["min_radius_px"] = min(worst["min_radius_px"], float(r.min()))
        out[p["id"]] = {k_: round(v, 2) for k_, v in worst.items()} | {"zoom": round(zmax, 2), "width": int(Wf)}
    return out


def _real_gates(story, scene, plan, style, W, H, final, root, rows, warn):
    from pathlib import Path
    from . import real_open
    why = []
    req = bool((style.get("opening_real") or {}).get("required"))
    op = real_open.spec(story)
    b0 = story["beats"][0]["id"]
    frames = plan["frames"]
    ww = scene.world[0]
    if not op:
        if req:
            why.append(f"qc: beat 0 {b0} opening real missing (HS Signal requires a real first shot)")
        return why
    if not real_open.ready(op):
        msg = f"opening real pending: {op.get('pending', 'no media')}"
        rows["opening_real"] = "PENDING"
        if req and final:
            why.append(f"qc: beat 0 {b0} opening real missing media (pending)")
        else:
            warn.append(msg)
        return why
    if len(op.get("anchors") or []) < 3:
        why.append(f"qc: beat 0 {b0} opening real anchors {len(op.get('anchors') or [])} < 3")
        return why
    if not (op.get("license") and op.get("url")):
        why.append(f"qc: beat 0 {b0} opening real license/url missing")
    root = Path(root or Path(__file__).resolve().parents[1])
    pw, ph = real_open.photo_size(op, root)
    if frames[0].get("real") != 0.0:
        why.append(f"qc: beat 0 {b0} opening real not at frame 0")
    # alignment: anchor residual at the moment the peel starts (screen px / W)
    t1 = float(op.get("t1", 1.0))
    fw = min(frames, key=lambda f: abs(f["t"] - t1))
    res, table = real_open.resid_frac(op, pw, fw["pose"], W, ww)
    lim = float(op.get("max_resid_w", 0.015))
    rows["opening_real_resid_w"] = round(res, 4)
    rows["opening_real_anchors"] = table
    if res > lim:
        bad = ",".join(f"{n}={v:.3f}" for n, (v, role) in table.items() if role == "key" and v > lim)
        why.append(f"qc: beat 0 {b0} opening real misaligned {res:.3f} > {lim:.3f} W ({bad})")
    # independent check (2D derived from the photo makes anchor residuals ~0 by
    # construction): drawn housing outline vs the photo's silhouette edges
    ef = op.get("edge_fit")
    if ef is None and op.get("trace_report") and root is not None:
        tr = Path(root) / op["trace_report"]
        if tr.exists():
            ef = json.loads(tr.read_text()).get("edge_fit")
    shp = None
    if op.get("trace_report") and root is not None and (Path(root) / op["trace_report"]).exists():
        shp = json.loads((Path(root) / op["trace_report"]).read_text()).get("shape_class")
    shp = op.get("shape_class", shp)
    if shp:
        rows["opening_real_shape_class"] = shp
        if shp["iou_icon"] < shp.get("iou_icon_min", 0.8) or shp["solidity"] < shp.get("solidity_min", 0.7):
            why.append(f"qc: beat 0 {b0} silhouette not the mechanism's shape class: iou {shp['iou_icon']} "
                       f"(min {shp.get('iou_icon_min', 0.8)}), solidity {shp['solidity']} (min {shp.get('solidity_min', 0.7)})")
    elif op.get("derived_from_photo"):
        why.append(f"qc: beat 0 {b0} silhouette shape class missing (derived 2D needs a class check)")
    if ef is not None:
        rows["opening_real_edge_fit"] = ef
        for pid in op.get("edge_fit_key", ["body"]):
            e = ef.get(pid)
            if e is None or e["p90_w"] > lim or e["within_tol"] < 0.9:
                why.append(f"qc: beat 0 {b0} opening real edge misfit {pid} "
                           f"p90 {e and e['p90_w']} W, within {e and e['within_tol']} < 0.90")
    elif op.get("derived_from_photo"):
        why.append(f"qc: beat 0 {b0} opening real edge fit missing (derived 2D needs an independent check)")
    # traced outlines must stay smooth at the closest close-up (final size)
    sm = outline_smoothness(story, scene, plan)
    if sm:
        rows["outline_smoothness"] = sm
    for pid, m in sm.items():
        if m["min_radius_px"] < OUTLINE_MIN_RADIUS_PX or m["facet_px"] > OUTLINE_MAX_SEG_PX:
            why.append(f"qc: beat 0 {b0} outline faceted {pid}: facet {m['facet_px']} px (max {OUTLINE_MAX_SEG_PX}), "
                       f"min radius {m['min_radius_px']} px (min {OUTLINE_MIN_RADIUS_PX}) at zoom {m['zoom']} {m['width']}w")
    # coverage: while visible, the photo crop covers the visible lens area
    quad = real_open.photo_quad_world(op, (pw, ph))
    gap = 0
    for f in frames:
        if f.get("real") is None:
            continue
        ln = f["lens"]
        rx = ln[2] * H / W
        box = [max(0.0, ln[0] - rx), max(0.0, ln[1] - ln[2]), min(1.0, ln[0] + rx), min(1.0, ln[1] + ln[2])]
        s_ = f["pose"][2] * W / ww
        q = [(((x - f["pose"][0]) * s_ + W / 2) / W, ((y - f["pose"][1]) * s_ + H / 2) / H) for x, y in quad]
        for x in (box[0], box[2]):
            for y in (box[1], box[3]):
                # lens-box corners outside the circle need no photo
                if math.hypot((x - ln[0]) * W, (y - ln[1]) * H) / H > ln[2]:
                    continue
                if not _inside_poly(q, (x, y)):
                    gap += 1
        for x, y in ((ln[0], ln[1] - ln[2] * 0.98), (ln[0], ln[1] + ln[2] * 0.98),
                     (ln[0] - rx * 0.98, ln[1]), (ln[0] + rx * 0.98, ln[1])):
            if 0 <= x <= 1 and 0 <= y <= 1 and not _inside_poly(q, (x, y)):
                gap += 1
    rows["opening_real_gap_pts"] = gap
    if gap:
        why.append(f"qc: beat 0 {b0} opening real coverage gap {gap} lens points uncovered")
    return why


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
