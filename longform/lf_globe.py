#!/usr/bin/env python3
"""lf_globe - the Earth from outside, built from real imagery.

Every PolyMatter frame that leaves the street does it the same way: a real view
of the planet, slowly turning, with the day's subject sitting on it.  It is not a
diagram of a globe - it is the Earth, photographed.

Two sources, both cached:

  esri   Esri `World_Imagery` at z=5, mosaicked over the visible disc and warped
         orthographically.  This is the same service the city plates come from, so
         the planet and the street share one photographic language - and at 22
         px per degree it is sharp at 1080p.
  nasa   NASA's Blue Marble (public domain, via Wikimedia Commons) as an
         equirectangular texture.  Softer, but the whole planet is available from
         any angle without fetching tiles.

`render()` projects either one for a centre (lon, lat) and a radius in plate
pixels, adds the spherical shading and a thin lit atmosphere at the limb.
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

import lf_tokens as LT

HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache" / "stock"
TEX = CACHE / "bluemarble_equirect.jpg"
W, H = LT.W, LT.H
PW, PH = W * LT.PLATE_SS, H * LT.PLATE_SS


def _merc(lat):
    a = np.clip(np.asarray(lat, dtype=float), -85.0, 85.0)
    s = np.sin(np.radians(a))
    return 0.5 - np.log((1 + s) / (1 - s)) / (4 * np.pi)


def _nasa(size=(4096, 2048), tex=None) -> np.ndarray:
    path = Path(tex) if tex else TEX
    if not path.is_file():
        raise FileNotFoundError(f"Blue Marble texture missing: {path} "
                                f"(lock it in assets.lock.json as 'bluemarble_equirect')")
    im = Image.open(path).convert("RGB").resize(size, Image.LANCZOS)
    return np.asarray(im, np.float32) / 255.0


_NASA = {}


def _lens(lon0, lat0, r, tw, th, cx, cy, roll):
    """Per-pixel lon/lat and the cosine of the view angle, for an orthographic disc."""
    yy, xx = np.mgrid[0:th, 0:tw].astype(np.float32)
    u = (xx - cx) / r
    v = -(yy - cy) / r
    if roll:
        a = math.radians(roll)
        u, v = u * math.cos(a) - v * math.sin(a), u * math.sin(a) + v * math.cos(a)
    d2 = u * u + v * v
    z = np.sqrt(np.clip(1.0 - d2, 0.0, 1.0))
    p0, l0 = math.radians(lat0), math.radians(lon0)
    sp, cp = math.sin(p0), math.cos(p0)
    lat = np.arcsin(np.clip(z * sp + v * cp, -1, 1))
    lon = l0 + np.arctan2(u, z * cp - v * sp)
    return lon, lat, d2, z


def render(lon0: float, lat0: float, r: float, *, roll=0.0, size=(PW, PH),
           cx=None, cy=None, source="esri", zoom=5, cloud=0.0,
           grade=dict(gain=0.92, gamma=1.05, sat=0.72), shade=0.35,
           rim=True, tex=None) -> Image.Image:
    """Orthographic Earth. r/cx/cy are in plate pixels (2x page)."""
    tw, th = size
    cx = tw / 2 if cx is None else cx
    cy = th / 2 if cy is None else cy
    lon, lat, d2, z = _lens(lon0, lat0, r, tw, th, cx, cy, roll)
    inside = d2 <= 1.0
    if source == "nasa":
        global _NASA
        tkey = str(tex or TEX)
        if tkey not in _NASA:
            _NASA[tkey] = _nasa(tex=tex)
        texarr = _NASA[tkey]
        th_, tw_ = texarr.shape[:2]
        mx = ((lon / (2 * math.pi) + 0.5) % 1.0).astype(np.float32) * (tw_ - 1)
        my = (0.5 - lat / math.pi).astype(np.float32) * (th_ - 1)
        earth = cv2.remap(texarr, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    else:
        import lf_sat

        n = 2 ** zoom
        gx = (lon / (2 * math.pi) + 0.5) * n * 256
        gy = _merc(np.degrees(lat)) * n * 256
        x0, x1 = float(gx.min()), float(gx.max())
        y0, y1 = float(gy.min()), float(gy.max())
        pad = 8
        img, (ox, oy) = lf_sat._mosaic_box(zoom, x0 - pad, y0 - pad,
                                           (x1 - x0) + 2 * pad, (y1 - y0) + 2 * pad)
        src = np.asarray(img, np.float32) / 255.0
        earth = cv2.remap(src, (gx - ox).astype(np.float32), (gy - oy).astype(np.float32),
                          cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    if cloud > 0:
        cg = earth.mean(axis=2, keepdims=True)
        veil = np.clip((cg - 0.55) / 0.45, 0, 1) ** 1.5 * cloud
        earth = earth * (1 - veil) + 0.92 * veil
    earth = np.asarray(Image.fromarray((np.clip(earth, 0, 1) * 255).astype(np.uint8))
                       .filter(ImageFilterSharpen()), np.float32) / 255.0
    lum = earth @ np.array([0.299, 0.587, 0.114], np.float32)
    earth = earth * grade["sat"] + lum[:, :, None] * (1 - grade["sat"])
    earth = np.clip(earth, 0, 1) ** grade["gamma"] * grade["gain"]
    water = np.clip((earth[:, :, 2] - earth[:, :, 0]) * 6.0, 0, 1)[:, :, None]
    # the reference's ocean is a flat desaturated navy (#0d2839), not black:
    # it has to carry white type and still read as water
    sea_col = np.array((0.052, 0.158, 0.228), np.float32)
    sea = sea_col * 0.80 + earth * np.array((0.30, 0.45, 0.60), np.float32) * 0.25
    earth = earth * (1 - water) + sea * water
    earth = earth + (1 - earth) * 0.05 * np.array((0.30, 0.55, 0.90), np.float32)[None, None, :]
    earth = earth * 0.94
    # spherical shading: the disc falls away from the viewer
    earth = earth * (1.0 - shade * (1.0 - np.sqrt(np.clip(1.0 - d2, 0, 1)))[:, :, None])
    space = np.array((0.008, 0.016, 0.032), np.float32)
    out = earth * inside[:, :, None] + space * (~inside)[:, :, None]
    if rim:
        rimg = np.sqrt(d2)
        halo = np.clip(1.0 - np.abs(rimg - 1.004) / 0.022, 0, 1) ** 2.2 * (~inside)
        out = out + (np.array((0.26, 0.46, 0.78), np.float32)[None, None, :]
                     * halo[:, :, None] * 0.22)
    return Image.fromarray(np.clip(out * 255, 0, 255).astype(np.uint8))


def ImageFilterSharpen():
    from PIL import ImageFilter
    return ImageFilter.UnsharpMask(radius=1.6, percent=55, threshold=1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--lon", type=float, default=-20)
    ap.add_argument("--lat", type=float, default=5)
    ap.add_argument("--r", type=float, default=1300)
    ap.add_argument("--source", default="esri")
    ap.add_argument("--out", default="/tmp/globe.png")
    a = ap.parse_args()
    render(a.lon, a.lat, a.r, source=a.source).resize((W, H), Image.LANCZOS).save(a.out)
    print(a.out)
