"""SFX / ambience / music bed. Only CC0 files (see assets/sfx/LICENSES.md) or our own synthesis ("synth:*").
Storyboard:
  scene["sfx"] = [{"file": "assets/sfx/src/.../x.ogg" | "synth:whoosh_up|whoosh_down|rumble", "at": sec | "at_frac": 0..1 of scene | "cue": word | "at_master": object-timeline sec, "gain_db": -12, "dur": 0.6}]
  sb["ambience"] = {"synth": "underwater", "gain_db": -30};  sb["music"] = {"file": ..., "gain_db": -24}
Builds one float track, then master() mixes it under the processed VO and re-normalises to -14 LUFS."""
import re, subprocess, wave
import numpy as np
from .audio import SR, integrated_lufs

def _load(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()

def _bandsweep(dur, f0, f1, rng):
    n = int(dur * SR); t = np.arange(n) / SR; noise = rng.standard_normal(n).astype(np.float32)
    spec = np.fft.rfft(noise); freqs = np.fft.rfftfreq(n, 1 / SR); out = np.zeros(n, np.float32)
    # split in 12 slices, each band-passed around its sweep frequency (cheap time-varying filter)
    k = 12; L = n // k
    for s in range(k):
        fc = f0 * (f1 / f0) ** (s / (k - 1)); g = np.exp(-((np.log(freqs + 1) - np.log(fc)) ** 2) / 0.5)
        seg = np.fft.irfft(spec * g, n).astype(np.float32); w = np.zeros(n, np.float32)
        a, b = max(0, s * L - L // 2), min(n, (s + 1) * L + L // 2); w[a:b] = np.hanning(b - a); out += seg * w
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.5
    return out * env / (np.abs(out).max() + 1e-9)

def synth(kind, dur, seed=0):
    rng = np.random.default_rng(seed)
    if kind == "whoosh_up": return _bandsweep(dur, 250, 3500, rng)
    if kind == "whoosh_down": return _bandsweep(dur, 3000, 200, rng)
    if kind in ("rumble", "underwater"):
        n = int(dur * SR); x = np.cumsum(rng.standard_normal(n)).astype(np.float32); x -= np.convolve(x, np.ones(4801) / 4801, "same")
        t = np.arange(n) / SR; x *= 0.8 + 0.2 * np.sin(2 * np.pi * 0.23 * t)   # slow swell
        return x / (np.abs(x).max() + 1e-9)
    raise ValueError(kind)

def _cue_time(words, a, b, cue):
    c = re.sub(r"[^a-z0-9]", "", cue.lower())
    for w in words:
        if a <= w["s"] < b and re.sub(r"[^a-z0-9]", "", w["w"].lower()).startswith(c[:6]): return w["s"]
    return a

def _master_time(sb, i, a, b, words, at_master, root):
    """Map a master-timeline second (assembly object timeline, e.g. the exact frame a cam click happens) to output seconds
    for scene i: single fit shot -> linear in its window; sequence -> the shot whose window holds it, hard-cut on cue words
    exactly as visuals.sequence does."""
    import json as _j
    v = sb["scenes"][i]["visual"]; shots = v.get("shots") if v.get("type") == "sequence" else [v]
    meta = lambda x: {**x.get("_from", {}), **{k: x[k] for k in ("object",) if x.get(k)}, **({"window": x["params"]["window"]} if "window" in x.get("params", {}) else {})}
    obj = next((meta(x)["object"] for x in shots if meta(x).get("object")), None)
    T = float(_j.loads((root / "shotlib/objects" / f"{obj}.json").read_text()).get("master_seconds", 30.0)) if obj else 30.0
    x = at_master / T
    bounds = [a]   # same rule as visuals._shot_starts
    for k, sh in enumerate(shots[1:], 1):
        c = re.sub(r"[^a-z0-9]", "", (sh.get("cue") or "").lower()); tc = None
        for w in words:
            if a <= w["s"] < b and c and re.sub(r"[^a-z0-9]", "", w["w"].lower()).startswith(c[:6]) and w["s"] > bounds[-1]: tc = w["s"] - 0.05; break
        bounds.append(tc if tc is not None else a + (b - a) * k / len(shots))
    bounds.append(b)
    for j, sh in enumerate(shots):
        u0, u1 = meta(sh).get("window") or [0, 1]
        if u0 - 1e-6 <= x <= u1 + 1e-6: return bounds[j] + (bounds[j + 1] - bounds[j]) * (x - u0) / (u1 - u0)
    return a

_HOOK = re.compile(r"(click|switch|snap|pop|tap|press|crack|fold|key)", re.I)
_WHOOSH = re.compile(r"whoosh", re.I)

def _hook_floor(sb, margin=6.0):
    """First-scene hook SFX (click/switch/…) must be at least `margin` dB hotter than any whoosh."""
    whoosh = [float(e.get("gain_db", -12)) for sc in sb.get("scenes") or [] for e in sc.get("sfx") or []
              if _WHOOSH.search(e.get("file") or "")]
    return (max(whoosh) + margin) if whoosh else None

def build(sb, windows, words, total, out_wav, root):
    n = int(total * SR) + SR; mix = np.zeros(n, np.float32); log = []
    hook_floor = _hook_floor(sb)
    def put(x, t, gdb, label):
        i = max(0, int(t * SR)); x = x[: n - i] * (10 ** (gdb / 20)); mix[i:i + len(x)] += x; log.append({"t": round(t, 2), "what": label, "gain_db": gdb})
    amb = sb.get("ambience")
    if amb: put(synth(amb.get("synth", "underwater"), total + 0.5, 1), 0.0, amb.get("gain_db", -30), "synth:" + amb.get("synth", "underwater"))
    mus = sb.get("music")
    if mus:
        m = _load(root / mus["file"]); reps = int(np.ceil(n / len(m))); m = np.tile(m, reps)[:n]
        fade = int(0.3 * SR); m[:fade] *= np.linspace(0, 1, fade); put(m, 0.0, mus.get("gain_db", -24), mus["file"])
    for i, s in enumerate(sb["scenes"]):
        a, b = windows[i]
        for k, e in enumerate(s.get("sfx", [])):
            t = (_master_time(sb, i, a, b, words, float(e["at_master"]), root) if "at_master" in e else
                 _cue_time(words, a, b, e["cue"]) if "cue" in e else a + (b - a) * float(e["at_frac"]) if "at_frac" in e else a + float(e.get("at", 0.0)))   # at_frac: fraction of the scene window (fit shots: = template timeline)
            f = e["file"]
            x = synth(f.split(":", 1)[1], e.get("dur", 0.6), seed=i * 10 + k) if f.startswith("synth:") else _load(root / f)
            if "dur" in e and not f.startswith("synth:"): x = x[: int(e["dur"] * SR)]
            if f.startswith("synth:") and e.get("center"): t -= e.get("dur", 0.6) / 2
            gdb = float(e.get("gain_db", -12))
            if i == 0 and hook_floor is not None and not _WHOOSH.search(f) and (_HOOK.search(f) or k == 0):
                gdb = max(gdb, hook_floor)
            put(x, t, gdb, f)
    mix = mix[: int(total * SR)]
    with wave.open(str(out_wav), "wb") as fh:
        fh.setnchannels(1); fh.setsampwidth(2); fh.setframerate(SR); fh.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())
    return log

def master(vo_wav, fx_wav, dst, target=-14.0, iters=3):
    """VO (already -14 LUFS) + FX bed -> re-normalise -> limiter 0.71 (AAC true-peak headroom, same as voice_process)."""
    tmp = dst.with_name("mix_raw.wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(vo_wav), "-i", str(fx_wav), "-filter_complex",
                    "[0:a][1:a]amix=inputs=2:duration=first:normalize=0", "-ar", str(SR), str(tmp)], check=True)
    gain = target - integrated_lufs(tmp)
    for _ in range(iters):
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(tmp), "-af", f"volume={gain:.2f}dB,alimiter=limit=0.71:attack=0.5:release=60:level=disabled",
                        "-ar", str(SR), str(dst)], check=True)
        got = integrated_lufs(dst)
        if abs(got - target) <= 0.5: break
        gain += target - got
    return got
