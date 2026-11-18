"""Locate the ffmpeg / ffprobe binaries for a bare box.

The render modules used to call ``ffmpeg`` / ``ffprobe`` by name, which is the
right thing only when the box has them on PATH.  On a bare worker they are not
installed system-wide; imageio-ffmpeg already ships an ffmpeg next to PyAV, so
resolve that instead of failing the whole render at the audio-mix step
(overlay_qc/compose.probe already fell back to PyAV for ffprobe).

Order: $HS_FFMPEG / $HS_FFPROBE override -> PATH -> imageio-ffmpeg -> the bare
name (so the original error still surfaces if nothing at all is installed).
"""
from __future__ import annotations

import os
import shutil


def _resolve(env: str, name: str, imageio: bool) -> str:
    p = os.environ.get(env)
    if p:
        return p
    p = shutil.which(name)
    if p:
        return p
    if imageio:
        try:
            import imageio_ffmpeg
            return imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            pass
    return name


def ffmpeg() -> str:
    return _resolve("HS_FFMPEG", "ffmpeg", True)


def ffprobe() -> str:
    return _resolve("HS_FFPROBE", "ffprobe", False)
