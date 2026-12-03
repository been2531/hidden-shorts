#!/usr/bin/env python3
"""lf_sat - the real satellite ground, and the roads that sit on it.

The pilot's data frames stood on a flat `#080F17` field, which is what made them
read as a diagram rather than as a place.  PolyMatter's frames never do that:
their chart, their ranking and their city map all sit on real imagery - a city
seen from above, a globe seen from space - and every graphic is drawn over it.

This module is that ground, at two scales:

  SatPlate   Esri `World_Imagery` tiles (the same public service the playground
             and most newsrooms use), mosaicked, cropped, turned to a chosen
             angle, and toned like the rest of the film: desaturated, crushed a
             little, warmed a hair, lifted in the water, with a wide soft
             vignette so type can sit on it.
  roads()    OSM road geometry through the Overpass API, cached, drawn as the
             reference draws it - a broad soft shadow, a faint gold bleed, and a
             thin bright core - so a road network reads as a lit system rather
             than as a map.

Both are cached on disk (`cache/sat`, `cache/roads`), so a still costs a crop.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import os
import urllib.parse
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import lf_tokens as LT

HERE = Path(__file__).resolve().parent
_CACHE_ROOT = Path(os.environ.get("LONGFORM_CACHE") or (HERE / "cache"))
CACHE = _CACHE_ROOT / "sat"
RCACHE = _CACHE_ROOT / "roads"
TILE = ("https://services.arcgisonline.com/ArcGIS/rest/services/"
        "World_Imagery/MapServer/tile/{z}/{y}/{x}")
UA = "HiddenSystemsX-longform/2.0 (render)"

W, H = LT.W, LT.H
PW, PH = W * LT.PLATE_SS, H * LT.PLATE_SS


# ------------------------------------------------------------------ tiles ---
def _merc(lat):
    a = np.clip(np.asarray(lat, dtype=float), -85.0, 85.0)
    s = np.sin(np.radians(a))
    return 0.5 - np.log((1 + s) / (1 - s)) / (4 * np.pi)


def _tile(z: int, x: int, y: int) -> Image.Image:
    """One tile, cached; the download goes through engine.net (retry + timeout)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / f"z{z}_{x}_{y}.jpg"

    def _usable(blob: bytes) -> bool:
        # Esri serves a real 1x1/blank tile (a few hundred bytes) over the sea and
        # outside coverage: small is not an error.  Not-a-JPEG is.
        return len(blob) > 300 and blob[:2] == b"\xff\xd8"

    if not p.is_file() or not _usable(p.read_bytes()):
        from engine import net
        url = TILE.format(z=z, x=x, y=y)
        blob = net.get_bytes(url, timeout=60)
        if not _usable(blob):
            raise RuntimeError(f"tile {z}/{x}/{y} is not an image ({len(blob)} bytes from {url})")
        p.write_bytes(blob)
    return Image.open(io.BytesIO(p.read_bytes())).convert("RGB")


def project(lon, lat, z, tx0=0, ty0=0):
    n = 2 ** z
    x = (np.asarray(lon, float) + 180) / 360 * n * 256 - tx0 * 256
    y = _merc(lat) * n * 256 - ty0 * 256
    return x, y


def _mosaic_box(z, gx0, gy0, w, h):
    """Tiles covering a global-pixel box; returns image + its global origin."""
    tx0 = int(math.floor(gx0 / 256))
    ty0 = int(math.floor(gy0 / 256))
    tx1 = int(math.floor((gx0 + w) / 256))
    ty1 = int(math.floor((gy0 + h) / 256))
    mw, mh = (tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256
    img = Image.new("RGB", (mw, mh))
    for tx in range(tx0, tx1 + 1):
        for ty in range(ty0, ty1 + 1):
            img.paste(_tile(z, tx, ty), ((tx - tx0) * 256, (ty - ty0) * 256))
    return img, (tx0 * 256, ty0 * 256)


# ------------------------------------------------------------------- tone ---
def tone(img: Image.Image, *, sat=0.42, gamma=1.15, gain=0.95, floor=0.035,
         tint=(0.95, 1.0, 1.06), vignette=0.72, edge=0.34, warm=0.0,
         sharpen=0.35, water=(0.035, 0.085, 0.13), water_k=0.55,
         clahe=0.0) -> Image.Image:
    """Desaturate, grade, lift the water, vignette: imagery that can carry type."""
    a = np.asarray(img.convert("RGB"), np.float32) / 255.0
    lum = a @ np.array([0.299, 0.587, 0.114], np.float32)
    a = a * sat + lum[:, :, None] * (1 - sat)
    if warm:
        a = a * (1 - warm) + np.stack([lum * 1.10, lum * 0.96, lum * 0.80], axis=2) * warm
    a = np.clip(a, 0, 1) ** gamma * gain
    a = a + floor * (1.0 - a) ** 3                      # lift only the darkest
    a = a * np.array(tint, np.float32)
    if water_k:
        lum = a @ np.array([0.299, 0.587, 0.114], np.float32)
        wgt = np.clip((0.11 - lum) / 0.11, 0, 1)[:, :, None] ** 1.2 * water_k
        a = a * (1 - wgt) + np.array(water, np.float32) * wgt
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rad = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2) / math.sqrt(2)
    vig = np.clip(1.0 - vignette * np.clip(rad - edge, 0, None) ** 1.5, 0.10, 1.0)
    a = a * vig[:, :, None]
    out = Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8))
    if clahe:
        lab = cv2.cvtColor(np.asarray(out), cv2.COLOR_RGB2LAB)
        lab[:, :, 0] = cv2.createCLAHE(clipLimit=clahe, tileGridSize=(8, 8)).apply(lab[:, :, 0])
        out = Image.fromarray(cv2.cvtColor(lab, cv2.COLOR_LAB2RGB))
    if sharpen:
        out = out.filter(ImageFilter.UnsharpMask(radius=2.0, percent=int(sharpen * 100),
                                                 threshold=2))
    return out


# ------------------------------------------------------------------ roads ---
def roads(bbox, classes=("motorway", "trunk", "primary", "secondary"), timeout=180):
    """OSM ways for a bbox (lat0, lon0, lat1, lon1), as lon/lat polylines."""
    RCACHE.mkdir(parents=True, exist_ok=True)
    lat0, lon0, lat1, lon1 = bbox
    key = hashlib.sha1(json.dumps([bbox, list(classes)]).encode()).hexdigest()[:12]
    p = RCACHE / f"{key}.json"
    if p.is_file():
        return json.loads(p.read_text())
    q = (f"[out:json][timeout:{timeout}];"
         f'way["highway"~"^({"|".join(classes)})$"]({lat0},{lon0},{lat1},{lon1});out geom;')
    data = urllib.parse.urlencode({"data": q}).encode()
    last = None
    from engine import net
    for base in ("https://overpass.kumi.systems/api/interpreter",
                 "https://overpass-api.de/api/interpreter"):
        try:
            j = json.loads(net.post(base, data, timeout=timeout + 40,
                                    headers={"Accept": "*/*"})[1])
            out = []
            for el in j.get("elements", []):
                geom = el.get("geometry") or []
                if len(geom) >= 2:
                    out.append(dict(c=el.get("tags", {}).get("highway", ""),
                                    pts=[(g["lon"], g["lat"]) for g in geom]))
            p.write_text(json.dumps(out))
            return out
        except Exception as e:
            last = e
    raise RuntimeError(f"overpass failed: {last}")


def _stamp(mask: Image.Image, color, alpha: float) -> Image.Image:
    lay = Image.new("RGB", mask.size, tuple(color))
    m = mask if alpha >= 1 else mask.point(lambda v: int(v * alpha))
    out = Image.new("RGB", mask.size, (0, 0, 0))
    out.paste(lay, (0, 0), m)
    return out


def draw_roads(overlay: Image.Image, ways, to_xy, *, color=(250, 194, 44), core=5.6,
               glow=18.0, alpha=0.95, shadow=0.55,
               rank=("secondary", "primary", "trunk", "motorway")):
    """Paint the network: wide dark shadow, gold bleed, thin bright core."""
    lw = {"secondary": 0.5, "primary": 0.78, "trunk": 0.9, "motorway": 1.0}
    sh_l = Image.new("L", overlay.size, 0)
    gl_l = Image.new("L", overlay.size, 0)
    co_l = Image.new("L", overlay.size, 0)
    ds, dg, dc = ImageDraw.Draw(sh_l), ImageDraw.Draw(gl_l), ImageDraw.Draw(co_l)
    for cls in rank:
        for w in ways:
            if w["c"] != cls:
                continue
            pts = [to_xy(lon, lat) for lon, lat in w["pts"]]
            k = lw.get(cls, 0.55)
            ds.line(pts, fill=210, width=max(2, int(core * k * 3.0)), joint="curve")
            dg.line(pts, fill=200, width=max(2, int(core * k + glow * k * 1.4)), joint="curve")
            dc.line(pts, fill=255, width=max(1, int(round(core * k))), joint="curve")
    sh = sh_l.filter(ImageFilter.GaussianBlur(core * 1.1))
    gl = gl_l.filter(ImageFilter.GaussianBlur(glow * 0.6))
    return _stamp(sh, (0, 0, 0), shadow), _stamp(gl, color, 0.34), _stamp(co_l, color, alpha)


# ------------------------------------------------------------------ plates ---
class SatPlate:
    """A satellite window, turned, toned, with a lon/lat projection onto the page."""

    def __init__(self, name, center, z, *, angle=0.0, sx=0.0, sy=0.0,
                 tone_kw=None, size=(PW, PH), margin=1.45):
        self.name, self.center, self.z = name, center, z      # center = (lon, lat)
        self.angle, self.sx, self.sy = angle, sx, sy
        self.tone_kw = dict(tone_kw or {})
        self.size = size
        self.margin = margin
        self.meta_p = CACHE / f"{name}.json"
        self.img_p = CACHE / f"{name}.png"
        self._plate = None
        self.meta = None

    # -- build ---------------------------------------------------------------
    def build(self) -> Image.Image:
        CACHE.mkdir(parents=True, exist_ok=True)
        stamp = dict(z=self.z, center=list(self.center), size=list(self.size), angle=self.angle,
                     sx=self.sx, sy=self.sy, tone=self.tone_kw, v=4)
        if self.img_p.is_file() and self.meta_p.is_file():
            meta = json.loads(self.meta_p.read_text())
            if meta.get("stamp") == json.dumps(stamp, sort_keys=True):
                self.meta = meta
                self._plate = Image.open(self.img_p).convert("RGB")
                return self._plate
        lon, lat = self.center
        tw, th = self.size
        n = 2 ** self.z
        gx = (lon + 180) / 360 * n * 256 + self.sx * 256
        gy = float(_merc(lat)) * n * 256 + self.sy * 256
        sw, sh = int(tw * self.margin), int(th * self.margin)
        img, (ox, oy) = _mosaic_box(self.z, gx - sw / 2, gy - sh / 2, sw, sh)
        src = np.asarray(img)
        cx, cy = gx - ox, gy - oy                          # centre in source px
        M = cv2.getRotationMatrix2D((cx, cy), self.angle, 1.0)
        M[0, 2] += tw / 2 - cx
        M[1, 2] += th / 2 - cy
        rot = cv2.warpAffine(src, M, (tw, th), flags=cv2.INTER_LANCZOS4,
                             borderMode=cv2.BORDER_REFLECT)
        plate = tone(Image.fromarray(rot), **self.tone_kw)
        plate.save(self.img_p)
        # global px -> plate px, the transform the scene projects lon/lat through
        self.meta = dict(stamp=json.dumps(stamp, sort_keys=True), z=self.z,
                         ox=ox, oy=oy, M=[[float(v) for v in row] for row in M])
        self.meta_p.write_text(json.dumps(self.meta))
        self._plate = plate
        return plate

    @property
    def plate(self):
        if self._plate is None:
            self.build()
        return self._plate

    # -- projection ----------------------------------------------------------
    def _to_plate_px(self, lon, lat):
        if self.meta is None:
            self.build()
        m = self.meta
        n = 2 ** m["z"]
        px = (np.asarray(lon, float) + 180) / 360 * n * 256 - m["ox"]
        py = _merc(lat) * n * 256 - m["oy"]
        M = np.array(m["M"], np.float64)
        return M[0, 0] * px + M[0, 1] * py + M[0, 2], M[1, 0] * px + M[1, 1] * py + M[1, 2]

    def to_page(self, lon, lat):
        """lon/lat -> page coordinates (1920x1080, the camera's space)."""
        x, y = self._to_plate_px(lon, lat)
        return float(x) / LT.PLATE_SS, float(y) / LT.PLATE_SS

    def roads_to_page(self, ways):
        """Same ways, projected once onto the page (for 1x overlays)."""
        return [(w["c"], [self.to_page(lon, lat) for lon, lat in w["pts"]]) for w in ways]
