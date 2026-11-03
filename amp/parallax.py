"""2.5D parallax from one still: Depth-Anything-V2-Small (Apache-2.0, ONNX, CPU) depth map -> per-pixel camera dolly/pan.
Visual spec: {"type":"parallax", "image": path, "seconds": 3, "zoom": 0.10, "pan": -0.017, "label": ...}
  zoom = dolly-in amount (near layers grow more), pan = lateral move as a fraction of width (near pixels shift more).
Keep zoom <= 0.12 and |pan| <= 0.03: larger moves stretch edges. Measured on the box: ~1.3 s depth + ~12 ms/frame (720p src)."""
import hashlib, json, os, time, urllib.request
from pathlib import Path
import numpy as np
from .config import ROOT

MODEL = Path(os.environ.get("AMP_DEPTH_MODEL", "/workspace/models/depth/da2s.onnx"))
MODEL_URL = "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx"   # Apache-2.0 (Small only; Base/Large are CC-BY-NC)

def _session():
    import onnxruntime as ort
    if not MODEL.exists():
        MODEL.parent.mkdir(parents=True, exist_ok=True); urllib.request.urlretrieve(MODEL_URL, MODEL)
    so = ort.SessionOptions(); so.intra_op_num_threads = 2; so.inter_op_num_threads = 1
    return ort.InferenceSession(str(MODEL), so, providers=["CPUExecutionProvider"])

def depth(img):
    import cv2
    H, W = img.shape[:2]; s = 518 / min(H, W); h = int(round(H * s / 14)) * 14; w = int(round(W * s / 14)) * 14
    x = cv2.resize(img, (w, h))[:, :, ::-1].astype(np.float32) / 255.
    x = ((x - np.array([0.485, 0.456, 0.406])) / np.array([0.229, 0.224, 0.225])).transpose(2, 0, 1)[None].astype(np.float32)
    sess = _session(); d = sess.run(None, {sess.get_inputs()[0].name: x})[0].squeeze()
    d = cv2.resize(d, (W, H)); d = (d - d.min()) / (d.max() - d.min() + 1e-6)          # 1 = near
    return cv2.GaussianBlur(d, (0, 0), 3)

def render(image, out_dir, W=1080, H=1920, fps=30, seconds=3.0, zoom=0.10, pan=-0.017, quality=90):
    import cv2
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True); t0 = time.time()
    src = cv2.imread(str(ROOT / image if not os.path.isabs(image) else image))
    if src is None: raise FileNotFoundError(image)
    k = max(W / src.shape[1], H / src.shape[0]); src = cv2.resize(src, (round(src.shape[1] * k), round(src.shape[0] * k)), interpolation=cv2.INTER_LANCZOS4)
    y0, x0 = (src.shape[0] - H) // 2, (src.shape[1] - W) // 2; img = np.ascontiguousarray(src[y0:y0 + H, x0:x0 + W])
    td = time.time(); d = depth(img); t_depth = time.time() - td
    n = max(2, round(seconds * fps)); yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); cx, cy = W / 2, H / 2
    for i in range(n):
        t = i / (n - 1); e = t * t * (3 - 2 * t)
        kk = 1 + zoom * e * (0.3 + 1.4 * d)
        fr = cv2.remap(img, (cx + (xx - cx) / kk - pan * W * e * d).astype(np.float32), (cy + (yy - cy) / kk).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        cv2.imwrite(str(out / f"{i + 1:04d}.jpg"), fr, [cv2.IMWRITE_JPEG_QUALITY, quality])
    info = {"ok": True, "image": str(image), "frames": n, "depth_s": round(t_depth, 2), "wall_s": round(time.time() - t0, 2), "s_per_frame": round((time.time() - t0) / n, 3)}
    (out / "shot.json").write_text(json.dumps({"timing": info})); return info

def render_cached(v, W, H, fps, cache_dir):
    img = ROOT / v["image"] if not os.path.isabs(v["image"]) else Path(v["image"])
    spec = {"img_sha": hashlib.sha1(img.read_bytes()).hexdigest(), "W": W, "H": H, "fps": fps, "seconds": v.get("seconds", 3.0), "zoom": v.get("zoom", 0.10), "pan": v.get("pan", -0.017), "v": 1}
    out = Path(cache_dir) / f"parallax_{hashlib.sha1(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:12]}"
    if (out / "shot.json").exists(): return out, True, {"label": v.get("label"), "hit": True}
    info = render(str(img), out, W, H, fps, spec["seconds"], spec["zoom"], spec["pan"]); return out, False, {"label": v.get("label"), **info}
