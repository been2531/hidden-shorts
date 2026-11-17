"""Shared measure/build for exam-hall handheld-device openings.

The opening photo is a full exam-hall still. object_mask on the full frame
would pick desks/coats, so trace_inputs.json supplies a tight crop around the
handheld device. World coordinates stay in full-photo space
(world = s * orig_px, s = WORLD_W / photo_w) so the hall framing can be
restored in opening_real.crop. The tight crop is only a measuring window.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from scipy import ndimage as nd
from scipy.spatial import ConvexHull
from PIL import Image, ImageDraw

from hs_pipeline.trace_2d import resample_arc, screen_step_world

WORLD_W, WORLD_H = 1000.0, 1778.0

# Unit-bbox icon of a handheld exam-hall device (rounded rectangle). Both the
# RF detector and the thermal camera are this class after bbox normalisation.
ICON = [
    (0.08, 0.00), (0.25, 0.00), (0.50, 0.00), (0.75, 0.00), (0.92, 0.00),
    (1.00, 0.08), (1.00, 0.25), (1.00, 0.50), (1.00, 0.75), (1.00, 0.92),
    (0.92, 1.00), (0.75, 1.00), (0.50, 1.00), (0.25, 1.00), (0.08, 1.00),
    (0.00, 0.92), (0.00, 0.75), (0.00, 0.50), (0.00, 0.25), (0.00, 0.08),
]
SHAPE_MIN = {"iou_icon_min": 0.80, "solidity_min": 0.70}


def shape_class(pts, icon=None):
    """Silhouette shape metrics vs the handheld-device class (crop or world)."""
    P = np.asarray(pts, float)
    x0, y0 = P.min(0)
    x1, y1 = P.max(0)
    U = (P - [x0, y0]) / [max(1e-6, x1 - x0), max(1e-6, y1 - y0)]
    N = 400

    def rast(Q):
        im = Image.new("L", (N, N), 0)
        ImageDraw.Draw(im).polygon([(qx * (N - 1), qy * (N - 1)) for qx, qy in Q], fill=1)
        return np.asarray(im, bool)

    a, b = rast(U), rast(icon or ICON)
    iou = float((a & b).sum() / max(1, (a | b).sum()))

    def area(Q):
        q = np.asarray(Q)
        return 0.5 * abs(np.dot(q[:, 0], np.roll(q[:, 1], 1)) - np.dot(q[:, 1], np.roll(q[:, 0], 1)))

    hull = ConvexHull(U)
    solidity = float(area(U) / max(1e-9, hull.volume))
    per = float(np.hypot(*np.diff(np.vstack([U, U[:1]]), axis=0).T).sum())
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(np.vstack([U, U[:1]]), axis=0).T))]
    t = np.linspace(0, L[-1], 1000, endpoint=False)
    Uc = np.vstack([U, U[:1]])
    R = np.c_[np.interp(t, L, Uc[:, 0]), np.interp(t, L, Uc[:, 1])]
    Sm = np.c_[nd.gaussian_filter1d(R[:, 0], 20, mode="wrap"), nd.gaussian_filter1d(R[:, 1], 20, mode="wrap")]
    per_s = float(np.hypot(*np.diff(np.vstack([Sm, Sm[:1]]), axis=0).T).sum())
    return {"iou_icon": round(iou, 3), "solidity": round(solidity, 3), "roughness": round(per / max(1e-9, per_s), 3)}


def _filled(mask):
    return nd.binary_fill_holes(nd.binary_closing(mask, iterations=2))


def _compact(mask):
    """True if the mask looks like one device, not a spilled GrabCut fill."""
    if mask is None or int(mask.sum()) < 200:
        return False
    ys, xs = np.where(mask)
    bw, bh = int(xs.max() - xs.min()) + 1, int(ys.max() - ys.min()) + 1
    solid = float(mask.sum()) / (bw * bh)
    H, W = mask.shape
    # int(): numpy 2 keeps bool+bool as bool (True), which would pass touches<=2
    # even when the mask touches every side of the crop (GrabCut spill).
    touches = (int(xs.min() == 0) + int(ys.min() == 0)
               + int(xs.max() == W - 1) + int(ys.max() == H - 1))
    frac = float(mask.sum()) / (H * W)
    return solid >= 0.55 and frac <= 0.72 and touches <= 2


def measure(obj, mate, skin, hints=None):
    """Device envelope in tight-crop px."""
    notes = []
    use = _filled(obj)
    if int(use.sum()) < 200:
        return {}, ["measure: object mask too small"]
    ys, xs = np.where(use)
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())

    def mid_x(y):
        row = np.where(use[int(np.clip(y, 0, use.shape[0] - 1))])[0]
        return float(row.mean()) if len(row) else float((x0 + x1) / 2)

    def mid_y(x):
        col = np.where(use[:, int(np.clip(x, 0, use.shape[1] - 1))])[0]
        return float(col.mean()) if len(col) else float((y0 + y1) / 2)

    def corner(px, py, rad=18):
        yy, xx = np.where(use)
        d = (xx - px) ** 2 + (yy - py) ** 2
        i = int(np.argmin(d))
        return float(xx[i]), float(yy[i])

    f = {
        "device_left": (float(x0), mid_y(x0)),
        "device_right": (float(x1), mid_y(x1)),
        "device_top": (mid_x(y0), float(y0)),
        "device_bottom": (mid_x(y1), float(y1)),
        "device_tl": corner(x0, y0),
        "device_tr": corner(x1, y0),
        "device_bl": corner(x0, y1),
        "device_br": corner(x1, y1),
        "device_c": (float(xs.mean()), float(ys.mean())),
    }
    holes = _filled(obj) & ~obj
    if int(holes.sum()) > 80:
        lab, n = nd.label(holes)
        sizes = nd.sum(holes, lab, range(1, n + 1))
        k = int(np.argmax(sizes)) + 1
        hy, hx = np.where(lab == k)
        f["screen_c"] = (float(hx.mean()), float(hy.mean()))
        f["screen_tl"] = (float(hx.min()), float(hy.min()))
        f["screen_br"] = (float(hx.max()), float(hy.max()))
        notes.append("screen from hole in the dark mask")
    else:
        inset = 0.16
        cx, cy = f["device_c"]
        f["screen_c"] = (cx, cy - 0.04 * (y1 - y0))
        f["screen_tl"] = (x0 + inset * (x1 - x0), y0 + inset * (y1 - y0))
        f["screen_br"] = (x1 - inset * (x1 - x0), cy + 0.08 * (y1 - y0))
        notes.append("screen inset (no hole in mask)")
    if hints:
        for k, v in hints.items():
            if isinstance(v, (list, tuple)) and len(v) == 2:
                f[k] = (float(v[0]), float(v[1]))
                notes.append(f"hint {k}")
    return f, notes



def _contour(mask):
    import cv2
    m = (mask.astype(np.uint8) * 255)
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not cnts:
        return []
    c = max(cnts, key=cv2.contourArea)[:, 0, :].astype(float)
    return [[float(x), float(y)] for x, y in c]


def _inner_contour(mask, outer_area_min=None):
    """Largest hole (child contour) of the dark ring, in crop px, or None."""
    import cv2
    m = (mask.astype(np.uint8) * 255)
    cnts, hier = cv2.findContours(m, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    if not cnts or hier is None:
        return None
    hier = hier[0]
    holes = []
    for i, c in enumerate(cnts):
        parent = int(hier[i][3])
        if parent < 0:
            continue
        holes.append(c[:, 0, :].astype(float))
    if not holes:
        return None
    h = max(holes, key=lambda a: float(np.abs(np.dot(a[:, 0], np.roll(a[:, 1], 1)) - np.dot(a[:, 1], np.roll(a[:, 0], 1)))))
    if len(h) < 8:
        return None
    return [[float(x), float(y)] for x, y in h]


def _poly(pts, close=True):
    if not pts:
        return ""
    d = "M " + " ".join(f"{p[0]:.2f} {p[1]:.2f}" for p in pts)
    return d + (" Z" if close else "")


def _resample_closed(pts, n):
    P = np.asarray(pts, float)
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(np.vstack([P, P[:1]]), axis=0).T))]
    t = np.linspace(0, L[-1], int(n), endpoint=False)
    Pc = np.vstack([P, P[:1]])
    return np.c_[np.interp(t, L, Pc[:, 0]), np.interp(t, L, Pc[:, 1])]


def _smooth_closed(pts, sigma_w):
    """Gaussian-smooth a closed outline. sigma_w is in world units."""
    P = np.asarray(pts, float)
    per = float(np.hypot(*np.diff(np.vstack([P, P[:1]]), axis=0).T).sum())
    n = max(128, int(per / 0.6))
    R = _resample_closed(P, n)
    step = per / n
    sig = max(0.6, float(sigma_w) / max(step, 1e-6))
    Sm = np.c_[nd.gaussian_filter1d(R[:, 0], sig, mode="wrap"),
               nd.gaussian_filter1d(R[:, 1], sig, mode="wrap")]
    return Sm


def _min_radius_px(pts, zoom=1.0, width=1080, world_w=WORLD_W, corners=()):
    """Tightest curvature in screen px at a given zoom, corners exempt."""
    k = zoom * width / world_w
    P = np.asarray(pts, float)
    Pp = np.vstack([P[-1:], P, P[:1]])
    d = np.diff(Pp, axis=0)
    Lseg = np.hypot(d[:, 0], d[:, 1]) * k
    ang = np.arctan2(d[:, 1], d[:, 0])
    turn = np.abs((np.diff(ang) + np.pi) % (2 * np.pi) - np.pi)
    near = 3.0 / k + 1.0
    cs = [tuple(c) for c in corners]
    free = np.array([all(math.hypot(v[0] - c[0], v[1] - c[1]) > near for c in cs) for v in P]) if cs else np.ones(len(P), bool)
    if not free.any():
        return 99.0
    arc = (Lseg[:-1] + Lseg[1:]) / 2
    w = max(1, int(round(3.0 / max(1e-6, float(np.median(arc))))))
    ker = np.ones(2 * w + 1)
    tsum = np.convolve(turn, ker, "same")
    asum = np.convolve(arc, ker, "same")
    ok = np.convolve(free.astype(float), ker, "same") >= len(ker) - 0.5
    if not ok.any():
        return 99.0
    r = asum[ok] / np.maximum(tsum[ok], 1e-9)
    return float(r.min())


def _snap_corners(pts, seeds):
    P = np.asarray(pts, float)
    out = []
    for sx, sy in seeds:
        i = int(np.argmin((P[:, 0] - sx) ** 2 + (P[:, 1] - sy) ** 2))
        out.append((float(P[i, 0]), float(P[i, 1])))
    return out


def _finalize_outline(wpts, seeds, hints, notes, tag="outer"):
    """Smooth + resample until min radius >= 4.5 px at zoom 1.0 (gate uses episode zoom)."""
    # A too-fine sample (screen_step at default max_zoom=6 is ~0.46 world)
    # plus 0.1 rounding makes tiny segments; windowed curvature then reads
    # as a sub-4 px radius.  ~1.8 world stays under a 6 px facet at the
    # hall-shot zooms these episodes use (z <= ~2).
    step = 1.8
    chosen = None
    for sigma in (4.0, 6.0, 8.0, 10.0, 13.0, 16.0, 20.0):
        sm = _smooth_closed(wpts, sigma)
        try:
            dense = resample_arc([tuple(p) for p in sm], step)
        except Exception:
            dense = [tuple(p) for p in sm]
        corners = _snap_corners(dense, seeds) if seeds else []
        rpx = _min_radius_px(dense, zoom=1.0, corners=corners)
        cls = shape_class(dense)
        chosen = (dense, corners, sigma, rpx, cls)
        if rpx >= 4.5 and cls["iou_icon"] >= 0.80 and cls["solidity"] >= 0.70:
            notes.append(f"{tag} smoothed sigma={sigma} world, min_r={rpx:.1f}px@z1, {cls}")
            return dense, corners
    dense, corners, sigma, rpx, cls = chosen
    notes.append(f"{tag} smoothness short: sigma={sigma} min_r={rpx:.1f}px@z1, {cls}")
    return dense, corners


def _ring_polygon(outer, inner):
    """Bezel as one simple polygon: outer + a thin bridge + reversed inner."""
    O = np.asarray(outer, float)
    I = np.asarray(inner, float)
    # start the cut at the closest outer/inner pair
    d = ((O[:, None, 0] - I[None, :, 0]) ** 2 + (O[:, None, 1] - I[None, :, 1]) ** 2)
    oi, ii = np.unravel_index(int(np.argmin(d)), d.shape)
    O = np.vstack([O[oi:], O[:oi]])
    I = np.vstack([I[ii:], I[:ii]])
    # inner must travel the opposite direction so the cut does not cross
    # (reverse if the first inner step is parallel to the outer step)
    if np.dot(O[1] - O[0], I[1] - I[0]) > 0:
        I = np.vstack([I[0], I[:0:-1]])
    ring = np.vstack([O, I, O[0]])
    return [tuple(p) for p in ring]


def build(feats, crop, root: Path, hints: dict, obj=None, skin=None, full=None,
          canon_path: Path | None = None, housing_id: str = "detector") -> dict:
    notes = []
    photo_w = float((hints or {}).get("photo_w") or 720)
    s = WORLD_W / photo_w
    xoff, yoff = float(crop[0]), float(crop[1])
    t = (s * xoff, s * yoff)
    W = lambda p: (s * p[0] + t[0], s * p[1] + t[1])  # noqa: E731

    fo = _filled(obj) if obj is not None else None
    use_full = False
    if full is not None and _compact(full):
        if fo is None or int(full.sum()) <= int(1.15 * fo.sum()):
            use_full = True
    if use_full:
        use = _filled(full)
        notes.append("outline from GrabCut full mask")
        outer_px = _contour(use)
        inner_px = None
    else:
        notes.append("outline from dark-mask outer contour (GrabCut full was not compact)")
        outer_px = _contour(obj if obj is not None else fo)
        hole = 0.0
        if fo is not None and obj is not None:
            hole = float(fo.sum() - obj.sum()) / max(1.0, float(fo.sum()))
        inner_px = _inner_contour(obj) if (obj is not None and hole > 0.25) else None
        if inner_px:
            notes.append(f"housing is a bezel ring (screen hole frac {hole:.2f})")

    if not outer_px:
        raise RuntimeError("build: no usable device outline")

    outer_w = [W(p) for p in outer_px]
    seeds = [W(feats[k]) for k in ("device_tl", "device_tr", "device_br", "device_bl") if feats.get(k)]
    outer_d, corners = _finalize_outline(outer_w, seeds, hints, notes, tag="outer")

    ring_pts = None
    if inner_px:
        inner_w = [W(p) for p in inner_px]
        inner_d, inner_corners = _finalize_outline(inner_w, [], hints, notes, tag="inner")
        ring_pts = _ring_polygon(outer_d, inner_d)
        # the slit ends are real corners of this polygon (declared so they
        # are exempt from the min-radius gate)
        # first point is the outer slit; the inner start is at len(outer_d)
        slit = [ring_pts[0], ring_pts[len(outer_d)]]
        corners = list(corners) + slit

    housing_pts = ring_pts if ring_pts else outer_d

    canon = json.loads(Path(canon_path).read_text()) if canon_path and Path(canon_path).exists() else {
        "format": "hs_parts2d_v1", "world": [WORLD_W, WORLD_H], "parts": [], "flows": [], "vars": {},
        "license": {"license": "CC0", "author": "Hidden Systems (original vector drawing)", "credit_required": False},
    }

    parts = []
    found = False
    housing_path = _poly(housing_pts)
    housing_corners = [[round(x, 2), round(y, 2)] for x, y in corners]
    for p in canon.get("parts") or []:
        q = json.loads(json.dumps(p))
        if q.get("id") == "body":
            continue
        if q.get("id") == housing_id:
            q["kind"] = "path"
            q["style"] = q.get("style") or "metal"
            q["z"] = 8
            q["path"] = housing_path
            q["traced"] = True
            q["corners"] = housing_corners
            found = True
        parts.append(q)
    if not found:
        parts.append({"id": housing_id, "kind": "path", "style": "metal", "z": 8,
                      "path": housing_path, "traced": True, "corners": housing_corners})
    # Engine shape_class hook reads a part named "body" (solid OUTER, even when
    # the visible housing is a bezel ring). Parked off-world so it cannot show
    # on stage or inflate the hook bbox; stories must frame hook/payoff on
    # visible parts only.
    body_pts = [(x - 3000.0, y) for x, y in outer_d]
    parts.append({"id": "body", "kind": "path", "style": "metal", "z": 0,
                  "path": _poly(body_pts), "traced": False,
                  "note": "off-world solid outer; shape_class hook only"})

    if feats.get("screen_tl") and feats.get("screen_br"):
        st, sb = W(feats["screen_tl"]), W(feats["screen_br"])
        box = [round(min(st[0], sb[0]), 1), round(min(st[1], sb[1]), 1),
               round(max(st[0], sb[0]), 1), round(max(st[1], sb[1]), 1)]
        replaced = False
        for q in parts:
            if q.get("id") in ("detector_face", "thermal_screen", "screen_face"):
                q["kind"] = "rect"; q["style"] = "cavity"; q["z"] = 9; q["box"] = box; q["r"] = 8
                replaced = True
        if not replaced:
            parts.append({"id": "screen_face", "kind": "rect", "style": "cavity", "z": 9, "box": box, "r": 8})

    out = dict(canon)
    out["parts"] = parts
    out["world"] = [WORLD_W, WORLD_H]
    out["derived_from"] = {"template": "exam_device", "map": {"s": s, "t": list(t)}, "housing": housing_id}
    # the canon is the asset's own parts.json, so re-tracing must not append the
    # suffix again (it grew one copy per --force trace and changed the render hash)
    sfx = " | housing traced from the opening photo (tight crop); hall crop restored for the first shot."
    note = canon.get("note") or ""
    out["note"] = note if note.endswith(sfx) else note + sfx

    KEY = ("device_tl", "device_tr", "device_br", "device_bl", "device_top")
    REF = ("screen_c", "device_c")
    anchors = []
    for name in KEY + REF:
        if not feats.get(name):
            continue
        loc = feats[name]
        anchors.append([
            [round(loc[0] + xoff, 1), round(loc[1] + yoff, 1)],
            [round(float(v), 1) for v in W(loc)],
            name, "key" if name in KEY else "ref",
        ])
    photo_h = float((hints or {}).get("photo_h") or 1280)
    full_crop = [0, 0, int(photo_w), int(photo_h)]
    return {
        "parts": out,
        "map": {"s": s, "t": list(t)},
        "holdout": ["device_top"],
        "opening_real": {"crop": full_crop, "anchors": anchors, "fit": "similarity"},
        "notes": notes,
    }
