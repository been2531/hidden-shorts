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
        out[it["id"]] = (fr, box)
    return out


def _overlap(a, b, padx, pady):
    return a[0] - padx <= b[2] and b[0] - padx <= a[2] and a[1] - pady <= b[3] and b[1] - pady <= a[3]


def orphans(vis: dict, W: int, H: int) -> list:
    """Part ids drawn only as a clipped, unattached fragment."""
    padx, pady = ATTACH_PAD * H / W, ATTACH_PAD
    solid = {k: v[1] for k, v in vis.items() if v[1] is not None and v[0] >= FRAG_MAX}
    out = []
    for pid, (fr, box) in vis.items():
        if box is None or fr >= FRAG_MAX:
            continue
        if any(_overlap(box, b, padx, pady) for k, b in solid.items() if k != pid):
            continue
        out.append(pid)
    return out


def beat_hide(scene, frames: list, W: int, H: int, every: int = 3) -> dict:
    """{beat index: [part ids]} hidden for the whole beat: orphans at any
    sampled frame of that beat.  Frames under the full photo are skipped."""
    res = {}
    for f in frames[::every] + frames[-1:]:
        if f.get("real") is not None and f["real"] <= 1e-4:
            continue
        for pid in orphans(part_visibility(scene, f, W, H), W, H):
            res.setdefault(f["beat"], set()).add(pid)
    return {k: sorted(v) for k, v in res.items()}
