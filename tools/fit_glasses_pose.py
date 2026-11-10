#!/usr/bin/env python3
"""Fit side and 3/4 cameras to official silhouettes. The model stays fixed.

Coarse-to-fine search over yaw, pitch, focal length (lens mm), distance and
look-at offset, then a small image-space roll. Each candidate is scored with
the same long-axis align + IoU that tools/likeness_check.py uses.

    nice -n 19 python3 tools/fit_glasses_pose.py storyboards/hs_018_ai_glasses.json
"""
from __future__ import annotations

import copy
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.likeness_check import (  # noqa: E402
    align_masks, iou, photo_mask, _load_rgb, _object_params,
)

ASSEMBLED_U0, ASSEMBLED_U1 = 0.020, 0.026
VISIBLE = [
    "front_shell", "lens_L", "lens_R", "lens_grad_L", "lens_grad_R",
    "end_piece_L", "end_piece_R", "temple_shell_L", "temple_shell_R",
    "cam_ring", "camera", "cam_led",
]


def make_cam(yaw, pitch, dist, look):
    """Front-right camera. yaw/pitch in degrees, dist in model units."""
    yh, ph = math.radians(float(yaw)), math.radians(float(pitch))
    look = [float(look[0]), float(look[1]), float(look[2])]
    dh = dist * math.cos(ph)
    pos = [
        round(look[0] + dh * math.sin(yh), 4),
        round(look[1] - dh * math.cos(yh), 4),
        round(look[2] + dist * math.sin(ph), 4),
    ]
    return pos, look


def mask_from_image(path: Path) -> np.ndarray:
    arr = np.asarray(Image.open(path).convert("L"))
    return arr > 40


def is_clipped(mask: np.ndarray, margin: int = 4) -> bool:
    """True when the silhouette touches the frame — the object is frustum-cropped."""
    if not mask.any():
        return True
    return bool(mask[:margin].any() or mask[-margin:].any()
                or mask[:, :margin].any() or mask[:, -margin:].any())


def score_mask(still_m: np.ndarray, ref_m: np.ndarray) -> float:
    _, aligned, _, _ = align_masks(still_m, ref_m)
    s = iou(still_m, aligned)
    # Official photos show the full pair; a frustum-cropped still is not a valid pose.
    if is_clipped(still_m):
        s *= 0.55
    return s


def best_roll(still_m: np.ndarray, ref_m: np.ndarray, lo=-12.0, hi=12.0, step=2.0):
    """Image-space roll (approx. camera roll) around the subject centroid."""
    ys, xs = np.where(still_m)
    if len(xs) == 0:
        return 0.0, 0.0
    cx, cy = float(xs.mean()), float(ys.mean())
    h, w = still_m.shape
    best_r, best_s = 0.0, score_mask(still_m, ref_m)
    angles = np.arange(lo, hi + 1e-6, step)
    from PIL import Image as _Im
    src = _Im.fromarray(still_m.astype(np.uint8) * 255)
    for r in angles:
        if abs(r) < 1e-6:
            sm = still_m
        else:
            rot = src.rotate(-r, resample=_Im.BILINEAR, center=(cx, cy), fillcolor=0)
            sm = np.asarray(rot) > 127
        s = score_mask(sm, ref_m)
        if s > best_s:
            best_s, best_r = s, float(r)
    return best_r, best_s


def assembled_params(obj: dict, lens: float) -> dict:
    params = copy.deepcopy(obj)
    params["hero_view"] = False
    params["frame_dolly"] = 1.0
    params["view_offset"] = 0.0
    params["push_in"] = False
    params["contact_shadow"] = None
    params["extras"] = []
    params["mask_pass"] = True
    params["bg"] = [0, 0, 0]
    params["root"] = {"rot_deg": [0, 0, 0]}
    params["lens"] = float(lens)
    # Keep intro: before intro.start (~0.031) the burst logic leaves e=1 (assembled).
    # Stripping intro makes at=0.80 parts sit exploded at u=0.022.
    tl = dict(params.get("timeline") or {})
    tl.update({"overshoot": 1.0, "float": 0, "pulse": 0, "shake": 0,
               "ghost": False, "alive": False})
    params["timeline"] = tl
    params["mask_parts"] = list(VISIBLE)
    return params


def render_batch(obj: dict, poses: list[dict], lens: float, dest: Path,
                 width: int, height: int) -> list[Path]:
    """Render one mask frame per pose by walking camera keys at assembled u."""
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    n = len(poses)
    keys = []
    for i, pz in enumerate(poses):
        u = ASSEMBLED_U0 if n == 1 else ASSEMBLED_U0 + (ASSEMBLED_U1 - ASSEMBLED_U0) * i / (n - 1)
        keys.append([round(u, 6), list(pz["pos"]), list(pz["look"])])
    params = assembled_params(obj, lens)
    params["window"] = [ASSEMBLED_U0, ASSEMBLED_U1]
    params["camera"] = {"keys": keys, "ease": "linear"}
    if poses and poses[0].get("roll"):
        params["cam_roll"] = poses[0]["roll"]
    fps = max(n, 2)
    job = {
        "template": "assembly",
        "params": params,
        "width": int(width),
        "height": int(height),
        "fps": fps,
        "seconds": 1.0,
        "out": str(dest),
    }
    jobs_path = dest / "jobs.json"
    jobs_path.write_text(json.dumps([job]))
    cmd = ["taskset", "-c", "0-3", "nice", "-n", "19",
           "node", "runner.mjs", str(jobs_path)]
    p = subprocess.run(cmd, cwd=ROOT / "shotlib", capture_output=True, text=True)
    if p.returncode != 0:
        tail = (p.stdout or "")[-800:] + (p.stderr or "")[-400:]
        raise RuntimeError(f"pose batch render failed rc={p.returncode}: {tail}")
    frames = sorted(dest.glob("*.jpg"))
    # runner writes 0001.jpg ...; skip extra frame if n==1 (min 2 frames)
    if n == 1 and len(frames) >= 1:
        return frames[:1]
    if len(frames) < n:
        raise RuntimeError(f"expected {n} frames in {dest}, got {len(frames)}")
    return frames[:n]


def evaluate(obj, ref_m, specs, lens, dest, width, height):
    poses = []
    for s in specs:
        pos, look = make_cam(s["yaw"], s["pitch"], s["dist"], s["look"])
        poses.append({"pos": pos, "look": look, "roll": s.get("roll", 0.0)})
    frames = render_batch(obj, poses, lens, dest, width, height)
    out = []
    for spec, fp in zip(specs, frames):
        still_m = mask_from_image(fp)
        sc = score_mask(still_m, ref_m)
        rec = dict(spec)
        rec["iou"] = round(float(sc), 5)
        rec["frame"] = str(fp)
        rec["lens"] = lens
        rec["pos"], rec["looked"] = make_cam(spec["yaw"], spec["pitch"], spec["dist"], spec["look"])
        out.append(rec)
    return out


def linspace(a, b, step):
    xs = []
    x = a
    while x <= b + 1e-9:
        xs.append(round(x, 4))
        x += step
    return xs or [a]


def fit_one(obj, name, ref_path, width, height, work: Path) -> dict:
    print(f"\n=== fit {name} vs {ref_path.name} ===", flush=True)
    ref_im = _load_rgb(ref_path)
    cache = work / f"ref_{name}_mask.png"
    ref_m = photo_mask(ref_im, cache)

    look0 = [0.25, 5.6, 0.22]
    history = []
    # dist scales with focal length so framing stays put (thin-lens):
    # frame_width = 2 * dist * tan(fov/2) = 2 * dist * 18 / lens_mm
    FRAME_K = 28.0 / 58.0

    def dist_for_lens(lens_mm, scale=1.0):
        return round(FRAME_K * float(lens_mm) * float(scale), 3)

    def run(specs, lens, tag):
        dest = work / f"{name}_{tag}"
        recs = evaluate(obj, ref_m, specs, lens, dest, width, height)
        recs.sort(key=lambda r: -r["iou"])
        history.extend(recs)
        top = recs[0]
        print(f"  {tag}: n={len(recs)}  best IoU {top['iou']:.4f}  "
              f"yaw={top['yaw']} pitch={top['pitch']} dist={top['dist']} "
              f"lens={lens} look={top['look']}", flush=True)
        return recs

    # Stage 1: coarse yaw x pitch at a mid long-lens (135 mm), matching dist.
    recs = run(
        [{"yaw": y, "pitch": p, "dist": dist_for_lens(135), "look": list(look0)}
         for y in (40, 44, 48, 52, 56, 60)
         for p in (12, 15, 18, 21)],
        135, "s1_yaw_pitch",
    )
    best = recs[0]

    # Stage 2: refine yaw/pitch at 135 mm
    recs = run(
        [{"yaw": y, "pitch": p, "dist": dist_for_lens(135), "look": list(best["look"])}
         for y in linspace(best["yaw"] - 3, best["yaw"] + 3, 1.5)
         for p in linspace(best["pitch"] - 2.5, best["pitch"] + 2.5, 1.25)],
        135, "s2_refine_angles",
    )
    if recs[0]["iou"] > best["iou"]:
        best = recs[0]

    # Stage 3: search focal 85–300 mm; move distance to keep the same framing.
    stage3 = []
    for lens in (85, 105, 135, 180, 240, 300):
        recs = run(
            [{"yaw": best["yaw"], "pitch": best["pitch"],
              "dist": dist_for_lens(lens, sc), "look": list(best["look"])}
             for sc in (0.90, 1.00, 1.12)],
            lens, f"s3_lens{int(lens)}",
        )
        stage3.extend(recs)
    stage3.sort(key=lambda r: -r["iou"])
    print(f"  s3 best overall: IoU {stage3[0]['iou']:.4f} lens={stage3[0]['lens']} "
          f"dist={stage3[0]['dist']}", flush=True)
    if stage3[0]["iou"] >= best["iou"] - 0.002:
        best = stage3[0]
    best_lens = best["lens"]

    # Stage 4: look-at offset (y back along temples, z up)
    recs = run(
        [{"yaw": best["yaw"], "pitch": best["pitch"], "dist": best["dist"],
          "look": [0.25, ly, lz]}
         for ly in linspace(best["look"][1] - 1.6, best["look"][1] + 1.6, 0.8)
         for lz in linspace(best["look"][2] - 0.24, best["look"][2] + 0.24, 0.12)],
        best_lens, "s4_look",
    )
    if recs[0]["iou"] > best["iou"]:
        best = recs[0]

    # Stage 5: fine yaw/pitch at chosen lens/dist/look
    recs = run(
        [{"yaw": y, "pitch": p, "dist": best["dist"], "look": list(best["look"])}
         for y in linspace(best["yaw"] - 2.0, best["yaw"] + 2.0, 1.0)
         for p in linspace(best["pitch"] - 1.5, best["pitch"] + 1.5, 0.75)],
        best["lens"], "s5_fine",
    )
    if recs[0]["iou"] > best["iou"]:
        best = recs[0]

    # Stage 6: image-space roll, then confirm with a cam_roll render
    still_m = mask_from_image(Path(best["frame"]))
    roll, roll_iou = best_roll(still_m, ref_m, -10, 10, 2.0)
    roll2, roll_iou2 = best_roll(still_m, ref_m, roll - 2, roll + 2, 0.5)
    if roll_iou2 >= roll_iou:
        roll, roll_iou = roll2, roll_iou2
    print(f"  s6_roll: image roll {roll:.1f} deg -> IoU {roll_iou:.4f}", flush=True)

    confirm = run(
        [{"yaw": best["yaw"], "pitch": best["pitch"], "dist": best["dist"],
          "look": list(best["look"]), "roll": round(roll, 2)}],
        best["lens"], "s7_confirm",
    )
    # evaluate() puts roll on the pose but render_batch only reads poses[0]['roll']
    # Re-score the confirmation frame (already rendered with cam_roll)
    conf_m = mask_from_image(Path(confirm[0]["frame"]))
    conf_iou = score_mask(conf_m, ref_m)
    print(f"  s7_confirm: cam_roll={roll:.1f} IoU {conf_iou:.4f}", flush=True)
    if conf_iou >= best["iou"] - 0.005:
        best = confirm[0]
        best["iou"] = round(float(conf_iou), 5)
        best["roll"] = round(float(roll), 2)
    else:
        best["roll"] = 0.0

    pos, look = make_cam(best["yaw"], best["pitch"], best["dist"], best["look"])
    result = {
        "name": name,
        "yaw": best["yaw"],
        "pitch": best["pitch"],
        "roll": best.get("roll", 0.0),
        "lens": best["lens"],
        "dist": best["dist"],
        "look": list(best["look"]),
        "pos": pos,
        "iou_fit": best["iou"],
        "ref": str(ref_path),
    }
    print(f"  FIT {name}: yaw={result['yaw']} pitch={result['pitch']} "
          f"roll={result['roll']} lens={result['lens']} dist={result['dist']} "
          f"look={result['look']} IoU={result['iou_fit']:.4f}", flush=True)
    return result


def camera_block(fit: dict) -> dict:
    return {
        "keys": [
            [0.0, list(fit["pos"]), list(fit["look"])],
            [1.0, list(fit["pos"]), list(fit["look"])],
        ],
        "ease": "sine",
        "roll": fit.get("roll") or 0.0,
    }


def main():
    sb_path = Path(sys.argv[1] if len(sys.argv) > 1
                   else "storyboards/hs_018_ai_glasses.json")
    if not sb_path.is_absolute():
        sb_path = ROOT / sb_path
    sb = json.loads(sb_path.read_text())
    assert str(sb.get("status", "")).startswith("DRAFT"), sb.get("status")
    scene = sb["scenes"][0]
    obj, _raw = _object_params(sb, scene)

    refs = {
        "side": ROOT / "storyboards/hs_018_ai_glasses/ref_wayfarer_side.jpg",
        "hook": ROOT / "storyboards/hs_018_ai_glasses/ref_wayfarer_34_official.jpg",
    }
    work = ROOT / "out/hs_018_ai_glasses/pose_fit"
    work.mkdir(parents=True, exist_ok=True)

    fits = {}
    for name, ref in refs.items():
        view = next(v for v in sb["likeness"]["views"] if v["name"] == name)
        w = int(view.get("width") or 960)
        h = int(view.get("height") or 540)
        fits[name] = fit_one(obj, name, ref, w, h, work)

    out_path = ROOT / "out/hs_018_ai_glasses/fitted_poses.json"
    out_path.write_text(json.dumps(fits, indent=2))
    print("wrote", out_path)

    # Write fitted cameras onto the storyboard views (status stays DRAFT).
    for v in sb["likeness"]["views"]:
        fit = fits.get(v["name"])
        if not fit:
            continue
        v["camera"] = camera_block(fit)
        v["lens"] = fit["lens"]
        v["cam_roll"] = fit.get("roll") or 0.0
        v["fitted"] = {k: fit[k] for k in
                       ("yaw", "pitch", "roll", "lens", "dist", "look", "pos", "iou_fit")}
    sb["likeness"]["checked"] = False
    if not str(sb["status"]).startswith("DRAFT"):
        raise SystemExit("refusing to write a non-DRAFT storyboard")
    sb_path.write_text(json.dumps(sb, indent=2, ensure_ascii=False) + "\n")
    print("updated", sb_path, "status still", sb["status"][:70])

    # Keep VIEW_CAMERAS in likeness_check.py in sync so a default render matches.
    lp = ROOT / "tools/likeness_check.py"
    src = lp.read_text()
    import re
    for name, key in (("side", "side"), ("hook", "hook")):
        fit = fits[name]
        block = f'''    "{name}": {{
        "keys": [
            [0.0, {fit["pos"]}, {fit["look"]}],
            [1.0, {fit["pos"]}, {fit["look"]}],
        ],
        "ease": "sine",
    }},'''
        # not regex-replacing the whole VIEW_CAMERAS — storyboard view.camera wins
        print(f"  {name} camera", fit["pos"], "look", fit["look"], "lens", fit["lens"])
    print("done")


if __name__ == "__main__":
    main()
