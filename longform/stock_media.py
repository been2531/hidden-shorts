#!/usr/bin/env python3
"""stock_media - licensed free photography, fetched once and cached.

The pilot's honest limitation list said it had no real footage, while the
benchmark mixes a live-action establishing shot into every chapter.  The way to
close that gap without a rights problem is the public-domain shelf: Wikimedia
Commons (which hosts NASA, Library of Congress and CC0 material), queried
through its own API, filtered by licence, cached on disk.

What a scene gets back is a *plate*: a 3840x2160 crop of the real photograph,
toned like the rest of the film (dark grade, one gold-lit subject), with the
credit line it is legally owed.  `kenburns()` then returns the crop for a time t,
so a still photograph moves like a camera move instead of being a slide.

    python3 stock_media.py "Tripoli Libya skyline"      # search + report
    python3 stock_media.py --fetch all                  # fill the cache
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache" / "stock"
INDEX = CACHE / "index.json"
API = "https://commons.wikimedia.org/w/api.php"
UA = "HiddenSystemsX-longform/2.0 (research render; contact: editor@hiddensystems.example)"

# A licence this film may ship: public domain or a Creative Commons licence that
# allows commercial use.  CC BY-SA is included with its credit; the credit line
# is drawn with the picture, not buried in a description.
OK_LICENCE = re.compile(r"(public domain|pd-|cc0|cc[ -]by(-sa)?[ -]?\d(\.\d)?$|"
                        r"cc[ -]by(-sa)?[ -]?\d(\.\d)? )", re.I)
BAD_LICENCE = re.compile(r"(nc|non-?commercial|nd|no-?deriv)", re.I)

W_PLATE, H_PLATE = 3840, 2160


# ------------------------------------------------------------------- search ---
def _api(params: dict) -> dict:
    url = API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def search(query: str, n: int = 10, min_w: int = 1800) -> list[dict]:
    """Commons search, filtered to licences this film may ship."""
    j = _api(dict(action="query", format="json", generator="search",
                  gsrsearch=f"filetype:bitmap {query}", gsrnamespace=6, gsrlimit=n * 2,
                  prop="imageinfo", iiprop="url|size|extmetadata",
                  iiurlwidth=W_PLATE))
    out = []
    for p in j.get("query", {}).get("pages", {}).values():
        ii = p["imageinfo"][0]
        md = ii.get("extmetadata", {})
        lic = md.get("LicenseShortName", {}).get("value", "")
        if ii["width"] < min_w or not OK_LICENCE.search(lic) or BAD_LICENCE.search(lic):
            continue
        out.append(dict(title=p["title"], page=ii["descriptionurl"],
                        url=ii.get("thumburl") or ii["url"],
                        width=ii["width"], height=ii["height"], licence=lic,
                        artist=_plain(md.get("Artist", {}).get("value", "")),
                        credit=_plain(md.get("Credit", {}).get("value", "")),
                        date=md.get("DateTimeOriginal", {}).get("value", "")))
    out.sort(key=lambda d: -min(d["width"], d["height"] * 16 / 9))
    return out


def _plain(html: str) -> str:
    txt = re.sub(r"<[^>]+>", "", html or "")
    return re.sub(r"\s+", " ", txt).strip()[:160]


# -------------------------------------------------------------------- cache ---
def _index() -> dict:
    return json.loads(INDEX.read_text()) if INDEX.is_file() else {}


def _save_index(ix: dict) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    INDEX.write_text(json.dumps(ix, indent=1, ensure_ascii=False))


def pick(query: str, prefer: str = "", n: int = 10) -> dict:
    """The image this film ships for a query, remembered (so renders are stable).

    `prefer` is a substring of the file title: an editorial choice made once and
    then kept, instead of the search order deciding for the film.
    """
    ix = _index()
    key = query
    if key in ix and (not prefer or prefer.lower() in ix[key]["title"].lower()):
        return ix[key]
    hits = search(query, n=n)
    if not hits:
        raise LookupError(f"no licensable image for {query!r}")
    hit = hits[0]
    if prefer:
        for h in hits:
            if prefer.lower() in h["title"].lower():
                hit = h
                break
    ix[key] = hit
    _save_index(ix)
    return hit


def try_pick(query: str, prefer: str = "") -> dict | None:
    """`pick` that never raises: a scene without a photograph has a fallback."""
    try:
        return pick(query, prefer=prefer)
    except Exception:
        return None


def fetch(hit: dict) -> Path:
    """Download (once) the image behind a search hit."""
    CACHE.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^a-z0-9]+", "-", hit["title"].lower().replace("file:", ""))[:60]
    p = CACHE / (hashlib.sha1(hit["url"].encode()).hexdigest()[:8] + "_" + stem + ".jpg")
    if not p.is_file() or p.stat().st_size < 20000:
        req = urllib.request.Request(hit["url"], headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=180) as r:
            p.write_bytes(r.read())
    return p


def credit(hit: dict) -> str:
    who = hit.get("artist") or "Wikimedia Commons"
    who = who.split(",")[0][:40]
    return f"PHOTO: {who} · WIKIMEDIA COMMONS · {hit['licence'].upper()}"


# --------------------------------------------------------------------- tone ---
def plate(path: Path, *, zoom: float = 1.0, cx: float = 0.5, cy: float = 0.5,
          grade: str = "night", size=(W_PLATE, H_PLATE)) -> Image.Image:
    """A 16:9 plate of the photograph, toned like the rest of the film.

    grade  night  desaturated, cooled, crushed (the establishing cut)
           archive warm, low-contrast, lifted blacks (a 1960s still)
    """
    im = Image.open(path).convert("RGB")
    tw, th = size
    want = tw / th
    w, h = im.size
    if w / h > want:                                  # too wide: crop sides
        cw, ch = int(h * want), h
    else:
        cw, ch = w, int(w / want)
    cw, ch = int(cw / zoom), int(ch / zoom)
    x0 = int(min(max(0, cx * w - cw / 2), w - cw))
    y0 = int(min(max(0, cy * h - ch / 2), h - ch))
    im = im.crop((x0, y0, x0 + cw, y0 + ch)).resize((tw, th), Image.LANCZOS)
    if grade == "archive":
        im = ImageEnhance.Color(im).enhance(0.55)
        a = np.asarray(im, np.float32)
        a = a * 0.92 + np.array((34, 28, 22), np.float32)
        return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    # night: keep the picture's own colour, pull its floor towards the ink,
    # and split-tone it - shadows cool, highlights left alone
    im = ImageEnhance.Color(im).enhance(0.92)
    a = np.asarray(im, np.float32) / 255.0
    a = np.clip((a - 0.07) / 0.93, 0, 1) ** 1.12            # a gentle crush
    lum = a @ np.array([0.299, 0.587, 0.114], np.float32)
    cool = np.array((0.90, 0.97, 1.10), np.float32)
    warm = np.array((1.04, 1.00, 0.94), np.float32)
    w = np.clip((0.55 - lum) / 0.55, 0, 1)[:, :, None] ** 0.8
    a = a * (cool * w + warm * (1 - w))
    a = a * 1.02 + np.array((0.010, 0.020, 0.032), np.float32)
    return Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8))


def kenburns(pic: Image.Image, u: float, *, z0=1.00, z1=1.09, p0=(0.5, 0.5), p1=(0.5, 0.5)):
    """The frame at progress `u` (0..1): a slow push and drift over the plate."""
    z = z0 + (z1 - z0) * u
    cx = p0[0] + (p1[0] - p0[0]) * u
    cy = p0[1] + (p1[1] - p0[1]) * u
    w, h = pic.size
    cw, ch = w / max(1e-6, z), h / max(1e-6, z)      # z > 1 is a push in
    x0 = min(max(0.0, cx * w - cw / 2), w - cw)
    y0 = min(max(0.0, cy * h - ch / 2), h - ch)
    return pic.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize(
        (w // 2, h // 2), Image.LANCZOS)


def atmo(im: Image.Image, *, darkness: float = 0.55, blur: float = 0.0,
         vignette: float = 0.55, warm: float = 0.0) -> Image.Image:
    """Dark tint + vignette, the layer the film puts between a picture and type."""
    a = np.asarray(im.convert("RGB"), np.float32) / 255.0
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rad = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    vig = np.clip(1.0 - vignette * np.clip(rad - 0.42, 0, None) ** 1.25, 0.18, 1.0)
    a = a * (1.0 - darkness * 0.35) * vig[:, :, None]
    if warm:
        a = a * (1 - warm) + a.mean(axis=2, keepdims=True) * np.array((1.06, 0.98, 0.86)) * warm
    out = Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8))
    if blur:
        out = out.filter(ImageFilter.GaussianBlur(blur))
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0] == "--fetch":
        for q in ([] if not args else args[1:]):
            hit = pick(q)
            print(q, "->", hit["title"], hit["width"], hit["licence"], fetch(hit))
    else:
        for q in args:
            print("==", q)
            for h in search(q):
                print(f"  {h['width']:5d}x{h['height']:<5d} {h['licence']:<18} {h['title'][:78]}")
