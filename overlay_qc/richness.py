"""Audio richness / fullness measures for the formula gate rules.audio_richness.

  bands     per 1 s window: octave bands 63..8k Hz whose energy is within
            30 dB of the window's loudest band (a thin synth tick or a lone
            sine fills 1-3 bands; layered foley + room bed fills 6-8)
  thirds    loudness of each third (energy mean of ebur128 momentary, LUFS)
            minus the integrated loudness
  floor     10th percentile of momentary loudness minus integrated
  salience  (review_1117c: hs_103 "near-silent, isolated beeps" at -14 LUFS
            with 6-8 bands - steady noise beds fill every band and the
            loudness, so band count and LUFS could not see it)
            low_share       energy share below 120 Hz (a 55 Hz drone that
                            phone speakers cannot play ate 80% of the mix)
            dc              |mean| of the mix
            onset_rate      perceptual onsets per second in each third
            event_contrast  median dB an onset rises above the 1 s bed before it
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import numpy as np

from .ff import ffmpeg as _ffmpeg

FFMPEG = _ffmpeg()

BANDS = [63, 125, 250, 500, 1000, 2000, 4000, 8000]


def _pcm(path, sr=32000):
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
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
    p = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-v", "verbose", "-i", str(path), "-af", "ebur128=framelog=verbose",
                        "-f", "null", "-"], capture_output=True, text=True)
    M = [float(m) for m in re.findall(r"M:\s*(-?[\d.]+|-inf)", p.stderr) if m != "-inf"]
    I = re.findall(r"I:\s*(-?[\d.]+) LUFS", p.stderr)
    return M, float(I[-1]) if I else float("nan")


def salience(path) -> dict:
    from scipy.signal import stft
    x, sr = _pcm(path)
    x = x.astype(float)
    if len(x) < sr:
        return {"low_share": 1.0, "dc": 0.0, "onset_rate": [0, 0, 0], "event_contrast_db": 0.0, "onsets": 0}
    S = np.abs(np.fft.rfft(x - x.mean())) ** 2
    fr = np.fft.rfftfreq(len(x), 1 / sr)
    low = float(S[fr < 120].sum() / max(1e-20, S.sum()))
    f, t, Z = stft(x, sr, nperseg=1024, noverlap=768)
    Pb = np.abs(Z[(f >= 300) & (f <= 8000)]) ** 2 + 1e-12
    flux = np.maximum(0, np.diff(np.log(Pb), axis=1)).mean(0)
    thr = np.median(flux) + 2.5 * np.std(flux)
    dt = t[1] - t[0]
    ons = []
    for i in range(1, len(flux) - 1):
        if flux[i] > thr and flux[i] >= flux[i - 1] and flux[i] >= flux[i + 1]:
            if not ons or (i - ons[-1]) * dt > 0.12:
                ons.append(i)
    e = 10 * np.log10(Pb.sum(0))
    con = [float(e[i:i + 4].max() - np.median(e[max(0, i - 32):i])) for i in ons if i > 8]
    T = len(x) / sr
    rate = [round(sum(1 for i in ons if k * T / 3 <= t[i] < (k + 1) * T / 3) / (T / 3), 2) for k in range(3)]
    return {"low_share": round(low, 3), "dc": round(float(abs(x.mean())), 4), "onset_rate": rate,
            "event_contrast_db": round(float(np.median(con)), 1) if con else 0.0, "onsets": len(ons)}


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
            "floor_drop_lu": round(float(np.percentile(M[M > -70], 10)) - I, 2) if (M > -70).any() else -99.0,
            **salience(path)}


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
    if "low_share" in m and g.get("max_low_share") is not None and m["low_share"] > g["max_low_share"] + 1e-6:
        why.append(f"qc: episode formula audio low-end share {m['low_share']:.2f} below 120 Hz > {g['max_low_share']:.2f} "
                   f"(phone speakers cannot play it)")
    if "dc" in m and g.get("max_dc") is not None and m["dc"] > g["max_dc"] + 1e-9:
        why.append(f"qc: episode formula audio DC offset {m['dc']:.3f} > {g['max_dc']:.3f}")
    if g.get("min_onset_rate") is not None:
        for k, r in enumerate(m.get("onset_rate") or []):
            if r < g["min_onset_rate"] - 1e-6:
                why.append(f"qc: episode formula audio third {k + 1} onsets {r:.2f}/s < {g['min_onset_rate']:.2f}/s")
    if g.get("min_event_contrast_db") is not None and m.get("event_contrast_db", 99) < g["min_event_contrast_db"] - 1e-6:
        why.append(f"qc: episode formula audio events rise {m['event_contrast_db']:.1f} dB over the bed "
                   f"< {g['min_event_contrast_db']:.1f} (beds mask the events)")
    return why
