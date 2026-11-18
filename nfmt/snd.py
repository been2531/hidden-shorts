"""Procedural SFX for the probes (no external audio files, everything synthesised here or
by the repo's `amp.sfx.synth`), plus a track builder that hands the final mix to the repo's
mastering path (`amp.sfx.master`, -14 LUFS / limiter) so loudness stays identical to the
established pipeline."""
import sys
import wave

import numpy as np

from .config import HS_REPO, SR

sys.path.insert(0, str(HS_REPO))
from amp.sfx import synth as amp_synth  # noqa: E402
from amp.sfx import master as amp_master  # noqa: E402
from amp.audio import integrated_lufs  # noqa: E402

TWO_PI = 2 * np.pi


def _t(dur):
    return np.arange(int(dur * SR), dtype=np.float32) / SR


def _noise(dur, seed=0):
    return np.random.default_rng(seed).standard_normal(int(dur * SR)).astype(np.float32)


def _lowpass(x, fc, order=2):
    """One-pole cascaded low-pass (cheap, no scipy dependency)."""
    a = np.exp(-TWO_PI * fc / SR)
    y = x.copy()
    for _ in range(order):
        out = np.empty_like(y)
        acc = 0.0
        # vectorised via lfilter-free recursion is slow in python; use FFT for long buffers
        out = _fft_filter(y, fc, "low")
        y = out
    return y


def _fft_filter(x, fc, kind="low", q=1.0):
    n = len(x)
    X = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(n, 1 / SR)
    if kind == "low":
        g = 1 / np.sqrt(1 + (freqs / max(1.0, fc)) ** (2 * 2))
    elif kind == "high":
        g = 1 / np.sqrt(1 + (max(1.0, fc) / np.maximum(freqs, 1e-3)) ** (2 * 2))
    else:  # band
        g = np.exp(-((np.log(np.maximum(freqs, 1)) - np.log(fc)) ** 2) / (2 * 0.35 ** 2))
    return np.fft.irfft(X * g, n).astype(np.float32)


def _norm(x, peak=1.0):
    m = np.abs(x).max()
    return (x / m * peak).astype(np.float32) if m > 1e-9 else x


def fade(x, a=0.004, r=0.02):
    n = len(x)
    na, nr = int(a * SR), int(r * SR)
    if na > 0:
        x[:na] *= np.linspace(0, 1, na)
    if nr > 0:
        x[-nr:] *= np.linspace(1, 0, nr)
    return x


# ------------------------------------------------------------------ voices
def thump(f0=58, dur=0.55, click=0.35, seed=3):
    t = _t(dur)
    f = f0 * (1 + 1.6 * np.exp(-t / 0.045))
    body = np.sin(TWO_PI * np.cumsum(f) / SR) * np.exp(-t / 0.16)
    sub = np.sin(TWO_PI * f0 * 0.5 * t) * np.exp(-t / 0.30) * 0.55
    cl = _fft_filter(_noise(dur, seed), 1800, "low") * np.exp(-t / 0.012) * click
    return _norm(fade(body + sub + cl))


def slam(dur=0.9):
    a = thump(46, dur, click=0.5, seed=11)
    t = _t(dur)
    metal = (np.sin(TWO_PI * 220 * t) + 0.4 * np.sin(TWO_PI * 331 * t)) * np.exp(-t / 0.10) * 0.25
    return _norm(a + fade(metal))


def tick(f=2600, dur=0.045, seed=5):
    t = _t(dur)
    n = _fft_filter(_noise(dur, seed), f, "band") * np.exp(-t / 0.006)
    return _norm(0.7 * n + 0.3 * np.sin(TWO_PI * f * t) * np.exp(-t / 0.008))


def click(f=1200, dur=0.08):
    t = _t(dur)
    return _norm(np.sin(TWO_PI * f * t) * np.exp(-t / 0.010) + 0.4 * _noise(dur, 9) * np.exp(-t / 0.004))


def ball_hit(vel=1.0, f=520, dur=0.09, seed=17):
    t = _t(dur)
    amp = 0.15 + 0.85 * min(1.0, vel)
    body = np.sin(TWO_PI * f * (0.6 + 0.9 * min(1, vel)) * t) * np.exp(-t / 0.018)
    nz = _fft_filter(_noise(dur, seed), 3200, "band") * np.exp(-t / 0.010)
    return _norm((body + 0.5 * nz) * amp)


def whoosh_up(dur=0.5, seed=2):
    return _norm(amp_synth("whoosh_up", dur, seed))


def whoosh_down(dur=0.5, seed=2):
    return _norm(amp_synth("whoosh_down", dur, seed))


def riser(dur=1.4, f0=180, f1=2600):
    t = _t(dur)
    f = f0 * (f1 / f0) ** (t / dur)
    tone = np.sin(TWO_PI * np.cumsum(f) / SR) * 0.35
    nz = _fft_filter(_noise(dur, 21), 3000, "band") * 0.5
    env = (t / dur) ** 2.2
    return _norm((tone + nz) * env)


def crack(dur=0.35, seed=13):
    t = _t(dur)
    nz = _fft_filter(_noise(dur, seed), 4500, "high") * np.exp(-t / 0.03)
    body = np.sin(TWO_PI * 140 * t) * np.exp(-t / 0.05)
    return _norm(fade(nz + 0.5 * body))


def tinkle(dur=1.6, n=14, seed=23):
    rng = np.random.default_rng(seed)
    out = np.zeros(int(dur * SR), np.float32)
    for i in range(n):
        f = rng.uniform(1800, 6200)
        d = rng.uniform(0.15, 0.7)
        t0 = rng.uniform(0.0, 0.55)
        k = int(t0 * SR)
        tt = _t(d)
        seg = (np.sin(TWO_PI * f * tt) * 0.6 + np.sin(TWO_PI * f * 2.7 * tt) * 0.25) * np.exp(-tt / (d * 0.35))
        out[k:k + len(seg)] += seg[: max(0, len(out) - k)] * rng.uniform(0.3, 1.0)
    return _norm(fade(out, 0.002, 0.3))


def ping(f=880, dur=0.6, seed=31):
    t = _t(dur)
    a = np.sin(TWO_PI * f * t) + 0.5 * np.sin(TWO_PI * f * 2.01 * t)
    return _norm(a * np.exp(-t / 0.12))


def bell(f=660, dur=1.2):
    t = _t(dur)
    a = (np.sin(TWO_PI * f * t) * np.exp(-t / 0.35)
         + 0.5 * np.sin(TWO_PI * f * 2.76 * t) * np.exp(-t / 0.18)
         + 0.25 * np.sin(TWO_PI * f * 5.4 * t) * np.exp(-t / 0.09))
    return _norm(a)


def drone(dur, base=48.0):
    t = _t(dur)
    a = (np.sin(TWO_PI * base * t) * 1.0
         + 0.45 * np.sin(TWO_PI * base * 1.5 * t + 0.4)
         + 0.22 * np.sin(TWO_PI * base * 2.02 * t))
    env = np.minimum(1, np.minimum(t / 0.5, (dur - t) / 0.6)) ** 0.7
    return _norm(a * env)


def pulse(dur=0.24, f=64):
    t = _t(dur)
    return _norm(np.sin(TWO_PI * f * t) * np.exp(-t / 0.06))


def pen_scratch(dur=0.26, seed=0, fc=3400):
    """Ballpoint on paper: band noise with an irregular pressure envelope."""
    t = _t(dur)
    nz = _fft_filter(_noise(dur, seed), fc, "band")
    env = np.abs(_fft_filter(_noise(dur, seed + 3), 26, "low"))
    env = env / (env.max() + 1e-9)
    grain = np.abs(_fft_filter(_noise(dur, seed + 5), 120, "low"))
    grain = 0.55 + 0.45 * grain / (grain.max() + 1e-9)
    body = nz * (0.30 + 0.70 * env) * grain
    return _norm(fade(body, 0.006, 0.05))


def paper_tap(dur=0.10, seed=8):
    """Knuckle on a paper page."""
    t = _t(dur)
    nz = _fft_filter(_noise(dur, seed), 900, "low") * np.exp(-t / 0.012)
    body = np.sin(TWO_PI * 150 * t) * np.exp(-t / 0.022) * 0.55
    return _norm(fade(nz * 0.8 + body, 0.001, 0.03))


def puff(dur=0.45, seed=19):
    """A short breath of air (fog that never forms)."""
    t = _t(dur)
    nz = _fft_filter(_noise(dur, seed), 1100, "band")
    env = np.minimum(1, t / 0.03) * np.exp(-t / (dur * 0.35))
    return _norm(fade(nz * env, 0.004, 0.08))


# ------------------------------------------------------------------ mixing
class Track:
    def __init__(self, total, seed=0):
        self.n = int(total * SR)
        self.buf = np.zeros(self.n + SR, np.float32)
        self.log = []
        self.seed = seed

    def put(self, x, t, gain_db=-12.0, label=""):
        i = max(0, int(t * SR))
        if i >= len(self.buf):
            return
        x = x[: len(self.buf) - i] * (10 ** (gain_db / 20))
        self.buf[i:i + len(x)] += x
        self.log.append({"t": round(t, 2), "what": label or "sfx", "gain_db": gain_db})

    def bed(self, x, gain_db=-30.0, label="bed"):
        x = np.tile(x, int(np.ceil(len(self.buf) / max(1, len(x)))))[: len(self.buf)]
        self.buf[: len(x)] += x * (10 ** (gain_db / 20))
        self.log.append({"t": 0.0, "what": label, "gain_db": gain_db})

    def write(self, path):
        y = np.clip(self.buf[: self.n], -1, 1)
        with wave.open(str(path), "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(SR)
            f.writeframes((y * 32767).astype(np.int16).tobytes())
        return path


def master(vo_wav, fx_wav, dst, target=-14.0):
    return amp_master(vo_wav, fx_wav, dst, target=target)
