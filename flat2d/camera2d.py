"""Snap-Burst + Creep on a flat 2D world; plan schema = explainer.camera.

Pose = (cx, cy, z): world point at screen centre and zoom (z=1 -> world[0]
units across the frame). Each beat frames its focus parts at fill_aim with
the product kept above the bottom band; a beat start bursts there in
0.6-0.8 s (explainer.camera EASES), then creeps (slow zoom + drift). The
last (loop) beat creeps INTO the frame-0 pose so the loop seam is exact.

Every frame also carries the animated scene state (``vars``), the
integrated flow travel (``flow_d``) and, during a signature scan wipe, the
pre-wipe state (``vars_prev``) + scan position (``scan``).
"""
from __future__ import annotations

import math

from explainer.camera import EASES, beat_params, smootherstep, snap_out

from .scene import Scene
from . import real_open


def clamp(x, a, b):
    return max(a, min(b, x))


def _ease(name, x, attack=0.12):
    x = min(1.0, max(0.0, x))
    if name == "step":
        return 1.0 if x >= 1.0 else 0.0
    if name == "linear":
        return x
    if name == "snap":
        return snap_out(x, k=6.0, attack=min(1.0, attack))
    return EASES.get(name, smootherstep)(x)


SNAP_ATTACK_S = 0.05   # a mechanical snap still takes >= ~2 frames to start (no 1-frame pop)


def track_value(keys, t, snap_attack_s=SNAP_ATTACK_S):
    """keys: [[t, v, ease?], ...] sorted; equal t = instant step."""
    if not keys:
        return None
    if t < keys[0][0]:
        return float(keys[0][1])
    for a, b in zip(keys, keys[1:]):
        if a[0] <= t < b[0]:
            ez = b[2] if len(b) > 2 else "smootherstep"
            dur = b[0] - a[0]
            att = max(0.12, snap_attack_s / dur)
            return float(a[1] + (b[1] - a[1]) * _ease(ez, (t - a[0]) / dur, att))
    return float(keys[-1][1])


def vars_at(story, t) -> dict:
    out = {}
    sa = float(story.get("_snap_attack_s", SNAP_ATTACK_S))
    for k, keys in (story.get("tracks") or {}).items():
        v = track_value(keys, t, sa)
        if v is not None:
            out[k] = round(v, 5)
    return out


def to_screen(pose, pt, W, H, world_w):
    cx, cy, z = pose
    s = z * W / world_w
    return ((pt[0] - cx) * s + W / 2) / W, ((pt[1] - cy) * s + H / 2) / H


def box_screen(pose, b, W, H, world_w):
    if not b:
        return None
    x0, y0 = to_screen(pose, (b[0], b[1]), W, H, world_w)
    x1, y1 = to_screen(pose, (b[2], b[3]), W, H, world_w)
    return [round(x0, 5), round(y0, 5), round(x1, 5), round(y1, 5)]


# Signature "stage lens": everything is drawn inside a soft circle centred at
# (0.5 W, 0.45 H). Wide beats use the largest circle whose bottom sits on the
# bottom-band line (product can never enter the bottom 15 %); detail beats
# ("frame" set) shrink it to a ringed magnifier around the focus.
LENS_CX, LENS_CY = 0.5, 0.45


def fit_lens_r(W, H, margin=0.05):
    """Largest ringed lens fully inside the frame width (ring never touches the edge)."""
    return (0.5 - margin) * W / H


def wide_lens_r(bottom_empty, bp):
    return 1 - bottom_empty - bp["bottom_margin"] - LENS_CY


def clip_lens(box, lens, W, H):
    if not box:
        return box
    cx, cy, r = lens[0], lens[1], lens[2]
    rx = r * H / W
    return [max(box[0], cx - rx), max(box[1], cy - r), min(box[2], cx + rx), min(box[3], cy + r)]


def lens_need(fbs, W, H):
    """Radius (H fraction) of the lens that holds the focus box corners."""
    d = 0.0
    for x in (fbs[0], fbs[2]):
        for y in (fbs[1], fbs[3]):
            d = max(d, math.hypot((x - LENS_CX) * W, (y - LENS_CY) * H) / H)
    return d


def _key_box(beat, t):
    ks = [[k[0], beat.get("_real_box") if isinstance(k[1], str) else k[1]] + list(k[2:]) for k in beat["cam_keys"]]
    if t is None or t <= ks[0][0]:
        return [float(x) for x in ks[0][1]]
    # same C1 monotone Hermite as the camera (centre + log size), so the
    # focus box the gates see is the one the camera is actually framing
    kk = [(float(k[0]), ((k[1][0] + k[1][2]) / 2, (k[1][1] + k[1][3]) / 2,
                         math.log(max(1e-3, k[1][2] - k[1][0])), math.log(max(1e-3, k[1][3] - k[1][1])))) for k in ks]
    cx, cy, lw, lh = hermite_keys(kk, t)
    w, h = math.exp(lw), math.exp(lh)
    return [cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2]


def hermite_keys(keys, t):
    """keys [(t, (v...))]: C1 cubic through every key (one continuous camera
    move, no stop-start at keys); tangents are clamped to 0 at the ends and
    where a component turns around (no overshoot)."""
    if t <= keys[0][0]:
        return keys[0][1]
    if t >= keys[-1][0]:
        return keys[-1][1]
    n = len(keys)
    def tan(k):
        if k == 0 or k == n - 1:
            return [0.0] * len(keys[k][1])
        out = []
        for c in range(len(keys[k][1])):
            a, b, m = keys[k - 1][1][c], keys[k + 1][1][c], keys[k][1][c]
            if (m - a) * (b - m) <= 0:
                out.append(0.0)
            else:
                # Fritsch-Carlson limit: tangent <= 3x the smaller neighbouring
                # secant, so a long fast segment never overshoots a short slow one
                d0 = (m - a) / (keys[k][0] - keys[k - 1][0])
                d1 = (b - m) / (keys[k + 1][0] - keys[k][0])
                tg = (b - a) / (keys[k + 1][0] - keys[k - 1][0])
                lim = 3.0 * min(abs(d0), abs(d1))
                out.append(max(-lim, min(lim, tg)))
        return out
    for k in range(n - 1):
        t0, t1 = keys[k][0], keys[k + 1][0]
        if t0 <= t < t1:
            h = t1 - t0
            u = (t - t0) / h
            h00, h10, h01, h11 = 2*u**3 - 3*u**2 + 1, u**3 - 2*u**2 + u, -2*u**3 + 3*u**2, u**3 - u**2
            m0, m1 = tan(k), tan(k + 1)
            return tuple(h00 * a + h10 * h * ma + h01 * b + h11 * h * mb
                         for a, b, ma, mb in zip(keys[k][1], keys[k + 1][1], m0, m1))
    return keys[-1][1]


def focus_bbox(scene: Scene, beat, vars_, t=None):
    """Beat focus in world units: camera-key box, explicit "frame" box, else the focus parts' bbox."""
    if beat.get("cam_keys"):
        return _key_box(beat, t)
    if beat.get("frame"):
        return [float(x) for x in beat["frame"]]
    return scene.bbox(beat.get("focus"), vars_)


def frame_pose(scene: Scene, story, beat, bp, vars_, W, H, bottom_empty=0.15, centre_y=0.45):
    ww, wh = scene.world[0], scene.world[0] * H / W
    fb = focus_bbox(scene, beat, vars_)
    pb = scene.bbox(None, vars_)
    pad = float(beat.get("pad", 0.0))
    fb = [fb[0] - pad, fb[1] - pad, fb[2] + pad, fb[3] + pad]
    bw, bh = fb[2] - fb[0], fb[3] - fb[1]
    z = bp["fill_aim"] / max(bw / ww, bh / wh)
    if beat.get("lens", bool(beat.get("frame"))):
        # Detail lens: fill_aim is an upper bound - the focus (at the end of
        # its creep) must fit inside the largest in-frame lens.
        hold = max(0.0, beat["t"][1] - beat["t"][0] - bp["burst_s"])
        hd_max = fit_lens_r(W, H) * H / 1.06 / math.exp(bp["creep_zoom"] * hold)
        s_max = hd_max / (0.5 * math.hypot(bw, bh))
        z = min(z, s_max * ww / W)
    cx = (fb[0] + fb[2]) / 2
    for _ in range(12):
        cy = (fb[1] + fb[3]) / 2 + (0.5 - centre_y) * wh / z + bp["target_lift"] * wh / z
        lim = 1 - bottom_empty - bp["bottom_margin"]
        pbs = box_screen((cx, cy, z), [max(pb[0], fb[0] - ww / z), pb[1], min(pb[2], fb[2] + ww / z), pb[3]],
                         W, H, ww)
        pbs = clip_lens(pbs, (LENS_CX, LENS_CY, wide_lens_r(bottom_empty, bp), 0.0), W, H)
        if pbs[3] > lim:
            cy += (pbs[3] - lim) * wh / z
        fbs = box_screen((cx, cy, z), fb, W, H, ww)
        if fbs[1] >= 0.03 or z < 0.2:
            break
        z *= 0.96  # product too tall to clear the band with the focus framed: frame wider
    return (cx, cy, z)


def burst_pose(a, c, w, F, W, H, ww, u=None):
    """Pose between a and c at ease weight w. Zoom-ins lerp log-zoom with w;
    pull-outs lead the zoom (cubic) so the larger new focus fits by mid-burst.
    The anchor F (new focus centre) moves on a straight screen line."""
    zoom_out = c[2] < a[2]
    wz = 1 - (1 - w) ** 3 if zoom_out else w
    sa = to_screen(a, F, W, H, ww)
    sc = to_screen(c, F, W, H, ww)
    pan = math.hypot(sa[0] - sc[0], (sa[1] - sc[1]) * H / W)   # in screen widths
    # Detail -> detail whip-pan: the anchor leads (cubic) and the zoom bows
    # out a little mid-move, so the next detail is on screen by mid-burst.
    wp = 1 - (1 - w) ** 3 if (zoom_out or pan > 0.5) else w
    bow = min(0.45, 0.2 * pan) if pan > 0.5 else 0.0
    z = math.exp(math.log(a[2]) + (math.log(c[2]) - math.log(a[2])) * wz - bow * math.sin(math.pi * (w if u is None else smootherstep(u))))
    sx, sy = sa[0] + (sc[0] - sa[0]) * wp, sa[1] + (sc[1] - sa[1]) * wp
    s = z * W / ww
    return (F[0] - (sx - 0.5) * W / s, F[1] - (sy - 0.5) * H / s, z)


def _ref_box(scene: Scene, ref, vars_=None):
    """{"parts": [...], "pad": px, "pad_y": px?} -> world box from the CURRENT drawing."""
    if "along" in ref:   # square box centred at fraction u along a part's centreline (e.g. a signal path)
        import numpy as _np
        c, L = scene._center[ref["along"]]
        i = int(_np.searchsorted(L, float(ref["u"]) * L[-1]).clip(0, len(c) - 1))
        h = float(ref.get("size", 150)) / 2
        return [round(c[i][0] - h, 1), round(c[i][1] - h, 1), round(c[i][0] + h, 1), round(c[i][1] + h, 1)]
    # geometry must not depend on the default visibility state (per-beat
    # opacity groups are 0 in the default state)
    bb = scene.bbox(ref["parts"], vars_ or scene.defaults, visible_only=False)
    px, py = float(ref.get("pad", 0)), float(ref.get("pad_y", ref.get("pad", 0)))
    return [round(bb[0] - px, 1), round(bb[1] - py, 1), round(bb[2] + px, 1), round(bb[3] + py, 1)]


def _ref_pt(scene: Scene, ref):
    bb = scene.bbox([ref["part"]], scene.defaults, visible_only=False)
    fx, fy = ref.get("frac", [0.5, 0.5])
    return [round(bb[0] + (bb[2] - bb[0]) * fx, 1), round(bb[1] + (bb[3] - bb[1]) * fy, 1)]


def resolve_refs(story: dict, scene: Scene) -> dict:
    """Story geometry may reference PARTS instead of coordinates (frames,
    camera keys, label anchors, pings), so a re-derived drawing (trace_2d)
    never needs hand-edited numbers. Resolved in place; idempotent."""
    for b in story["beats"]:
        if isinstance(b.get("frame"), dict):
            # keep the named subject parts: gates ask "is this framing a
            # mechanism?" about WHAT the beat frames, not about its box
            b["_frame_parts"] = [p for p in (b["frame"].get("parts") or []) if isinstance(p, str)]
            b["frame"] = _ref_box(scene, b["frame"])
        for k in b.get("cam_keys") or []:
            if isinstance(k[1], dict):
                k[1] = _ref_box(scene, k[1])
        lab = b.get("label")
        if lab and isinstance(lab.get("at"), dict):
            lab["at"] = _ref_pt(scene, lab["at"])
    for pg in story.get("pings") or []:
        if isinstance(pg.get("at"), dict):
            pg["at"] = _ref_pt(scene, pg["at"])
    return story


def plan_story_2d(story: dict, scene: Scene, W: int, H: int, fps: int | None = None, style=None) -> dict:
    resolve_refs(story, scene)
    fps = int(fps or story.get("fps", 30))
    snaps = [(b.get("params") or {}).get("snap_attack_s") for b in story["beats"]]
    snaps = [x for x in snaps if x is not None]
    if snaps:
        story["_snap_attack_s"] = max(snaps)
    dur = float(story.get("duration_s") or story["beats"][-1]["t"][1])
    n = int(round(dur * fps))
    ww = scene.world[0]
    beats = story["beats"]
    scan_s = float(((style or {}).get("scan") or {}).get("dur_s", 0.55))
    bps = [beat_params(story, b) for b in beats]
    op_r = real_open.spec(story)
    # "shots" camera (HS formula, brand/hs_formula.json rules.camera): <= 4
    # shots, each ONE slow single-direction push-in, hard cuts only at shot
    # (beat) boundaries, no scan wipe between shots unless a beat asks.
    shots = (story.get("camera") or {}).get("mode") == "shots"
    if shots:
        # close-ups keep the stage lens (formula camera.lens_constant): no
        # smaller ringed magnifier, a cut changes content, never the mask
        if (story.get("camera") or {}).get("lens_constant", True):
            for b in beats:
                b.setdefault("lens", False)
        for b, bp in zip(beats, bps):
            push = float((b.get("params") or {}).get("push", (story.get("camera") or {}).get("push", 1.06)))
            b["_push"] = push
            bp["burst_s"] = 0.0
            bp["creep_zoom"] = math.log(push) / max(0.5, b["t"][1] - b["t"][0])
            bp["creep_orbit"] = 0.0
    if real_open.ready(op_r) and "hand" not in (story.get("tracks") or {}) and \
            "hand" in scene.by_id:
        # the photo's hand stays as an ivory line through the peel, fades
        # once the reveal settled (formula rules.transition), and returns UNDER
        # the reverse wipe so the loop seam keeps it.  It used to fade in 0.5 s
        # BEFORE the photo came back, which drew the traced hand over the 2D
        # nozzle as a loose scribble for half a second (hs_102 review_1117e);
        # the line now arrives with the covering photo, not before it.
        te = float(op_r.get("t1", 1.0)) + float(op_r.get("scan_s", scan_s))
        hf = float(op_r.get("hand_fade_after_s", 0.45))
        sb = real_open.loop_s(op_r, scan_s)
        story.setdefault("tracks", {})["hand"] = [[0, 1], [te + hf, 1], [te + hf + 0.6, 0],
                                                  [dur - sb, 0], [dur - sb + 0.3, 1], [dur, 1]]
    if real_open.ready(op_r):
        # "opening_real" camera keys frame the photo's real content (world bbox)
        from pathlib import Path as _P
        q = real_open.photo_quad_world(op_r, real_open.photo_size(op_r, _P(__file__).resolve().parents[1]))
        rb = [min(x for x, _ in q), min(y for _, y in q), max(x for x, _ in q), max(y for _, y in q)]
        # the OBJECT in the photo (key anchors, world): focus for the real frames
        ka = [a[1] for a in op_r["anchors"] if (a[3] if len(a) > 3 else "key") == "key"]
        pad = 0.04 * (max(x for x, _ in ka) - min(x for x, _ in ka))
        ob = [min(x for x, _ in ka) - pad, min(y for _, y in ka) - pad, max(x for x, _ in ka) + pad, max(y for _, y in ka) + pad]
        story["_real_obj_box"] = [round(v, 1) for v in ob]
        for b in beats:
            if any(isinstance(k[1], str) for k in b.get("cam_keys") or []):
                b["_real_box"] = story["_real_obj_box"]
            if b.get("frame") == "opening_real":
                b["frame"] = story["_real_obj_box"]
    # Authored pose per beat: framed on the state at its settle point.
    starts = []
    for b, bp in zip(beats, bps):
        ts = b["t"][0] + (bp["burst_s"] if b is not beats[0] else 0.0)
        starts.append(frame_pose(scene, story, b, bp, vars_at(story, min(ts, b["t"][1] - 1e-3)), W, H))
    if shots:
        for bi, (b, bp) in enumerate(zip(beats, bps)):
            if b.get("shot_pose") == "opening_real" and real_open.ready(op_r):
                from pathlib import Path as _P
                pwh = real_open.photo_size(op_r, _P(__file__).resolve().parents[1])
                cx, cy, z = real_open.opening_pose(op_r, pwh, W, H, ww, wide_lens_r(0.15, bp))
                starts[bi] = (cx, cy, z)
    lens_b = []
    for b, bp, p in zip(beats, bps, starts):
        wide = wide_lens_r(0.15, bp)
        if b.get("lens", bool(b.get("frame"))):
            hold_b = b["t"][1] - b["t"][0] - bp["burst_s"]
            pe = (p[0], p[1], p[2] * math.exp(bp["creep_zoom"] * max(0.0, hold_b)))   # creep end: largest focus
            fbs = box_screen(pe, focus_bbox(scene, b, vars_at(story, b["t"][1] - 1e-3)), W, H, ww)
            lens_b.append((min(wide, fit_lens_r(W, H), lens_need(fbs, W, H) * 1.03), 1.0))
        else:
            lens_b.append((wide, 0.0))
    # Continuous-shot beats ("cam_keys": [[t, box, fill?], ...]): one C1 move.
    key_poses = {}
    for bi, (b, bp) in enumerate(zip(beats, bps)):
        if b.get("cam_keys"):
            kp = []
            for k in b["cam_keys"]:
                if k[1] == "opening_real":
                    # first key derived FROM the registered photo (2D fitted to the photo)
                    from pathlib import Path as _P
                    opr = real_open.spec(story)
                    pwh = real_open.photo_size(opr, _P(__file__).resolve().parents[1])
                    cx, cy, z = real_open.opening_pose(opr, pwh, W, H, ww, wide_lens_r(0.15, bp))
                    z *= float(k[2]) if len(k) > 2 else 1.0
                    kp.append((float(k[0]), (cx, cy, math.log(z))))
                    continue
                bpk = {**bp, "fill_aim": float(k[2]) if len(k) > 2 else bp["fill_aim"]}
                cx, cy, z = frame_pose(scene, story, {**b, "frame": k[1], "lens": False, "cam_keys": None}, bpk,
                                       vars_at(story, k[0]), W, H)
                kp.append((float(k[0]), (cx, cy, math.log(z))))
            key_poses[bi] = kp
            starts[bi] = (kp[0][1][0], kp[0][1][1], math.exp(kp[0][1][2]))
            lens_b[bi] = (wide_lens_r(0.15, bp), 0.0)
    # Loop: last beat must creep INTO pose 0.
    lb, lbp = beats[-1], bps[-1]
    hold = lb["t"][1] - lb["t"][0] - lbp["burst_s"]
    p0 = starts[0]
    starts[-1] = (p0[0] - lbp["creep_orbit"] * 4.0 * hold, p0[1], p0[2] / math.exp(lbp["creep_zoom"] * hold))
    if shots:
        lens_b[-1] = lens_b[0]   # the payoff shot ends ON frame 0's framing (loop)

    # Burst anchor = the new focus centre: it travels a straight screen path
    # while zoom changes, so the new focus never leaves the frame mid-burst.
    anchors = []
    for b in beats:
        fb0 = focus_bbox(scene, b, vars_at(story, b["t"][0] + 0.7))
        anchors.append(((fb0[0] + fb0[2]) / 2, (fb0[1] + fb0[3]) / 2))

    def shot_pose(bi, t):
        b = beats[bi]
        u = clamp((t - b["t"][0]) / max(1e-6, b["t"][1] - b["t"][0] - 1.0 / fps), 0.0, 1.0)
        u = 0.5 - 0.5 * math.cos(math.pi * u)      # gentle in/out, still monotone
        if bi == len(beats) - 1:
            u = clamp((t - b["t"][0]) / max(1e-6, b["t"][1] - b["t"][0] - 1.0 / fps), 0.0, 1.0)
            u = math.sin(0.5 * math.pi * u)        # land on pose 0 with zero speed only at the end
        cx, cy, z = starts[bi]
        return (cx, cy, z * math.exp(math.log(b["_push"]) * u))

    def creep_pose(bi, t):
        if shots:
            return shot_pose(bi, t)
        if bi in key_poses:
            cx, cy, lz = hermite_keys(key_poses[bi], t)
            return (cx, cy, math.exp(lz))
        b, bp = beats[bi], bps[bi]
        t0 = b["t"][0] + (bp["burst_s"] if bi > 0 else 0.0)
        dt = max(0.0, t - t0)
        cx, cy, z = starts[bi]
        return (cx + bp["creep_orbit"] * 4.0 * dt, cy, z * math.exp(bp["creep_zoom"] * dt))

    def beat_of(t):
        for i, b in enumerate(beats):
            if b["t"][0] <= t < b["t"][1]:
                return i
        return len(beats) - 1

    # Flow speeds are authored for the widest framing: on-screen particle speed
    # never exceeds that, zoomed beats read as slow motion (a close-up frame 0
    # must not make every other beat strobe).
    z_ref = min(p[2] for p in starts)
    speed_scale = {b["id"]: float((b.get("params") or {}).get("flow_speed", 1.0)) for b in beats}
    frames, flow_d = [], {f["id"]: 0.0 for f in scene.flows}
    op_real = real_open.spec(story)
    for i in range(n):
        t = i / fps
        bi = beat_of(t)
        b, bp = beats[bi], bps[bi]
        t0 = b["t"][0]
        phase, w = "creep", 1.0
        if shots:
            pose = creep_pose(bi, t)
            lens = (LENS_CX, LENS_CY) + lens_b[bi]
            phase = "shot"
        elif bi > 0 and t < t0 + bp["burst_s"]:
            a = creep_pose(bi - 1, t0)
            c = starts[bi]
            ease = bp["ease"]
            zr = max(a[2], c[2]) / min(a[2], c[2])
            # big zooms never snap; pull-outs already lead the zoom (cubic) in
            # burst_pose, so snap on top of that front-loads twice -> lower bar
            if ease == "snap" and (zr > 2.5 or (c[2] < a[2] and zr > 1.8)):
                ease = "smootherstep"
            w = EASES.get(ease, snap_out)((t - t0) / bp["burst_s"])
            pose = burst_pose(a, c, w, anchors[bi], W, H, ww, u=(t - t0) / bp["burst_s"])
            phase = "burst"
            (ra, ga), (rc, gc) = lens_b[bi - 1], lens_b[bi]
            lens = (LENS_CX, LENS_CY, ra + (rc - ra) * w, ga + (gc - ga) * w)
        else:
            pose = creep_pose(bi, t)
            lens = (LENS_CX, LENS_CY) + lens_b[bi]
        v = vars_at(story, t)
        fr = {"i": i, "t": round(t, 4), "beat": bi, "beat_id": b["id"], "phase": phase, "w": round(w, 4),
              "pose": [round(x, 5) for x in pose],
              "cam": {"eye": [pose[0], pose[1], ww / pose[2]], "target": [pose[0], pose[1], 0.0], "fov": 30.0},
              "vars": v}
        if shots and bi > 0 and i == int(math.ceil(t0 * fps - 1e-6)):
            fr["cut"] = True          # hard cut: continuity gates are exempt here
        wipe = b.get("wipe", bi > 0 and not shots)
        if wipe and bi > 0 and t < t0 + scan_s:
            fr["scan"] = round(smootherstep((t - t0) / scan_s), 5)
            fr["vars_prev"] = vars_at(story, t0 - 1e-4)
        if real_open.ready(op_real):
            rw = real_open.wipe_at(op_real, t, float(op_real.get("scan_s", scan_s)), dur)
            if rw is not None:
                fr["real"] = round(rw, 5)
        fr["focus_box"] = box_screen(pose, focus_bbox(scene, b, v, t), W, H, ww)
        pb = scene.bbox(None, v)
        if fr.get("vars_prev"):
            pa = scene.bbox(None, fr["vars_prev"])
            pb = [min(pa[0], pb[0]), min(pa[1], pb[1]), max(pa[2], pb[2]), max(pa[3], pb[3])]
        # ring shows only once the circle is inside the frame (no ring on the edges)
        rf = fit_lens_r(W, H)
        lens = (lens[0], lens[1], lens[2], lens[3] * min(1.0, max(0.0, (rf + 1e-6 - lens[2]) / 0.015 + 1.0)) if lens[2] <= rf + 1e-6 else 0.0)
        fr["lens"] = [round(x, 5) for x in lens]
        fr["product_box"] = clip_lens(box_screen(pose, pb, W, H, ww), lens, W, H)
        if fr.get("real") is not None:
            # the registered photo fills the stage lens: it IS the product there
            rx = lens[2] * H / W
            fr["product_box"] = [round(max(0.0, lens[0] - rx), 5), round(max(0.0, lens[1] - lens[2]), 5),
                                 round(min(1.0, lens[0] + rx), 5), round(min(0.85, lens[1] + lens[2]), 5)]
        # integrate flow travel (world units) with the current rate
        for f in scene.flows:
            rate = float(scene.state(v).get(f.get("rate_var"), 1.0)) if f.get("rate_var") else 1.0
            # world speed / zoom ratio: on-screen particle speed stays the hook's
            # (zoomed beats read as slow motion instead of strobing)
            flow_d[f["id"]] += float(f.get("speed", 300)) * speed_scale[b["id"]] * rate / fps * (z_ref / pose[2])
        fr["flow_d"] = {k: round(x, 3) for k, x in flow_d.items()}
        fr["parts"] = {"state": v, "flow": fr["flow_d"]}
        frames.append(fr)
    # Orphan fragments (a part clipped by the lens down to a loose line, not
    # attached to anything visible) are hidden for the whole beat/shot.
    from .visibility import beat_hide
    bh = beat_hide(scene, frames, W, H)
    for fr in frames:
        if bh.get(fr["beat"]):
            fr["hide"] = bh[fr["beat"]]
    return {"width": W, "height": H, "fps": fps, "n": n, "duration_s": dur, "frames": frames, "beat_hide": bh,
            "mode": "2d", "world": list(scene.world), "beat_poses": [list(p) for p in starts],
            "beat_lens": [list(x) for x in lens_b]}
