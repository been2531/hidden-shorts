import json, re, subprocess, wave
import numpy as np

SR = 48000

def read_pcm(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16)

def trim_silence(x, thr=300):
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx) == 0: return x
    a = max(0, idx[0] - int(0.03 * SR)); b = min(len(x), idx[-1] + int(0.08 * SR))
    return x[a:b]

def build_track(scene_wavs, out_wav, lead=0.25, gap=0.45, tail=0.6, extra=None):
    """Concat scene VO with pads. Returns per-scene (start, end) in seconds = scene time windows.
    extra[i]: additional silence (s) after scene i that belongs to scene i's window (a visual hold, e.g. mechanism beats)."""
    parts, t, windows, spans = [np.zeros(int(lead * SR), np.int16)], lead, [], []
    for i, w in enumerate(scene_wavs):
        x = trim_silence(read_pcm(w)); start = 0.0 if i == 0 else t - gap / 2
        parts.append(x); spans.append([round(t, 3), round(t + len(x) / SR, 3)]); t += len(x) / SR
        ex = float((extra or [0] * len(scene_wavs))[i] or 0)
        pad = (tail if i == len(scene_wavs) - 1 else gap) + ex
        parts.append(np.zeros(int(pad * SR), np.int16)); end = t + (pad if i == len(scene_wavs) - 1 else ex + (pad - ex) / 2)
        t += pad; windows.append([round(start, 3), round(end, 3)])
    y = np.concatenate(parts)
    with wave.open(str(out_wav), "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR); f.writeframes(y.tobytes())
    build_track.spans = spans  # speech-only spans per scene (used by align fallback)
    return windows, len(y) / SR

def loudnorm_filter(src, I=-14.0, TP=-1.5, LRA=11):
    """Two-pass EBU R128 (pattern ported from shorts-labs packages/render/src/audio.ts)."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(src), "-af", f"loudnorm=I={I}:TP={TP}:LRA={LRA}:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    m = json.loads(re.findall(r"\{[^{}]*\}", r.stderr)[-1])
    return (f"loudnorm=I={I}:TP={TP}:LRA={LRA}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
            f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")

VOICE_CHAIN = "highpass=f=70,acompressor=threshold=-28dB:ratio=4:attack=5:release=90:makeup=4"

def integrated_lufs(path):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True)
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)[-1])

def voice_process(src, dst, target=-14.0, iters=3):
    """Speech compression -> measured gain -> limiter at -3 dBFS sample peak (headroom for AAC/inter-sample overshoot: -1.5 dBFS gave -0.1 dBTP after AAC on hs_001).
    Iterates gain (max 3x) because the limiter eats a little loudness. Returns final LUFS."""
    tmp = dst.with_name("vo_comp.wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-af", VOICE_CHAIN, "-ar", str(SR), str(tmp)], check=True)
    gain = target - integrated_lufs(tmp)
    for _ in range(iters):
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(tmp), "-af",
                        f"volume={gain:.2f}dB,alimiter=limit=0.71:attack=2:release=60:level=disabled", "-ar", str(SR), str(dst)], check=True)
        got = integrated_lufs(dst)
        if abs(got - target) <= 0.5: break
        gain += target - got
    return got
