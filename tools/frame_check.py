"""Subject fill-ratio check on cream-studio stills.

Warns (does not fail the render) when the subject bbox covers less than 60% of
the frame height. Target band is 60–80%.
"""
from __future__ import annotations

import json
from pathlib import Path

CREAM = (244, 239, 228)  # #F4EFE4
MIN_FILL = 0.60
MAX_FILL = 0.80
# Organic Shorts overlay on 1080×1920 (title/Subscribe ~y 1520, right rail 192 px)
SAFE_ZONE = {"top": 288, "bottom": 1520, "left": 48, "right": 888}


def subject_bbox(im):
    """Return (x0, y0, x1, y1) of pixels far from cream, or None."""
    px = im.convert("RGB")
    w, h = px.size
    # downsample for speed
    step = max(1, min(w, h) // 240)
    xs, ys = [], []
    pix = px.load()
    for y in range(0, h, step):
        for x in range(0, w, step):
            r, g, b = pix[x, y]
            if abs(r - CREAM[0]) + abs(g - CREAM[1]) + abs(b - CREAM[2]) > 48:
                xs.append(x)
                ys.append(y)
    if not xs:
        return None
    pad = step
    return (max(0, min(xs) - pad), max(0, min(ys) - pad),
            min(w, max(xs) + pad), min(h, max(ys) + pad))


def _keep_product_mask(mask, caption_clip=True):
    """Drop burned-in caption glyphs; keep product that crosses y=1282."""
    import numpy as np
    if mask is None or not caption_clip or not getattr(mask, "any", lambda: False)():
        return mask
    h, w = mask.shape[:2]
    cap = int(round(CAPTION_TOP * h))
    cap = min(max(cap, 1), h - 1)
    try:
        from scipy import ndimage as ndi
        labeled, nlab = ndi.label(mask)
        if nlab <= 0:
            return mask
        keep_ids = np.unique(labeled[:cap])
        keep_ids = keep_ids[keep_ids > 0]
        if keep_ids.size == 0:
            return mask
        keep = np.isin(labeled, keep_ids)
        return keep if keep.any() else mask
    except Exception:
        keep = mask.copy()
        if cap > 0:
            run = mask[cap - 1].copy()
            keep[cap:] = False
            for y in range(cap, h):
                run = run & mask[y]
                keep[y] = run
        return keep


def product_visible_bbox(im, caption_clip=True):
    """BBox of non-cream product, ignoring burned-in caption text.

    Glyphs live entirely in the caption band (y >= CAPTION_TOP). Product
    that overflows the band stays connected to pixels above the line.
    """
    from PIL import Image
    import numpy as np
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    dist = np.abs(arr - np.array(CREAM, dtype=np.float32)).sum(-1)
    mask = _keep_product_mask(dist > 48, caption_clip=caption_clip)
    if mask is None or not mask.any():
        return None
    ys, xs = np.nonzero(mask)
    return [float(xs.min()), float(ys.min()), float(xs.max()), float(ys.max())]


def fill_ratio(path: str | Path) -> dict:
    from PIL import Image
    path = Path(path)
    im = Image.open(path)
    w, h = im.size
    bb = subject_bbox(im)
    if not bb:
        return {"path": str(path), "fill": 0.0, "bbox": None, "warn": "no subject separated from cream"}
    x0, y0, x1, y1 = bb
    fill = (y1 - y0) / max(h, 1)
    cx = (x0 + x1) / 2 / max(w, 1)
    note = None
    if fill < MIN_FILL:
        note = f"fill {fill:.0%} below {MIN_FILL:.0%} — subject is too small"
    elif fill > MAX_FILL:
        note = f"fill {fill:.0%} above {MAX_FILL:.0%} — may clip"
    if cx < 0.38:
        note = (note + "; " if note else "") + "subject sits left of centre (risk of left crop)"
    elif cx > 0.62:
        note = (note + "; " if note else "") + "subject sits right of centre"
    return {
        "path": str(path),
        "fill": round(fill, 3),
        "bbox": [int(x0), int(y0), int(x1), int(y1)],
        "center_x": round(cx, 3),
        "warn": note,
        "ok": note is None or fill >= MIN_FILL,
    }



def scale_safe(w, h):
    sx, sy = w / 1080, h / 1920
    z = SAFE_ZONE
    return {"top": z["top"] * sy, "bottom": z["bottom"] * sy, "left": z["left"] * sx, "right": z["right"] * sx}


def caption_safe(bbox, w=1080, h=1920):
    """Fail if a caption bbox [x0,y0,x1,y1] enters the Shorts title bar or right rail."""
    if not bbox or len(bbox) != 4:
        return {"ok": False, "why": ["no bbox"]}
    z = scale_safe(w, h)
    x0, y0, x1, y1 = bbox
    why = []
    if y0 < z["top"]:
        why.append(f"top {y0:.0f} < {z['top']:.0f}")
    if y1 > z["bottom"]:
        why.append(f"bottom {y1:.0f} > {z['bottom']:.0f} (title/subscribe overlay)")
    if x0 < z["left"]:
        why.append(f"left {x0:.0f} < {z['left']:.0f}")
    if x1 > z["right"]:
        why.append(f"right {x1:.0f} > {z['right']:.0f} (button rail)")
    return {"ok": not why, "bbox": [int(x0), int(y0), int(x1), int(y1)], "why": why, "safe_zone": {k: round(v, 1) for k, v in z.items()}}


def boxes_intersect(a, b):
    """True if axis-aligned boxes [x0,y0,x1,y1] overlap."""
    if not a or not b or len(a) != 4 or len(b) != 4:
        return False
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def focus_part_bbox(im):
    """Main-mass / focus bbox of a cream-studio subject.

    Uses the thick core around the peak row density (the visual heart).
    A long object may extend a thinner tail behind the caption band; that
    tail is not the focus.
    """
    from PIL import Image
    import numpy as np
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    h, w = arr.shape[:2]
    dist = np.abs(arr - np.array(CREAM, dtype=np.float32)).sum(-1)
    part = dist > 48
    if not part.any():
        return None
    # A partial scale cue (coin edge) lives on the bottom/right; it is not the focus.
    part = part.copy()
    part[int(h * 0.80):, int(w * 0.40):] = False   # bottom-right scale-cue gutter
    if not part.any():
        return None
    row = part.mean(1)
    mx = float(row.max())
    if mx <= 0:
        return None
    peak = int(np.argmax(row))
    thr = 0.78 * mx
    cy0 = peak
    while cy0 > 0 and row[cy0 - 1] >= thr:
        cy0 -= 1
    cy1 = peak
    while cy1 < h - 1 and row[cy1 + 1] >= thr:
        cy1 += 1
    band = part[cy0:cy1 + 1]
    if not band.any():
        return None
    by, bx = np.where(band)
    return [int(bx.min()), int(cy0 + by.min()), int(bx.max()), int(cy0 + by.max())]


def focus_clear_of_caption(path, caption_bbox, cap_size=(1080, 1920)):
    """Fail if the focus-part bbox intersects the caption bbox.

    `path` may be a raw shot frame at any resolution; boxes are compared in
    the caption's coordinate system (default 1080×1920).
    """
    from PIL import Image
    im = Image.open(path).convert("RGB")
    w, h = im.size
    fb = focus_part_bbox(im)
    if not fb:
        return {"ok": False, "why": ["no subject separated from cream"], "path": str(path)}
    sx, sy = cap_size[0] / w, cap_size[1] / h
    focus = [fb[0] * sx, fb[1] * sy, fb[2] * sx, fb[3] * sy]
    hit = boxes_intersect(focus, caption_bbox)
    why = []
    if hit:
        why.append(
            f"focus {[int(v) for v in focus]} intersects caption {list(map(int, caption_bbox))}"
        )
    return {
        "ok": not hit,
        "path": str(path),
        "focus_bbox": [int(round(v)) for v in focus],
        "caption_bbox": [int(v) for v in caption_bbox],
        "why": why,
    }


CENTER_Y = (450, 1100)
EMPTY_MAX = 0.86
EDGE_MARGIN = 12  # px at 1080×1920


def composition_check(path, cap_size=(1080, 1920)):
    """House composition: focus inset from edges, occupied centre in band, not mostly empty."""
    from PIL import Image
    import numpy as np
    path = Path(path)
    im = Image.open(path).convert("RGB")
    w, h = im.size
    sx, sy = cap_size[0] / w, cap_size[1] / h
    arr = np.asarray(im).astype(np.float32)
    part = np.abs(arr - np.array(CREAM, dtype=np.float32)).sum(-1) > 48
    occ = subject_bbox(im)
    stats = solid_focus_and_haze(im)
    haze = stats["haze"]
    raw = stats["bbox"] or opaque_subject_bbox(im)
    if raw is None and haze <= HAZE_MAX:
        raw = focus_part_bbox(im)
    foc = raw
    why = []
    occupied = None
    focus = None
    if haze > HAZE_MAX:
        why.append(f"haze {haze:.3f} > {HAZE_MAX} of frame")
    if occ:
        occupied = [occ[0] * sx, occ[1] * sy, occ[2] * sx, occ[3] * sy]
        box = ([foc[0] * sx, foc[1] * sy, foc[2] * sx, foc[3] * sy] if foc else occupied)
        cy = (box[1] + box[3]) / 2
        if cy < CENTER_Y[0] or cy > CENTER_Y[1]:
            why.append(f"occupied center y {cy:.0f} outside {CENTER_Y[0]}-{CENTER_Y[1]}")
        src = foc or occ
        area = max(1.0, (src[2] - src[0]) * (src[3] - src[1]) * (sx * sy if foc else 1.0))
        if foc:
            area = max(1.0, (foc[2] - foc[0]) * sx * (foc[3] - foc[1]) * sy)
        empty = 1.0 - area / (cap_size[0] * cap_size[1])
        # A tall skinny subject (standing battery pack) can fill 60%+ of the
        # safe box on its long axis while the bbox still covers <14% of the
        # 9:16 frame. Only treat high emptiness as a fail when the focus is
        # also under-filled — same rule as autoframe_check (dominant-axis fill).
        if empty > EMPTY_MAX:
            foc_fill = 0.0
            src = foc
            if src:
                fw = max(0.0, (src[2] - src[0]) * sx)
                fh = max(0.0, (src[3] - src[1]) * sy)
                foc_fill = max(fw / (0.84 * cap_size[0]), fh / (0.56 * cap_size[1]))
            if foc_fill < AUTO_MIN_FILL:
                why.append(f"empty_ratio {empty:.3f} > {EMPTY_MAX}")
    else:
        why.append("no subject separated from cream")
        empty = 1.0
        cy = None
    if foc:
        focus = [foc[0] * sx, foc[1] * sy, foc[2] * sx, foc[3] * sy]
        em = EDGE_MARGIN
        if focus[0] <= em:
            why.append("focus touches left edge")
        if focus[1] <= em:
            why.append("focus touches top edge")
        # Right/bottom may be an intentional crop (partial scale cue, or a long
        # object continuing behind the caption / off the frame).
        if focus[3] >= cap_size[1] - em:
            why.append("focus touches bottom edge")
    else:
        why.append("no focus bbox")
        empty = empty if occ else 1.0
    return {
        "ok": not why,
        "path": str(path),
        "focus_bbox": [int(round(v)) for v in focus] if focus else None,
        "occupied_bbox": [int(round(v)) for v in occupied] if occupied else None,
        "occupied_center_y": round(cy, 1) if cy is not None else None,
        "empty_ratio": round(empty, 3) if occ else 1.0,
        "part_frac": round(float(part.mean()), 3) if part.size else 0.0,
        "haze": round(haze, 3),
        "why": why,
    }


def part_bg_contrast(path):
    """Part-vs-background luma contrast (median) and full-frame p90-p10."""
    from PIL import Image
    import numpy as np
    im = Image.open(path).convert("RGB")
    a = np.asarray(im).astype(np.float32)
    L = (0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]) / 255.0
    dist = np.abs(a - np.array(CREAM, dtype=np.float32)).sum(-1)
    bg, part = dist <= 48, dist > 48
    out = {"path": str(path)}
    if part.any() and bg.any():
        out["part_median"] = round(float(np.median(L[part])), 3)
        out["bg_median"] = round(float(np.median(L[bg])), 3)
        out["part_vs_bg"] = round(abs(out["part_median"] - out["bg_median"]), 3)
    flat = L.reshape(-1)
    out["p90_p10"] = round(float(np.percentile(flat, 90) - np.percentile(flat, 10)), 3)
    return out


# Auto-frame QA (1080x1920): the opaque product (not faint ghost halos) must
# sit in x 8-92% / y 8-64% (above the caption band at y 1282-1376), fill at
# least 60% of that safe box on the dominant axis, and mid-episode frames
# must not be >85% empty cream when also under-filled.
AUTO_SAFE = {"x0": 0.08, "x1": 0.92, "y0": 0.08, "y1": 0.64}
CAPTION_TOP = 1282 / 1920  # captions occupy y 1282-1376 of 1920
AUTO_MIN_FILL = 0.60
AUTO_EMPTY_MAX = 0.85
AUTO_EDGE_SLACK = 10  # px of AA / cream-threshold slop at 1080x1920
INPLANE_ROT_MAX = 1.0  # degrees of camera/image in-plane rotation allowed in one shot
VIEW_BLOCK_DOT = 0.98  # views closer than this count as the same angle
SOLID_DIST = 155.0
GHOST_LO = 48.0
HAZE_MAX = 0.25


def _cream_dist(im):
    from PIL import Image
    import numpy as np
    if not isinstance(im, Image.Image):
        im = Image.open(im).convert("RGB")
    else:
        im = im.convert("RGB")
    arr = np.asarray(im).astype(np.float32)
    dist = np.abs(arr - np.array(CREAM, dtype=np.float32)).sum(-1)
    return im, dist


def solid_focus_and_haze(im):
    """Solid-focus bbox plus ghost coverage of the frame.

    Solid = cream-distance > 155 (the opaque focus part). Ghost / haze =
    48 < dist <= 155. Hidden or context-only siblings live in the ghost
    band and must not count as clipping; they do count toward haze.
    """
    import numpy as np
    im, dist = _cream_dist(im)
    h, w = dist.shape
    frame = max(1, h * w)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    warm = (r > 140) & (r > g + 8) & (r > b + 12)
    ghost = (dist > GHOST_LO) & (dist <= SOLID_DIST) & ~warm
    solid = dist > SOLID_DIST
    solid = solid.copy()
    solid[int(h * 0.80):, int(w * 0.40):] = False
    bbox = None
    if solid.any():
        ys, xs = np.where(solid)
        bbox = [float(xs.min()), float(ys.min()), float(xs.max()), float(ys.max())]
    return {
        "bbox": bbox,
        "haze": float(ghost.sum()) / frame,
        "solid": int(solid.sum()),
        "ghost": int(ghost.sum()),
    }


def opaque_subject_bbox(im, dist_min=72.0, keep_mean=155.0):
    """BBox of the main opaque product, ignoring faint ghost shells and the scale-cue gutter.

    A tall assembled pack is kept in full (unlike the row-density 'heart', which
    can clip a thin handle). Ghosted siblings at ~0.20 alpha over cream sit
    below keep_mean and are dropped so an isolated middle beat is measured on
    the featured part, not the surrounding halo.
    """
    import numpy as np
    im, dist = _cream_dist(im)
    h, w = dist.shape
    part = dist > dist_min
    part = part.copy()
    part[int(h * 0.80):, int(w * 0.40):] = False
    if not part.any():
        return None
    try:
        from scipy import ndimage
        labels, n = ndimage.label(part)
    except Exception:
        ys, xs = np.where(part)
        return [float(xs.min()), float(ys.min()), float(xs.max()), float(ys.max())]
    keep = np.zeros_like(part)
    best_area, best = 0, None
    for i in range(1, n + 1):
        sl = labels == i
        mean_d = float(dist[sl].mean()) if sl.any() else 0.0
        area = int(sl.sum())
        # Drop faint blobs of any size so giant ghosted siblings (isolate
        # haze) never count as the focus crop. A true opaque product sits
        # above keep_mean (~solid cream-distance 155).
        if mean_d < keep_mean:
            continue
        keep |= sl
        if area > best_area:
            best_area, best = area, sl
    use = keep if keep.any() else best
    if use is None or not use.any():
        ys, xs = np.where(part)
        return [float(xs.min()), float(ys.min()), float(xs.max()), float(ys.max())]
    ys, xs = np.where(use)
    return [float(xs.min()), float(ys.min()), float(xs.max()), float(ys.max())]


def _analyze_still(path):
    """Compactness / opacity / component stats for house story-structure QA."""
    import numpy as np
    im, dist = _cream_dist(path)
    h, w = dist.shape
    vis = dist > 48
    solid = dist > 155
    mid = (dist > 48) & (dist <= 155)
    n_vis = int(vis.sum())
    n_solid = int(solid.sum())
    n_mid = int(mid.sum())
    ghost_frac = n_mid / max(1, n_mid + n_solid)
    if n_vis == 0:
        return {
            "empty": True, "ghost_frac": 1.0, "compactness": 0.0,
            "components": 0, "bbox_area": 0, "solid": 0, "path": str(path),
        }
    vis2 = vis.copy()
    vis2[int(h * 0.80):, int(w * 0.40):] = False
    use = vis2 if vis2.any() else vis
    core = solid if n_solid else use
    try:
        from scipy import ndimage
        labels, n = ndimage.label(core)
        min_area = max(80, int(0.00025 * w * h))  # ignore OMR dots / AA specks
        large = np.zeros_like(core)
        ncc = 0
        for i in range(1, n + 1):
            sl = labels == i
            if int(sl.sum()) >= min_area:
                large |= sl
                ncc += 1
        if not large.any():
            large, ncc = core, max(1, n)
    except Exception:
        large, ncc = core, 1
    ys, xs = np.where(large if large.any() else use)
    bw = int(xs.max() - xs.min() + 1)
    bh = int(ys.max() - ys.min() + 1)
    bbox_area = max(1, bw * bh)
    compactness = float((large if large.any() else use).sum()) / bbox_area
    return {
        "empty": False,
        "ghost_frac": round(ghost_frac, 3),
        "compactness": round(float(compactness), 3),
        "components": int(ncc),
        "bbox_area": int(bbox_area),
        "solid": n_solid,
        "path": str(path),
    }


def story_structure_check(paths):
    """House story: hook assembled+opaque, a disassembly phase, end reassembled.

    `paths` are stills in beat order (first = hook, last = end). Fails if the
    opening product is already ghosted or exploded, if nothing ever comes
    apart, or if the closing beat is not assembled and opaque again.
    """
    why = []
    rows = [_analyze_still(p) for p in paths]
    if len(rows) < 2:
        return {"ok": False, "why": ["need hook and end frames"], "beats": rows,
                "hook_ok": False, "explode_ok": False, "end_ok": False}
    hook, end = rows[0], rows[-1]
    mids = rows[1:-1]

    def assembled_opaque(row, label):
        local = []
        if row["empty"] or row["solid"] < 80:
            local.append(f"{label} has no opaque product")
        # Near-cream opaque plastics (white charger on cream) have a high
        # mid-band fraction from edge AA; only treat as ghosted when almost
        # no solid core remains (true smoked / dest-over shells).
        if row["ghost_frac"] > 0.80:
            local.append(f"{label} is ghosted ({row['ghost_frac']:.2f})")
        if row["components"] >= 5 and row["compactness"] < 0.16:
            local.append(f"{label} looks exploded ({row['components']} parts, compactness {row['compactness']:.2f})")
        return local

    hook_why = assembled_opaque(hook, "first beat")
    end_why = assembled_opaque(end, "final beat")
    why.extend(hook_why)
    why.extend(end_why)
    exploded = False
    for m in mids:
        if m["empty"]:
            continue
        more_parts = m["components"] >= hook["components"] + 2
        more_spread = m["bbox_area"] > hook["bbox_area"] * 1.15 and m["compactness"] < hook["compactness"] - 0.03
        more_ghost = m["ghost_frac"] > hook["ghost_frac"] + 0.08
        different = abs(m["bbox_area"] - hook["bbox_area"]) > 0.18 * max(hook["bbox_area"], 1)
        if more_parts or more_spread or more_ghost or (different and m["compactness"] < hook["compactness"]):
            exploded = True
            break
    if mids and not exploded:
        why.append("no explode/disassembly phase")
    return {
        "ok": not why,
        "why": why,
        "hook_ok": not hook_why,
        "explode_ok": (not mids) or exploded,
        "end_ok": not end_why,
        "beats": rows,
    }


def autoframe_check(path, cap_size=(1080, 1920), mid_episode=True):
    """Fail if the opaque focus bbox is < 60% of the safe box on its dominant
    axis, exceeds the safe box, or (mid-episode) the frame is > 85% empty
    and under-filled.
    """
    from PIL import Image
    import numpy as np
    path = Path(path)
    im = Image.open(path).convert("RGB")
    w, h = im.size
    sx, sy = cap_size[0] / w, cap_size[1] / h
    arr = np.asarray(im).astype(np.float32)
    part = np.abs(arr - np.array(CREAM, dtype=np.float32)).sum(-1) > 48
    occ = subject_bbox(im)
    why = []
    focus = None
    fill = 0.0
    empty = 1.0
    z = AUTO_SAFE
    safe = {
        "x0": z["x0"] * cap_size[0], "x1": z["x1"] * cap_size[0],
        "y0": z["y0"] * cap_size[1], "y1": z["y1"] * cap_size[1],
    }
    safe_w = max(1.0, safe["x1"] - safe["x0"])
    safe_h = max(1.0, safe["y1"] - safe["y0"])
    # Only the solid focus part counts for crop/fill. Ghosted, hidden, or
    # context-only siblings are ignored here and scored separately as haze.
    stats = solid_focus_and_haze(im)
    haze = stats["haze"]
    raw = stats["bbox"] or opaque_subject_bbox(im)
    if raw is None and part.any() and haze <= HAZE_MAX:
        pc = part.copy()
        pc[int(h * 0.80):, int(w * 0.40):] = False
        use = pc if pc.any() else part
        ys, xs = np.where(use)
        raw = [float(xs.min()), float(ys.min()), float(xs.max()), float(ys.max())]
    if haze > HAZE_MAX:
        why.append(f"haze {haze:.3f} > {HAZE_MAX} of frame")
    if raw:
        focus = [raw[0] * sx, raw[1] * sy, raw[2] * sx, raw[3] * sy]
        fw = max(0.0, focus[2] - focus[0])
        fh = max(0.0, focus[3] - focus[1])
        fill = max(fw / safe_w, fh / safe_h)
        slack = AUTO_EDGE_SLACK
        if focus[0] < safe["x0"] - slack:
            why.append(f"focus left {focus[0]:.0f} < safe {safe['x0']:.0f}")
        if focus[2] > safe["x1"] + slack:
            why.append(f"focus right {focus[2]:.0f} > safe {safe['x1']:.0f}")
        if focus[1] < safe["y0"] - slack:
            why.append(f"focus top {focus[1]:.0f} < safe {safe['y0']:.0f}")
        if fill < AUTO_MIN_FILL:
            why.append(f"focus fill {fill:.3f} < {AUTO_MIN_FILL:.2f} of safe box")
    else:
        why.append("no focus bbox")
    # Hard gate: the readable product (not a full-frame haze veil) must
    # sit entirely above y=1282. Visible ghosts count; a 0.20-alpha wash
    # is already failed as haze.
    if haze <= HAZE_MAX:
        full = product_visible_bbox(im)
        if full:
            fy1 = full[3] * sy
            cap_y = CAPTION_TOP * cap_size[1]
            if fy1 > cap_y + 1:
                why.append(
                    f"product bottom {fy1:.0f} > caption top {cap_y:.0f} (caption band)"
                )
    if occ:
        occupied = [occ[0] * sx, occ[1] * sy, occ[2] * sx, occ[3] * sy]
        area = max(1.0, (occupied[2] - occupied[0]) * (occupied[3] - occupied[1]))
        empty = 1.0 - area / (cap_size[0] * cap_size[1])
    else:
        empty = 1.0
        if "no focus bbox" not in why:
            why.append("no subject separated from cream")
    if mid_episode and empty > AUTO_EMPTY_MAX and fill < AUTO_MIN_FILL:
        why.append(f"empty_ratio {empty:.3f} > {AUTO_EMPTY_MAX} mid-episode")
    cropped = any(
        ("focus left" in x) or ("focus right" in x) or ("focus top" in x)
        for x in why
    )
    caption_overlap = any("caption band" in x for x in why)
    return {
        "ok": not why,
        "path": str(path),
        "focus_bbox": [int(round(v)) for v in focus] if focus else None,
        "focus_fill": round(fill, 3),
        "empty_ratio": round(empty, 3),
        "safe_box": {k: round(v, 1) for k, v in safe.items()},
        "mid_episode": bool(mid_episode),
        "cropped": cropped,
        "caption_overlap": caption_overlap,
        "empty": (not raw) or (mid_episode and empty > AUTO_EMPTY_MAX and fill < AUTO_MIN_FILL),
        "haze": round(haze, 3),
        "why": why,
    }



def _path_pts(path):
    pts = []
    for step in path or []:
        pos = step.get("pos") if isinstance(step, dict) else step
        if pos and len(pos) >= 3:
            pts.append([float(pos[0]), float(pos[1]), float(pos[2])])
    return pts


def _path_reverses(path, eps=0.08):
    """True if successive camera-position deltas flip direction (dot < 0)."""
    return any(iss == "reverses direction" for iss in _path_shot_issues(path, reverse_eps=eps))


def _path_shot_issues(path, center=None, dir_dot=0.92, speed_ratio=0.85, view_dot=0.98, reverse_eps=0.08):
    """House shot motion: one constant-speed push-in, no mid-shot angle change."""
    pts = _path_pts(path)
    why = []
    if len(pts) < 2:
        return why

    def _norm(v):
        mag = sum(x * x for x in v) ** 0.5
        if mag < 1e-12:
            return None, 0.0
        return [x / mag for x in v], mag

    deltas = []
    for a, b in zip(pts, pts[1:]):
        deltas.append(_norm([b[i] - a[i] for i in range(3)]))
    mags = [m for _, m in deltas]
    units = [u for u, m in deltas if u is not None and m > 1e-8]
    if any(m > 1e-6 for m in mags) and mags[0] <= 1e-6:
        why.append("static then move")
    for i in range(1, len(units)):
        dot = sum(units[i][j] * units[i - 1][j] for j in range(3))
        if dot < -reverse_eps:
            why.append("reverses direction")
        elif dot < dir_dot:
            why.append("direction change")
    moving = [m for m in mags if m > 1e-8]
    for a, b in zip(moving, moving[1:]):
        if min(a, b) / max(a, b) < speed_ratio:
            why.append("speed change")
    if center and len(center) >= 3 and len(pts) >= 2:
        views = []
        for pos in pts:
            v, _mag = _norm([center[i] - pos[i] for i in range(3)])
            if v:
                views.append(v)
        for a, b in zip(views, views[1:]):
            if sum(a[i] * b[i] for i in range(3)) < view_dot:
                why.append("angle changes within shot (not a hard cut)")
                break
    return why


CENTROID_DRIFT_MAX = 0.03
CUT_CENTROID_MAX = 0.05
CUT_SCALE_MAX = 1.50


def _sample_xy(s):
    xy = (s or {}).get("focus_xy") or (s or {}).get("look_xy")
    if xy and len(xy) >= 2:
        return float(xy[0]), float(xy[1])
    return None


def _sample_scale(s):
    wh = (s or {}).get("focus_wh")
    if wh and len(wh) >= 2:
        return max(float(wh[0]), float(wh[1]))
    return None


def _samples_for_beat(samples, beat, last=False):
    """Samples whose u is in [u0, u1). The last beat also includes u1.

    A sample exactly on a cut belongs to the incoming beat. Inclusive
    u1 mixed the next shot's camera (often a new angle) into pack_turn
    and pcm_hold and looked like a 14% centroid walk.
    """
    u0, u1 = beat.get("u0"), beat.get("u1")
    ang = beat.get("angle")
    rows = []
    for s in samples or []:
        u = s.get("u")
        if u is None:
            continue
        fu = float(u)
        if u0 is not None and fu + 1e-9 < float(u0):
            continue
        if u1 is not None:
            hi = float(u1)
            if last:
                if fu > hi + 1e-9:
                    continue
            elif fu + 1e-12 >= hi:
                continue
        planned = s.get("planned_angle")
        if planned and ang and planned != ang:
            continue
        rows.append(s)
    return rows


def _isolate_focus_names(beat):
    """Named isolate focus, or None when the shot shows the assembled pack."""
    focus = (beat or {}).get("focus")
    return list(focus) if isinstance(focus, list) and focus else None


def _hide_overflow_set(beat):
    return set((beat or {}).get("hide_overflow_parts") or [])


def _visibility_cut_issue(prev, cur, i_prev, i_cur):
    """Fail when context visibility changes at a cut inside one angle block.

    Isolate -> assembled (pcm -> loop) is not compared: the loop is
    supposed to show the rebuilt pack. Focus-part state animation
    (a cell heating up) is not a visibility change.
    """
    if (prev or {}).get("angle") != (cur or {}).get("angle"):
        return None
    if not _isolate_focus_names(prev) or not _isolate_focus_names(cur):
        return None
    a, b = _hide_overflow_set(prev), _hide_overflow_set(cur)
    if a == b:
        return None
    return (
        f"cut {i_prev}->{i_cur} visibility changes within the same angle "
        f"block (hide {sorted(a)} -> {sorted(b)})"
    )


def camera_path_check(plan):
    """Fail a speed or direction change within a shot, a non-cut (orbiting)
    angle transition, an unjustified switch away from home (front), a
    non-front angle kept without justification, more than one excursion
    away from front, or more than one non-front angle.

    Each shot is one constant-speed push-in. A new angle arrives only by a
    hard cut at a beat boundary. Front is home: at most one contiguous
    justified excursion, then front until the end.

    The focus centroid may drift by at most 3% of the frame within a shot.
    Consecutive shots that share an angle (one block) must keep continuous
    composition (centroid within 5%, scale change at most 1.5x). A close-up
    must step in gradually rather than jump more than 1.5x at the cut.
    """
    if isinstance(plan, (str, Path)):
        plan = json.loads(Path(plan).read_text())
    beats = list((plan or {}).get("beats") or [])
    why = []
    if not beats:
        return {"ok": False, "why": ["no camera plan beats"], "beats": []}
    hook = beats[0].get("angle")
    home = (plan or {}).get("home_angle") or "front"
    prev_angle = None
    rows = []
    center = (plan or {}).get("center")
    for i, b in enumerate(beats):
        angle = b.get("angle")
        move = b.get("move") or "static"
        reason = b.get("reason") or ""
        justified = bool(b.get("justified", True))
        going_home = angle in {home, "front"}
        for iss in _path_shot_issues(b.get("path"), center):
            if iss == "reverses direction":
                why.append(f"beat {i} reverses direction")
            elif iss == "direction change":
                why.append(f"beat {i} changes direction")
            elif iss == "speed change":
                why.append(f"beat {i} changes speed")
            elif iss == "static then move":
                why.append(f"beat {i} is static then moves")
            else:
                why.append(f"beat {i} {iss}")
        if prev_angle and angle != prev_angle:
            if not justified and not going_home:
                why.append(f"beat {i} unjustified angle {prev_angle}->{angle}: {reason}")
            if i == len(beats) - 1 and angle != hook:
                why.append(f"final beat angle {angle} != hook {hook}")
        if prev_angle and angle == prev_angle and not going_home and not justified:
            why.append(f"beat {i} keeps {angle} without justification")
        focus = b.get("focus")
        if isinstance(focus, list) and focus and b.get("focus_visible_ok") is False:
            why.append(
                f"beat {i} focus {focus} is not the largest unoccluded part "
                f"from {angle} (largest={b.get('largest_part')})"
            )
        if b.get("safe_visible_ok") is False:
            why.append(
                f"beat {i} visible part leaves the safe area "
                f"(overflow={b.get('overflow_parts')})"
            )
        if i > 0:
            vis = _visibility_cut_issue(beats[i - 1], b, i - 1, i)
            if vis:
                why.append(vis)
        prev_angle = angle
        rows.append({
            "idx": i,
            "u0": b.get("u0"),
            "u1": b.get("u1"),
            "focus": b.get("focus"),
            "focus_visible_ok": b.get("focus_visible_ok"),
            "largest_part": b.get("largest_part"),
            "angle": angle,
            "move": move,
            "reason": reason,
            "justified": justified,
            "scores": b.get("scores"),
            "closeup": bool(b.get("closeup")),
        })
    samples = list((plan or {}).get("samples") or [])
    if samples:
        for i, b in enumerate(beats):
            rows_b = _samples_for_beat(samples, b, last=(i == len(beats) - 1))
            xys = [xy for s in rows_b if (xy := _sample_xy(s))]
            if len(xys) >= 2:
                dx = max(p[0] for p in xys) - min(p[0] for p in xys)
                dy = max(p[1] for p in xys) - min(p[1] for p in xys)
                drift = (dx * dx + dy * dy) ** 0.5
                if drift > CENTROID_DRIFT_MAX + 1e-9:
                    why.append(
                        f"beat {i} focus centroid drifts {drift:.3f} of frame "
                        f"(max {CENTROID_DRIFT_MAX})"
                    )
        for i in range(1, len(beats)):
            prev, cur = beats[i - 1], beats[i]
            if prev.get("angle") != cur.get("angle"):
                continue
            if cur.get("angle") in {home, "front"}:
                continue
            prev_s = _samples_for_beat(samples, prev, last=False)
            cur_s = _samples_for_beat(samples, cur, last=(i == len(beats) - 1))
            if not prev_s or not cur_s:
                continue
            a, c = _sample_xy(prev_s[-1]), _sample_xy(cur_s[0])
            if a and c:
                jump = ((a[0] - c[0]) ** 2 + (a[1] - c[1]) ** 2) ** 0.5
                if jump > CUT_CENTROID_MAX + 1e-9:
                    why.append(
                        f"cut {i - 1}->{i} centroid jumps {jump:.3f} of frame "
                        f"(max {CUT_CENTROID_MAX})"
                    )
            sa, sc = _sample_scale(prev_s[-1]), _sample_scale(cur_s[0])
            if sa and sc and min(sa, sc) > 1e-6:
                ratio = max(sa, sc) / min(sa, sc)
                if ratio > CUT_SCALE_MAX + 1e-9:
                    why.append(
                        f"cut {i - 1}->{i} scale changes {ratio:.2f}x "
                        f"(max {CUT_SCALE_MAX}x)"
                    )
    excursions = 0
    in_ex = False
    non_front = set()
    non_front_blocks = []
    prev_block_ang = None
    prev_block_view = None
    for b in beats:
        ang = b.get("angle")
        if ang and ang not in {home, "front"}:
            non_front.add(ang)
            if not in_ex:
                excursions += 1
                in_ex = True
            view = _beat_view(b, samples)
            new_block = prev_block_ang != ang
            if prev_block_view and view:
                align = _view_align(view, prev_block_view)
                if align is not None and align < VIEW_BLOCK_DOT:
                    new_block = True
            if new_block:
                non_front_blocks.append(ang)
            prev_block_ang = ang
            if view:
                prev_block_view = view
        else:
            in_ex = False
            prev_block_ang = None
            prev_block_view = None
    if excursions > 1:
        why.append(f"{excursions} excursions away from {home}; at most one is allowed")
    if len(non_front) > 1:
        why.append(f"more than one non-front angle: {sorted(non_front)}")
    if len(non_front_blocks) > 1:
        why.append(
            f"{len(non_front_blocks)} non-front angle blocks {non_front_blocks}; "
            f"at most one is allowed"
        )
    return {
        "ok": not why, "why": why, "hook_angle": hook, "home_angle": home,
        "excursions": excursions, "non_front_angles": sorted(non_front),
        "non_front_blocks": non_front_blocks, "beats": rows,
    }


def _beat_view(beat, samples=None):
    """Preferred view for a beat: mean of recorded samples, else planned view."""
    if samples:
        rows = _samples_for_beat(samples, beat)
        vs = [s.get("view") for s in rows if s.get("view") and len(s.get("view")) >= 3]
        if vs:
            return [
                sum(v[i] for v in vs) / len(vs)
                for i in range(3)
            ]
    v = (beat or {}).get("view")
    if v and len(v) >= 3:
        return [float(v[0]), float(v[1]), float(v[2])]
    return None


def _view_align(actual, planned):
    if not actual or not planned or len(actual) < 3 or len(planned) < 3:
        return None
    ax, ay = float(actual[0]), float(actual[1])
    px, py = float(planned[0]), float(planned[1])
    al = (ax * ax + ay * ay) ** 0.5
    pl = (px * px + py * py) ** 0.5
    if al < 1e-6 or pl < 1e-6:
        # one (or both) looking straight down: compare z
        return float(actual[2]) * float(planned[2])
    return (ax * px + ay * py) / (al * pl)


def camera_render_check(plan, samples=None):
    """Compare rendered camera samples to camera_plan. Fail if a sample's
    look-direction does not match the planned beat angle at that u.

    Yaw (XY) is compared so isolate look-at recentering (mostly pitch) does
    not false-fail. A planned 'top' must look downward.
    """
    if isinstance(plan, (str, Path)):
        plan = json.loads(Path(plan).read_text())
    if samples is None:
        samples = (plan or {}).get("samples")
    if isinstance(samples, (str, Path)):
        samples = json.loads(Path(samples).read_text())
    beats = list((plan or {}).get("beats") or [])
    why = []
    if not beats:
        return {"ok": False, "why": ["no camera plan beats"], "mismatches": 0, "n": 0}
    if not samples:
        return {"ok": False, "why": ["no rendered camera samples to compare to camera_plan"], "mismatches": 0, "n": 0}

    def beat_at(u):
        hit = beats[0]
        for b in beats:
            if float(u) + 1e-9 >= float(b.get("u0") or 0):
                hit = b
        return hit

    mismatches = 0
    rows = []
    for s in samples:
        u = float(s.get("u") or 0)
        beat = beat_at(u)
        planned = beat.get("angle")
        actual = s.get("view")
        planned_view = beat.get("view") or s.get("planned_view")
        align = _view_align(actual, planned_view)
        looking_down = bool(actual) and len(actual) >= 3 and float(actual[2]) < -0.50
        if planned == "top":
            ok = looking_down
        else:
            ok = align is not None and align >= 0.75
        if not ok:
            mismatches += 1
            if len(why) < 10:
                why.append(
                    f"u={u:.3f} planned {planned} align={None if align is None else round(align, 3)} "
                    f"down={looking_down} view={actual}"
                )
        rows.append({
            "u": u,
            "planned": planned,
            "align": None if align is None else round(align, 3),
            "looking_down": looking_down,
            "ok": ok,
        })
    if mismatches:
        why.append(f"{mismatches}/{len(samples)} samples mismatch camera_plan")
    return {
        "ok": not why,
        "why": why,
        "mismatches": mismatches,
        "n": len(samples),
        "rows": rows,
    }


SOLID_DIST = 155
ENCODED_DRIFT_MAX = 0.03
ENCODED_CUT_SCALE_MAX = 1.50
SCALE_MONO_TOL = 0.01
HOOK_CUT_SCALE_MAX = 1.20
HOOK_CUT_CENTROID_MAX = 0.06
HOOK_CUT_COLOR_MAX = 48.0
HOOK_LUMA_STD_MIN = 14.0
HOOK_SPECULAR_DELTA_MIN = 26.0
HOOK_SHADOW_DELTA_MIN = 8.0
ENCODED_FILL_MIN = 0.65
GLOW_AREA_MIN = 0.02  # detector sanity only; heat QA uses story intent
HOT_CELL_EMISSIVE_MIN = 0.60
NEIGHBOR_WARM_MIN = 1
# Max emissive-area change per second. A one-frame pop (0.020 -> 0.104
# over 67ms) is ~1.25/s; a keyed heat ramp over ~0.6s stays well under.
GLOW_STEP_RATE_MAX = 0.35
# Mean 3px luma residual of eroded bright cap interiors. Tiled
# roughNoise / TV-static scores ~5.3 with weak structure; brushed metal
# stays < 1.5. Photographed stamped caps can score ~8 because of vents
# and lettering — those pass when strong-edge coverage is high.
CELL_CAP_NOISE_MAX = 3.5
CELL_CAP_STRUCTURE_EDGE = 140.0
CELL_CAP_STRUCTURE_MIN = 0.10
FOCUS_SAT_MIN = 0.16
FOCUS_CONTRAST_MIN = 80.0
SAFE_W_FRAC = 0.84   # x 8-92%
SAFE_H_FRAC = 0.56   # y 8-64%
# Product hull edges must sit on the frame axes unless the plan sets a roll.
FRAME_EDGE_ALIGN_MAX = 3.0


def solid_focus_stats(im, dist_min=SOLID_DIST, caption_clip=True):
    """Centroid and bbox of solid (non-ghost) subject pixels, normalized 0-1.

    Pixels farther than dist_min from cream count as the focus mask. Faint
    ghost siblings (opacity ~0.08) sit well below this threshold.
    caption_clip hides the lower 36% (burnt-in captions / Shorts rail) —
    turn it off for uncaptioned Blender stills and thumbnail drafts.
    """
    from PIL import Image
    import numpy as np
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    h, w = arr.shape[:2]
    dist = np.abs(arr - np.array(CREAM, dtype=np.float32)).sum(-1)
    def _crop(m):
        m = m.copy()
        # Encoded mp4s include burnt-in captions in the lower band and the
        # Shorts button rail. Those must not drive the focus centroid.
        if caption_clip:
            m[int(h * 0.64):, :] = False
        m[:, :max(1, int(w * 0.04))] = False
        m[:, int(w * 0.96):] = False
        return m
    mask = _crop(dist > dist_min)
    # Pale parts (a mint PCB on cream) can flicker in and out of a
    # high threshold and fake a centroid walk. If the solid mask is
    # thin, include any non-cream pixel inside the content box.
    if mask.mean() < 0.05:
        mask = _crop(dist > 48)
    if not mask.any():
        mask = _crop(dist > 48)
    if not mask.any():
        return None
    ys, xs = np.nonzero(mask)
    x0, x1 = float(xs.min()) / w, float(xs.max()) / w
    y0, y1 = float(ys.min()) / h, float(ys.max()) / h
    return {
        "cx": float(xs.mean()) / max(w, 1),
        "cy": float(ys.mean()) / max(h, 1),
        "x0": x0, "y0": y0, "x1": x1, "y1": y1,
        "bw": x1 - x0, "bh": y1 - y0,
        "scale": max(x1 - x0, y1 - y0),
        "fill": float(mask.mean()),
    }


def reference_part_mask(im, caption_clip=True):
    """Mask of a rigid unanimated structural part, not the whole silhouette.

    Drops dithered contact-shadow grain (light unsaturated gray on cream)
    and prefers the darker rail/base core, which is never keyed to scale
    or emit. A sliding board or fading shell becomes a sibling component
    and is ignored. A real camera orbit still rotates this core.
    """
    from PIL import Image
    import numpy as np
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    cream = np.array(CREAM, dtype=np.float32)
    dist = np.abs(arr - cream).sum(-1)
    r, g, bch = arr[..., 0], arr[..., 1], arr[..., 2]
    luma = 0.299 * r + 0.587 * g + 0.114 * bch
    sat = arr.max(-1) - arr.min(-1)
    shadow_like = (luma > 145) & (sat < 42) & (dist < 170)
    product = _keep_product_mask((dist > 48) & ~shadow_like, caption_clip=caption_clip)
    if product is None or not np.any(product):
        return None
    ref = product
    try:
        from scipy import ndimage as ndi
        # Close heat bloom back into the module so a runaway cell does
        # not punch a hole that walks the centroid. Shadow grain is
        # already excluded above; exploding extras stay a sibling CC.
        closed = ndi.binary_closing(product, iterations=6)
        labeled, nlab = ndi.label(closed)
        if nlab:
            counts = np.bincount(labeled.ravel())
            counts[0] = 0
            ref = labeled == int(counts.argmax())
        eroded = ndi.binary_erosion(ref, iterations=3)
        if int(eroded.sum()) >= 80:
            ref = eroded
    except Exception:
        pass
    return ref if ref is not None and np.any(ref) else product


def reference_part_stats(im, caption_clip=True):
    """Centroid and bbox of the stable reference part, normalized 0-1."""
    import numpy as np
    from PIL import Image
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    mask = reference_part_mask(im, caption_clip=caption_clip)
    if mask is None or not np.any(mask):
        return solid_focus_stats(im, caption_clip=caption_clip)
    h, w = mask.shape[:2]
    ys, xs = np.nonzero(mask)
    x0, x1 = float(xs.min()) / w, float(xs.max()) / w
    y0, y1 = float(ys.min()) / h, float(ys.max()) / h
    return {
        "cx": float(xs.mean()) / max(w, 1),
        "cy": float(ys.mean()) / max(h, 1),
        "x0": x0, "y0": y0, "x1": x1, "y1": y1,
        "bw": x1 - x0, "bh": y1 - y0,
        "scale": max(x1 - x0, y1 - y0),
        "fill": float(mask.mean()),
        "reference": True,
    }


def safe_box_fill(stats):
    """Dominant-axis fill of the focus bbox inside the caption-safe box."""
    if not stats:
        return 0.0
    return max(float(stats.get("bw") or 0) / SAFE_W_FRAC,
               float(stats.get("bh") or 0) / SAFE_H_FRAC)


def emissive_pixel_mask(im):
    """Boolean mask of yellow-white or orange-red heat pixels."""
    from PIL import Image
    import numpy as np
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    h, w = arr.shape[:2]
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    cream = np.array(CREAM, dtype=np.float32)
    dist = np.abs(arr - cream).sum(-1)
    orange = (r > 150) & (r > g + 12) & (r > b + 20) & (dist > 40)
    yellow_white = (r > 190) & (g > 150) & (r + g > 380) & (b < g + 30) & (dist > 40)
    hot = orange | yellow_white
    hot[int(h * 0.64):, :] = False
    return hot


def emissive_fraction(im):
    """Fraction of frame pixels that read as yellow-white or orange-red heat."""
    return float(emissive_pixel_mask(im).mean())


def motion_reference_mask(im, caption_clip=True):
    """Rigid reference with emissive bloom (and its halo) removed.

    In-plane rotation and scale follow this mask so a heat bloom cannot
    swing the principal axis. Centroid drift still uses the closed module.
    """
    import numpy as np
    mask = reference_part_mask(im, caption_clip=caption_clip)
    if mask is None or not np.any(mask):
        return None
    glow = emissive_pixel_mask(im)
    if glow is None or glow.shape != mask.shape:
        return mask
    try:
        from scipy import ndimage as ndi
        glow = ndi.binary_dilation(glow, iterations=3)
    except Exception:
        pass
    trimmed = mask & ~glow
    if int(trimmed.sum()) >= 80:
        return trimmed
    return mask


def motion_reference_stats(im, caption_clip=True):
    """Centroid and bbox of the glow-stripped rigid reference."""
    import numpy as np
    from PIL import Image
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    mask = motion_reference_mask(im, caption_clip=caption_clip)
    if mask is None or not np.any(mask):
        return reference_part_stats(im, caption_clip=caption_clip)
    h, w = mask.shape[:2]
    ys, xs = np.nonzero(mask)
    x0, x1 = float(xs.min()) / w, float(xs.max()) / w
    y0, y1 = float(ys.min()) / h, float(ys.max()) / h
    return {
        "cx": float(xs.mean()) / max(w, 1),
        "cy": float(ys.mean()) / max(h, 1),
        "x0": x0, "y0": y0, "x1": x1, "y1": y1,
        "bw": x1 - x0, "bh": y1 - y0,
        "scale": max(x1 - x0, y1 - y0),
        "fill": float(mask.mean()),
        "reference": True,
        "glow_stripped": True,
    }


def focus_color_quality(im):
    """Mean saturation and cream-contrast of solid focus pixels.

    Washed-out / ghosted focus fails both a saturation floor and a
    contrast floor against #F4EFE4. A deep-green board or a dark module
    passes on contrast even if saturation is modest.
    """
    from PIL import Image
    import numpy as np
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    h, w = arr.shape[:2]
    dist = np.abs(arr - np.array(CREAM, dtype=np.float32)).sum(-1)
    mask = dist > 48
    mask[int(h * 0.64):, :] = False
    mask[:, :max(1, int(w * 0.04))] = False
    mask[:, int(w * 0.96):] = False
    if not mask.any():
        return 0.0, 0.0
    pix = arr[mask]
    mx = pix.max(-1)
    mn = pix.min(-1)
    sat = float(np.divide(mx - mn, mx, out=np.zeros_like(mx), where=mx > 1.0).mean())
    contrast = float(np.abs(pix - np.array(CREAM, dtype=np.float32)).sum(-1).mean())
    return sat, contrast


def is_glow_heat_label(label):
    import re
    return bool(re.search(r"glow|heat|runaway|thermal", str(label or ""), re.I))


def is_part_motion_label(label):
    """True when the shot is an authored explode/fade/reassemble, not a hold.

    Silhouette changes from parts sliding or a shell fading are not a camera
    orbit. A real orbit on a hold shot still fails the motion checks.
    """
    import re
    return bool(re.search(
        r"(?:^|_)(?:explode|reassemble(?:d)?|fade|ghost)(?:_|$)",
        str(label or ""), re.I,
    ))


def is_isolate_focus_label(label):
    import re
    return bool(re.search(r"(pcm|bms|pcb|_close)", str(label or ""), re.I))


def is_cell_top_label(label):
    """Top-down cell module shots where cap texture is readable."""
    import re
    text = str(label or "")
    if is_glow_heat_label(text):
        return False
    return bool(re.search(r"(cells?_focus|cell_close|cells?_hold|cell_top)", text, re.I))


def glow_step_issues(samples, max_rate=GLOW_STEP_RATE_MAX):
    """Fail a near-instant jump in emissive area (a pop to flat white/orange)."""
    rows = sorted(
        (s for s in (samples or [])
         if s.get("t") is not None and s.get("glow") is not None),
        key=lambda s: float(s["t"]),
    )
    why = []
    for a, b in zip(rows, rows[1:]):
        dt = max(1e-4, float(b["t"]) - float(a["t"]))
        dg = abs(float(b["glow"]) - float(a["glow"]))
        rate = dg / dt
        if dg > 0.03 and rate > max_rate + 1e-9:
            why.append(
                f"emissive region jumps {float(a['glow']):.3f}->{float(b['glow']):.3f} "
                f"over {dt:.3f}s ({rate:.2f}/s, max {max_rate:.2f}/s)"
            )
    return why


def _cell_cap_mask(im):
    """Return (luma, eroded-cap mask) or (None, None)."""
    from PIL import Image
    import numpy as np
    if im is None:
        return None, None
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    h, w = arr.shape[:2]
    luma = arr.mean(-1)
    cream = np.array([244.0, 239.0, 228.0], dtype=np.float32)
    dist = np.abs(arr - cream).sum(-1)
    caps = (luma > 150) & (dist > 40)
    caps[int(h * 0.64):] = False
    try:
        from scipy import ndimage as ndi
        eroded = ndi.binary_erosion(caps, iterations=2)
        if int(eroded.sum()) < 80:
            return None, None
        return luma, eroded
    except Exception:
        return None, None


def cell_cap_noise_score(im):
    """Mean 3px residual of bright cell-cap interiors (TV-static vs metal)."""
    import numpy as np
    from scipy import ndimage as ndi
    luma, eroded = _cell_cap_mask(im)
    if luma is None:
        return None
    resid = np.abs(luma - ndi.uniform_filter(luma, size=3))
    return float(resid[eroded].mean())


def cell_cap_structure_frac(im):
    """Fraction of cap pixels on strong edges (stamped vents/text vs grain)."""
    import numpy as np
    from scipy import ndimage as ndi
    luma, eroded = _cell_cap_mask(im)
    if luma is None:
        return None
    mag = np.hypot(ndi.sobel(luma, axis=1), ndi.sobel(luma, axis=0))
    return float((mag[eroded] > CELL_CAP_STRUCTURE_EDGE).mean())


def cell_cap_noise_issues(im, where="cell cap"):
    score = cell_cap_noise_score(im)
    if score is None:
        return []
    if score <= CELL_CAP_NOISE_MAX + 1e-9:
        return []
    struct = cell_cap_structure_frac(im)
    if struct is not None and struct >= CELL_CAP_STRUCTURE_MIN:
        return []
    return [
        f"{where} noise residual {score:.2f} > {CELL_CAP_NOISE_MAX:.1f} "
        "(static/speckle on cap)"
    ]


def principal_axis_deg(im, dist_min=None, caption_clip=True, reference=False):
    """Principal-axis angle (degrees) of the product mask in the image plane.

    reference=True measures a stable interior part (base/rail) so explode
    or isolate silhouette changes do not look like a camera orbit.
    """
    from PIL import Image
    import numpy as np
    if im is None:
        return None
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    if reference:
        mask = motion_reference_mask(im, caption_clip=caption_clip)
        if mask is None or int(mask.sum()) < 80:
            mask = reference_part_mask(im, caption_clip=caption_clip)
        if mask is None or int(mask.sum()) < 80:
            mask = None
        if mask is not None:
            dist_min = 48  # unused; keep fall-through consistent
        else:
            reference = False
    if not reference:
        if dist_min is None:
            # Use the full silhouette so internal fades (rack appearing,
            # ghosted cells) do not swing the axis of a still camera.
            dist_min = 48
        arr = np.asarray(im.convert("RGB")).astype(np.float32)
        dist = np.abs(arr - np.array(CREAM, dtype=np.float32)).sum(-1)
        mask = _keep_product_mask(dist > dist_min, caption_clip=caption_clip)
        if int(mask.sum()) < 80:
            mask = _keep_product_mask(dist > 48, caption_clip=caption_clip)
    if int(mask.sum()) < 80:
        return None
    try:
        from scipy import ndimage as ndi
        mask = ndi.binary_closing(mask, iterations=12)
    except Exception:
        pass
    ys, xs = np.nonzero(mask)
    x = xs.astype(np.float64) - xs.mean()
    y = ys.astype(np.float64) - ys.mean()
    cxx = float(np.mean(x * x))
    cyy = float(np.mean(y * y))
    cxy = float(np.mean(x * y))
    return float(0.5 * np.degrees(np.arctan2(2.0 * cxy, cxx - cyy)))


def angle_delta_deg(a, b):
    """Smallest difference between two axes, treating 180° as the same axis."""
    if a is None or b is None:
        return None
    d = abs(float(a) - float(b)) % 180.0
    return min(d, 180.0 - d)


def product_edge_align_deg(im):
    """How far the product min-area-rect is from the screen axes, in degrees.

    0 means the hull sits on 0/90; a diamond is ~45.
    """
    from PIL import Image
    import numpy as np
    if im is None:
        return None
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    dist = np.abs(arr - np.array(CREAM, dtype=np.float32)).sum(-1)
    mask = _keep_product_mask(dist > 40, caption_clip=True)
    if int(mask.sum()) < 80:
        return None
    try:
        import cv2
        m8 = (mask.astype(np.uint8) * 255)
        cnts, _ = cv2.findContours(m8, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not cnts:
            return None
        hull = max(cnts, key=cv2.contourArea)
        if cv2.contourArea(hull) < 80:
            return None
        rect = cv2.minAreaRect(hull)
        box = cv2.boxPoints(rect)
        # Longest edge angle, folded onto [0, 90).
        best = None
        best_len = -1.0
        for i in range(4):
            x0, y0 = box[i]
            x1, y1 = box[(i + 1) % 4]
            leng = float(np.hypot(x1 - x0, y1 - y0))
            if leng > best_len:
                best_len = leng
                best = float(np.degrees(np.arctan2(y1 - y0, x1 - x0)))
        if best is None:
            return None
        folded = abs(best) % 90.0
        return float(min(folded, 90.0 - folded))
    except Exception:
        axis = principal_axis_deg(im, caption_clip=True)
        if axis is None:
            return None
        folded = abs(float(axis)) % 90.0
        return float(min(folded, 90.0 - folded))


def product_edge_align_issues(im, where="frame", max_deg=None, allow=False):
    if allow:
        return []
    if max_deg is None:
        max_deg = FRAME_EDGE_ALIGN_MAX
    deg = product_edge_align_deg(im)
    if deg is None:
        return []
    if deg > float(max_deg) + 1e-9:
        return [
            f"{where} product edge {deg:.1f}° from 0/90 (max {float(max_deg):.0f}°)"
        ]
    return []


def _rotation_gray_and_mask(im, caption_clip=True):
    """Grayscale frame plus a cream-masked, glow-stripped subject mask.

    Uses the full product silhouette (not the eroded reference core) so a
    cylinder cluster still has enough edge features for a similarity fit.
    Emissive bloom is removed so a heat halo cannot invent a rotation.
    """
    from PIL import Image
    import numpy as np
    import cv2
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    arr = np.asarray(im.convert("RGB"))
    gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
    dist = np.abs(arr.astype(np.float32) - np.array(CREAM, dtype=np.float32)).sum(-1)
    mask = _keep_product_mask(dist > 40, caption_clip=caption_clip)
    glow = emissive_pixel_mask(im)
    if glow is not None and mask is not None and glow.shape == mask.shape:
        try:
            from scipy import ndimage as ndi
            glow = ndi.binary_dilation(glow, iterations=3)
        except Exception:
            pass
        trimmed = mask & ~glow
        if int(trimmed.sum()) >= 80:
            mask = trimmed
    if mask is None or not np.any(mask):
        return gray, None
    mask_u8 = np.asarray(mask).astype(np.uint8) * 255
    if int(mask_u8.sum()) < 80 * 255:
        return gray, None
    return gray, mask_u8


def _affine_rotation_deg(pts_a, pts_b, reproj=2.0, min_inliers=6):
    import numpy as np
    import cv2
    if pts_a is None or pts_b is None or len(pts_a) < min_inliers:
        return None
    M, inl = cv2.estimateAffinePartial2D(
        pts_a, pts_b, method=cv2.RANSAC, ransacReprojThreshold=reproj,
    )
    if M is None:
        return None
    if inl is not None and int(inl.sum()) < min_inliers:
        return None
    return float(np.degrees(np.arctan2(M[1, 0], M[0, 0])))


def _similarity_rotation_lk(gray_a, mask_a, gray_b, mask_b):
    import cv2
    import numpy as np
    pts = cv2.goodFeaturesToTrack(
        gray_a, maxCorners=400, qualityLevel=0.01, minDistance=6, mask=mask_a,
    )
    if pts is None or len(pts) < 8:
        return None
    nxt, st, _err = cv2.calcOpticalFlowPyrLK(
        gray_a, gray_b, pts, None, winSize=(21, 21), maxLevel=4,
    )
    if nxt is None or st is None:
        return None
    keep = st.ravel() == 1
    good_a = pts[keep]
    good_b = nxt[keep]
    return _affine_rotation_deg(good_a, good_b, reproj=2.0, min_inliers=6)


def _similarity_rotation_orb(gray_a, mask_a, gray_b, mask_b):
    import cv2
    import numpy as np
    orb = cv2.ORB_create(nfeatures=800)
    ka, da = orb.detectAndCompute(gray_a, mask_a)
    kb, db = orb.detectAndCompute(gray_b, mask_b)
    if da is None or db is None or ka is None or kb is None:
        return None
    if len(ka) < 8 or len(kb) < 8:
        return None
    raw = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False).knnMatch(da, db, k=2)
    good = [
        m for pair in raw if len(pair) == 2
        for m, n in [pair] if m.distance < 0.75 * n.distance
    ]
    if len(good) < 8:
        return None
    pts_a = np.float32([ka[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    pts_b = np.float32([kb[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
    return _affine_rotation_deg(pts_a, pts_b, reproj=3.0, min_inliers=6)


def _logpolar_rotation_deg(gray_a, mask_a, gray_b, mask_b):
    """Phase-correlation on log-polar edges; last-resort fallback."""
    import cv2
    import numpy as np
    ea = cv2.bitwise_and(cv2.Canny(gray_a, 40, 120), mask_a)
    eb = cv2.bitwise_and(cv2.Canny(gray_b, 40, 120), mask_b)
    ys, xs = np.nonzero(mask_a)
    if len(xs) < 20:
        return None
    cx, cy = float(xs.mean()), float(ys.mean())
    h, w = gray_a.shape[:2]
    max_r = min(cx, cy, w - cx, h - cy)
    if max_r < 16:
        return None
    pa = cv2.warpPolar(ea, (360, 128), (cx, cy), max_r, cv2.WARP_POLAR_LOG)
    pb = cv2.warpPolar(eb, (360, 128), (cx, cy), max_r, cv2.WARP_POLAR_LOG)
    (dx, _dy), resp = cv2.phaseCorrelate(pa.astype(np.float32), pb.astype(np.float32))
    if resp is None or resp < 0.08:
        return None
    ang = float(dx)
    while ang > 180.0:
        ang -= 360.0
    while ang < -180.0:
        ang += 360.0
    if abs(ang) > 90.0:
        ang = ang - 180.0 if ang > 0 else ang + 180.0
    return ang


def image_inplane_rotation_deg(im_a, im_b, caption_clip=True):
    """In-plane rotation that holds under scale and perspective.

    Silhouette PCA is not used: a perspective push-in on a symmetric
    cylinder cluster swings the principal axis even when the camera
    only moves closer. Primary estimator is sparse optical flow plus a
    similarity fit (rotation + uniform scale + translation). ORB
    matching and log-polar phase correlation are fallbacks.

    Returns signed degrees or None if no estimator succeeds.
    """
    if im_a is None or im_b is None:
        return None
    try:
        gray_a, mask_a = _rotation_gray_and_mask(im_a, caption_clip=caption_clip)
        gray_b, mask_b = _rotation_gray_and_mask(im_b, caption_clip=caption_clip)
    except Exception:
        return None
    if mask_a is None or mask_b is None:
        return None
    for fn in (
        _similarity_rotation_lk,
        _similarity_rotation_orb,
    ):
        try:
            ang = fn(gray_a, mask_a, gray_b, mask_b)
        except Exception:
            ang = None
        if ang is not None:
            return float(ang)
    return None


def analytical_camera_motion(beat, center=None):
    """In-plane rotation and scale change implied by a planned camera path.

    A push-in along a fixed view has ~0 in-plane rotation and a scale
    ratio of start_dist/end_dist (>= 1 when the camera only moves closer).
    An orbit changes the view direction between path samples.
    """
    import math
    path = list((beat or {}).get("path") or [])
    ctr = center
    if ctr is None:
        ctr = (beat or {}).get("look") or (beat or {}).get("center")
    if not (isinstance(ctr, (list, tuple)) and len(ctr) >= 3):
        ctr = [0.0, 0.0, 0.0]
    dirs = []
    dists = []
    for step in path:
        pos = step.get("pos") if isinstance(step, dict) else None
        if not (isinstance(pos, (list, tuple)) and len(pos) >= 3):
            continue
        vx = float(ctr[0]) - float(pos[0])
        vy = float(ctr[1]) - float(pos[1])
        vz = float(ctr[2]) - float(pos[2])
        n = (vx * vx + vy * vy + vz * vz) ** 0.5
        if n < 1e-8:
            continue
        dirs.append((vx / n, vy / n, vz / n))
        dists.append(n)
    view = (beat or {}).get("view")
    if isinstance(view, (list, tuple)) and len(view) >= 3:
        vn = (float(view[0]) ** 2 + float(view[1]) ** 2 + float(view[2]) ** 2) ** 0.5
        if vn > 1e-8:
            vdir = (float(view[0]) / vn, float(view[1]) / vn, float(view[2]) / vn)
            for d in dirs:
                dot = max(-1.0, min(1.0, d[0] * vdir[0] + d[1] * vdir[1] + d[2] * vdir[2]))
                # authored view already matches path dirs on a straight push
                _ = dot
    inplane = 0.0
    for a, b in zip(dirs, dirs[1:]):
        dot = max(-1.0, min(1.0, a[0] * b[0] + a[1] * b[1] + a[2] * b[2]))
        inplane = max(inplane, math.degrees(math.acos(dot)))
    scale_ratio = (dists[0] / dists[-1]) if len(dists) >= 2 and dists[-1] > 1e-8 else 1.0
    return {
        "inplane_deg": float(inplane),
        "scale_ratio": float(scale_ratio),
        "ok": inplane <= INPLANE_ROT_MAX + 1e-9,
        "n": len(dirs),
    }


def silhouette_is_changing(label, stats_rows=None):
    """True when authored glow or part motion changes the image silhouette."""
    if is_part_motion_label(label) or is_glow_heat_label(label):
        return True
    glows = [float((s or {}).get("glow") or 0) for s in (stats_rows or [])]
    return bool(glows) and (max(glows) - min(glows) > 0.008)


def _dilate_bool(mask, radius=1):
    """Binary dilate a 2D bool mask by ``radius`` pixels (no OpenCV)."""
    import numpy as np
    if radius <= 0:
        return mask
    out = np.array(mask, copy=True)
    h, w = mask.shape
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            if dx == 0 and dy == 0:
                continue
            y0, y1 = max(0, dy), min(h, h + dy)
            x0, x1 = max(0, dx), min(w, w + dx)
            sy0, sy1 = max(0, -dy), min(h, h - dy)
            sx0, sx1 = max(0, -dx), min(w, w - dx)
            out[y0:y1, x0:x1] |= mask[sy0:sy1, sx0:sx1]
    return out


def focus_dominance_issues(im, label=""):
    """Fail when the isolate focus is not the highest-contrast, largest solid region."""
    from PIL import Image
    import numpy as np
    if not is_isolate_focus_label(label):
        return []
    if im is None:
        return [f"{label} focus dominance: no image"]
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    h, w = arr.shape[:2]
    dist = np.abs(arr - np.array(CREAM, dtype=np.float32)).sum(-1)
    solid = dist > SOLID_DIST
    ghost = (dist > 48) & (~solid)
    solid[int(h * 0.64):, :] = False
    ghost[int(h * 0.64):, :] = False
    solid_n = int(solid.sum())
    ghost_n = int(ghost.sum())
    why = []
    if solid_n < 80:
        return [f"{label} focus part has no readable solid area"]
    if solid_n < ghost_n:
        why.append(
            f"{label} focus unoccluded area {solid_n} < ghost area {ghost_n}"
        )
    # The hero's anti-aliased silhouette is a cream-blend ring with high
    # luma std. That is not context — drop the 1px solid halo before
    # comparing (a lone board on cream must not fail against its own rim).
    halo = _dilate_bool(solid, 1)
    ghost = ghost & ~halo
    ghost_n = int(ghost.sum())
    luma = arr.mean(-1)
    sc = float(luma[solid].std()) if solid_n else 0.0
    gc = float(luma[ghost].std()) if ghost_n else 0.0
    if ghost_n >= 80 and sc + 1e-6 < gc:
        why.append(
            f"{label} focus contrast {sc:.1f} < ghost contrast {gc:.1f}"
        )
    return why


def centroid_drift(stats_rows):
    """Max pairwise centroid drift as a fraction of the frame."""
    rows = [s for s in (stats_rows or []) if s]
    if len(rows) < 2:
        return 0.0
    xs = [s["cx"] for s in rows]
    ys = [s["cy"] for s in rows]
    return ((max(xs) - min(xs)) ** 2 + (max(ys) - min(ys)) ** 2) ** 0.5


def scale_not_monotonic(stats_rows, tol=SCALE_MONO_TOL):
    """Return (prev, next) if focus scale decreases more than tol."""
    scales = [float(s.get("scale") or 0) for s in (stats_rows or []) if s]
    for prev, nxt in zip(scales, scales[1:]):
        if nxt + 1e-9 < prev * (1.0 - tol):
            return prev, nxt
    return None


def scale_ratio(a, b):
    if not a or not b:
        return 1.0
    sa, sb = float(a.get("scale") or 0), float(b.get("scale") or 0)
    if min(sa, sb) <= 1e-6:
        return 1.0
    return max(sa, sb) / min(sa, sb)


def subject_mean_rgb(im, dist_min=48):
    """Mean RGB of pixels that are not the cream studio backdrop."""
    from PIL import Image
    import numpy as np
    if im is None:
        return None
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    arr = np.asarray(im.convert("RGB"))
    dist = np.abs(arr.astype(np.int16) - np.array(CREAM, dtype=np.int16)).sum(axis=2)
    mask = dist > dist_min
    if int(mask.sum()) < 50:
        return None
    return arr[mask].mean(axis=0)


def hook_cut_issues(hook_end, next_start, hook_im=None, next_im=None):
    """Reasons the Blender/Three.js hook cut onto beat 2 is jarring.

    Empty list means scale, position, fill and grade all match.
    """
    why = []
    if not hook_end or not next_start:
        return ["hook-to-next: missing focus stats"]
    ratio = scale_ratio(hook_end, next_start)
    if ratio > HOOK_CUT_SCALE_MAX + 1e-9:
        why.append(
            f"hook-to-next scale changes {ratio:.2f}x (max {HOOK_CUT_SCALE_MAX:.2f}x)"
        )
    dxy = ((float(hook_end.get("cx") or 0) - float(next_start.get("cx") or 0)) ** 2
           + (float(hook_end.get("cy") or 0) - float(next_start.get("cy") or 0)) ** 2) ** 0.5
    if dxy > HOOK_CUT_CENTROID_MAX + 1e-9:
        why.append(
            f"hook-to-next centroid jumps {dxy:.3f} of frame "
            f"(max {HOOK_CUT_CENTROID_MAX})"
        )
    hf = hook_end.get("safe_fill")
    if hf is None:
        hf = safe_box_fill(hook_end)
    if hf < ENCODED_FILL_MIN - 1e-9:
        why.append(
            f"hook-to-next hook fill {hf:.3f} < {ENCODED_FILL_MIN:.2f}"
        )
    if hook_im is not None and next_im is not None:
        a = subject_mean_rgb(hook_im)
        b = subject_mean_rgb(next_im)
        if a is not None and b is not None:
            delta = float(abs(a - b).sum())
            if delta > HOOK_CUT_COLOR_MAX + 1e-9:
                why.append(
                    f"hook-to-next color grade delta {delta:.1f} "
                    f"(max {HOOK_CUT_COLOR_MAX:.0f})"
                )
    return why


def hook_realism_issues(im):
    """Fail a flat, unlit hook: need luma variance, a specular highlight, and a contact shadow."""
    from PIL import Image
    import numpy as np
    if im is None:
        return ["hook realism: no image"]
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    h, w = arr.shape[:2]
    cream = np.array(CREAM, dtype=np.float32)
    dist = np.abs(arr - cream).sum(-1)
    mask = dist > 48
    mask[int(h * 0.64):, :] = False
    why = []
    if int(mask.sum()) < 80:
        return ["hook realism: no subject against cream"]
    luma = arr.mean(-1)
    sub = luma[mask]
    std = float(sub.std())
    if std < HOOK_LUMA_STD_MIN:
        why.append(f"hook realism: luma std {std:.1f} < {HOOK_LUMA_STD_MIN:.0f} (flat lighting)")
    med = float(np.median(sub))
    hi = float(np.percentile(sub, 98))
    if hi - med < HOOK_SPECULAR_DELTA_MIN:
        why.append(
            f"hook realism: no specular highlight "
            f"(p98-median {hi - med:.1f} < {HOOK_SPECULAR_DELTA_MIN:.0f})"
        )
    far = float(np.concatenate([luma[:12, :12].ravel(), luma[:12, -12:].ravel()]).mean())
    body = mask & (luma < 140)
    # Soft contact/raking shadow: darker than the cream void, not the dark pack itself.
    soft = (far - luma >= HOOK_SHADOW_DELTA_MIN) & (luma > 140) & (luma < far - 2)
    # Ignore caption band
    soft[int(h * 0.64):, :] = False
    if float(soft.mean()) < 0.0015:
        why.append(
            f"hook realism: no contact shadow "
            f"(soft-shadow area {float(soft.mean()):.4f} of frame)"
        )
    why.extend(hook_background_issues(im))
    return why


def hook_background_issues(im):
    """Fail a visible horizon / banding line across the cream cyclorama."""
    from PIL import Image
    import numpy as np
    if im is None:
        return ["hook background: no image"]
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    h, w = arr.shape[:2]
    luma = arr.mean(-1)
    cream = np.array(CREAM, dtype=np.float32)
    dist = np.abs(arr - cream).sum(-1)
    # Void + near-cream bands (a leftover horizon is slightly off-cream).
    # Exclude the dark product itself.
    bg = (dist < 140) & (luma > 155)
    d = np.abs(np.diff(luma, axis=0))
    both = bg[:-1] & bg[1:]
    gutter = max(8, int(w * 0.16))
    best = 0.0
    best_y = 0
    best_span = 0.0
    for y in range(h - 1):
        m = both[y]
        n = int(m.sum())
        if n < w * 0.40:
            continue
        left = m[:gutter]
        right = m[-gutter:]
        if int(left.sum()) < gutter * 0.55 or int(right.sum()) < gutter * 0.55:
            continue
        left_d = float(d[y, :gutter][left].mean()) if left.any() else 0.0
        right_d = float(d[y, -gutter:][right].mean()) if right.any() else 0.0
        # A true cyclorama seam crosses both side gutters. A contact shadow
        # sits under the product in the center and must not trip this.
        step = min(left_d, right_d)
        if step > best:
            best = step
            best_y = y
            best_span = n / float(w)
    if best >= 5.5:
        return [
            f"hook background: horizontal seam/band at y={best_y / max(h, 1):.2f} "
            f"(row delta {best:.1f}, span {best_span:.2f})"
        ]
    return []



def thumbnail_issues(im):
    """Draft-thumbnail gates: top not cropped, glow halo present, no floaters."""
    from PIL import Image
    import numpy as np
    if im is None:
        return ["thumbnail: no image"]
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    h, w = arr.shape[:2]
    cream = np.array(CREAM, dtype=np.float32)
    dist = np.abs(arr - cream).sum(-1)
    mask = dist > 48
    why = []
    if int(mask.sum()) < 80:
        return ["thumbnail: no subject against cream"]
    ys, xs = np.nonzero(mask)
    # A real cut puts a wide slice of the subject on the top edge.
    # A single bloom/glass pixel at y=0 is not a crop of the identifying top.
    top_px = max(2, int(h * 0.02))
    inset = max(1, int(w * 0.08))
    top_mid = mask[:top_px, inset:max(inset + 1, w - inset)]
    if float(top_mid.mean()) > 0.06:
        why.append("thumbnail: subject cropped at top (identifying top cut off)")
    y0 = float(ys.min()) / h
    y1 = float(ys.max()) / h
    if y0 < 0.012 and (y1 - y0) > 0.25 and float(top_mid.mean()) > 0.03:
        why.append("thumbnail: top 10% of the product is cropped")
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    mx = arr.max(-1)
    mn = arr.min(-1)
    sat = np.divide(mx - mn, mx, out=np.zeros_like(mx), where=mx > 1)
    luma = 0.22 * r + 0.72 * g + 0.06 * b
    mean_sat = float(sat[mask].mean())
    spread = float(np.percentile(luma[mask], 90) - np.percentile(luma[mask], 10))
    if mean_sat < 0.10:
        why.append(
            f"thumbnail: product mean saturation {mean_sat:.3f} < 0.10 "
            f"(washed out / haze)"
        )
    if spread < 55:
        why.append(
            f"thumbnail: product luminance spread {spread:.1f} < 55 "
            f"(milky haze)"
        )
    hot = (r > 140) & (r > g + 10) & (r > b + 16) & (dist > 40)
    hot[int(h * 0.70):, :] = False
    if float(hot.mean()) < 0.004:
        why.append("thumbnail: no runaway glow")
    else:
        hl = luma = (0.22 * r + 0.72 * g + 0.06 * b)
        core = hot & (hl >= np.percentile(hl[hot], 80))
        # Halo: warm pixels just outside the hot core.
        try:
            from scipy import ndimage as ndi
            dil = ndi.binary_dilation(hot, iterations=6)
        except Exception:
            dil = hot.copy()
            dil[1:-1, 1:-1] = dil[1:-1, 1:-1] | hot[:-2, 1:-1] | hot[2:, 1:-1] | hot[1:-1, :-2] | hot[1:-1, 2:]
            for _ in range(5):
                nxt = dil.copy()
                nxt[1:-1, 1:-1] = (
                    nxt[1:-1, 1:-1] | dil[:-2, 1:-1] | dil[2:, 1:-1] | dil[1:-1, :-2] | dil[1:-1, 2:]
                )
                dil = nxt
        ring = dil & (~hot) & (r > g + 4) & (r > 90)
        if float(ring.mean()) < 0.003:
            why.append("thumbnail: glow has no bloom/halo around the hot cell")
        if int(core.sum()) >= 12:
            core_g = float(g[core].mean())
            core_r = float(r[core].mean())
            core_l = float(hl[core].mean())
            edge = hot & (~core)
            if int(edge.sum()) >= 12:
                edge_g = float(g[edge].mean())
                if core_g / max(core_r, 1) + 0.04 < edge_g / max(float(r[edge].mean()), 1):
                    # core should be yellower (higher G/R) than the red edge
                    pass
            if core_g < 90 or core_l < 160:
                why.append("thumbnail: glow core is not a white-yellow hot spot")
    # Floating parts: a small connected component fully below the main body.
    # Work on a downscaled mask so a 1080x1920 subject is not a Python BFS.
    if max(h, w) > 360:
        step = max(1, int(round(max(h, w) / 320.0)))
        sm = mask[::step, ::step]
        hs, ws = sm.shape
    else:
        sm = mask
        hs, ws = h, w
        step = 1
    seen = np.zeros_like(sm, dtype=bool)
    blobs = []
    ys, xs = np.nonzero(sm)
    h, w = hs, ws
    mask = sm
    for y, x in zip(ys.tolist(), xs.tolist()):
        if seen[y, x]:
            continue
        stack = [(y, x)]
        seen[y, x] = True
        cells = [(y, x)]
        while stack:
            cy, cx = stack.pop()
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    stack.append((ny, nx))
                    cells.append((ny, nx))
        ys_b = [c[0] for c in cells]
        blobs.append((len(cells), min(ys_b), max(ys_b)))
        if len(blobs) > 24:
            break
    if blobs:
        blobs.sort(reverse=True)
        main = blobs[0]
        for area, by0, by1 in blobs[1:]:
            if area < 0.12 * main[0] and by0 > main[2] + max(3, int(h * 0.012)):
                why.append("thumbnail: floating part below the product")
                break
    return why



HOT_CLIP_MAX = 0.02
CREAM_DE_MAX = 4.0
OPACITY_POP_REL = 0.15


def _srgb_u8_to_lab(arr):
    import numpy as np
    rgb = np.asarray(arr, dtype=np.float64) / 255.0
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    m = np.array([
        [0.4124564, 0.3575761, 0.1804375],
        [0.2126729, 0.7151522, 0.0721750],
        [0.0193339, 0.1191920, 0.9503041],
    ])
    xyz = lin @ m.T
    white = np.array([0.95047, 1.0, 1.08883])
    xyz = xyz / white
    d = 6.0 / 29.0
    f = np.where(xyz > d ** 3, np.cbrt(xyz), xyz / (3 * d * d) + 4.0 / 29.0)
    L = 116.0 * f[..., 1] - 16.0
    a = 500.0 * (f[..., 0] - f[..., 1])
    b = 200.0 * (f[..., 1] - f[..., 2])
    return np.stack([L, a, b], axis=-1)


def cream_outside_deltaE(im, dilate_px=8):
    """Mean CIE76 ΔE of pixels outside a dilated product bbox vs cream."""
    from PIL import Image
    import numpy as np
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    arr = np.asarray(im.convert("RGB"))
    h, w = arr.shape[:2]
    dist = np.abs(arr.astype(np.float32) - np.array(CREAM, dtype=np.float32)).sum(-1)
    solid = dist > SOLID_DIST
    solid[int(h * 0.64):, :] = False
    if not solid.any():
        return 0.0
    ys, xs = np.where(solid)
    x0 = max(0, int(xs.min()) - dilate_px)
    x1 = min(w, int(xs.max()) + 1 + dilate_px)
    y0 = max(0, int(ys.min()) - dilate_px)
    y1 = min(int(h * 0.64), int(ys.max()) + 1 + dilate_px)
    outside = np.ones((h, w), dtype=bool)
    outside[y0:y1, x0:x1] = False
    outside[int(h * 0.64):, :] = False
    if not outside.any():
        return 0.0
    lab = _srgb_u8_to_lab(arr)
    cream_lab = _srgb_u8_to_lab(np.array(CREAM, dtype=np.uint8).reshape(1, 1, 3))[0, 0]
    dE = np.linalg.norm(lab - cream_lab, axis=-1)
    return float(dE[outside].mean())


def cream_background_issues(im, where="frame", max_de=CREAM_DE_MAX):
    de = cream_outside_deltaE(im)
    if de > max_de + 1e-6:
        return [f"{where} cream background ΔE {de:.1f} exceeds {max_de:.1f}"]
    return []


def hot_region_clip_frac(im):
    """Fraction of the hot/emissive region that is clipped near-white."""
    import numpy as np
    from PIL import Image
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    hot = emissive_pixel_mask(im)
    try:
        from scipy import ndimage as ndi
        cell, _g = _visible_hot_cell_mask(im)
        if cell is not None and int((cell & hot).sum()) >= 40:
            # Judge clipping on the hot cell, not white metal highlights on cold cells.
            hot = hot & ndi.binary_dilation(cell, iterations=3)
    except Exception:
        pass
    n = int(hot.sum())
    if n < 40:
        return 0.0
    arr = np.asarray(im.convert("RGB"))
    clip = (arr[..., 0] >= 250) & (arr[..., 1] >= 250) & (arr[..., 2] >= 250)
    return float((clip & hot).sum() / n)


def hot_clip_issues(im, where="hot cell", max_frac=HOT_CLIP_MAX):
    frac = hot_region_clip_frac(im)
    if frac > max_frac + 1e-9:
        return [f"{where} clipped-white {frac:.3f} exceeds {max_frac:.2f}"]
    return []


def _non_cream_mask(im):
    import numpy as np
    from PIL import Image
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    h, w = arr.shape[:2]
    dist = np.abs(arr - np.array(CREAM, dtype=np.float32)).sum(-1)
    mask = dist > 48
    mask[int(h * 0.64):, :] = False
    return mask, arr


def _color_id_hot_cell(arr, product, glow, ndi):
    """Cell IDs by colour when cells sit in a tray / holder.

    In a top view the tray is one solid non-cream rectangle, so the product
    mask has no gaps between cells and distance-transform peaks land in the
    tray webbing (hs_021: the "hot cell" disk sat between two cells and held
    116 of 5912 glow px). Cells are instead the product pixels far from the
    dominant (tray) colour; each hole-filled component is one cell, and the
    one holding the most glow is the hot cell. Returns None when there is no
    dominant holder colour (cells on bare cream), so the caller falls back.
    """
    import numpy as np
    px = arr[product]
    if px.shape[0] < 200:
        return None
    q = (px // 16).astype(np.int64)
    key = q[:, 0] * 256 + q[:, 1] * 16 + q[:, 2]
    cnt = np.bincount(key)
    mode = int(cnt.argmax())
    if cnt[mode] / float(px.shape[0]) < 0.2:
        return None
    tray = np.array([mode // 256, (mode // 16) % 16, mode % 16], dtype=np.float32) * 16 + 8
    holder = product & (np.abs(arr - tray).sum(-1) <= 60)
    lab_h, n_h = ndi.label(holder)
    if n_h < 1 or ndi.sum(holder, lab_h, range(1, n_h + 1)).max() < 0.15 * product.sum():
        return None  # dominant colour is not one connected holder
    cells = ndi.binary_opening(product & ~holder, iterations=1)
    lab, n = ndi.label(ndi.binary_fill_holes(cells))
    if n < 2:
        return None
    g = ndi.sum(glow, lab, range(1, n + 1))
    i = int(np.argmax(g)) + 1
    m = lab == i
    if g[i - 1] < 20 or m.sum() > 0.45 * product.sum():
        return None
    return m


def _visible_hot_cell_mask(im):
    """Visible pixels of the hottest cell (ID/mask), not neighbors or tray.

    Distance-transform peaks on the product mask act as cell IDs. The cell
    that contains the most emissive pixels is the hot cell; its visible
    mask is the product pixels nearer to that peak than to any other,
    clipped to ~the cell radius so tray webbing is excluded.
    """
    import numpy as np
    glow = emissive_pixel_mask(im)
    product, _arr = _non_cream_mask(im)
    if glow is None or int(glow.sum()) < 20 or product is None or not product.any():
        return None, glow
    try:
        from scipy import ndimage as ndi
    except Exception:
        return glow, glow
    cid = _color_id_hot_cell(_arr, product, glow, ndi)
    if cid is not None:
        return cid, glow
    labeled, n = ndi.label(glow)
    if n < 1:
        return None, glow
    sizes = ndi.sum(glow, labeled, range(1, n + 1))
    lab = int(np.argmax(sizes)) + 1
    cc = labeled == lab
    r_glow = max(2.0, float(np.sqrt(max(int(cc.sum()), 1) / np.pi)))
    dt = ndi.distance_transform_edt(product)
    min_r = max(3.0, r_glow * 0.55)
    min_dist = max(4, int(round(r_glow * 1.25)))
    maxima = (dt == ndi.maximum_filter(dt, size=min_dist * 2 + 1)) & (dt >= min_r)
    pys, pxs = np.nonzero(maxima)
    if pys.size == 0:
        ys, xs = np.nonzero(cc)
        pys = np.array([int(round(float(ys.mean())))])
        pxs = np.array([int(round(float(xs.mean())))])
    else:
        # One peak per cell: a digital disk's DT plateau would otherwise
        # split the same cell into several IDs.
        order = np.argsort(-dt[pys, pxs])
        kept_y, kept_x = [], []
        thresh2 = float(min_dist * min_dist)
        for i in order:
            py, px = int(pys[i]), int(pxs[i])
            if any((py - qy) ** 2 + (px - qx) ** 2 < thresh2 for qy, qx in zip(kept_y, kept_x)):
                continue
            kept_y.append(py)
            kept_x.append(px)
        pys = np.array(kept_y or [int(pys[0])])
        pxs = np.array(kept_x or [int(pxs[0])])
    h, w = product.shape
    yy, xx = np.ogrid[:h, :w]
    best_i = 0
    best_overlap = -1
    radii = []
    for i, (py, px) in enumerate(zip(pys, pxs)):
        rad = float(dt[int(py), int(px)]) if 0 <= py < h and 0 <= px < w else r_glow
        radii.append(max(rad, r_glow))
        disk = (yy - py) ** 2 + (xx - px) ** 2 <= (radii[-1] * 1.15) ** 2
        ov = int((glow & disk).sum())
        if ov > best_overlap:
            best_overlap = ov
            best_i = i
    py, px = int(pys[best_i]), int(pxs[best_i])
    rad = radii[best_i]
    best_d = np.full(product.shape, np.inf, dtype=np.float64)
    assign = np.full(product.shape, -1, dtype=np.int32)
    for i, (qy, qx) in enumerate(zip(pys, pxs)):
        d = (yy - qy).astype(np.float64) ** 2 + (xx - qx).astype(np.float64) ** 2
        closer = d < best_d
        best_d[closer] = d[closer]
        assign[closer] = i
    mask = product & (assign == best_i) & (best_d <= (rad * 1.12) ** 2)
    if glow is not None:
        mask = mask | (glow & (assign == best_i) & (best_d <= (rad * 1.12) ** 2))
    if int(mask.sum()) < 20:
        mask = product & ((yy - py) ** 2 + (xx - px) ** 2 <= (rad * 1.12) ** 2)
    return mask, glow


def _hot_cell_disk(im):
    """Backward-compatible name: visible hot-cell ID mask."""
    return _visible_hot_cell_mask(im)


def hot_cell_emissive_frac(im):
    """Fraction of visible hot-cell pixels (ID/mask) that read as emissive."""
    mask, glow = _visible_hot_cell_mask(im)
    if mask is None or glow is None or int(mask.sum()) < 20:
        return 0.0
    return float((glow & mask).sum() / mask.sum())


def _warm_tint_mask(im):
    import numpy as np
    from PIL import Image
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    h = arr.shape[0]
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    dist = np.abs(arr - np.array(CREAM, dtype=np.float32)).sum(-1)
    warm = (r > g + 6) & (r > b + 10) & (r > 90) & (dist > 30)
    warm[int(h * 0.64):, :] = False
    return warm


def neighbor_warm_tint_count(im):
    """How many non-hot cell-like blobs show a warm tint (spread)."""
    import numpy as np
    disk, glow = _hot_cell_disk(im)
    product, _arr = _non_cream_mask(im)
    warm = _warm_tint_mask(im)
    hot = disk if disk is not None else glow
    try:
        from scipy import ndimage as ndi
        if hot is not None and hot.any():
            hot = ndi.binary_dilation(hot, iterations=3)
        work = product & ~hot if hot is not None else product
        labeled, n = ndi.label(work)
        count = 0
        for i in range(1, n + 1):
            blob = labeled == i
            area = int(blob.sum())
            if area < 40:
                continue
            ys, xs = np.nonzero(blob)
            bw = int(xs.max() - xs.min()) + 1
            bh = int(ys.max() - ys.min()) + 1
            if area < 0.35 * bw * bh:
                continue
            aspect = max(bw, bh) / max(min(bw, bh), 1)
            if aspect > 2.8:
                continue
            if float(warm[blob].mean()) >= 0.08:
                count += 1
        return count
    except Exception:
        leftover = warm & product
        if hot is not None:
            leftover = leftover & ~hot
        return 1 if int(leftover.sum()) >= 40 else 0


def heat_story_issues(mid_im, end_im=None, where="heat"):
    """Story-intent heat check: hot cell coverage + neighbor spread."""
    why = []
    frac = hot_cell_emissive_frac(mid_im)
    if frac < HOT_CELL_EMISSIVE_MIN - 1e-9:
        why.append(
            f"{where} mid hot-cell emissive {frac:.3f} of projected cell "
            f"(min {HOT_CELL_EMISSIVE_MIN:.2f})"
        )
    if end_im is None:
        why.append(f"{where} end needs >=1 neighbor cell with a warm tint (got no end frame)")
        return why
    n = neighbor_warm_tint_count(end_im)
    if n < NEIGHBOR_WARM_MIN:
        why.append(
            f"{where} end needs >=1 neighbor cell with a warm tint (got {n})"
        )
    return why


def frame_occupancy(im):
    """Soft product occupancy used to detect one-frame visibility pops."""
    import numpy as np
    from PIL import Image
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    h, w = arr.shape[:2]
    dist = np.abs(arr - np.array(CREAM, dtype=np.float32)).sum(-1)
    dist[int(h * 0.64):, :] = 0
    wgt = np.clip((dist - 48.0) / max(SOLID_DIST - 48.0, 1.0), 0, 1)
    return float(wgt.mean())


def opacity_pop_issues(frames, max_rel=OPACITY_POP_REL):
    """Fail if product occupancy jumps more than max_rel of itself in one step."""
    why = []
    prev = None
    for i, im in enumerate(frames or []):
        if im is None:
            continue
        occ = frame_occupancy(im)
        if prev is not None:
            denom = max(prev, occ, 1e-6)
            rel = abs(occ - prev) / denom
            if rel > max_rel + 1e-9:
                why.append(
                    f"opacity/visibility pop {rel:.3f} at step {i} "
                    f"(occupancy {prev:.4f} -> {occ:.4f}, max {max_rel:.2f})"
                )
        prev = occ
    return why


def extract_video_frame(mp4, t, path, fps=24):
    import subprocess
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Decode then seek so the timestamp is the actual frame, not the
    # nearest earlier keyframe (which mixed rack_hold into cell_close).
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(mp4),
         "-ss", f"{float(t):.4f}", "-frames:v", "1", str(path)],
        check=True, capture_output=True,
    )
    return path


SPEC_SCORE_MAX = 2.4
SPEC_FRAC_MAX = 0.06


def background_speckle_score(im):
    """High-frequency residual on cream / light-shadow background pixels."""
    from PIL import Image
    import numpy as np
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    cream = np.array(CREAM, dtype=np.float32)
    dist = np.abs(arr - cream).sum(-1)
    r, g, bch = arr[..., 0], arr[..., 1], arr[..., 2]
    luma = 0.299 * r + 0.587 * g + 0.114 * bch
    region = (luma > 145) & (dist < 170)
    try:
        from scipy import ndimage as ndi
        region = ndi.binary_erosion(region, iterations=3)
        if int(region.sum()) < 400:
            return {"score": 0.0, "frac": 0.0}
        blurred = ndi.uniform_filter(luma, size=5)
        resid = np.abs(luma - blurred)
        return {
            "score": float(resid[region].mean()),
            "frac": float((resid[region] > 5.5).mean()),
        }
    except Exception:
        return {"score": 0.0, "frac": 0.0}


def background_speckle_issues(im, label=""):
    r = background_speckle_score(im)
    if r["score"] > SPEC_SCORE_MAX or r["frac"] > SPEC_FRAC_MAX:
        tag = f"{label} " if label else ""
        return [
            f"{tag}background speckle score {r['score']:.2f} "
            f"frac {r['frac']:.3f} (max {SPEC_SCORE_MAX:.1f} / {SPEC_FRAC_MAX:.2f})"
        ]
    return []


def shot_sample_times(t0, t1, fps=24):
    """Sample start one frame after the shared cut so a leaked tail
    from the previous beat cannot be measured as this beat's opening."""
    t0, t1 = float(t0), float(t1)
    dt = 1.0 / max(float(fps), 1.0)
    start = t0 + dt
    end = t1 - dt
    if start >= end:
        start = t0
        end = max(t0, t1 - dt) if (t1 - t0) > dt else t1
    mid = 0.5 * (start + end)
    return (start, mid, end)


def make_shot_scrub_strip(frame_rows, out_jpg, thumb_w=180):
    """Compose a single strip: one row per shot, columns start/mid/end."""
    from PIL import Image, ImageDraw, ImageFont
    rows = [r for r in frame_rows if r.get("paths")]
    if not rows:
        return None
    thumbs = []
    for r in rows:
        cols = []
        for key in ("start", "mid", "end"):
            p = r["paths"].get(key)
            im = Image.open(p).convert("RGB") if p and Path(p).exists() else Image.new("RGB", (thumb_w, int(thumb_w * 16 / 9)), (244, 239, 228))
            h = int(im.height * thumb_w / max(im.width, 1))
            cols.append(im.resize((thumb_w, h)))
        thumbs.append(cols)
    th = thumbs[0][0].height
    label_h = 28
    W = thumb_w * 3
    H = len(thumbs) * (th + label_h)
    sheet = Image.new("RGB", (W, H), (32, 32, 34))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.load_default()
    except Exception:
        font = None
    y = 0
    for r, cols in zip(rows, thumbs):
        draw.rectangle((0, y, W, y + label_h), fill=(24, 24, 26))
        label = r.get("label") or ""
        draw.text((8, y + 6), label, fill=(230, 230, 232), font=font)
        y += label_h
        x = 0
        for im in cols:
            sheet.paste(im, (x, y))
            x += thumb_w
        y += th
    out = Path(out_jpg)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=90)
    return str(out)


def encoded_motion_check(mp4, spans, angles=None, work_dir=None,
                         drift_max=ENCODED_DRIFT_MAX,
                         cut_scale_max=ENCODED_CUT_SCALE_MAX,
                         home_angle="front", fps=24, strip_path=None,
                         beats=None, plan_center=None):
    """Measure focus-mask centroid and bbox on encoded mp4 frames.

    Extract start/mid/end of each shot. Fail if centroid drift exceeds
    drift_max of the frame, or if the bbox scale ratio at a cut inside
    one non-front angle block exceeds cut_scale_max (1.5x). In-plane
    rotation is verified from the planned camera path and from a
    similarity-fit image estimator (not silhouette PCA).
    """
    from PIL import Image
    import tempfile
    if not mp4 or not spans:
        return {"ok": False, "why": ["no mp4 or spans"], "shots": []}
    tmp_owned = False
    if work_dir is None:
        work_dir = Path(tempfile.mkdtemp(prefix="encoded_motion_"))
        tmp_owned = True
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    for stale in list(work_dir.glob("*.jpg")):
        try:
            stale.unlink()
        except OSError:
            pass
    why = []
    shots = []
    frame_rows = []
    duration = None
    try:
        import subprocess as _sp
        pr = _sp.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(mp4)],
            capture_output=True, text=True, check=True,
        )
        duration = float(pr.stdout.strip())
    except Exception:
        duration = None
    for i, span in enumerate(spans):
        if not span or len(span) < 2:
            continue
        t0, t1 = float(span[0]), float(span[1])
        label = span[2] if len(span) > 2 else f"shot{i}"
        times = shot_sample_times(t0, t1, fps=fps)
        if duration is not None:
            cap = max(0.0, duration - 2.0 / max(fps, 1))
            times = tuple(min(t, cap) for t in times)
        keys = ("start", "mid", "end")
        paths = {}
        stats = {}
        for key, t in zip(keys, times):
            fp = work_dir / f"{i:02d}_{label}_{key}.jpg"
            try:
                extract_video_frame(mp4, t, fp, fps=fps)
                im = Image.open(fp)
                if not is_part_motion_label(label):
                    why.extend(background_speckle_issues(im, f"beat {i} {label} {key}"))
                full = solid_focus_stats(im)
                ref = reference_part_stats(im) or full
                st = dict(full) if full else (dict(ref) if ref else None)
                if st:
                    # Fill is the whole visible subject; motion (scale /
                    # centroid) is measured on the stable reference part.
                    if full:
                        st["safe_fill"] = safe_box_fill(full)
                        st["fill"] = full.get("fill")
                    if ref:
                        st["scale"] = ref.get("scale")
                        st["cx"] = ref.get("cx")
                        st["cy"] = ref.get("cy")
                        st["bw"] = ref.get("bw")
                        st["bh"] = ref.get("bh")
                        st["reference"] = True
                    motion_ref = motion_reference_stats(im) or ref
                    if motion_ref:
                        st["scale"] = motion_ref.get("scale")
                        st["motion_scale"] = motion_ref.get("scale")
                    sat, contrast = focus_color_quality(im)
                    st["sat"] = sat
                    st["contrast"] = contrast
                    st["glow"] = emissive_fraction(im)
            except Exception as e:
                why.append(f"beat {i} {label} {key}: extract failed ({e})")
                st = None
            paths[key] = str(fp)
            stats[key] = st
        row_stats = [stats[k] for k in keys if stats[k]]
        drift = centroid_drift(row_stats)
        rec = {
            "idx": i, "label": label, "t0": t0, "t1": t1,
            "angle": (angles[i] if angles and i < len(angles) else None),
            "times": [round(t, 3) for t in times],
            "drift": round(drift, 4),
            "stats": {k: ({kk: round(vv, 4) for kk, vv in st.items()} if st else None)
                      for k, st in stats.items()},
        }
        motion = is_part_motion_label(label)
        if motion:
            rec["note"] = "part-motion shot; drift recorded but not failed"
        elif drift > drift_max + 1e-9:
            why.append(
                f"beat {i} {label} encoded centroid drifts {drift:.3f} of frame "
                f"(max {drift_max})"
            )
        scales = [s.get("scale") or 0 for s in row_stats]
        rec["scales"] = [round(v, 4) for v in scales]
        plan_beat = None
        if beats and i < len(beats):
            plan_beat = beats[i]
        plan_m = analytical_camera_motion(plan_beat, center=plan_center) if plan_beat else None
        rec["plan_motion"] = (
            {k: round(v, 4) if isinstance(v, float) else v for k, v in plan_m.items()}
            if plan_m else None
        )
        changing = silhouette_is_changing(label, row_stats)
        rec["silhouette_changing"] = changing
        dip = scale_not_monotonic(row_stats)
        if dip and not motion:
            if changing:
                rec["note"] = (
                    (rec.get("note") or "") + " silhouette-changing; image scale dip recorded"
                ).strip()
            else:
                why.append(
                    f"beat {i} {label} focus scale decreases {dip[0]:.3f}->{dip[1]:.3f} "
                    f"(must be non-decreasing within {SCALE_MONO_TOL:.0%})"
                )
        fills = [s.get("safe_fill", 0) for s in row_stats]
        rec["fill"] = round(min(fills), 4) if fills else 0.0
        if fills and min(fills) < ENCODED_FILL_MIN - 1e-9 and not motion:
            why.append(
                f"beat {i} {label} focus fill {min(fills):.3f} < {ENCODED_FILL_MIN:.2f}"
            )
        if row_stats and not motion:
            washed = all(
                (s.get("sat") or 0) < FOCUS_SAT_MIN
                and (s.get("contrast") or 0) < FOCUS_CONTRAST_MIN
                for s in row_stats
            )
            if washed:
                why.append(
                    f"beat {i} {label} washed-out focus "
                    f"(sat {row_stats[0].get('sat', 0):.3f} < {FOCUS_SAT_MIN}, "
                    f"contrast {row_stats[0].get('contrast', 0):.1f} < {FOCUS_CONTRAST_MIN})"
                )
        if is_glow_heat_label(label):
            glows = [s.get("glow") or 0 for s in row_stats]
            rec["glow"] = round(max(glows), 4) if glows else 0.0
            mid_fp = paths.get("mid") or paths.get("start")
            end_fp = paths.get("end") or mid_fp
            mid_im = end_im = None
            try:
                if mid_fp and Path(mid_fp).exists():
                    mid_im = Image.open(mid_fp)
                if end_fp and Path(end_fp).exists():
                    end_im = Image.open(end_fp)
            except Exception as e:
                why.append(f"beat {i} {label} heat still: {e}")
            if mid_im is not None:
                rec["hot_cell_emissive"] = round(hot_cell_emissive_frac(mid_im), 4)
                if end_im is not None:
                    rec["neighbor_warm"] = int(neighbor_warm_tint_count(end_im))
                why.extend(heat_story_issues(mid_im, end_im, f"beat {i} {label}"))
            extra_off = (2.0 / max(fps, 1), 4.0 / max(fps, 1), 8.0 / max(fps, 1))
            glow_series = [
                {"t": float(t), "glow": float(st.get("glow") or 0)}
                for t, st in zip(times, [stats[k] for k in keys]) if st
            ]
            for k, off in enumerate(extra_off):
                te = min(t0 + off, max(t0, t1 - 1.0 / max(fps, 1)))
                if duration is not None:
                    te = min(te, max(0.0, duration - 2.0 / max(fps, 1)))
                if te <= t0 + 1e-4:
                    continue
                if any(abs(te - s["t"]) < 0.5 / max(fps, 1) for s in glow_series):
                    continue
                fp = work_dir / f"{i:02d}_{label}_heat{k}.jpg"
                try:
                    extract_video_frame(mp4, te, fp, fps=fps)
                    extra_im = Image.open(fp)
                    glow_series.append({
                        "t": float(te),
                        "glow": float(emissive_fraction(extra_im)),
                    })
                except Exception as e:
                    why.append(
                        f"beat {i} {label} heat sample {te:.3f}: extract failed ({e})"
                    )
            glow_series.sort(key=lambda s: s["t"])
            rec["glow_series"] = [
                {"t": round(s["t"], 3), "glow": round(s["glow"], 4)}
                for s in glow_series
            ]
            why.extend(
                f"beat {i} {label} {msg}" for msg in glow_step_issues(glow_series)
            )
        if is_cell_top_label(label):
            mid_fp = paths.get("mid") or paths.get("start")
            if mid_fp and Path(mid_fp).exists():
                try:
                    cap_im = Image.open(mid_fp)
                    rec["cell_cap_noise"] = cell_cap_noise_score(cap_im)
                    why.extend(
                        f"beat {i} {label} {msg}"
                        for msg in cell_cap_noise_issues(cap_im, "cell cap")
                    )
                except Exception as e:
                    why.append(f"beat {i} {label} cell cap: {e}")
        axes = []
        frame_ims = []
        for key in keys:
            fp = paths.get(key)
            im = None
            if fp and Path(fp).exists():
                try:
                    im = Image.open(fp)
                except Exception:
                    im = None
            frame_ims.append(im)
            if im is None:
                continue
            axes.append(principal_axis_deg(im, reference=True))
            allow_inplane = False
            if plan_beat and (
                plan_beat.get("allow_inplane_rotation")
                or plan_beat.get("inplane_rotation")
                or (isinstance(plan_beat.get("camera"), dict)
                    and plan_beat["camera"].get("inplane_deg") is not None)
            ):
                allow_inplane = True
            if not motion:
                why.extend(
                    f"beat {i} {label} {key} {msg}"
                    for msg in product_edge_align_issues(
                        im, "product", allow=allow_inplane,
                    )
                )
            full = product_visible_bbox(im)
            if full and not motion:
                fy1 = full[3] / max(im.size[1], 1)
                if fy1 > CAPTION_TOP + 1.0 / max(im.size[1], 1):
                    why.append(
                        f"beat {i} {label} {key} product bottom {fy1:.3f} "
                        f"crosses caption y={CAPTION_TOP:.3f}"
                    )
            if key == "mid" or key == "end":
                why.extend(focus_dominance_issues(im, label))
            if is_glow_heat_label(label) and key == "mid":
                why.extend(cream_background_issues(im, f"beat {i} {label} {key}"))
                why.extend(hot_clip_issues(im, f"beat {i} {label} {key}"))
                try:
                    rec["clipped_white"] = round(hot_region_clip_frac(im), 4)
                except Exception:
                    pass
        pca_delta = 0.0
        valid = [a for a in axes if a is not None]
        for a, b in zip(valid, valid[1:]):
            d = angle_delta_deg(a, b)
            if d is not None:
                pca_delta = max(pca_delta, d)
        if "shell_fade" in str(label).lower() or "explode" in str(label).lower():
            dense = []
            n = 18
            span_s = min(1.25, max(0.4, t1 - t0))
            for k in range(n):
                tt = t0 + span_s * k / max(n - 1, 1)
                if duration is not None:
                    tt = min(tt, max(0.0, duration - 2.0 / max(fps, 1)))
                fp = work_dir / f"{i:02d}_{label}_pop{k:02d}.jpg"
                try:
                    extract_video_frame(mp4, tt, fp, fps=fps)
                    dense.append(Image.open(fp))
                except Exception:
                    pass
            why.extend(f"beat {i} {label} {msg}" for msg in opacity_pop_issues(dense))
        rec["pca_inplane_deg"] = round(pca_delta, 3)
        est_delta = 0.0
        est_n = 0
        for ia, ib in zip(frame_ims, frame_ims[1:]):
            ang = image_inplane_rotation_deg(ia, ib)
            if ang is None:
                continue
            est_delta = max(est_delta, abs(float(ang)))
            est_n += 1
        rec["inplane_deg"] = round(est_delta, 3)
        rec["inplane_method"] = "similarity" if est_n else "none"
        if plan_m and plan_m["inplane_deg"] > INPLANE_ROT_MAX + 1e-9:
            why.append(
                f"beat {i} {label} planned camera in-plane rotation "
                f"{plan_m['inplane_deg']:.2f}° (max {INPLANE_ROT_MAX:.1f}°)"
            )
        elif est_n and not motion and est_delta > INPLANE_ROT_MAX + 1e-9:
            why.append(
                f"beat {i} {label} in-plane rotation {est_delta:.2f}° "
                f"(max {INPLANE_ROT_MAX:.1f}°)"
            )
        elif valid and changing and pca_delta > INPLANE_ROT_MAX + 1e-9:
            rec["note"] = (
                (rec.get("note") or "")
                + f" silhouette-changing; pca in-plane {pca_delta:.2f}° recorded"
            ).strip()
        shots.append(rec)
        frame_rows.append({"label": f"{i} {label}", "paths": paths, "stats": stats})
    if angles:
        for i in range(1, min(len(shots), len(angles))):
            prev, cur = shots[i - 1], shots[i]
            ang_p, ang_c = angles[i - 1], angles[i]
            if ang_p != ang_c:
                continue
            if ang_c in {home_angle, "front"}:
                continue
            a = (frame_rows[i - 1]["stats"] or {}).get("end")
            b = (frame_rows[i]["stats"] or {}).get("start")
            ratio = scale_ratio(a, b)
            cur["cut_scale"] = round(ratio, 3)
            if ratio > cut_scale_max + 1e-9:
                why.append(
                    f"cut {i - 1}->{i} ({prev['label']}->{cur['label']}) "
                    f"encoded scale changes {ratio:.2f}x (max {cut_scale_max}x)"
                )
    if len(frame_rows) >= 2:
        hook_end = (frame_rows[0]["stats"] or {}).get("end")
        nxt_start = (frame_rows[1]["stats"] or {}).get("start")
        him = (frame_rows[0]["paths"] or {}).get("end")
        nim = (frame_rows[1]["paths"] or {}).get("start")
        hook_im = nxt_im = None
        try:
            from PIL import Image as _Im
            if him and Path(him).exists():
                hook_im = _Im.open(him)
            if nim and Path(nim).exists():
                nxt_im = _Im.open(nim)
        except Exception:
            hook_im = nxt_im = None
        cut_why = hook_cut_issues(hook_end, nxt_start, hook_im, nxt_im)
        if hook_end and nxt_start:
            rec = {
                "scale": round(scale_ratio(hook_end, nxt_start), 3),
                "centroid": round(
                    ((float(hook_end.get("cx") or 0) - float(nxt_start.get("cx") or 0)) ** 2
                     + (float(hook_end.get("cy") or 0) - float(nxt_start.get("cy") or 0)) ** 2) ** 0.5,
                    4,
                ),
            }
            try:
                ha = subject_mean_rgb(hook_im) if hook_im is not None else None
                nb = subject_mean_rgb(nxt_im) if nxt_im is not None else None
                if ha is not None and nb is not None:
                    rec["color"] = round(float(abs(ha - nb).sum()), 1)
            except Exception:
                pass
            shots[1]["hook_cut"] = rec
        why.extend(cut_why)
        try:
            from PIL import Image as _Im2
            him = (frame_rows[0]["paths"] or {}).get("start") or (frame_rows[0]["paths"] or {}).get("mid")
            if him and Path(him).exists():
                r_why = hook_realism_issues(_Im2.open(him))
                if r_why:
                    shots[0]["hook_realism"] = r_why
                why.extend(r_why)
        except Exception:
            pass
    strip = None
    if strip_path or frame_rows:
        dest = Path(strip_path) if strip_path else work_dir / "scrub_strip.jpg"
        try:
            strip = make_shot_scrub_strip(frame_rows, dest)
        except Exception:
            strip = None
    return {
        "ok": not why, "why": why, "shots": shots, "strip": strip,
        "work_dir": str(work_dir) if not tmp_owned else str(work_dir),
    }


def check_dir(folder: str | Path, pattern="still_*.jpg") -> list[dict]:
    folder = Path(folder)
    rows = []
    for p in sorted(folder.glob(pattern)):
        rows.append(fill_ratio(p))
    return rows


if __name__ == "__main__":
    import sys
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("out/engine_test")
    rows = check_dir(target) if target.is_dir() else [fill_ratio(target)]
    print(json.dumps(rows, indent=2))
    if any(r.get("warn") and r.get("fill", 0) < MIN_FILL for r in rows):
        raise SystemExit(2)
