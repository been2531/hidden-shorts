"""Pen-ink look (brand: pen-line engraving on off-white paper, teal accents only).
Post-process on rendered shot frames, so ANY shotlib template / footage gets the look with one storyboard flag:
    "look": "pen"            (top level of storyboard; shots.resolve swaps each shot's frames for pen frames)
Per frame (numpy + OpenCV, CPU):  ink outlines (XDoG on luminance + colour-boundary edges in Lab)
  + cross-hatching by tone (3 screen-space hatch layers, light->dark) + paper grain
  + glow mask (bright cyan/white emissive pixels: fibre pulses, routes, sparks) kept as TEAL ink with soft halo.
Cached per (source shot dir, filter version, size): cache/pen/<shot>_<ver>/. Parallel over frames (AMP_PEN_PROCS, default 3).
CLI: python3 -m amp.pen <src_frames_dir> <out_dir>   |  python3 -m amp.pen --test <img> <out.jpg>"""
import hashlib, json, os, sys, time
from functools import lru_cache
from pathlib import Path
import numpy as np
import cv2

PAPER = np.array([247, 246, 242], np.float32)      # brand paper (RGB)
INK = np.array([28, 30, 34], np.float32)            # near-black ink
TEAL = np.array([30, 150, 156], np.float32)         # brand teal (banner subtitle / cable accents)
PARAMS = {"tone_gamma": 0.85, "lift": 0.18, "h1": 0.34, "h2": 0.55, "h3": 0.75, "spacing": 10, "hatch_ink": 0.7, "stipple": 0.06,
          "edge_k": 1.15, "glow_white": False}
# per-shot override in the storyboard: visual.pen = {"glow_white": true, ...}  (e.g. macro_tunnel: white fibres should glow teal)
VERSION = hashlib.sha1((Path(__file__).read_text()).encode()).hexdigest()[:8]

@lru_cache(maxsize=4)
def _hatch(w, h, sp):
    """Three hatch layers (float 0..1 ink coverage) in screen space + paper grain."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rng = np.random.default_rng(3)
    wob = cv2.GaussianBlur(rng.standard_normal((h, w)).astype(np.float32), (0, 0), 6) * 6   # hand-drawn wobble
    def lines(u, period, width):
        ph = np.mod(u + wob, period); d = np.minimum(ph, period - ph)
        return np.clip(1.0 - (d - width * 0.5) / 0.9, 0, 1)
    l1 = lines(xx + yy, sp * 1.414, 1.1)                 # 45 deg
    l2 = lines(xx - yy, sp * 1.414, 1.1)                 # -45 deg
    l3 = lines(yy * 1.0 + 0.3 * xx, sp * 0.75, 1.0)      # dense near-horizontal
    grain = cv2.GaussianBlur(rng.standard_normal((h, w)).astype(np.float32), (0, 0), 0.8)
    fib = cv2.GaussianBlur(rng.standard_normal((h, w)).astype(np.float32), (0, 0), 14)
    paper = np.clip(1.0 - 0.025 * grain - 0.02 * fib, 0.9, 1.04)
    dots = rng.random((h, w)).astype(np.float32)       # stipple field (static, like printed engraving dots)
    return l1, l2, l3, paper, dots

def stylize(rgb, out_w=None, out_h=None, p=None):
    """rgb uint8 HxWx3 -> pen-look uint8 (out_h x out_w x 3)."""
    p = {**PARAMS, **(p or {})}
    if out_w and (rgb.shape[1], rgb.shape[0]) != (out_w, out_h):
        rgb = cv2.resize(rgb, (out_w, out_h), interpolation=cv2.INTER_CUBIC)
    h, w = rgb.shape[:2]; f = rgb.astype(np.float32) / 255.0
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    L = lab[..., 0] / 255.0
    # --- glow: bright, cyan-ish or white emissive pixels with higher brightness than surroundings
    mx = f.max(2); mn = f.min(2); local = cv2.GaussianBlur(mx, (0, 0), 9)
    cyan = (np.minimum(f[..., 1], f[..., 2]) - f[..., 0])
    glow = np.clip((mx - 0.78) / 0.15, 0, 1) * np.clip((mx - local - 0.04) / 0.12, 0, 1) * np.clip((cyan + 0.15) / 0.2, 0, 1)
    glow = np.maximum(glow, np.clip((mx - 0.9) / 0.08, 0, 1) * np.clip((cyan - 0.05) / 0.1, 0, 1))
    if p["glow_white"]: glow = np.maximum(glow, np.clip((mn - 0.72) / 0.15, 0, 1))
    halo = cv2.GaussianBlur(glow, (0, 0), 7) * 1.6
    # --- tone -> darkness (lifted so mid-tone water/sky stay mostly paper)
    sm = cv2.bilateralFilter((L * 255).astype(np.uint8), 7, 40, 7).astype(np.float32) / 255.0
    dark = np.clip((1.0 - sm) ** p["tone_gamma"] - p["lift"], 0, 1) / (1 - p["lift"])
    l1, l2, l3, paper, dots = _hatch(w, h, p["spacing"])
    def step(x, t): return np.clip((x - t) / 0.06, 0, 1)
    hatch = np.maximum.reduce([l1 * step(dark, p["h1"]), l2 * step(dark, p["h2"]), l3 * step(dark, p["h3"])]) * p["hatch_ink"]
    stip = (dots < np.clip(dark, 0, p["h1"] + 0.05) * p["stipple"]).astype(np.float32) * 0.8   # light tones: sparse dots
    hatch = np.maximum(hatch, stip)
    # --- outlines: XDoG on luminance + Lab colour edges (sand vs water have similar L but different hue)
    g1 = cv2.GaussianBlur(sm, (0, 0), 1.0); g2 = cv2.GaussianBlur(sm, (0, 0), 1.6)
    dog = g1 - 0.98 * g2
    e_lum = np.clip((-dog - 0.004) / 0.012, 0, 1)
    ab = cv2.GaussianBlur(lab[..., 1:], (0, 0), 1.2)
    gx = cv2.Sobel(ab, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(ab, cv2.CV_32F, 0, 1, ksize=3)
    gl = cv2.Sobel(g1 * 255, cv2.CV_32F, 1, 0, ksize=3) ** 2 + cv2.Sobel(g1 * 255, cv2.CV_32F, 0, 1, ksize=3) ** 2
    gmag = np.sqrt((gx ** 2 + gy ** 2).sum(2) + gl)
    e_col = np.clip((gmag - 60) / 80, 0, 1)
    edges = np.clip(np.maximum(e_lum, e_col) * p["edge_k"], 0, 1)
    edges = cv2.GaussianBlur(cv2.dilate(edges, np.ones((2, 2), np.uint8)), (0, 0), 0.7)
    ink = np.clip(np.maximum(edges, hatch) * (1 - np.clip(halo, 0, 1)), 0, 1)
    out = PAPER[None, None] * paper[..., None]
    out = out * (1 - ink[..., None]) + INK * ink[..., None]
    gl_ = np.clip(np.maximum(glow, halo * 0.55), 0, 1)[..., None]
    out = out * (1 - gl_) + TEAL * gl_
    return np.clip(out, 0, 255).astype(np.uint8)

def _one(args):
    src, dst, w, h, prm = args
    if os.path.exists(dst): return   # resumable after an interrupted run
    rgb = cv2.cvtColor(cv2.imread(src), cv2.COLOR_BGR2RGB)
    cv2.imwrite(dst + ".part.jpg", cv2.cvtColor(stylize(rgb, w, h, prm), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])
    os.replace(dst + ".part.jpg", dst)

def cached(src_dir, cache_root, w=1080, h=1920, params=None, procs=None, cpus=None):
    """Pen frames for a shot frame dir; returns (out_dir, hit, seconds). Key = source dir + filter code version + size + params."""
    src_dir = Path(src_dir); pk = hashlib.sha1(json.dumps(params or {}, sort_keys=True).encode()).hexdigest()[:6]
    out = Path(cache_root) / f"{src_dir.name}_{VERSION}_{pk}_{w}x{h}"
    done = out / "pen.json"
    if done.exists(): return out, True, 0.0
    out.mkdir(parents=True, exist_ok=True); t0 = time.time()
    files = sorted(src_dir.glob("*.jpg")) or sorted(src_dir.glob("*.png"))
    jobs = [(str(f), str(out / (f.stem + ".jpg")), w, h, params or {}) for f in files]
    cpus = cpus if cpus is not None else os.environ.get("AMP_CPUS", "0-2")
    if cpus:   # same 3-core pin as the shot renderer; children inherit it (and nice 19 from make_episode)
        a, _, b = cpus.partition("-"); os.sched_setaffinity(0, set(range(int(a), int(b or a) + 1)))
    procs = int(procs or os.environ.get("AMP_PEN_PROCS", "3"))
    cv2.setNumThreads(1)
    if procs > 1:
        from multiprocessing import get_context
        with get_context("fork").Pool(procs) as pool: list(pool.imap_unordered(_one, jobs, chunksize=4))
    else:
        for j in jobs: _one(j)
    dt = round(time.time() - t0, 2)
    done.write_text(json.dumps({"src": str(src_dir), "frames": len(jobs), "version": VERSION, "params": params or {}, "seconds": dt, "s_per_frame": round(dt / max(1, len(jobs)), 4)}))
    return out, False, dt

if __name__ == "__main__":
    if sys.argv[1] == "--test":
        im = cv2.cvtColor(cv2.imread(sys.argv[2]), cv2.COLOR_BGR2RGB); t = time.time(); o = stylize(im, 1080, 1920)
        print(f"{time.time() - t:.3f}s"); cv2.imwrite(sys.argv[3], cv2.cvtColor(o, cv2.COLOR_RGB2BGR))
    else:
        print(cached(sys.argv[1], Path(sys.argv[2]).parent))
