"""Real land silhouette for the flat globe, from Natural Earth 10m.

`ne_10m_countries.geojson` (Natural Earth, public domain) is rasterised ONCE into a lon/lat land
grid at 0.1° (3600 x 1800). The grid ships as a PNG in `nfmt/assets/` so a clean checkout needs
neither shapely nor the geographic source; if the geojson happens to be beside the checkout it is
rebuilt from source instead. Hand-drawn continents read as "random blobs" — the real silhouette
is what makes the planet read as Earth at a glance.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image

from . import config

ROOT = config.PKG
PNG = ROOT / "assets" / "land_grid_01.png"
GRID = config.CACHE / "land_grid_01.npy"
GEO = Path(config.REPO2) / "assets" / "geo" / "ne_10m_countries.geojson"
RES = 0.1          # degrees per cell -> 3600 x 1800
LON0, LAT0 = -22.0, 16.0    # view centre of the globe


def build(res=RES, force=False):
    """Land mask 0/1, shape (1800, 3600), row 0 = 90 N. Cached as .npy, falls back to the PNG."""
    GRID.parent.mkdir(parents=True, exist_ok=True)
    if GRID.exists() and not force:
        return np.load(GRID)
    if PNG.exists() and not (force and GEO.exists()):
        m = (np.asarray(Image.open(PNG).convert("L")) > 127).astype(np.uint8)
        np.save(GRID, m)
        return m
    from shapely.geometry import shape
    from shapely.ops import unary_union
    from shapely import contains_xy, prepare

    gj = json.loads(GEO.read_text())
    geoms = [shape(f["geometry"]) for f in gj["features"] if f.get("geometry")]
    land = unary_union([g.buffer(0) for g in geoms])
    prepare(land)

    nlon, nlat = int(360 / res), int(180 / res)
    lons = np.linspace(-180 + res / 2, 180 - res / 2, nlon)
    lats = np.linspace(90 - res / 2, -90 + res / 2, nlat)
    LON, LAT = np.meshgrid(lons, lats)
    m = contains_xy(land, LON, LAT).astype(np.uint8)
    np.save(GRID, m)
    return m


_cache = {}


def grid():
    if "g" not in _cache:
        _cache["g"] = build()
    return _cache["g"]


def mf_grid():
    if "mf" not in _cache:
        _cache["mf"] = grid().astype(np.float32)
    return _cache["mf"]


def ortho_mask(r, lon0=LON0, lat0=LAT0, ss=3, zoom=1.25):
    """L mask of land on an orthographic globe of radius r (image y down)."""
    n = int(r * 2 + 4)
    m = grid()
    nlat, nlon = m.shape
    yy, xx = np.mgrid[0:n * ss, 0:n * ss].astype(np.float32)
    cx = cy = n * ss / 2
    x = (xx - cx) / (r * ss * zoom)   # disc units; zoom>1 crops the smeared limb
    y = -(yy - cy) / (r * ss * zoom)
    rho2 = x * x + y * y
    rho = np.sqrt(np.minimum(rho2, 1.0))
    inside = rho2 <= 1.0
    rho2 = np.minimum(rho2, 1.0)
    sinc = rho
    cosc = np.sqrt(np.clip(1 - rho2, 0, 1))
    phi0 = np.radians(lat0)
    lam0 = np.radians(lon0)
    lat = np.arcsin(np.clip(cosc * np.sin(phi0) + y * sinc * np.cos(phi0), -1, 1))
    lon = lam0 + np.arctan2(x * sinc, rho * cosc * np.cos(phi0) - y * sinc * np.sin(phi0))
    lon = (np.degrees(lon) + 540) % 360 - 180
    la = np.degrees(lat)
    fx = np.clip((lon + 180) / (360 / nlon) - 0.5, 0, nlon - 1.001)
    fy = np.clip((90 - la) / (180 / nlat) - 0.5, 0, nlat - 1.001)
    x0, y0 = fx.astype(np.int32), fy.astype(np.int32)
    tx, ty = fx - x0, fy - y0
    mf = mf_grid()
    v = (mf[y0, x0] * (1 - tx) * (1 - ty) + mf[y0, x0 + 1] * tx * (1 - ty)
         + mf[y0 + 1, x0] * (1 - tx) * ty + mf[y0 + 1, x0 + 1] * tx * ty)
    land = (v > 0.5).astype(np.uint8) * 255
    land[~inside] = 0
    im = Image.fromarray(land, "L")
    return im.resize((n, n), Image.LANCZOS)


if __name__ == "__main__":
    g = build(force=True)
    print("grid", g.shape, "land share", round(float(g.mean()), 3))
    ortho_mask(392).save(ROOT / "preview" / "_landmask.png")
