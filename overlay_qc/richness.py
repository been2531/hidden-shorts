"""Audio richness / fullness measures for the formula gate rules.audio_richness.

  bands     per 1 s window: octave bands 63..8k Hz whose energy is within
            30 dB of the window's loudest band (a thin synth tick or a lone
            sine fills 1-3 bands; layered foley + room bed fills 6-8)
  thirds    loudness of each third (energy mean of ebur128 momentary, LUFS)
            minus the integrated loudness
  floor     10th percentile of momentary loudness minus integrated
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import numpy as np

BANDS = [63, 125, 250, 500, 1000, 2000, 4000, 8000]


def _pcm(path, sr=32000):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.float32), sr


def band_counts(path, win_s=1.0, hop_s=0.5, rel_db=30.0) -> list:
    x, sr = _pcm(path)
    n, h = int(win_s * sr), int(hop_s * sr)
    out = []
    f = np.fft.rfftfreq(n, 1 / sr)
    for i0 in range(0, max(1, len(x) - n + 1), h):
        seg = x[i0:i0 + n]
        if len(seg) < n:
            break
        S = np.abs(np.fft.rfft(seg * np.hanning(n))) ** 2
        e = np.array([S[(f >= b / 2 ** 0.5) & (f < b * 2 ** 0.5)].sum() for b in BANDS]) + 1e-20
        db = 10 * np.log10(e)
        out.append(int((db >= db.max() - rel_db).sum()) if db.max() > -150 else 0)
    return out


def momentary(path) -> tuple[list, float]:
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-v", "verbose", "-i", str(path), "-af", "ebur128=framelog=verbose",
                        "-f", "null", "-"], capture_output=True, text=True)
    M = [float(m) for m in re.findall(r"M:\s*(-?[\d.]+|-inf)", p.stderr) if m != "-inf"]
    I = re.findall(r"I:\s*(-?[\d.]+) LUFS", p.stderr)
    return M, float(I[-1]) if I else float("nan")


def measure(path) -> dict:
    path = Path(path)
    bc = band_counts(path)
    M, I = momentary(path)
    M = np.array(M) if M else np.array([-70.0])
    thirds = []
    for k in range(3):
        seg = M[k * len(M) // 3:(k + 1) * len(M) // 3]
        seg = seg[seg > -70]
        thirds.append(round(float(10 * np.log10(np.mean(10 ** (seg / 10)))) - I, 2) if len(seg) else -99.0)
    return {"bands_per_window": bc, "bands_min": min(bc) if bc else 0, "bands_median": float(np.median(bc)) if bc else 0,
            "thirds_dev_lu": thirds, "integrated": I,
            "floor_drop_lu": round(float(np.percentile(M[M > -70], 10)) - I, 2) if (M > -70).any() else -99.0}


def gate(m: dict, g: dict) -> list:
    why = []
    bc = m["bands_per_window"]
    if bc:
        frac = sum(1 for b in bc if b >= g["min_bands"]) / len(bc)
        if frac < g["min_bands_window_frac"] - 1e-6:
            why.append(f"qc: episode formula audio richness {frac:.2f} of windows have >= {g['min_bands']} bands "
                       f"< {g['min_bands_window_frac']:.2f} (min {m['bands_min']})")
    for k, d in enumerate(m["thirds_dev_lu"]):
        if abs(d) > g["max_third_dev_lu"] + 1e-6:
            why.append(f"qc: episode formula audio third {k + 1} loudness {d:+.1f} LU vs integrated > {g['max_third_dev_lu']:.1f}")
    if m["floor_drop_lu"] < -g["max_floor_drop_lu"] - 1e-6:
        why.append(f"qc: episode formula audio floor {m['floor_drop_lu']:.1f} LU below integrated > {g['max_floor_drop_lu']:.1f}")
    return why
