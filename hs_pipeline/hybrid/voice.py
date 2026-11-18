"""Narration voice (TTS) for hybrid episodes.

One caption chunk = one synthesis unit, so every phrase boundary in the
timeline is a MEASURED time, not an estimate.  Supertonic (ONNX, CPU) runs
through the repo's existing ``amp.tts`` wrapper (own venv, sha1 cache), so a
re-run of the same line is free and re-renders keep the identical take.

    wavs = synth(chunks, voice="M1", lang="en", speed=1.22, workdir=run_dir)
    narr = assemble(timeline, wavs, run_dir / "narration.wav")
"""
from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

SR = 48000


def _read(path: Path) -> tuple[np.ndarray, int]:
    try:
        import soundfile as sf
        d, sr = sf.read(str(path), dtype="float32", always_2d=True)
        return d.mean(1).astype(np.float64), int(sr)
    except Exception:
        with wave.open(str(path), "rb") as w:
            sr, n, ch = w.getframerate(), w.getnframes(), w.getnchannels()
            raw = np.frombuffer(w.readframes(n), dtype="<i2").astype(np.float64) / 32768.0
        return raw.reshape(-1, ch).mean(1), sr


def _resample(x: np.ndarray, sr: int, out_sr: int) -> np.ndarray:
    if sr == out_sr or len(x) == 0:
        return x
    n = int(round(len(x) * out_sr / sr))
    t = np.linspace(0, 1, len(x), endpoint=False)
    return np.interp(np.linspace(0, 1, n, endpoint=False), t, x)


def trim(x: np.ndarray, sr: int, head=0.02, tail=0.05, floor_db=-42.0) -> np.ndarray:
    """Trim leading/trailing silence (Supertonic pads a little), keeping
    ``head``/``tail`` so a cut never clips a consonant."""
    if len(x) == 0:
        return x
    a = np.abs(x)
    on = np.where(a > np.max(a) * 10 ** (floor_db / 20.0))[0]
    if len(on) == 0:
        return x
    i0 = max(0, on[0] - int(head * sr))
    i1 = min(len(x), on[-1] + int(tail * sr))
    return x[i0:i1]


def synth(chunks: list[dict], voice: str, lang: str, speed: float, workdir: Path) -> dict[str, dict]:
    """chunks: [{"id","text"}] -> {id: {"wav","dur"}} (duration after trim, at 48 kHz)."""
    from amp import tts as TTS
    workdir = Path(workdir)
    vdir = workdir / "voice"
    vdir.mkdir(parents=True, exist_ok=True)
    items = [{"text": c["text"], "out": str(vdir / f"{c['id']}.wav")} for c in chunks]
    TTS.synthesize(items, voice=voice, lang=lang, speed=speed, workdir=workdir)
    out = {}
    for c, it in zip(chunks, items):
        x, sr = _read(Path(it["out"]))
        x = trim(x, sr)
        dst = vdir / f"{c['id']}_48k.wav"
        _write_mono(dst, _resample(x, sr, SR))
        out[c["id"]] = {"wav": str(dst), "dur": round(len(x) / sr, 4)}
    return out


def _write_mono(path: Path, x: np.ndarray):
    import soundfile as sf
    sf.write(str(path), np.clip(x, -1, 1).astype("float32"), SR, subtype="FLOAT")


def assemble(timeline: dict, wavs: dict[str, dict], out: Path) -> dict:
    """Place every chunk at its timeline t0 -> one narration track (48 kHz)."""
    total = float(timeline["duration_s"])
    n = int(round(total * SR))
    track = np.zeros(n)
    for c in timeline["chunks"]:
        w = wavs[c["id"]]
        x, sr = _read(Path(w["wav"]))
        x = _resample(x, sr, SR)
        i0 = int(round(c["t0"] * SR))
        if i0 >= n:
            continue
        m = min(len(x), n - i0)
        track[i0:i0 + m] += x[:m]
    # 5 ms fades at both ends of the whole track (no click at loop/concat)
    k = int(0.005 * SR)
    if n > 2 * k:
        track[:k] *= np.linspace(0, 1, k)
        track[-k:] *= np.linspace(1, 0, k)
    _write_mono(Path(out), track)
    return {"wav": str(out), "dur": round(n / SR, 3)}


def _silent_runs(env: np.ndarray, thr: float, min_s: float = 0.6) -> list:
    """Gaps inside the voice track longer than min_s (dead air mid-video)."""
    out, run = [], 0
    for v in env:
        if v <= thr:
            run += 1
        else:
            if run * 0.02 >= min_s:
                out.append(round(run * 0.02, 2))
            run = 0
    if run * 0.02 >= min_s:
        out.append(round(run * 0.02, 2))
    return out


def level_report(narration: Path, timeline: dict) -> dict:
    """Speech level + how much of the timeline is voiced (a thin or partially
    silent narration is the classic TTS failure this catches)."""
    x, sr = _read(Path(narration))
    a = np.abs(x)
    peak = float(a.max()) if len(a) else 0.0
    rms = float(np.sqrt((x ** 2).mean())) if len(x) else 0.0
    hop = int(0.02 * sr)
    env = np.array([np.sqrt((a[i:i + hop] ** 2).mean()) for i in range(0, len(a) - hop, hop)]) if len(a) > hop else np.array([0.0])
    thr = max(rms * 0.25, 1e-4)
    voiced = float((env > thr).sum() * 0.02)
    return {"peak": round(peak, 4), "rms": round(rms, 5), "voiced_s": round(voiced, 2),
            "voiced_frac": round(voiced / max(0.1, timeline["duration_s"]), 3),
            "silent_runs": _silent_runs(env, thr)}
