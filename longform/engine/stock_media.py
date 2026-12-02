#!/usr/bin/env python3
"""stock_media - licensed free photography *and* free stock motion, cached.

The v2 pilot shipped its opening as a Ken Burns over a still photograph and said
so in its limitations list; the benchmark opens every chapter on live footage.
This module now serves both from the same public-domain shelf (Wikimedia
Commons, which hosts NASA, NARA and CC0 material), queried through its own API
and filtered by licence:

  stills  `search` / `pick` / `fetch` / `plate` / `kenburns` - re-exported from
          the v2 module, unchanged, so old callers keep working.
  clips   `search_video` / `pick_video` / `fetch_video` / `Clip` - a licensed
          `.webm` / `.ogv` fetched once, decoded once into a JPEG window at
          960x540 (`Clip`), and read per frame at 1920x1080.

`Clip` is deliberately plain: a scene asks for the frame at time t and gets a
picture, so footage and a still plate are interchangeable in a template - which
is what lets `opening_footage` prefer motion and fall back to a photograph
without a second code path.

    python3 -m engine.stock_media "Tripoli Libya aerial"          # stills
    python3 -m engine.stock_media --video "Mediterranean coast"   # clips
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance

import engine  # noqa: F401  (path bootstrap)
import stock_media as _img  # the v2 module, re-exported below

HERE = Path(__file__).resolve().parent.parent
CACHE = HERE / "cache" / "stock_video"
INDEX = CACHE / "index.json"
API = "https://commons.wikimedia.org/w/api.php"
UA = "HiddenSystemsX-longform/3.0 (research render; contact: editor@hiddensystems.example)"
OK_LICENCE = _img.OK_LICENCE
BAD_LICENCE = _img.BAD_LICENCE
MIN_W = 720

# ---- stills, unchanged ------------------------------------------------------
search = _img.search
pick = _img.pick
try_pick = _img.try_pick
fetch = _img.fetch
credit = _img.credit
plate = _img.plate
kenburns = _img.kenburns
atmo = _img.atmo
W_PLATE, H_PLATE = _img.W_PLATE, _img.H_PLATE


# --------------------------------------------------------------------- search ---
def _api(params: dict) -> dict:
    url = API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def search_video(query: str, n: int = 8, min_w: int = MIN_W) -> list[dict]:
    """Commons video search, filtered to licences this film may ship."""
    j = _api(dict(action="query", format="json", generator="search",
                  gsrsearch=f"filetype:video {query}", gsrnamespace=6, gsrlimit=n * 2,
                  prop="imageinfo", iiprop="url|size|extmetadata|mime"))
    out = []
    for p in (j.get("query") or {}).get("pages", {}).values():
        ii = p["imageinfo"][0]
        md = ii.get("extmetadata", {})
        lic = md.get("LicenseShortName", {}).get("value", "")
        if ii.get("width", 0) < min_w or not OK_LICENCE.search(lic) or BAD_LICENCE.search(lic):
            continue
        out.append(dict(title=p["title"], page=ii["descriptionurl"], url=ii["url"],
                        width=ii["width"], height=ii["height"], licence=lic,
                        mime=ii.get("mime", ""),
                        artist=_img._plain(md.get("Artist", {}).get("value", "")),
                        duration=md.get("PlaytimeSeconds", {}).get("value", "")))
    out.sort(key=lambda d: -d["width"] * d["height"])
    return out


def _index() -> dict:
    return json.loads(INDEX.read_text()) if INDEX.is_file() else {}


def _save_index(ix: dict) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    INDEX.write_text(json.dumps(ix, indent=1, ensure_ascii=False))


def pick_video(query: str, prefer: str = "") -> dict:
    ix = _index()
    if query in ix:
        return ix[query]
    hits = search_video(query)
    if not hits:
        raise LookupError(f"no licensable clip for {query!r}")
    hit = hits[0]
    if prefer:
        hit = next((h for h in hits if prefer.lower() in h["title"].lower()), hit)
    ix[query] = hit
    _save_index(ix)
    return hit


def try_pick_video(query: str, prefer: str = "") -> dict | None:
    try:
        return pick_video(query, prefer=prefer)
    except Exception:
        return None


def fetch_video(hit: dict) -> Path:
    CACHE.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^a-z0-9]+", "-", hit["title"].lower().replace("file:", ""))[:60]
    ext = ".webm" if "webm" in hit.get("mime", "") else ".ogv"
    p = CACHE / (hashlib.sha1(hit["url"].encode()).hexdigest()[:8] + "_" + stem + ext)
    if not p.is_file() or p.stat().st_size < 20000:
        req = urllib.request.Request(hit["url"], headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=300) as r:
            p.write_bytes(r.read())
    return p


def clip_credit(hit: dict) -> str:
    who = (hit.get("artist") or "Wikimedia Commons").split(",")[0][:40]
    return f"FOOTAGE: {who} · WIKIMEDIA COMMONS · {hit['licence'].upper()}"


# ----------------------------------------------------------------------- clip ---
class Clip:
    """A licensed video clip, decoded once into a JPEG window at 960x540.

    A scene calls `frame(t)` and gets a 1920x1080 picture: the clip is graded
    like the stills (night grade), and any window of it is available without a
    seek per frame.  Decoding is cached on disk, so a re-render touches no
    network and no decoder.
    """

    def __init__(self, path: Path, *, start: float = 0.0, seconds: float = 8.0,
                 fps: int = 30, size=(W_PLATE, H_PLATE), work: Path | None = None,
                 probe: str | None = None):
        self.path = Path(path)
        self.start, self.seconds, self.fps = float(start), float(seconds), int(fps)
        self.size = size
        self.work = Path(work or (CACHE / "decoded"))
        tag = hashlib.sha1(f"{self.path.stat().st_size}:{start}:{seconds}:{fps}:{size}"
                           .encode()).hexdigest()[:12]
        self.dir = self.work / tag
        self._frames: list[Path] | None = None
        self._imageio = probe
        self._decode()

    # -- decode --------------------------------------------------------------
    def _decode(self) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        self._frames = sorted(self.dir.glob("f_*.jpg"))
        if len(self._frames) == int(round(self.seconds * self.fps)):
            return
        for p in self._frames:
            p.unlink()
        if self.path.suffix == ".npy":                     # tests / synthetic clip
            arr = np.load(self.path, mmap_mode="r")
            n = int(round(self.seconds * self.fps))
            for i in range(n):
                f = np.asarray(arr[min(len(arr) - 1, int((self.start + i / self.fps)
                                                         * len(arr) / self.seconds))])
                Image.fromarray(f).resize((960, 540), Image.LANCZOS).save(
                    self.dir / f"f_{i:05d}.jpg", quality=90)
            self._frames = sorted(self.dir.glob("f_*.jpg"))
            return
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
        # one pass: seek once, decode the window, scale once
        subprocess.run([ff, "-y", "-hide_banner", "-loglevel", "error",
                        "-ss", f"{self.start:.3f}", "-t", f"{self.seconds:.3f}",
                        "-i", str(self.path), "-an", "-vf", "scale=960:540",
                        "-r", str(self.fps), "-q:v", "3",
                        str(self.dir / "f_%05d.jpg")], check=True)
        self._frames = sorted(self.dir.glob("f_*.jpg"))
        if not self._frames:
            raise RuntimeError(f"clip decoded to nothing: {self.path}")

    # -- read ----------------------------------------------------------------
    def n(self) -> int:
        return len(self._frames or [])

    def frame(self, t: float) -> Image.Image:
        if self._frames is None:
            self._decode()
        i = int(round(t * self.fps))
        i = min(max(0, i), len(self._frames) - 1)
        im = Image.open(self._frames[i]).convert("RGB")
        return im.resize(self.size, Image.LANCZOS)

    def plate_frame(self, t: float, *, zoom: float = 1.0, cx: float = 0.5,
                    cy: float = 0.5, grade: str = "night") -> Image.Image:
        """The clip's frame at t, cropped and graded exactly like `stock_media.plate`."""
        im = self.frame(t)
        w, h = im.size
        tw, th = int(w / zoom), int(h / zoom)
        x0 = int(min(max(0, cx * w - tw / 2), w - tw))
        y0 = int(min(max(0, cy * h - th / 2), h - th))
        im = im.crop((x0, y0, x0 + tw, y0 + th))
        if grade == "archive":
            im = ImageEnhance.Color(im).enhance(0.55)
            a = np.asarray(im, np.float32) * 0.92 + np.array((34, 28, 22), np.float32)
            return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
        im = ImageEnhance.Color(im).enhance(0.92)
        a = np.asarray(im, np.float32) / 255.0
        a = np.clip((a - 0.07) / 0.93, 0, 1) ** 1.12
        lum = a @ np.array([0.299, 0.587, 0.114], np.float32)
        cool = np.array((0.90, 0.97, 1.10), np.float32)
        warm = np.array((1.04, 1.00, 0.94), np.float32)
        k = np.clip((0.55 - lum) / 0.55, 0, 1)[:, :, None] ** 0.8
        a = a * (cool * k + warm * (1 - k))
        a = a * 1.02 + np.array((0.010, 0.020, 0.032), np.float32)
        return Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8))


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "--video":
        for q in args[1:]:
            print("==", q)
            for h in search_video(q):
                print(f"  {h['width']:5d}x{h['height']:<5d} {h['licence']:<16} {h['title'][:78]}")
        return 0
    for q in args:
        print("==", q)
        for h in search(q):
            print(f"  {h['width']:5d}x{h['height']:<5d} {h['licence']:<18} {h['title'][:78]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
