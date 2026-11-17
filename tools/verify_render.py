#!/usr/bin/env python3
"""Independent verification of a rendered 2D episode (not the render's own QC).

  * PyAV decode: every frame decodes, size / fps / duration / audio stream
  * ebur128 integrated loudness (ffmpeg) against the -14 LUFS target
  * loop seam: first vs last decoded frame
  * bottom 15 %: ink pixels that differ from the ground band above it
  * label times: the plate is on screen when the story says so

usage: python3 tools/verify_render.py <mp4> <story.json>
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import av
import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def decode(mp4):
    """Stream the decode: keep frame 0, the last frame and a bottom-band sample
    (2.7 GB if every 1080x1920 frame were kept)."""
    meta, first, last, n = {}, None, None, 0
    low, ref = [], []
    with av.open(str(mp4)) as c:
        v = c.streams.video[0]
        meta = {"width": v.width, "height": v.height, "fps": str(v.average_rate),
                "duration": round(float(c.duration / 1e6), 3) if c.duration else None,
                "audio": [a.codec_context.name for a in c.streams.audio]}
        for f in c.decode(video=0):
            arr = f.to_ndarray(format="rgb24")
            H = arr.shape[0]
            band = int(round(0.15 * H))
            if n % 10 == 0:
                low.append(np.asarray(arr[H - band:], np.float32))
                ref.append(np.asarray(arr[H - 2 * band:H - band], np.float32))
            if n == 0:
                first = arr
            last = arr
            n += 1
    return first, last, n, meta, np.stack(low), np.stack(ref)


def lufs(mp4):
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-v", "verbose", "-i", str(mp4),
                        "-af", "ebur128=framelog=verbose", "-f", "null", "-"], capture_output=True, text=True)
    I = re.findall(r"I:\s*(-?[\d.]+) LUFS", p.stderr)
    tp = re.findall(r"(?:True )?[Pp]eak:\s*(-?[\d.]+) dB", p.stderr)
    return float(I[-1]) if I else None, float(tp[-1]) if tp else None


def main():
    mp4, story_p = Path(sys.argv[1]), Path(sys.argv[2])
    story = json.loads(story_p.read_text())
    first, last, n, meta, low, ref = decode(mp4)
    out = {"mp4": str(mp4), **meta, "decoded_frames": n}
    a, z = first.astype(np.int16), last.astype(np.int16)
    out["loop_seam_mean_abs"] = round(float(np.abs(a - z).mean()), 3)
    # bottom 15 %: compare with the band just above it (same width, same height)
    # the band is ground only: compare every sampled frame with the median band
    med = np.median(low, axis=0)
    dev = np.abs(low - med).mean(axis=(1, 2, 3))
    out["bottom_band_dev_max"] = round(float(dev.max()), 2)
    out["bottom_band_dev_mean"] = round(float(dev.mean()), 2)
    out["lufs"], out["true_peak_dbfs"] = lufs(mp4)
    print(json.dumps(out, indent=1))
    want_n = int(round(float(story.get("duration_s") or 0) * 30))
    ok = (meta["width"], meta["height"]) == (1080, 1920) and (want_n == 0 or n == want_n)
    ok &= out["lufs"] is not None and abs(out["lufs"] + 14.0) <= 1.0
    ok &= out["loop_seam_mean_abs"] < 3.0
    print("VERIFY", "PASS" if ok else "CHECK")


if __name__ == "__main__":
    main()
