#!/usr/bin/env python3
"""Overlay a hero still against a reference-photo silhouette (no API keys).

    nice -n 19 python3 tools/likeness_check.py storyboards/hs_018_ai_glasses.json

Finds the hook still (contact-sheet frame, or stills_1080/named/01_hook.jpg)
and likeness.references (or ref_*.jpg next to the storyboard). Extracts
silhouettes with cream-distance for studio stills and corner-background
subtraction for product photos, aligns them on the long axis, scores IoU,
and writes an outline overlay. Exits 0 on a usable match, 2 if the shapes
clearly disagree or a subject cannot be found.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

CREAM = np.array((244, 239, 228), dtype=np.float32)
CREAM_THR = 48
FAIL_IOU = 0.12
WARN_IOU = 0.28


def _load_rgb(path: Path) -> Image.Image:
    return Image.open(path).convert("RGB")


def _largest_component(mask: np.ndarray) -> np.ndarray:
    """Keep the largest True blob (4-connected) using a cheap numpy flood fill."""
    h, w = mask.shape
    seen = np.zeros_like(mask, dtype=np.uint8)
    best = None
    best_n = 0
    ys, xs = np.where(mask)
    for y0, x0 in zip(ys, xs):
        if seen[y0, x0]:
            continue
        stack = [(int(y0), int(x0))]
        seen[y0, x0] = 1
        cells = []
        while stack:
            y, x = stack.pop()
            cells.append((y, x))
            for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = 1
                    stack.append((ny, nx))
        if len(cells) > best_n:
            best_n = len(cells)
            best = cells
    out = np.zeros_like(mask)
    if best:
        yy, xx = zip(*best)
        out[yy, xx] = True
    return out


def _close(mask: np.ndarray, r: int = 2) -> np.ndarray:
    im = Image.fromarray(mask.astype(np.uint8) * 255)
    im = im.filter(ImageFilter.MaxFilter(2 * r + 1)).filter(ImageFilter.MinFilter(2 * r + 1))
    return np.array(im) > 127


def subject_mask(im: Image.Image) -> np.ndarray:
    """Foreground mask. Cream studio stills use cream-distance; photos use corner bg."""
    arr = np.asarray(im.convert("RGB"), dtype=np.float32)
    h, w, _ = arr.shape
    med = np.median(arr.reshape(-1, 3), axis=0)
    if np.abs(med - CREAM).sum() < 80:
        dist = np.abs(arr - CREAM).sum(-1)
        mask = dist > CREAM_THR
    else:
        corners = np.stack([
            arr[:12, :12].reshape(-1, 3).mean(0),
            arr[:12, -12:].reshape(-1, 3).mean(0),
            arr[-12:, :12].reshape(-1, 3).mean(0),
            arr[-12:, -12:].reshape(-1, 3).mean(0),
        ])
        d = np.min(np.abs(arr[:, :, None, :] - corners[None, None, :, :]).sum(-1), axis=2)
        # Adaptive: far from the nearest corner colour.
        thr = max(48.0, float(np.percentile(d, 35)))
        mask = d > thr
    # Drop a thin border (photo frames / letterbox).
    pad = max(2, min(h, w) // 80)
    mask[:pad, :] = False
    mask[-pad:, :] = False
    mask[:, :pad] = False
    mask[:, -pad:] = False
    mask = _close(mask, 2)
    if mask.mean() > 0.72:
        # Background subtraction grabbed almost everything — try edges.
        edges = np.array(im.convert("L").filter(ImageFilter.FIND_EDGES))
        mask = edges > 24
        mask = _close(mask, 3)
    mask = _largest_component(mask)
    return mask


def _bbox(mask: np.ndarray):
    ys, xs = np.where(mask)
    if len(xs) == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def align_masks(still_m: np.ndarray, ref_m: np.ndarray):
    """Scale the reference silhouette to the still subject's long axis and centre it."""
    sb, rb = _bbox(still_m), _bbox(ref_m)
    if not sb or not rb:
        return still_m, np.zeros_like(still_m), sb, rb
    sh, sw = still_m.shape
    still_crop = still_m[sb[1]:sb[3], sb[0]:sb[2]]
    ref_crop = ref_m[rb[1]:rb[3], rb[0]:rb[2]]
    rh, rw = ref_crop.shape
    th, tw = still_crop.shape
    # Match the longer side so a wide pair of glasses lines up with a wide ref.
    if max(rw, rh) <= 0:
        return still_m, np.zeros_like(still_m), sb, rb
    if tw >= th:
        scale = tw / max(rw, 1)
    else:
        scale = th / max(rh, 1)
    nw, nh = max(1, int(round(rw * scale))), max(1, int(round(rh * scale)))
    ref_img = Image.fromarray(ref_crop.astype(np.uint8) * 255).resize((nw, nh), Image.NEAREST)
    ref_scaled = np.array(ref_img) > 127
    canvas = np.zeros((sh, sw), dtype=bool)
    cx = (sb[0] + sb[2]) // 2
    cy = (sb[1] + sb[3]) // 2
    x0 = cx - nw // 2
    y0 = cy - nh // 2
    xs0, ys0 = max(0, x0), max(0, y0)
    xs1, ys1 = min(sw, x0 + nw), min(sh, y0 + nh)
    rx0, ry0 = xs0 - x0, ys0 - y0
    canvas[ys0:ys1, xs0:xs1] = ref_scaled[ry0:ry0 + (ys1 - ys0), rx0:rx0 + (xs1 - xs0)]
    return still_m, canvas, sb, (xs0, ys0, xs1, ys1)


def iou(a: np.ndarray, b: np.ndarray) -> float:
    inter = np.logical_and(a, b).sum()
    union = np.logical_or(a, b).sum()
    return float(inter / union) if union else 0.0


def outline(mask: np.ndarray) -> np.ndarray:
    dil = np.array(Image.fromarray(mask.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(5))) > 127
    return np.logical_and(dil, np.logical_not(mask))


def overlay_image(still: Image.Image, still_m: np.ndarray, ref_m: np.ndarray) -> Image.Image:
    base = still.convert("RGBA")
    arr = np.asarray(base).copy()
    # Only-ref = red wash, only-still = blue wash, overlap stays natural.
    only_ref = np.logical_and(ref_m, np.logical_not(still_m))
    only_still = np.logical_and(still_m, np.logical_not(ref_m))
    arr[only_ref, 0] = np.minimum(255, arr[only_ref, 0].astype(np.uint16) + 90)
    arr[only_still, 2] = np.minimum(255, arr[only_still, 2].astype(np.uint16) + 90)
    out = Image.fromarray(arr, "RGBA")
    # Draw outlines: reference cyan, our still amber-ink.
    ys, xs = np.where(outline(ref_m))
    for y, x in zip(ys[::2], xs[::2]):
        out.putpixel((int(x), int(y)), (0, 200, 255, 255))
    ys, xs = np.where(outline(still_m))
    for y, x in zip(ys[::3], xs[::3]):
        out.putpixel((int(x), int(y)), (34, 30, 28, 255))
    return out.convert("RGB")


def find_still(sb: dict, sb_path: Path, explicit: Path | None) -> Path | None:
    if explicit and explicit.exists():
        return explicit
    oid = sb.get("id") or sb_path.stem
    candidates = [
        ROOT / "out" / oid / "contact_sheet_frames",
        ROOT / "out" / oid / "stills_1080" / "named",
        ROOT / "out" / oid / "stills_1080",
    ]
    for folder in candidates:
        if not folder.is_dir():
            continue
        hooks = sorted(folder.glob("*hook*"))
        if hooks:
            return hooks[0]
        jpgs = sorted(p for p in folder.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
        if jpgs:
            return jpgs[0]
    return None


def find_refs(sb: dict, sb_path: Path, explicit: Path | None) -> list[Path]:
    if explicit:
        return [explicit] if explicit.exists() else []
    refs = []
    for r in (sb.get("likeness") or {}).get("references") or []:
        cand = Path(r) if Path(r).is_absolute() else (ROOT / r)
        if not cand.exists():
            cand = sb_path.parent / r
        if cand.exists():
            refs.append(cand)
    folder = sb_path.parent / sb_path.stem
    if folder.is_dir():
        for p in sorted(folder.iterdir()):
            if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"} and p not in refs:
                refs.append(p)
    return refs


def score_one(still: Image.Image, still_m: np.ndarray, ref_path: Path) -> dict:
    ref_im = _load_rgb(ref_path)
    # Fit the reference onto the still canvas for a fair overlay.
    ref_fit = ImageOps.contain(ref_im, still.size, Image.LANCZOS)
    canvas = Image.new("RGB", still.size, (244, 239, 228))
    canvas.paste(ref_fit, ((still.size[0] - ref_fit.size[0]) // 2,
                           (still.size[1] - ref_fit.size[1]) // 2))
    ref_m = subject_mask(canvas)
    a, b, sb, rb = align_masks(still_m, ref_m)
    return {
        "ref": str(ref_path),
        "iou": round(iou(a, b), 4),
        "still_fill": round(float(still_m.mean()), 4),
        "ref_fill": round(float(ref_m.mean()), 4),
        "still_bbox": list(sb) if sb else None,
        "aligned_ref_bbox": list(rb) if rb else None,
        "still_mask": a,
        "ref_mask": b,
    }


def run(sb_path: Path, still_path: Path | None = None, ref_path: Path | None = None) -> dict:
    sb = json.loads(sb_path.read_text())
    oid = sb.get("id") or sb_path.stem
    still_file = find_still(sb, sb_path, still_path)
    refs = find_refs(sb, sb_path, ref_path)
    if not still_file:
        raise FileNotFoundError("no hero still found — run tools/contact_sheet.py first or pass --still")
    if not refs:
        raise FileNotFoundError("no likeness references (likeness.references or storyboard folder)")
    still = _load_rgb(still_file)
    still_m = subject_mask(still)
    if not still_m.any():
        raise RuntimeError(f"no subject separated from background in {still_file}")
    DETAIL = ("_case", "_speaker", "_camera", "_box", "packaging")
    rows = []
    scored = []
    for ref in refs:
        row = score_one(still, still_m, ref)
        mask_a, mask_b = row.pop("still_mask"), row.pop("ref_mask")
        rows.append(row)
        scored.append((row, mask_a, mask_b, ref))
    hero_set = [(row, a, b, ref) for row, a, b, ref in scored
                if not any(tok in ref.name.lower() for tok in DETAIL)]
    if not hero_set:
        hero_set = scored
    # Prefer the listed order's first hero ref for the overlay, but pick the
    # highest IoU among hero-like photos (not case/speaker/camera crops).
    best_row, mask_a, mask_b, _ = max(hero_set, key=lambda x: x[0]["iou"])
    best = {**best_row, "still_mask": mask_a, "ref_mask": mask_b}
    overlay = overlay_image(still, best["still_mask"], best["ref_mask"])
    out_dir = ROOT / "out" / oid / "likeness"
    out_dir.mkdir(parents=True, exist_ok=True)
    overlay_path = out_dir / "overlay.jpg"
    overlay.save(overlay_path, quality=90)
    best_iou = best["iou"]
    status = "pass"
    if best_iou < FAIL_IOU:
        status = "fail"
    elif best_iou < WARN_IOU:
        status = "warn"
    report = {
        "id": oid,
        "still": str(still_file),
        "best_ref": best["ref"],
        "best_iou": best_iou,
        "status": status,
        "fail_below": FAIL_IOU,
        "warn_below": WARN_IOU,
        "scores": rows,
        "overlay": str(overlay_path),
        "pass": status != "fail",
    }
    (out_dir / "likeness.json").write_text(json.dumps(report, indent=1))
    report["report"] = str(out_dir / "likeness.json")
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("storyboard")
    ap.add_argument("--still", help="hero still (defaults to contact-sheet hook or stills_1080)")
    ap.add_argument("--ref", help="single reference photo (defaults to all likeness.references)")
    args = ap.parse_args(argv)
    path = Path(args.storyboard)
    if not path.is_absolute():
        path = (ROOT / path) if (ROOT / path).exists() else path
    still = Path(args.still) if args.still else None
    if still and not still.is_absolute():
        still = (ROOT / still) if (ROOT / still).exists() else still
    ref = Path(args.ref) if args.ref else None
    if ref and not ref.is_absolute():
        ref = (ROOT / ref) if (ROOT / ref).exists() else ref
    try:
        rep = run(path, still, ref)
    except Exception as e:
        print(json.dumps({"exit": 2, "error": str(e)[:600]}))
        return 2
    print(f"{rep['id']}: LIKENESS {rep['status'].upper()}  IoU {rep['best_iou']:.3f}  "
          f"vs {Path(rep['best_ref']).name}")
    print(f"  still    {rep['still']}")
    print(f"  overlay  {rep['overlay']}")
    for row in rep["scores"]:
        print(f"  {row['iou']:.3f}  {Path(row['ref']).name}")
    return 0 if rep["pass"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
