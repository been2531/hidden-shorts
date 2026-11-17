"""Screen-space ink boxes: where the drawing actually is on one plan frame.

A label plate may not sit on top of the drawing (review_1117: "SIGNAL BURST"
covered the housing, "ENTRY CHECK" pointed at a grey box that carried the
text).  The layout needs the drawing's footprint BEFORE the render, so this
walks the scene's draw items for the frame's state and projects each visible
part's outline to screen coordinates.  Boxes are conservative (a part's
bounding box, not its pixels) and only parts big enough to read as content are
reported.
"""
from __future__ import annotations

import numpy as np

from .camera2d import box_screen


def ink_boxes(scene, frame, W: int, H: int, min_frac: float = 0.0025, min_opacity: float = 0.25):
    """Normalised [x0, y0, x1, y1] boxes of the parts drawn on this frame.

    min_frac: ignore parts whose on-screen box is smaller than this share of
    the frame area (dots/markers the leader itself points at)."""
    ww = scene.world[0]
    hide = tuple(frame.get("hide") or ())
    out = []
    for it in scene.items(frame["vars"], hide=hide):
        if it["opacity"] < min_opacity:
            continue
        pts = []
        for g, _closed in it["geo"]:
            g = np.asarray(g, float)
            if len(g) < 2:
                continue
            pts.append(g)
        if not pts:
            continue
        a = np.concatenate(pts, 0)
        bb = [float(a[:, 0].min()), float(a[:, 1].min()), float(a[:, 0].max()), float(a[:, 1].max())]
        sb = box_screen(frame["pose"], bb, W, H, ww)
        if not sb:
            continue
        x0, y0 = max(0.0, sb[0]), max(0.0, sb[1])
        x1, y1 = min(1.0, sb[2]), min(1.0, sb[3])
        if x1 <= x0 or y1 <= y0:
            continue
        if (x1 - x0) * (y1 - y0) < min_frac:
            continue
        out.append([round(x0, 5), round(y0, 5), round(x1, 5), round(y1, 5)])
    return out


def ink_cover(box, ink, W: int, H: int, grid: int = 100) -> float:
    """Share of a plate box covered by the UNION of the ink boxes (0..1).

    A coarse grid keeps overlapping part boxes from double counting."""
    if not box:
        return 0.0
    bx = [box[0] / W, box[1] / H, box[2] / W, box[3] / H]
    if bx[2] <= bx[0] or bx[3] <= bx[1]:
        return 0.0
    import numpy as np
    mask = np.zeros((grid, grid), bool)
    for b in ink or ():
        x0, x1 = max(bx[0], b[0]), min(bx[2], b[2])
        y0, y1 = max(bx[1], b[1]), min(bx[3], b[3])
        if x1 <= x0 or y1 <= y0:
            continue
        i0 = int(round((x0 - bx[0]) / (bx[2] - bx[0]) * grid))
        i1 = int(round((x1 - bx[0]) / (bx[2] - bx[0]) * grid))
        j0 = int(round((y0 - bx[1]) / (bx[3] - bx[1]) * grid))
        j1 = int(round((y1 - bx[1]) / (bx[3] - bx[1]) * grid))
        mask[max(0, j0):min(grid, max(j0 + 1, j1)), max(0, i0):min(grid, max(i0 + 1, i1))] = True
    return float(mask.mean())
