"""Vector scene: parts as paths/shapes, animated by named scalar vars.

Part file (assets/2d/<topic>/parts.json):
  {"world": [1000, 1778], "vars": {name: default},
   "parts": [{"id", "kind": path|rect|circle|tube|spring, "style": cut|metal|rubber|key|cavity|fluid|vessel|line,
              "z", geometry..., "move": [{"var", "base", "dx", "dy", "rot", "pivot"}],
              "morph": {"var", "path"} (same command layout as "path"),
              "opacity": {"var", "lo", "hi"}, "color": {"var", "from", "to"}, "clip_below_var": var}],
   "flows": [{"id", "path", "color", "rate_var", "speed", "spacing", "hide_below_var"}]}
World units: x right, y down; world[0] = frame width at zoom 1.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np

_TOK = re.compile(r"[MLHVCQZmlhvcqz]|-?\d*\.?\d+(?:e-?\d+)?")


def parse_path(d: str, seg=14) -> list[tuple[list, bool]]:
    """Mini SVG path -> [(points[(x,y)...], closed)] (M L H V C Q Z, abs + rel)."""
    toks = _TOK.findall(d)
    subs, pts, i, cmd = [], [], 0, None
    cur = (0.0, 0.0)
    start = cur

    def num():
        nonlocal i
        v = float(toks[i]); i += 1
        return v

    while i < len(toks):
        t = toks[i]
        if re.fullmatch(r"[A-Za-z]", t):
            cmd = t; i += 1
            if cmd in "Zz":
                if pts:
                    subs.append((pts, True))
                pts, cur = [], start
                continue
        rel = cmd.islower()
        c = cmd.upper()
        ox, oy = cur if rel else (0.0, 0.0)
        if c == "M":
            if pts:
                subs.append((pts, False))
            cur = (ox + num(), oy + num()); start = cur; pts = [cur]
            cmd = "l" if rel else "L"
        elif c == "L":
            cur = (ox + num(), oy + num()); pts.append(cur)
        elif c == "H":
            cur = ((ox if rel else 0) + num(), cur[1]); pts.append(cur)
        elif c == "V":
            cur = (cur[0], (oy if rel else 0) + num()); pts.append(cur)
        elif c == "Q":
            p1 = (ox + num(), oy + num()); p2 = (ox + num(), oy + num())
            p0 = cur
            for k in range(1, seg + 1):
                u = k / seg
                pts.append(((1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * p1[0] + u * u * p2[0],
                            (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * p1[1] + u * u * p2[1]))
            cur = p2
        elif c == "C":
            p1 = (ox + num(), oy + num()); p2 = (ox + num(), oy + num()); p3 = (ox + num(), oy + num())
            p0 = cur
            for k in range(1, seg + 1):
                u = k / seg; a = 1 - u
                pts.append((a ** 3 * p0[0] + 3 * a * a * u * p1[0] + 3 * a * u * u * p2[0] + u ** 3 * p3[0],
                            a ** 3 * p0[1] + 3 * a * a * u * p1[1] + 3 * a * u * u * p2[1] + u ** 3 * p3[1]))
            cur = p3
        else:
            raise ValueError(f"path command {cmd!r} unsupported")
    if pts:
        subs.append((pts, False))
    return subs


def polyline_len(p: np.ndarray) -> np.ndarray:
    d = np.sqrt((np.diff(p, axis=0) ** 2).sum(1))
    return np.concatenate([[0.0], np.cumsum(d)])


def resample(p: np.ndarray, step: float) -> np.ndarray:
    L = polyline_len(p)
    if L[-1] <= 0:
        return p
    s = np.linspace(0, L[-1], max(2, int(L[-1] / step) + 1))
    return np.stack([np.interp(s, L, p[:, 0]), np.interp(s, L, p[:, 1])], 1)


def offset_line(p: np.ndarray, off: float) -> np.ndarray:
    t = np.gradient(p, axis=0)
    n = np.stack([-t[:, 1], t[:, 0]], 1)
    n /= np.maximum(1e-9, np.linalg.norm(n, axis=1, keepdims=True))
    return p + n * off


def tube_polygon(center: np.ndarray, w: float, off: float = 0.0) -> np.ndarray:
    c = resample(center, 4.0)
    if off:
        c = offset_line(c, off)
    a = offset_line(c, w / 2)
    b = offset_line(c, -w / 2)
    return np.concatenate([a, b[::-1]], 0)


def clip_below(poly: np.ndarray, level: float) -> np.ndarray:
    """Keep the part of a closed polygon with y >= level (liquid under a surface)."""
    out = []
    n = len(poly)
    for k in range(n):
        a, b = poly[k], poly[(k + 1) % n]
        ia, ib = a[1] >= level, b[1] >= level
        if ia:
            out.append(a)
        if ia != ib:
            u = (level - a[1]) / (b[1] - a[1])
            out.append(a + (b - a) * u)
    return np.array(out) if len(out) >= 3 else np.zeros((0, 2))


def _rot(p, deg, piv):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    q = p - piv
    return np.stack([c * q[:, 0] - s * q[:, 1], s * q[:, 0] + c * q[:, 1]], 1) + piv


def apply_moves(p: np.ndarray, moves, vars_: dict) -> np.ndarray:
    for m in moves or []:
        k = float(vars_.get(m["var"], 0.0)) - float(m.get("base", 0.0))
        if not k:
            continue
        if m.get("rot"):
            p = _rot(p, m["rot"] * k, np.array(m.get("pivot", [0, 0]), float))
        if m.get("dx") or m.get("dy"):
            p = p + np.array([m.get("dx", 0.0) * k, m.get("dy", 0.0) * k])
    return p


def _hex(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def mix_rgb(a, b, w):
    return tuple(int(round(x + (y - x) * w)) for x, y in zip(a, b))


class Scene:
    def __init__(self, path: Path):
        self.path = Path(path)
        d = json.loads(self.path.read_text())
        self.raw = d
        self.world = tuple(d.get("world", (1000, 1778)))
        self.defaults = dict(d.get("vars") or {})
        self.parts = sorted(d["parts"], key=lambda p: p.get("z", 0))
        self.by_id = {p["id"]: p for p in d["parts"]}
        self.flows = d.get("flows") or []
        self._geo = {}
        for p in d["parts"]:
            self._geo[p["id"]] = self._base_geom(p)
            if p.get("morph"):
                self._geo[p["id"] + "#morph"] = self._base_geom({**p, "path": p["morph"]["path"]})
        self._center = {}
        for p in d["parts"]:
            if p.get("progress_var"):
                c = np.array(parse_path(p["path"])[0][0], float)
                if p.get("offset"):
                    c = offset_line(resample(c, 4.0), p["offset"])
                c = resample(c, 2.0)
                self._center[p["id"]] = (c, polyline_len(c))
        self._flow_geo = {}
        for f in self.flows:
            pl = np.array(parse_path(f["path"])[0][0], float)
            pl = resample(pl, 2.0)
            self._flow_geo[f["id"]] = (pl, polyline_len(pl))

    # -- geometry ---------------------------------------------------------
    def _base_geom(self, p) -> list[tuple[np.ndarray, bool]]:
        k = p.get("kind", "path")
        if k == "path":
            return [(np.array(pts, float), closed) for pts, closed in parse_path(p["path"])]
        if k == "rect":
            x0, y0, x1, y1 = p["box"]
            r = float(p.get("r", 0))
            if r <= 0:
                return [(np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], float), True)]
            pts = []
            for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
                for j in range(7):
                    a = math.radians(a0 + 15 * j)
                    pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
            return [(np.array(pts, float), True)]
        if k == "circle":
            cx, cy = p["c"]
            r = p["r"]
            a = np.linspace(0, 2 * math.pi, 48, endpoint=False)
            return [(np.stack([cx + r * np.cos(a), cy + r * np.sin(a)], 1), True)]
        if k == "tube":
            c = np.array(parse_path(p["path"])[0][0], float)
            return [(tube_polygon(c, p["w"], p.get("offset", 0.0)), True)]
        if k == "spring":
            return []  # built per state
        raise ValueError(f"part kind {k!r}")

    def _spring(self, p, vars_):
        p0 = np.array(p["p0"], float)
        p1 = apply_moves(np.array([p["p1"]], float), p.get("move_end"), vars_)[0]
        n, w = int(p.get("coils", 6)), float(p.get("w", 30))
        ax = p1 - p0
        L = np.linalg.norm(ax) or 1.0
        u = ax / L
        nrm = np.array([-u[1], u[0]])
        pts = [p0]
        for j in range(2 * n):
            s = (j + 0.5) / (2 * n)
            pts.append(p0 + ax * s + nrm * (w / 2) * (1 if j % 2 == 0 else -1))
        pts.append(p1)
        return [(np.array(pts), False)]

    def state(self, vars_: dict) -> dict:
        v = {**self.defaults, **(vars_ or {})}
        return v

    def items(self, vars_: dict, hide=(), visible_only: bool = True) -> list[dict]:
        """World-space draw items for one state."""
        v = self.state(vars_)
        out = []
        for p in self.parts:
            if p["id"] in hide:
                continue
            op = 1.0
            o = p.get("opacity")
            if o:
                w = float(v.get(o["var"], 0.0))
                op = o.get("lo", 0.0) + (o.get("hi", 1.0) - o.get("lo", 0.0)) * w
            vis = p.get("vis")
            if vis:
                # per-beat visibility multiplier, independent of the part's own
                # opacity animation (a readout can fade AND belong to a group)
                w = float(v.get(vis["var"], 1.0))
                op *= vis.get("lo", 0.0) + (vis.get("hi", 1.0) - vis.get("lo", 0.0)) * w
            if visible_only and op <= 0.003:
                continue
            head = None
            if p.get("kind") == "spring":
                geo = self._spring(p, v)
            elif p.get("progress_var"):
                # a front travelling along a tube (e.g. vacuum racing up a passage)
                u = max(0.0, min(1.0, float(v.get(p["progress_var"], 0.0))))
                if u <= 0.002:
                    continue
                c, L = self._center[p["id"]]
                cut = u * L[-1]
                k = int(np.searchsorted(L, cut))
                pts = c[:max(1, k)]
                end = np.array([np.interp(cut, L, c[:, 0]), np.interp(cut, L, c[:, 1])])
                pts = np.concatenate([pts, end[None]], 0)
                if len(pts) < 2:
                    continue
                geo = [(tube_polygon(pts, p["w"], 0.0), True)]
                head = end if p.get("head") and u < 0.999 else None
            else:
                geo = self._geo[p["id"]]
                if p.get("morph"):
                    w = float(v.get(p["morph"]["var"], 0.0))
                    gb = self._geo[p["id"] + "#morph"]
                    geo = [(a + (b - a) * w, c) for (a, c), (b, _) in zip(geo, gb)]
                geo = [(apply_moves(g, p.get("move"), v), c) for g, c in geo]
            if p.get("clip_below_var"):
                lvl = float(v.get(p["clip_below_var"], 0.0))
                geo = [(clip_below(g, lvl), True) for g, c in geo]
                geo = [(g, c) for g, c in geo if len(g)]
            col = None
            if p.get("color"):
                cm = p["color"]
                col = (cm["from"], cm["to"], float(v.get(cm["var"], 0.0)))
            out.append({"id": p["id"], "style": p.get("style", "metal"), "geo": geo, "opacity": op,
                        "z": p.get("z", 0), "fluid": p.get("fluid"), "color": col, "stroke": p.get("stroke"),
                        "surface": p.get("surface"), "level": v.get(p.get("clip_below_var")) if p.get("clip_below_var") else None,
                        "glow": p.get("glow", p.get("style") == "key"), "glow_gain": float(p.get("glow_gain", 1.0)), "head": head,
                        "impact": p.get("impact"), "impact_on": float(v.get((p.get("impact") or {}).get("var", "_"), 0.0))})
        return out

    def bbox(self, names, vars_, visible_only: bool = True) -> list | None:
        pts = []
        for it in self.items(vars_, visible_only=visible_only):
            if names is None or it["id"] in names:
                for g, _ in it["geo"]:
                    pts.append(g)
        if not pts:
            return None
        a = np.concatenate(pts, 0)
        return [float(a[:, 0].min()), float(a[:, 1].min()), float(a[:, 0].max()), float(a[:, 1].max())]

    def contains_point(self, part_id, vars_, pt) -> bool:
        from matplotlib.path import Path as MP  # optional; only used by gates
        for it in self.items(vars_):
            if it["id"] == part_id:
                return any(c and MP(g).contains_point(pt) for g, c in it["geo"])
        return False

    # -- flows ------------------------------------------------------------
    def flow_points(self, flow: dict, dist: float, vars_: dict) -> list[tuple[np.ndarray, np.ndarray, float]]:
        """Particles on a flow path: [(pos, tangent, alpha)]. dist = integrated travel."""
        pl, L = self._flow_geo[flow["id"]]
        sp = float(flow.get("spacing", 24))
        rate = float(self.state(vars_).get(flow.get("rate_var", "_"), 1.0)) if flow.get("rate_var") else 1.0
        vis = float(self.state(vars_).get(flow["vis_var"], 1.0)) if flow.get("vis_var") else min(1.0, rate * 2.5)
        if vis <= 0.01:
            return []
        hide = flow.get("hide_below_var")
        lvl = float(self.state(vars_).get(hide, 1e9)) if hide else 1e9
        out = []
        n = int(L[-1] / sp) + 1
        for k in range(n):
            s = (dist + k * sp) % L[-1] if L[-1] > 0 else 0
            x = np.interp(s, L, pl[:, 0]); y = np.interp(s, L, pl[:, 1])
            if y > lvl:
                continue
            j = min(len(pl) - 2, int(np.searchsorted(L, s)))
            t = pl[j + 1] - pl[j]
            t = t / (np.linalg.norm(t) or 1.0)
            # fade in/out at the path ends so particles never pop
            edge = min(s, L[-1] - s) / max(1.0, sp)
            out.append((np.array([x, y]), t, vis * min(1.0, edge)))
        return out
