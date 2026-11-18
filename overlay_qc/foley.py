"""Layered foley: real CC0 / public-domain recordings (assets/audio/cc0,
built by tools/build_foley.py) layered with the procedural synth in
overlay_qc.audio, plus a room-tone bed and a short stereo room reverb.

Why (videoReview hs_102 v5: "audio thin and synthetic"): one synthetic
layer per event fills 2-4 octave bands; a recorded transient + a synth body
+ room tone + reverb fills 6-8 and reads as a real object.

Falls back to synth only when the library is missing (never fails a render)."""
from __future__ import annotations

import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np

from .ff import ffmpeg as _ffmpeg

FFMPEG = _ffmpeg()

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "assets" / "audio" / "cc0"
SR = 48000

# kind -> (kenney file prefixes, pitch ratio, sample gain, synth gain)
TRANSIENTS = {
    "clack": (["impactMetal_heavy", "impactPlate_medium"], 1.0, 1.0, 0.45),
    "latch": (["impactMetal_medium", "impactPlate_light"], 1.1, 1.0, 0.4),
    "clunk": (["impactPlate_heavy", "impactMetal_heavy"], 0.8, 1.0, 0.5),
    "snap": (["impactMetal_light", "switch_"], 1.15, 0.9, 0.35),
    "tick": (["tick_", "click_"], 1.0, 0.7, 0.25),
    "click": (["click_", "switch_"], 1.0, 0.8, 0.3),
    "pop": (["toggle_", "drop_"], 1.0, 0.8, 0.3),
    "drip": (["drop_"], 1.35, 0.8, 0.35),
}
BED_SAMPLES = {"gurgle": ["gurgle", "flow"], "whistle": ["whistle"], "suction": ["hydraulic", "hiss"],
               "static": ["static"], "room": ["room"]}


def available() -> bool:
    return (LIB / "beds" / "room.flac").exists() and any((LIB / "kenney").glob("*.ogg"))


@lru_cache(maxsize=256)
def _load(path: str) -> np.ndarray:
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).astype(np.float64)
    pk = np.abs(x).max() or 1.0
    return x / pk


def _resample(x, ratio):
    if abs(ratio - 1) < 1e-3:
        return x
    n = int(len(x) / ratio)
    return np.interp(np.arange(n) * ratio, np.arange(len(x)), x)


def _kenney(prefix, seed):
    fs = sorted((LIB / "kenney").glob(prefix + "*.ogg"))
    if not fs:
        return None
    return _load(str(fs[seed % len(fs)]))


def sfx(kind, dur=None, seed=1, synth=None) -> np.ndarray:
    """Recorded layer(s) + the synth body (``synth`` = overlay_qc.audio.sfx)."""
    syn = synth(kind, dur, seed) if synth else np.zeros(1)
    if not available():
        return syn
    if kind in TRANSIENTS:
        prefs, ratio, gs, gy = TRANSIENTS[kind]
        layers = []
        for k, p in enumerate(prefs):
            x = _kenney(p, seed + k)
            if x is not None:
                layers.append(_resample(x, ratio * (1 + 0.04 * ((seed % 5) - 2))) * (gs if k == 0 else 0.55 * gs))
        n = max([len(syn)] + [len(l) for l in layers])
        out = np.zeros(n)
        for l in layers:
            out[:len(l)] += l
        out[:len(syn)] += gy * syn
        return 0.5 * out          # recorded impacts peak hard: keep the mix's peak-to-loudness sane
    if kind in ("whoosh", "hiss", "slosh"):
        src = {"whoosh": "scan", "hiss": "hiss", "slosh": "gurgle"}[kind]
        d = float(dur or {"whoosh": 0.55, "hiss": 0.8, "slosh": 0.7}[kind])
        n = int(d * SR)
        x = _load(str(LIB / "beds" / f"{src}.flac"))
        if kind == "whoosh":
            x = _resample(x, len(x) / max(1, n))        # stretch the scan sweep to the wipe
        i0 = (seed * 7919) % max(1, len(x) - n)
        seg = np.resize(x[i0:i0 + n], n)
        t = np.linspace(0, 1, n)
        envl = np.sin(np.pi * t) ** (1.2 if kind != "whoosh" else 1.5)
        out = 0.8 * seg * envl
        out[:len(syn)] += 0.45 * syn[:n]
        return out
    return syn


def bed(kind, n, value, seed=11, synth=None) -> np.ndarray:
    syn = synth(kind, n, value, seed) if synth and kind in ("gurgle", "whistle", "suction", "static") else np.zeros(n)
    if not available() or kind not in BED_SAMPLES:
        return syn
    out = np.zeros(n)
    for k, name in enumerate(BED_SAMPLES[kind]):
        x = _load(str(LIB / "beds" / f"{name}.flac"))
        if kind == "suction":    # pitch / brightness follow the vacuum value (varispeed)
            v = np.clip(np.asarray(value, float), 0, 1)
            rate = 0.75 + 0.6 * v
            pos = (np.cumsum(rate) + seed * 997) % len(x)
            seg = np.interp(pos, np.arange(len(x)), x)
        else:
            i0 = (seed * 104729 + k * 7777) % len(x)
            seg = np.resize(np.roll(x, -i0), n)
        out += seg * (1.0 if k == 0 else 0.6)
    return 0.85 * out + 0.4 * syn


def room_reverb(st: np.ndarray, wet=0.14, rt=0.32, seed=5) -> np.ndarray:
    """Short decorrelated stereo room (exponentially decaying noise IR)."""
    from scipy.signal import fftconvolve
    rng = np.random.default_rng(seed)
    n = int(rt * SR)
    t = np.arange(n) / SR
    out = st.copy()
    for c in range(st.shape[1]):
        ir = rng.standard_normal(n) * np.exp(-t / (rt / 6.9))
        ir[: int(0.008 * SR)] = 0                         # pre-delay
        ir /= np.sqrt((ir ** 2).sum()) or 1
        out[:, c] = st[:, c] + wet * fftconvolve(st[:, c], ir)[: len(st)]
    return out
