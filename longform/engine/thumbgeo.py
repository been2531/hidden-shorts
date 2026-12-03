#!/usr/bin/env python3
"""thumbgeo - real country shapes for the thumbnail compositions.

The old thumbnail was a frame of the film, so it never needed a shape: the
satellite plate carried the place.  The four composition engines draw their
subject instead, and a hand-traced outline of Ireland would be the same defect
as a hand-placed number - it has to come from a source like every figure does.

This module is that source, and only that:

    land("IRL")                       the country's exterior rings, lon/lat
    land("IRL", main="IRL")           the mainland only (France's Guiana, Norway's
                                      Svalbard, the Netherlands' Caribbean go)
    Frame(lon0, lon1, lat0, lat1)     a lon/lat window mapped onto a pixel box
    fit(rings, box)                   the same shape scaled to fill a box, aspect kept

Natural Earth is public domain (assets.lock.json: `geo_50m`), so a shape is
pinned and verifiable like a photo.  The projection is equirectangular for a
single country (a silhouette is read as an outline, not as a map) and Mercator
for a window of coast (a canal has to keep its bearings relative to the sea).

    python -m engine.thumbgeo IRL GRC            # quick look: sizes and bounds
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent               # longform/
GEO = HERE / "data" / "geo"

_CACHE: dict[str, list[dict]] = {}


def _load(res: str = "50m") -> list[dict]:
    if res in _CACHE:
        return _CACHE[res]
    p = GEO / f"ne_{res}_admin_0_countries.geojson"
    if not p.is_file():
        raise FileNotFoundError(f"no Natural Earth file at {p} (assets.lock.json: geo_{res.split('m')[0]})")
    doc = json.loads(p.read_text())
    out = []
    for f in doc["features"]:
        pr = f["properties"]
        code = (pr.get("ADM0_A3") or pr.get("ISO_A3") or "").strip()
        out.append(dict(code=code, name=(pr.get("ADMIN") or pr.get("NAME") or "").strip(),
                        geom=f["geometry"]))
    _CACHE[res] = out
    return out


def _polys(geom: dict) -> list[list[list[tuple[float, float]]]]:
    """Exterior ring of each polygon part, in lon/lat."""
    if geom["type"] == "Polygon":
        return [[tuple(p[:2]) for p in geom["coordinates"][0]]]
    return [[tuple(p[:2]) for p in poly[0]] for poly in geom["coordinates"]]


def _area(ring) -> float:
    """A part's bounding-box area (lon/lat degrees), the proxy for "which part is home"."""
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]
    return (max(xs) - min(xs)) * (max(ys) - min(ys))


def land(code: str, res: str = "50m", main: bool = True, keep_min: float = 0.30,
         hard_min: float = 0.004) -> list[list[tuple[float, float]]]:
    """The exterior rings of `code` (Natural Earth ADM0_A3), home parts only by default.

    A country dictionary entry is the whole sovereign territory: France's rings
    reach French Guiana, Norway's reach Svalbard, the Netherlands' reach Curaçao.
    A silhouette wants the parts a viewer recognises, so a part is kept when it is
    at least `keep_min` of the biggest part's box (Malaysia's peninsula is 67 % of
    its Borneo half and stays) or when it sits inside a 25 % margin around the
    biggest part's box (Greece's islands, France's Corsica). Norway loses
    Svalbard, the Netherlands loses the Caribbean.

    `hard_min` drops a part below that share of the main part whatever its
    position: at 320x180 a Greek islet under half a percent of the mainland is a
    speck of blue paint, not an island, so the default keeps Crete and Euboea and
    lets the Cyclades go.
    """
    for f in _load(res):
        if f["code"].lower() != code.lower():
            continue
        rings = _polys(f["geom"])
        if not main or len(rings) == 1:
            return rings
        rings = sorted(rings, key=_area, reverse=True)
        big = rings[0]
        bx = (min(p[0] for p in big), max(p[0] for p in big))
        by = (min(p[1] for p in big), max(p[1] for p in big))
        mx, my = (bx[1] - bx[0]) * 0.25, (by[1] - by[0]) * 0.25
        amin = _area(big) * keep_min
        out = [big]
        for r in rings[1:]:
            x0 = min(p[0] for p in r); x1 = max(p[0] for p in r)
            y0 = min(p[1] for p in r); y1 = max(p[1] for p in r)
            near = (x1 >= bx[0] - mx and x0 <= bx[1] + mx and y1 >= by[0] - my and y0 <= by[1] + my)
            if _area(r) < _area(big) * hard_min:      # a hard floor: a 2 px island is noise
                continue
            if _area(r) < amin and not near:
                continue
            out.append(r)
        return out
    raise KeyError(f"no Natural Earth feature for {code!r}")


def bounds(rings) -> tuple[float, float, float, float]:
    xs = [p[0] for r in rings for p in r]
    ys = [p[1] for r in rings for p in r]
    return min(xs), min(ys), max(xs), max(ys)


def _merc(lat: float) -> float:
    lat = max(-85.0, min(85.0, lat))
    return math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


class Frame:
    """A lon/lat window onto a pixel box: `xy` is the only thing the drawings need."""

    def __init__(self, lon0, lon1, lat0, lat1, box, mercator=True):
        self.lon0, self.lon1, self.lat0, self.lat1 = lon0, lon1, lat0, lat1
        self.box = tuple(box)
        self.mercator = mercator

    def xy(self, lon, lat):
        x0, y0, x1, y1 = self.box
        u = (lon - self.lon0) / (self.lon1 - self.lon0)
        if self.mercator:
            m0, m1 = _merc(self.lat0), _merc(self.lat1)
            v = (_merc(lat) - m0) / (m1 - m0)
        else:
            v = (lat - self.lat0) / (self.lat1 - self.lat0)
        return x0 + u * (x1 - x0), y1 - v * (y1 - y0)

    def ring(self, ring):
        return [self.xy(lon, lat) for lon, lat in ring]


def fit(rings, box, pad: float = 0.0, mercator: bool = False):
    """A Frame that scales `rings` to fill `box` (aspect kept), plus the ring points.

    Returns (Frame, [pixel rings], scale). The country is centred; `pad` shrinks
    the usable box by that fraction on every side before fitting.
    """
    x0, y0, x1, y1 = box
    bw, bh = (x1 - x0) * (1 - 2 * pad), (y1 - y0) * (1 - 2 * pad)
    ox, oy = x0 + (x1 - x0) * pad, y0 + (y1 - y0) * pad
    lon0, lat0, lon1, lat1 = bounds(rings)
    if mercator:
        h = _merc(lat1) - _merc(lat0)
        w = lon1 - lon0
    else:
        latm = math.radians((lat0 + lat1) / 2)
        h = (lat1 - lat0)
        w = (lon1 - lon0) * math.cos(latm)          # equirectangular, shape kept
    s = min(bw / w, bh / h) if w > 0 and h > 0 else 1.0
    cw, ch = w * s, h * s
    cx0 = ox + (bw - cw) / 2
    cy0 = oy + (bh - ch) / 2
    if mercator:
        f = Frame(lon0, lon1, lat0, lat1, (cx0, cy0, cx0 + cw, cy0 + ch), True)
    else:
        f = Frame(lon0, lon1, lat0, lat1, (cx0, cy0, cx0 + cw, cy0 + ch), False)
    return f, [f.ring(r) for r in rings], s


def main(argv=None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    for code in argv or ["IRL", "GRC", "NLD", "NGA", "FRA", "DEU", "NOR", "VEN", "PAN", "EGY", "SGP", "MYS"]:
        rings = land(code)
        b = bounds(rings)
        print(f"{code}  parts={len(rings):2d}  lon {b[0]:7.2f}..{b[2]:7.2f}  lat {b[1]:6.2f}..{b[3]:6.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
