"""Module 2 - Camera & Explode.

Pure math, no rendering. ``plan_story`` turns a story + part index into one
pose per frame that the Three.js template replays verbatim, plus the analytic
projections the QC gate reads (so a framing failure is caught before render).

Camera grammar (spec 2026-11-17, ported from GlobeFlip v2 Snap-Burst + Creep;
supersedes the old one-slow-push-in / hard-cut-only / front-default rules):

  * every beat has one key pose, auto-framed so its focus part fills
    ``fill_aim`` (0.50-0.80) of frame width or height
  * at a beat start the camera snaps to that pose in a 0.6-0.8 s burst
    (smootherstep or exponential ease-out), never a 1-frame cut
  * then it holds with micro-creep (slow dolly-in + slight orbit) so no
    stretch of >= 2 s is fully static
  * beat 0 starts on its key pose at 0.0 s (no empty intro), creeping

Explode: per-part offset vectors scaled by a per-beat amount, eased over
``explode_s``. Cutaway: a clipping plane per part that sweeps from fully
closed (0) to half cut (1). Spin: per-beat part rpm about a part axis.
"""
from __future__ import annotations

import math

import numpy as np

BURST_MIN, BURST_MAX = 0.6, 0.8
FILL_MIN, FILL_MAX = 0.50, 0.80
STATIC_MAX_S = 2.0


def smootherstep(x):
    x = min(1.0, max(0.0, x))
    return x * x * x * (x * (6 * x - 15) + 10)


def expo_out(x, k=7.0):
    x = min(1.0, max(0.0, x))
    return (1 - math.exp(-k * x)) / (1 - math.exp(-k))


def snap_out(x, k=5.0, attack=0.2):
    """Snap-Burst ease: exponential ease-out with a smootherstep attack over the
    first ``attack`` of the burst - fast arrival, zero start velocity, so the
    first frame of a burst is never a 1-frame jump."""
    x = min(1.0, max(0.0, x))
    return expo_out(x, k) * smootherstep(min(1.0, x / attack))


EASES = {"smootherstep": smootherstep, "expo_out": expo_out, "snap": snap_out}


def corners(bbox) -> np.ndarray:
    lo, hi = bbox
    return np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], float)


def look_basis(eye, target, up=(0, 0, 1)):
    f = np.asarray(target, float) - np.asarray(eye, float)
    f /= np.linalg.norm(f)
    r = np.cross(f, up)
    if np.linalg.norm(r) < 1e-6:
        r = np.cross(f, (0, 1, 0))
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    return f, r, u


def project(points, eye, target, fov_deg, aspect):
    """World points -> screen (x right, y down) in 0..1 and depth. aspect = W/H."""
    f, r, u = look_basis(eye, target)
    d = np.asarray(points, float) - np.asarray(eye, float)
    z = d @ f
    t = math.tan(math.radians(fov_deg) / 2)
    x = (d @ r) / (z * t * aspect)
    y = (d @ u) / (z * t)
    return np.c_[(x + 1) / 2, (1 - y) / 2], z


def screen_box(bbox, eye, target, fov, aspect):
    s, z = project(corners(bbox), eye, target, fov, aspect)
    if (z <= 1e-6).any():
        return None
    return [float(s[:, 0].min()), float(s[:, 1].min()), float(s[:, 0].max()), float(s[:, 1].max())]


def fill_of(box):
    """Fraction of frame width or height (whichever is larger) the box covers."""
    if not box:
        return 0.0
    return max(box[2] - box[0], box[3] - box[1])


def view_dir(az_deg, el_deg):
    """Unit vector from target to eye. az 0 = front (-Y), +az orbits toward +X."""
    a, e = math.radians(az_deg), math.radians(el_deg)
    return np.array([math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)])


def screen_box_pts(pts, eye, target, fov, aspect):
    s, z = project(pts, eye, target, fov, aspect)
    if (z <= 1e-6).any():
        return None
    return [float(s[:, 0].min()), float(s[:, 1].min()), float(s[:, 0].max()), float(s[:, 1].max())]


def frame_part(bbox, az, el, fill_aim, fov, aspect, centre=(0.5, 0.45), iters=4, pts=None):
    """Key pose: distance by bisection so fill == fill_aim, then shift so the
    projected silhouette centre lands on ``centre`` (screen 0..1). ``pts`` =
    hull sample (tight); falls back to the 8 bbox corners."""
    P = np.asarray(pts, float) if pts is not None else corners(bbox)
    c = (np.asarray(bbox[0], float) + np.asarray(bbox[1], float)) / 2
    target = c.copy()
    v = view_dir(az, el)
    dist = 1.0
    for _ in range(iters):
        lo, hi = 1e-3, 100.0
        for _ in range(60):
            mid = math.sqrt(lo * hi)
            box = screen_box_pts(P, target + v * mid, target, fov, aspect)
            f = fill_of(box) if box else 9.0
            lo, hi = (mid, hi) if f > fill_aim else (lo, mid)
        dist = math.sqrt(lo * hi)
        eye = target + v * dist
        box = screen_box_pts(P, eye, target, fov, aspect)
        bx, by = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        _, r, u = look_basis(eye, target)
        zc = float((c - eye) @ (target - eye) / dist)
        t = math.tan(math.radians(fov) / 2)
        dx = (bx - centre[0]) * 2 * zc * t * aspect
        dy = -(by - centre[1]) * 2 * zc * t
        target = target + r * dx + u * dy
    return {"eye": (target + v * dist).tolist(), "target": target.tolist(), "fov": fov,
            "az": az, "el": el, "dist": dist}


def visible_names(index, beat, thr=0.01):
    """Parts visible once the beat has settled (opacity > thr)."""
    op = beat.get("opacity") or {}
    return [n for n in index["parts"] if float(op.get(n, 1.0)) > thr]


def clear_bottom(index, beat, offs, pose_fn, focus_pts, fill_aim, centre, aspect, hold_s, bp,
                 bottom_empty=0.15, top_min=0.03, fill_floor=0.5, iters=8):
    """Owner rule (2026-11-17): the whole visible product, not only labels,
    stays out of the bottom ``bottom_empty`` band. Checked at the key pose AND
    at the end of the beat's creep (dolly-in grows the silhouette). First lift
    the framing centre (product moves up) while the focus keeps ``top_min``
    headroom; if the product is taller than the clear band, frame wider (fill
    toward ``fill_floor``). Returns (pose, info)."""
    ppts = names_points(index, visible_names(index, beat) or focus_names(index, beat), offs,
                        beat.get("spin") or {}, sweep=True)
    limit = 1.0 - bottom_empty - bp["bottom_margin"]
    cen = list(centre)
    fill = fill_aim
    pose = pose_fn(fill, cen)
    info = {"shift": 0.0, "fill": fill, "bottom": None, "ok": True}
    for _ in range(iters):
        worst, top = 0.0, 1.0
        for ps in (pose, creep(pose, hold_s, bp["creep_zoom"], bp["creep_orbit"])):
            pb = screen_box_pts(ppts, ps["eye"], ps["target"], ps["fov"], aspect)
            fb = screen_box_pts(focus_pts, ps["eye"], ps["target"], ps["fov"], aspect)
            if not pb or not fb:
                return pose, {**info, "ok": False}
            worst, top = max(worst, pb[3]), min(top, fb[1])
        info["bottom"] = round(worst, 4)
        over = worst - limit
        if over <= 1e-3:
            break
        room = top - top_min
        if room > 1e-3:
            cen[1] -= min(over, room)
        else:
            # Product taller than the clear band: frame wider.
            span = worst - top
            fill = max(fill_floor, fill * max(0.8, (limit - top_min) / max(1e-6, span)))
            if fill <= fill_floor + 1e-6 and over > 1e-3 and info.get("at_floor"):
                info["ok"] = False
                break
            info["at_floor"] = fill <= fill_floor + 1e-6
        pose = pose_fn(fill, cen)
    info.update(shift=round(centre[1] - cen[1], 4), fill=round(fill, 4), ok=info["ok"] and info["bottom"] is not None
                and info["bottom"] <= limit + 1e-3)
    return pose, info


def _sph(pose):
    eye, tgt = np.asarray(pose["eye"], float), np.asarray(pose["target"], float)
    d = eye - tgt
    dist = float(np.linalg.norm(d))
    el = math.degrees(math.asin(max(-1, min(1, d[2] / dist))))
    az = math.degrees(math.atan2(d[0], -d[1]))
    return tgt, dist, az, el


def blend(a, b, w, lead=1):
    """Interpolate poses around the target (spherical, log distance) - no
    straight-line eye path through the product."""
    ta, da, aa, ea = _sph(a)
    tb, db, ab, eb = _sph(b)
    dz = ((ab - aa + 180) % 360) - 180
    tgt = ta + (tb - ta) * w
    # Pull-outs lead with distance (frame opens before the target slides) so
    # the incoming wider subject is not clipped mid-burst; push-ins lag.
    wd = 1 - (1 - w) ** (1 + lead) if db > da else w
    dist = math.exp(math.log(da) + (math.log(db) - math.log(da)) * wd)
    az, el = aa + dz * w, ea + (eb - ea) * w
    fov = a["fov"] + (b["fov"] - a["fov"]) * w
    return {"eye": (tgt + view_dir(az, el) * dist).tolist(), "target": tgt.tolist(), "fov": fov}


def creep(pose, dt, zoom_per_s, orbit_deg_s):
    tgt, dist, az, el = _sph(pose)
    dist *= math.exp(-zoom_per_s * dt)
    az += orbit_deg_s * dt
    return {"eye": (tgt + view_dir(az, el) * dist).tolist(), "target": tgt.tolist(), "fov": pose["fov"]}


def _ramp(t, t0, dur, ease=smootherstep):
    if dur <= 0:
        return 1.0 if t >= t0 else 0.0
    return ease((t - t0) / dur)


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def beat_params(story, beat):
    """Effective camera params for a beat (story defaults <- beat <- overrides)."""
    cam = {**(story.get("camera") or {}), **(beat.get("camera") or {})}
    pr = beat.get("params") or {}
    return {
        "fill_aim": clamp(float(pr.get("fill_aim", beat.get("fill", cam.get("fill_aim", 0.68)))), FILL_MIN, FILL_MAX),
        "burst_s": clamp(float(pr.get("burst_s", cam.get("burst_s", 0.7))), BURST_MIN, BURST_MAX),
        "ease": cam.get("ease", "snap"),
        "creep_zoom": clamp(float(pr.get("creep_zoom", cam.get("creep_zoom", 0.018))), 0.004, 0.06),
        "creep_orbit": clamp(float(pr.get("creep_orbit", cam.get("creep_orbit", 1.2))), -4.0, 4.0),
        "target_lift": clamp(float(pr.get("target_lift", 0.0)), -0.1, 0.15),
        "bottom_margin": clamp(float(pr.get("bottom_margin", cam.get("bottom_margin", 0.02))), 0.0, 0.10),
        "az": float(cam.get("az", beat.get("az", 0.0))),
        "el": float(cam.get("el", beat.get("el", 10.0))),
        "fov": float(cam.get("fov", 30.0)),
    }


def part_state_bbox(index, name, off):
    lo, hi = index["parts"][name]["bbox"]
    o = np.asarray(off, float)
    return [(np.asarray(lo) + o).tolist(), (np.asarray(hi) + o).tolist()]


def union_bbox(boxes):
    lo = np.min([b[0] for b in boxes], 0)
    hi = np.max([b[1] for b in boxes], 0)
    return [lo.tolist(), hi.tolist()]


def focus_names(index, beat):
    names = beat.get("focus")
    return [names] if isinstance(names, str) else list(names or index["parts"])


def focus_bbox(index, beat, offsets):
    return union_bbox([part_state_bbox(index, n, offsets.get(n, (0, 0, 0))) for n in focus_names(index, beat)])


def part_points(index, name, off, spin_deg=0.0):
    """Hull sample at its explode offset, spun about the part's vertical axis."""
    info = index["parts"][name]
    P = np.asarray(info.get("hull") or corners(info["bbox"]), float)
    c = np.asarray(info["centre"], float)
    if spin_deg:
        a = math.radians(spin_deg)
        Rz = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
        P = (P - c) @ Rz.T + c
    return P + np.asarray(off, float)


def names_points(index, names, offsets, spins=None, sweep=False):
    """Union point cloud. sweep=True: a spinning part is represented by its
    swept silhouette (every 30 deg), so a key pose holds for any spin angle."""
    out = []
    for n in names:
        if sweep and (spins or {}).get(n):
            for a in range(0, 360, 30):
                out.append(part_points(index, n, offsets.get(n, (0, 0, 0)), a))
        else:
            out.append(part_points(index, n, offsets.get(n, (0, 0, 0)), (spins or {}).get(n, 0.0)))
    return np.vstack(out)


def plan_story(story: dict, index: dict, width: int, height: int, fps: int | None = None) -> dict:
    """Per-frame plan + analytic QC rows."""
    fps = int(fps or story.get("fps", 30))
    aspect = width / height
    beats = story["beats"]
    total = float(story.get("duration_s") or beats[-1]["t"][1])
    n = int(round(total * fps))
    names = list(index["parts"])
    explode_vec = {k: np.asarray(v, float) for k, v in (story.get("explode") or {}).items()}
    explode_s = float(story.get("explode_s", 0.7))
    fade_s = float(story.get("fade_s", 0.45))
    safe = story.get("frame_centre", [0.5, 0.44])
    bottom_empty = float(story.get("bottom_empty", 0.15))

    # Key poses: framed on each beat's focus at that beat's explode state.
    keys = []
    for b in beats:
        bp = beat_params(story, b)
        e = float(b.get("explode", 0))
        offs = {k: (explode_vec.get(k, np.zeros(3)) * e).tolist() for k in names}
        fb = focus_bbox(index, b, offs)
        cen = (safe[0], safe[1] - bp["target_lift"])
        pts = names_points(index, focus_names(index, b), offs, b.get("spin") or {}, sweep=True)
        hold_s = max(0.0, b["t"][1] - b["t"][0] - (0 if not keys else bp["burst_s"]))

        def pose_fn(fill, c, fb=fb, bp=bp, pts=pts):
            return frame_part(fb, bp["az"], bp["el"], fill, bp["fov"], aspect, tuple(c), pts=pts)
        pose, clr = clear_bottom(index, b, offs, pose_fn, pts, bp["fill_aim"], cen, aspect, hold_s, bp,
                                 bottom_empty=bottom_empty)
        keys.append({**pose, "params": bp, "clear_bottom": clr})
    loop = bool(story.get("loop", True)) and len(beats) > 1
    if loop:
        # Seamless loop: the last beat creeps (with the hook's creep) INTO the
        # hook's frame-0 pose, so last frame -> first frame is one creep step.
        hb, lb = keys[0]["params"], keys[-1]["params"]
        hold = beats[-1]["t"][1] - beats[-1]["t"][0] - lb["burst_s"]
        lb.update(creep_zoom=hb["creep_zoom"], creep_orbit=hb["creep_orbit"])
        back = creep(keys[0], -hold, hb["creep_zoom"], hb["creep_orbit"])
        keys[-1] = {**keys[-1], **back, "params": lb}

    def beat_at(t):
        for i, b in enumerate(beats):
            if b["t"][0] <= t < b["t"][1]:
                return i
        return len(beats) - 1

    def val_at(t, key, part, default):
        """Eased per-beat value (explode / cut / opacity) for one part."""
        i = beat_at(t)

        def bval(j):
            b = beats[j]
            if key == "explode":
                return float(b.get("explode", 0))
            if key == "cut":
                return float((b.get("cutaway") or {}).get(part, 0))
            if key == "opacity":
                return float((b.get("opacity") or {}).get(part, 1.0))
            return default
        cur = bval(i)
        if key == "opacity":
            # Fade-ins start with the beat; fade-OUTS lead into the next beat
            # (last fade_s of this beat) so a part on its way out is gone
            # before the burst reframes - it never ghosts into the new frame
            # (e.g. the bottom 15 % band) while the camera moves.
            v = cur
            if i > 0 and bval(i - 1) < cur:
                # Fade-ins wait for half the burst: a part appearing while the
                # camera is still on the old close-up lands outside the new
                # framing (e.g. exploded blades in the bottom band).
                d0 = beats[i]["t"][0] + 0.5 * keys[i]["params"]["burst_s"]
                v = bval(i - 1) + (cur - bval(i - 1)) * _ramp(t, d0, fade_s)
            if i + 1 < len(beats) and bval(i + 1) < cur:
                v = v + (bval(i + 1) - v) * _ramp(t, beats[i]["t"][1] - fade_s, fade_s)
            return v
        if i == 0:
            if key != "cut":
                return cur
            prev = 0.0  # hook: the cutaway opens from 0.0 s (no empty intro)
        else:
            prev = bval(i - 1)
        w = _ramp(t, beats[i]["t"][0], explode_s)
        return prev + (cur - prev) * w

    frames, pose_end_prev, spin = [], None, {k: 0.0 for k in names}
    beat_start_pose = {}
    for fi in range(n):
        t = fi / fps
        i = beat_at(t)
        b, key = beats[i], keys[i]
        bp = key["params"]
        t0 = b["t"][0]
        if i not in beat_start_pose:
            # Pose at the instant before this beat (end of previous beat's creep).
            if i == 0:
                beat_start_pose[i] = key
            else:
                pk, pb = keys[i - 1], beats[i - 1]
                pdt = max(0.0, t0 - (pb["t"][0] + (0 if i - 1 == 0 else pk["params"]["burst_s"])))
                beat_start_pose[i] = creep(pk, pdt, pk["params"]["creep_zoom"], pk["params"]["creep_orbit"])
        burst = 0.0 if i == 0 else bp["burst_s"]
        w = 1.0
        if t < t0 + burst:
            ease = bp["ease"]
            # Big zoom changes (> 2.5x distance) ride the smootherstep branch of
            # the burst formula: an expo snap over a 7x zoom is a 1-frame jump.
            d0 = _sph(beat_start_pose[i])[1]
            if ease == "snap" and max(d0, key["dist"]) / max(1e-9, min(d0, key["dist"])) > 2.5:
                ease = "smootherstep"
            w = EASES.get(ease, snap_out)((t - t0) / burst)
            # Large pull-outs lead harder with distance (cubic) so the wider
            # subject is never clipped from mid-burst on; snaps lead gently.
            # A snap already front-loads the move; adding a distance lead on
            # top of it doubles the first-frames zoom rate (plan jolt), so
            # snaps get no lead and large smootherstep pull-outs a cubic one.
            cam = blend(beat_start_pose[i], key, w, lead=2 if ease == "smootherstep" else 0.0)
            phase = "burst"
        else:
            cam = creep(key, t - t0 - burst, bp["creep_zoom"], bp["creep_orbit"])
            phase = "creep"
        parts = {}
        ex = val_at(t, "explode", None, 0)
        for k in names:
            rpm = float((b.get("spin") or {}).get(k, 0))
            spin[k] += rpm / 60.0 * 360.0 / fps
            parts[k] = {"off": (explode_vec.get(k, np.zeros(3)) * ex).round(6).tolist(),
                        "op": round(val_at(t, "opacity", k, 1.0), 4),
                        "cut": round(val_at(t, "cut", k, 0.0), 4),
                        "spin": round(spin[k] % 360, 3)}
        frames.append({"i": fi, "t": round(t, 4), "beat": i, "beat_id": b["id"], "phase": phase,
                       "w": round(w, 4),
                       "cam": {k: (np.round(v, 6).tolist() if k != "fov" else round(v, 4)) for k, v in cam.items()},
                       "parts": parts})
    if loop:
        _align_spin_loop(story, beats, frames, fps)
    # Analytic projections after the final spin angles are known.
    for f in frames:
        b, cam, parts = beats[f["beat"]], f["cam"], f["parts"]
        offs = {k: parts[k]["off"] for k in names}
        spins = {k: parts[k]["spin"] for k in names}
        vis = [k for k in names if parts[k]["op"] > 0.01]  # same threshold the template hides at
        fpts = names_points(index, focus_names(index, b), offs, spins)
        ppts = names_points(index, vis or focus_names(index, b), offs, spins)
        f["focus_box"] = screen_box_pts(fpts, cam["eye"], cam["target"], cam["fov"], aspect)
        f["product_box"] = screen_box_pts(ppts, cam["eye"], cam["target"], cam["fov"], aspect)
    return {"format": "hs_plan_v1", "loop": loop, "width": width, "height": height, "fps": fps, "frames": frames,
            "keys": [{k: v for k, v in kk.items()} for kk in keys], "n": n, "duration_s": total}


def _align_spin_loop(story, beats, frames, fps):
    """Spread a spin correction over the last beat so the virtual frame after
    the last one equals frame 0 modulo the part's rotational symmetry."""
    sym = story.get("spin_symmetry") or {}
    lb0 = beats[-1]["t"][0]
    idx = [k for k, f in enumerate(frames) if f["t"] >= lb0]
    if not idx:
        return
    for name in frames[0]["parts"]:
        r0 = float((beats[0].get("spin") or {}).get(name, 0))
        rl = float((beats[-1].get("spin") or {}).get(name, 0))
        if not r0 and not rl:
            continue
        P = float(sym.get(name, 360.0))
        # unwrapped angles
        ang, acc, prev = [], 0.0, None
        for f in frames:
            a = f["parts"][name]["spin"]
            if prev is not None:
                d = (a - prev) % 360.0
                acc += d
            ang.append(acc)
            prev = a
        step_next = r0 / 60.0 * 360.0 / fps
        virt = ang[-1] + step_next
        r = (virt - ang[0]) % P
        corr = -r if r <= P / 2 else P - r
        m = len(idx)
        base0 = frames[0]["parts"][name]["spin"]
        for j, k in enumerate(idx):
            frames[k]["parts"][name]["spin"] = round((base0 + ang[k] + corr * (j + 1) / m) % 360.0, 3)
        for k in range(idx[0]):
            frames[k]["parts"][name]["spin"] = round((base0 + ang[k]) % 360.0, 3)


def static_runs(frames, fps, eps=1e-5):
    """Longest run (s) where the camera pose and every part state are unchanged."""
    best = run = 0
    prev = None
    for f in frames:
        sig = (tuple(f["cam"]["eye"]), tuple(f["cam"]["target"]),
               tuple((k, tuple(v["off"]), v["op"], v["cut"], v["spin"]) for k, v in sorted(f["parts"].items())))
        if prev is not None and all(abs(a - b) < eps for a, b in zip(sig[0] + sig[1], prev[0] + prev[1])) and sig[2] == prev[2]:
            run += 1
            best = max(best, run)
        else:
            run = 0
        prev = sig
    return best / fps
