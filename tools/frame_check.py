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
    foc = focus_part_bbox(im)
    why = []
    occupied = None
    focus = None
    core = None
    if part.any():
        pc = part.copy()
        pc[int(h * 0.80):, int(w * 0.40):] = False   # bottom-right scale-cue gutter
        if pc.any():
            ys, xs = np.where(pc)
            core = [float(xs.min()) * sx, float(ys.min()) * sy, float(xs.max()) * sx, float(ys.max()) * sy]
    if occ:
        occupied = [occ[0] * sx, occ[1] * sy, occ[2] * sx, occ[3] * sy]
        box = core or occupied
        cy = (box[1] + box[3]) / 2
        if cy < CENTER_Y[0] or cy > CENTER_Y[1]:
            why.append(f"occupied center y {cy:.0f} outside {CENTER_Y[0]}-{CENTER_Y[1]}")
        area = max(1.0, (occupied[2] - occupied[0]) * (occupied[3] - occupied[1]))
        empty = 1.0 - area / (cap_size[0] * cap_size[1])
        # A tall skinny subject (standing battery pack) can fill 60%+ of the
        # safe box on its long axis while the bbox still covers <14% of the
        # 9:16 frame. Only treat high emptiness as a fail when the focus is
        # also under-filled — same rule as autoframe_check.
        if empty > EMPTY_MAX:
            foc_fill = 0.0
            if foc:
                fw = max(0.0, (foc[2] - foc[0]) * sx)
                fh = max(0.0, (foc[3] - foc[1]) * sy)
                foc_fill = max(fw / (0.84 * cap_size[0]), fh / (0.56 * cap_size[1]))
            if foc_fill < 0.40:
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


# Auto-frame QA (1080x1920): focus must sit in x 8-92% / y 8-64% (above the
# caption band at y 1282-1376), fill at least 40% of that safe box, and
# mid-episode frames must not be >85% empty cream.
AUTO_SAFE = {"x0": 0.08, "x1": 0.92, "y0": 0.08, "y1": 0.64}
AUTO_MIN_FILL = 0.40
AUTO_EMPTY_MAX = 0.85
AUTO_EDGE_SLACK = 10  # px of AA / cream-threshold slop at 1080x1920


def autoframe_check(path, cap_size=(1080, 1920), mid_episode=True):
    """Fail if the focus bbox is < 40% of the safe box, exceeds the safe box,
    or (mid-episode) the frame is > 85% empty background.
    """
    from PIL import Image
    import numpy as np
    path = Path(path)
    im = Image.open(path).convert("RGB")
    w, h = im.size
    sx, sy = cap_size[0] / w, cap_size[1] / h
    arr = np.asarray(im).astype(np.float32)
    part = np.abs(arr - np.array(CREAM, dtype=np.float32)).sum(-1) > 48
    foc = focus_part_bbox(im)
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
    if foc:
        focus = [foc[0] * sx, foc[1] * sy, foc[2] * sx, foc[3] * sy]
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
        if focus[3] > safe["y1"] + slack:
            why.append(f"focus bottom {focus[3]:.0f} > safe {safe['y1']:.0f} (caption band)")
        if fill < AUTO_MIN_FILL:
            why.append(f"focus fill {fill:.3f} < {AUTO_MIN_FILL:.2f} of safe box")
    else:
        why.append("no focus bbox")
    if occ:
        occupied = [occ[0] * sx, occ[1] * sy, occ[2] * sx, occ[3] * sy]
        area = max(1.0, (occupied[2] - occupied[0]) * (occupied[3] - occupied[1]))
        empty = 1.0 - area / (cap_size[0] * cap_size[1])
    else:
        empty = 1.0
        if "no focus bbox" not in why:
            why.append("no subject separated from cream")
    # Tight close-ups of a skinny part can have a high empty_ratio even when
    # they correctly fill >=40% of the safe box; only fail emptiness when the
    # frame is also under-filled (true blank / near-empty shots).
    if mid_episode and empty > AUTO_EMPTY_MAX and fill < AUTO_MIN_FILL:
        why.append(f"empty_ratio {empty:.3f} > {AUTO_EMPTY_MAX} mid-episode")
    return {
        "ok": not why,
        "path": str(path),
        "focus_bbox": [int(round(v)) for v in focus] if focus else None,
        "focus_fill": round(fill, 3),
        "empty_ratio": round(empty, 3),
        "safe_box": {k: round(v, 1) for k, v in safe.items()},
        "mid_episode": bool(mid_episode),
        "why": why,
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
