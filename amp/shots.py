"""Resolve storyboard visuals of type `shot` (shotlib three.js templates) and `parallax` (still -> 2.5D move)
into cached frame directories, then rewrite them as `footage` so visuals.py needs no changes.
Cache key = template + params + seconds + size/fps + shotlib code version -> unchanged shots are free on re-runs/other episodes.
CLI: python3 -m amp.shots storyboards/x.json   (renders/caches only, prints JSON summary)"""
import hashlib, json, math, os, re, subprocess, sys, time
from pathlib import Path
from .config import ROOT, NICE

SHOTLIB = ROOT / "shotlib"; CACHE = ROOT / "cache"
CPUS = os.environ.get("AMP_CPUS", "0-2")          # pin Chrome to 3 cores; nice 19 yields to Shorts Manager

def _code_version(template):
    """Hash of the template + every shotlib module it imports (recursively) + the always-loaded page/stage/runner.
    Editing an unrelated core file does not invalidate other templates' caches."""
    import re
    seen, stack = set(), [SHOTLIB / "templates" / f"{template}.js", SHOTLIB / "core" / "page.js", SHOTLIB / "core" / "stage.js"]
    while stack:
        f = stack.pop().resolve()
        if f in seen or not f.exists(): continue
        seen.add(f)
        for m in re.findall(r"from\s+['\"](\.{1,2}/[^'\"]+)['\"]", f.read_text()): stack.append(f.parent / m)
    h = hashlib.sha1()   # runner.mjs excluded: it does not change pixels
    for f in sorted(seen) + [SHOTLIB / "stage.html"]: h.update(f.name.encode()); h.update(f.read_bytes())
    return h.hexdigest()[:10]

CREAM = [0.957, 0.937, 0.894]          # #F4EFE4
SHADOW_TINT = [196 / 255, 187 / 255, 174 / 255]  # #C4BBAE

def _walk(sb):
    for si, sc in enumerate(sb["scenes"]):
        v = sc["visual"]
        if v.get("type") == "sequence":
            for k, x in enumerate(v["shots"]): yield sc, si, v["shots"], k, x
        else: yield sc, si, sc, "visual", v

def _vsub(a, b):
    return [a[i] - b[i] for i in range(3)]

def _vadd(a, b):
    return [a[i] + b[i] for i in range(3)]

def _vmul(a, s):
    return [a[i] * s for i in range(3)]

def _vdist(a, b):
    return math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(3)))


def _clamp_explode(params, max_len=4.0):
    """Keep exploded parts near home so nothing flies off as a stray orb."""
    parts = params.get("parts")
    if not parts:
        return
    out = []
    for part in parts:
        part = dict(part)
        ex = part.get("explode")
        if ex and len(ex) >= 3:
            L = math.sqrt(sum(float(v) ** 2 for v in ex[:3]))
            if L > max_len:
                s = max_len / L
                part["explode"] = [round(float(v) * s, 4) for v in ex[:3]]
        out.append(part)
    params["parts"] = out


def _hook_push_from_frame_zero(params):
    """If the first camera keys are a static hold, start wider so frame 0 already moves in."""
    cam = params.get("camera") or {}
    keys = list(cam.get("keys") or [])
    if len(keys) < 2:
        return
    k0, k1 = keys[0], keys[1]
    if _vdist(k0[1], k1[1]) > 0.15:
        return
    look = list(k0[2])
    rel = _vsub(k0[1], look)
    keys[0] = [k0[0], _vadd(look, _vmul(rel, 1.12)), look]
    # Keep the loop pose in sync: last key must match the (widened) first key.
    if abs(float(keys[-1][0]) - 1.0) < 1e-6:
        keys[-1] = [keys[-1][0], keys[0][1], keys[0][2]]
    cam = dict(cam)
    cam["keys"] = keys
    cam["ease"] = "sine"
    params["camera"] = cam


def _callout_targets(params):
    """Internal parts to cut to — skip shells so callouts show the mechanism."""
    skip = re.compile(
        r"(barrel|caseback|case|housing|body|paint|wood|crystal|tape|"
        r"cap|shell|cover|bezel|rim|temple|bridge|finger|plug)",
        re.I,
    )
    out = []
    for part in params.get("parts") or []:
        if not part.get("pos"):
            continue
        if skip.search(part.get("name") or ""):
            continue
        out.append(part)
    return out


def _callout_pose(part, i):
    look = [float(v) for v in part["pos"]]
    ex = part.get("explode") or [0, 0, 0]
    look = [look[j] + float(ex[j]) * 0.35 for j in range(3)]
    # Medium alternate angle of the whole assembly, inset from the frame edges.
    look = [look[j] * 0.25 for j in range(3)]
    look[2] = look[2] * 0.4 + 0.35
    side = 6.6 if i % 2 == 0 else -6.6
    pos = [look[0] + side, look[1] - 28.5, look[2] + 6.0]
    return pos, look


def _enrich_camera_rhythm(params, gap_s=1.55):
    """No-op: within-beat orbit/callout cuts made the camera swing back and forth.

    Angle changes and the single optional push-in are handled in assembly.js
    (applyBeatCamera / applyBeatPush) from focus_parts beat boundaries.
    """
    return
    # original body kept below for reference but unreachable
    cam = dict(params.get("camera") or {})
    keys = [list(k) for k in (cam.get("keys") or [])]
    if len(keys) < 2:
        return
    T = float(params.get("master_seconds") or 30.0) or 30.0
    max_gap = gap_s / T
    targets = _callout_targets(params)
    intro_end = float((params.get("intro") or {}).get("end") or 0.0)
    # do not cut during the hook or the loop-back hero (last ~20% of the master)
    hold_lo, hold_hi = intro_end, 0.91
    new = [keys[0]]
    callout_i = 0
    for prev, nxt in zip(keys, keys[1:]):
        gap = float(nxt[0]) - float(prev[0])
        in_hold = float(prev[0]) >= hold_lo - 0.01 and float(nxt[0]) <= hold_hi + 0.01
        if in_hold and gap > max_gap + 1e-6:
            n = max(2, int(math.ceil(gap / max_gap)))
            for i in range(1, n):
                u = i / n
                t = float(prev[0]) + gap * u
                base_pos = [prev[1][j] + (nxt[1][j] - prev[1][j]) * u for j in range(3)]
                base_look = [prev[2][j] + (nxt[2][j] - prev[2][j]) * u for j in range(3)]
                # odd steps: hard cut to a close-up of the next internal part
                if targets and i % 2 == 1:
                    pos, look = _callout_pose(targets[callout_i % len(targets)], callout_i)
                    callout_i += 1
                    new.append([round(t - 0.0008, 5),
                                [round(v, 4) for v in base_pos],
                                [round(v, 4) for v in base_look]])
                    new.append([round(t, 5),
                                [round(v, 4) for v in pos],
                                [round(v, 4) for v in look]])
                else:
                    new.append([round(t, 5),
                                [round(v, 4) for v in base_pos],
                                [round(v, 4) for v in base_look]])
        new.append(nxt)
    cam["keys"] = new
    cam["ease"] = "sine"
    params["camera"] = cam



_GENERIC_LABELS = {
    "hold", "hook", "latch", "loop", "overview", "reveal", "spread", "glow",
    "wide", "pack", "turn", "close", "runaway", "heat", "explode",
    "reassemble", "reassembled", "the", "a", "an", "of", "in", "on", "to",
}


def _timed_focus_parts(spec):
    """Parse authored [[u, names], ...] focus_parts into (u, names) pairs."""
    if not (isinstance(spec, list) and spec and not isinstance(spec[0], str)):
        return []
    out = []
    for k in spec:
        if isinstance(k, (list, tuple)) and k:
            out.append((float(k[0]), k[1] if len(k) > 1 else None))
        elif isinstance(k, dict):
            tu = k.get("u", k.get("u0"))
            if tu is not None:
                out.append((float(tu), k.get("parts")))
    return out


def match_focus_parts(label, part_names):
    """Map a scene label like pcm_hold / cell_close onto object part names."""
    import re
    tokens = re.findall(r"[a-z0-9]+", (label or "").lower())
    stems = []
    for t in tokens:
        if t in _GENERIC_LABELS:
            continue
        stems.append(t)
        if t.endswith("s") and len(t) > 3:
            stems.append(t[:-1])
    found = []
    for n in part_names:
        nl = (n or "").lower()
        if not nl:
            continue
        for t in stems:
            if nl == t or nl.startswith(t) or (t.startswith(nl) and len(nl) >= 3):
                found.append(n)
                break
    if not found:
        blob = (label or "").lower()
        if any(k in blob for k in ("runaway", "glow", "heat", "cell")):
            found = [n for n in part_names if (n or "").lower().startswith("cell")]
    return found


def ensure_focus_parts(params, sb):
    """Make sure params.focus_parts has a beat at every storyboard scene window.

    Committed object JSONs often have no focus_parts, which collapsed the
    camera plan to a single front beat — so every full-episode shot used the
    hook angle even when a stills run (with local dirty objects) planned
    top/side/3-4. Scene labels map onto part names; an authored object key
    wins when its u falls inside that scene's window.
    """
    if not sb:
        return params
    part_names = [p.get("name") for p in (params.get("parts") or []) if p.get("name")]
    authored = _timed_focus_parts(params.get("focus_parts"))
    beats = []
    for sc in sb.get("scenes") or []:
        v = sc.get("visual") or {}
        raw = v.get("params") or {}
        win = raw.get("window")
        if not (isinstance(win, (list, tuple)) and len(win) >= 1):
            continue
        u0 = float(win[0])
        u1 = float(win[1]) if len(win) > 1 else u0 + 1e-4
        names = None
        for tu, nm in authored:
            if u0 - 1e-4 <= tu < u1 - 1e-6:
                names = nm
                break
        if names is None:
            names = match_focus_parts(v.get("label") or "", part_names) or None
        label = v.get("label") or sc.get("id") or ""
        beats.append([round(u0, 5), names, label])
    if not beats:
        return params
    if beats[0][0] > 1e-6:
        beats.insert(0, [0.0, None])
    params["focus_parts"] = beats
    clamp_actions_to_beats(params)
    return params


def _key_u(k):
    try:
        return float(k[0]) if isinstance(k, (list, tuple)) and k else None
    except (TypeError, ValueError):
        return None


def _key_val(k):
    return k[1] if isinstance(k, (list, tuple)) and len(k) > 1 else None


def _vals_close(a, b):
    if a is None or b is None:
        return a == b
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            return False
        try:
            return all(abs(float(x) - float(y)) < 1e-6 for x, y in zip(a, b))
        except (TypeError, ValueError):
            return list(a) == list(b)
    try:
        return abs(float(a) - float(b)) < 1e-6
    except (TypeError, ValueError):
        return a == b


def _beat_windows(params):
    timed = _timed_focus_parts(params.get("focus_parts"))
    if not timed:
        return []
    wins = []
    for i, (u0, names) in enumerate(timed):
        u1 = timed[i + 1][0] if i + 1 < len(timed) else 1.0
        wins.append((float(u0), float(u1), names))
    return wins


def _owning_beat(u_mid, wins):
    for u0, u1, names in wins:
        if u0 - 1e-9 <= u_mid < u1 - 1e-9:
            return (u0, u1, names)
    if wins and u_mid >= wins[-1][1] - 1e-9:
        return wins[-1]
    return None


def _part_in_focus(name, names):
    if not name or not isinstance(names, list):
        return False
    nl = str(name).lower()
    for n in names:
        fl = str(n or "").lower()
        if not fl:
            continue
        if nl == fl or nl.startswith(fl) or (fl.startswith(nl) and len(nl) >= 3):
            return True
    return False


def clamp_actions_to_beats(params):
    """A part-state track cannot outlive the beat that owns its active keys.

    Each move/scale/emit/alpha track is assigned to the beat covering the
    midpoint of its non-rest keys. Keys before that beat u0 or after u1 are
    dropped and the rest value is forced at both u0 and u1 so a heat ramp
    cannot pre-warm the previous shot's last frame or this shot's cut. Scale/move/emit on parts that are not
    the owning beat named focus are neutralized (a leftover tray pulse
    must not animate during a cells hold).
    """
    wins = _beat_windows(params)
    actions = params.get("actions")
    if not wins or not isinstance(actions, list):
        return params
    out = []
    for act in actions:
        if not isinstance(act, dict):
            out.append(act)
            continue
        a = dict(act)
        parts = list(a.get("parts") or [])
        for key in ("move", "scale", "emit", "alpha"):
            track = a.get(key)
            if not (isinstance(track, list) and track):
                continue
            rest = _key_val(track[0])
            active_us = []
            for k in track:
                u = _key_u(k)
                if u is None:
                    continue
                if not _vals_close(_key_val(k), rest):
                    active_us.append(u)
            if not active_us:
                continue
            owned = _owning_beat(0.5 * (min(active_us) + max(active_us)), wins)
            if not owned:
                continue
            u0, u1, names = owned
            if key in ("move", "scale", "emit") and isinstance(names, list) and names:
                if parts and not any(_part_in_focus(n, names) for n in parts):
                    a[key] = [[0.0, rest], [1.0, rest]]
                    continue
            new_track = []
            for k in track:
                u = _key_u(k)
                if u is None:
                    continue
                if u < u0 - 1e-9:
                    continue
                if u > u1 + 1e-9:
                    continue
                new_track.append(k if isinstance(k, list) else list(k))
            # The beat starts at rest so the previous shot's last frame
            # and this shot's first frame match (no pre-warm at the cut).
            if new_track and abs((_key_u(new_track[0]) or 0) - u0) <= 1e-6:
                new_track[0] = [round(float(u0), 5), rest]
            else:
                new_track.insert(0, [round(float(u0), 5), rest])
            if abs(u0) > 1e-6 and abs((_key_u(new_track[0]) or 0)) > 1e-6:
                new_track.insert(0, [0.0, rest])
            if (
                not new_track
                or abs((_key_u(new_track[-1]) or 0) - u1) > 1e-6
                or not _vals_close(_key_val(new_track[-1]), rest)
            ):
                new_track.append([round(float(u1), 5), rest])
            if abs((_key_u(new_track[-1]) or 0) - 1.0) > 1e-6:
                new_track.append([1.0, rest])
            a[key] = new_track
        out.append(a)
    params["actions"] = out
    return params


def apply_house_look(params, scene, idx, visual, raw_params, sb):
    """Benchmark defaults on every assembly shot Routinizer renders via amp.make_episode.

    1. Even cream void (no floor disk / horizon). No default bloom (it greys cream).
    2. No camera shake; clearer ghost shell; explode travel clamped so parts stay anchored.
    3. Hook motion starts at frame 0 (push-in + in-use action). Explode still starts by 1.5 s.
    4. Camera is static within a beat, or one slow one-way push-in; angles change only at beat
       boundaries and only when the new view shows the focus parts more clearly.
    5. Last frame stays first (u=0 == u=1).
    Explicit storyboard params.window / timeline.ghost=false / push_in=false win.
    """
    params = dict(params)
    params["shot_label"] = visual.get("label") or scene.get("id") or ""
    cap = scene.get("caption") or ""
    if cap:
        params["caption"] = cap
    ensure_focus_parts(params, sb)
    params["bg"] = list(CREAM)  # house void; do not keep an object's older cream
    if params.get("floor"):
        params["floor"] = False
    if params.get("contact_shadow"):
        cs = dict(params["contact_shadow"])
        # Keep an author-chosen darker tint so white bricks separate from cream.
        if not cs.get("keep_color"):
            cs["color"] = list(SHADOW_TINT)
        cap = 0.32 if cs.get("keep_color") else 0.18
        cs["opacity"] = min(cap, max(0.12, float(cs["opacity"]) if cs.get("opacity") is not None else 0.15))
        params["contact_shadow"] = cs
    tl = dict(params.get("timeline") or {})
    tl["shake"] = 0
    tl["float"] = 0  # no bobbing: exploded parts keep a readable layout
    tl.setdefault("ghost", True)
    tl.setdefault("ghost_scale", 0.35)
    tl.setdefault("alive", True)
    if "ghost_alpha0" not in (raw_params.get("timeline") or {}):
        tl["ghost_alpha0"] = 0.30
    params["timeline"] = tl
    # Reserve the caption band: lift the subject and pull back so a long
    # object (a pen) can extend behind the caption while the focus stays
    # in roughly y 300-1250 and still fills ~60-80% of the frame height.
    if "view_offset" not in raw_params:
        params["view_offset"] = max(float(params.get("view_offset") or 0), 0.14)
    if "frame_dolly" not in raw_params:
        params.setdefault("frame_dolly", 1.0)
    st = dict(params.get("stage") or {})
    if "bloom" not in st:
        st["bloom"] = False
    params["stage"] = st
    T = float(params.get("master_seconds") or 30.0) or 30.0
    expl = scene.get("explode_starts_s", sb.get("explode_starts_s"))
    I = dict(params["intro"]) if params.get("intro") else None
    start_s = (I["start"] * T) if I and "start" in I else None
    keep_start = bool((I or {}).get("keep_start"))
    if expl is not None:
        expl = float(expl)
        # Delay a too-early burst so the first second can play the in-use action,
        # or pull in a burst that would start after 1.5 s.
        if (not keep_start) and (start_s is None or start_s > 1.5 + 1e-6 or start_s < 0.85):
            new_start = min(max(expl, 0.8), 1.5)
            params["intro"] = {"start": new_start / T, "end": min(1.0, (new_start + 0.9) / T),
                               "stagger": (I or {}).get("stagger", 0.3)}
    elif I is None:
        params["intro"] = {"start": 1.2 / T, "end": min(1.0, 2.1 / T), "stagger": 0.3}
    params.setdefault("push_in_start_s", 0.0)
    params.setdefault("push_in_end_s", 1.6)
    if "window" not in raw_params and (idx == 0 or scene.get("action")):
        sec = float(visual.get("seconds") or 3.0)
        params["window"] = [0.0, min(1.0, sec / T)]
    cue = scene.get("scale_cue") or visual.get("scale_cue")
    n_scenes = len(sb.get("scenes") or [])
    is_scale = cue in {"coin", "hand"}
    is_hero = (idx == 0 or idx == n_scenes - 1) and not is_scale
    if is_hero:
        params["hero_view"] = True
        params.setdefault("hero_yaw", 28)
        params.setdefault("hero_dolly", 1.22)
        params.setdefault("hero_look_down", 1.05)
        params.setdefault("hero_tilt", 14)
        if "view_offset" not in raw_params:
            params["view_offset"] = 0.15
    if cue in {"coin", "hand"}:
        extras = list(params.get("extras") or [])
        if not any((e or {}).get("type") == cue for e in extras):
            if cue == "coin":
                ball_r = 0.095
                for part in params.get("parts") or []:
                    if (part.get("name") or "") != "tip":
                        continue
                    for sbp in part.get("sub") or []:
                        geo = sbp.get("geo") or {}
                        if geo.get("type") == "sphere" and geo.get("r"):
                            ball_r = float(geo["r"])
                # Model ball diameter (0.19 wu) = 0.7 mm; a 24 mm coin → r ≈ 3.26 wu.
                coin_r = (24.0 / 2.0) / 0.7 * (2.0 * ball_r)
                extras.append({
                    "type": "coin",
                    "pos": [2.8, 0.2, 0.0],
                    "color": [0.56, 0.57, 0.59],
                    "rim_color": [0.48, 0.49, 0.51],
                    "field_color": [0.52, 0.53, 0.55],
                    "r": round(coin_r, 3),
                    "h": round((1.85 / 0.7) * (2.0 * ball_r), 3),  # ~1.85 mm coin thickness
                    "reeds": 110,
                })
            else:
                extras.append({"type": cue})
        params["extras"] = extras
        params["scale_view"] = True
        params["explode_layout"] = "axis"
        params.setdefault("explode_gap", 0.90)
        params.setdefault("scale_fill", 0.45)
        params.setdefault("scale_yaw", 28)
        params.setdefault("scale_coin_tilt", 55)
        tl["ghost_scale"] = 1.0
        params["timeline"] = tl
        if "view_offset" not in raw_params:
            params["view_offset"] = 0.07
        params["frame_dolly"] = 1.0
        params["hero_view"] = False
    mb_win = []
    if params.get("intro"):
        mb_win.append([params["intro"]["start"], params["intro"]["end"]])
    if params.get("outro"):
        mb_win.append([params["outro"]["start"], params["outro"]["end"]])
    if mb_win:
        params.setdefault("motion_blur", {"shutter": 0.33, "samples": 3})
        params["motion_blur_windows"] = mb_win
    _clamp_explode(params)
    _hook_push_from_frame_zero(params)
    _enrich_camera_rhythm(params)
    from .direction import apply_direction
    apply_direction(params)
    return params

def _key(d): return hashlib.sha1(json.dumps(d, sort_keys=True).encode()).hexdigest()[:12]

def resolve(sb, log=print, stills_only=False):
    d = sb.get("shot_defaults", {}); W, H, FPS = d.get("width", 1080), d.get("height", 1920), d.get("fps", 30)
    jobs, rep, t0 = [], {"shots": [], "cache_hits": 0, "rendered": 0, "stills_only": bool(stills_only)}, time.time()
    todo = []
    for scene, si, owner, slot, v in list(_walk(sb)):
        if v.get("type") == "shot":
            raw_params = dict(v.get("params") or {})
            if v.get("object"):   # reusable object/scene JSON (e.g. shotlib/objects/<name>.json for `assembly`); inline params override
                v["params"] = {**json.loads((SHOTLIB / "objects" / f"{v['object']}.json").read_text()), **raw_params}
            if (v.get("template") or "") in {"assembly", "direction"} or v.get("object"):
                v["params"] = apply_house_look(v.get("params") or {}, scene, si, v, raw_params, sb)
            spec = {"template": v["template"], "params": v.get("params", {}), "seconds": v.get("seconds", 3.0), "width": v.get("width", W), "height": v.get("height", H), "fps": v.get("fps", FPS)}
            if stills_only:
                spec["sample_us"] = [0.0, 0.5, 1.0]
            spec["version"] = _code_version(v["template"])
            cache_root = CACHE / ("prerender" if stills_only else "shots")
            out = cache_root / f"{v['template']}_{_key(spec)}"
            hit = (out / "shot.json").exists() and json.loads((out / "shot.json").read_text())["timing"].get("ok")
            if not hit and not any(j["out"] == str(out) for j in jobs): jobs.append({**spec, "out": str(out)})
            todo.append((owner, slot, v, out, spec["fps"], hit))
        elif v.get("type") == "parallax":
            from . import parallax
            out, hit, info = parallax.render_cached(v, W, H, FPS, CACHE / "parallax")
            todo.append((owner, slot, v, out, FPS, hit)); rep.setdefault("parallax", []).append(info)
    if jobs:
        jf = CACHE / "jobs.json"; jf.parent.mkdir(parents=True, exist_ok=True); jf.write_text(json.dumps(jobs))
        cmd = NICE + (["taskset", "-c", CPUS] if CPUS else []) + ["node", str(SHOTLIB / "runner.mjs"), str(jf)]
        p = subprocess.run(cmd, capture_output=True, text=True, cwd=SHOTLIB)
        lines = [json.loads(l) for l in p.stdout.splitlines() if l.startswith("{")]
        bad = [l for l in lines if not l.get("summary") and not l.get("ok")]
        if p.returncode or bad: raise RuntimeError(f"shot render failed rc={p.returncode}: {bad or p.stderr[-800:]}")
        rep["runner"] = [l for l in lines if not l.get("summary")]
    pen_on = sb.get("look") == "pen"
    if pen_on:
        from . import pen
        from .config import W as OW, H as OH
        rep["pen"] = {"shots": 0, "hits": 0, "seconds": 0.0, "frames": 0}
    for owner, slot, v, out, fps, hit in todo:
        if pen_on:   # look "pen": swap rendered frames for pen-ink frames (cached separately; the 3D render cache is reused)
            src_plan = out / "camera_plan.json"
            pw = v.get("width", W) or W
            ph = v.get("height", H) or H
            pout, phit, pdt = pen.cached(out, CACHE / "pen", pw, ph, params=({"style": sb["pen_style"]} if sb.get("pen_style") else {}) | (v.get("pen") or {}) or None)
            rep["pen"]["shots"] += 1; rep["pen"]["hits"] += int(phit); rep["pen"]["seconds"] += pdt
            if not phit: rep["pen"]["frames"] += json.loads((pout / "pen.json").read_text())["frames"]
            if src_plan.exists():
                import shutil
                shutil.copy2(src_plan, pout / "camera_plan.json")
            src_glb = out / "assembly_hook.glb"
            if src_glb.exists():
                import shutil
                dest_glb = pout / "assembly_hook.glb"
                if not dest_glb.exists():
                    try:
                        dest_glb.symlink_to(src_glb.resolve())
                    except OSError:
                        shutil.copy2(src_glb, dest_glb)
            out = pout
        nv = {"type": "footage", "frames": str(out), "src_fps": fps, "fit": v.get("fit", True), "label": v.get("label", out.name)}
        for k in ("cue", "key", "offset", "speed"):
            if k in v: nv[k] = v[k]
        nv["_from"] = {"type": v["type"], "template": v.get("template"), "cache": out.name, "hit": bool(hit),
                       "object": v.get("object"), "window": (v.get("params") or {}).get("window")}   # kept for sfx at_master mapping
        owner[slot] = nv
        rep["shots"].append({"label": nv["label"], "type": v["type"], "template": v.get("template"), "cache": out.name, "hit": bool(hit)})
        rep["cache_hits" if hit else "rendered"] += 1
    rep["wall_s"] = round(time.time() - t0, 2)
    return rep

if __name__ == "__main__":
    from . import storyboard
    sb = storyboard.load(sys.argv[1]); r = resolve(sb); r.pop("runner", None); print(json.dumps(r, indent=1))
