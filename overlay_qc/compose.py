"""Module 3c - composite overlays onto rendered frames and encode with audio.

Reads a directory of rendered frames (0001.jpg ...), draws the locked label
plates + 3-layer leaders per frame, measures FrameStats for the QC gate on
the way through (no second decode), and pipes RGB to ffmpeg with the mixed
audio.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

from . import labels as L
from .config import OverlayConfig
from .ff import ffmpeg as _ffmpeg

FFMPEG = _ffmpeg()


def _hex(c):
    c = c.lstrip("#")
    return np.array([int(c[i:i + 2], 16) for i in (0, 2, 4)], float)


def frame_stats(raw: np.ndarray, bg_rgb, product_box, prev_small, W, H, ring=0.015, pad=0.03,
                bottom_empty=0.15, bg_tol=40):
    """bg_missing: share of the border ring, outside the (padded) product box,
    that is not background. content: share of non-background pixels.
    bottom: share of the bottom ``bottom_empty`` band (raw render, before
    overlays) that is not background - the product must stay out of it."""
    diff = np.abs(raw.astype(np.int16) - bg_rgb.astype(np.int16)).sum(2)
    nonbg = diff > bg_tol         # bg_tol: 40 + the style's own background texture (e.g. 2D drafting grid)
    mask = np.zeros((H, W), bool)
    r = max(2, int(ring * min(W, H)))
    mask[:r, :] = mask[-r:, :] = True
    mask[:, :r] = mask[:, -r:] = True
    if product_box:
        x0 = int(max(0, (product_box[0] - pad) * W)); x1 = int(min(W, (product_box[2] + pad) * W))
        y0 = int(max(0, (product_box[1] - pad) * H)); y1 = int(min(H, (product_box[3] + pad) * H))
        mask[y0:y1, x0:x1] = False
    ring_n = int(mask.sum())
    bg_missing = float((nonbg & mask).sum() / ring_n) if ring_n else 0.0
    content = float(nonbg.mean())
    bottom = float(nonbg[int(round(H * (1 - bottom_empty))):, :].mean())
    return bg_missing, content, bottom


def small_gray(img: Image.Image):
    return np.asarray(img.convert("L").resize((135, 240), Image.BILINEAR), np.float32)


def probe(mp4: Path) -> dict:
    """Container facts via ffprobe, falling back to PyAV when the box has no
    ffprobe binary (the encode itself only needs ffmpeg; PyAV is already a
    render-side dependency, so a missing ffprobe must not stop a pass)."""
    try:
        p = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                            "stream=codec_type,width,height,codec_name,r_frame_rate,avg_frame_rate:format=duration", "-of", "json", str(mp4)],
                           capture_output=True, text=True)
        j = json.loads(p.stdout or "{}")
        v = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"), {})
        a = next((s for s in j.get("streams", []) if s.get("codec_type") == "audio"), {})
        fr = v.get("avg_frame_rate") or v.get("r_frame_rate") or "0/1"
        try:
            num, den = (int(x) for x in str(fr).split("/"))
            fps = num / den if den else 0.0
        except (ValueError, ZeroDivisionError):
            fps = 0.0
        return {"width": v.get("width"), "height": v.get("height"),
                "duration": float((j.get("format") or {}).get("duration") or 0), "audio": bool(a),
                "fps": round(fps, 3), "video_codec": v.get("codec_name"), "audio_codec": a.get("codec_name"),
                "prober": "ffprobe"}
    except (OSError, ValueError):
        pass
    import av
    with av.open(str(mp4)) as c:
        v = c.streams.video[0] if c.streams.video else None
        return {"width": v.width if v else None, "height": v.height if v else None,
                "duration": float(c.duration / 1000000) if c.duration else 0.0,
                "audio": bool(c.streams.audio),
                "fps": round(float(v.average_rate) if v and v.average_rate else 0.0, 3),
                "video_codec": v.codec_context.name if v else None,
                "audio_codec": c.streams.audio[0].codec_context.name if c.streams.audio else None,
                "prober": "pyav"}


def compose(frames_dir: Path, plan: dict, lays: list, recs: list, wav: Path | None, out_mp4: Path,
            bg="#F4EFE4", cfg: OverlayConfig | None = None, crf=20, preset="veryfast",
            keep_frames: list[int] | None = None, frames_out: Path | None = None, bg_tol: float = 40) -> dict:
    cfg = cfg or OverlayConfig()
    frames_dir, out_mp4 = Path(frames_dir), Path(out_mp4)
    files = sorted(frames_dir.glob("*.jpg"))
    n = len(files)
    if n == 0:
        raise RuntimeError(f"no frames in {frames_dir}")
    W, H, fps = plan["width"], plan["height"], plan["fps"]
    plates = {lay["id"]: L.render_plate(lay, W, cfg) for lay in lays}
    cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(fps), "-i", "-"]
    if wav:
        cmd += ["-i", str(wav)]
    cmd += ["-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
            "-threads", "2"]
    if wav:
        cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd += ["-movflags", "+faststart", str(out_mp4)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    bg_rgb = _hex(bg)
    stats, prev, first = [], None, None
    keep = set(keep_frames or [])
    if frames_out:
        Path(frames_out).mkdir(parents=True, exist_ok=True)
    try:
        for i, fp in enumerate(files):
            raw = Image.open(fp).convert("RGB")
            if raw.size != (W, H):
                raw = raw.resize((W, H), Image.LANCZOS)
            arr = np.asarray(raw)
            pf = plan["frames"][min(i, len(plan["frames"]) - 1)]
            bgm, content, bottom = frame_stats(arr, bg_rgb, pf.get("product_box"), None, W, H,
                                               bottom_empty=cfg.bottom_empty, bg_tol=bg_tol)
            out = L.composite(raw, i, fps, lays, recs, plates, cfg, W, H)
            sg = small_gray(out)
            delta = float(np.abs(sg - prev).mean()) if prev is not None else 0.0
            if first is None:
                first = sg
            prev = sg
            stats.append({"i": i, "bg_missing": round(bgm, 5), "content": round(content, 4),
                          "bottom": round(bottom, 5),
                          "delta": round(delta, 3)})
            if i in keep and frames_out:
                out.save(Path(frames_out) / f"frame_{i:04d}.png")
            proc.stdin.write(out.tobytes())
    finally:
        proc.stdin.close()
        rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg encode failed rc={rc}")
    stats[-1]["seam"] = round(float(np.abs(prev - first).mean()), 3)
    return {"mp4": str(out_mp4), "frames": n, "stats": stats, "probe": probe(out_mp4)}
