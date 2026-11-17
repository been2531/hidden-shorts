"""Part visibility inside the stage lens, and orphan-fragment culling.

A part whose outline is mostly clipped away by the lens / frame edge leaves a
loose line on screen (hs_102 v3 at 3.4 s: the tank top edge, cut by the lens,
read as a stray white line).  Root rule, used by BOTH the planner and the
gate so they can never disagree on what "visible" means:

  visible fraction = share of the part's outline samples inside lens & frame
  fragment         = 0 < fraction < FRAG_MAX
  attached         = its visible piece overlaps a well-visible other part
  orphan           = fragment and not attached

The planner hides orphans for a whole beat/shot (a cut hides the change, no
pop inside a shot); flat2d.gates fails any orphan that is still drawn.
"""
from __future__ import annotations

import numpy as np

FRAG_MAX = 0.25        # < 25 % of the outline on screen = a fragment
ATTACH_PAD = 0.012     # screen fraction of H
ISLAND_MAX = 0.01      # clipped part groups smaller than 1 % of the frame


def _resample(g: np.ndarray, closed: bool, step: float) -> np.ndarray:
    pts = np.vstack([g, g[:1]]) if closed and len(g) > 2 else g
    if len(pts) < 2:
        return pts
    seg = np.diff(pts, axis=0)
    L = np.hypot(seg[:, 0], seg[:, 1])
    tot = float(L.sum())
    if tot <= 0:
        return pts[:1]
    s = np.concatenate([[0.0], np.cumsum(L)])
    u = np.linspace(0, tot, max(8, int(tot / step)))
    return np.stack([np.interp(u, s, pts[:, 0]), np.interp(u, s, pts[:, 1])], 1)


def part_visibility(scene, frame: dict, W: int, H: int, hide=()) -> dict:
    """{pid: (fraction, visible_box_screen or None)} for every drawn part."""
    ww = scene.world[0]
    cx, cy, z = frame["pose"]
    s = z * W / ww
    lens = frame.get("lens")
    out = {}
    for it in scene.items(frame["vars"], hide=hide):
        if it["opacity"] <= 0.02:
            continue
        pts = [_resample(np.asarray(g, float), c, 2.0) for g, c in it["geo"] if len(g) >= 2]
        if not pts:
            continue
        p = np.concatenate(pts, 0)
        x = ((p[:, 0] - cx) * s + W / 2) / W
        y = ((p[:, 1] - cy) * s + H / 2) / H
        ok = (x >= 0) & (x <= 1) & (y >= 0) & (y <= 1)
        if lens:
            ok &= np.hypot((x - lens[0]) * W / H, y - lens[1]) <= lens[2]
        fr = float(ok.mean())
        box = [float(x[ok].min()), float(y[ok].min()), float(x[ok].max()), float(y[ok].max())] if ok.any() else None
        vp = np.stack([x[ok], y[ok] * H / W], 1)[:: max(1, int(ok.sum()) // 240)] if ok.any() else None
        polys = []
        for g, c in it["geo"]:
            if c and len(g) >= 3:
                g = np.asarray(g, float)
                polys.append(np.stack([((g[:, 0] - cx) * s + W / 2) / W, ((g[:, 1] - cy) * s + H / 2) / W], 1))
        out[it["id"]] = (fr, box, vp, polys)
    return out


def _touch(va, vb, pad) -> bool:
    """Visible outlines within pad (x-units of W), or one inside the other's
    filled shape."""
    from matplotlib.path import Path as MP
    pa, pb = va[2], vb[2]
    if pa is None or pb is None:
        return False
    d = np.hypot(pa[:, None, 0] - pb[None, :, 0], pa[:, None, 1] - pb[None, :, 1])
    if float(d.min()) <= pad:
        return True
    for P, polys in ((pa, vb[3]), (pb, va[3])):
        for poly in polys:
            if MP(poly).contains_points(P[:: max(1, len(P) // 20)]).any():
                return True
    return False


def _overlap(a, b, padx, pady):
    return a[0] - padx <= b[2] and b[0] - padx <= a[2] and a[1] - pady <= b[3] and b[1] - pady <= a[3]


def morph_collapsed(scene, frame) -> set:
    """Parts whose morph is still (nearly) collapsed on this frame.

    A morphing part (a wave arc, a membrane) is a bare line at its base state:
    judging that line as a stray fragment would hide the part for the whole
    beat, so it is exempt until the shape has actually formed."""
    out = set()
    for p in scene.parts:
        m = p.get("morph")
        if not m:
            continue
        if float(frame["vars"].get(m["var"], 0.0)) < 0.5:
            out.add(p["id"])
    return out


def orphans(vis: dict, W: int, H: int, exempt=()) -> list:
    """Part ids drawn only as a clipped, unattached fragment, plus small
    clipped "islands": a group of touching parts, cut by the lens/frame,
    whose union is < ISLAND_MAX of the frame and that is not the main group
    (e.g. latch bits peeking in at the lens edge of a spout close-up)."""
    padx, pady = ATTACH_PAD * H / W, ATTACH_PAD
    solid = {k: v for k, v in vis.items() if v[1] is not None and v[0] >= FRAG_MAX}
    out = []
    for pid, v in vis.items():
        fr, box = v[0], v[1]
        if pid in exempt or box is None or fr >= FRAG_MAX:
            continue
        if any(_overlap(box, w[1], padx, pady) and _touch(v, w, ATTACH_PAD * H / W)
               for k, w in solid.items() if k != pid):
            continue
        out.append(pid)
    live = {k: v for k, v in vis.items() if v[1] is not None and k not in out}
    comps, seen = [], set()
    for k in live:
        if k in seen:
            continue
        stack, comp = [k], []
        seen.add(k)
        while stack:
            a = stack.pop()
            comp.append(a)
            for b in live:
                if b not in seen and _overlap(live[a][1], live[b][1], padx, pady) and \
                        _touch(live[a], live[b], ATTACH_PAD * H / W):
                    seen.add(b)
                    stack.append(b)
        comps.append(comp)
    if len(comps) > 1:
        def ubox(c):
            bs = [live[k][1] for k in c]
            return [min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)]
        area = lambda c: (lambda u: (u[2] - u[0]) * (u[3] - u[1]))(ubox(c))   # noqa: E731
        main = max(comps, key=area)
        for c in comps:
            if c is not main and area(c) < ISLAND_MAX and any(live[k][0] < 0.999 for k in c):
                out.extend(c)
    return out


def beat_hide(scene, frames: list, W: int, H: int, every: int = 3) -> dict:
    """{beat index: [part ids]} hidden for the whole beat: orphans at any
    sampled frame of that beat, iterated to a fixpoint (hiding one part can
    orphan another that was only attached through it).  Frames under the
    full photo are skipped."""
    res = {}
    sample = [f for f in frames[::every] + frames[-1:] if not (f.get("real") is not None and f["real"] <= 1e-4)]
    for _ in range(8):
        grew = False
        for f in sample:
            hid = res.setdefault(f["beat"], set())
            new = set(orphans(part_visibility(scene, f, W, H, hide=tuple(hid)), W, H,
                              exempt=morph_collapsed(scene, f))) - hid
            if new:
                hid |= new
                grew = True
        if not grew:
            break
    return {k: sorted(v) for k, v in res.items() if v}
