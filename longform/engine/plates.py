#!/usr/bin/env python3
"""plates - every ground the film stands on, declared in the spec and rebuilt from source.

The v3 film shipped with five plates that only existed on the render box:
`cache/v2f/open_plate.jpg`, `cache/v3/globe_rank_me.png`, `globe_chart_naf.png`,
`globe_close.png`, `cache/v2f/globe_rank.png`.  The spec pointed at them with
`file:`, so a clean checkout could not render the episode at all - and nobody
could say which parameters had produced them.

This module removes `file:` as the normal way to name a plate:

    background: globe  lon/lat/r (+zoom/grade/blur/roll)      -> lf_globe.render
    background: satellite  center/z (+angle/tone/margin)      -> lf_sat.SatPlate
    background: photo  asset: <id>  (+zoom/cx/cy/grade)       -> assets.lock.json

Three rules the request set for this step:

  hash key    a plate's cache name is the SHA-256 of (kind, normalised params,
              PLATE_ENGINE, engine version, digests of the locked sources it
              reads).  `load_globe()`'s key-only name (`globe_main.png`) is gone,
              so changing a parameter cannot silently serve the old picture.
  locked      a download is only allowed if `assets.lock.json` pins its URL and
              SHA-256 (license and credit included).  A mismatch is an error, not
              a substitute - there is no un-locked fetch, and no search deciding
              which photograph ships.
  loud        `python -m engine.plates --spec X --warm` builds everything and
              exits non-zero with the list of what could not be built.  A render
              that is missing a plate fails at the plate, in preflight, not in
              the middle of frame 1200 with a flat fill.

    python -m engine.plates --spec episodes/libya_vs_philippines.json --list
    python -m engine.plates --spec episodes/libya_vs_philippines.json --warm
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import engine  # noqa: F401  (path bootstrap)
import lf_globe as G
import lf_sat as SAT
import lf_tokens as LT
from engine import net
from engine import ffmpeg  # noqa: F401  (kept importable for callers that expect it)

HERE = Path(__file__).resolve().parent.parent          # longform/
CACHE = Path(os.environ.get("LONGFORM_CACHE") or (HERE / "cache"))
PLATES = CACHE / "plates"
LOCK_PATH = HERE / "assets.lock.json"
PLATE_ENGINE = "plates-1"
W, H = LT.W, LT.H
PW, PH = W * LT.PLATE_SS, H * LT.PLATE_SS

GLOBE_DEFAULTS = dict(lon=-27.0, lat=6.0, r=2600.0, zoom=6, roll=0.0, blur=5.0,
                      shade=0.38, source="esri", grade=dict(gain=0.94, gamma=1.02, sat=0.68))
SATELLITE_DEFAULTS = dict(angle=0.0, margin=1.55, blur=0.0)
PHOTO_DEFAULTS = dict(zoom=1.0, cx=0.5, cy=0.5, grade="night")


class PlateError(RuntimeError):
    """A declared plate could not be produced from its sources."""


# --------------------------------------------------------------------- lock ---
_LOCK: dict | None = None


def lock() -> dict:
    global _LOCK
    if _LOCK is None:
        if not LOCK_PATH.is_file():
            _LOCK = {"version": 1, "assets": {}}
        else:
            _LOCK = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    return _LOCK


def asset(asset_id: str) -> dict:
    a = (lock().get("assets") or {}).get(asset_id)
    if not isinstance(a, dict):
        raise PlateError(f"asset {asset_id!r} is not in {LOCK_PATH.name} "
                         f"(locked assets: {sorted((lock().get('assets') or {}))})")
    for k in ("url", "sha256", "credit", "license"):
        if not a.get(k):
            raise PlateError(f"asset {asset_id!r} in {LOCK_PATH.name} has no {k!r}")
    return a


def _asset_digest(ids: list[str]) -> dict:
    return {i: (lock().get("assets") or {}).get(i, {}).get("sha256", "") for i in sorted(ids)}


def key(kind: str, params: dict, assets: list[str] | tuple = ()) -> str:
    payload = dict(kind=kind, params=params, engine=PLATE_ENGINE,
                   engine_version=getattr(engine, "VERSION", ""),
                   assets=_asset_digest(list(assets)))
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------- canonical ---
def _num(v, default):
    return float(default) if v is None else float(v)


def globe_params(b: dict) -> dict:
    d = GLOBE_DEFAULTS
    grade = dict(d["grade"])
    grade.update(b.get("grade") or {}) if isinstance(b.get("grade"), dict) else None
    p = dict(lon=_num(b.get("lon"), d["lon"]), lat=_num(b.get("lat"), d["lat"]),
             r=_num(b.get("r"), d["r"]), zoom=int(b.get("zoom", d["zoom"])),
             roll=_num(b.get("roll"), d["roll"]), blur=_num(b.get("blur"), d["blur"]),
             shade=_num(b.get("shade"), d["shade"]), source=str(b.get("source", d["source"])),
             grade={k: round(float(v), 4) for k, v in sorted(grade.items())})
    if p["source"] not in ("esri", "nasa"):
        raise PlateError(f"globe source must be 'esri' or 'nasa', not {p['source']!r}")
    return p


def satellite_params(b: dict) -> dict:
    for k in ("center", "z"):
        if k not in b:
            raise PlateError(f"satellite plate needs {k!r}: {b}")
    tone = {k: round(float(v), 4) for k, v in sorted((b.get("tone") or {}).items())}
    return dict(center=[round(float(b["center"][0]), 4), round(float(b["center"][1]), 4)],
                z=int(b["z"]), angle=round(_num(b.get("angle"), 0.0), 3),
                tone=tone, margin=round(_num(b.get("margin"), SATELLITE_DEFAULTS["margin"]), 3),
                blur=round(_num(b.get("blur"), 0.0), 2), size=[PW, PH])


def photo_params(b: dict) -> dict:
    if not b.get("asset"):
        raise PlateError("photo plate must name a locked `asset` (assets.lock.json); "
                         "an un-locked download or a live Commons search is not allowed here")
    return dict(asset=str(b["asset"]), zoom=round(_num(b.get("zoom"), PHOTO_DEFAULTS["zoom"]), 4),
                cx=round(_num(b.get("cx"), PHOTO_DEFAULTS["cx"]), 4),
                cy=round(_num(b.get("cy"), PHOTO_DEFAULTS["cy"]), 4),
                grade=str(b.get("grade") or PHOTO_DEFAULTS["grade"]))


def _mode(b: dict) -> str:
    return str(b.get("mode") or "field")


# ------------------------------------------------------------------ resolve ---
def _read(path: Path) -> "object":
    from PIL import Image
    return Image.open(path).convert("RGB")


def _sidecar(p: Path, doc: dict) -> None:
    p.with_suffix(".json").write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n",
                                      encoding="utf-8")


def globe(b: dict, *, force: bool = False):
    """A 2x Earth plate at the spec's lon/lat/r, cached under its content hash."""
    p = globe_params(b)
    k = key("globe", p, ["bluemarble_equirect"] if p["source"] == "nasa" else [])
    out = PLATES / f"globe_{k}.png"
    if out.is_file() and not force:
        return _read(out)
    tex = _locked_file("bluemarble_equirect") if p["source"] == "nasa" else None
    t = time.time()
    img = G.render(p["lon"], p["lat"], p["r"], zoom=p["zoom"], size=(PW, PH), roll=p["roll"],
                   source=p["source"], grade=p["grade"], shade=p["shade"], tex=tex)
    if p["blur"]:
        from PIL import ImageFilter
        img = img.filter(ImageFilter.GaussianBlur(p["blur"]))
    PLATES.mkdir(parents=True, exist_ok=True)
    img.save(out)
    _sidecar(out, dict(kind="globe", key=k, params=p, built_at=_now(), seconds=round(time.time() - t, 1),
                       credit="IMAGERY: ESRI WORLD IMAGERY" if p["source"] == "esri" else "IMAGERY: NASA BLUE MARBLE"))
    return img


def satellite(b: dict, *, force: bool = False):
    """A toned satellite window; SatPlate's own stamp cache keyed by the plate hash."""
    p = satellite_params(b)
    k = key("satellite", p)
    name = f"hspl_{k}"
    sp = SAT.SatPlate(name, tuple(p["center"]), p["z"], angle=p["angle"],
                      tone_kw=p["tone"], margin=p["margin"])
    if force:
        sp.img_p.unlink(missing_ok=True)
        sp.meta_p.unlink(missing_ok=True)
    img = sp.build()
    if p["blur"]:
        from PIL import ImageFilter
        bp = PLATES / f"satellite_{k}_b{p['blur']:g}.png"
        if not bp.is_file() or force:
            PLATES.mkdir(parents=True, exist_ok=True)
            img.filter(ImageFilter.GaussianBlur(p["blur"])).save(bp)
        img = _read(bp)
    return sp, img


def photo(b: dict, *, force: bool = False):
    """A locked Commons still as a 16:9 plate, plus the credit line it is owed."""
    p = photo_params(b)
    a = asset(p["asset"])
    k = key("photo", p, [p["asset"]])
    out = PLATES / f"photo_{k}.png"
    if out.is_file() and not force:
        side = _json(out.with_suffix(".json")) or {}
        return _read(out), side.get("credit") or a["credit"]
    src = _locked_file(p["asset"])
    from stock_media import plate as _plate
    img = _plate(src, zoom=p["zoom"], cx=p["cx"], cy=p["cy"], grade=p["grade"], size=(PW, PH))
    PLATES.mkdir(parents=True, exist_ok=True)
    img.save(out)
    credit = a["credit"]
    _sidecar(out, dict(kind="photo", key=k, params=p, asset=p["asset"], built_at=_now(),
                       sha256=a["sha256"], license=a["license"], credit=credit,
                       source=a.get("page") or a["url"]))
    return img, credit


def _json(p: Path) -> dict | None:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _locked_file(asset_id: str) -> Path:
    """Download (once) the file a lock entry pins, and refuse anything else."""
    a = asset(asset_id)
    stem = a.get("file") or (hashlib.sha1(a["url"].encode()).hexdigest()[:8] + "_" +
                             asset_id.lower().replace(" ", "-")[:40] + ".bin")
    cdir = CACHE / "locked"
    cdir.mkdir(parents=True, exist_ok=True)
    p = cdir / stem
    if p.is_file():
        got = _sha256(p)
        if got == a["sha256"]:
            return p
        p.unlink()          # a truncated/old copy is not a plate source - refetch once
    sys.stderr.write(f"  fetching locked asset {asset_id} <- {a['url']}\n")
    try:
        blob = net.get_bytes(a["url"], timeout=180)
    except net.NetError as e:
        raise PlateError(f"locked asset {asset_id} could not be downloaded: {e}") from None
    got = hashlib.sha256(blob).hexdigest()
    if got != a["sha256"]:
        raise PlateError(f"locked asset {asset_id} does not match the lock: "
                         f"got sha256 {got[:16]}… want {a['sha256'][:16]}… "
                         f"({len(blob)} bytes from {a['url']})")
    p.write_bytes(blob)
    return p


def credit_of(row: dict) -> str:
    """The line a plate owes its source, read from its sidecar (or the service)."""
    if row.get("kind") == "satellite":
        return "IMAGERY: ESRI WORLD IMAGERY"
    try:
        side = _json(Path(row["path"]).with_suffix(".json")) or {}
    except Exception:
        side = {}
    return side.get("credit") or ("IMAGERY: ESRI WORLD IMAGERY" if row.get("kind") == "globe" else "")


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ----------------------------------------------------------------- requests ---
def requests(spec: dict) -> list[dict]:
    """Every plate an episode declares, in scene order: what a warm/preflight walks."""
    out = []
    for sc in spec.get("scenes") or []:
        p = sc.get("params") or {}
        b = p.get("background") or {}
        entries = [("background", b)]
        if isinstance(b.get("ground"), dict):
            entries.append(("ground", b["ground"]))
        for where, bb in entries:
            mode = _mode(bb)
            if mode not in ("globe", "satellite", "photo"):
                continue
            try:
                if mode == "globe":
                    prm = globe_params(bb)
                    assets = ["bluemarble_equirect"] if prm["source"] == "nasa" else []
                    k = key("globe", prm, assets)
                    path = PLATES / f"globe_{k}.png"
                elif mode == "satellite":
                    prm = satellite_params(bb)
                    k = key("satellite", prm)
                    path = CACHE / "sat" / f"hspl_{k}.png"
                else:
                    prm = photo_params(bb)
                    k = key("photo", prm, [prm["asset"]])
                    path = PLATES / f"photo_{k}.png"
            except PlateError as e:
                out.append(dict(scene=sc.get("scene"), where=where, kind=mode, key=None,
                                params=bb, path=None, cached=False, error=str(e)))
                continue
            out.append(dict(scene=sc.get("scene"), where=where, kind=mode, key=k, params=prm,
                            assets=assets if mode == "globe" else ([prm["asset"]] if mode == "photo" else []),
                            path=str(path), cached=path.is_file(), error=None))
    return out


def warm(spec_path: Path, *, force: bool = False, quiet: bool = False) -> dict:
    """Build every plate the spec declares; report hits, builds and the missing list."""
    from engine.episode_builder import load_spec
    spec = load_spec(Path(spec_path))
    rows, missing, built = [], [], 0
    for r in requests(spec):
        row = dict(r)
        if r["error"]:
            missing.append(row)
            rows.append(row)
            if not quiet:
                print(f"  [ERROR] {r['scene']:9s} {r['kind']:9s} {r['error']}")
            continue
        t = time.time()
        was = bool(r["cached"])
        try:
            if r["kind"] == "globe":
                globe(r["params"], force=force)
            elif r["kind"] == "satellite":
                satellite(r["params"], force=force)
            else:
                photo(r["params"], force=force)
            row["seconds"] = round(time.time() - t, 1)
            row["cached"] = Path(r["path"]).is_file()
            row["credit"] = credit_of(r)
            if not row["cached"]:
                raise PlateError(f"build reported success but wrote no file at {r['path']}")
        except Exception as e:                      # one bad plate must not hide the rest
            row["error"] = f"{type(e).__name__}: {str(e)[:300]}"
            row["seconds"] = round(time.time() - t, 1)
            missing.append(row)
        else:
            built += 0 if (was and not force) else 1
        rows.append(row)
        if not quiet:
            tag = "hit  " if r["cached"] and not force else "built"
            print(f"  [{tag}] {r['scene']:9s} {r['kind']:9s} {r['key']}  {row['seconds']:5.1f}s")
    return dict(spec=str(spec_path), id=spec.get("id"), plates=rows, missing=missing, built=built)


# ---------------------------------------------------------------------- cli ---
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Declarative plate pipeline for the long-form engine.")
    ap.add_argument("--spec", default="episodes/libya_vs_philippines.json")
    ap.add_argument("--warm", action="store_true", help="build every declared plate")
    ap.add_argument("--list", action="store_true", help="print the plate list and cache state")
    ap.add_argument("--check", action="store_true", help="exit 2 when any plate is not cached")
    ap.add_argument("--force", action="store_true", help="rebuild even when the hash is cached")
    ap.add_argument("--json", default=None, help="write the report here")
    a = ap.parse_args(argv)
    spec_path = Path(a.spec)
    from engine.episode_builder import load_spec
    spec = load_spec(spec_path)
    if a.warm or not (a.list or a.check):
        rep = warm(spec_path, force=a.force)
    else:
        rows = requests(spec)
        rep = dict(spec=str(spec_path), id=spec.get("id"), plates=rows,
                   missing=[r for r in rows if r["error"] or not r["cached"]], built=0)
    if a.list or not (a.warm or a.check):
        for r in rep["plates"]:
            state = "error" if r.get("error") else ("cached" if r.get("cached") else "absent")
            print(f"{r['scene']:10s} {r['where']:10s} {r['kind']:9s} {str(r['key']):16s} {state}")
    if a.json:
        Path(a.json).write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n")
    if rep["missing"]:
        print(f"\nMISSING {len(rep['missing'])} plate(s) for {rep['id']}:", file=sys.stderr)
        for r in rep["missing"]:
            print(f"  - {r['scene']}/{r['where']} {r['kind']}: {r.get('error') or 'not built'}", file=sys.stderr)
        return 2
    print(f"\n{len(rep['plates'])} plate(s) ready for {rep['id']}"
          + (f" ({rep['built']} built)" if rep.get("built") else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
