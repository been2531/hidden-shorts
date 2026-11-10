"""Subject fill-ratio check on cream-studio stills.

Warns (does not fail the render) when the subject bbox covers less than 60% of
the frame height. Target band is 60–80%.
"""
from __future__ import annotations

import json
from pathlib import Path

CREAM = (230, 221, 204)  # 0.90, 0.865, 0.80 in 8-bit
MIN_FILL = 0.60
MAX_FILL = 0.80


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
