"""Look up external 3D models as shape / dimension references only.

Hidden Systems ships its own parametric products (tools/obj_*.py →
shotlib/objects/*.json). This finder never treats a downloaded mesh as the
episode asset. It records proportions, part breakdowns and licences from
public no-key sources so we can match real-world scale in our generators.

No API keys or tokens are used. Sketchfab search is discovery-only
(downloads need a token and are disabled). --download may cache a public
reference mesh for inspection; it is still not the shipped asset.

  python3 tools/model_finder.py pencil
  python3 tools/model_finder.py zipper --limit 12
  python3 tools/model_finder.py inspect path/to/reference.glb

Writes assets/models/<product>/candidates.json with an `ours` pointer to the
shipped shotlib JSON and a `source_status` log of which catalogs work
without a key. Accepted reference licences: CC0 and CC-BY only
(plus public domain). Rejected: NC, ND, SA, editorial, Sketchfab Standard.
"""
from __future__ import annotations

import argparse, hashlib, io, json, os, re, sys, time, zipfile
import urllib.error, urllib.parse, urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UA = {"User-Agent": "hidden-systems-model-finder/0.1 (amp-pipeline; commercial-reuse filter)"}
MAX_BYTES = 200 * 1024 * 1024
OK_SLUGS = {"cc0": "CC0", "by": "CC-BY"}
# Exact label match — "CC Attribution" must not catch NC / ND / SA variants.
OK_LABELS = {
    "cc0 public domain": "CC0",
    "cc0": "CC0",
    "cc0 1.0": "CC0",
    "cc0-1.0": "CC0",
    "cc attribution": "CC-BY",
    "cc by": "CC-BY",
    "cc-by": "CC-BY",
    "cc by 4.0": "CC-BY",
    "cc-by-4.0": "CC-BY",
    "cc by 3.0": "CC-BY",
    "cc-by-3.0": "CC-BY",
    "cc by 2.0": "CC-BY",
    "public domain": "Public Domain",
    "pd": "Public Domain",
    "pdm": "Public Domain",
}
BAD_MARKERS = ("nc", "nd", "sa", "editorial", "noncommercial", "noderiv", "sharealike")
MESH_EXT = (".glb", ".gltf", ".fbx", ".obj", ".stl", ".usdz")
SYNONYMS = {
    "ballpoint pen": ["ballpoint pen", "ball-point pen", "clicky pen"],
    "pen": ["ballpoint pen", "ball-point pen", "clicky pen"],
    "padlock": ["padlock", "pad lock"],
    "pencil": ["pencil", "graphite pencil", "wood pencil"],
    "zipper": ["zipper", "zip fastener"],
    "watch": ["watch", "wristwatch", "wrist watch"],
}

PRODUCT_ALIASES = {
    "pen": "pen", "ballpoint": "pen", "ballpoint pen": "pen",
    "ball-point pen": "pen", "clicky pen": "pen", "ballpoint_pen": "pen",
    "pencil": "pencil", "hb pencil": "pencil", "wood pencil": "pencil",
    "graphite pencil": "pencil",
    "zipper": "zipper", "zip": "zipper", "zip fastener": "zipper",
    "padlock": "padlock", "pad lock": "padlock", "lock": "padlock",
    "watch": "watch", "wristwatch": "watch", "wrist watch": "watch",
    "pocket watch": "watch",
}


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return s[:80] or "model"


def get(url: str, headers=None, timeout=45):
    h = dict(UA)
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), dict(r.headers)


def get_json(url: str, headers=None, timeout=45):
    raw, _ = get(url, headers=headers, timeout=timeout)
    return json.loads(raw.decode("utf-8", "replace"))


def strip_html(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", text).strip()


def classify_license(slug=None, label=None, extra=None) -> str | None:
    slug = (slug or "").strip().lower()
    label_raw = (label or "").strip()
    label = label_raw.lower()
    extra = (extra or "").lower()
    blob = " ".join(x for x in (slug, label, extra) if x)
    if any(m in slug.split("-") or m in label.replace(" ", "-").split("-") for m in ("nc", "nd", "sa")):
        # slug 'by' is fine; 'by-nc' etc. rejected
        if slug not in OK_SLUGS and slug != "by":
            if any(k in slug for k in ("nc", "nd", "sa")):
                return None
    if slug in OK_SLUGS:
        # double-check label does not sneak in NC/ND/SA
        if any(k in label for k in ("noncommercial", "noderiv", "sharealike", "non-commercial", "no deriv")):
            return None
        return OK_SLUGS[slug]
    if label in OK_LABELS:
        return OK_LABELS[label]
    # Wikimedia short names like "CC BY 4.0"
    compact = label.replace("_", " ")
    if compact in OK_LABELS:
        return OK_LABELS[compact]
    if "creative commons" in extra and "zero" in extra:
        return "CC0"
    if re.search(r"\bcc0\b", blob) and not any(k in blob for k in ("nc", "nd", "sa")):
        return "CC0"
    return None


def credit_line(title, author, url, license_id) -> str:
    who = author or "unknown"
    if license_id == "CC-BY":
        return f'"{title}" by {who} ({url}) is licensed under CC-BY.'
    if license_id == "Public Domain":
        return f'"{title}" by {who} ({url}) — public domain (credit recommended).'
    return f'"{title}" by {who} ({url}) — {license_id}.'


def tokens(query: str) -> list[str]:
    return [t for t in re.split(r"[^a-z0-9]+", query.lower()) if len(t) >= 3]


def text_match(query: str, *fields, require_all=True) -> bool:
    blob = " ".join(strip_html(str(f or "")) for f in fields).lower()
    # word-ish match: separators count as boundaries
    norm = re.sub(r"[^a-z0-9]+", " ", blob)
    words = tokens(query)
    if not words:
        return query.lower() in norm
    hits = sum(1 for w in words if re.search(rf"\b{re.escape(w)}\b", norm))
    return hits == len(words) if require_all else hits >= 1


def score_candidate(c: dict) -> float:
    s = 0.0
    lic = c.get("license")
    s += {"CC0": 22, "Public Domain": 20, "CC-BY": 14}.get(lic, 0)
    if c.get("downloadable"):
        s += 15
    parts = c.get("part_count")
    if isinstance(parts, int) and parts > 0:
        s += min(parts, 14) * 3.5
        if parts >= 3:
            s += 8
    else:
        s += 0
    faces = c.get("face_count") or 0
    if 2_000 <= faces <= 150_000:
        s += 16
    elif 400 <= faces < 2_000:
        s += 8
    elif 150_000 < faces <= 400_000:
        s += 10
    elif faces > 400_000:
        s += 4
    if c.get("has_materials"):
        s += 10
    if c.get("is_assembly"):
        s += 16
    if c.get("staffpicked"):
        s += 4
    if c.get("local_path"):
        s += 6
    if c.get("inspect", {}).get("object_count"):
        n = c["inspect"]["object_count"]
        s += min(n, 14) * 1.5
    return round(s, 2)


ASSEMBLY_HINTS = (
    "assembl", "explode", "exploded", "teardown", "tear-down", "disassembl",
    "internal", "internals", "cutaway", "cut-away", "mechanism", "mechanical",
    "parts", "cad", "step file", "component", "pin tumbler", "tumbler",
    "gear", "spring", "hinge", "ratchet",
)


def assembly_hint(*fields) -> bool:
    blob = " ".join(strip_html(str(f or "")) for f in fields).lower()
    return any(h in blob for h in ASSEMBLY_HINTS)


def search_sketchfab(query: str, limit: int) -> list[dict]:
    out, seen = [], set()
    queries = SYNONYMS.get(query.lower(), [query])
    for q in queries:
        for lic in ("cc0", "by"):
            url = "https://api.sketchfab.com/v3/search?" + urllib.parse.urlencode({
                "type": "models", "q": q, "license": lic, "count": min(24, limit),
                "downloadable": "true",
            })
            pages = 0
            while url and len(out) < limit * 3 and pages < 3:
                try:
                    data = get_json(url)
                except Exception as e:
                    print(f"[finder] sketchfab search failed ({q!r}, {lic}): {e}", file=sys.stderr)
                    break
                for m in data.get("results") or []:
                    uid = m.get("uid")
                    if not uid or uid in seen:
                        continue
                    lic_obj = m.get("license") or {}
                    lid = classify_license(lic_obj.get("slug"), lic_obj.get("label"))
                    if not lid:
                        continue
                    seen.add(uid)
                    user = m.get("user") or {}
                    author = user.get("displayName") or user.get("username") or ""
                    archives = m.get("archives") or {}
                    glb = archives.get("glb") or archives.get("gltf") or {}
                    page = m.get("viewerUrl") or ""
                    if (not page) or "/none-" in page:
                        page = f"https://sketchfab.com/3d-models/{uid}"
                    tags = [t.get("name") or t.get("slug") or "" for t in (m.get("tags") or [])]
                    desc = strip_html(m.get("description") or "")
                    has_tex = bool(glb.get("textureCount"))
                    rec = {
                        "source": "sketchfab",
                        "id": uid,
                        "title": m.get("name") or uid,
                        "author": author,
                        "author_url": user.get("profileUrl") or "",
                        "license": lid,
                        "license_label": lic_obj.get("label") or lid,
                        "credit_required": lid == "CC-BY",
                        "credit_line": credit_line(m.get("name") or uid, author, page, lid),
                        "source_url": page,
                        "role": "reference",
                        "downloadable": False,
                        "download_needs_token": False,
                        "discovery_only": True,
                        "face_count": m.get("faceCount") or glb.get("faceCount") or 0,
                        "vertex_count": m.get("vertexCount") or glb.get("vertexCount") or 0,
                        "size_bytes": glb.get("size") or (archives.get("gltf") or {}).get("size"),
                        "has_materials": has_tex,
                        "part_count": None,
                        "is_assembly": assembly_hint(m.get("name"), desc, " ".join(tags)),
                        "staffpicked": bool(m.get("staffpickedAt")),
                        "tags": tags,
                        "description": desc[:400],
                        "thumbnail": ((m.get("thumbnails") or {}).get("images") or [{}])[-1].get("url"),
                    }
                    rec["score"] = score_candidate(rec)
                    out.append(rec)
                url = data.get("next")
                pages += 1
                if url:
                    time.sleep(0.35)
    return out


def search_polyhaven(query: str, limit: int) -> list[dict]:
    try:
        data = get_json("https://api.polyhaven.com/assets?t=models")
    except Exception as e:
        print(f"[finder] polyhaven list failed: {e}", file=sys.stderr)
        return []
    out = []
    for aid, info in (data or {}).items():
        name = info.get("name") or aid
        tags = info.get("tags") or []
        cats = info.get("categories") or []
        desc = info.get("description") or ""
        if not text_match(query, name, aid, " ".join(tags), " ".join(cats), desc, require_all=True):
            continue
        authors = info.get("authors") or {}
        author = ", ".join(authors.keys()) if isinstance(authors, dict) else str(authors or "")
        page = f"https://polyhaven.com/a/{aid}"
        rec = {
            "source": "polyhaven",
            "role": "reference",
            "id": aid,
            "title": name,
            "author": author,
            "author_url": page,
            "license": "CC0",
            "license_label": "CC0",
            "credit_required": False,
            "credit_line": credit_line(name, author, page, "CC0"),
            "source_url": page,
            "downloadable": True,
            "download_needs_token": False,
            "face_count": info.get("polycount") or 0,
            "vertex_count": None,
            "size_bytes": None,
            "has_materials": True,
            "part_count": None,
            "is_assembly": assembly_hint(name, desc, " ".join(tags)),
            "staffpicked": False,
            "tags": list(tags) + list(cats),
            "description": (desc or "")[:400],
            "thumbnail": info.get("thumbnail_url"),
        }
        rec["score"] = score_candidate(rec)
        out.append(rec)
        if len(out) >= limit:
            break
    return out


def search_nasa(query: str, limit: int) -> list[dict]:
    try:
        data = get_json("https://api.github.com/repos/nasa/NASA-3D-Resources/git/trees/master?recursive=1")
    except Exception as e:
        print(f"[finder] NASA GitHub tree failed: {e}", file=sys.stderr)
        return []
    out = []
    for t in data.get("tree") or []:
        path = t.get("path") or ""
        low = path.lower()
        if not low.endswith(MESH_EXT + (".zip",)):
            continue
        if "/3d printing/" in f"/{low}" and not low.endswith((".glb", ".gltf", ".obj", ".fbx")):
            # printable STLs are usually a single fused mesh; still allow if name matches well
            pass
        folder = path.rsplit("/", 1)[0] if "/" in path else path
        title = Path(folder).name if folder else Path(path).stem
        if not text_match(query, title, path, require_all=False):
            continue
        if not text_match(query, title, require_all=False) and not text_match(query, Path(path).stem, require_all=True):
            continue
        page = "https://github.com/nasa/NASA-3D-Resources/tree/master/" + urllib.parse.quote(folder)
        raw = "https://raw.githubusercontent.com/nasa/NASA-3D-Resources/master/" + urllib.parse.quote(path)
        rec = {
            "source": "nasa",
            "role": "reference",
            "id": path,
            "title": title,
            "author": "NASA",
            "author_url": "https://github.com/nasa/NASA-3D-Resources",
            "license": "Public Domain",
            "license_label": "Public Domain (US government work)",
            "credit_required": False,
            "credit_line": credit_line(title, "NASA", page, "Public Domain"),
            "source_url": page,
            "download_url": raw,
            "downloadable": True,
            "download_needs_token": False,
            "face_count": 0,
            "vertex_count": None,
            "size_bytes": t.get("size"),
            "has_materials": low.endswith((".glb", ".gltf")),
            "part_count": None,
            "is_assembly": assembly_hint(title, path),
            "staffpicked": False,
            "tags": ["nasa"],
            "description": path,
            "thumbnail": None,
        }
        rec["score"] = score_candidate(rec)
        out.append(rec)
        if len(out) >= limit:
            break
    return out


def search_wikimedia(query: str, limit: int) -> list[dict]:
    out = []
    # filetype:3d covers STL / GLB on Commons
    q = f"filetype:3d {query}"
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
        "action": "query", "format": "json",
        "generator": "search", "gsrsearch": q, "gsrnamespace": 6, "gsrlimit": min(20, max(5, limit)),
        "prop": "imageinfo", "iiprop": "url|size|extmetadata|mime",
    })
    try:
        data = get_json(url)
    except Exception as e:
        print(f"[finder] wikimedia search failed: {e}", file=sys.stderr)
        return []
    for page in ((data.get("query") or {}).get("pages") or {}).values():
        title = (page.get("title") or "").removeprefix("File:")
        if not text_match(query, title, require_all=False):
            continue
        ii = (page.get("imageinfo") or [{}])[0]
        em = ii.get("extmetadata") or {}
        lic_short = (em.get("LicenseShortName") or {}).get("value") or ""
        lic_name = (em.get("License") or {}).get("value") or ""
        lid = classify_license(label=lic_short, extra=lic_name)
        if not lid:
            continue
        artist = strip_html((em.get("Artist") or {}).get("value") or "") or "Wikimedia Commons contributor"
        page_url = (em.get("Attribution") or {}).get("value") or ""
        desc_url = f"https://commons.wikimedia.org/wiki/File:{urllib.parse.quote(title.replace(' ', '_'))}"
        rec = {
            "source": "wikimedia",
            "role": "reference",
            "id": title,
            "title": Path(title).stem,
            "author": artist[:160],
            "author_url": desc_url,
            "license": lid,
            "license_label": lic_short or lid,
            "credit_required": lid == "CC-BY",
            "credit_line": credit_line(title, artist[:80], desc_url, lid),
            "source_url": desc_url,
            "download_url": ii.get("url"),
            "downloadable": bool(ii.get("url")),
            "download_needs_token": False,
            "face_count": 0,
            "vertex_count": None,
            "size_bytes": ii.get("size"),
            "has_materials": (ii.get("mime") or "").endswith(("gltf+json", "glb")) or title.lower().endswith((".glb", ".gltf")),
            "part_count": None,
            "is_assembly": assembly_hint(title),
            "staffpicked": False,
            "tags": ["wikimedia"],
            "description": strip_html((em.get("ImageDescription") or {}).get("value") or "")[:400],
            "thumbnail": None,
        }
        rec["score"] = score_candidate(rec)
        out.append(rec)
        if len(out) >= limit:
            break
    return out


def search_khronos(query: str, limit: int) -> list[dict]:
    try:
        data = get_json("https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/model-index.json")
    except Exception as e:
        print(f"[finder] khronos catalog failed: {e}", file=sys.stderr)
        return []
    out = []
    for m in data or []:
        name = m.get("name") or ""
        tags = m.get("tags") or []
        if not text_match(query, name, " ".join(tags), require_all=False):
            continue
        # avoid matching every sample on a short token like "box" extras; require a real word hit
        if not text_match(query, name, require_all=False):
            continue
        page = f"https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/{name}"
        rec = {
            "source": "khronos",
            "role": "reference",
            "id": name,
            "title": name,
            "author": "KhronosGroup",
            "author_url": "https://github.com/KhronosGroup/glTF-Sample-Assets",
            "license": "CC-BY",
            "license_label": (m.get("license") or "CC-BY"),
            "credit_required": True,
            "credit_line": credit_line(name, "KhronosGroup", page, "CC-BY"),
            "source_url": page,
            "downloadable": False,
            "download_needs_token": False,
            "face_count": 0,
            "vertex_count": None,
            "size_bytes": None,
            "has_materials": True,
            "part_count": None,
            "is_assembly": assembly_hint(name, " ".join(tags)),
            "staffpicked": False,
            "tags": list(tags),
            "description": "Khronos glTF sample (shape reference only)",
            "thumbnail": None,
        }
        rec["score"] = score_candidate(rec)
        out.append(rec)
        if len(out) >= limit:
            break
    return out


def ours_for(query: str) -> dict | None:
    lib_path = ROOT / "tools" / "product_library.json"
    products = {}
    if lib_path.exists():
        try:
            products = (json.loads(lib_path.read_text()).get("products") or {})
        except Exception as e:
            print(f"[finder] product_library.json unreadable: {e}", file=sys.stderr)
    key = PRODUCT_ALIASES.get(query.lower().strip())
    if not key:
        q = query.lower()
        for alias, k in PRODUCT_ALIASES.items():
            if alias in q:
                key = k
                break
    if not key or key not in products:
        return None
    rec = products[key]
    asset = ROOT / rec["asset"]
    return {
        "product": key,
        "asset": rec["asset"],
        "generator": rec["generator"],
        "parts": rec.get("parts") or [],
        "exists": asset.exists(),
        "role": "shipped",
        "note": "This is the Hidden Systems asset. Refresh it with the generator; do not replace it with a downloaded mesh.",
    }


def probe_url(url: str, timeout=18):
    try:
        raw, _hdrs = get(url, timeout=timeout)
        return {"ok": True, "status": 200, "bytes": len(raw)}
    except urllib.error.HTTPError as e:
        return {"ok": False, "status": e.code, "error": str(e.reason)}
    except Exception as e:
        return {"ok": False, "status": None, "error": str(e)[:220]}


def probe_sources() -> list[dict]:
    """Hit each catalog without a key and record whether it works."""
    rows = []
    checks = [
        ("sketchfab",
         "https://api.sketchfab.com/v3/search?type=models&q=test&count=1",
         "search works without a key; downloads need a token and are disabled — discovery / reference only"),
        ("polyhaven",
         "https://api.polyhaven.com/assets?t=models",
         "catalog works without a key; reference only"),
        ("nasa",
         "https://api.github.com/repos/nasa/NASA-3D-Resources/git/trees/master?recursive=1",
         "GitHub tree works without a key; raw files work except Git LFS; reference only"),
        ("wikimedia",
         "https://commons.wikimedia.org/w/api.php?action=query&format=json&list=search&srsearch=filetype:3d%20pencil&srlimit=1",
         "Commons API works without a key; file URLs are public; reference only"),
        ("khronos",
         "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/model-index.json",
         "sample catalog works without a key; not product-specific; reference only"),
        ("freecad_library",
         "https://raw.githubusercontent.com/FreeCAD/FreeCAD-library/master/README.md",
         "GitHub raw works without a key; CAD parts as dimension reference only"),
        ("bolts",
         "https://raw.githubusercontent.com/boltsparts/BOLTS/master/README.md",
         "README 404 on this path — skipped"),
        ("thingiverse_api",
         "https://api.thingiverse.com/search/things?q=pencil",
         "API returns 401 without a key — downloads skipped"),
        ("thingiverse_html",
         "https://www.thingiverse.com",
         "public HTML; file downloads typically need a login — not used as a source"),
        ("smithsonian",
         "https://api.si.edu/openaccess/api/v1.0/search?q=3d&rows=1",
         "keyless Open Access API 403 — skipped"),
    ]
    for name, url, notes in checks:
        hit = probe_url(url)
        row = {
            "source": name,
            "works_without_key": bool(hit.get("ok")),
            "status": hit.get("status"),
            "notes": notes,
        }
        if hit.get("error"):
            row["error"] = hit["error"]
        print(f"[finder] source {name}: {'ok' if row['works_without_key'] else 'no'}  status={row['status']}  {notes}",
              flush=True)
        rows.append(row)
    import shutil as _shutil
    missing = [b for b in ("freecad", "FreeCAD", "freecadcmd", "cadquery", "cq-cli") if not _shutil.which(b)]
    rows.append({
        "source": "step_conversion",
        "works_without_key": False,
        "status": None,
        "notes": "FreeCAD / cadquery not installed — no STEP conversion (" + ", ".join(missing) + " missing)",
    })
    return rows


def search_smithsonian(query: str, limit: int) -> list[dict]:
    """Smithsonian 3D / Open Access — recorded as unavailable if the public API 403s without a key."""
    for url in (
        "https://api.si.edu/openaccess/api/v1.0/search?" + urllib.parse.urlencode({"q": f"{query} 3d", "rows": 1}),
        "https://edan.si.edu/openaccess/api/v1.0/search?" + urllib.parse.urlencode({"q": query, "rows": 1}),
    ):
        try:
            get_json(url)
            # If a future keyless endpoint starts working, we would parse results here.
            print("[finder] smithsonian endpoint responded but result parsing is not wired (no models added)", file=sys.stderr)
            return []
        except Exception as e:
            last = e
    print(f"[finder] smithsonian skipped (no keyless API): {last}", file=sys.stderr)
    return []


def dest_dir(product: str, source: str, name: str) -> Path:
    return ROOT / "assets" / "models" / slugify(product) / source / slugify(name)


def pick_mesh(folder: Path) -> Path | None:
    found = []
    for ext in MESH_EXT:
        found.extend(sorted(folder.rglob(f"*{ext}")))
    return found[0] if found else None


def download_file(url: str, dest: Path, headers=None) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    raw, hdrs = get(url, headers=headers, timeout=120)
    length = hdrs.get("Content-Length")
    if length and int(length) > MAX_BYTES:
        raise RuntimeError(f"remote size {length} exceeds {MAX_BYTES}")
    if len(raw) > MAX_BYTES:
        raise RuntimeError(f"download {len(raw)} bytes exceeds {MAX_BYTES}")
    if raw.startswith(b"version https://git-lfs.github.com"):
        raise RuntimeError("Git LFS pointer (file not fetched)")
    dest.write_bytes(raw)
    return dest


def download_candidate(c: dict, product: str) -> dict:
    src = c["source"]
    folder = dest_dir(product, src, c.get("title") or c["id"])
    note = None
    main = None
    try:
        if src == "sketchfab":
            c["download"] = "skipped (reference-only; Sketchfab downloads need a token and are disabled)"
            return c
        elif src == "polyhaven":
            files = get_json(f"https://api.polyhaven.com/files/{c['id']}")
            g = (files.get("gltf") or {}).get("1k") or (files.get("gltf") or {}).get("2k") or {}
            g = g.get("gltf") or {}
            url = g.get("url")
            if not url:
                raise RuntimeError("no gltf/1k on Poly Haven")
            folder.mkdir(parents=True, exist_ok=True)
            main_name = Path(urllib.parse.urlparse(url).path).name or f"{c['id']}.gltf"
            main = download_file(url, folder / main_name)
            for rel, inc in (g.get("include") or {}).items():
                download_file(inc["url"], folder / rel)
        elif src in {"nasa", "wikimedia"}:
            url = c.get("download_url")
            if not url:
                raise RuntimeError("no download_url")
            name = Path(urllib.parse.urlparse(url).path).name or "model.bin"
            main = download_file(url, folder / name)
        else:
            raise RuntimeError(f"download not implemented for {src}")
        if main is None:
            raise RuntimeError("no mesh file in download")
        c["local_path"] = str(main.relative_to(ROOT))
        c["sha256"] = hashlib.sha256(main.read_bytes() if main.stat().st_size < 32_000_000 else b"").hexdigest() if main.stat().st_size < 32_000_000 else None
        c["download"] = "ok"
        c["score"] = score_candidate(c)
    except Exception as e:
        c["download"] = f"failed: {e}"
        note = str(e)
    if note:
        c.setdefault("download_error", note)
    return c


# ---------------------------------------------------------------------------
# Blender inspect (also: `python3 tools/model_finder.py inspect FILE`)
# ---------------------------------------------------------------------------
def _import_mesh(path: Path):
    import bpy
    ext = path.suffix.lower()
    fp = str(path)
    if ext in {".glb", ".gltf"}:
        bpy.ops.import_scene.gltf(filepath=fp)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=fp)
    elif ext == ".obj":
        try:
            bpy.ops.wm.obj_import(filepath=fp)
        except Exception:
            bpy.ops.import_scene.obj(filepath=fp)
    elif ext == ".stl":
        try:
            bpy.ops.wm.stl_import(filepath=fp)
        except Exception:
            bpy.ops.import_mesh.stl(filepath=fp)
    elif ext == ".usdz":
        try:
            bpy.ops.wm.usd_import(filepath=fp)
        except Exception as e:
            raise RuntimeError(f"USD/USDZ import failed: {e}") from e
    else:
        raise RuntimeError(f"unsupported mesh format: {ext}")


def inspect_file(path: str | Path) -> dict:
    path = Path(path).resolve()
    if not path.exists():
        raise FileNotFoundError(path)
    try:
        import bpy  # noqa: F401
    except ImportError:
        bpyenv = Path("/workspace/.bpyenv/bin/python")
        blender = Path(os.environ.get("BLENDER") or (Path.home() / "opt" / "blender-4.2.3-linux-x64" / "blender"))
        cmd = None
        if bpyenv.exists():
            cmd = [str(bpyenv), str(Path(__file__).resolve()), "inspect", str(path)]
        elif blender.exists():
            cmd = [str(blender), "-b", "-P", str(Path(__file__).resolve()), "--", "inspect", str(path)]
        else:
            raise RuntimeError("bpy not available and no blender binary found")
        import subprocess
        r = subprocess.run(cmd, capture_output=True, text=True)
        blob = r.stdout or ""
        i = blob.find("{")
        if i < 0:
            raise RuntimeError((r.stderr or r.stdout or "inspect failed")[-800])
        try:
            return json.JSONDecoder().raw_decode(blob[i:])[0]
        except json.JSONDecodeError as e:
            raise RuntimeError(f"inspect JSON parse failed: {e}\n{(r.stderr or '')[-400]}") from e

    import bpy
    from mathutils import Vector
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _import_mesh(path)
    objs = [o for o in bpy.data.objects if o.type == "MESH"]
    report = []
    total_faces = 0
    has_mat = False
    for o in objs:
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        xs, ys, zs = [v.x for v in bb], [v.y for v in bb], [v.z for v in bb]
        faces = len(o.data.polygons)
        verts = len(o.data.vertices)
        total_faces += faces
        mats = [m.name for m in o.data.materials if m]
        if mats:
            has_mat = True
        report.append({
            "name": o.name,
            "verts": verts,
            "faces": faces,
            "bbox_min": [round(min(xs), 5), round(min(ys), 5), round(min(zs), 5)],
            "bbox_max": [round(max(xs), 5), round(max(ys), 5), round(max(zs), 5)],
            "has_materials": bool(mats),
            "materials": mats,
        })
    return {
        "path": str(path),
        "object_count": len(objs),
        "objects": report,
        "total_faces": total_faces,
        "has_materials": has_mat,
        "separate_parts": len(objs),
    }


def find_models(query: str, limit=12, do_download=False, do_inspect=False) -> dict:
    print(f"[finder] query={query!r}  role=reference_lookup  (shipped assets come from tools/obj_*.py)")
    status = probe_sources()
    ours = ours_for(query)
    if ours:
        print(f"[finder] ours {ours['asset']}  generator={ours['generator']}  exists={ours['exists']}")
    cands = []
    cands += search_sketchfab(query, limit)
    cands += search_polyhaven(query, limit)
    cands += search_nasa(query, limit)
    cands += search_wikimedia(query, limit)
    cands += search_khronos(query, limit)
    if any(r["source"] == "smithsonian" and r.get("works_without_key") for r in status):
        cands += search_smithsonian(query, limit)
    else:
        print("[finder] smithsonian skipped (no keyless API)", file=sys.stderr)
    # de-dupe by source+id
    seen, uniq = set(), []
    for c in cands:
        k = (c["source"], c["id"])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(c)
    uniq.sort(key=lambda c: c.get("score") or 0, reverse=True)
    uniq = uniq[: max(limit, 8)]

    product = slugify(query)
    out_dir = ROOT / "assets" / "models" / product
    out_dir.mkdir(parents=True, exist_ok=True)

    for c in uniq:
        c.setdefault("role", "reference")
        if c.get("source") == "sketchfab":
            c["downloadable"] = False
            c["discovery_only"] = True

    downloaded = 0
    if do_download:
        print("[finder] --download caches a public reference mesh only; it is NOT the shipped asset", flush=True)
        for c in uniq:
            if c.get("source") == "sketchfab":
                c["download"] = "skipped (no-token policy; discovery / reference only)"
                continue
            if not c.get("downloadable"):
                continue
            if c.get("size_bytes") and c["size_bytes"] > MAX_BYTES:
                c["download"] = "skipped (>200MB)"
                continue
            print(f"[finder] reference-cache {c['source']}:{c['title'][:60]}", flush=True)
            download_candidate(c, query)
            if c.get("download") == "ok":
                downloaded += 1
                c["note"] = "Cached as a shape/dimension reference only — not the shipped Hidden Systems asset."

    inspected = 0
    if do_inspect:
        for c in uniq:
            lp = c.get("local_path")
            if not lp:
                continue
            try:
                info = inspect_file(ROOT / lp)
                c["inspect"] = info
                c["part_count"] = info.get("object_count")
                c["has_materials"] = info.get("has_materials") or c.get("has_materials")
                if info.get("total_faces"):
                    c["face_count"] = info["total_faces"]
                if (info.get("object_count") or 0) >= 3:
                    c["is_assembly"] = True
                c["score"] = score_candidate(c)
                inspected += 1
                print(f"[finder] inspect {lp}: {info.get('object_count')} objects, {info.get('total_faces')} faces")
            except Exception as e:
                c["inspect_error"] = str(e)
                print(f"[finder] inspect failed {lp}: {e}", file=sys.stderr)

    uniq.sort(key=lambda c: c.get("score") or 0, reverse=True)
    payload = {
        "policy": "External hits are shape/dimension references. The shipped asset is generated by our parametric library.",
        "query": query,
        "product": product,
        "generated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "ours": ours,
        "source_status": status,
        "sources_searched": ["sketchfab", "polyhaven", "nasa", "wikimedia", "khronos"],
        "license_filter": ["CC0", "CC-BY", "Public Domain"],
        "rejected": ["CC-BY-NC", "CC-BY-ND", "CC-BY-SA", "editorial", "Sketchfab Standard"],
        "download_limit_bytes": MAX_BYTES,
        "downloaded": downloaded,
        "inspected": inspected,
        "candidates": uniq,
    }
    out_path = out_dir / "candidates.json"
    out_path.write_text(json.dumps(payload, indent=2))
    print(f"[finder] {len(uniq)} reference candidates -> {out_path}")
    if ours:
        print(f"  shipped: {ours['asset']}  ({ours['generator']})")
    for i, c in enumerate(uniq[:8], 1):
        print(f"  {i:2d}. {c['score']:5.1f}  {c['license']:14s}  {c['source']:10s}  {c['title'][:56]}")
        print(f"      {c['source_url']}")
    return payload


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    if argv and argv[0] == "inspect":
        info = inspect_file(argv[1])
        print(json.dumps(info, indent=2))
        return 0
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("query", help='product query, e.g. "ballpoint pen"')
    ap.add_argument("--limit", type=int, default=12)
    ap.add_argument("--download", action="store_true", help="cache a public reference mesh (not the shipped asset); Sketchfab is never fetched")
    ap.add_argument("--inspect", action="store_true", help="import downloaded meshes in Blender and recount parts")
    args = ap.parse_args(argv)
    find_models(args.query, limit=args.limit, do_download=args.download, do_inspect=args.inspect)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
