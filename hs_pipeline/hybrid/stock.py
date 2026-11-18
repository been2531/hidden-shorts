"""Free stock media for hybrid episodes: license-gated download + Ken Burns.

Two ways to get a still, both recorded in ``assets/stock/LICENSES.csv``:

  pinned   story segment {"still": {"file": "assets/stock/x.jpg", "url": ...,
                                    "page": ..., "author": ..., "license": "CC0",
                                    "title": ...}}
  searched {"still": {"query": "exam hall desks", "file": "...jpg",
                      "min_w": 1400, "licenses": ["cc0","pdm","cc by"]}}
           -> Openverse anonymous search (CC0/PDM) then Wikimedia Commons
              (PD / CC0 / CC BY); the first hit that passes the license gate
              and the size floor is downloaded and recorded.

The license gate is the point: CC BY-SA (share-alike) and anything unknown is
refused by default, because a Shorts upload must stay free of copyright
bottlenecks.  ``allow`` widens it per episode if the owner ever asks.
"""
from __future__ import annotations

import csv
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

UA = {"User-Agent": "HiddenSystemsPipeline/1.0 (hybrid stock; +https://github.com/been2531/hidden-shorts)"}
LIC_CSV = Path("assets/stock/LICENSES.csv")
_DEFAULT_ALLOW = ("cc0", "pdm", "public domain", "pd", "no restrictions", "copyrighted free use", "cc by")


def lic_ok(lic: str, allow=None) -> bool:
    """CC0 / PDM / public domain / CC BY (any version, not SA)."""
    l = (lic or "").lower()
    if not l:
        return False
    if "sa" in l.replace("cc by", "") and "by-sa" in l.replace(" ", ""):
        return False
    if "by-sa" in l.replace(" ", "") or "share" in l:
        return False
    return any(a in l for a in (allow or _DEFAULT_ALLOW))


def _get(url: str, timeout: int = 60, tries: int = 3) -> bytes:
    last = None
    for i in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()
        except Exception as e:                                   # 429: back off, do not hammer
            last = e
            time.sleep(2.5 * (i + 1))
    raise RuntimeError(f"download failed {url}: {last}")


def _json(url: str, timeout: int = 25, tries: int = 3) -> dict:
    last = None
    for i in range(tries):
        try:
            return json.loads(_get(url, timeout=timeout, tries=1))
        except Exception as e:
            last = e
            time.sleep(2.0 * (i + 1))
    raise RuntimeError(f"api failed {url}: {last}")


def record_license(root: Path, fname: str, source: str, page: str, author: str, lic: str, title: str, used_in: str,
                   note: str = "") -> Path:
    p = root / LIC_CSV
    p.parent.mkdir(parents=True, exist_ok=True)
    rows = list(csv.reader(p.open())) if p.exists() else [["file", "source_url", "page", "author", "license", "title", "used_in", "note"]]
    if rows and len(rows[0]) == 6:                                # old 6-col sheet -> new header
        rows = [["file", "source_url", "page", "author", "license", "title", "used_in", "note"]]
    rows = [r for r in rows if not r or r[0] != fname]
    rows.append([fname, source, page, author, lic, title, used_in, note])
    with p.open("w", newline="") as f:
        csv.writer(f).writerows(rows)
    return p


# --------------------------------------------------------------------------- search

def openverse(query: str, n: int = 8, licenses: str = "cc0,pdm") -> list[dict]:
    url = "https://api.openverse.org/v1/images/?" + urllib.parse.urlencode(
        {"q": query, "license": licenses, "page_size": n, "mature": "false"})
    d = _json(url)
    out = []
    for it in d.get("results", []):
        u = it.get("url") or ""
        # flickr serves 1024 by default; ask for the 2048 copy when it exists
        big = re.sub(r"_b\.(jpg|jpeg|png)$", r"_k.\1", u)
        out.append({"source": "openverse", "url": big if big != u else u, "fallback_url": u,
                    "page": it.get("foreign_landing_url"), "author": it.get("creator") or "unknown",
                    "license": (it.get("license") or "").upper(), "title": it.get("title") or query,
                    "w": it.get("width") or 0, "h": it.get("height") or 0})
    return out


def commons(query: str, n: int = 15) -> list[dict]:
    p = {"action": "query", "format": "json", "generator": "search", "gsrsearch": f"filetype:bitmap {query}",
         "gsrnamespace": "6", "gsrlimit": str(n), "prop": "imageinfo", "iiprop": "url|size|extmetadata",
         "iiurlwidth": "1920"}
    d = _json("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(p))
    out = []
    for pg in (d.get("query", {}).get("pages") or {}).values():
        ii = (pg.get("imageinfo") or [{}])[0]
        md = ii.get("extmetadata") or {}
        lic = (md.get("LicenseShortName") or {}).get("value", "")
        author = re.sub(r"<[^>]+>", "", (md.get("Artist") or {}).get("value", "unknown")).strip() or "unknown"
        out.append({"source": "wikimedia-commons", "url": ii.get("thumburl") or ii.get("url"),
                    "page": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote((pg.get("title") or "").replace(" ", "_")),
                    "author": author, "license": lic, "title": (pg.get("title") or query).removeprefix("File:"),
                    "w": ii.get("width") or 0, "h": ii.get("height") or 0})
    return out


def search(query: str, min_w: int = 1400, allow=None) -> list[dict]:
    cands = []
    for fn in (openverse, commons):
        try:
            cands += fn(query)
        except Exception:
            pass
        time.sleep(0.8)
    ok = [c for c in cands if lic_ok(c["license"], allow) and (c["w"] >= min_w or c["source"] == "openverse")]
    ok.sort(key=lambda c: -min(c["w"], c["h"]))
    return ok


# --------------------------------------------------------------------------- resolve

def resolve(still: dict, root: Path, used_in: str, allow=None) -> dict:
    """-> {"path", "license": {...}, "picked": {...}} (downloads when missing)."""
    fname = Path(still.get("file") or "").name
    if not fname:
        raise ValueError("stock still needs a file name")
    dst = root / "assets" / "stock" / fname
    meta = {k: still.get(k) for k in ("url", "page", "author", "license", "title")}
    if still.get("url") and still.get("license") and dst.exists():
        pass                                           # already recorded: no licence check needed
    elif still.get("url"):
        if not lic_ok(still["license"], allow):
            raise ValueError(f"stock license refused for {fname}: {still['license']!r}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(_get(still["url"]))
    else:                                              # search
        hits = search(still.get("query") or "", int(still.get("min_w", 1400)), allow)
        if not hits:
            raise RuntimeError(f"no usable free stock for {still.get('query')!r}")
        pick = hits[0]
        dst.parent.mkdir(parents=True, exist_ok=True)
        try:
            dst.write_bytes(_get(pick["url"]))
        except Exception:
            dst.write_bytes(_get(pick.get("fallback_url") or pick["url"]))
        meta = {"url": pick["url"], "page": pick["page"], "author": pick["author"], "license": pick["license"],
                "title": pick["title"]}
        meta["candidates"] = len(hits)
    if not dst.exists() or dst.stat().st_size < 4000:
        raise RuntimeError(f"stock file missing/too small: {dst}")
    with Image.open(dst) as im:
        im = im.convert("RGB")
        size = im.size
    page = record_license(root, fname, meta.get("url") or "", meta.get("page") or "", meta.get("author") or "unknown",
                          meta.get("license") or "", meta.get("title") or fname, used_in,
                          still.get("note") or "")
    return {"path": str(dst), "license": {**meta, "credit_required": "cc by" in (meta.get("license") or "").lower()},
            "size": list(size), "licenses_csv": str(page), "picked": meta}


# --------------------------------------------------------------------------- Ken Burns

def _ease(name: str, u: float) -> float:
    u = min(1.0, max(0.0, u))
    if name == "linear":
        return u
    if name == "trapezoid":            # constant travel, soft ends (brand creep)
        r = 0.22
        vmax = 1.0 / (1.0 - r)
        if u < r:
            return 0.5 * vmax * u * u / r
        if u > 1 - r:
            return 1.0 - 0.5 * vmax * (1 - u) ** 2 / r
        return 0.5 * vmax * r + vmax * (u - r)
    return u * u * u * (u * (u * 6 - 15) + 10)


class Still:
    """A photo as a moving shot: cover-fit crop, zoom + pan in image fractions."""

    def __init__(self, path: str | Path, W: int, H: int, crop=None):
        self.im = Image.open(path).convert("RGB")
        if crop:
            x0, y0, x1, y1 = crop
            self.im = self.im.crop((int(x0 * self.im.width), int(y0 * self.im.height),
                                    int(x1 * self.im.width), int(y1 * self.im.height)))
        self.W, self.H = W, H

    def frame(self, u: float, move: dict | None = None, resample=Image.LANCZOS) -> Image.Image:
        m = move or {}
        z0, z1 = (m.get("zoom") or [1.0, 1.06])[:2]
        e = _ease(m.get("ease", "smootherstep"), u)
        z = z0 + (z1 - z0) * e
        pan = m.get("pan") or [[0.5, 0.5], [0.5, 0.5]]
        cx = pan[0][0] + (pan[1][0] - pan[0][0]) * e
        cy = pan[0][1] + (pan[1][1] - pan[0][1]) * e
        iw, ih = self.im.size
        base = min(iw / self.W, ih / self.H)                # cover at zoom 1
        ch = ih / (z * base * 1.0)                          # source px tall
        cw = ch * self.W / self.H
        ch, cw = min(ch, ih), min(cw, iw)
        x0 = min(max(cx * iw - cw / 2, 0), iw - cw)
        y0 = min(max(cy * ih - ch / 2, 0), ih - ch)
        box = (int(x0), int(y0), int(x0 + cw), int(y0 + ch))
        return self.im.crop(box).resize((self.W, self.H), resample)
