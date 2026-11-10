#!/usr/bin/env python3
"""Download a third-party 3D model, record its licence, inspect it, and render a contact still.

Hidden Systems may reuse a mesh when the licence is CC0 or CC-BY (credit CC-BY
authors in the YouTube description). Public-domain and Quaternius QAL-1.0
(video OK, do not redistribute the raw files) are also accepted. No API keys
or account tokens are used.

  python3 tools/import_model.py https://example.com/model.glb \\
      --name padlock_ref --license CC0 --source-page URL --author NAME

  python3 tools/import_model.py polyhaven vintage_pocket_watch --res 1k
  python3 tools/import_model.py printables 975759
  python3 tools/import_model.py inspect assets/third_party/vintage_pocket_watch

Files land in assets/third_party/<name>/ (gitignored binaries). The ledger is
assets/third_party/LICENSES.json. A four-view contact still is written next
to the mesh. Scale/orientation are recorded in normalize.json and applied
when the still is rendered (glTF Y-up → Z-up, sit on z=0, longest axis = 1).
"""
from __future__ import annotations

import argparse, hashlib, io, json, os, re, struct, subprocess, sys, zipfile
import urllib.error, urllib.parse, urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "assets" / "third_party"
LEDGER = CACHE / "LICENSES.json"
UA = {"User-Agent": "hidden-systems-import-model/0.1 (amp-pipeline; commercial-reuse)"}
SEOUL = ZoneInfo("Asia/Seoul")
MAX_BYTES = 200 * 1024 * 1024
MESH_EXT = (".glb", ".gltf", ".obj", ".stl")
ALLOWED = {
    "CC0": "CC0",
    "CC0-1.0": "CC0",
    "CC-BY": "CC-BY",
    "CC-BY-4.0": "CC-BY",
    "CC-BY-3.0": "CC-BY",
    "CC BY": "CC-BY",
    "CC BY 4.0": "CC-BY",
    "PUBLIC DOMAIN": "Public Domain",
    "PD": "Public Domain",
    "QAL-1.0": "QAL-1.0",
}


def now_kst() -> str:
    return datetime.now(SEOUL).isoformat(timespec="seconds")


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", (text or "").lower()).strip("_")
    return s[:80] or "model"


def classify_license(raw: str) -> str:
    key = (raw or "").strip()
    if key in ALLOWED:
        return ALLOWED[key]
    up = key.upper().replace("_", "-")
    if up in ALLOWED:
        return ALLOWED[up]
    compact = re.sub(r"\s+", " ", key).upper()
    if compact in ALLOWED:
        return ALLOWED[compact]
    sys.exit(f"licence {raw!r} is not in {sorted(set(ALLOWED.values()))} — check commercial YouTube use first")


def credit_required(lic: str) -> bool:
    return lic == "CC-BY"


def credit_line(title, author, url, lic) -> str:
    who = author or "unknown"
    if lic == "CC-BY":
        return f'"{title}" by {who} ({url}) is licensed under CC-BY. Credit this in the YouTube description.'
    if lic == "QAL-1.0":
        return f'"{title}" by {who} ({url}) — Quaternius Asset License: OK in a finished video, do not redistribute the raw files.'
    if lic == "Public Domain":
        return f'"{title}" by {who} ({url}) — public domain (credit recommended).'
    return f'"{title}" by {who} ({url}) — {lic}.'


def get(url: str, timeout=90, headers=None) -> tuple[bytes, dict]:
    h = dict(UA)
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            sys.exit(f"download exceeded {MAX_BYTES} bytes: {url}")
        return data, dict(r.headers)


def get_json(url: str, timeout=60, headers=None):
    raw, _ = get(url, timeout=timeout, headers=headers)
    return json.loads(raw.decode("utf-8", "replace"))


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_ledger() -> dict:
    if LEDGER.exists():
        return json.loads(LEDGER.read_text())
    return {
        "policy": (
            "Third-party meshes may be reused in Hidden Systems videos when the "
            "licence is CC0 or CC-BY (credit CC-BY in the YouTube description). "
            "Public domain and Quaternius QAL-1.0 (video OK, do not redistribute raw files) "
            "are also accepted. Recorded on download. No API keys are stored here."
        ),
        "assets": [],
    }


def save_ledger(doc: dict) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text(json.dumps(doc, indent=2) + "\n")


def append_ledger(row: dict) -> None:
    doc = load_ledger()
    assets = doc.setdefault("assets", [])
    assets[:] = [a for a in assets if a.get("name") != row.get("name") or a.get("local_path") != row.get("local_path")]
    assets.append(row)
    save_ledger(doc)


def write_bytes(path: Path, data: bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


# ---------- inspect ----------

def inspect_stl(path: Path) -> dict:
    data = path.read_bytes()
    rec = {"path": str(path.relative_to(ROOT)), "format": "stl", "meshes": [path.stem]}
    if data[:5].lower() == b"solid" and b"\x00" not in data[:80]:
        # ASCII
        faces = len(re.findall(br"^facet\s+normal", data, re.I | re.M))
        rec.update({"encoding": "ascii", "triangle_count": faces, "bytes": len(data)})
        return rec
    if len(data) >= 84:
        n = struct.unpack_from("<I", data, 80)[0]
        rec.update({"encoding": "binary", "triangle_count": n, "bytes": len(data)})
        return rec
    rec.update({"encoding": "unknown", "bytes": len(data)})
    return rec


def inspect_obj(path: Path) -> dict:
    text = path.read_text("utf-8", "replace")
    objects = [m.group(1).strip() for m in re.finditer(r"^o\s+(.+)$", text, re.M)]
    groups = [m.group(1).strip() for m in re.finditer(r"^g\s+(.+)$", text, re.M)]
    verts = len(re.findall(r"^v\s+", text, re.M))
    faces = len(re.findall(r"^f\s+", text, re.M))
    mtls = [m.group(1).strip() for m in re.finditer(r"^mtllib\s+(.+)$", text, re.M)]
    return {
        "path": str(path.relative_to(ROOT)),
        "format": "obj",
        "bytes": path.stat().st_size,
        "vertex_count": verts,
        "face_count": faces,
        "objects": objects,
        "groups": groups,
        "meshes": objects or groups or [path.stem],
        "mtllib": mtls,
        "parts_separated": len(objects or groups) > 1,
    }


def _parse_gltf_json(doc: dict, path: Path) -> dict:
    meshes = []
    for i, m in enumerate(doc.get("meshes") or []):
        prims = m.get("primitives") or []
        meshes.append({
            "index": i,
            "name": m.get("name") or f"mesh_{i}",
            "primitive_count": len(prims),
            "material_indices": [p.get("material") for p in prims if "material" in p],
        })
    nodes = []
    for i, n in enumerate(doc.get("nodes") or []):
        nodes.append({
            "index": i,
            "name": n.get("name") or f"node_{i}",
            "mesh": n.get("mesh"),
            "children": n.get("children") or [],
        })
    mats = [m.get("name") or f"mat_{i}" for i, m in enumerate(doc.get("materials") or [])]
    scenes = doc.get("scenes") or []
    return {
        "path": str(path.relative_to(ROOT)),
        "format": "gltf" if path.suffix.lower() == ".gltf" else "glb",
        "bytes": path.stat().st_size,
        "asset": (doc.get("asset") or {}),
        "mesh_count": len(meshes),
        "node_count": len(nodes),
        "material_count": len(mats),
        "materials": mats,
        "meshes": [m["name"] for m in meshes] or [path.stem],
        "mesh_detail": meshes,
        "nodes": nodes,
        "scenes": [s.get("name") for s in scenes],
        "parts_separated": len(meshes) > 1 or sum(1 for n in nodes if n.get("mesh") is not None) > 1,
        "has_textures": bool(doc.get("images") or doc.get("textures")),
    }


def inspect_gltf(path: Path) -> dict:
    doc = json.loads(path.read_text("utf-8", "replace"))
    rec = _parse_gltf_json(doc, path)
    rec["buffers"] = [b.get("uri") for b in (doc.get("buffers") or [])]
    rec["images"] = [im.get("uri") for im in (doc.get("images") or [])]
    return rec


def inspect_glb(path: Path) -> dict:
    data = path.read_bytes()
    if data[:4] != b"glTF":
        sys.exit(f"not a GLB: {path}")
    # header: magic, version, length; then JSON chunk
    _ver, length = struct.unpack_from("<II", data, 4)
    offset = 12
    doc = {}
    while offset + 8 <= len(data):
        chunk_len, chunk_type = struct.unpack_from("<I4s", data, offset)
        offset += 8
        chunk = data[offset:offset + chunk_len]
        offset += chunk_len
        if chunk_type == b"JSON":
            doc = json.loads(chunk.decode("utf-8").rstrip("\x00"))
            break
    rec = _parse_gltf_json(doc, path)
    rec["glb_bytes"] = length
    return rec


def inspect_path(path: Path) -> dict:
    suffix = path.suffix.lower()
    if suffix == ".stl":
        return inspect_stl(path)
    if suffix == ".obj":
        return inspect_obj(path)
    if suffix == ".gltf":
        return inspect_gltf(path)
    if suffix == ".glb":
        return inspect_glb(path)
    sys.exit(f"cannot inspect {path}")


def inspect_dir(folder: Path) -> dict:
    files = []
    for ext in MESH_EXT:
        files.extend(sorted(folder.rglob(f"*{ext}")))
    # skip nested originals duplicates if we also have a top-level file; keep all
    details = [inspect_path(p) for p in files]
    mesh_names = []
    for d in details:
        mesh_names.extend(d.get("meshes") or [])
    return {
        "folder": str(folder.relative_to(ROOT)),
        "file_count": len(details),
        "files": details,
        "meshes": mesh_names,
        "parts_separated": len(details) > 1 or any(d.get("parts_separated") for d in details),
        "formats": sorted({d["format"] for d in details}),
    }


def guess_y_up(inspect: dict) -> bool:
    fmts = inspect.get("formats") or [inspect.get("format")]
    return any(f in ("glb", "gltf", "obj") for f in fmts)


def write_normalize(folder: Path, inspect: dict, size: float = 1.0) -> dict:
    rec = {
        "size": size,
        "y_up": guess_y_up(inspect),
        "center": "xy_sit_z0",
        "note": "Applied at preview/render time (shotlib/templates/import_preview.js). glTF Y-up is rotated +90° about X into the pipeline's Z-up world; the mesh is centred in XY and sat on z=0; the longest axis is scaled to `size`.",
    }
    (folder / "normalize.json").write_text(json.dumps(rec, indent=2) + "\n")
    (folder / "inspect.json").write_text(json.dumps(inspect, indent=2) + "\n")
    return rec


# ---------- download helpers ----------

def dest_dir(name: str) -> Path:
    d = CACHE / slugify(name)
    d.mkdir(parents=True, exist_ok=True)
    return d


def extract_zip(data: bytes, folder: Path) -> list[Path]:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        z.extractall(folder)
    found = []
    for ext in MESH_EXT:
        found.extend(sorted(folder.rglob(f"*{ext}")))
    return found


def download_direct(url: str, folder: Path, filename: str | None = None) -> list[Path]:
    data, hdrs = get(url)
    name = filename or Path(urllib.parse.urlparse(url).path).name or "model.bin"
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name)
    ctype = (hdrs.get("Content-Type") or "").lower()
    if name.lower().endswith(".zip") or "zip" in ctype:
        paths = extract_zip(data, folder / "unzipped")
        write_bytes(folder / name, data) if len(data) < 20 * 1024 * 1024 else None
        return paths or [folder]
    path = write_bytes(folder / name, data)
    return [path]


def fetch_polyhaven(asset_id: str, res: str) -> tuple[Path, dict]:
    info = get_json(f"https://api.polyhaven.com/info/{asset_id}")
    files = get_json(f"https://api.polyhaven.com/files/{asset_id}")
    gltf = (files.get("gltf") or {}).get(res)
    if not gltf or "gltf" not in gltf:
        available = list((files.get("gltf") or {}).keys())
        sys.exit(f"polyhaven {asset_id} has no gltf/{res} (available: {available})")
    g = gltf["gltf"]
    title = info.get("name") or asset_id
    authors = info.get("authors") or {}
    author = ", ".join(authors.keys()) if isinstance(authors, dict) else str(authors or "")
    folder = dest_dir(asset_id)
    main_name = Path(urllib.parse.urlparse(g["url"]).path).name
    data, _ = get(g["url"])
    main = write_bytes(folder / main_name, data)
    digest = hashlib.sha256(data)
    includes = []
    for rel, inc in (g.get("include") or {}).items():
        b, _ = get(inc["url"])
        write_bytes(folder / rel, b)
        digest.update(b)
        includes.append({"path": rel, "bytes": len(b), "url": inc["url"]})
    meta = {
        "source": "polyhaven",
        "name": asset_id,
        "title": title,
        "author": author,
        "license": "CC0",
        "source_page": f"https://polyhaven.com/a/{asset_id}",
        "download_url": g["url"],
        "local_path": str(main.relative_to(ROOT)),
        "sha256": digest.hexdigest(),
        "bytes": sum(p.stat().st_size for p in folder.rglob("*") if p.is_file()),
        "resolution": res,
        "includes": includes,
        "polycount": info.get("polycount"),
    }
    return folder, meta


def gql_printables(query: str, variables: dict | None = None) -> dict:
    payload = json.dumps({"query": query, "variables": variables or {}}).encode()
    h = dict(UA)
    h.update({"Content-Type": "application/json", "Accept": "application/json"})
    req = urllib.request.Request("https://api.printables.com/graphql/", data=payload, headers=h, method="POST")
    with urllib.request.urlopen(req, timeout=40) as r:
        data = json.loads(r.read())
    if data.get("errors"):
        sys.exit(f"printables GraphQL error: {data['errors']}")
    return data.get("data") or {}


def fetch_printables(print_id: str) -> tuple[Path, dict]:
    data = gql_printables(
        """query($id: ID!) {
          print(id: $id) {
            id name slug summary
            license { id name abbreviation }
            user { handle }
            stls { id name fileSize }
          }
        }""",
        {"id": str(print_id)},
    )
    rec = data.get("print")
    if not rec:
        sys.exit(f"printables print {print_id} not found")
    abbr = (rec.get("license") or {}).get("abbreviation") or ""
    lic = classify_license(abbr)
    title = rec.get("name") or str(print_id)
    author = (rec.get("user") or {}).get("handle") or ""
    page = f"https://www.printables.com/model/{rec['id']}-{rec.get('slug') or ''}"
    folder = dest_dir(f"printables_{rec['id']}_{slugify(title)}")
    stls = rec.get("stls") or []
    if not stls:
        sys.exit(f"printables {print_id} has no STL files")
    paths, digest = [], hashlib.sha256()
    first_url = None
    for stl in stls:
        ext = Path(stl["name"]).suffix.lower()
        # only store mesh types the renderer can load; skip .3mf/.step/.blend
        if ext not in MESH_EXT and ext != ".stl":
            continue
        dl = gql_printables(
            """mutation($id: ID!, $printId: ID!) {
              getDownloadLink(id: $id, printId: $printId, source: model_detail, fileType: stl) {
                ok output { link }
              }
            }""",
            {"id": str(stl["id"]), "printId": str(rec["id"])},
        )
        link = (((dl.get("getDownloadLink") or {}).get("output") or {}).get("link"))
        if not link:
            print(f"[import] skip {stl['name']}: no download link", file=sys.stderr)
            continue
        if first_url is None:
            first_url = link
        body, _ = get(link)
        fname = re.sub(r"[^A-Za-z0-9._-]", "_", stl["name"])
        p = write_bytes(folder / fname, body)
        digest.update(body)
        paths.append(p)
        print(f"[import] printables {fname} {len(body)} bytes", flush=True)
    if not paths:
        sys.exit(f"printables {print_id}: downloaded no mesh files")
    meta = {
        "source": "printables",
        "name": folder.name,
        "title": title,
        "author": author,
        "license": lic,
        "source_page": page,
        "download_url": first_url,
        "local_path": str(paths[0].relative_to(ROOT)),
        "sha256": digest.hexdigest(),
        "bytes": sum(p.stat().st_size for p in paths),
        "stl_files": [p.name for p in paths],
        "summary": (rec.get("summary") or "")[:400],
    }
    return folder, meta


# ---------- render ----------

def mesh_files(folder: Path) -> list[Path]:
    files = []
    for ext in MESH_EXT:
        files.extend(sorted(p for p in folder.rglob(f"*{ext}") if p.is_file()))
    # prefer not to pick the zip's deep copies twice — unique by name+size
    seen, out = set(), []
    for p in files:
        key = (p.name.lower(), p.stat().st_size)
        if key in seen:
            continue
        seen.add(key)
        out.append(p)
    return out


def render_contact(folder: Path, inspect: dict, normalize: dict, width=384, height=384) -> Path | None:
    files = mesh_files(folder)
    if not files:
        print("[import] no mesh files to render", file=sys.stderr)
        return None
    # cap to 24 parts so a 14-STL lock still previews; skip a combined 'complete' if parts exist
    parts = files
    if len(parts) > 24:
        parts = parts[:24]
    job_dir = folder / "_preview"
    if job_dir.exists():
        import shutil
        shutil.rmtree(job_dir)
    job_dir.mkdir(parents=True, exist_ok=True)
    out_frames = job_dir / "frames"
    params = {
        "files": [{"path": str(p.relative_to(ROOT)), "format": p.suffix.lower().lstrip("."), "name": p.stem} for p in parts],
        "y_up": bool(normalize.get("y_up")),
        "size": float(normalize.get("size") or 1),
        "explode": 0.35 if inspect.get("parts_separated") and len(parts) > 1 else 0,
        "floor": [0.28, 0.28, 0.27],
        "bg": [0.18, 0.18, 0.20],
        "env": 0.35,
        "sun": 1.15,
        "dist": 1.65,
        "stage": {"bloom": None, "exposure": 0.75},
    }
    job = {
        "template": "import_preview",
        "params": params,
        "width": width,
        "height": height,
        "fps": 30,
        "seconds": 4 / 30,
        "out": str(out_frames),
        "quality": 0.9,
    }
    jobs_path = job_dir / "jobs.json"
    jobs_path.write_text(json.dumps([job], indent=2))
    env = os.environ.copy()
    cmd = ["nice", "-n", "19", "node", "runner.mjs", str(jobs_path)]
    print(f"[import] render contact still ({len(parts)} file(s))…", flush=True)
    proc = subprocess.run(cmd, cwd=ROOT / "shotlib", capture_output=True, text=True)
    if proc.returncode != 0:
        print(proc.stdout[-2000:], file=sys.stderr)
        print(proc.stderr[-2000:], file=sys.stderr)
        print(f"[import] render failed (exit {proc.returncode}) — inspect.json was still written", file=sys.stderr)
        return None
    frames = sorted(out_frames.glob("*.jpg"))
    if not frames:
        print("[import] render produced no frames", file=sys.stderr)
        return None
    from PIL import Image, ImageDraw, ImageFont
    ims = [Image.open(f).convert("RGB") for f in frames]
    labels = ["front", "side", "3/4", "top"]
    pad, cap = 8, 22
    w, h = ims[0].size
    cols = len(ims)
    sheet = Image.new("RGB", (cols * w + (cols + 1) * pad, h + cap + pad * 2), (30, 30, 28))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
    except Exception:
        font = ImageFont.load_default()
    for i, im in enumerate(ims):
        x = pad + i * (w + pad)
        sheet.paste(im, (x, pad + cap))
        draw.text((x + 6, 4), labels[i] if i < len(labels) else f"v{i}", fill=(230, 230, 225), font=font)
    still = folder / "contact_sheet.jpg"
    sheet.save(still, quality=88)
    print(f"[import] wrote {still}", flush=True)
    return still


# ---------- CLI ----------

def parse_ref(kind: str | None, ref: str) -> tuple[str, str]:
    """Return (kind, ref) from a URL or bare id."""
    if kind:
        return kind, ref
    low = ref.lower()
    if low.startswith("polyhaven:") or re.fullmatch(r"[a-z0-9_]+", ref) and "polyhaven" in (kind or ""):
        return "polyhaven", ref.split(":", 1)[-1]
    if "polyhaven.com/a/" in low:
        return "polyhaven", ref.rstrip("/").split("/a/")[-1].split("?")[0]
    if "printables.com/model/" in low:
        mid = ref.split("/model/", 1)[-1]
        pid = re.match(r"(\d+)", mid)
        if not pid:
            sys.exit(f"could not parse printables id from {ref}")
        return "printables", pid.group(1)
    if low.startswith("printables:"):
        return "printables", ref.split(":", 1)[-1]
    if low.startswith("http://") or low.startswith("https://"):
        return "url", ref
    return "url", ref


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", nargs="?", help="polyhaven | printables | url | inspect  (optional if the ref is a URL)")
    ap.add_argument("ref", help="asset id, printables id, URL, or folder to inspect")
    ap.add_argument("--name", help="folder name under assets/third_party/ (default: slug of the title or id)")
    ap.add_argument("--license", help="required for a raw URL (CC0, CC-BY, Public Domain, QAL-1.0)")
    ap.add_argument("--source-page", dest="source_page")
    ap.add_argument("--author")
    ap.add_argument("--title")
    ap.add_argument("--res", default="1k", help="Poly Haven resolution (default 1k)")
    ap.add_argument("--size", type=float, default=1.0, help="normalized longest axis (default 1)")
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--width", type=int, default=384)
    ap.add_argument("--height", type=int, default=384)
    args = ap.parse_args(argv)

    if args.kind == "inspect" or (args.kind is None and Path(args.ref).exists()):
        target = Path(args.ref)
        if not target.is_absolute():
            target = (ROOT / target) if not target.exists() else target
        inspect = inspect_dir(target) if target.is_dir() else inspect_path(target)
        print(json.dumps(inspect, indent=2))
        return 0

    # allow `import_model.py polyhaven vintage_pocket_watch`
    kind, ref = args.kind, args.ref
    if kind not in {"polyhaven", "printables", "url", "inspect", None}:
        # first positional was actually a URL or 'polyhaven' typo; treat kind as ref if it looks like a URL
        if str(kind).startswith("http") or "polyhaven.com" in str(kind) or "printables.com" in str(kind):
            ref = kind
            kind = None
        else:
            # `python3 tools/import_model.py polyhaven vintage_pocket_watch` — kind is valid
            pass
    kind, ref = parse_ref(kind, ref)

    if kind == "polyhaven":
        folder, meta = fetch_polyhaven(ref, args.res)
    elif kind == "printables":
        folder, meta = fetch_printables(ref)
    elif kind == "url":
        if not args.license or not args.source_page:
            sys.exit("a raw URL needs --license and --source-page")
        lic = classify_license(args.license)
        name = args.name or slugify(Path(urllib.parse.urlparse(ref).path).stem)
        folder = dest_dir(name)
        paths = download_direct(ref, folder)
        data = (folder / paths[0].name).read_bytes() if paths and paths[0].is_file() else b""
        meta = {
            "source": "url",
            "name": folder.name,
            "title": args.title or name,
            "author": args.author or "",
            "license": lic,
            "source_page": args.source_page,
            "download_url": ref,
            "local_path": str((paths[0] if paths else folder).relative_to(ROOT)),
            "sha256": sha256(data) if data else "",
            "bytes": sum(p.stat().st_size for p in folder.rglob("*") if p.is_file()),
        }
    else:
        sys.exit(f"unknown kind {kind}")

    if args.name and slugify(args.name) != folder.name:
        # already created under a source-derived name; leave it, record requested name
        meta["requested_name"] = args.name

    lic = classify_license(meta["license"])
    meta["license"] = lic
    meta["credit_required"] = credit_required(lic)
    meta["credit_line"] = credit_line(meta.get("title") or meta["name"], meta.get("author"), meta.get("source_page"), lic)
    meta["downloaded_at"] = now_kst()
    meta["timezone"] = "Asia/Seoul"

    inspect = inspect_dir(folder)
    normalize = write_normalize(folder, inspect, size=args.size)
    still = None if args.no_render else render_contact(folder, inspect, normalize, args.width, args.height)

    ledger_row = {
        "name": meta["name"],
        "title": meta.get("title"),
        "source": meta.get("source"),
        "license": lic,
        "author": meta.get("author") or args.author or "",
        "credit_required": meta["credit_required"],
        "credit_line": meta["credit_line"],
        "source_page": meta.get("source_page"),
        "download_url": meta.get("download_url"),
        "local_path": meta.get("local_path"),
        "sha256": meta.get("sha256"),
        "bytes": meta.get("bytes"),
        "downloaded_at": meta["downloaded_at"],
        "parts_separated": inspect.get("parts_separated"),
        "mesh_count": len(inspect.get("meshes") or []),
        "formats": inspect.get("formats"),
        "contact_still": str(still.relative_to(ROOT)) if still else None,
    }
    append_ledger(ledger_row)
    print(json.dumps({
        "ok": True,
        "folder": str(folder.relative_to(ROOT)),
        "ledger": str(LEDGER.relative_to(ROOT)),
        "license": lic,
        "credit_line": meta["credit_line"],
        "inspect": {
            "file_count": inspect.get("file_count"),
            "meshes": inspect.get("meshes"),
            "parts_separated": inspect.get("parts_separated"),
            "formats": inspect.get("formats"),
        },
        "normalize": normalize,
        "contact_still": ledger_row["contact_still"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
