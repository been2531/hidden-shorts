"""Frame loop for hybrid episodes: stock Ken Burns / 2D cutaway / scan wipe,
synced captions and overlays, piped straight into H.264 + AAC.

    info = render(story, timeline, layers, W, H, fps, out_mp4, wav, caps)

``layers`` maps a segment id to a prepared source:
  {"kind": "stock", "stills": [Still, ...], "moves": [move, ...], "cut_at": [f...]}
  {"kind": "cutaway", "frames_dir": Path, "n": int}
Frame stats (mean luma, frame-to-frame delta) are collected on the way through
so the QC gate measures exactly what was encoded.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

from overlay_qc.ff import ffmpeg as _ffmpeg

from . import overlays as OV

FFMPEG = _ffmpeg()


def _seg_at(timeline: dict, t: float) -> int:
    segs = timeline["segments"]
    for i, s in enumerate(segs):
        if s["t0"] <= t < s["t1"]:
            return i
    return len(segs) - 1


def _stock_frame(layer: dict, u: float) -> Image.Image:
    stills, moves = layer["stills"], layer.get("moves") or [{}] * len(layer["stills"])
    cuts = layer.get("cut_at") or []
    if len(stills) == 1:
        return stills[0].frame(u, moves[0])
    # several stills in one narration chunk: hard cuts at the given fractions
    bounds = [0.0] + [float(c) for c in cuts] + [1.0]
    if len(bounds) != len(stills) + 1:
        bounds = [i / len(stills) for i in range(len(stills) + 1)]
    for i, st in enumerate(stills):
        a, b = bounds[i], bounds[i + 1]
        if u < b or i == len(stills) - 1:
            return st.frame(min(1.0, max(0.0, (u - a) / max(1e-6, b - a))), moves[i] if i < len(moves) else {})
    return stills[-1].frame(u, moves[-1] if moves else {})


def _cutaway_frame(layer: dict, u: float, n: int) -> Image.Image:
    idx = min(layer["n"] - 1, max(0, int(round(u * (layer["n"] - 1)))))
    return Image.open(Path(layer["frames_dir"]) / f"{idx + 1:04d}.jpg").convert("RGB")


def _layer_frame(layer: dict, u: float) -> Image.Image:
    if layer["kind"] == "cutaway":
        return _cutaway_frame(layer, u, layer["n"])
    return _stock_frame(layer, u)


def frame_at(story: dict, timeline: dict, layers: dict, t: float, fps: int) -> Image.Image:
    segs = timeline["segments"]
    i = _seg_at(timeline, t)
    s = segs[i]
    u = (t - s["t0"]) / max(1e-6, s["dur"])
    base = _layer_frame(layers[s["id"]], min(1.0, max(0.0, u)))
    tr = float(story.get("transition_s", 0.22))
    # scan wipe across a segment boundary (both directions)
    if i > 0 and t < s["t0"] + tr:
        p = segs[i - 1]
        pu = 1.0 - 0.02
        prev = _layer_frame(layers[p["id"]], pu)
        base = OV.scan_wipe(prev, base, (t - s["t0"]) / (2 * tr), base.width, base.height, story.get("_style"))
    elif i + 1 < len(segs) and t > s["t1"] - tr:
        nxt_base = _layer_frame(layers[segs[i + 1]["id"]], 0.0)
        base = OV.scan_wipe(base, nxt_base, 0.5 + (t - (s["t1"] - tr)) / (2 * tr), base.width, base.height,
                            story.get("_style"))
    return base


def render(story: dict, timeline: dict, layers: dict, W: int, H: int, fps: int, out_mp4: Path, wav: Path | None,
           caps, log=print, crf: int = 18, preset: str = "slow", on_frame=None) -> dict:
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    n = int(round(float(timeline["duration_s"]) * fps))
    cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(fps), "-i", "-"]
    if wav:
        cmd += ["-i", str(wav)]
    cmd += ["-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p", "-threads", "2"]
    if wav:
        cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd += ["-movflags", "+faststart", str(out_mp4)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    stats, prev = [], None
    chunks = timeline["chunks"]
    for i in range(n):
        t = i / fps
        img = frame_at(story, timeline, layers, t, fps)
        # per-segment overlays / notes
        for seg in timeline["segments"]:
            for ov in seg.get("overlay") or []:
                a0 = float(ov.get("t0", seg["t0"]))
                a1 = float(ov.get("t1", seg["t1"]))
                if not (a0 <= t < a1):
                    continue
                uu = (t - a0) / max(1e-6, a1 - a0)
                fade = min(1.0, (t - a0) / 0.25, max(0.0, (a1 - t) / 0.25))
                if ov.get("kind") == "signal_burst":
                    img = OV.signal_burst(img, uu, W, H, story.get("_style"), label=ov.get("label"),
                                          cy=float(ov.get("cy", 0.40)), alpha=fade)
            for nt in seg.get("note") or []:
                a0 = float(nt.get("t0", seg["t0"]))
                a1 = float(nt.get("t1", seg["t1"]))
                if a0 <= t < a1:
                    img = OV.note(img, nt.get("text") or "", W, H, story.get("_style"),
                                  y=float(nt.get("y", 0.075)))
        if (seg := timeline["segments"][_seg_at(timeline, t)]) and seg.get("kind") == "stock" and story.get("_vignette", True):
            img = OV.vignette(img, W, H)
        for c in chunks:
            if c["t0"] <= t < c["t1"]:
                img = caps.draw(img, c, t)
                break
        arr = np.asarray(img.convert("RGB"))
        g = np.asarray(img.convert("L").resize((135, 240), Image.BILINEAR), np.float32)
        b0, b1 = int(caps.band[0] * H), int(caps.band[1] * H)
        stats.append({"i": i, "luma": round(float(arr.mean()), 2), "band_luma": round(float(arr[b0:b1].mean()), 2),
                      "delta": round(float(np.abs(g - prev).mean()) if prev is not None else 0.0, 3),
                      "seg": _seg_at(timeline, t)})
        prev = g
        if on_frame and i % 30 == 0:
            on_frame(i, n, img)
        proc.stdin.write(arr.tobytes())
    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"encode failed rc={rc}")
    from overlay_qc.compose import probe
    return {"mp4": str(out_mp4), "frames": n, "stats": stats, "probe": probe(out_mp4)}
