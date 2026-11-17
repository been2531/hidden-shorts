"""trace_2d: derive the 2D cutaway (parts.json) FROM the registered real photo.

Real photo first, 2D derived: the photo defines world coordinates
(world = s * photo_content_px + t), so the housing cannot drift from it.

  1. content crop      letterbox / flat bands removed automatically
  2. object mask       dark low-saturation pixels, largest component = object,
                       next component touching the object's front = mating part
  3. features          mechanism template's measuring rules (column / row scans
                       on the mask) -> named photo points (handle line, head top,
                       spout exit, guard, filler mouth, ...)
  4. outline           housing silhouette traced from the mask (upper envelope;
                       occluded columns, e.g. under a hand, linearly bridged),
                       simplified (Douglas-Peucker) -> body path
  5. internals         the mechanism template's canonical parts.json warped by a
                       thin-plate spline from its named control points to the
                       measured ones (internals keep their topology; no
                       hand-typed coordinates per episode)
  6. anchors           measured features become opening_real anchors (key =
                       object, ref = context); HELD-OUT features (not used as
                       spline control points) give the honest registration check

Output contract: assets/2d/<topic>/parts.json (+ trace_report.json with every
measurement, the mask stats and what was bridged/assumed).
"""
from __future__ import annotations
import math

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------- photo
def content_crop(img: Image.Image, flat_std=8.0, min_band=8):
    """Rows whose std across the image is tiny are letterbox bands."""
    a = np.asarray(img.convert("RGB"), np.float32)
    rs = a.std(axis=(1, 2))
    rows = np.where(rs > flat_std)[0]
    cs = a.std(axis=(0, 2))
    cols = np.where(cs > flat_std)[0]
    y0, y1 = int(rows[0]), int(rows[-1]) + 1
    x0, x1 = int(cols[0]), int(cols[-1]) + 1
    if y0 < min_band:
        y0 = 0
    if img.height - y1 < min_band:
        y1 = img.height
    return [x0, y0, x1, y1]


def object_mask(img: Image.Image, crop, lum_max=70, sat_max=40):
    from scipy import ndimage as nd
    a = np.asarray(img.convert("RGB").crop(crop), np.float32)
    lum, sat = a.mean(2), a.max(2) - a.min(2)
    m = nd.binary_opening((lum < lum_max) & (sat < sat_max), iterations=1)
    lab, n = nd.label(m)
    sizes = nd.sum(m, lab, range(1, n + 1))
    order = np.argsort(sizes)[::-1]
    obj = lab == (order[0] + 1)
    mate = lab == (order[1] + 1) if n > 1 else np.zeros_like(obj)
    skin = (a[..., 0] > a[..., 2] + 25) & (a[..., 0] > 90)          # occluders (hands)
    return obj, mate, skin


def object_mask_full(img: Image.Image, crop, obj, skin, iters=6):
    """Whole object incl. its highlights (the dark mask misses lit plastic):
    GrabCut seeded with the dark mask as sure/probable object, far pixels as
    background and the occluder (hand) as background -- the hand is never
    part of the object; what it hides is reconstructed from the template
    prior, not traced.  Largest component, holes filled."""
    import cv2
    from scipy import ndimage as nd
    a = np.asarray(img.convert("RGB").crop(tuple(crop)))
    m = np.full(obj.shape, cv2.GC_PR_BGD, np.uint8)
    dist = nd.distance_transform_edt(~obj)
    m[dist < 15] = cv2.GC_PR_FGD
    m[nd.binary_erosion(obj, iterations=3)] = cv2.GC_FGD
    m[dist > 70] = cv2.GC_BGD
    m[nd.binary_dilation(skin, iterations=2)] = cv2.GC_BGD
    cv2.setRNGSeed(7)
    bg, fg = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.grabCut(cv2.cvtColor(a, cv2.COLOR_RGB2BGR), m, None, bg, fg, iters, cv2.GC_INIT_WITH_MASK)
    seg = (m == cv2.GC_FGD) | (m == cv2.GC_PR_FGD)
    lab, n = nd.label(seg)
    if n == 0:
        return obj
    sz = nd.sum(seg, lab, range(1, n + 1))
    return nd.binary_fill_holes(lab == (1 + int(np.argmax(sz))))


def prior_fit(x, data, conf, prior, lam=0.03, mu=40.0):
    """Edge reconstruction with a shape prior: minimise
         sum_conf (y-d)^2 + lam*sum (y-prior)^2 + mu*sum (y'')^2
    Visible columns follow the photo, hidden ones follow the template prior,
    and the curvature penalty keeps the whole edge smooth (no ridge)."""
    from scipy import sparse
    from scipy.sparse.linalg import spsolve
    n = len(x)
    w = conf.astype(float)
    D = sparse.diags([np.ones(n - 2), -2 * np.ones(n - 2), np.ones(n - 2)], [0, 1, 2], shape=(n - 2, n))
    A = sparse.diags(w + lam) + mu * (D.T @ D)
    b = w * np.nan_to_num(data) + lam * prior
    return spsolve(A.tocsc(), b)


def runs(col, gap=3, min_len=3):
    ys = np.where(col)[0]
    if not len(ys):
        return []
    parts = np.split(ys, np.where(np.diff(ys) > gap)[0] + 1)
    return [(int(p[0]), int(p[-1])) for p in parts if len(p) >= min_len]


def douglas_peucker(pts, eps):
    if len(pts) < 3:
        return pts
    a, b = np.array(pts[0], float), np.array(pts[-1], float)
    ab = b - a
    n = np.hypot(*ab) or 1e-9
    d = [abs(ab[0] * (p[1] - a[1]) - ab[1] * (p[0] - a[0])) / n for p in pts[1:-1]]
    i = int(np.argmax(d)) + 1
    if d[i - 1] > eps:
        return douglas_peucker(pts[:i + 1], eps)[:-1] + douglas_peucker(pts[i:], eps)
    return [pts[0], pts[-1]]


# ---------------------------------------------------------------- warp
class TPS:
    """2D thin-plate spline: src -> dst (exact at control points)."""

    def __init__(self, src, dst, reg=0.0):
        src, dst = np.asarray(src, float), np.asarray(dst, float)
        n = len(src)
        K = self._U(np.linalg.norm(src[:, None] - src[None], axis=2)) + reg * np.eye(n)
        P = np.c_[np.ones(n), src]
        L = np.zeros((n + 3, n + 3))
        L[:n, :n], L[:n, n:], L[n:, :n] = K, P, P.T
        Y = np.r_[dst, np.zeros((3, 2))]
        self.W = np.linalg.solve(L, Y)
        self.src = src

    @staticmethod
    def _U(r):
        with np.errstate(divide="ignore", invalid="ignore"):
            u = r * r * np.log(r * r)
        return np.nan_to_num(u)

    def __call__(self, pts):
        p = np.atleast_2d(np.asarray(pts, float))
        U = self._U(np.linalg.norm(p[:, None] - self.src[None], axis=2))
        n = len(self.src)
        return U @ self.W[:n] + np.c_[np.ones(len(p)), p] @ self.W[n:]

    def jac(self, pt, h=1.0):
        x, y = pt
        a = self([[x - h, y], [x + h, y], [x, y - h], [x, y + h]])
        return (a[1] - a[0]) / (2 * h), (a[3] - a[2]) / (2 * h)


def _fmt(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def warp_path(d, f):
    toks = d.replace(",", " ").split()
    out, nums = [], []
    for tk in toks:
        if tk.isalpha():
            if nums:
                out += _pairs(nums, f)
                nums = []
            out.append(tk)
        else:
            nums.append(float(tk))
    if nums:
        out += _pairs(nums, f)
    return " ".join(out)


def _pairs(nums, f):
    pts = f(np.array(nums, float).reshape(-1, 2))
    return [_fmt(v) for p in pts for v in p]


def warp_part(p, f):
    q = json.loads(json.dumps(p))
    ref = None
    if "path" in q:
        q["path"] = warp_path(q["path"], f)
    if "morph" in q and "path" in q["morph"]:
        q["morph"]["path"] = warp_path(q["morph"]["path"], f)
    if "box" in q:
        x0, y0, x1, y1 = q["box"]
        c = f([[x0, y0], [x1, y0], [x1, y1], [x0, y1]])
        q["box"] = [round(float(c[:, 0].min()), 1), round(float(c[:, 1].min()), 1),
                    round(float(c[:, 0].max()), 1), round(float(c[:, 1].max()), 1)]
        ref = ((x0 + x1) / 2, (y0 + y1) / 2)
    for k in ("c", "p0", "p1"):
        if k in q:
            ref = ref or tuple(q[k])
            q[k] = [round(float(v), 1) for v in f([q[k]])[0]]
    if isinstance(q.get("impact"), dict) and "x" in q["impact"]:
        q["impact"]["x"] = round(float(f([[q["impact"]["x"], 1100]])[0][0]), 1)
    # local scale for displacements / pivots
    ref = ref or _path_centre(p.get("path"))
    if ref is not None:
        jx, jy = f.jac(ref)
        for mv_key in ("move", "move_end"):
            for mv in q.get(mv_key) or []:
                if "dx" in mv:
                    mv["dx"] = round(mv["dx"] * float(np.hypot(*jx)), 2)
                if "dy" in mv:
                    mv["dy"] = round(mv["dy"] * float(np.hypot(*jy)), 2)
                if "pivot" in mv:
                    mv["pivot"] = [round(float(v), 1) for v in f([mv["pivot"]])[0]]
    return q


def _path_centre(d):
    if not d:
        return None
    nums = [float(t) for t in d.replace(",", " ").split() if not t.isalpha()]
    a = np.array(nums).reshape(-1, 2)
    return tuple(a.mean(0))


# ---------------------------------------------------------------- driver
def trace(photo: Path, template_name: str, out_dir: Path, hints: dict | None = None) -> dict:
    """photo -> parts.json + trace_report.json + opening_real block."""
    import importlib
    tpl = importlib.import_module(f"hs_pipeline.templates.{template_name}")
    img = Image.open(photo)
    crop = (hints or {}).get("crop") or content_crop(img)
    obj, mate, skin = object_mask(img, crop, **(hints or {}).get("mask", {}))
    feats, notes = tpl.measure(obj, mate, skin, (hints or {}).get("features"))
    full = object_mask_full(img, crop, obj, skin)
    res = tpl.build(feats, crop, ROOT, hints or {}, obj=obj, skin=skin, full=full)
    out_dir.mkdir(parents=True, exist_ok=True)
    # templates whose subject is a handheld device opt out: the skin mask of a
    # hall photo gave a jagged, floating scribble (review_1117c)
    hand = hand_part(skin, res["map"], rgb=img.convert("RGB").crop(tuple(crop))) if getattr(tpl, "HAND_OUTLINE", True) else None
    if hand:      # the photo's hand carried into the 2D as an ivory line (no pop at the peel)
        res["parts"]["parts"] = [p for p in res["parts"]["parts"] if p["id"] != "hand"] + [hand]
        res["parts"].setdefault("vars", {})["hand"] = 0
    (out_dir / "parts.json").write_text(json.dumps(res["parts"], indent=1))
    iou = silhouette_iou(out_dir / "parts.json", res["map"], obj, skin, tpl.SILHOUETTE)
    edge_fit = outline_fit(out_dir / "parts.json", res["map"], full, skin, tpl.EDGE_FIT_PARTS)   # whole-object mask
    shape = None
    if hasattr(tpl, "shape_class"):
        from flat2d.scene import Scene as _S
        _sc = _S(out_dir / "parts.json")
        _g = next(i for i in _sc.items(_sc.defaults) if i["id"] == "body")["geo"][0][0]
        shape = {**tpl.shape_class(_g), **getattr(tpl, "SHAPE_MIN", {})}
    report = {"photo": str(Path(photo).resolve().relative_to(ROOT)) if ROOT in Path(photo).resolve().parents else str(photo), "template": template_name, "crop": crop, "features_px": feats,
              "notes": notes + res.get("notes", []), "map": res["map"], "holdout": res.get("holdout"),
              "mask_px": int(obj.sum()), "mate_px": int(mate.sum()), "silhouette_iou": iou, "edge_fit": edge_fit,
              "shape_class": shape}
    (out_dir / "trace_report.json").write_text(json.dumps(report, indent=1))
    return {"parts": out_dir / "parts.json", "report": report, "opening_real": res["opening_real"]}


def hand_part(skin, wmap, min_frac=0.01, smooth_px=3.0, rgb=None, sat_max=0.58):
    """Hand (occluder) outline from the skin mask -> open ivory line part in
    world coords (style "line", opacity var "hand").  Edges on the crop
    border are dropped (the hand leaves the frame there, no fake contour)."""
    import cv2
    from scipy import ndimage as nd
    if rgb is not None:   # real skin is moderately saturated; false-colour screens (thermal) are not a hand
        hsv = np.asarray(rgb.convert("HSV"), np.float32) / 255.0
        skin = skin & (hsv[..., 1] < sat_max)
    m = nd.binary_opening(nd.binary_closing(skin, iterations=3), iterations=2)
    lab, n = nd.label(m)
    if not n:
        return None
    sizes = nd.sum(m, lab, range(1, n + 1))
    # a holding hand enters from the frame edge: skin-coloured blobs that do
    # not touch the crop border (a face / warm patch on a screen) are not it
    b = 6     # (the open/close above erodes ~3 px off the border)
    edge = set(np.unique(np.r_[lab[:b].ravel(), lab[-b:].ravel(), lab[:, :b].ravel(), lab[:, -b:].ravel()])) - {0}
    keep = [i + 1 for i, a in enumerate(sizes) if a >= min_frac * m.size and (i + 1) in edge]
    if not keep:
        return None
    m = np.isin(lab, keep).astype(np.uint8)
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    H_, W_ = m.shape
    s, (tx, ty) = wmap["s"], wmap["t"]
    subs = []
    for c in cs:
        P = c[:, 0, :].astype(float)
        if len(P) < 30:
            continue
        P = np.c_[nd.gaussian_filter1d(P[:, 0], smooth_px, mode="wrap"), nd.gaussian_filter1d(P[:, 1], smooth_px, mode="wrap")]
        on = (P[:, 0] > 8) & (P[:, 0] < W_ - 9) & (P[:, 1] > 8) & (P[:, 1] < H_ - 9)
        # split into runs of interior points (closed loop if nothing touches the border)
        if on.all():
            runs = [np.r_[np.arange(len(P)), 0]]
        else:
            k = int(np.argmin(on))
            idx = np.roll(np.arange(len(P)), -k)
            runs, cur = [], []
            for i in idx:
                if on[i]:
                    cur.append(i)
                elif cur:
                    runs.append(np.array(cur)); cur = []
            if cur:
                runs.append(np.array(cur))
        for r in runs:
            if len(r) < 20:
                continue
            Q = resample_arc(P[r], 4.0)
            subs.append(" ".join(("M" if j == 0 else "L") + f" {s * x + tx:.1f} {s * y + ty:.1f}" for j, (x, y) in enumerate(Q)))
    if not subs:
        return None
    return {"id": "hand", "kind": "path", "style": "line", "z": 12, "path": " ".join(subs),
            "stroke": {"w": 3.2, "color": "line"}, "opacity": {"var": "hand", "lo": 0.0, "hi": 0.85},
            "note": "the opening photo's hand as an ivory outline (trace_2d.hand_part); fades after the reveal"}


def silhouette_iou(parts_path, wmap, obj, skin, part_ids):
    """Independent registration check: the drawn housing parts rasterised back
    into photo crop px vs the photo's object mask (hand-occluded pixels are
    excluded from both: unknown there)."""
    from PIL import ImageDraw
    from flat2d.scene import Scene
    sc = Scene(Path(parts_path))
    s, (tx, ty) = wmap["s"], wmap["t"]
    H, W = obj.shape
    im = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(im)
    for it in sc.items(sc.defaults):
        if it["id"] not in part_ids:
            continue
        for g, closed in it["geo"]:
            pts = [((x - tx) / s, (y - ty) / s) for x, y in g]
            if len(pts) > 2:
                d.polygon(pts, fill=255)
    drawn = np.asarray(im) > 0
    from scipy import ndimage as nd
    known = ~nd.binary_dilation(skin, iterations=4)
    a, b = drawn & known, obj & known
    inter, union = (a & b).sum(), (a | b).sum()
    return round(float(inter / max(1, union)), 4)


def outline_fit(parts_path, wmap, obj, skin, part_ids, tol_w=0.015, world_w=1000.0):
    """Independent registration check that does NOT reuse the traced points:
    every drawn outline sample of the housing parts is compared with the
    nearest silhouette edge of the photo mask (world units / W).  Samples
    whose edge is unobservable are excluded with a stated reason: next to a
    hand (occluded) or with dark housing on both sides (an interior seam,
    e.g. handle bottom against the dark lever plate: the mask has no edge)."""
    from flat2d.scene import Scene, resample
    from scipy import ndimage as nd
    sc = Scene(Path(parts_path))
    s, (tx, ty) = wmap["s"], wmap["t"]
    H, W = obj.shape
    filled = nd.binary_fill_holes(nd.binary_closing(obj, iterations=2))
    edge = filled ^ nd.binary_erosion(filled)
    dt = nd.distance_transform_edt(~edge)
    near_skin = nd.binary_dilation(skin, iterations=8)
    out = {}
    for it in sc.items(sc.defaults):
        if it["id"] not in part_ids:
            continue
        g = np.asarray(it["geo"][0][0], float)
        P = resample(np.vstack([g, g[:1]]), 3.0)
        ds, occl, seam = [], 0, 0
        for i in range(len(P) - 1):
            (x, y), (x2, y2) = P[i], P[i + 1]
            px, py = (x - tx) / s, (y - ty) / s
            ix, iy = int(round(px)), int(round(py))
            if not (0 <= ix < W and 0 <= iy < H):
                continue
            if near_skin[iy, ix]:
                occl += 1
                continue
            nx, ny = -(y2 - y), (x2 - x)
            n = math.hypot(nx, ny) or 1.0
            a = [(int(round(px + k * nx / n * 7)), int(round(py + k * ny / n * 7))) for k in (-1, 1)]
            if all(0 <= u < W and 0 <= v < H and filled[v, u] for u, v in a):
                seam += 1
                continue
            ds.append(dt[iy, ix] * s / world_w)
        ds = np.asarray(ds) if ds else np.zeros(1)
        out[it["id"]] = {"n": int(len(ds)), "occluded": occl, "seam": seam,
                         "p50_w": round(float(np.median(ds)), 4), "p90_w": round(float(np.percentile(ds, 90)), 4),
                         "within_tol": round(float((ds <= tol_w).mean()), 3)}
    return out


# -- smooth outlines (no polygon facets at any zoom) ------------------------
def smooth_profile(prof, sigma_px=0.6):
    """y(x) silhouette profile (one sample per pixel column) -> C2 smoothing
    spline.  The smoothing budget s = n*sigma^2 removes pixel quantisation
    (~0.3-0.6 px) but keeps real shape (the neck concavity spans >20 px)."""
    from scipy.interpolate import UnivariateSpline
    x = np.array([p[0] for p in prof], float)
    y = np.array([p[1] for p in prof], float)
    return UnivariateSpline(x, y, k=3, s=len(x) * sigma_px ** 2)


def catmull_rom(pts, n_per=24, alpha=0.5):
    """Centripetal Catmull-Rom through pts (no overshoot/cusps), endpoints kept."""
    P = [np.asarray(p, float) for p in pts]
    P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        t0 = 0.0
        t1 = t0 + max(1e-6, np.linalg.norm(p1 - p0) ** alpha)
        t2 = t1 + max(1e-6, np.linalg.norm(p2 - p1) ** alpha)
        t3 = t2 + max(1e-6, np.linalg.norm(p3 - p2) ** alpha)
        for t in np.linspace(t1, t2, n_per, endpoint=False):
            a1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
            a2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
            a3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
            b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
            b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
            out.append(tuple((t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2))
    out.append(tuple(P[-2]))
    return out


def resample_arc(pts, step):
    """Uniform arc-length resampling (endpoints kept)."""
    P = np.asarray(pts, float)
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    if d[-1] <= step:
        return [tuple(P[0]), tuple(P[-1])]
    s = np.linspace(0, d[-1], int(np.ceil(d[-1] / step)) + 1)
    return list(zip(np.interp(s, d, P[:, 0]), np.interp(s, d, P[:, 1])))


def screen_step_world(hints: dict) -> float:
    """World step so a vertex is <= screen_step_px apart at the episode's max
    zoom on the FINAL width (resolution-aware: close-ups stay smooth)."""
    z = float(hints.get("max_zoom", 6.0))
    w = float(hints.get("final_width", 1080))
    px = float(hints.get("screen_step_px", 3.0))
    return px / (z * w / 1000.0)
