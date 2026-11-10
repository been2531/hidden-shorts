#!/usr/bin/env python3
"""Overlay a hero still against a reference-photo silhouette (no API keys).

    nice -n 19 python3 tools/likeness_check.py storyboards/hs_018_ai_glasses.json
    nice -n 19 python3 tools/likeness_check.py storyboards/hs_018_ai_glasses.json --render-views

Finds the hook still (contact-sheet frame, or stills_1080/named/01_hook.jpg)
and likeness.references (or ref_*.jpg next to the storyboard). Extracts
silhouettes with cream-distance for studio stills and corner-background
subtraction for product photos, aligns them on the long axis, scores IoU,
and writes an outline overlay.

Thresholds are configurable per object via storyboard.likeness.min_iou
(and optional warn_iou / fail_iou). When likeness.views is set, each named
view (front, side, hook, …) is scored against its own reference; the run
passes only if every required view meets min_iou. --render-views renders
dedicated assembled front/side stills (sheet hidden, no hero_view rewrite).

Exits 0 on a usable match, 2 if the shapes clearly disagree or a subject
cannot be found.
"""
from __future__ import annotations

import argparse
import copy
import io
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps
import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

CREAM = np.array((244, 239, 228), dtype=np.float32)
CREAM_THR = 48
DEFAULT_FAIL_IOU = 0.12
DEFAULT_WARN_IOU = 0.28
DETAIL = ("_case", "_speaker", "_camera", "_box", "packaging")

# Dedicated cameras for assembled likeness stills (1 unit = object units).
# Front is head-on; side looks at the right temple from the outside.
VIEW_CAMERAS = {
    "front": {
        "keys": [
            [0.0, [0.0, -34.0, 0.45], [0.0, 0.12, 0.32]],
            [1.0, [0.0, -34.0, 0.45], [0.0, 0.12, 0.32]],
        ],
        "ease": "sine",
    },
    # Official Meta Seitenansicht: front-right ~54° from head-on, ~14° pitch down.
    "side": {
        "keys": [
            [0.0, [15.95, -5.41, 5.04], [0.25, 6.00, 0.20]],
            [1.0, [15.95, -5.41, 5.04], [0.25, 6.00, 0.20]],
        ],
        "ease": "sine",
    },
    # Official 3/4: front-right ~48° from head-on, ~15° pitch down.
    "hook": {
        "keys": [
            [0.0, [14.61, -7.33, 5.35], [0.25, 5.60, 0.18]],
            [1.0, [14.61, -7.33, 5.35], [0.25, 5.60, 0.18]],
        ],
        "ease": "sine",
    },
}


def _load_rgb(path: Path) -> Image.Image:
    return Image.open(path).convert("RGB")


def _largest_component(mask: np.ndarray) -> np.ndarray:
    """Keep the largest True blob (4-connected) using a cheap numpy flood fill."""
    h, w = mask.shape
    seen = np.zeros_like(mask, dtype=np.uint8)
    best = None
    best_n = 0
    ys, xs = np.where(mask)
    for y0, x0 in zip(ys, xs):
        if seen[y0, x0]:
            continue
        stack = [(int(y0), int(x0))]
        seen[y0, x0] = 1
        cells = []
        while stack:
            y, x = stack.pop()
            cells.append((y, x))
            for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = 1
                    stack.append((ny, nx))
        if len(cells) > best_n:
            best_n = len(cells)
            best = cells
    out = np.zeros_like(mask)
    if best:
        yy, xx = zip(*best)
        out[yy, xx] = True
    return out


def _close(mask: np.ndarray, r: int = 2) -> np.ndarray:
    im = Image.fromarray(mask.astype(np.uint8) * 255)
    im = im.filter(ImageFilter.MaxFilter(2 * r + 1)).filter(ImageFilter.MinFilter(2 * r + 1))
    return np.array(im) > 127


def _fill_holes(mask: np.ndarray) -> np.ndarray:
    """Fill interior holes (sunglass lenses, specular glints) so the silhouette
    is the outer outline. Exterior background stays empty."""
    inv = np.logical_not(mask)
    h, w = inv.shape
    bg = np.zeros_like(inv)
    stack = []
    for y, x in ((0, 0), (0, w - 1), (h - 1, 0), (h - 1, w - 1)):
        if inv[y, x] and not bg[y, x]:
            stack.append((y, x))
            bg[y, x] = True
    while stack:
        y, x = stack.pop()
        for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if 0 <= ny < h and 0 <= nx < w and inv[ny, nx] and not bg[ny, nx]:
                bg[ny, nx] = True
                stack.append((ny, nx))
    return np.logical_not(bg)


def subject_mask(im: Image.Image) -> np.ndarray:
    """Foreground mask. Cream studio stills use cream-distance; photos use corner bg."""
    arr = np.asarray(im.convert("RGB"), dtype=np.float32)
    h, w, _ = arr.shape
    med = np.median(arr.reshape(-1, 3), axis=0)
    if np.abs(med - CREAM).sum() < 80:
        dist = np.abs(arr - CREAM).sum(-1)
        mask = dist > CREAM_THR
        # White bricks / paper labels sit close to studio cream; a strict
        # threshold only keeps ports and contact-shadows. Loosen, then if
        # the mask is still a thin detail, trace edges and fill the outline.
        if mask.mean() < 0.08:
            mask = dist > 22.0
        if mask.mean() < 0.08:
            edges = np.array(im.convert("L").filter(ImageFilter.FIND_EDGES))
            emask = edges > 16
            emask = _close(emask, 5)
            emask = _largest_component(emask)
            emask = _fill_holes(emask)
            if emask.mean() > mask.mean():
                mask = emask
    else:
        corners = np.stack([
            arr[:12, :12].reshape(-1, 3).mean(0),
            arr[:12, -12:].reshape(-1, 3).mean(0),
            arr[-12:, :12].reshape(-1, 3).mean(0),
            arr[-12:, -12:].reshape(-1, 3).mean(0),
        ])
        d = np.min(np.abs(arr[:, :, None, :] - corners[None, None, :, :]).sum(-1), axis=2)
        thr = max(48.0, float(np.percentile(d, 35)))
        mask = d > thr
        luma = arr.mean(-1)
        # Black acetate on a light desk/store wall: keep the dark subject.
        if mask.mean() > 0.42 or luma[mask].mean() > 140:
            dark = luma < min(110.0, float(np.percentile(luma, 40)))
            if dark.any() and 0.02 < dark.mean() < 0.55:
                mask = dark
    pad = max(2, min(h, w) // 80)
    mask[:pad, :] = False
    mask[-pad:, :] = False
    mask[:, :pad] = False
    mask[:, -pad:] = False
    mask = _close(mask, 2)
    if mask.mean() > 0.72:
        edges = np.array(im.convert("L").filter(ImageFilter.FIND_EDGES))
        mask = edges > 24
        mask = _close(mask, 3)
    mask = _close(mask, 6)  # seal the leaking left-lens rim without closing the nose notch
    mask = _fill_holes(mask)
    mask = _largest_component(mask)
    return mask


def mask_from_id_image(im: Image.Image) -> np.ndarray:
    """Threshold a black-background object-ID / silhouette render."""
    arr = np.asarray(im.convert("L"))
    mask = arr > 20
    mask = _close(mask, 1)
    mask = _fill_holes(mask)
    return _largest_component(mask)


def companion_id_mask(still_file: Path) -> Path | None:
    stem = still_file.stem
    for name in (f"{stem}_mask.png", f"{stem}_mask.jpg", f"{stem}_mask.jpeg"):
        cand = still_file.with_name(name)
        if cand.exists():
            return cand
    return None


_REMBG_SESSION = None


def _rembg_mask(im: Image.Image) -> np.ndarray | None:
    """Subject matte for product photos (not cream-distance). Cached per process."""
    global _REMBG_SESSION
    try:
        from rembg import new_session, remove
    except Exception:
        return None
    try:
        if _REMBG_SESSION is None:
            _REMBG_SESSION = new_session("u2net")
        src = im.convert("RGB")
        out = remove(src, session=_REMBG_SESSION)
        if not isinstance(out, Image.Image):
            out = Image.open(io.BytesIO(out))
        alpha = np.asarray(out.convert("RGBA").split()[-1])
        mask = alpha > 16
        if 0.02 < float(mask.mean()) < 0.92:
            mask = _close(mask, 2)
            mask = _fill_holes(mask)
            return _largest_component(mask)
    except Exception:
        return None
    return None


def photo_mask(im: Image.Image, cache_path: Path | None = None) -> np.ndarray:
    """Segment a reference product photo. Prefer an alpha channel, then rembg,
    then corner-background subtraction — never cream-distance (that eats
    white bricks and blows out light desks)."""
    if cache_path and cache_path.exists():
        cached = np.array(Image.open(cache_path).convert("L")) > 127
        if cached.any():
            return cached
    if im.mode == "RGBA":
        alpha = np.asarray(im.split()[-1])
        if float(alpha.mean()) < 250 and 0.02 < float((alpha > 16).mean()) < 0.92:
            mask = _fill_holes(_largest_component(alpha > 16))
            if cache_path:
                Image.fromarray(mask.astype(np.uint8) * 255).save(cache_path)
            return mask
    mask = _rembg_mask(im)
    if mask is None:
        # Corner-bg fallback (the non-cream branch of subject_mask).
        arr = np.asarray(im.convert("RGB"), dtype=np.float32)
        h, w, _ = arr.shape
        corners = np.stack([
            arr[:12, :12].reshape(-1, 3).mean(0),
            arr[:12, -12:].reshape(-1, 3).mean(0),
            arr[-12:, :12].reshape(-1, 3).mean(0),
            arr[-12:, -12:].reshape(-1, 3).mean(0),
        ])
        d = np.min(np.abs(arr[:, :, None, :] - corners[None, None, :, :]).sum(-1), axis=2)
        thr = max(40.0, float(np.percentile(d, 30)))
        mask = d > thr
        pad = max(2, min(h, w) // 80)
        mask[:pad, :] = False
        mask[-pad:, :] = False
        mask[:, :pad] = False
        mask[:, -pad:] = False
        mask = _close(mask, 3)
        mask = _fill_holes(mask)
        mask = _largest_component(mask)
    if cache_path:
        Image.fromarray(mask.astype(np.uint8) * 255).save(cache_path)
    return mask


def _bbox(mask: np.ndarray):
    ys, xs = np.where(mask)
    if len(xs) == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def align_masks(still_m: np.ndarray, ref_m: np.ndarray, ref_payload: np.ndarray | None = None):
    """Scale the reference silhouette to the still subject's long axis and centre it.

    If ref_payload is given (e.g. a lens mask of the same photo), it is warped
    with the transform implied by still_m vs ref_m so holes stay registered.
    """
    sb, rb = _bbox(still_m), _bbox(ref_m)
    if not sb or not rb:
        return still_m, np.zeros_like(still_m), sb, rb
    sh, sw = still_m.shape
    still_crop = still_m[sb[1]:sb[3], sb[0]:sb[2]]
    payload = ref_m if ref_payload is None else ref_payload
    ref_crop = payload[rb[1]:rb[3], rb[0]:rb[2]]
    rh, rw = ref_crop.shape
    th, tw = still_crop.shape
    if max(rw, rh) <= 0:
        return still_m, np.zeros_like(still_m), sb, rb
    if tw >= th:
        scale = tw / max(rw, 1)
    else:
        scale = th / max(rh, 1)
    nw, nh = max(1, int(round(rw * scale))), max(1, int(round(rh * scale)))
    ref_img = Image.fromarray(ref_crop.astype(np.uint8) * 255).resize((nw, nh), Image.NEAREST)
    ref_scaled = np.array(ref_img) > 127
    canvas = np.zeros((sh, sw), dtype=bool)
    cx = (sb[0] + sb[2]) // 2
    cy = (sb[1] + sb[3]) // 2
    x0 = cx - nw // 2
    y0 = cy - nh // 2
    xs0, ys0 = max(0, x0), max(0, y0)
    xs1, ys1 = min(sw, x0 + nw), min(sh, y0 + nh)
    rx0, ry0 = xs0 - x0, ys0 - y0
    canvas[ys0:ys1, xs0:xs1] = ref_scaled[ry0:ry0 + (ys1 - ys0), rx0:rx0 + (xs1 - xs0)]
    return still_m, canvas, sb, (xs0, ys0, xs1, ys1)


def iou(a: np.ndarray, b: np.ndarray) -> float:
    inter = np.logical_and(a, b).sum()
    union = np.logical_or(a, b).sum()
    return float(inter / union) if union else 0.0


def _two_largest(mask: np.ndarray) -> np.ndarray:
    """Keep up to two largest connected components (the two lenses)."""
    m = mask.astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m, 8)
    if n <= 1:
        return mask.astype(bool)
    order = np.argsort(stats[1:, cv2.CC_STAT_AREA])[::-1] + 1
    keep = np.zeros_like(m, dtype=bool)
    for i in order[:2]:
        keep |= lab == i
    return keep


def extract_lens_regions(outer: np.ndarray) -> np.ndarray:
    """Inset a filled frame silhouette by ~6.1 mm (thicker at the brow).

    Used to recover the official lens openings from a product photo whose
    dark glass would otherwise merge with the acetate in a cream-distance mask.
    """
    ys, xs = np.where(outer)
    if len(xs) == 0:
        return np.zeros_like(outer, dtype=bool)
    x0, x1 = int(xs.min()), int(xs.max())
    y0, y1 = int(ys.min()), int(ys.max())
    width = max(1, x1 - x0)
    px_per_mm = width / 142.0
    r = max(3, int(round(6.1 * px_per_mm)))
    ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    er = cv2.erode(outer.astype(np.uint8), ker)
    dt = cv2.distanceTransform(outer.astype(np.uint8), cv2.DIST_L2, 5)
    yy = np.arange(outer.shape[0])[:, None]
    t = np.clip((yy - y0) / max(1, y1 - y0), 0, 1)
    extra = np.clip((0.42 - t) / 0.42, 0, 1) * (2.8 * px_per_mm)
    needed = r + extra
    lenses = (er > 0) & (dt >= needed)
    return _two_largest(lenses)


def load_lens_mask(path: Path | None) -> np.ndarray | None:
    if path is None or not path.exists():
        return None
    arr = np.asarray(Image.open(path).convert("L"))
    mask = arr > 20
    if not mask.any():
        return None
    mask = _close(mask, 1)
    return _two_largest(mask)


def score_lenses(still: Image.Image, still_outer: np.ndarray, ref_im: Image.Image,
                 ref_outer: np.ndarray, still_lens: np.ndarray | None,
                 min_iou: float, ratio_tol: float) -> dict:
    """IoU of lens openings plus lens-area / frame-area ratio vs the ref."""
    ref_lens = extract_lens_regions(ref_outer)
    if still_lens is None:
        # Fallback: geometric inset of the rebuilt silhouette (weaker than a
        # dedicated lens-id pass, but keeps the check defined).
        still_lens = extract_lens_regions(still_outer)
    _, ref_lens_a, _, _ = align_masks(still_outer, ref_outer, ref_payload=ref_lens)
    # Clip lenses to their frames so stray pixels don't inflate the union.
    still_l = np.logical_and(still_lens, still_outer)
    ref_l = np.logical_and(ref_lens_a, still_outer)
    lens_iou = iou(still_l, ref_l)
    still_ratio = float(still_l.sum() / still_outer.sum()) if still_outer.any() else 0.0
    ref_ratio = float(ref_lens.sum() / ref_outer.sum()) if ref_outer.any() else 0.0
    if ref_ratio > 0:
        rel = abs(still_ratio - ref_ratio) / ref_ratio
    else:
        rel = 1.0
    ratio_ok = rel <= ratio_tol
    passed = (lens_iou >= min_iou) and ratio_ok
    return {
        "lens_iou": round(lens_iou, 4),
        "lens_min_iou": min_iou,
        "still_lens_ratio": round(still_ratio, 4),
        "ref_lens_ratio": round(ref_ratio, 4),
        "lens_ratio_err": round(rel, 4),
        "lens_ratio_tol": ratio_tol,
        "lens_ratio_ok": ratio_ok,
        "pass": passed,
        "still_lens": still_l,
        "ref_lens": ref_l,
    }


def outline(mask: np.ndarray) -> np.ndarray:
    dil = np.array(Image.fromarray(mask.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(5))) > 127
    return np.logical_and(dil, np.logical_not(mask))


def overlay_image(still: Image.Image, still_m: np.ndarray, ref_m: np.ndarray) -> Image.Image:
    base = still.convert("RGBA")
    arr = np.asarray(base).copy()
    only_ref = np.logical_and(ref_m, np.logical_not(still_m))
    only_still = np.logical_and(still_m, np.logical_not(ref_m))
    arr[only_ref, 0] = np.minimum(255, arr[only_ref, 0].astype(np.uint16) + 90)
    arr[only_still, 2] = np.minimum(255, arr[only_still, 2].astype(np.uint16) + 90)
    out = Image.fromarray(arr, "RGBA")
    ys, xs = np.where(outline(ref_m))
    for y, x in zip(ys[::2], xs[::2]):
        out.putpixel((int(x), int(y)), (0, 200, 255, 255))
    ys, xs = np.where(outline(still_m))
    for y, x in zip(ys[::3], xs[::3]):
        out.putpixel((int(x), int(y)), (34, 30, 28, 255))
    return out.convert("RGB")


def thresholds(sb: dict) -> tuple[float, float]:
    """Return (fail_below, warn_below). likeness.min_iou is the pass gate when set."""
    lk = sb.get("likeness") or {}
    if lk.get("min_iou") is not None:
        fail = float(lk["min_iou"])
        warn = float(lk["warn_iou"]) if lk.get("warn_iou") is not None else fail
        return fail, warn
    fail = float(lk["fail_iou"]) if lk.get("fail_iou") is not None else DEFAULT_FAIL_IOU
    warn = float(lk["warn_iou"]) if lk.get("warn_iou") is not None else DEFAULT_WARN_IOU
    return fail, warn


def resolve_path(raw: str | Path, sb_path: Path) -> Path | None:
    if raw is None:
        return None
    cand = Path(raw)
    if not cand.is_absolute():
        for base in (ROOT, sb_path.parent, sb_path.parent / sb_path.stem):
            p = base / raw
            if p.exists():
                return p
        cand = ROOT / raw
    return cand if cand.exists() else None


def find_still(sb: dict, sb_path: Path, explicit: Path | None) -> Path | None:
    if explicit and explicit.exists():
        return explicit
    oid = sb.get("id") or sb_path.stem
    candidates = [
        ROOT / "out" / oid / "contact_sheet_frames",
        ROOT / "out" / oid / "stills_1080" / "named",
        ROOT / "out" / oid / "stills_1080",
    ]
    for folder in candidates:
        if not folder.is_dir():
            continue
        hooks = sorted(folder.glob("*hook*"))
        if hooks:
            return hooks[0]
        jpgs = sorted(p for p in folder.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
        if jpgs:
            return jpgs[0]
    return None


def find_refs(sb: dict, sb_path: Path, explicit: Path | None) -> list[Path]:
    if explicit:
        return [explicit] if explicit.exists() else []
    refs = []
    for r in (sb.get("likeness") or {}).get("references") or []:
        cand = resolve_path(r, sb_path)
        if cand and cand not in refs:
            refs.append(cand)
    folder = sb_path.parent / sb_path.stem
    if folder.is_dir():
        for p in sorted(folder.iterdir()):
            if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"} and p not in refs:
                if p.stem.endswith("_mask") or p.stem.endswith("_rembg"):
                    continue
                refs.append(p)
    return refs


def score_one(still: Image.Image, still_m: np.ndarray, ref_path: Path) -> dict:
    ref_im = Image.open(ref_path)
    cache = ref_path.with_name(ref_path.stem + "_rembg.png")
    ref_m = photo_mask(ref_im, cache_path=cache)
    a, b, sb, rb = align_masks(still_m, ref_m)
    return {
        "ref": str(ref_path),
        "iou": round(iou(a, b), 4),
        "still_fill": round(float(still_m.mean()), 4),
        "ref_fill": round(float(ref_m.mean()), 4),
        "still_bbox": list(sb) if sb else None,
        "aligned_ref_bbox": list(rb) if rb else None,
        "still_mask": a,
        "ref_mask": b,
    }


def _object_params(sb: dict, scene: dict):
    v = scene.get("visual") or {}
    raw = dict(v.get("params") or {})
    name = v.get("object")
    if name:
        path = ROOT / "shotlib" / "objects" / f"{name}.json"
        base = json.loads(path.read_text())
        return {**base, **raw}, raw
    return raw, raw


def render_view_stills(sb: dict, sb_path: Path, views: list[dict], dest_dir: Path) -> dict[str, Path]:
    """Render assembled front/side (and any named camera) stills for likeness views."""
    from amp.shots import apply_house_look

    scene = sb["scenes"][0]
    visual = scene.get("visual") or {}
    obj, raw = _object_params(sb, scene)
    T = float(obj.get("master_seconds") or 39.0)
    # Assembled product after the hook unfold (~u=0.018) and before the
    # intro burst (~u=1.2/T). 0.022 keeps folding prongs fully extended.
    u = 0.022
    work = dest_dir / "_work"
    if work.exists():
        shutil.rmmtree(work) if False else shutil.rmtree(work)
    work.mkdir(parents=True)
    dest_dir.mkdir(parents=True, exist_ok=True)
    jobs = []
    meta = []
    for view in views:
        name = view.get("name") or "view"
        if name == "hook" and not view.get("camera") and "hook" not in VIEW_CAMERAS:
            continue
        params = copy.deepcopy(obj)
        if (visual.get("template") or "") == "assembly" or visual.get("object"):
            params = apply_house_look(params, scene, 0, visual, raw, sb)
        params["hero_view"] = False
        params["frame_dolly"] = 1.0
        params["view_offset"] = float(view.get("view_offset", 0.0))
        if view.get("lens") is not None:
            params["lens"] = view["lens"]
        elif name in ("side", "hook"):
            params["lens"] = 52
        if view.get("cam_roll") is not None:
            params["cam_roll"] = view["cam_roll"]
        params["push_in"] = False
        params["window"] = [u, u + 0.00015]
        # Neutral pose so front/side silhouettes are not yawed by the hook root.
        root = dict(params.get("root") or {})
        root.pop("rot", None)
        root["rot_deg"] = list(view.get("rot_deg") or [0, 0, 0])
        params["root"] = root
        cam = view.get("camera") or VIEW_CAMERAS.get(name)
        if cam:
            params["camera"] = copy.deepcopy(cam)
        extras = [e for e in (params.get("extras") or []) if (e or {}).get("type") != "sheet"]
        params["extras"] = extras
        # Soft floor blob would inflate the silhouette and ruin aspect matching.
        params["contact_shadow"] = None
        width = int(view.get("width") or (960 if name == "side" else 540))
        height = int(view.get("height") or (540 if name == "side" else 960))
        out = work / name
        jobs.append({
            "template": visual.get("template") or "assembly",
            "params": params,
            "width": width,
            "height": height,
            "fps": 30,
            "seconds": 0.04,
            "out": str(out),
        })
        mask_params = copy.deepcopy(params)
        mask_params["mask_pass"] = True
        mask_params["bg"] = [0, 0, 0]
        mask_params["contact_shadow"] = None
        mask_params["extras"] = []
        mask_out = work / f"{name}_mask"
        jobs.append({
            "template": visual.get("template") or "assembly",
            "params": mask_params,
            "width": width,
            "height": height,
            "fps": 30,
            "seconds": 0.04,
            "out": str(mask_out),
        })
        lens_out = None
        if view.get("lens_min_iou") is not None or name == "front":
            lens_params = copy.deepcopy(mask_params)
            lens_params["mask_parts"] = list(view.get("lens_parts") or [
                "lens_L", "lens_R", "lens_grad_L", "lens_grad_R",
            ])
            lens_out = work / f"{name}_lenses"
            jobs.append({
                "template": visual.get("template") or "assembly",
                "params": lens_params,
                "width": width,
                "height": height,
                "fps": 30,
                "seconds": 0.04,
                "out": str(lens_out),
            })
        meta.append({"name": name, "out": out, "mask_out": mask_out,
                     "lens_out": lens_out, "width": width, "height": height})
    if not jobs:
        return {}
    (work / "jobs.json").write_text(json.dumps(jobs))
    cmd = ["taskset", "-c", "0-2", "nice", "-n", "19", "node", "runner.mjs", str(work / "jobs.json")]
    p = subprocess.run(cmd, cwd=ROOT / "shotlib", capture_output=True, text=True)
    if p.returncode != 0:
        tail = (p.stdout or "")[-700:] + (p.stderr or "")[-400:]
        raise RuntimeError(f"likeness view render failed rc={p.returncode}: {tail}")
    written = {}
    for row in meta:
        frames = sorted(list(row["out"].glob("*.jpg")) + list(row["out"].glob("*.png")))
        if not frames:
            raise RuntimeError(f"no frame written in {row['out']}")
        dest = dest_dir / f"{row['name']}.jpg"
        Image.open(frames[0]).convert("RGB").save(dest, quality=90)
        written[row["name"]] = dest
        mask_frames = sorted(list(row["mask_out"].glob("*.jpg")) + list(row["mask_out"].glob("*.png")))
        if mask_frames:
            Image.open(mask_frames[0]).convert("RGB").save(
                dest_dir / f"{row['name']}_mask.png")
        if row.get("lens_out"):
            lens_frames = sorted(list(row["lens_out"].glob("*.jpg")) + list(row["lens_out"].glob("*.png")))
            if lens_frames:
                Image.open(lens_frames[0]).convert("RGB").save(
                    dest_dir / f"{row['name']}_lenses.png")
    return written


def _status_for(score: float, fail_below: float, warn_below: float) -> str:
    if score < fail_below:
        return "fail"
    if score < warn_below:
        return "warn"
    return "pass"


def run_single(still_file: Path, refs: list[Path], oid: str, fail_below: float,
               warn_below: float, overlay_name: str = "overlay.jpg") -> dict:
    still = _load_rgb(still_file)
    id_path = companion_id_mask(still_file)
    if id_path is not None:
        still_m = mask_from_id_image(Image.open(id_path))
    else:
        still_m = subject_mask(still)
    if not still_m.any():
        raise RuntimeError(f"no subject separated from background in {still_file}")
    rows = []
    scored = []
    for ref in refs:
        row = score_one(still, still_m, ref)
        mask_a, mask_b = row.pop("still_mask"), row.pop("ref_mask")
        rows.append(row)
        scored.append((row, mask_a, mask_b, ref))
    hero_set = [(row, a, b, ref) for row, a, b, ref in scored
                if not any(tok in ref.name.lower() for tok in DETAIL)]
    if not hero_set:
        hero_set = scored
    best_row, mask_a, mask_b, _ = max(hero_set, key=lambda x: x[0]["iou"])
    overlay = overlay_image(still, mask_a, mask_b)
    out_dir = ROOT / "out" / oid / "likeness"
    out_dir.mkdir(parents=True, exist_ok=True)
    overlay_path = out_dir / overlay_name
    overlay.save(overlay_path, quality=90)
    best_iou = best_row["iou"]
    status = _status_for(best_iou, fail_below, warn_below)
    return {
        "still": str(still_file),
        "best_ref": best_row["ref"],
        "best_iou": best_iou,
        "status": status,
        "fail_below": fail_below,
        "warn_below": warn_below,
        "scores": rows,
        "overlay": str(overlay_path),
        "pass": status != "fail",
        "still_fill": best_row.get("still_fill"),
    }


def run(sb_path: Path, still_path: Path | None = None, ref_path: Path | None = None,
        render_views: bool = False) -> dict:
    sb = json.loads(sb_path.read_text())
    oid = sb.get("id") or sb_path.stem
    fail_below, warn_below = thresholds(sb)
    lk = sb.get("likeness") or {}
    views = list(lk.get("views") or [])
    out_dir = ROOT / "out" / oid / "likeness"
    out_dir.mkdir(parents=True, exist_ok=True)

    if views:
        if render_views:
            written = render_view_stills(sb, sb_path, views, out_dir)
        else:
            written = {}
        view_reports = []
        all_pass = True
        worst_iou = 1.0
        for view in views:
            name = view.get("name") or "view"
            required = view.get("required", True)
            v_fail = float(view["min_iou"]) if view.get("min_iou") is not None else fail_below
            v_warn = float(view["warn_iou"]) if view.get("warn_iou") is not None else warn_below
            still_file = None
            if view.get("still"):
                still_file = resolve_path(view["still"], sb_path)
            if still_file is None and name in written:
                still_file = written[name]
            if still_file is None:
                guess = out_dir / f"{name}.jpg"
                if guess.exists():
                    still_file = guess
            if still_file is None and name == "hook":
                still_file = find_still(sb, sb_path, still_path)
            if still_file is None:
                raise FileNotFoundError(
                    f"no still for likeness view '{name}' — pass --render-views or view.still")
            refs = []
            if view.get("ref"):
                r = resolve_path(view["ref"], sb_path)
                if r:
                    refs = [r]
            if not refs:
                refs = find_refs(sb, sb_path, ref_path)
            if not refs:
                raise FileNotFoundError(f"no reference for likeness view '{name}'")
            vr = run_single(still_file, refs, oid, v_fail, v_warn,
                            overlay_name=f"overlay_{name}.jpg")
            vr["name"] = name
            vr["required"] = required
            lens_min = view.get("lens_min_iou")
            if lens_min is None and name == "front" and (lk.get("lens") or {}).get("min_iou") is not None:
                lens_min = (lk.get("lens") or {}).get("min_iou")
            if lens_min is not None:
                ratio_tol = float(view.get("lens_ratio_tol")
                                  or (lk.get("lens") or {}).get("ratio_tol")
                                  or 0.10)
                still_im = _load_rgb(still_file)
                id_path = companion_id_mask(still_file)
                still_outer = mask_from_id_image(Image.open(id_path)) if id_path else subject_mask(still_im)
                ref_im = Image.open(refs[0])
                ref_cache = refs[0].with_name(refs[0].stem + "_rembg.png")
                ref_outer = photo_mask(ref_im, cache_path=ref_cache)
                still_lens = load_lens_mask(still_file.with_name(f"{name}_lenses.png"))
                lr = score_lenses(still_im, still_outer, ref_im, ref_outer,
                                  still_lens, float(lens_min), ratio_tol)
                # Save a lens-mask overlay (ref cyan / rebuild magenta) for compare_ref.
                sl, rl = lr.pop("still_lens"), lr.pop("ref_lens")
                overlay = still_im.convert("RGBA")
                arr = np.asarray(overlay).copy()
                only_s = np.logical_and(sl, np.logical_not(rl))
                only_r = np.logical_and(rl, np.logical_not(sl))
                both = np.logical_and(sl, rl)
                arr[only_s] = (arr[only_s] * 0.45 + np.array([200, 40, 160, 255]) * 0.55).astype(np.uint8)
                arr[only_r] = (arr[only_r] * 0.45 + np.array([30, 170, 230, 255]) * 0.55).astype(np.uint8)
                arr[both] = (arr[both] * 0.40 + np.array([40, 200, 90, 255]) * 0.60).astype(np.uint8)
                lens_overlay = out_dir / f"overlay_{name}_lenses.jpg"
                Image.fromarray(arr).convert("RGB").save(lens_overlay, quality=90)
                lr["overlay"] = str(lens_overlay)
                vr["lens"] = lr
                if vr.get("required", True):
                    all_pass = all_pass and lr["pass"]
                    if not lr["pass"]:
                        vr["status"] = "fail"
                        vr["pass"] = False
            view_reports.append(vr)
            if required:
                worst_iou = min(worst_iou, vr["best_iou"])
                all_pass = all_pass and vr["pass"]
        # Overall overlay = first required view (usually front).
        hero = next((v for v in view_reports if v.get("required")), view_reports[0])
        status = "pass" if all_pass else "fail"
        if all_pass and any(v["status"] == "warn" for v in view_reports if v.get("required")):
            status = "warn"
        report = {
            "id": oid,
            "best_iou": round(worst_iou, 4) if view_reports else 0.0,
            "best_ref": hero["best_ref"],
            "still": hero["still"],
            "status": status,
            "fail_below": fail_below,
            "warn_below": warn_below,
            "overlay": hero["overlay"],
            "pass": status != "fail",
            "views": [{k: v[k] for k in v if k != "scores"} | {"scores": v.get("scores")}
                      for v in view_reports],
        }
        # flatten view scores for a compact printout
        (out_dir / "likeness.json").write_text(json.dumps(report, indent=1))
        report["report"] = str(out_dir / "likeness.json")
        return report

    still_file = find_still(sb, sb_path, still_path)
    refs = find_refs(sb, sb_path, ref_path)
    if not still_file:
        raise FileNotFoundError("no hero still found — run tools/contact_sheet.py first or pass --still")
    if not refs:
        raise FileNotFoundError("no likeness references (likeness.references or storyboard folder)")
    report = run_single(still_file, refs, oid, fail_below, warn_below)
    report["id"] = oid
    (out_dir / "likeness.json").write_text(json.dumps(
        {k: v for k, v in report.items() if k != "report"}, indent=1))
    report["report"] = str(out_dir / "likeness.json")
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("storyboard")
    ap.add_argument("--still", help="hero still (defaults to contact-sheet hook or stills_1080)")
    ap.add_argument("--ref", help="single reference photo (defaults to all likeness.references)")
    ap.add_argument("--render-views", action="store_true",
                    help="render dedicated front/side assembled stills before scoring")
    args = ap.parse_args(argv)
    path = Path(args.storyboard)
    if not path.is_absolute():
        path = (ROOT / path) if (ROOT / path).exists() else path
    still = Path(args.still) if args.still else None
    if still and not still.is_absolute():
        still = (ROOT / still) if (ROOT / still).exists() else still
    ref = Path(args.ref) if args.ref else None
    if ref and not ref.is_absolute():
        ref = (ROOT / ref) if (ROOT / ref).exists() else ref
    try:
        rep = run(path, still, ref, render_views=args.render_views)
    except Exception as e:
        print(json.dumps({"exit": 2, "error": str(e)[:600]}))
        return 2
    print(f"{rep['id']}: LIKENESS {rep['status'].upper()}  IoU {rep['best_iou']:.3f}  "
          f"gate {rep['fail_below']:.2f}  vs {Path(rep['best_ref']).name}")
    print(f"  still    {rep['still']}")
    print(f"  overlay  {rep['overlay']}")
    if rep.get("views"):
        for vr in rep["views"]:
            flag = "req" if vr.get("required", True) else "opt"
            print(f"  [{vr['name']:8s} {flag}] {vr['status'].upper():4s}  "
                  f"IoU {vr['best_iou']:.3f}  fill {vr.get('still_fill')}  "
                  f"vs {Path(vr['best_ref']).name}")
            if vr.get("lens"):
                ln = vr["lens"]
                print(f"           lens IoU {ln['lens_iou']:.3f} (gate {ln['lens_min_iou']:.2f})  "
                      f"ratio {ln['still_lens_ratio']:.3f} vs ref {ln['ref_lens_ratio']:.3f}  "
                      f"{'OK' if ln['lens_ratio_ok'] else 'RATIO FAIL'}  "
                      f"{'PASS' if ln['pass'] else 'FAIL'}")
    else:
        for row in rep.get("scores") or []:
            print(f"  {row['iou']:.3f}  {Path(row['ref']).name}")
    return 0 if rep["pass"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
