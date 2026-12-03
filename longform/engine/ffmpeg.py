#!/usr/bin/env python3
"""ffmpeg - the encoder and the probe, resolved in one place.

The render box had a box-only ffmpeg path, a system one and a `bin/ffprobe` shim;
the audio engine had its own list with the box path first.  A CI runner has
whatever imageio-ffmpeg ships (a pinned, self-contained binary) and apt's ffprobe.

  ffmpeg_exe()   LONGFORM_FFMPEG, else imageio-ffmpeg's bundled build.
  ffprobe_exe()  LONGFORM_FFPROBE, else `ffprobe` on PATH, else None - callers
                 that only need a duration read it from `ffmpeg -i` instead.
"""
from __future__ import annotations

import os
import shutil


def ffmpeg_exe() -> str:
    env = os.environ.get("LONGFORM_FFMPEG") or os.environ.get("AUDIO_ENGINE_FF")
    if env:
        if not os.path.isfile(env):
            raise FileNotFoundError(f"LONGFORM_FFMPEG/AUDIO_ENGINE_FF points at a missing file: {env}")
        return env
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def ffprobe_exe() -> str | None:
    env = os.environ.get("LONGFORM_FFPROBE")
    if env:
        if not os.path.isfile(env):
            raise FileNotFoundError(f"LONGFORM_FFPROBE points at a missing file: {env}")
        return env
    return shutil.which("ffprobe")


def version_line() -> str:
    """The exact encoder build - recorded in the QA sidecar for reproducible runs."""
    import subprocess
    try:
        r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-version"], capture_output=True, text=True)
        return (r.stdout or r.stderr).splitlines()[0].strip()
    except Exception as e:
        return f"unavailable: {type(e).__name__}: {e}"
