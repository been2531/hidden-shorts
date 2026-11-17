"""Mechanism template: automatic shut-off fuel nozzle (venturi + diaphragm latch).

Canonical drawing: fuel_nozzle_autoshutoff.parts.json (template coords).
measure(): photo mask -> named features (crop px). build(): features -> world
map (photo defines world), thin-plate warp of the canonical parts from the
template control points to the measured ones, traced housing outline, and
opening_real anchors (key/ref, plus held-out checks).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from hs_pipeline.trace_2d import douglas_peucker, runs, warp_part

HERE = Path(__file__).resolve().parent
CANON = HERE / "fuel_nozzle_autoshutoff.parts.json"

# template control points (canonical drawing coordinates)
OLD = {
    "hose_end": (-60, 380), "hose_joint": (118, 517), "body_back_top": (112, 404), "body_back_bottom": (112, 550),
    "head_top": (520, 352), "body_top_front": (690, 362), "spout_exit": (772, 428),
    "head_front_lower": (756, 600), "head_bottom_front": (700, 666), "handle_bottom": (300, 606),
    "guard_rear_top": (168, 572), "guard_rear_bottom": (190, 792), "guard_front_bottom": (650, 792),
    "spout_bend": (878, 520), "spout_tip": (905, 902),
    "tank_tl": (600, 780), "tank_tr": (962, 780), "tank_bl": (600, 1150), "tank_br": (962, 1150),
    "neck_l": (860, 708), "neck_r": (934, 708),
    "lever_rear": (220, 744), "lever_pivot": (635, 715), "poppet": (336, 428), "chamber": (636, 590),
}
# features measured on the photo that are OBJECT (key) vs context (ref)
KEY = ("hose_joint", "body_back_top", "body_back_bottom", "head_top", "body_top_front", "spout_exit",
       "head_front_lower", "head_bottom_front", "guard_rear_bottom")
REF = ("filler_mouth", "hose_end", "guard_rear_top")
# per-photo hints the automatic measure cannot be trusted for (reported as
# "needs AI" by the trace module until trace_inputs.json supplies them)
REQUIRED_HINTS = ("hose_joint",)
# what real_opening asks for when the episode has no photo yet
OPENING_PROMPT = ("Photorealistic close-up of a hand holding a black automatic-shutoff fuel pump nozzle, "
                  "inserted into a car's fuel filler, strictly SIDE-ON view (nozzle axis parallel to the image "
                  "plane), spout pointing right and down into the filler, hose leaving to the left, neutral daylight, "
                  "plain grey car body background, no text, no logos, sharp focus, 9:16 portrait")
POSE_SPEC = {"view": "side-on, spout to the right", "object_frac_w": [0.55, 0.8],
             "object_centre": [0.5, 0.45], "must_show": ["spout exit", "head top", "handle back", "guard"],
             "occluders_ok": ["hand on the handle"], "min_px": [720, 1280]}
# housing parts compared with the photo mask (independent registration check)
SILHOUETTE = ("body", "guard", "hose", "lever")
EDGE_FIT_PARTS = ("body", "guard")   # the housing that registers with the photo
# features that are NOT spline control points: their residual is the honest check
HOLDOUT = ("head_top", "head_front_lower")


def measure(obj, mate, skin, hints=None):
    """Column/row scans on the object mask. Returns (features crop px, notes)."""
    H, W = obj.shape
    notes = []
    cols = np.where(obj.any(0))[0]
    x_max = int(cols.max())
    top = np.array([np.argmax(obj[:, x]) if obj[:, x].any() else -1 for x in range(W)])
    bot = np.array([H - 1 - np.argmax(obj[::-1, x]) if obj[:, x].any() else -1 for x in range(W)])
    f = {}
    # spout exit: front-most object column, middle of its run
    r = runs(obj[:, x_max - 4]) or runs(obj[:, x_max - 8])
    f["spout_exit"] = (x_max - 2, (r[0][0] + r[0][1]) / 2)
    # filler mouth (mating part): centroid of the second component
    ys, xs = np.nonzero(mate)
    f["filler_mouth"] = (float(xs.mean()), float(ys.mean())) if len(xs) else None
    # hose -> handle joint: end of the thin (ferrule) zone left of the handle
    thick = np.array([max([b - a for a, b in runs(obj[:, x])] or [0]) for x in range(W)])
    thin = [x for x in range(20, x_max // 2) if 0 < thick[x] < 15]
    xj = (max(thin) + 6) if thin else int(x_max * 0.35)
    notes.append(f"hose_joint x from ferrule thin-zone end ({len(thin)} thin cols)")
    # handle band: the run nearest the hose line at x in (xj+10, xj+50)
    hose_y = np.median([(a + b) / 2 for x in range(max(0, xj - 70), xj - 50) for a, b in runs(obj[:, x])][:20] or [H / 2])
    band = []
    for x in range(xj + 10, xj + 50, 4):
        rr = [(a, b) for a, b in runs(obj[:, x], gap=22) if a < hose_y < b + 30]
        if rr:
            band.append(rr[0])
    if band:
        bt = float(np.median([a for a, _ in band]))
        bb = float(np.median([b for _, b in band]))
        bb = min(bb, bt + 2.0 * (hose_y - bt) + 10)      # don't run into the guard
    else:
        bt, bb = hose_y - 40, hose_y + 40
        notes.append("handle band not found: +-40 px assumed")
    hj = (hints or {}).get("hose_joint")
    if hj:   # per-photo hint: the ferrule/handle joint is metal (not in the dark mask) and the handle merges with the guard
        xj = hj[0]
        half = float((hints or {}).get("handle_half", 40))
        bt, bb = hj[1] - half, hj[1] + half
        notes.append(f"HINT hose_joint {hj} handle_half {half} (auto measure unreliable: metal ferrule + guard merge)")
    f["hose_joint"] = (xj, (bt + bb) / 2)
    f["body_back_top"] = (xj + 6, bt)
    f["body_back_bottom"] = (xj + 6, bb)
    f["handle_bottom"] = (xj + 0.25 * (x_max - xj), bb)
    # head top: highest object point in the front 45 % (skip occluded cols)
    xs_h = [x for x in range(int(xj + 0.45 * (x_max - xj)), x_max - 20) if top[x] >= 0]
    xh = min(xs_h, key=lambda x: top[x])
    f["head_top"] = (xh, float(top[xh]))
    # upper front corner: Douglas-Peucker corner of the upper envelope head_top -> spout exit
    env = [(x, float(top[x])) for x in range(xh, x_max - 1) if top[x] >= 0]
    dp = douglas_peucker(env, 6.0)
    inner = dp[1:-1]
    f["body_top_front"] = max(inner, key=lambda p: p[1] - (top[xh] + (f["spout_exit"][1] - top[xh]) * (p[0] - xh) / max(1, x_max - xh))) if inner else env[len(env) // 2]
    # head lower front: bottom of the lowest run just behind the exit
    x1 = int(x_max - 0.12 * (x_max - xj))
    rr = runs(obj[:, x1], gap=6)
    f["head_front_lower"] = (x1, float(rr[-1][1])) if rr else (x1, f["spout_exit"][1] + 60)
    x2 = int(x_max - 0.24 * (x_max - xj))
    rr = runs(obj[:, x2], gap=6)
    f["head_bottom_front"] = (x2, float(rr[-1][1])) if rr else (x2, f["head_front_lower"][1] + 20)
    # guard: lowest object point behind the head; rear hook top = left-most object col below the handle
    xs_g = [x for x in range(max(0, xj - 60), int(xj + 0.6 * (x_max - xj))) if bot[x] >= 0]
    xg = max(xs_g, key=lambda x: bot[x])
    f["guard_rear_bottom"] = (xg, float(bot[xg]))
    below = [x for x in range(max(0, xj - 80), xj + 40) if obj[int(bb + 40):, x].any()]
    xr = min(below) if below else xj
    f["guard_rear_top"] = (xr, float(int(bb + 40) + np.argmax(obj[int(bb + 40):, xr])))
    xf = int(xj + 0.45 * (x_max - xj))
    f["guard_front_bottom"] = (xf, float(bot[xf]))
    # hose far end: left-most column centre
    rr = runs(obj[:, 0])
    f["hose_end"] = (0, (rr[0][0] + rr[0][1]) / 2) if rr else (0, hose_y)
    # spout path in the photo is metal (not in the dark mask): exit -> filler mouth
    occl = int(skin[:, xj:x_max].any(0).sum())
    notes.append(f"{occl} object columns partly occluded by skin (hand); upper envelope bridged there")
    return {k: (None if v is None else [round(float(v[0]), 1), round(float(v[1]), 1)]) for k, v in f.items()}, notes


REGION = {   # canonical part -> placement rule
    "handle": ("c_inlet", "c_lower", "c_seat", "c_upper", "f_up_inlet", "f_up_lower", "f_seat", "f_upper", "poppet", "spring"),
    "head": ("c_main", "c_venturi", "f_main", "f_venturi", "c_vac_pass", "f_vac_pass", "c_chamber", "f_chamber", "c_bore",
             "c_sense_body", "f_sense_body", "plunger", "ball_l", "ball_r", "pin", "diaphragm", "pivot"),
    "lever": ("lever",),
}


class Affine:
    """Axis-aligned scale + translate (rects stay rects, no shear/fold)."""

    def __init__(self, src_pt, dst_pt, sx, sy):
        self.a, self.b, self.sx, self.sy = src_pt, dst_pt, sx, sy

    def __call__(self, pts):
        p = np.atleast_2d(np.asarray(pts, float))
        return np.c_[(p[:, 0] - self.a[0]) * self.sx + self.b[0], (p[:, 1] - self.a[1]) * self.sy + self.b[1]]

    def jac(self, pt, h=1.0):
        return (np.array([self.sx, 0.0]), np.array([0.0, self.sy]))


def _poly_path(pts, close=True):
    d = "M " + " L ".join(f"{x:.2f} {y:.2f}" for x, y in pts)
    return d + (" Z" if close else "")


# Shape class of a side-on automatic nozzle housing (unit bbox, y down):
# low cylindrical handle at the rear, tall rounded head forward, collar and
# spout exit at handle height.  Used as the silhouette PRIOR for hidden edges
# and by the shape-class gate (a blob or a ridge cannot pass).
ICON = [(0.0, 0.28), (0.38, 0.28), (0.47, 0.05), (0.55, 0.0), (0.72, 0.02), (0.86, 0.30), (0.96, 0.45),
        (1.0, 0.52), (1.0, 0.60), (0.88, 0.88), (0.76, 1.0), (0.62, 0.82), (0.40, 0.63), (0.0, 0.63)]


# shape-class limits (gate): ICON IoU after bbox normalisation and solidity.
# Calibrated: smooth photo-derived housing 0.875/0.755; the v3 hand-ridge
# outline 0.761 (fails); an ellipse/blob 0.649 (fails).
SHAPE_MIN = {"iou_icon_min": 0.80, "solidity_min": 0.70}


def _outline(obj, skin, feats, full=None):
    """Housing silhouette (crop px).  Top edge: the WHOLE-object mask (incl.
    highlights, hand = background) where the edge is visible; where the hand
    hides it, the template prior (handle top parallel to the handle bottom,
    rounded shoulder up to the visible crown) fills in; a curvature-penalised
    fit joins both (no ridge, no hand bumps).  Front + underside: centripetal
    Catmull-Rom through measured points.  Real corners stay sharp (listed)."""
    from scipy import ndimage as nd
    from scipy.interpolate import PchipInterpolator
    from hs_pipeline.trace_2d import catmull_rom, prior_fit
    m = full if full is not None else obj
    xj, ex = int(feats["hose_joint"][0]), int(feats["spout_exit"][0])
    # The head's front-top ends at the concave head/collar junction
    # (body_top_front); right of it the mask top is the collar / spout /
    # filler ring, not the housing: the fit stops there and the collar edge
    # runs straight to the spout exit (declared corner, never smoothed over).
    btf = feats.get("body_top_front")
    xe = int(btf[0]) if btf is not None and xj + 40 < btf[0] < ex else ex
    bt, bb = feats["body_back_top"], feats["body_back_bottom"]
    hbt = feats.get("handle_bottom") or (bt[0] + 80, bb[1])
    hid = nd.binary_dilation(skin, iterations=10)
    xs = np.arange(xj + 6, xe + 1)
    d = np.full(len(xs), np.nan)
    conf = np.zeros(len(xs), bool)
    for i, x in enumerate(xs):
        c = m[:, x]
        if not c.any():
            continue
        y = int(np.argmax(c))
        d[i] = y
        conf[i] = not hid[max(0, y - 25):y + 12, max(0, x - 16):x + 17].any()   # hand beside OR above: edge not observable
    # handle top prior: parallel to the handle bottom, one handle-thickness up
    slope = (hbt[1] - bb[1]) / max(1.0, hbt[0] - bb[0])
    thick = bb[1] - bt[1]
    hy = lambda x: bb[1] + slope * (x - bb[0]) - thick   # noqa: E731
    # first visible crown point (clearly above the handle line)
    crown = [i for i in range(len(xs)) if conf[i] and d[i] < hy(xs[i]) - 0.25 * thick]
    pr = np.array([hy(x) for x in xs], float)
    if crown:
        i0 = crown[0]
        rise = hy(xs[i0]) - d[i0]
        xn = max(xs[0] + 2, xs[i0] - 0.6 * rise)        # rounded shoulder (template: head back rises ~60 deg)
        knots_x = [xs[0], xn, xs[i0]] + [xs[k] for k in range(i0 + 1, len(xs)) if conf[k]][::6]
        knots_y = [hy(xs[0]), hy(xn), d[i0]] + [d[k] for k in range(i0 + 1, len(xs)) if conf[k]][::6]
        kx, ky = np.array(knots_x, float), np.array(knots_y, float)
        keep = np.r_[True, np.diff(kx) > 0]
        pr = PchipInterpolator(kx[keep], ky[keep], extrapolate=True)(xs)
    if xe != ex:   # the junction itself is measured: pin the end of the fit to it
        d[-4:] = float(btf[1])
        conf[-4:] = True
        pr[-4:] = float(btf[1])
    # handle columns left of the shoulder are trusted only if they agree with the cylinder prior
    y = prior_fit(xs.astype(float), d, conf & ~np.isnan(d), pr)
    if xe != ex:
        y[-1] = float(btf[1])
    sx, sy = feats["spout_exit"]
    top_c = [tuple(bt)] + [(float(a), float(b)) for a, b in zip(xs, y)]
    collar = top_c[-1]
    top_c.append((float(sx), float(sy)))
    hb, hf = feats["head_bottom_front"], feats["head_front_lower"]
    front = catmull_rom([(ex, sy + 12), tuple(hf), tuple(hb), (hb[0] - 40, bb[1] + 10), (xj + 6, bb[1])], n_per=40)
    pts = top_c + front
    corners = [tuple(bt), collar, (float(sx), float(sy)), (ex, sy + 12), (xj + 6, bb[1])]
    return pts, int((~conf).sum()), corners


def shape_class(pts, icon=None):
    """Silhouette shape metrics vs the template class (crop or world coords):
    iou_icon   IoU with ICON after normalising both to the unit bbox
    solidity   area / convex-hull area (a ridge of bumps or a dented blob drops)
    roughness  perimeter / perimeter of a Gaussian-smoothed copy (jaggedness)."""
    from PIL import Image, ImageDraw as _D
    from scipy import ndimage as nd
    from scipy.spatial import ConvexHull
    P = np.asarray(pts, float)
    x0, y0 = P.min(0)
    x1, y1 = P.max(0)
    U = (P - [x0, y0]) / [max(1e-6, x1 - x0), max(1e-6, y1 - y0)]
    N = 400

    def rast(Q):
        im = Image.new("L", (N, N), 0)
        _D.Draw(im).polygon([(qx * (N - 1), qy * (N - 1)) for qx, qy in Q], fill=1)
        return np.asarray(im, bool)
    a, b = rast(U), rast(icon or ICON)
    iou = float((a & b).sum() / max(1, (a | b).sum()))
    def area(Q):
        q = np.asarray(Q)
        return 0.5 * abs(np.dot(q[:, 0], np.roll(q[:, 1], 1)) - np.dot(q[:, 1], np.roll(q[:, 0], 1)))
    hull = ConvexHull(U)
    solidity = float(area(U) / max(1e-9, hull.volume))
    per = float(np.hypot(*np.diff(np.vstack([U, U[:1]]), axis=0).T).sum())
    # resample uniformly then smooth (sigma ~2 % of the outline length)
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(np.vstack([U, U[:1]]), axis=0).T))]
    t = np.linspace(0, L[-1], 1000, endpoint=False)
    Uc = np.vstack([U, U[:1]])
    R = np.c_[np.interp(t, L, Uc[:, 0]), np.interp(t, L, Uc[:, 1])]
    Sm = np.c_[nd.gaussian_filter1d(R[:, 0], 20, mode="wrap"), nd.gaussian_filter1d(R[:, 1], 20, mode="wrap")]
    per_s = float(np.hypot(*np.diff(np.vstack([Sm, Sm[:1]]), axis=0).T).sum())
    return {"iou_icon": round(iou, 3), "solidity": round(solidity, 3), "roughness": round(per / max(1e-9, per_s), 3)}


def build(feats, crop, root: Path, hints: dict, obj=None, skin=None, full=None) -> dict:
    from flat2d.scene import parse_path, offset_line, resample
    canon = json.loads(CANON.read_text())
    s = float(hints.get("scale", 1.4))
    jx, jy = feats["hose_joint"]
    t = (OLD["hose_joint"][0] + 100 - s * jx, OLD["hose_joint"][1] - s * jy)
    W = lambda p: (s * p[0] + t[0], s * p[1] + t[1])   # noqa: E731
    w = {k: W(v) for k, v in feats.items() if v is not None}
    ex, fm, hb = w["spout_exit"], w["filler_mouth"], w["head_bottom_front"]
    bt, bb = w["body_back_top"][1], w["body_back_bottom"][1]
    notes = []
    # head internals: uniform scale about the spout collar, sized so the latch
    # (canonical lever pivot, 287 below the channel) sits just under the head
    hf = w["head_front_lower"]
    k_head = min((hb[1] + 45 - ex[1]) / (OLD["lever_pivot"][1] - OLD["spout_exit"][1]),   # latch just under the head
                 (hf[1] - 10 - ex[1]) / (614 - OLD["spout_exit"][1]))                    # diaphragm chamber inside the housing
    head = Affine(OLD["spout_exit"], ex, k_head, k_head)
    # handle internals: valve block into the handle band
    head_x0 = head([[398, 0]])[0][0]
    hs_x = (head_x0 - (w["hose_joint"][0] + 4)) / (402 - 100)
    hs_y = ((bb - 6) - (bt + 6)) / (562 - 380)
    handle = Affine((100, 380), (w["hose_joint"][0] + 4, bt + 6), hs_x, hs_y)
    pv = head([OLD["lever_pivot"]])[0]
    lever_x_rear = w["body_back_bottom"][0] + 35
    lever = Affine(OLD["lever_pivot"], pv, (pv[0] - lever_x_rear) / (635 - 220), k_head)
    maps = {"handle": handle, "head": head, "lever": lever}
    region_of = {pid: r for r, ids in REGION.items() for pid in ids}
    # spout centreline: collar -> filler mouth -> down the neck into the tank
    leg_x = fm[0] + 55
    tip_y = OLD["spout_tip"][1]
    spout_d = f"M {ex[0]:.1f} {ex[1]:.1f} Q {fm[0] + 30:.1f} {ex[1] + 6:.1f} {leg_x - 8:.1f} {fm[1] + 55:.1f} L {leg_x:.1f} {tip_y:.1f}"
    dx_tank = leg_x - 905
    tank_top = max(780, hb[1] + 80)
    dy_top = tank_top - 780

    def tank_pt(p):
        return (p[0] + dx_tank, p[1] + (dy_top if p[1] < 1000 else 0))
    parts = []
    for p in canon["parts"]:
        pid = p["id"]
        if pid in region_of:
            q = warp_part(p, maps[region_of[pid]])
        else:
            q = json.loads(json.dumps(p))
        if pid == "stem":   # handle top, reaches down to the lever
            top_ = handle([[324, 436], [336, 436]])
            bot_ = lever([[330, 710]])[0]
            q["box"] = [round(top_[0][0], 1), round(top_[0][1], 1), round(top_[0][0] + 12 * k_head, 1), round(bot_[1], 1)]
            q["move"] = [dict(m, dy=round(m.get("dy", 0) * hs_y, 2)) for m in p["move"]]
        elif pid in ("poppet",):
            q["move"] = [dict(m, dy=round(m.get("dy", 0) * hs_y, 2)) for m in p["move"]]
        elif pid == "spring":
            q["move_end"] = [dict(m, dy=round(m.get("dy", 0) * hs_y, 2)) for m in p["move_end"]]
            q["w"] = round(p["w"] * hs_x, 1)
        elif pid in ("spout", "c_spout", "f_spout"):
            q["path"] = spout_d
            q["w"] = round(p["w"] * min(1.0, k_head * 1.25), 1)
        elif pid in ("sense_tube", "f_sense_tube"):
            st0 = head([[746, 428]])[0]
            q["path"] = f"M {st0[0]:.1f} {st0[1]:.1f} L " + spout_d[2:].rsplit("L", 1)[0] + f"L {leg_x - 1.5:.1f} {tip_y - 22:.1f}"
            q["offset"] = round(p.get("offset", 13) * min(1.0, k_head * 1.25), 1)
        elif pid == "tip_hole":
            q["c"] = [round(leg_x - 25 * min(1.0, k_head * 1.25), 1), round(tip_y - 20, 1)]
        elif pid in ("tank",):
            pts = parse_path(p["path"])[0][0]
            q["path"] = _poly_path([tank_pt(pp) for pp in pts])
        elif pid == "tank_fuel":
            x0, y0, x1, y1 = p["box"]
            q["box"] = [x0 + dx_tank, y0 + dy_top, x1 + dx_tank, y1]
            q["impact"] = dict(p["impact"], x=round(leg_x + 2, 1))
        elif pid in ("hose", "hose_bore"):
            j, he = w["hose_joint"], w["hose_end"]
            q["path"] = (f"M {j[0] + (6 if pid == 'hose_bore' else 0):.1f} {j[1]:.1f} C {j[0] - 80:.1f} {j[1]:.1f} "
                         f"{he[0] + 60:.1f} {he[1] - 10:.1f} {he[0]:.1f} {he[1]:.1f}")
            q["w"] = round(min(p["w"], (bb - bt) * (0.95 if pid == "hose" else 0.6)), 1)
        elif pid == "guard":
            gr, gb, gf = w["guard_rear_top"], w["guard_rear_bottom"], w["guard_front_bottom"]
            q["path"] = (f"M {gr[0]:.1f} {gr[1]:.1f} Q {gr[0] - 4:.1f} {gb[1] + 4:.1f} {gb[0]:.1f} {gb[1]:.1f} "
                         f"L {gf[0]:.1f} {gf[1] - 4:.1f} Q {hb[0] - 10:.1f} {gf[1] - 10:.1f} {hb[0]:.1f} {hb[1] - 6:.1f}")
        elif pid == "body":
            if obj is not None:
                from hs_pipeline.trace_2d import resample_arc, screen_step_world
                pts, n_occ, corners = _outline(obj, skin, feats, full)
                step = screen_step_world(hints)
                wc = [W(c) for c in corners]
                # resample each corner-to-corner run separately so corners stay exact
                wp = [W(pp) for pp in pts]
                idx = sorted({min(range(len(wp)), key=lambda i: (wp[i][0] - c[0]) ** 2 + (wp[i][1] - c[1]) ** 2) for c in wc})
                runs_ = [wp[a:b + 1] for a, b in zip(idx, idx[1:])] + [wp[idx[-1]:] + wp[:idx[0] + 1]]
                dense = []
                for r_ in runs_:
                    rr = resample_arc(r_, step)
                    dense += rr[:-1]
                q["path"] = _poly_path(dense)
                q["traced"] = True
                q["corners"] = [[round(x, 1), round(y, 1)] for x, y in wc]
                notes.append(f"body outline traced from the photo mask: smoothing spline + Catmull-Rom, "
                             f"{len(dense)} pts at {step:.2f} world step, {n_occ} hand-occluded cols bridged")
        parts.append(q)
    out = dict(canon)
    out["parts"] = parts
    # flows rebuilt from the derived geometry
    def pts_of(d):
        return parse_path(d)[0][0]
    fuel = ([(w["hose_end"][0] - 30, w["hose_end"][1] + 10), (w["hose_joint"][0] - 40, w["hose_joint"][1])] +
            [tuple(x) for x in handle([[118, 517], [290, 520], [352, 502], [352, 450], [396, 427]])] +
            [tuple(x) for x in head([[396, 427], [600, 427], [651, 428], [770, 428]])] +
            [tuple(x) for x in pts_of(spout_d)] + [(leg_x + 3, 1000), (leg_x + 6, 1142)])
    sense_c = resample(np.array(pts_of(next(pp["path"] for pp in parts if pp["id"] == "sense_tube")), float), 6.0)
    sense_o = offset_line(sense_c, next(pp["offset"] for pp in parts if pp["id"] == "sense_tube"))
    th = next(pp["c"] for pp in parts if pp["id"] == "tip_hole")
    up_path = [tuple(th)] + [tuple(x) for x in sense_o[::-1]]
    body_pass = [tuple(x) for x in head([[748, 452], [748, 588], [700, 588], [651, 588]])]
    fl = {f_["id"]: f_ for f_ in canon["flows"]}
    out["flows"] = [dict(fl["fuel"], path=_poly_path(fuel, close=False)),
                    dict(fl["air"], path=_poly_path([(th[0] - 34, th[1] + 4)] + up_path + body_pass +
                                                    [tuple(x) for x in head([[651, 500], [651, 436], [660, 428], [720, 428]])], close=False))]
    for pp in parts:
        if pp["id"] == "v_front":
            pp["path"] = _poly_path(up_path + body_pass, close=False)
            pp["w"] = round(next(c_ for c_ in canon["parts"] if c_["id"] == "v_front").get("w", 7), 1)   # (was the loop's last part)
    out["note"] = canon.get("note", "") + " | housing traced from the opening photo; internals placed by the template (trace_2d)."
    out["derived_from"] = {"template": "fuel_nozzle_autoshutoff", "map": {"s": s, "t": list(t)}, "k_head": round(k_head, 3)}
    # anchors: photo feature (orig px) <-> where the DRAWING put that feature
    g_bottom = w["guard_rear_bottom"]
    body_pts = parse_path(next(pp["path"] for pp in parts if pp["id"] == "body"))[0][0]
    def drawn(name):
        if name in ("filler_mouth",):
            return W(feats[name])
        if name == "hose_end":
            return pts_of(next(pp["path"] for pp in parts if pp["id"] == "hose"))[-1]
        if name == "hose_joint":
            return pts_of(next(pp["path"] for pp in parts if pp["id"] == "hose"))[0]
        if name == "spout_exit":
            return pts_of(spout_d)[0]
        if name.startswith("guard_"):
            g = pts_of(next(pp["path"] for pp in parts if pp["id"] == "guard"))
            return {"guard_rear_top": g[0], "guard_rear_bottom": g_bottom, "guard_front_bottom": g[-1]}[name]
        # housing features: nearest vertex of the traced outline (what the viewer sees)
        tgt = W(feats[name])
        return min(body_pts, key=lambda q_: (q_[0] - tgt[0]) ** 2 + (q_[1] - tgt[1]) ** 2)
    anchors = []
    for name in KEY + REF:
        if feats.get(name) is None:
            continue
        anchors.append([[round(feats[name][0] + crop[0], 1), round(feats[name][1] + crop[1], 1)],
                        [round(float(v), 1) for v in drawn(name)], name, "key" if name in KEY else "ref"])
    return {"parts": out, "map": {"s": s, "t": list(t)}, "holdout": [],
            "opening_real": {"crop": list(crop), "anchors": anchors, "fit": "similarity"}, "notes": notes}
