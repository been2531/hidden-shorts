"""Ground-truth scoring: product likeness vs reference photos, pacing vs a reference short.

(a) likeness_view(still, ref): silhouette IoU (tools/likeness_check masks +
    alignment) + color similarity (masked HSV histogram intersection) + edge
    similarity (Canny F1 with 2 px tolerance inside the aligned bbox) + the
    luma offset used by the exposure auto-fix.
(b) reference pacing profile: cut count, shot lengths, push-in rate, fill.
    extract_profile(mp4) measures it once (ffmpeg, nice 19); stored_profile()
    falls back to the reference storyboard + publish duration.
    pacing_distance(ours, ref) -> 0 (same) .. 1 (far) with per-feature why.

    python3 tools/ground_truth.py profile /workspace/ref/V7-KnUtGAa4.mp4
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
REF_ID = "V7-KnUtGAa4"
REF_MP4 = Path("/workspace/ref") / f"{REF_ID}.mp4"
PROFILE = ROOT / "research" / "reference" / f"{REF_ID}_profile.json"
REF_STORYBOARD = ROOT / "storyboards" / "hs_008_undersea_cable.json"
CAPTION_TOP = 1282 / 1920

# ---------------------------------------------------------------- likeness

def _hsv_hist(im: Image.Image, mask: np.ndarray) -> np.ndarray:
    """Masked colour histogram: chromatic pixels by H8xS3xV4, near-neutral
    (low saturation or dark) pixels by 8 luma bins, since hue is noise there."""
    hsv = np.asarray(im.convert("HSV")).reshape(-1, 3).astype(float)
    sel = hsv[mask.reshape(-1)]
    out = np.zeros(8 * 3 * 4 + 8)
    if not len(sel):
        return out
    neutral = (sel[:, 1] < 48) | (sel[:, 2] < 40)
    ch = sel[~neutral]
    if len(ch):
        h, _ = np.histogramdd(ch, bins=(8, 3, 4), range=((0, 256), (48, 256), (40, 256)))
        out[:96] = h.reshape(-1)
    out[96:], _ = np.histogram(sel[neutral][:, 2], bins=8, range=(0, 256))
    return out / max(out.sum(), 1.0)


def color_similarity(a_im, a_m, b_im, b_m) -> float:
    return float(np.minimum(_hsv_hist(a_im, a_m), _hsv_hist(b_im, b_m)).sum())


def _crop_norm(gray: np.ndarray, mask: np.ndarray, size=(192, 256)) -> np.ndarray:
    ys, xs = np.where(mask)
    if not len(xs):
        return np.zeros(size[::-1], np.uint8)
    pad = max(4, int(0.04 * max(np.ptp(ys), np.ptp(xs))))  # keep the outline off the crop border
    H, W = gray.shape
    g = gray[max(0, ys.min() - pad):min(H, ys.max() + 1 + pad), max(0, xs.min() - pad):min(W, xs.max() + 1 + pad)]
    return np.asarray(Image.fromarray(g).resize(size, Image.BILINEAR))


def edge_similarity(a_im, a_m, b_im, b_m, tol: int = 2) -> float:
    import cv2
    ga = _crop_norm(np.asarray(a_im.convert("L")), a_m)
    gb = _crop_norm(np.asarray(b_im.convert("L")), b_m)
    ea, eb = cv2.Canny(ga, 60, 150) > 0, cv2.Canny(gb, 60, 150) > 0
    if not ea.any() or not eb.any():
        return 0.0
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * tol + 1, 2 * tol + 1))
    da = cv2.dilate(ea.astype(np.uint8), k) > 0
    db = cv2.dilate(eb.astype(np.uint8), k) > 0
    prec = float((ea & db).sum() / ea.sum())
    rec = float((eb & da).sum() / eb.sum())
    return 0.0 if prec + rec == 0 else 2 * prec * rec / (prec + rec)


def _luma(im, m) -> float:
    g = np.asarray(im.convert("L"), dtype=float)
    return float(g[m].mean()) if m.any() else 0.0


def likeness_view(still_path, ref_path, still_mask=None, ref_mask=None) -> dict:
    from tools import likeness_check as lk
    still = Image.open(still_path).convert("RGB")
    ref = Image.open(ref_path).convert("RGB")
    sm = lk.subject_mask(still) if still_mask is None else still_mask
    rm = lk.photo_mask(ref, cache_path=Path(ref_path).with_name(Path(ref_path).stem + "_rembg.png")) \
        if ref_mask is None else ref_mask
    a, b, _, _ = lk.align_masks(sm, rm)
    return {
        "iou": round(lk.iou(a, b), 4),
        "color_sim": round(color_similarity(still, sm, ref, rm), 4),
        "edge_sim": round(edge_similarity(still, sm, ref, rm), 4),
        "luma_delta": round(_luma(still, sm) - _luma(ref, rm), 2),
    }


def likeness_scores(sb: dict, sb_path: Path, stills: dict) -> dict:
    """stills: view name -> still path. Scores every view that has a ref + still."""
    from tools.likeness_check import resolve_path
    views = (sb.get("likeness") or {}).get("views") or []
    out, why = {}, []
    for v in views:
        name = v.get("name")
        ref = resolve_path(v.get("ref"), Path(sb_path)) if v.get("ref") else None
        st = stills.get(name)
        if not ref or not st or not Path(st).is_file():
            out[name] = {"skipped": "no still" if ref else "no ref", "required": v.get("required", True)}
            continue
        r = likeness_view(st, ref)
        r["min_iou"] = float(v.get("min_iou", (sb.get("likeness") or {}).get("min_iou", 0.7)))
        out[name] = r
    scored = [r for r in out.values() if "iou" in r]
    agg = {}
    if scored:
        agg = {"likeness_iou_min": min(r["iou"] for r in scored),
               "likeness_color_sim": min(r["color_sim"] for r in scored),
               "likeness_edge_sim": min(r["edge_sim"] for r in scored)}
        for n, r in out.items():
            if "iou" in r and r["iou"] < r["min_iou"]:
                why.append(f"truth: likeness {n} iou {r['iou']:.3f} < {r['min_iou']:.2f}")
        # One global exposure knob: only act when every view is off the same way
        # (photos are lit differently per angle; mixed signs are not an exposure fault).
        lum = [r["luma_delta"] for r in scored if "luma_delta" in r]
        if lum:
            agg["likeness_luma_delta_median"] = float(np.median(lum))
            if all(x > 28 for x in lum) or all(x < -28 for x in lum):
                why.append(f"truth: likeness luma {'high' if lum[0] > 0 else 'low'} all views "
                           f"{np.median(lum):.1f} vs reference photos")
    return {"views": out, "metrics": agg, "why": why}

# ---------------------------------------------------------------- pacing

def _run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def _frames(mp4: Path, fps: int = 6, w: int = 360):
    pr = json.loads(_run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(mp4)]).stdout)
    v = next(s for s in pr["streams"] if s["codec_type"] == "video")
    h = int(round(int(v["height"]) * w / int(v["width"]) / 2) * 2)
    raw = subprocess.run(["nice", "-n", "19", "ffmpeg", "-v", "error", "-threads", "1", "-i", str(mp4),
                          "-vf", f"fps={fps},scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True).stdout
    n = len(raw) // (w * h * 3)
    return float(pr["format"]["duration"]), np.frombuffer(raw[:n * w * h * 3], np.uint8).reshape(n, h, w, 3), fps


def frame_fill(fr: np.ndarray) -> tuple[float, float]:
    """(fill of the caption-safe box, sqrt area scale) for a cream-background frame."""
    h, w, _ = fr.shape
    bg = np.median(np.concatenate([fr[:4, :4].reshape(-1, 3), fr[:4, -4:].reshape(-1, 3)]), axis=0)
    d = np.abs(fr.astype(float) - bg).sum(-1)
    m = d > 60
    m[int(h * CAPTION_TOP):] = False
    ys, xs = np.where(m)
    if len(xs) < 20:
        return 0.0, 0.0
    bw, bh = xs.max() - xs.min(), ys.max() - ys.min()
    fill = max(bw / (0.84 * w), bh / ((0.64 - 0.08) * h))
    return float(min(fill, 1.5)), float(np.sqrt(bw * bh) / w)


def similarity_scale(a: np.ndarray, b: np.ndarray) -> float | None:
    """Camera zoom between two frames from matched ORB features (RANSAC similarity).
    Works on full-bleed frames where a product bbox is pinned at the frame edge."""
    import cv2
    ga, gb = (cv2.cvtColor(x, cv2.COLOR_RGB2GRAY) for x in (a, b))
    m = np.zeros_like(ga); m[:int(ga.shape[0] * CAPTION_TOP)] = 255
    orb = cv2.ORB_create(1500)
    ka, da = orb.detectAndCompute(ga, m); kb, db = orb.detectAndCompute(gb, m)
    if da is None or db is None or len(ka) < 12 or len(kb) < 12:
        return None
    mt = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True).match(da, db)
    if len(mt) < 12:
        return None
    pa = np.float32([ka[x.queryIdx].pt for x in mt]); pb = np.float32([kb[x.trainIdx].pt for x in mt])
    M, inl = cv2.estimateAffinePartial2D(pa, pb, method=cv2.RANSAC, ransacReprojThreshold=2.0)
    if M is None or inl is None or int(inl.sum()) < 10:
        return None
    return float(np.hypot(M[0, 0], M[1, 0]))


def shot_push_rates(frames, fps, bounds) -> list[float | None]:
    """Per-shot push-in speed: median log-zoom per second between consecutive
    frames (+ = pushing in, - = pulling out). None when too few matches."""
    t = np.arange(len(frames)) / fps
    out = []
    for a, b in zip(bounds, bounds[1:]):
        idx = [i for i, ti in enumerate(t) if a + 0.2 <= ti <= b - 0.2]
        ls = []
        for i, j in zip(idx, idx[1:]):
            sc = similarity_scale(frames[i], frames[j])
            if sc:
                ls.append(float(np.log(sc)) * fps)
        out.append(round(float(np.median(ls)), 4) if len(ls) >= 3 else None)
    return out


def push_limit(ref: dict) -> float:
    """Hard push-in limit = the fastest per-shot push the reference itself uses
    ("very slow one-direction push-in like the reference"): any shot at or below
    it pushes no faster than an approved shot. Taken from the reference only."""
    rates = [r for r in (ref.get("push_rates_s") or []) if r is not None and r > 0]
    return round(max(rates), 4) if rates else float(ref.get("push_in_rate_max") or 0.05)


def push_gate(ours: dict, labels: list[str], limit: float) -> list[str]:
    """One why per push-in shot faster than the limit. Pull-outs (the loop
    returning to hook_camera by design) are logged, not gated here."""
    why = []
    for i, (lab, r) in enumerate(zip(labels, ours.get("push_rates_s") or [])):
        if r is not None and r > limit + 1e-9:
            why.append(f"truth: beat {i} {lab} push-in rate {r:.4f} > {limit:.4f} log-scale/s "
                       f"(reference max shot push)")
    return why


def _profile_from(duration, cuts, frames, fps) -> dict:
    bounds = [0.0] + cuts + [duration]
    shots = [round(b - a, 3) for a, b in zip(bounds, bounds[1:]) if b - a > 0.05]
    fills, rates = [], []
    t = np.arange(len(frames)) / fps
    ff = [frame_fill(f) for f in frames]
    for a, b in zip(bounds, bounds[1:]):
        idx = [i for i, ti in enumerate(t) if a + 0.15 <= ti <= b - 0.15 and ff[i][1] > 0]
        if len(idx) >= 3:
            sc = np.log([ff[i][1] for i in idx])
            slope = float(np.polyfit(t[idx], sc, 1)[0])
            rates.append(slope)
        fills.extend(ff[i][0] for i in idx)
    push = shot_push_rates(frames, fps, bounds)
    pos = [r for r in push if r is not None and r > 0]
    return {
        "duration_s": round(duration, 2), "cut_count": len(cuts), "shot_lengths_s": shots,
        "mean_shot_s": round(float(np.mean(shots)), 3) if shots else None,
        "median_shot_s": round(float(np.median(shots)), 3) if shots else None,
        # Camera push from feature zoom (bbox rates read ~0 on full-bleed frames
        # and pick up explode motion as push); bbox kept only for audit.
        "push_rates_s": push,
        "push_in_rate_median": round(float(np.median(pos)), 4) if pos else 0.0,
        "push_in_rate_max": round(float(max(pos)), 4) if pos else 0.0,
        "bbox_push_rate_median": round(float(np.median([r for r in rates if r > 0] or [0.0])), 4),
        "fill_median": round(float(np.median(fills)), 4) if fills else None,
        "fill_p10": round(float(np.percentile(fills, 10)), 4) if fills else None,
    }


def extract_profile(mp4: Path, scene_thr: float = 0.28) -> dict:
    mp4 = Path(mp4)
    sc = _run(["nice", "-n", "19", "ffmpeg", "-threads", "1", "-i", str(mp4), "-vf",
               f"scale=180:-2,select='gt(scene,{scene_thr})',showinfo", "-an", "-f", "null", "-"]).stderr
    cuts = [round(float(x), 3) for x in re.findall(r"pts_time:([\d.]+)", sc)]
    duration, frames, fps = _frames(mp4)
    prof = _profile_from(duration, cuts, frames, fps)
    prof.update({"source": "measured", "file": mp4.name, "scene_thr": scene_thr})
    return prof


def profile_from_spans(mp4: Path, spans) -> dict:
    """Our episodes: cut times come from the produce log spans (scene detection
    misses same-cream cuts); fill and push-in are measured on frames."""
    cuts = sorted({round(float(s[0]), 3) for s in (spans or []) if float(s[0]) > 0.05})
    duration, frames, fps = _frames(Path(mp4))
    prof = _profile_from(duration, cuts, frames, fps)
    prof.update({"source": "spans+frames", "file": Path(mp4).name})
    return prof


def stored_profile() -> dict:
    """Fallback when the reference mp4 is not on disk: our stored storyboard + publish stats."""
    sb = json.loads(REF_STORYBOARD.read_text()) if REF_STORYBOARD.is_file() else {}
    secs = [float((sc.get("visual") or {}).get("seconds") or 0) for sc in sb.get("scenes") or []]
    dur = 40.0
    known = [s for s in secs if s > 0]
    n = len(secs) or 11
    fill = (dur - sum(known)) / max(1, n - len(known))
    shots = [s if s > 0 else round(fill, 3) for s in secs] or [dur / n] * n
    return {"duration_s": dur, "cut_count": max(0, len(shots) - 1), "shot_lengths_s": shots,
            "mean_shot_s": round(float(np.mean(shots)), 3), "median_shot_s": round(float(np.median(shots)), 3),
            "push_in_rate_median": 0.05, "fill_median": 0.72, "fill_p10": 0.65,
            "source": "stored (hs_008 storyboard + 40 s publish; push/fill = house framer defaults)"}


def reference_profile(refresh: bool = False) -> dict:
    if PROFILE.is_file() and not refresh:
        return json.loads(PROFILE.read_text())
    prof = extract_profile(REF_MP4) if REF_MP4.is_file() else stored_profile()
    prof["ref_id"] = REF_ID
    PROFILE.parent.mkdir(parents=True, exist_ok=True)
    PROFILE.write_text(json.dumps(prof, indent=1))
    return prof


# feature -> (scale floor, why label). Distance per feature = |ours-ref| / max(ref*0.5, floor), clipped to 1.
_FEATURES = {
    "cut_count": (3.0, "cut count"),
    "mean_shot_s": (0.6, "mean shot"),
    "fill_median": (0.10, "fill"),
}


def pacing_distance(ours: dict, ref: dict) -> dict:
    parts, why = {}, []
    for k, (floor, label) in _FEATURES.items():
        a, b = ours.get(k), ref.get(k)
        if a is None or b is None:
            continue
        if k == "fill_median":  # full-bleed reads as full frame either way
            a, b = min(float(a), 1.0), min(float(b), 1.0)
        scale = max(abs(float(b)) * 0.5, floor)
        d = min(1.0, abs(float(a) - float(b)) / scale)
        parts[k] = round(d, 4)
        if d >= 0.5:
            if k == "fill_median":
                # Not mapped to the framer: the reference runs full-bleed while the
                # house safe-area rule caps fill_aim at 0.82 with the whole product
                # in frame, so a framer nudge cannot close it -> needs_human.
                why.append(f"truth: pacing frame coverage {float(a):.3f} vs reference {float(b):.3f} "
                           f"(framer capped by safe-area rule)")
            else:
                why.append(f"truth: pacing {label} {float(a):.3f} vs reference {float(b):.3f}")
    dist = round(float(np.mean(list(parts.values()))), 4) if parts else None
    return {"distance": dist, "parts": parts, "why": why}


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("profile")
    p1.add_argument("mp4", nargs="?", default=str(REF_MP4))
    p1.add_argument("--stored", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "profile":
        prof = stored_profile() if a.stored or not Path(a.mp4).is_file() else extract_profile(Path(a.mp4))
        prof["ref_id"] = REF_ID
        PROFILE.parent.mkdir(parents=True, exist_ok=True)
        PROFILE.write_text(json.dumps(prof, indent=1))
        print(json.dumps(prof, indent=1))


if __name__ == "__main__":
    main()
