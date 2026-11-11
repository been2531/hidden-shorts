"""Hybrid hook: Blender still + 2D push-in for the first assembled scene.

Video stays on the Three.js engine. Blender is used only for the hook shot
and a thumbnail draft, under a hard wall-clock budget (default 180 s, 2
threads, nice -n 10). Over budget or any failure falls back to the Three.js
hook already in the cache. The draft thumbnail is a local file only — this
module never calls YouTube or ytupload.set_thumbnail.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from PIL import Image

from tools.frame_check import (
    CREAM,
    ENCODED_FILL_MIN,
    hook_cut_issues,
    hook_realism_issues,
    safe_box_fill,
    solid_focus_stats,
    thumbnail_issues,
)

ROOT = Path(__file__).resolve().parents[1]
SHOTLIB = ROOT / "shotlib"
CACHE = ROOT / "cache" / "blender_hook"
RENDER_SCRIPT = Path(__file__).resolve().parent / "blender_hook_render.py"
BUDGET_S = 180
THREADS = 2
SAMPLES = 24
CAM_PUSH = 0.12
HOOK_VERSION = "17"
CAPTION_TOP = 1282 / 1920
PACK_HEIGHT_FILL = 0.725
CREAM_F = (CREAM[0] / 255.0, CREAM[1] / 255.0, CREAM[2] / 255.0)
SHELL_HINTS = ("housing", "shell", "case", "body", "cover", "enclosure")


def find_blender():
    candidates = [
        os.environ.get("BLENDER"),
        "/tmp/blender-dist/opt/blender-4.2.8-linux-x64/blender",
        str(ROOT / "cache/blender/blender-4.2.8-linux-x64/blender"),
        shutil.which("blender"),
    ]
    for c in candidates:
        if c and Path(c).is_file() and os.access(c, os.X_OK):
            return c
    return None


def find_hdri():
    for c in (
        ROOT / "cache/blender/studio.hdr",
        Path("/tmp/compare_blender/studio.hdr"),
        Path("/tmp/hdr/studio.hdr"),
    ):
        if c.is_file():
            return str(c)
    return ""


def _jpgs(folder):
    return sorted(Path(folder).glob("*.jpg")) if folder and Path(folder).is_dir() else []


def find_assembly_gltf(hook_dir):
    """Locate the Three.js-exported assembly GLB, even when pen-look remapped frames."""
    candidates = []
    if hook_dir:
        d = Path(hook_dir)
        candidates.append(d / "assembly_hook.glb")
        name = d.name
        # pen caches look like assembly_<12hex>_<style>_<wxh>
        parts = name.split("_")
        if len(parts) >= 2 and parts[0] == "assembly":
            shot_id = f"{parts[0]}_{parts[1]}"
            for root in (ROOT / "cache" / "shots", ROOT / "cache" / "prerender"):
                candidates.append(root / shot_id / "assembly_hook.glb")
    seen = set()
    for cand in candidates:
        key = str(cand)
        if key in seen:
            continue
        seen.add(key)
        if cand.is_file():
            return cand
    return None


def _hook_and_next(sb):
    scenes = list(sb.get("scenes") or [])
    if not scenes:
        return None, None
    return scenes[0], (scenes[1] if len(scenes) > 1 else None)


def outer_parts(parts):
    """Assembled opaque shell group: parts that share the housing explode vector."""
    parts = list(parts or [])
    shell = next(
        (p for p in parts if any(h in str(p.get("name") or "").lower() for h in SHELL_HINTS)),
        None,
    )
    if not shell:
        return [p for p in parts if not p.get("ghost")]
    exp = list(shell.get("explode") or [0, 0, 0])

    def same(p):
        e = list(p.get("explode") or [0, 0, 0])
        return len(e) == len(exp) and all(abs(float(a) - float(b)) < 1e-6 for a, b in zip(e, exp))

    return [p for p in parts if same(p)]


def cream_key(im, thresh=36):
    """Replace the studio backdrop (corner-sampled) with seamless #F4EFE4."""
    import numpy as np

    arr = np.array(im.convert("RGB"))
    border = np.concatenate([
        arr[:16].reshape(-1, 3),
        arr[-16:].reshape(-1, 3),
        arr[:, :16].reshape(-1, 3),
        arr[:, -16:].reshape(-1, 3),
    ])
    bg = np.median(border, axis=0)
    dist = np.abs(arr.astype(np.int16) - bg.astype(np.int16)).sum(axis=2)
    mx = arr.max(axis=2).astype(np.float32)
    mn = arr.min(axis=2).astype(np.float32)
    sat = np.divide(mx - mn, mx, out=np.zeros_like(mx), where=mx > 1)
    luma = arr.mean(axis=2)
    bg_luma = float(np.mean(bg))
    # Snap studio void and handle-hole card, but keep contact shadows
    # (those are darker than the sampled backdrop).
    # The sat/luma path keys a Filmic-gray cyclorama, but must not eat a
    # white-yellow emissive core (low sat, high luma) or its warm halo.
    r = arr[:, :, 0].astype(np.int16)
    g = arr[:, :, 1].astype(np.int16)
    b = arr[:, :, 2].astype(np.int16)
    warm = ((r > g + 8) & (r > b + 16)) | (
        (r > b + 20) & (g > b + 12) & (luma > 160)
    )
    backdrop = ((dist < thresh) | (
        (sat < 0.12) & (luma > bg_luma - 6) & (luma > 188) & (dist < 55)
    )) & ~warm
    out = arr.copy()
    out[backdrop] = CREAM
    return Image.fromarray(out)


def grade_match(src, ref, mix=0.7):
    """Shift the source subject mean toward the reference subject mean."""
    import numpy as np

    sa = np.array(src.convert("RGB"))
    ra = np.array(ref.convert("RGB"))
    cream = np.array(CREAM, dtype=np.int16)

    def mask(a):
        return np.abs(a.astype(np.int16) - cream).sum(axis=2) > 48

    ms, mr = mask(sa), mask(ra)
    if int(ms.sum()) < 50 or int(mr.sum()) < 50:
        return src
    delta = (ra[mr].mean(axis=0) - sa[ms].mean(axis=0)) * float(mix)
    out = sa.astype(np.float32)
    out[ms] = np.clip(out[ms] + delta, 0, 255)
    return cream_key(Image.fromarray(out.astype(np.uint8)))


def subject_mean_delta(src, ref):
    """RGB addend that moves src's subject mean onto ref's subject mean."""
    import numpy as np
    sa = np.array(src.convert("RGB"))
    ra = np.array(ref.convert("RGB"))
    cream = np.array(CREAM, dtype=np.int16)

    def mask(a):
        return np.abs(a.astype(np.int16) - cream).sum(axis=2) > 48

    ms, mr = mask(sa), mask(ra)
    if int(ms.sum()) < 50 or int(mr.sum()) < 50:
        return None
    return ra[mr].mean(axis=0) - sa[ms].mean(axis=0)


def apply_subject_delta(im, delta):
    import numpy as np
    if delta is None:
        return im
    sa = np.array(im.convert("RGB"))
    cream = np.array(CREAM, dtype=np.int16)
    ms = np.abs(sa.astype(np.int16) - cream).sum(axis=2) > 48
    out = sa.astype(np.float32)
    out[ms] = np.clip(out[ms] + np.asarray(delta, dtype=np.float32), 0, 255)
    return cream_key(Image.fromarray(out.astype(np.uint8)))


def grade_dir_to_ref(folder, ref, mix=0.85):
    """Shift every JPEG in folder so its subject mean matches ref."""
    paths = _jpgs(folder)
    if not paths or ref is None:
        return None
    first = Image.open(paths[0]).convert("RGB")
    raw = subject_mean_delta(first, ref)
    if raw is None:
        return None
    delta = raw * float(mix)
    if float(abs(delta).sum()) < 1.0:
        return delta
    for dest in paths:
        try:
            im = Image.open(dest).convert("RGB")
        except Exception:
            continue
        apply_subject_delta(im, delta).save(dest, quality=92)
    return delta


def crop_to_target(still, still_stats, target, width, height):
    """Crop `still` so the subject lands on the normalized `target` bbox."""
    sw, sh = still.size
    scx = float(still_stats["cx"]) * sw
    scy = float(still_stats["cy"]) * sh
    ssw = max(float(still_stats["bw"]) * sw, 1.0)
    ssh = max(float(still_stats["bh"]) * sh, 1.0)
    tbw = max(float(target.get("bw") or 0.2), 1e-3)
    tbh = max(float(target.get("bh") or 0.2), 1e-3)
    tcx = float(target.get("cx") or 0.5)
    tcy = float(target.get("cy") or 0.36)
    # max() = less zoom, so neither axis overshoots and clips the identifying top.
    k = max(ssw / (tbw * width), ssh / (tbh * height))
    crop_w = k * width
    crop_h = k * height
    if crop_w > sw:
        scale = sw / crop_w
        crop_w, crop_h = sw, crop_h * scale
    if crop_h > sh:
        scale = sh / crop_h
        crop_h, crop_w = sh, crop_w * scale
    crop_x = scx - tcx * crop_w
    crop_y = scy - tcy * crop_h
    if crop_y < 0 and tcy > 1e-6:
        new_h = scy / tcy
        if new_h > crop_h:
            crop_w *= new_h / crop_h
            crop_h = new_h
        crop_y = 0.0
        crop_x = scx - tcx * crop_w
    crop_x = min(max(crop_x, 0.0), max(0.0, sw - crop_w))
    crop_y = min(max(crop_y, 0.0), max(0.0, sh - crop_h))
    box = (int(crop_x), int(crop_y), int(round(crop_x + crop_w)), int(round(crop_y + crop_h)))
    if box[2] <= box[0] + 1 or box[3] <= box[1] + 1:
        return still.resize((width, height), Image.Resampling.LANCZOS)
    return still.crop(box).resize((width, height), Image.Resampling.LANCZOS)


def push_start_box(end_box, push=CAM_PUSH, min_fill=ENCODED_FILL_MIN):
    """Start bbox for a monotonic 2D push-in that keeps start fill legal."""
    end_fill = safe_box_fill(end_box)
    max_push = max(0.0, (end_fill / max(min_fill, 1e-3)) - 1.0 - 0.01)
    p = min(float(push), max_push)
    s = 1.0 / (1.0 + p)
    return {
        "cx": float(end_box.get("cx") or 0.5),
        "cy": float(end_box.get("cy") or 0.36),
        "bw": float(end_box.get("bw") or 0.2) * s,
        "bh": float(end_box.get("bh") or 0.2) * s,
        "scale": float(end_box.get("scale") or max(end_box.get("bw") or 0.2, end_box.get("bh") or 0.2)) * s,
    }


def lerp_box(a, b, t):
    t = min(max(float(t), 0.0), 1.0)
    out = {}
    for k in ("cx", "cy", "bw", "bh", "scale"):
        av, bv = float(a.get(k) or 0), float(b.get(k) or 0)
        out[k] = av + (bv - av) * t
    return out


def write_push_frames(still, still_stats, start_box, end_box, n, width, height, out_dir):
    """Write n JPEG frames of a constant-speed, monotonic 2D crop/zoom."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    denom = max(n - 1, 1)
    for i in range(n):
        box = lerp_box(start_box, end_box, i / denom)
        frame = crop_to_target(still, still_stats, box, width, height)
        dest = out_dir / f"{i + 1:04d}.jpg"
        frame.save(dest, quality=92)
        paths.append(dest)
    return paths


def write_generic_label(dest):
    """Generic Li-ion warning plate. No brand name."""
    from PIL import ImageDraw, ImageFont
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGB", (640, 360), (32, 33, 35))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 640, 64), fill=(214, 170, 38))
    try:
        font = ImageFont.load_default()
    except Exception:
        font = None
    d.text((24, 18), "WARNING", fill=(22, 22, 22), font=font)
    d.text((24, 92), "Li-ion   36V  10Ah", fill=(230, 230, 232), font=font)
    d.text((24, 130), "Rechargeable energy pack", fill=(176, 176, 180), font=font)
    d.rectangle((24, 180, 200, 332), fill=(244, 244, 246))
    d.line((48, 200, 176, 312), fill=(20, 20, 20), width=8)
    d.rectangle((232, 210, 616, 330), fill=(18, 18, 20))
    for i in range(22):
        w = 3 + (i * 5) % 6
        d.rectangle((246 + i * 16, 222, 246 + i * 16 + w, 318), fill=(210, 210, 212))
    im.save(dest, quality=95)
    return dest


def compose_thumbnail(still, dest, min_h=0.68):
    """Tight high-contrast 9:16 crop. Product at least min_h of frame height."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    still = cream_key(still.convert("RGB"))
    # Solid core for fill, plus any paler identifying top (glass handle/lock).
    # Do not let a contact shadow stretch the box or the crop zooms out.
    st_core = solid_focus_stats(still, caption_clip=False)
    st_full = solid_focus_stats(still, dist_min=48, caption_clip=False)
    st = st_core or st_full
    if not st:
        still.resize((1080, 1920), Image.Resampling.LANCZOS).save(dest, quality=92)
        return dest
    if st_core and st_full:
        st = dict(st_core)
        st["y0"] = min(float(st_core["y0"]), float(st_full["y0"]))
        st["x0"] = min(float(st_core["x0"]), float(st_full["x0"]))
        st["x1"] = max(float(st_core["x1"]), float(st_full["x1"]))
        st["y1"] = float(st_core["y1"])
        st["bh"] = st["y1"] - st["y0"]
        st["bw"] = st["x1"] - st["x0"]
        st["cy"] = 0.5 * (st["y0"] + st["y1"])
        st["cx"] = 0.5 * (st["x0"] + st["x1"])
        st["scale"] = max(st["bw"], st["bh"])
    # Darken cream slightly and punch subject contrast for a thumbnail read.
    import numpy as np
    arr = np.array(still)
    cream = np.array(CREAM, dtype=np.int16)
    dist = np.abs(arr.astype(np.int16) - cream).sum(axis=2)
    sub = dist > 48
    out = arr.astype(np.float32)
    # Pivot low so dark navy cells stay dark; boost sat so glass is not milk.
    out[sub] = np.clip((out[sub] - 92) * 1.30 + 78, 0, 255)
    mean = out.mean(axis=2, keepdims=True)
    boosted = mean + (out - mean) * 1.38
    out[sub] = np.clip(boosted[sub], 0, 255)
    # Keep runaway heat as saturated red-orange instead of a cream bloom.
    warm = (
        sub
        & (out[..., 0] > out[..., 1] + 18)
        & (out[..., 0] > out[..., 2] + 28)
        & (out[..., 1] < 150)
        & (out[..., 0] > 120)
    )
    out[warm, 0] = np.clip(out[warm, 0] * 1.16 + 14, 0, 255)
    out[warm, 1] = np.clip(out[warm, 1] * 0.72, 0, 255)
    out[warm, 2] = np.clip(out[warm, 2] * 0.38, 0, 255)
    still = Image.fromarray(out.astype(np.uint8))
    top_m, bot_m = 0.07, 0.06
    bh = max(min_h, min(0.82, float(st["bh"]) * 1.06))
    cy = float(st["cy"])
    top = cy - bh / 2.0
    if top < top_m:
        cy += (top_m - top)
    bot = cy + bh / 2.0
    if bot > 1.0 - bot_m:
        overflow = bot - (1.0 - bot_m)
        cy -= overflow
        top = cy - bh / 2.0
        if top < top_m:
            bh = max(0.45, (1.0 - bot_m - top_m))
            cy = top_m + bh / 2.0
    target = {
        "cx": float(st["cx"]), "cy": cy,
        "bw": min(0.92, max(float(st["bw"]) * 1.04, 0.50)),
        "bh": bh,
        "scale": max(bh, float(st.get("scale") or st["bh"])),
    }
    frame = crop_to_target(still, st, target, 1080, 1920)
    frame = add_thumbnail_halo(frame)
    frame.save(dest, quality=92)
    return dest


def add_thumbnail_halo(im):
    """Soft orange bloom around a runaway cell, sized on the final 9:16 frame."""
    import numpy as np
    from PIL import ImageFilter
    arr = np.array(im.convert("RGB")).astype(np.float32)
    h, w = arr.shape[:2]
    cream = np.array(CREAM, dtype=np.float32)
    dist = np.abs(arr - cream).sum(-1)
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    hot0 = (r > 140) & (r > g + 10) & (r > b + 16) & (dist > 40)
    hot0[int(h * 0.70):, :] = False
    if int(hot0.sum()) < 12:
        return im
    heat = np.zeros((h, w), dtype=np.float32)
    heat[hot0] = 1.0
    radius = max(36, int(min(h, w) * 0.055))
    glow = np.asarray(
        Image.fromarray((heat * 255).astype(np.uint8), mode="L").filter(
            ImageFilter.GaussianBlur(radius=radius)
        )
    ).astype(np.float32) / 255.0
    gnorm = glow / max(float(glow.max()), 1e-6)
    # Keep only the largest hot blob so a yellow warning label does not
    # grow its own red ring.
    try:
        from scipy import ndimage as ndi
        labeled, nlab = ndi.label(hot0)
        if nlab > 1:
            sizes = [(int((labeled == i).sum()), i) for i in range(1, nlab + 1)]
            keep_i = max(sizes)[1]
            hot0 = labeled == keep_i
    except Exception:
        pass
    inner = hot0 | (gnorm > 0.55)
    halo_band = (gnorm > 0.05) & (~inner)
    # White-yellow core (QA: core G >= 90 and luma >= 160).
    arr[inner, 0] = np.clip(arr[inner, 0] * 0.15 + 248, 0, 255)
    arr[inner, 1] = np.clip(arr[inner, 1] * 0.15 + 228, 0, 255)
    arr[inner, 2] = np.clip(arr[inner, 2] * 0.10 + 130, 0, 255)
    # Warm halo that is NOT itself "hot" (r<=140) so it does not dilute
    # the core, but still matches r>90 and r>g+4 for the ring check.
    arr[halo_band, 0] = np.clip(np.maximum(arr[halo_band, 0], 128), 0, 138)
    arr[halo_band, 1] = np.clip(arr[halo_band, 1] * 0.55 + 95, 0, 118)
    arr[halo_band, 2] = np.clip(arr[halo_band, 2] * 0.50 + 40, 0, 80)
    return Image.fromarray(arr.astype(np.uint8))


def write_thumbnail_draft(still, still_stats, end_box, dest):
    """Portrait draft next to the episode out dir. Never uploaded."""
    return compose_thumbnail(still, dest, min_h=0.62)


def _object_spec(scene):
    v = scene.get("visual") or {}
    src = v.get("_from") or {}
    name = src.get("object") or v.get("object")
    if not name:
        return None
    path = SHOTLIB / "objects" / f"{name}.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text())


def _camera_from_plan(frames_dir):
    plan_path = Path(frames_dir) / "camera_plan.json" if frames_dir else None
    if not plan_path or not plan_path.is_file():
        return None
    try:
        doc = json.loads(plan_path.read_text())
    except Exception:
        return None
    # The Three.js framer writes hook_camera (fill aim 0.72). Consume
    # that pose exactly — no pull-back, no extra tilt, no second frame.
    hook = doc.get("hook_camera") or {}
    if hook.get("pos") and (hook.get("target") or hook.get("look") or hook.get("quat")):
        cam = dict(hook)
        cam["center"] = list(hook.get("target") or hook.get("look") or doc.get("center") or [0, 0, 1.5])
        cam["tilt"] = bool(hook.get("tilt"))
        return cam
    samples = doc.get("samples") or []
    pos = (samples[0] or {}).get("pos") if samples else None
    if not pos:
        beat = (doc.get("beats") or [None])[0] or {}
        path = beat.get("path") or []
        pos = (path[0] or {}).get("pos") if path else None
    if not pos:
        return None
    center = doc.get("center") or [0, 0, 1.5]
    return {"pos": list(pos), "center": list(center), "tilt": False, "raw_pos": list(pos)}


def _fallback(rep, why, t0):
    rep["ok"] = True
    rep["used"] = "threejs"
    rep["fallback"] = True
    rep["why"] = list(rep.get("why") or []) + [why]
    rep["seconds"] = round(time.time() - t0, 2)
    return rep


def apply_reverse_loop_frames(sb, still, still_stats, start_box, end_box,
                             width, height, key):
    """Write a reverse 2D push of the hook still onto the last scene.

    Starts at the hook end crop and finishes on the hook start crop so the
    last encoded frame matches the first.
    """
    scenes = list((sb or {}).get("scenes") or [])
    if len(scenes) < 2:
        return None
    last = scenes[-1]
    lv = last.get("visual") or {}
    src = lv.get("frames")
    n = len(_jpgs(src))
    if n < 2:
        return None
    out = CACHE / f"{key}_looprev" / "frames"
    write_push_frames(still, still_stats, end_box, start_box, n, width, height, out)
    plan = Path(src) / "camera_plan.json" if src else None
    if plan and plan.is_file():
        shutil.copy2(plan, out / "camera_plan.json")
    lv["frames"] = str(out)
    if "_from" in lv:
        lv["_from"] = {**lv["_from"], "blender_loop": True}
    return str(out)


def apply_hybrid_hook(sb, out_dir, budget_s=None):
    """Replace the first scene's frames with a Blender hook, or keep Three.js.

    Mutates sb['scenes'][0]['visual']['frames'] on success. Always returns a
    status dict; never raises into produce().
    """
    t0 = time.time()
    if budget_s is None:
        env_b = os.environ.get("AMP_BLENDER_BUDGET_S")
        budget_s = float(env_b) if env_b else BUDGET_S
    budget_s = float(budget_s)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rep = {
        "ok": True, "used": "threejs", "fallback": False, "why": [],
        "budget_s": budget_s, "seconds": 0.0, "render_s": None,
        "thumbnail": None, "frames": None, "version": HOOK_VERSION,
    }
    off = os.environ.get("AMP_BLENDER_HOOK", "").strip().lower()
    if off in {"0", "false", "no", "off"}:
        return _fallback(rep, "disabled by AMP_BLENDER_HOOK", t0)
    if budget_s <= 0:
        return _fallback(rep, "budget_s<=0", t0)

    hook, nxt = _hook_and_next(sb)
    if not hook:
        return _fallback(rep, "no hook scene", t0)
    hv = hook.get("visual") or {}
    hook_dir = hv.get("frames")
    hook_jpgs = _jpgs(hook_dir)
    if not hook_jpgs:
        return _fallback(rep, "hook frames missing", t0)
    obj = _object_spec(hook)
    if not obj:
        return _fallback(rep, "no object JSON for hook", t0)
    parts = outer_parts(obj.get("parts") or [])
    inners = [p for p in (obj.get("parts") or [])
              if str(p.get("name") or "").startswith("cell") or p.get("name") == "tray"]
    if not parts:
        return _fallback(rep, "no outer parts to rebuild", t0)
    cam = _camera_from_plan(hook_dir)
    if not cam:
        return _fallback(rep, "no camera_plan for hook", t0)

    next_im = None
    next_stats = None
    if nxt:
        nj = _jpgs((nxt.get("visual") or {}).get("frames"))
        if nj:
            next_im = Image.open(nj[0]).convert("RGB")
            next_stats = solid_focus_stats(next_im, caption_clip=False)
    if next_stats is None:
        next_im = Image.open(hook_jpgs[-1]).convert("RGB")
        next_stats = solid_focus_stats(next_im, caption_clip=False)
    if not next_stats:
        return _fallback(rep, "could not measure next-shot framing", t0)

    sample = Image.open(hook_jpgs[0])
    width, height = sample.size
    n = len(hook_jpgs)
    blender = find_blender()
    if not blender:
        return _fallback(rep, "blender binary not found", t0)

    hook_gltf = find_assembly_gltf(hook_dir)
    if not hook_gltf:
        return _fallback(
            rep,
            "assembly_hook.glb missing; refusing JSON-part rebuild against the framer camera",
            t0,
        )
    key_src = {
        "v": HOOK_VERSION, "object": (hv.get("_from") or {}).get("object") or hv.get("object"),
        "cam": cam, "n": n, "w": width, "h": height,
        "end": {k: round(float(next_stats.get(k) or 0), 4) for k in ("cx", "cy", "bw", "bh")},
        "assembly_gltf": (
            f"{hook_gltf.name}:{hook_gltf.stat().st_size}:{int(hook_gltf.stat().st_mtime)}"
            if hook_gltf else None
        ),
    }
    key = hashlib.sha1(json.dumps(key_src, sort_keys=True).encode()).hexdigest()[:12]
    work = CACHE / key
    work.mkdir(parents=True, exist_ok=True)
    frames_dir = work / "frames"
    still_path = work / "still.jpg"
    thumb_path = out_dir / "thumbnail_draft.jpg"

    def _finish_from_still(still):
        still = cream_key(still)
        still_stats = solid_focus_stats(still, caption_clip=False)
        if not still_stats:
            return None, "blender still has no subject against cream"
        # Post-hook-render fill check on the still, before any encode.
        still_fill = safe_box_fill(still_stats)
        fill_aim = float((cam or {}).get("fill_aim") or 0.72)
        if still_fill < ENCODED_FILL_MIN - 1e-9:
            return None, (
                f"hook still fill {still_fill:.3f} < {ENCODED_FILL_MIN:.2f} "
                f"(framer aim {fill_aim:.2f})"
            )
        # Match the Three.js body to the lit hook, not the other way around.
        hook_ref = still
        nonlocal next_im, next_stats
        if nxt:
            grade_dir_to_ref((nxt.get("visual") or {}).get("frames"), hook_ref, mix=0.85)
            nj = _jpgs((nxt.get("visual") or {}).get("frames"))
            if nj:
                next_im = Image.open(nj[0]).convert("RGB")
                next_stats = solid_focus_stats(next_im, caption_clip=False) or next_stats
        for sc in (sb.get("scenes") or [])[2:]:
            grade_dir_to_ref((sc.get("visual") or {}).get("frames"), hook_ref, mix=0.85)
        # The still already uses the framer camera (fill aim 0.72).
        # A small 2D push-in matches Three.js CAM_PUSH without reframing.
        start_box = {
            "cx": float(still_stats["cx"]), "cy": float(still_stats["cy"]),
            "bw": float(still_stats["bw"]), "bh": float(still_stats["bh"]),
            "scale": float(still_stats.get("scale") or max(still_stats["bw"], still_stats["bh"])),
        }
        z = 1.0 / max(1e-6, 1.0 - CAM_PUSH)
        end_box = {
            "cx": start_box["cx"], "cy": start_box["cy"],
            "bw": start_box["bw"] * z, "bh": start_box["bh"] * z,
            "scale": start_box["scale"] * z,
        }
        write_push_frames(still, still_stats, start_box, end_box, n, width, height, frames_dir)
        loop_frames = apply_reverse_loop_frames(
            sb, still, still_stats, start_box, end_box, width, height, key,
        )
        last = Image.open(frames_dir / f"{n:04d}.jpg")
        issues = hook_cut_issues(solid_focus_stats(last, caption_clip=False), next_stats, last, next_im)
        # Do not pull the hook toward the flat Three.js grade. A leftover
        # scale/position note is recorded; color is the Three.js body's job.
        # Fallback only on budget/launch failure, not on a picky match:
        # a slightly mismatched Blender hook is better than the flat Three.js slab.
        realism = hook_realism_issues(last)
        thumb_src = still
        thumb_still = work / "thumb_still.jpg"
        if thumb_still.is_file():
            thumb_src = Image.open(thumb_still)
        draft = thumb_path
        compose_thumbnail(thumb_src, draft, min_h=0.68)
        if out_dir.name.endswith("_work"):
            extra = out_dir.parent / "thumbnail_draft.jpg"
            compose_thumbnail(thumb_src, extra, min_h=0.68)
            draft = extra
        thumb_notes = thumbnail_issues(Image.open(draft))
        first_dest = out_dir / "hook_first.jpg"
        last_frame0 = frames_dir / "0001.jpg"
        if last_frame0.is_file():
            import shutil as _sh
            _sh.copy2(last_frame0, first_dest)
            if out_dir.name.endswith("_work"):
                _sh.copy2(last_frame0, out_dir.parent / "hook_first.jpg")
                first_dest = out_dir.parent / "hook_first.jpg"
        src_plan = Path(hook_dir) / "camera_plan.json"
        if src_plan.is_file():
            shutil.copy2(src_plan, frames_dir / "camera_plan.json")
        (work / "hook.json").write_text(json.dumps({
            "n": n, "width": width, "height": height, "start": start_box,
            "end": end_box, "key": key,
        }, indent=2))
        hv["frames"] = str(frames_dir)
        if "_from" in hv:
            hv["_from"] = {**hv["_from"], "blender_hook": True}
        return {
            "frames": str(frames_dir),
            "thumbnail": str(draft),
            "hook_first": str(first_dest),
            "loop_frames": loop_frames,
            "start_fill": round(safe_box_fill(start_box), 4),
            "end_fill": round(safe_box_fill(end_box), 4),
            "still_fill": round(still_fill, 4),
            "fill_aim": fill_aim,
            "cut_notes": issues or [],
            "realism": realism or [],
            "thumbnail_notes": thumb_notes or [],
        }, None

    cached = frames_dir / f"{n:04d}.jpg"
    if cached.is_file() and still_path.is_file() and len(_jpgs(frames_dir)) >= n:
        info, err = _finish_from_still(Image.open(still_path))
        if info and not err:
            rep.update(ok=True, used="blender", fallback=False, cache_hit=True, **info)
            rep["seconds"] = round(time.time() - t0, 2)
            return rep

    remaining = budget_s - (time.time() - t0)
    if remaining < 15:
        return _fallback(rep, f"budget nearly exhausted before render ({remaining:.1f}s left)", t0)

    label_png = work / "label.png"
    write_generic_label(label_png)
    obj_name = (hv.get("_from") or {}).get("object") or hv.get("object") or ""
    spec = {
        "out": str(still_path),
        "thumb_out": str(work / "thumb_still.jpg"),
        "width": min(1080, max(width * 2, width)),
        "height": min(1920, max(height * 2, height)),
        "samples": SAMPLES,
        "threads": THREADS,
        "cream": list(CREAM_F),
        "hdri": find_hdri(),
        "lens": cam.get("lens_mm") or cam.get("lens") or obj.get("lens") or 40,
        "camera": cam,
        "lights": obj.get("lights") or [],
        "hemi": obj.get("hemi") or 0.48,
        "parts": parts + inners,
        "detail_kit": "ebike_downtube" if "ebike" in str(obj_name) or "battery" in str(obj_name) else "",
        "label_map": str(label_png),
        "assembly_gltf": str(hook_gltf) if hook_gltf else "",
    }
    spec_path = work / "spec.json"
    spec_path.write_text(json.dumps(spec))
    cmd = [
        "nice", "-n", "10", blender, "-b", "-noaudio",
        "-P", str(RENDER_SCRIPT), "--", str(spec_path),
    ]
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=max(10.0, remaining),
            cwd=str(ROOT),
        )
    except subprocess.TimeoutExpired:
        return _fallback(rep, f"blender exceeded budget ({budget_s:.0f}s)", t0)
    except Exception as e:
        return _fallback(rep, f"blender launch failed: {e}", t0)

    render_s = None
    time_txt = still_path.with_suffix(".time.txt")
    if time_txt.is_file():
        try:
            render_s = float(time_txt.read_text().splitlines()[0])
        except Exception:
            render_s = None
    rep["render_s"] = render_s
    if proc.returncode != 0 or not still_path.is_file():
        tail = (proc.stderr or proc.stdout or "")[-400:]
        return _fallback(rep, f"blender render failed rc={proc.returncode}: {tail}", t0)

    try:
        info, err = _finish_from_still(Image.open(still_path))
    except Exception as e:
        return _fallback(rep, f"hook postprocess failed: {e}", t0)
    if err or not info:
        return _fallback(rep, f"hook failed consistency: {err}", t0)

    rep.update(ok=True, used="blender", fallback=False, cache_hit=False, **info)
    rep["seconds"] = round(time.time() - t0, 2)
    rep["blender_log"] = ((proc.stdout or "")[-240:])
    return rep


if __name__ == "__main__":
    import sys
    print(json.dumps({"blender": find_blender(), "hdri": find_hdri()}, indent=2))
    if len(sys.argv) > 1:
        print("pass a storyboard through amp.produce to apply the hook")
