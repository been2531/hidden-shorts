#!/usr/bin/env python3
"""Build `nfmt/assets/country_shapes.json` — the one-line country outlines the
`country_silhouette` device draws.

    python3 tools/build_country_shapes.py /path/to/ne_10m_countries.geojson \
        nfmt/assets/country_shapes.json

Source: Natural Earth 1:10m Admin-0 countries (public domain, naturalearthdata.com). Each country
is stored as its largest polygons only (an archipelago keeps up to 8), simplified with RDP to the
pixel accuracy the frame needs (the silhouette is drawn at ~60-90 px per degree, so 0.03-0.08 deg
is under two pixels), in hundredths of a degree as integers so the asset stays small.

    {"DE": {"name": "Germany", "pin": [1340, 5252],
            "rings": [[[lon*100, lat*100], ...], ...],
            "box": [x0, y0, x1, y1]}}          # box in hundredths, for the fit

The pin is the capital where we know it (CAPITALS), otherwise Natural Earth's label point, which
is guaranteed to sit inside the country. A beat may override it with `pin: [lon, lat]`.
"""
import argparse
import json
import math


def _area(ring):
    a = 0.0
    for i in range(len(ring)):
        x0, y0 = ring[i]
        x1, y1 = ring[(i + 1) % len(ring)]
        a += x0 * y1 - x1 * y0
    return abs(a) / 2.0


def _rdp(pts, eps):
    if len(pts) < 3:
        return pts
    (x0, y0), (x1, y1) = pts[0], pts[-1]
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1e-9
    worst, idx = eps, None
    for i in range(1, len(pts) - 1):
        px, py = pts[i]
        d = abs(dy * (px - x0) - dx * (py - y0)) / L
        if d > worst:
            worst, idx = d, i
    if idx is None:
        return [pts[0], pts[-1]]
    return _rdp(pts[:idx + 1], eps)[:-1] + _rdp(pts[idx:], eps)


def simplify_ring(pts, eps):
    """A closed ring split at its min-x / max-x vertices, so RDP keeps both halves."""
    if pts[0] == pts[-1]:
        pts = pts[:-1]
    i0 = min(range(len(pts)), key=lambda i: pts[i][0])
    i1 = max(range(len(pts)), key=lambda i: pts[i][0])
    a = pts[i0:i1 + 1] if i0 < i1 else pts[i0:] + pts[:i1 + 1]
    b = pts[i1:i0 + 1] if i1 < i0 else pts[i1:] + pts[:i0 + 1]
    return _rdp(a, eps)[:-1] + _rdp(b, eps)[:-1]


CAPITALS = {
    "DE": (13.40, 52.52), "AT": (16.37, 48.21), "DK": (12.57, 55.68), "SE": (18.07, 59.33),
    "NL": (4.90, 52.37), "FR": (2.35, 48.86), "IT": (12.50, 41.90), "ES": (-3.70, 40.42),
    "GB": (-0.13, 51.51), "IE": (-6.26, 53.35), "PT": (-9.14, 38.72), "BE": (4.35, 50.85),
    "CH": (7.45, 46.95), "PL": (21.01, 52.23), "CZ": (14.42, 50.09), "HU": (19.04, 47.50),
    "RO": (26.10, 44.43), "BG": (23.32, 42.70), "GR": (23.73, 37.98), "NO": (10.75, 59.91),
    "FI": (24.94, 60.17), "IS": (-21.94, 64.15), "RU": (37.62, 55.75), "UA": (30.52, 50.45),
    "TR": (32.85, 39.93), "US": (-77.04, 38.90), "CA": (-75.70, 45.42), "MX": (-99.13, 19.43),
    "BR": (-47.93, -15.79), "AR": (-58.38, -34.60), "CL": (-70.65, -33.45), "CO": (-74.07, 4.71),
    "PE": (-77.04, -12.05), "VE": (-66.90, 10.49), "BO": (-68.15, -16.50), "EC": (-78.47, -0.18),
    "CN": (116.40, 39.90), "JP": (139.69, 35.69), "KR": (126.98, 37.57), "KP": (125.75, 39.03),
    "IN": (77.21, 28.61), "PK": (73.05, 33.68), "BD": (90.41, 23.81), "ID": (106.85, -6.21),
    "PH": (120.98, 14.60), "VN": (105.83, 21.03), "TH": (100.50, 13.75), "MY": (101.69, 3.14),
    "SG": (103.82, 1.35), "AU": (149.13, -35.28), "NZ": (174.78, -41.29), "ZA": (28.03, -26.20),
    "NG": (7.49, 9.06), "EG": (31.24, 30.04), "KE": (36.82, -1.29), "ET": (38.75, 9.03),
    "MA": (-6.85, 34.02), "DZ": (3.06, 36.75), "SA": (46.72, 24.63), "AE": (54.37, 24.45),
    "IR": (51.39, 35.69), "IQ": (44.37, 33.31), "IL": (35.21, 31.77), "KZ": (71.43, 51.13),
    "MN": (106.92, 47.89), "NP": (85.32, 27.71), "LK": (79.86, 6.93), "CU": (-82.38, 23.11),
    "GT": (-90.51, 14.63), "HN": (-87.21, 14.07), "DO": (-69.93, 18.47), "HT": (-72.34, 18.54),
    "SI": (14.51, 46.06), "HR": (15.98, 45.81), "RS": (20.46, 44.79), "SK": (17.11, 48.15),
    "LT": (25.28, 54.69), "LV": (24.10, 56.95), "EE": (24.75, 59.44), "BY": (27.57, 53.90),
    "TW": (121.56, 25.03), "MM": (96.16, 16.87), "KH": (104.92, 11.56), "LA": (102.60, 17.97),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("geojson")
    ap.add_argument("out")
    ap.add_argument("--max-rings", type=int, default=8)
    a = ap.parse_args()

    g = json.load(open(a.geojson))
    out = {}
    for f in g["features"]:
        p = f["properties"]
        code = p.get("ISO_A2")
        if not code or code in ("-99", "-1"):
            code = p.get("ISO_A2_EH")
        if not code or code in ("-99", "-1") or len(str(code)) != 2:
            continue
        geom = f["geometry"]
        if not geom:
            continue
        polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
        rings = []
        for poly in polys:
            if poly and len(poly[0]) >= 8:
                rings.append([(float(x), float(y)) for x, y in poly[0]])
        if not rings:
            continue
        rings.sort(key=_area, reverse=True)
        total = sum(_area(r) for r in rings)
        keep = [r for r in rings[:a.max_rings] if _area(r) >= max(0.01, 0.004 * total)]
        if not keep:
            continue
        span = max(max(x for x, _ in r) - min(x for x, _ in r) for r in keep), \
               max(max(y for _, y in r) - min(y for _, y in r) for r in keep)
        eps = min(0.10, max(0.02, 0.006 * max(span)))     # deg; ~2 px at the drawn scale
        out_rings = []
        for r in keep:
            s = simplify_ring(r, eps)
            if len(s) >= 4:
                out_rings.append([[int(round(x * 100)), int(round(y * 100))] for x, y in s])
        if not out_rings:
            continue
        xs = [pt[0] for r in out_rings for pt in r]
        ys = [pt[1] for r in out_rings for pt in r]
        pin = CAPITALS.get(str(code))
        if pin is None:
            lx, ly = p.get("LABEL_X"), p.get("LABEL_Y")
            pin = (lx, ly) if lx is not None and ly is not None else ((min(xs) + max(xs)) / 200.0,
                                                                      (min(ys) + max(ys)) / 200.0)
        entry = {"name": p.get("NAME") or p.get("ADMIN") or code,
                 "pin": [int(round(pin[0] * 100)), int(round(pin[1] * 100))],
                 "rings": out_rings, "box": [min(xs), min(ys), max(xs), max(ys)]}
        prev = out.get(str(code))
        if prev is None or _entry_area(entry) > _entry_area(prev):
            out[str(code)] = entry

    json.dump(out, open(a.out, "w"), separators=(",", ":"), sort_keys=True)
    pts = sum(len(r) for c in out.values() for r in c["rings"])
    print(f"{len(out)} countries, {pts} points, {len(json.dumps(out)) / 1e3:.0f} KB -> {a.out}")


def _entry_area(e):
    return sum(_area([tuple(p) for p in r]) for r in e["rings"])


if __name__ == "__main__":
    main()
