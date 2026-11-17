"""Module 1 - Asset Normalizer.

Loads a CC0 / CC-BY glTF or GLB (no decode of vertex buffers: glTF requires
min/max on every POSITION accessor, so per-mesh bounds come straight from the
JSON), and writes a normalized per-part bbox index the camera module and the
Three.js template share:

  * axis: source up/front (+Y/+Z for glTF) -> world +Z up, front faces -Y
    (the camera's home side), same as shotlib's Z-up stage
  * origin: union bbox centred at (0, 0, 0)
  * scale: longest side -> 1.0 scene unit (``unit_mm`` records real size)
  * parts: one entry per mesh node (name, normalized bbox, centre, size)
  * house materials: per-part preset name (resolved in the template)
  * license/credit: copied into the index and the story spec

    python3 -m explainer.asset_normalizer assets/3d/polyhaven/ceiling_fan/ceiling_fan_1k.gltf \
        --license CC0 --author "Ulan Cabanilla" --source https://polyhaven.com/a/ceiling_fan \
        --real-mm 1463
"""
from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OK_LICENSES = {"CC0", "CC0-1.0", "CC-BY", "CC-BY-4.0", "CC-BY-3.0", "Public Domain", "internal-procedural"}

# source axis label -> unit vector
_AX = {"+X": (1, 0, 0), "-X": (-1, 0, 0), "+Y": (0, 1, 0), "-Y": (0, -1, 0), "+Z": (0, 0, 1), "-Z": (0, 0, -1)}


def _buffers(path: Path, g: dict) -> list[bytes]:
    """Raw bytes for every glTF buffer (GLB BIN chunk or external .bin uri)."""
    path = Path(path)
    raw = path.read_bytes()
    bin_chunk = b""
    if raw[:4] == b"glTF":
        _, _, total = struct.unpack_from("<III", raw, 0)
        off = 12
        while off < total:
            clen, ctype = struct.unpack_from("<II", raw, off)
            if ctype == 0x004E4942:
                bin_chunk = raw[off + 8: off + 8 + clen]
            off += 8 + clen
    out = []
    for b in g.get("buffers") or []:
        uri = b.get("uri")
        if uri is None:
            out.append(bin_chunk)
        elif uri.startswith("data:"):
            import base64
            out.append(base64.b64decode(uri.split(",", 1)[1]))
        else:
            out.append((path.parent / uri).read_bytes())
    return out


def positions(g: dict, bufs: list[bytes], acc_i: int) -> np.ndarray | None:
    """float32 VEC3 POSITION accessor -> (n, 3); None if quantized/sparse/compressed."""
    acc = g["accessors"][acc_i]
    if acc.get("componentType") != 5126 or acc.get("type") != "VEC3" or "bufferView" not in acc:
        return None
    bv = g["bufferViews"][acc["bufferView"]]
    data = bufs[bv["buffer"]]
    start = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride") or 12
    n = acc["count"]
    arr = np.frombuffer(data, dtype=np.uint8, count=stride * (n - 1) + 12, offset=start)
    pts = np.lib.stride_tricks.as_strided(arr, shape=(n, 12), strides=(stride, 1)).copy().view("<f4").reshape(n, 3)
    return pts.astype(float)


def hull_sample(pts: np.ndarray, k: int = 192, seed: int = 5) -> np.ndarray:
    """Small silhouette sample: per-axis extremes + extremes along 13 directions + random rest."""
    if len(pts) <= k:
        return pts
    dirs = [np.array(d, float) for d in ((1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 0), (1, -1, 0), (1, 0, 1),
                                         (1, 0, -1), (0, 1, 1), (0, 1, -1), (1, 1, 1), (1, 1, -1), (1, -1, 1), (-1, 1, 1))]
    for a in np.linspace(0, np.pi, 12, endpoint=False):  # dense ring in the horizontal plane
        dirs.append(np.array([np.cos(a), np.sin(a), 0.0]))
    pick = set()
    for d in dirs:
        proj = pts @ d
        pick.add(int(proj.argmax()))
        pick.add(int(proj.argmin()))
    rng = np.random.default_rng(seed)
    rest = rng.choice(len(pts), size=max(0, k - len(pick)), replace=False)
    pick.update(int(i) for i in rest)
    return pts[sorted(pick)]


def read_gltf_json(path: Path) -> dict:
    path = Path(path)
    raw = path.read_bytes()
    if raw[:4] == b"glTF":
        _, _, total = struct.unpack_from("<III", raw, 0)
        off = 12
        while off < total:
            clen, ctype = struct.unpack_from("<II", raw, off)
            if ctype == 0x4E4F534A:  # JSON
                return json.loads(raw[off + 8: off + 8 + clen].decode("utf-8"))
            off += 8 + clen
        raise ValueError(f"{path}: GLB without JSON chunk")
    return json.loads(raw.decode("utf-8"))


def _quat_mat(q):
    x, y, z, w = q
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])


def node_matrix(n: dict) -> np.ndarray:
    if "matrix" in n:
        return np.array(n["matrix"], float).reshape(4, 4).T  # column-major
    m = np.eye(4)
    s = np.array(n.get("scale", [1, 1, 1]), float)
    r = _quat_mat(n.get("rotation", [0, 0, 0, 1]))
    m[:3, :3] = r * s
    m[:3, 3] = n.get("translation", [0, 0, 0])
    return m


def axis_matrix(up: str = "+Y", front: str = "+Z") -> np.ndarray:
    """Rotation taking source up -> world +Z and source front -> world -Y."""
    u, f = np.array(_AX[up], float), np.array(_AX[front], float)
    if abs(float(u @ f)) > 1e-6:
        raise ValueError(f"up {up} and front {front} must be perpendicular")
    src = np.stack([np.cross(f, u), f, u])          # rows: source right, front, up
    front_w, up_w = np.array([0, -1.0, 0]), np.array([0, 0, 1.0])
    dst = np.stack([np.cross(front_w, up_w), front_w, up_w])  # same right = front x up rule
    return dst.T @ src                               # maps source -> world


def _corners(lo, hi) -> np.ndarray:
    return np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], float)


def mesh_parts(g: dict, bufs: list[bytes] | None = None) -> list[dict]:
    """[{name, node, mesh, lo, hi, pts}] for every mesh node in the default scene
    (source space; pts = hull sample of real vertices when decodable)."""
    nodes = g.get("nodes") or []
    scene = (g.get("scenes") or [{}])[g.get("scene", 0)]
    out = []

    def walk(idx, parent):
        n = nodes[idx]
        m = parent @ node_matrix(n)
        if n.get("mesh") is not None:
            mesh = g["meshes"][n["mesh"]]
            lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
            cloud = []
            for prim in mesh.get("primitives") or []:
                acc = g["accessors"][prim["attributes"]["POSITION"]]
                c = _corners(acc["min"], acc["max"])
                w = (m @ np.c_[c, np.ones(8)].T).T[:, :3]
                lo, hi = np.minimum(lo, w.min(0)), np.maximum(hi, w.max(0))
                pts = positions(g, bufs, prim["attributes"]["POSITION"]) if bufs else None
                cloud.append((m @ np.c_[pts, np.ones(len(pts))].T).T[:, :3] if pts is not None else w)
            out.append({"name": n.get("name") or mesh.get("name") or f"mesh{n['mesh']}",
                        "node": idx, "mesh": n["mesh"], "lo": lo, "hi": hi,
                        "pts": hull_sample(np.vstack(cloud))})
        for ch in n.get("children") or []:
            walk(ch, m)

    for root in scene.get("nodes") or range(len(nodes)):
        walk(root, np.eye(4))
    return out


def normalize(path: Path, up="+Y", front="+Z", real_mm: float | None = None,
              license: str = "", author: str = "", source: str = "", title: str = "",
              materials: dict | None = None, inserts: list | None = None) -> dict:
    """Normalized part index. Inserts are procedural parts declared in the
    story (normalized units, already in world axes); they join the index so
    framing treats them like any part."""
    if license and license not in OK_LICENSES:
        raise ValueError(f"license {license!r} not allowed (CC0 / CC-BY only)")
    g = read_gltf_json(path)
    try:
        bufs = _buffers(path, g)
    except OSError:
        bufs = None
    parts = mesh_parts(g, bufs)
    if not parts:
        raise ValueError(f"{path}: no mesh nodes")
    R = axis_matrix(up, front)
    for p in parts:
        w = (R @ _corners(p["lo"], p["hi"]).T).T
        p["wlo"], p["whi"] = w.min(0), w.max(0)
    lo = np.min([p["wlo"] for p in parts], 0)
    hi = np.max([p["whi"] for p in parts], 0)
    centre = (lo + hi) / 2
    longest = float((hi - lo).max())
    scale = 1.0 / longest
    idx = {
        "format": "hs_part_index_v1",
        "asset": str(Path(path).resolve().relative_to(ROOT)) if str(Path(path).resolve()).startswith(str(ROOT)) else str(path),
        "up": up, "front": front,
        # template applies: world = scale * (R @ source - centre)
        "transform": {"rotation": R.round(9).tolist(), "centre": centre.round(9).tolist(), "scale": round(scale, 9)},
        "unit_mm": round(real_mm if real_mm else longest * 1000.0, 3),  # glTF metres if real size unknown
        "license": {"license": license, "author": author, "source": source, "title": title,
                    "credit_required": license.startswith("CC-BY"),
                    "credit": (f'"{title}" by {author}, {license}' if license.startswith("CC-BY") else "")},
        "parts": {},
    }
    for p in parts:
        a, b = (p["wlo"] - centre) * scale, (p["whi"] - centre) * scale
        hull = ((R @ p["pts"].T).T - centre) * scale
        idx["parts"][p["name"]] = {
            "node": p["node"], "source": "asset", "hull": hull.round(5).tolist(),
            "bbox": [a.round(5).tolist(), b.round(5).tolist()],
            "centre": ((a + b) / 2).round(5).tolist(), "size": (b - a).round(5).tolist(),
            "material": (materials or {}).get(p["name"], "keep"),
        }
    for ins in inserts or []:
        c = np.array(ins.get("at", [0, 0, 0]), float)
        if ins.get("kind") in ("coil_ring", "cylinder", "ring", "cage"):
            r, h = float(ins.get("r", 0.1)), float(ins.get("h", 0.05))
            half = np.array([r, r, h / 2])
        else:
            half = np.array(ins.get("size", [0.1, 0.1, 0.1]), float) / 2
        ang = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        if ins.get("kind") in ("coil_ring", "cylinder", "ring", "cage"):
            ring = np.c_[np.cos(ang) * half[0], np.sin(ang) * half[1], np.zeros(24)]
            hull = np.vstack([ring + c + [0, 0, half[2]], ring + c - [0, 0, half[2]]])
        else:
            hull = _corners(c - half, c + half)
        idx["parts"][ins["name"]] = {
            "node": None, "source": "procedural", "kind": ins.get("kind"), "hull": hull.round(5).tolist(),
            "bbox": [(c - half).round(5).tolist(), (c + half).round(5).tolist()],
            "centre": c.round(5).tolist(), "size": (2 * half).round(5).tolist(),
            "material": ins.get("material", "steel"),
        }
    return idx


def index_for_story(story: dict, story_path: Path | None = None) -> dict:
    a = story["asset"]
    p = Path(a["path"])
    if not p.is_absolute():
        p = ROOT / p
    lic = a.get("license") or {}
    return normalize(p, a.get("up", "+Y"), a.get("front", "+Z"), a.get("real_mm"),
                     lic.get("license", ""), lic.get("author", ""), lic.get("source", ""),
                     lic.get("title", ""), a.get("materials"), story.get("inserts"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("path", type=Path)
    ap.add_argument("--up", default="+Y")
    ap.add_argument("--front", default="+Z")
    ap.add_argument("--real-mm", type=float)
    ap.add_argument("--license", default="")
    ap.add_argument("--author", default="")
    ap.add_argument("--source", default="")
    ap.add_argument("--title", default="")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    idx = normalize(a.path, a.up, a.front, a.real_mm, a.license, a.author, a.source, a.title)
    out = a.out or a.path.with_name("parts_index.json")
    out.write_text(json.dumps(idx, indent=1))
    print(json.dumps({"ok": True, "out": str(out), "parts": list(idx["parts"])}))


if __name__ == "__main__":
    main()
