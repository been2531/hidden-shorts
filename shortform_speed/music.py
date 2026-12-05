"""Sound: a synthesised trap/hybrid bed (no sample, no licence), SFX keyed to the picture clock,
and a two-pass loudnorm master to the delivery spec (-14.5 LUFS, TP <= -2.0 dBTP).

The bed is written here rather than downloaded so the file carries no third-party rights, and so
every hit can be placed on the same beat grid the picture uses.
"""
from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

import numpy as np

from . import config

SR = config.SR
BPM = 100.0
BED_TRIM = -3.0      # the bed sits ~12 dB under the voice
BEAT = 60.0 / BPM          # 0.6 s


# ------------------------------------------------------------------ primitives
def _t(dur):
    return np.arange(int(dur * SR), dtype=np.float32) / SR


def _lp(x, fc):
    n = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    return np.fft.irfft(X / np.sqrt(1 + (f / max(1.0, fc)) ** 4), n).astype(np.float32)


def _hp(x, fc):
    n = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    return np.fft.irfft(X / np.sqrt(1 + (max(1.0, fc) / np.maximum(f, 1e-3)) ** 4), n).astype(np.float32)


def _bp(x, fc, q=1.2):
    n = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    return np.fft.irfft(X * np.exp(-((np.log(np.maximum(f, 1)) - math.log(fc)) ** 2) / (2 * 0.5 ** 2)), n).astype(np.float32)


def _norm(x, p=1.0):
    m = np.abs(x).max()
    return x / m * p if m > 1e-9 else x


def _env(x, a=0.003, r=0.02):
    n = len(x)
    na, nr = int(a * SR), int(r * SR)
    if na:
        x[:na] *= np.linspace(0, 1, na)
    if nr:
        x[-nr:] *= np.linspace(1, 0, nr)
    return x


# ------------------------------------------------------------------ drums
def kick(dur=0.42, f0=52, click=0.25):
    t = _t(dur)
    f = f0 * (1 + 2.4 * np.exp(-t / 0.028))
    body = np.sin(2 * math.pi * np.cumsum(f) / SR) * np.exp(-t / 0.13)
    sub = np.sin(2 * math.pi * f0 * 0.5 * t) * np.exp(-t / 0.22) * 0.5
    cl = _hp(np.random.default_rng(4).standard_normal(len(t)).astype(np.float32), 2200) * np.exp(-t / 0.006) * click
    return _norm(_env(body + sub + cl, 0.001, 0.02))


def snare(dur=0.32):
    t = _t(dur)
    rng = np.random.default_rng(9)
    n = _bp(rng.standard_normal(len(t)).astype(np.float32), 1900, 1.0)
    body = np.sin(2 * math.pi * 186 * t) * np.exp(-t / 0.05) * 0.7
    return _norm(_env(n * np.exp(-t / 0.10) + body, 0.001, 0.03))


def hat(dur=0.055, open_=False):
    t = _t(dur * (4 if open_ else 1))
    rng = np.random.default_rng(21)
    n = _hp(rng.standard_normal(len(t)).astype(np.float32), 7000)
    return _norm(n * np.exp(-t / (0.12 if open_ else 0.014)))


def sub808(freq, dur):
    t = _t(dur)
    a = np.sin(2 * math.pi * freq * t) * (0.6 + 0.4 * np.exp(-t / 0.08))
    return _norm(_env(a, 0.004, 0.06))


# ------------------------------------------------------------------ tonal
def pad(freqs, dur, cutoff=900):
    t = _t(dur)
    out = np.zeros(len(t), dtype=np.float32)
    for k, f in enumerate(freqs):
        for h in (1, 2, 3):
            out += (np.sin(2 * math.pi * f * h * t + k) / (h ** 1.6)).astype(np.float32) * 0.4
    out = _lp(out, cutoff)
    env = np.minimum(1, t / 0.35) * np.minimum(1, (dur - t) / 0.35)
    return _norm(out * env) * 0.6


def riser(dur, f0=180, f1=3200):
    t = _t(dur)
    f = f0 * (f1 / f0) ** (t / dur)
    tone = np.sin(2 * math.pi * np.cumsum(f) / SR) * 0.3
    nz = _bp(np.random.default_rng(3).standard_normal(len(t)).astype(np.float32), 2600)
    return _norm((tone + nz * 0.7) * (t / dur) ** 2.2)


# ------------------------------------------------------------------ sfx bank
def whoosh(dur=0.55, f0=300, f1=2200):
    t = _t(dur)
    nz = np.random.default_rng(5).standard_normal(len(t)).astype(np.float32)
    a = _bp(nz, (f0 + f1) / 2)
    env = np.sin(math.pi * t / dur) ** 2
    return _norm(a * env)


def jet(dur=0.9):
    t = _t(dur)
    nz = np.random.default_rng(7).standard_normal(len(t)).astype(np.float32)
    a = _bp(nz, 1400) * 0.8 + _bp(nz, 420) * 0.6
    env = np.minimum(1, t / 0.06) * np.exp(-t / 0.55)
    return _norm(a * env)


def rumble(dur=1.6):
    t = _t(dur)
    nz = np.random.default_rng(11).standard_normal(len(t)).astype(np.float32)
    a = _lp(nz, 90) * 1.0
    env = np.minimum(1, t / 0.15) * np.exp(-t / 0.7)
    return _norm(a * env)


def tick(f=2400, dur=0.05):
    t = _t(dur)
    return _norm(np.sin(2 * math.pi * f * t) * np.exp(-t / 0.008))


def thud(f=90, dur=0.5):
    t = _t(dur)
    a = np.sin(2 * math.pi * f * (1 + 1.2 * np.exp(-t / 0.03)) * t) * np.exp(-t / 0.16)
    return _norm(_env(a, 0.001, 0.05))


def clank(dur=0.4):
    t = _t(dur)
    a = (np.sin(2 * math.pi * 320 * t) * 0.5 + np.sin(2 * math.pi * 517 * t) * 0.3
         + np.sin(2 * math.pi * 811 * t) * 0.2)
    return _norm(a * np.exp(-t / 0.07))


def bell(f=740, dur=1.6):
    t = _t(dur)
    a = (np.sin(2 * math.pi * f * t) * np.exp(-t / 0.5)
         + 0.5 * np.sin(2 * math.pi * f * 2.01 * t) * np.exp(-t / 0.25)
         + 0.25 * np.sin(2 * math.pi * f * 2.98 * t) * np.exp(-t / 0.14))
    return _norm(a)


# ------------------------------------------------------------------ the score
class Track:
    def __init__(self, total):
        self.n = int(total * SR) + SR
        self.buf = np.zeros(self.n, np.float32)
        self.log = []

    def put(self, x, t, db, label=""):
        i = int(t * SR)
        if i >= self.n or i < 0:
            return
        x = x[: self.n - i] * (10 ** (db / 20))
        self.buf[i:i + len(x)] += x
        self.log.append({"t": round(t, 3), "cue": label, "db": db})

    def write(self, path):
        y = np.clip(self.buf[: int(self.n - SR)], -1, 1)
        import soundfile as sf
        sf.write(str(path), y, SR)
        return path


CHORD = {"F": (87.31, 103.83, 130.81), "Ab": (103.83, 130.81, 155.56), "Eb": (77.78, 116.54, 155.56),
         "C": (65.41, 98.0, 130.81)}


def bed(trk, total, clips):
    """A 4-bar minor loop: kick / 808 / clap / hats / pad, clipped to the picture's own beats."""
    bars = ["F", "F", "Ab", "Eb"]
    n_bars = int(math.ceil(total / (4 * BEAT)))
    for b in range(n_bars):
        t0 = b * 4 * BEAT
        ch = CHORD[bars[b % 4]]
        if t0 > total:
            break
        # pad, one per bar
        trk.put(pad(ch, 2.4 * BEAT, 900 if b % 4 != 3 else 1400), t0, -34 + BED_TRIM, "pad")
        # 808 on the root, two hits per bar
        trk.put(sub808(ch[0] / 2, 1.1 * BEAT), t0, -29 + BED_TRIM, "808")
        trk.put(sub808(ch[0] / 2, 0.7 * BEAT), t0 + 2.5 * BEAT, -31 + BED_TRIM, "808")
        # kick pattern
        for k in (0, 1.5, 2.0, 3.25):
            trk.put(kick(), t0 + k * BEAT, -22 + BED_TRIM, "kick")
        # clap on 2 and 4
        for k in (1.0, 3.0):
            trk.put(snare(), t0 + k * BEAT, -27 + BED_TRIM, "clap")
        # hats: 8ths, with 16th rolls at the end of the loop
        for k in range(8):
            d = (-35 if k % 2 else -32) + BED_TRIM
            if b % 4 == 3 and k >= 6:
                for h in range(2):
                    trk.put(hat(), t0 + (k + h * 0.5) * BEAT / 2, -34 + BED_TRIM, "hat")
            else:
                trk.put(hat(open_=(k == 7 and b % 4 == 1)), t0 + k * BEAT / 2, d, "hat")
    # risers into two of the beats
    for t in clips.get("risers", []):
        trk.put(riser(1.5), t, -30, "riser")


def score(clock, beats, cues, out_wav):
    total = clock["total"]
    trk = Track(total)
    b = {x.name: x for x in beats}
    t_in = cues.get("in", b["race"].t0)
    bed(trk, total, {"risers": [b["race"].t0 - 1.4, b["length"].t0 - 1.2, b["close"].t0 - 1.1]})

    # ---- hook: a rising ratchet under the counter, a stamp per racer, an impact on the number
    for k in range(14):
        trk.put(tick(1800 + k * 60, 0.04), 0.12 + k * 0.085, -34 + k * 0.6, "ratchet")
    for k in range(4):
        trk.put(thud(120, 0.35), 0.40 + 0.10 * k, -20, "racer_in")
    trk.put(clank(), 1.52, -17, "number_land")
    trk.put(rumble(1.2), 1.52, -20, "number_sub")
    # ---- race: lights, launch, air
    for k in range(3):
        trk.put(tick(900, 0.10), b["race"].t0 + 0.15 + k * 0.26, -20, "light")
    trk.put(bell(880, 0.5), t_in, -21, "go")
    trk.put(whoosh(0.7), t_in, -16, "launch")
    for k in range(4):
        trk.put(jet(0.8 + 0.15 * k), t_in + 0.02 * k, -30 + 2 * k, "lane_air")
    trk.put(thud(70, 0.6), t_in + 2.05, -18, "second_end")
    # ---- scale: each marker lands, then the ladder ticks out
    for k in range(4):
        trk.put(thud(150 - k * 18, 0.35), b["scale"].t0 + 0.30 + 0.20 * k, -19, "marker")
    for k in range(8):
        trk.put(tick(2600, 0.03), b["scale"].t0 + 0.05 + k * 0.09, -33, "axis")
    # ---- length: dimension ticks, 22 stamps, the "every second" hit
    for k in range(11):
        trk.put(tick(1500, 0.035), b["length"].t0 + 0.06 + k * 0.07, -32, "dim")
    for k in range(22):
        trk.put(tick(1200 + k * 30, 0.05), b["length"].t0 + 0.60 + k * 0.033, -30, "length_stamp")
    trk.put(clank(), cues.get("every", b["length"].t0 + 2.0), -16, "every")
    # ---- drag: launch, three arrivals, one silence where the snail should be
    trk.put(whoosh(0.45), b["drag"].t0, -18, "drag_launch")
    for k, dt in enumerate((0.95, 1.12, 1.22)):
        trk.put(thud(110 - k * 12, 0.4), b["drag"].t0 + dt, -16, "arrive")
        trk.put(whoosh(0.3), b["drag"].t0 + dt - 0.12, -22, "arrive_air")
    # ---- close: roll and slam
    t_num = cues.get("five", b["close"].t0 + 0.2)
    for k in range(12):
        trk.put(tick(1600 + k * 45, 0.035), t_num - 0.10 + k * 0.075, -34, "close_roll")
    trk.put(thud(58, 1.0), t_num + 1.0, -12, "close_slam")
    trk.put(rumble(1.6), t_num + 1.0, -19, "close_sub")
    trk.put(bell(523, 1.8), max(0.0, total - 1.75), -26, "end")
    return trk


def mix(voice_wav, fx_wav, out_wav, voice_db=0.0):
    import soundfile as sf
    v, sr = sf.read(str(voice_wav))
    f, _ = sf.read(str(fx_wav))
    if sr != SR:
        raise RuntimeError("sample rate")
    n = len(v)
    f = f[:n] if len(f) >= n else np.pad(f, (0, n - len(f)))
    m = v * (10 ** (voice_db / 20)) + f
    m = compress(m)
    sf.write(str(out_wav), m, SR)
    return out_wav


def compress(x, thr_db=-20.0, ratio=3.0, win=0.012, smooth=0.05, target_rms_db=-13.0):
    """Bus compression so the crest factor fits a -14.5 LUFS / -2 dBTP deliverable.

    A finished shorts mix needs a crest of roughly 10-14 dB; the raw voice+bed here is near 20,
    and loudnorm alone would then sit ~2 LU under target while the limiter holds the peaks.
    """
    from scipy.ndimage import maximum_filter1d
    from scipy.signal import lfilter
    x = np.asarray(x, dtype=np.float64)
    env = maximum_filter1d(np.abs(x), size=max(3, int(win * SR)))
    edb = 20 * np.log10(env + 1e-9)
    over = np.maximum(0.0, edb - thr_db)
    gr = -over * (1 - 1 / ratio)
    # attack fast, release slow: a one-pole on the gain reduction
    a = float(np.exp(-1 / (smooth * SR)))
    gr = lfilter([1 - a], [1, -a], gr)
    y = x * (10 ** (gr / 20))
    rms = np.sqrt((y ** 2).mean()) + 1e-12
    y *= 10 ** ((target_rms_db - 20 * np.log10(rms)) / 20)
    return np.tanh(y * 0.95) * 0.98


def master(src, dst, I=-14.5, TP=-2.0):
    """Two-pass loudnorm to the delivery spec, then AAC-ready 48 kHz stereo."""
    ff = config.ffmpeg()
    probe = subprocess.run([ff, "-hide_banner", "-i", str(src), "-af",
                            f"loudnorm=I={I}:TP={TP}:LRA=11:print_format=json", "-f", "null", "-"],
                           capture_output=True, text=True)
    blob = probe.stderr
    a, b = blob.rfind("{"), blob.rfind("}")
    meas = json.loads(blob[a:b + 1]) if a != -1 and b > a else {}
    af = (f"loudnorm=I={I}:TP={TP}:LRA=11:measured_I={meas.get('input_i', -20)}:"
          f"measured_LRA={meas.get('input_lra', 7)}:measured_TP={meas.get('input_tp', -6)}:"
          f"measured_thresh={meas.get('input_thresh', -30)}:offset={meas.get('target_offset', 0)}:linear=true")
    subprocess.run([ff, "-v", "error", "-y", "-i", str(src), "-af", af, "-ar", str(SR), "-ac", "2",
                    str(dst)], check=True)
    got = measure(dst)
    # loudnorm's dynamic mode lands within ~0.2 LU; close the last gap with one corrective pass
    for _ in range(2):
        if got["I"] is None or abs(got["I"] - I) <= 0.06:
            break
        g = I - got["I"]
        tmp = dst.with_name("mix_fix.wav")
        subprocess.run([ff, "-v", "error", "-y", "-i", str(dst), "-af",
                        f"volume={g:.2f}dB,alimiter=limit=0.79:attack=3:release=60:level=disabled",
                        "-ar", str(SR), "-ac", "2", str(tmp)], check=True)
        tmp.replace(dst)
        got = measure(dst)
    return got, meas


def measure(path):
    ff = config.ffmpeg()
    r = subprocess.run([ff, "-hide_banner", "-i", str(path), "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True).stderr
    import re
    I = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r)[-1])
    tp = re.findall(r"True peak:\s+(-?[\d.]+) dBTP", r)
    return {"I": I, "TP": float(tp[-1]) if tp else None}


AAC_LOSS = 0.0         # AAC-LC 192k adds no measurable offset; the correction pass closes the last 0.1 LU


def build(clock, beats, cues, work: Path, target_I=-14.5, target_TP=-2.0):
    work.mkdir(parents=True, exist_ok=True)
    trk = score(clock, beats, cues, work)
    fx = trk.write(work / "fx.wav")
    raw = mix(clock["voice_wav"], fx, work / "mix_raw.wav")
    got, meas = master(raw, work / "mix_master.wav", target_I + AAC_LOSS, target_TP)
    return {"fx_events": len(trk.log), "master": got, "loudnorm": meas,
            "mix_wav": str(work / "mix_master.wav")}


if __name__ == "__main__":
    import sys
    from . import film
    clock = json.loads(Path(sys.argv[1]).read_text())
    f = film.Film(clock)
    print(json.dumps(build(clock, f.beats, f.cues, Path(sys.argv[2] if len(sys.argv) > 2 else "runs/speed_audio")),
                     indent=1))
