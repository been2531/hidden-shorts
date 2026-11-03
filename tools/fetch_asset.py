"""Download a 3D asset for shotlib props and record its licence in assets/3d/LICENSES.csv (one row per asset).
  python3 tools/fetch_asset.py polyhaven <asset_id> [--res 1k]         # CC0, via the public Poly Haven API (one asset per call; no bulk scraping)
  python3 tools/fetch_asset.py url <https://...zip|.glb> --name NAME --license CC0 --source-page URL [--author A]
    e.g. Kenney packs (CC0) or Quaternius (Quaternius Asset License: OK in videos, never redistribute raw files -> assets/3d is gitignored)
Files land in assets/3d/<source>/<name>/ ; load in a template with kit.loadGLTF('assets/3d/<source>/<name>/<file>.gltf|glb')."""
import argparse, csv, hashlib, io, json, sys, urllib.request, zipfile
from datetime import date
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; A3 = ROOT / "assets" / "3d"; LEDGER = A3 / "LICENSES.csv"
UA = {"User-Agent": "amp-pipeline/0.1 (single-asset fetch)"}
ALLOWED = {"CC0", "CC-BY-4.0", "QAL-1.0"}   # CC-BY needs on-screen/description credit -> recorded in 'credit'

def get(url): return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()

def ledger(row):
    A3.mkdir(parents=True, exist_ok=True); new = not LEDGER.exists()
    with LEDGER.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "source", "name", "license", "author", "credit_required", "source_page", "download_url", "local_path", "sha256"])
        if new: w.writeheader()
        w.writerow(row)

def polyhaven(aid, res):
    info = json.loads(get(f"https://api.polyhaven.com/info/{aid}")); files = json.loads(get(f"https://api.polyhaven.com/files/{aid}"))
    g = files["gltf"][res]["gltf"]; out = A3 / "polyhaven" / aid; out.mkdir(parents=True, exist_ok=True); h = hashlib.sha256()
    main = get(g["url"]); (out / Path(g["url"]).name).write_bytes(main); h.update(main)
    for rel, inc in g.get("include", {}).items():
        b = get(inc["url"]); p = out / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b); h.update(b)
    ledger({"date": date.today().isoformat(), "source": "polyhaven", "name": aid, "license": "CC0", "author": ";".join(info.get("authors", {}).keys()), "credit_required": "no",
            "source_page": f"https://polyhaven.com/a/{aid}", "download_url": g["url"], "local_path": str((out / Path(g['url']).name).relative_to(ROOT)), "sha256": h.hexdigest()})
    return out / Path(g["url"]).name

def from_url(url, name, lic, page, author):
    if lic not in ALLOWED: sys.exit(f"licence {lic} not in {ALLOWED} - check it is commercial-OK first")
    b = get(url); out = A3 / "external" / name; out.mkdir(parents=True, exist_ok=True)
    if url.lower().endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(b)) as z: z.extractall(out)
        main = next(iter(sorted(out.rglob("*.glb")) + sorted(out.rglob("*.gltf"))), out)
    else: main = out / Path(url).name; main.write_bytes(b)
    ledger({"date": date.today().isoformat(), "source": "external", "name": name, "license": lic, "author": author or "", "credit_required": "yes" if lic == "CC-BY-4.0" else "no",
            "source_page": page, "download_url": url, "local_path": str(Path(main).relative_to(ROOT)), "sha256": hashlib.sha256(b).hexdigest()})
    return main

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("kind", choices=["polyhaven", "url"]); ap.add_argument("ref")
    ap.add_argument("--res", default="1k"); ap.add_argument("--name"); ap.add_argument("--license"); ap.add_argument("--source-page"); ap.add_argument("--author")
    a = ap.parse_args()
    p = polyhaven(a.ref, a.res) if a.kind == "polyhaven" else from_url(a.ref, a.name, a.license, a.source_page, a.author)
    print(json.dumps({"ok": True, "path": str(p), "ledger": str(LEDGER)}))
