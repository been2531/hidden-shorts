"""Module 3b - audio: procedural mechanical SFX + low drone bed, no narration.

Synthesis here (numpy) + recorded CC0 / public-domain foley layers
(overlay_qc.foley, assets/audio/cc0 - no API key).
Events: [{"t": s, "kind": click|clunk|whoosh|servo|snap|latch|tick, "dur"?, "gain_db"?}].
mix() writes a 48 kHz stereo wav normalized to the target loudness with
ffmpeg's two-pass loudnorm (default -14 LUFS, -1.5 dBTP) and returns the
measured integrated loudness / true peak.
"""
from __future__ import annotations

import json
import re
import subprocess
import wave
from pathlib import Path

import numpy as np

from .ff import ffmpeg as _ffmpeg

SR = 48000
FFMPEG = _ffmpeg()


def _env(n, a=0.002, r=0.08):
    t = np.arange(n) / SR
    att = np.clip(t / max(a, 1e-4), 0, 1)
    return att * np.exp(-t / max(r, 1e-4))


def _noise(n, rng):
    return rng.standard_normal(n)


def _lp(x, cutoff):
    a = np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):  # short buffers only
        acc = (1 - a) * x[i] + a * acc
        y[i] = acc
    return y


def _lp_fast(x, cutoff):
    """One-pole low-pass via cumulative filter (vectorized with scipy if present)."""
    try:
        from scipy.signal import lfilter
        a = np.exp(-2 * np.pi * cutoff / SR)
        return lfilter([1 - a], [1, -a], x)
    except Exception:
        return _lp(x, cutoff)


def _hp_fast(x, cutoff):
    return x - _lp_fast(x, cutoff)


def sfx(kind: str, dur: float | None = None, seed: int = 1) -> np.ndarray:
    rng = np.random.default_rng(seed)
    if kind == "click":
        n = int(0.05 * SR)
        x = _hp_fast(_noise(n, rng), 2500) * _env(n, 0.0005, 0.006)
        x += 0.5 * np.sin(2 * np.pi * 3200 * np.arange(n) / SR) * _env(n, 0.0005, 0.01)
        return 0.9 * x
    if kind == "tick":
        n = int(0.03 * SR)
        return 0.6 * _hp_fast(_noise(n, rng), 4000) * _env(n, 0.0003, 0.004)
    if kind in ("clunk", "latch"):
        n = int(0.35 * SR)
        t = np.arange(n) / SR
        body = np.sin(2 * np.pi * (95 if kind == "clunk" else 160) * t) * _env(n, 0.001, 0.09)
        body += 0.5 * np.sin(2 * np.pi * 240 * t) * _env(n, 0.001, 0.04)
        hit = _lp_fast(_noise(n, rng), 1800) * _env(n, 0.0005, 0.02)
        return 0.9 * body + 0.8 * hit
    if kind == "snap":
        n = int(0.12 * SR)
        return _hp_fast(_noise(n, rng), 1200) * _env(n, 0.0003, 0.015)
    if kind == "whoosh":
        d = dur or 0.55
        n = int(d * SR)
        t = np.linspace(0, 1, n)
        x = _noise(n, rng)
        # band sweep: low-pass cutoff rises then falls
        lo = _lp_fast(x, 600)
        hi = _lp_fast(x, 3500)
        sweep = np.sin(np.pi * t) ** 2
        y = lo * (1 - sweep) + hi * sweep
        return 0.8 * y * np.sin(np.pi * t) ** 1.5
    if kind == "clack":
        # click-off: sharp metallic transient + short resonant body (nozzle shut-off)
        n = int(0.4 * SR)
        t = np.arange(n) / SR
        hit = _hp_fast(_noise(n, rng), 1500) * _env(n, 0.0002, 0.012)
        ring = (np.sin(2 * np.pi * 1850 * t) * 0.5 + np.sin(2 * np.pi * 2730 * t) * 0.3) * _env(n, 0.0005, 0.05)
        body = np.sin(2 * np.pi * 130 * t) * _env(n, 0.001, 0.08)
        return 1.1 * hit + 0.6 * ring + 0.8 * body
    if kind == "hiss":
        # air drawn into a small hole: soft high band, swells in and out
        d = dur or 0.8
        n = int(d * SR)
        t = np.linspace(0, 1, n)
        x = _hp_fast(_lp_fast(_noise(n, rng), 7000), 2500)
        return 0.35 * x * np.sin(np.pi * t) ** 0.8
    if kind == "pop":
        # soft UI pop for a label appearing
        n = int(0.18 * SR)
        t = np.arange(n) / SR
        f = 900 * np.exp(-t / 0.05) + 500
        return 0.6 * np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(n, 0.002, 0.04)
    if kind == "drip":
        n = int(0.3 * SR)
        t = np.arange(n) / SR
        f = 1400 - 900 * np.clip(t / 0.06, 0, 1)
        return 0.7 * np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(n, 0.001, 0.05)
    if kind == "slosh":
        d = dur or 0.7
        n = int(d * SR)
        t = np.linspace(0, 1, n)
        x = _lp_fast(_noise(n, rng), 900) * (0.6 + 0.4 * np.sin(2 * np.pi * 7 * t))
        return 0.9 * x * np.sin(np.pi * t) ** 1.2
    if kind == "servo":
        d = dur or 1.5
        n = int(d * SR)
        t = np.arange(n) / SR
        f = 180 + 40 * np.sin(2 * np.pi * 0.7 * t)
        ph = 2 * np.pi * np.cumsum(f) / SR
        tone = 0.35 * np.sign(np.sin(ph)) * 0.3 + 0.25 * np.sin(2 * ph) + 0.15 * np.sin(3 * ph)
        tone = _lp_fast(tone, 1400)
        grit = 0.08 * _hp_fast(_noise(n, rng), 3000)
        fade = np.minimum(1, np.minimum(t / 0.15, (d - t) / 0.25))
        return (tone + grit) * np.clip(fade, 0, 1) * 0.5
    raise ValueError(f"unknown sfx kind {kind!r}")


def drone(duration: float, base_hz: float = 55.0, seed: int = 3) -> np.ndarray:
    n = int(duration * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(seed)
    lfo = 0.5 + 0.5 * np.sin(2 * np.pi * 0.11 * t)
    x = (np.sin(2 * np.pi * base_hz * t) + 0.6 * np.sin(2 * np.pi * base_hz * 1.003 * 1.5 * t)
         + 0.3 * np.sin(2 * np.pi * base_hz * 2.01 * t))
    x += 0.25 * _lp_fast(_noise(n, rng), 220) * (0.6 + 0.4 * lfo)
    edge = np.clip(np.minimum(t / 0.05, (duration - t) / 0.05), 0, 1)  # no click at loop seam
    return x * (0.75 + 0.25 * lfo) * edge


def _db(g):
    return 10 ** (g / 20.0)


def bed(kind: str, n: int, value: np.ndarray, seed: int = 11) -> np.ndarray:
    """Continuous texture (length n samples); ``value`` (0..1 per sample)
    drives pitch/brightness where it matters."""
    rng = np.random.default_rng(seed)
    t = np.arange(n) / SR
    if kind == "gurgle":     # liquid flow: low rumble + random bubbles
        x = _lp_fast(_noise(n, rng), 380) * 1.6
        k = int(0.035 * SR)
        bub = np.zeros(n)
        for i0 in rng.integers(0, max(1, n - k), size=max(1, int(n / SR * 14))):
            f = rng.uniform(260, 620)
            tt = np.arange(k) / SR
            bub[i0:i0 + k] += np.sin(2 * np.pi * (f + 4000 * tt) * tt) * np.exp(-tt / 0.012)
        return 0.7 * x + 0.35 * bub
    if kind == "whistle":    # air drawn through a small hole
        f = 2100 + 160 * np.sin(2 * np.pi * 5.3 * t)
        tone = np.sin(2 * np.pi * np.cumsum(f) / SR)
        hiss = _hp_fast(_lp_fast(_noise(n, rng), 6000), 2500)
        return 0.22 * tone + 0.45 * hiss
    if kind == "suction":    # vacuum building: rising tone, pitch follows the value
        f = 160 + 420 * np.clip(value, 0, 1)
        ph = 2 * np.pi * np.cumsum(f) / SR
        tone = np.sin(ph) + 0.35 * np.sin(2 * ph)
        return 0.45 * tone + 0.25 * _lp_fast(_noise(n, rng), 1500)
    if kind == "static":     # radio burst: band-limited crackle
        x = _hp_fast(_lp_fast(_noise(n, rng), 5000), 900)
        crack = (rng.random(n) < 0.002) * rng.standard_normal(n) * 4
        return 0.35 * x + 0.3 * _lp_fast(crack, 3000)
    if kind == "room":
        return 0.3 * _lp_fast(_noise(n, rng), 600)
    raise ValueError(f"unknown bed kind {kind!r}")


def _read_mono(path, sr: int = SR) -> np.ndarray:
    """Read any wav/audio file as mono float at the mixer rate (ffmpeg handles
    the sample-rate conversion; a missing narration file is a hard error)."""
    import io
    p = subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-i", str(path), "-f", "f32le",
                        "-ac", "1", "-ar", str(sr), "-"], capture_output=True)
    if p.returncode != 0 or not p.stdout:
        raise RuntimeError(f"cannot read narration {path}: {p.stderr.decode()[-200:]}")
    return np.frombuffer(p.stdout, dtype="<f4").astype(np.float64)


def build_mix(duration: float, events, drone_cfg=None, stereo_spread=0.25, seed=7, beds=None, fps=30,
              room_db=-24.0, foley=True, duck_db=10.0, narration=None, narration_db=0.0,
              duck_voice_db=0.0) -> np.ndarray:
    """Beds (state-driven) + room tone + drone + layered SFX + short room
    reverb, plus an optional NARRATION bus (a wav path or a mono array): the
    voice is centred, the beds/drone/SFX duck under it, and then the whole mix
    is normalized as one track (-14 LUFS at the caller).  With ``foley``
    (default) recorded CC0 layers are mixed under/over the synthesis
    (overlay_qc.foley); without the library it is synth only."""
    from . import foley as FL
    use = foley and FL.available()
    n = int(round(duration * SR))
    L, R = np.zeros(n), np.zeros(n)          # bed bus (ducked under the events)
    for bi, b in enumerate(beds or []):
        tf = np.arange(len(b["env"])) / float(fps)
        ts = np.arange(n) / SR
        env = np.interp(ts, tf, np.asarray(b["env"], float))
        val = np.interp(ts, tf, np.asarray(b.get("value", b["env"]), float))
        src = FL.bed(b["kind"], n, val, seed=seed + 100 + bi, synth=bed) if use else bed(b["kind"], n, val, seed=seed + 100 + bi)
        x = src * env * _db(float(b.get("gain_db", -12.0)))
        L += x
        R += np.roll(x, int(0.0007 * SR))          # slight width
    if use and room_db is not None:
        rm = FL.bed("room", n, np.zeros(n), seed=seed)
        edge = np.clip(np.minimum(np.arange(n) / (0.03 * SR), (n - np.arange(n)) / (0.03 * SR)), 0, 1)
        L += rm * _db(room_db) * edge
        R += np.roll(rm, int(0.37 * SR)) * _db(room_db) * edge
    dc = drone_cfg or {}
    if dc is not False:
        d = drone(duration, float(dc.get("base_hz", 55.0)), seed)
        g = _db(float(dc.get("level_db", -20.0)))
        L[:len(d)] += d * g
        R[:len(d)] += d * g
    # review_1117c: a 55 Hz drone that phone speakers cannot play held 80% of
    # the energy (peak-normalised, it pushed everything audible down) - the
    # drone is high-passed so only its 110/165 Hz harmonics carry it
    from scipy.signal import butter, sosfiltfilt
    if dc is not False:
        L = sosfiltfilt(butter(4, 95, "highpass", fs=SR, output="sos"), L)
        R = sosfiltfilt(butter(4, 95, "highpass", fs=SR, output="sos"), R)
    EL, ER = np.zeros(n), np.zeros(n)        # event bus
    rng = np.random.default_rng(seed)
    for k, ev in enumerate(events or []):
        s = FL.sfx(ev["kind"], ev.get("dur"), seed=seed + k, synth=sfx) if use else sfx(ev["kind"], ev.get("dur"), seed=seed + k)
        g = _db(float(ev.get("gain_db", -6.0)))
        i0 = int(round(float(ev["t"]) * SR))
        if i0 >= n:
            continue
        s = s[: n - i0]
        pan = float(ev.get("pan", rng.uniform(-stereo_spread, stereo_spread)))
        EL[i0:i0 + len(s)] += s * g * (1 - pan) / 1.0
        ER[i0:i0 + len(s)] += s * g * (1 + pan) / 1.0
    # beds duck under events (up to duck_db, 10 ms attack / 180 ms release) so
    # every event stands out of the bed instead of drowning in it
    env = np.abs(EL) + np.abs(ER)
    k_ = max(1, int(0.010 * SR))
    env = np.convolve(env, np.ones(k_) / k_, mode="same")
    rel = np.exp(-1.0 / (0.18 * SR))
    from scipy.signal import lfilter
    env_s = np.maximum(env, lfilter([1 - rel], [1, -rel], env))
    ref = np.percentile(env_s[env_s > 1e-6], 90) if (env_s > 1e-6).any() else 1.0
    duck = 1.0 - (1.0 - _db(-duck_db)) * np.clip(env_s / (ref + 1e-9), 0, 1)
    L, R = L * duck + EL, R * duck + ER
    if narration is not None:
        v = _read_mono(narration) if not isinstance(narration, np.ndarray) else np.asarray(narration, float)
        V = np.zeros(n)
        m = min(n, len(v))
        V[:m] = v[:m] * _db(float(narration_db))
        # voice-activated ducking of everything else (10 ms attack / 180 ms
        # release): the words always stand clear of the bed without pumping
        a = np.abs(V)
        k2 = max(1, int(0.010 * SR))
        a = np.convolve(a, np.ones(k2) / k2, mode="same")
        rel = np.exp(-1.0 / (0.18 * SR))
        a = np.maximum(a, lfilter([1 - rel], [1, -rel], a))
        refv = np.percentile(a[a > 1e-6], 85) if (a > 1e-6).any() else 1.0
        vduck = 1.0 - (1.0 - _db(-float(duck_voice_db) if duck_voice_db else -6.0)) * np.clip(a / (refv + 1e-9), 0, 1)
        L = L * vduck + V
        R = R * vduck + V
    st = np.stack([L, R], 1)
    hp = butter(2, 40, "highpass", fs=SR, output="sos")         # DC / sub-rumble block
    st = sosfiltfilt(hp, st, axis=0)
    if use:
        st = FL.room_reverb(st)
    peak = np.abs(st).max() or 1.0
    return st / peak * 0.5


def write_wav(path: Path, st: np.ndarray):
    pcm = (np.clip(st, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def _loudnorm_json(stderr: str) -> dict:
    m = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", stderr, re.S)
    return json.loads(m[-1]) if m else {}


def measure(path: Path) -> dict:
    p = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", str(path), "-af",
                        "loudnorm=print_format=json", "-f", "null", "-"], capture_output=True, text=True)
    j = _loudnorm_json(p.stderr)
    return {"lufs": float(j.get("input_i", "nan")), "true_peak": float(j.get("input_tp", "nan")),
            "lra": float(j.get("input_lra", "nan"))}


def normalize(src: Path, dst: Path, target=-14.0, tp=-1.5) -> dict:
    m1 = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", str(src), "-af",
                         f"loudnorm=I={target}:TP={tp}:LRA=11:print_format=json", "-f", "null", "-"],
                        capture_output=True, text=True)
    j = _loudnorm_json(m1.stderr)
    af = (f"loudnorm=I={target}:TP={tp}:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:"
          f"measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:"
          f"linear=true") if j else f"loudnorm=I={target}:TP={tp}"
    subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), "-af", af,
                    "-ar", str(SR), "-ac", "2", str(dst)], check=True)
    return measure(dst)


def soft_limit(st: np.ndarray, reduce_db: float) -> np.ndarray:
    """Tame transient peaks by ``reduce_db`` with a tanh knee; the bed and
    body of each SFX (well below the knee) are untouched."""
    pk = float(np.abs(st).max()) or 1.0
    th = pk * _db(-reduce_db)
    knee = 0.6 * th
    a = np.abs(st)
    over = a > knee
    out = st.copy()
    out[over] = np.sign(st[over]) * (knee + (th - knee) * np.tanh((a[over] - knee) / (th - knee)))
    return out


def mix(duration: float, events, out: Path, drone_cfg=None, target=-14.0, tp_max=-1.0, tries=4, beds=None,
        fps=30, narration=None, duck_voice_db=0.0) -> dict:
    """Mix -> two-pass LINEAR loudnorm. Linear gain only reaches ``target``
    under ``tp_max`` if the peak-to-loudness ratio (true peak - LUFS) is at
    most ``tp_max - target`` (13 dB); otherwise loudnorm drops into its
    dynamic limiter and overshoots. So the raw transients are soft-limited
    until the ratio fits (with 0.7 dB margin), then normalized."""
    out = Path(out)
    raw = out.with_name(out.stem + "_raw.wav")
    st = build_mix(duration, events, drone_cfg, beds=beds, fps=fps, narration=narration,
                   duck_voice_db=duck_voice_db)
    allowed = (tp_max - 0.7) - target
    limited = 0.0
    for _ in range(tries):
        write_wav(raw, st)
        r = measure(raw)
        plr = r["true_peak"] - r["lufs"]
        if not (plr > allowed):
            break
        red = plr - allowed + 0.2
        st = soft_limit(st, red)
        limited += red
    write_wav(raw, st)
    m = normalize(raw, out, target)
    raw.unlink(missing_ok=True)
    return {"wav": str(out), **m, "target": target, "events": len(events or []), "beds": len(beds or []),
            "narration": bool(narration is not None),
            "peak_limited_db": round(limited, 2)}
