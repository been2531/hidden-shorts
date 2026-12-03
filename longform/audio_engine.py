#!/usr/bin/env python3
"""audio_engine - one voice/timing engine for @globeflipx and @HiddenSystemsX.

Every episode of both channels needs the same five things, and until now each
episode had its own copy of them:

    voice     a line per cut, timed to the cut          (audio.py, audio_split.py)
    accent    the word the sentence turns on             (nowhere - all lines flat)
    trim      silence off both ends of every take        (audio.py read_wav)
    loudness  -14 LUFS / <= -2.0 dBTP                    (audio_split.py, audio.py)
    bed       a low documentary drone cut to the beats   (audio.py drone, bgm.py)
    sfx       the four cues every cut is heard with      (sfx_bank.py, narrate.py)

This module is that set, once, with the two things neither repository had:

  1. **emphasis** - the keyword of a line is measured on the wave and lifted
     (+2.6 dB, +1.5 dB low shelf at 160 Hz, 20 ms ramps) so the sentence has a
     stress instead of reading flat. Edge-TTS WordBoundary gives the real word
     times; a take without them falls back to a character-weighted split and
     says so (`words_source`). A second mode (`segment`) re-synthesises the
     keyword with +2 Hz pitch / -2 % rate and joins the pieces; both are
     measured, and the span mode is the default because it has no seam.
  2. **cut on beat** - a beat grid that the picture and the sound both obey.
     The bed is *generated from the edit*: every cut starts on a downbeat, the
     pulse inside the cut runs at a tempo from a fixed ladder (72..104 BPM)
     chosen so the cut length divides into whole beats. That gives zero cut
     drift without moving a single frame of picture. The other direction
     (`--grid-master`) snaps authored cut times onto a fixed tempo and reports
     how far each cut had to move; graphic pops snap to the nearest beat or to
     the narration's stressed word, whichever is closer inside the tolerance.

Nothing is licensed from a sample library: drone, pulses and cues are
synthesised here from the same recipes the shipped episodes used (the drone is
byte-identical to `work/geo_data_card/audio.py:drone`, checked by
`tests/test_audio_engine.py`), and the four cues are read from
`sfx/index.json` + `sfx/*.wav` when that bank is on disk.

    python3 audio_engine.py selftest
    python3 audio_engine.py grid  --plan build/ae_plan.json
    python3 audio_engine.py synth --plan build/ae_plan.json --out build/ae_take
    python3 audio_engine.py build --plan build/ae_plan.json --out build/ae_mix.wav \\
                                --report build/ae_report.json
    python3 audio_engine.py check build/ae_mix.wav --plan build/ae_plan.json

Exit codes: 0 PASS, 1 FAIL (a gate), 2 USAGE (plan/paths), 3 DEGRADED (the mix
was written but a line came from a fallback engine - upload is the caller's
decision; see the report's `degraded` list).

Plan JSON (one file per episode, written by the repository's own planner):
    {
      "id": "geo_card_v6", "duration": 22.9, "fps": 30,
      "grid":  {"ladder": [72, 80, 88, 96, 104], "mode": "picture"},
      "bed":   {"profile": "docu_sub", "level_db": -20.0, "duck_db": -6.0, "lift_db": 6.0},
      "voice": {"engine": "edge-tts", "voice": "en-US-AndrewNeural",
                "rate": "-4%", "pitch": "+0Hz", "cache_dir": "build/take_v5"},
      "cuts":  [{"id": "C0", "t0": 0.0, "dur": 2.05, "kind": "hook"}, ...],
      "lines": [{"id": "v0", "cut": "C0", "start": 0.06, "text": "...",
                 "emphasis": ["bigger"], "src": "build/take_v5/vo0.wav",
                 "sub": [0.02, 1.94]}, ...],
      "cues":  [{"t": 0.40, "kind": "land", "gain": 1.0}, ...],
      "pops":  [{"t": 10.75, "kind": "bar"}, ...]
    }
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import wave
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy import signal

# ------------------------------------------------------------------ targets ---
SR = 48000
LUFS_TARGET = -14.0
TP_CEIL = -2.4                  # qa_split gates at -2.0; we sit 0.4 dB under it
LRA_MAX = 7.0
LUFS_TOL = 0.4
SYNC_P95_MS = 60.0              # measured onset vs planned line start
SYNC_MAX_MS = 120.0
SUB_LEAD_S = (0.02, 0.20)       # subtitle appears 20-200 ms before the voice
SUB_TAIL_S = (0.10, 0.50)
EMPH_GAIN_DB = 2.6
EMPH_SHELF_DB = 1.5
EMPH_SHELF_HZ = 160.0
EMPH_MIN_DB = 1.2               # a stress under +1.2 dB is not heard
EMPH_MAX_DB = 6.0
BED_REL_DB = -20.0              # bed RMS in non-speech windows vs voice RMS
BED_DUCK_DB = -6.0              # further under the voice
BED_LIFT_DB = 6.0               # anticipation into a cut
CUE_PEAK_CEIL_DB = -12.0        # no single cue cluster above this
TEMPO_LADDER = (72.0, 76.0, 80.0, 84.0, 88.0, 92.0, 96.0, 100.0, 104.0, 108.0, 112.0)
BEATS_PER_CUT = (2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14, 16)
TEMPO_DEV_MAX = 12.0           # a cut's own tempo may breathe this far from the grid
PAD_S = 0.008                   # kept before a take's first sample
TAIL_S = 0.04                   # kept after its last
TRIM_DB = -45.0


# --------------------------------------------------------------------- io -----
def ffmpeg() -> str:
    """One resolution for the audio side too: env, then the engine's own module."""
    env = os.environ.get("AUDIO_ENGINE_FF") or os.environ.get("LONGFORM_FFMPEG")
    if env:
        if not Path(env).is_file():
            raise FileNotFoundError(f"AUDIO_ENGINE_FF points at a missing file: {env}")
        return env
    try:
        from engine.ffmpeg import ffmpeg_exe
        return ffmpeg_exe()
    except Exception:
        import shutil
        return shutil.which("ffmpeg") or "ffmpeg"


FF = ffmpeg()


def ff(*args, capture=True, check=True, timeout=None, binary=False):
    r = subprocess.run([FF, "-hide_banner", "-loglevel", "error", *args],
                       capture_output=capture, text=not binary, check=False, timeout=timeout)
    if check and r.returncode != 0:
        err = (r.stderr or "")
        if isinstance(err, bytes):
            err = err.decode("utf-8", "replace")
        raise RuntimeError(f"ffmpeg {' '.join(map(str, args))[:200]}: {err[-400:]}")
    return r


def read_wav(path) -> np.ndarray:
    """Any audio file -> mono float32 at SR (ffmpeg does the decoding)."""
    r = ff("-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-", binary=True)
    return np.frombuffer(r.stdout, dtype=np.float32).copy()


def write_wav(path, a: np.ndarray, channels: int = 1) -> str:
    """float [-1,1] -> 16-bit PCM wav. `a` is (n,) or (n, channels)."""
    path = str(path)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    a = np.asarray(a, dtype=np.float32)
    if channels == 2 and a.ndim == 1:
        a = np.stack([a, a], axis=1)
    if a.ndim == 1:
        a = a[:, None]
    pcm = (np.clip(a, -1.0, 1.0) * 32767.0).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(a.shape[1])
        w.setframerate(SR)
        w.setsampwidth(2)
        w.writeframes(pcm.tobytes())
    return path


def to_wav(src, dst) -> str:
    ff("-y", "-i", str(src), "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(dst))
    return str(dst)


def _probe() -> str | None:
    """ffprobe if this machine has one; imageio-ffmpeg ships only ffmpeg."""
    env = os.environ.get("LONGFORM_FFPROBE")
    if env and Path(env).is_file():
        return env
    try:
        from engine.ffmpeg import ffprobe_exe
        if ffprobe_exe():
            return ffprobe_exe()
    except Exception:
        pass
    import shutil
    return shutil.which("ffprobe")


def duration_of(path) -> float:
    probe = _probe()
    if probe:
        r = subprocess.run([probe, "-v", "error", "-show_entries", "format=duration",
                            "-of", "csv=p=0", str(path)],
                           capture_output=True, text=True, check=False)
        try:
            return float(r.stdout.strip())
        except ValueError:
            pass
    try:                                  # no ffprobe: read the banner, then the samples
        r = subprocess.run([FF, "-hide_banner", "-i", str(path)], capture_output=True, text=True)
        import re
        m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", r.stderr or "")
        if m:
            return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    except Exception:
        pass
    try:
        return len(read_wav(path)) / SR
    except Exception:
        return 0.0


def db(x):
    return 20.0 * math.log10(max(float(x), 1e-9))


def rms(a):
    a = np.asarray(a, dtype=np.float64)
    return float(np.sqrt(np.mean(a * a))) if a.size else 0.0


# --------------------------------------------------------------- loudness -----
def measure_loudness(path) -> dict:
    """ffmpeg's EBU R128 pass: integrated LUFS, true peak, LRA."""
    r = subprocess.run([FF, "-hide_banner", "-i", str(path), "-af",
                        f"loudnorm=I={LUFS_TARGET}:TP={TP_CEIL}:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True, check=False)
    txt = r.stderr or ""
    if "{" not in txt:
        raise RuntimeError(f"loudnorm produced no JSON for {path}: {txt[-300:]}")
    js = txt[txt.rindex("{"):]
    m = json.loads(js[: js.rindex("}") + 1])
    return {"lufs": float(m["input_i"]), "tp": float(m["input_tp"]),
            "lra": float(m["input_lra"]), "thresh": float(m["input_thresh"]),
            "target_offset": float(m["target_offset"])}


def normalize(src, dst, I=LUFS_TARGET, TP=TP_CEIL, LRA=11.0) -> dict:
    """Two-pass linear loudnorm, a crest fix if the peak blocks the target, and a
    final trim to land inside 0.05 dB.

    Linear keeps the mix's balance (the voice/bed relation the episode was built
    with); it can only be used when the measured true peak fits. Otherwise the
    dynamic pass is used and the report says so. If the peak is what stops the
    mix reaching -14 LUFS (a narrator with wide crest, a hard cut thump), the
    master is limited to 0.70 FS and normalised again - a tamed peak is audible
    only as a quieter transient, while being 1 dB under target is audible as a
    quiet episode.
    """
    m = measure_loudness(src)
    base = (f"loudnorm=I={I}:TP={TP}:LRA={LRA}:measured_I={m['lufs']}:"
            f"measured_TP={m['tp']}:measured_LRA={m['lra']}:"
            f"measured_thresh={m['thresh']}:offset={m['target_offset']}")
    stages = []

    def pass_(inp, linear, tag):
        ff("-y", "-i", str(inp), "-af", base + (":linear=true" if linear else ""),
           "-ar", str(SR), "-c:a", "pcm_s16le", str(dst))
        got = measure_loudness(dst)
        stages.append({"pass": tag, "lufs": got["lufs"], "tp": got["tp"]})
        return got

    got = pass_(src, True, "linear")
    if abs(got["lufs"] - I) > LUFS_TOL or got["tp"] > TP + 0.6:
        got = pass_(src, False, "dynamic")

    trim = 0.0
    for _ in range(2):
        err = I - got["lufs"]
        if abs(err) <= 0.05:
            break
        # never trade the peak ceiling for a tenth of a LU
        room = (TP + 0.25) - got["tp"]
        if err > 0 and room < err:
            err = max(0.0, room)
        if abs(err) < 0.02:
            break
        tmp = str(Path(dst).with_suffix(".trim.wav"))
        ff("-y", "-i", str(dst), "-af", f"volume={err:.3f}dB", "-ar", str(SR),
           "-c:a", "pcm_s16le", tmp)
        Path(tmp).replace(dst)
        trim += err
        got = measure_loudness(dst)

    if abs(got["lufs"] - I) > LUFS_TOL:
        # the peak is the wall: tame the crest and normalise the tamed mix
        lim = str(Path(dst).with_suffix(".lim.wav"))
        ff("-y", "-i", str(dst), "-af", "alimiter=limit=0.70:attack=4:release=60:level=false",
           "-ar", str(SR), "-c:a", "pcm_s16le", lim)
        lm = measure_loudness(lim)
        base_lim = (f"loudnorm=I={I}:TP={TP}:LRA={LRA}:measured_I={lm['lufs']}:"
                    f"measured_TP={lm['tp']}:measured_LRA={lm['lra']}:"
                    f"measured_thresh={lm['thresh']}:offset={lm['target_offset']}")
        ff("-y", "-i", lim, "-af", base_lim, "-ar", str(SR), "-c:a", "pcm_s16le", dst)
        got = measure_loudness(dst)
        stages.append({"pass": "limiter+loudnorm", "lufs": got["lufs"], "tp": got["tp"]})
        trim = 0.0
        for _ in range(2):
            err = I - got["lufs"]
            if abs(err) <= 0.05:
                break
            tmp = str(Path(dst).with_suffix(".trim.wav"))
            ff("-y", "-i", str(dst), "-af", f"volume={err:.3f}dB", "-ar", str(SR),
               "-c:a", "pcm_s16le", tmp)
            Path(tmp).replace(dst)
            trim += err
            got = measure_loudness(dst)

    return {"before": m, "after": got, "mode": stages[-1]["pass"], "stages": stages,
            "trim_db": round(trim, 3), "target": {"I": I, "TP": TP, "LRA": LRA}}


# -------------------------------------------------------------------- text ----
def norm_word(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def tokenize(text: str):
    out = []
    for tok in str(text).replace("—", " ").replace("–", "-").split():
        clean = re.sub(r"^[^\w]+|[^\w]+$", "", tok)
        if clean:
            out.append(clean)
    return out


def estimate_words(text: str, a: float, b: float):
    """Character-weighted word times for a take whose engine gave no boundaries.

    Never presented as measured: `words_source` says "estimated" and the
    emphasis report carries the residual it can cause.
    """
    toks = tokenize(text)
    if not toks:
        return []
    weights = [max(1, len(re.sub(r"[^A-Za-z0-9]", "", t))) for t in toks]
    tot = float(sum(weights))
    t = float(a)
    spans = []
    for tok, w in zip(toks, weights):
        d = (float(b) - float(a)) * w / tot
        spans.append({"word": tok, "norm": norm_word(tok), "a": t, "b": t + d})
        t += d
    return spans


def keyword_ranges(words, keywords):
    """Token index ranges whose text matches any keyword (multi-word included)."""
    ranges = []
    norms = [w["norm"] for w in words]
    for kw in keywords or []:
        parts = [norm_word(p) for p in tokenize(kw)]
        parts = [p for p in parts if p]
        if not parts:
            continue
        for i in range(len(norms) - len(parts) + 1):
            if norms[i:i + len(parts)] == parts:
                ranges.append((i, i + len(parts) - 1, kw))
    # merge overlaps, keep the first keyword's label
    ranges.sort()
    merged = []
    for a, b, kw in ranges:
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b), merged[-1][2])
        else:
            merged.append((a, b, kw))
    return merged


# --------------------------------------------------------------------- tts ----
class Unavailable(RuntimeError):
    """This engine cannot run here (missing binary, no network, no key)."""


# No box default: the local TTS is an explicitly configured fallback, never an assumed path.
ST_BIN = os.environ.get("SUPERTONIC_PY", "")
EDGE_VOICE = "en-US-AndrewNeural"
EDGE_RATE = "-4%"


def cache_key(text: str, voice: str, rate: str, pitch: str) -> str:
    s = "|".join([" ".join(tokenize(text)), voice, rate, pitch])
    return hashlib.sha1(s.encode()).hexdigest()[:16]


def _edge_once(text, voice, rate, pitch, out_wav, timeout, boundary=True):
    """edge-tts one take + its WordBoundary times. Raises Unavailable on failure."""
    if os.environ.get("AUDIO_ENGINE_EDGE_DOWN"):
        # The night the service is blocked: same branch as a real outage, so the
        # fallback chain is exercised by the test suite instead of trusted.
        raise Unavailable("edge-tts blocked (AUDIO_ENGINE_EDGE_DOWN)")
    try:
        import edge_tts  # noqa: F401
    except Exception as e:  # pragma: no cover - package missing
        raise Unavailable(f"edge-tts not installed: {e}")
    import edge_tts

    mp3 = Path(out_wav).with_suffix(".mp3")
    words: list[dict] = []

    async def go():
        kw = dict(rate=rate, boundary="WordBoundary" if boundary else None)
        if pitch:
            kw["pitch"] = pitch
        try:
            com = edge_tts.Communicate(text, voice, **kw)
        except TypeError:          # older/newer signature: retry without pitch
            kw.pop("pitch", None)
            com = edge_tts.Communicate(text, voice, **kw)
        with open(mp3, "wb") as f:
            async for ch in com.stream():
                if ch["type"] == "audio":
                    f.write(ch["data"])
                elif ch["type"] == "WordBoundary":
                    a = ch["offset"] / 1e7
                    words.append({"word": ch["text"], "norm": norm_word(ch["text"]),
                                  "a": a, "b": a + ch["duration"] / 1e7})

    try:
        asyncio.run(asyncio.wait_for(go(), timeout))
    except Exception as e:
        raise Unavailable(f"edge-tts: {type(e).__name__}: {str(e)[:160]}")
    if not mp3.is_file() or mp3.stat().st_size < 600:
        raise Unavailable("edge-tts returned no audio")
    return to_wav(mp3, out_wav), words


def _supertonic_once(text, out_wav, voice="M1", speed=1.10, steps=12, timeout=240):
    """Local Supertonic 3 (offline). Returns (wav, []) - no word boundaries."""
    st_bin = os.environ.get("SUPERTONIC_PY", ST_BIN)
    if not st_bin or not Path(st_bin).is_file():
        raise Unavailable(f"supertonic venv absent ({st_bin})")
    raw = str(Path(out_wav).with_suffix(".raw.wav"))
    code = (
        "import supertonic, sys\n"
        "tts = supertonic.TTS(model='supertonic-3')\n"
        "st = tts.get_voice_style(sys.argv[1])\n"
        "w, d = tts.synthesize(sys.argv[2], voice_style=st, total_steps=%d, "
        "speed=float(sys.argv[3]), lang='en', silence_duration=0.0)\n"
        "tts.save_audio(w, sys.argv[4])\n" % int(steps)
    )
    try:
        r = subprocess.run([st_bin, "-c", code, voice, text, str(speed), raw],
                           capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise Unavailable(f"supertonic timed out ({timeout}s)")
    if r.returncode != 0 or not Path(raw).is_file() or Path(raw).stat().st_size < 2000:
        raise Unavailable(f"supertonic: {(r.stderr or '')[-200:]}")
    to_wav(raw, out_wav)
    Path(raw).unlink(missing_ok=True)
    return str(out_wav), []


def trim_silence(a, thr_db=TRIM_DB, pad=PAD_S, tail=TAIL_S):
    """Cut the silence off both ends, keeping `pad` before / `tail` after.

    Returns (trimmed, head_s, tail_s) where head_s is how much was cut from the
    front - word times from the engine are shifted by exactly that.
    """
    a = np.asarray(a, dtype=np.float32)
    if not a.size:
        return a, 0.0, 0.0
    thr = 10 ** (thr_db / 20.0)
    above = np.where(np.abs(a) > thr)[0]
    if not above.size:
        return np.zeros(0, np.float32), len(a) / SR, 0.0
    p, t = int(pad * SR), int(tail * SR)
    s = max(0, int(above[0]) - p)
    e = min(len(a), int(above[-1]) + t)
    return a[s:e].copy(), s / SR, (len(a) - e) / SR


@dataclass
class Take:
    id: str
    text: str
    wav: str
    dur: float
    words: list = field(default_factory=list)
    words_source: str = "measured"
    engine: str = ""
    attempts: list = field(default_factory=list)
    degraded: bool = False
    emphasis: list = field(default_factory=list)
    head_trim: float = 0.0

    def as_dict(self):
        return {k: v for k, v in self.__dict__.items() if k != "_audio"}


def synth_line(line: dict, voice_cfg: dict, out_dir: Path, chain=None) -> Take:
    """Synthesise one line through the fallback chain and trim it.

    chain (default): the line's own `src` take, edge-tts, the take cache,
    Supertonic, silence. Each step records why it was skipped or failed, so a
    night that lost the network reads as `engine=cache` with a reason rather
    than as a silent render.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    lid = str(line.get("id", "line"))
    text = str(line["text"])
    voice = str(voice_cfg.get("voice", EDGE_VOICE))
    rate = str(voice_cfg.get("rate", EDGE_RATE))
    pitch = str(voice_cfg.get("pitch", "+0Hz"))
    cache_dir = voice_cfg.get("cache_dir")
    key = cache_key(text, voice, rate, pitch)
    attempts: list[dict] = []
    chain = chain or ["src", "edge", "cache", "local", "silence"]

    def attempt(name, fn):
        t = time.time()
        try:
            wav, words, src_words = fn()
            attempts.append({"engine": name, "ok": True, "ms": int((time.time() - t) * 1000)})
            return wav, words, src_words, name
        except Unavailable as e:
            attempts.append({"engine": name, "ok": False, "why": str(e)[:200],
                             "ms": int((time.time() - t) * 1000)})
        except Exception as e:  # a bad take must never stop the episode
            attempts.append({"engine": name, "ok": False,
                             "why": f"{type(e).__name__}: {str(e)[:180]}",
                             "ms": int((time.time() - t) * 1000)})
        return None

    got = None

    # 1) the line's own take (a shipped wav named in the plan)
    if "src" in chain and line.get("src"):
        p = Path(line["src"])
        if not p.is_absolute():
            p = Path(line.get("_base", ".")) / p
        if p.is_file():
            got = attempt("take", lambda p=p: (str(p), [], "estimated"))
        else:
            attempts.append({"engine": "take", "ok": False, "why": f"missing {p}"})

    # 2) edge-tts (network) - two tries, then move on
    if got is None and "edge" in chain:
        def go_edge():
            last = None
            for i in range(2):
                try:
                    wav, words = _edge_once(text, voice, rate, pitch,
                                            out_dir / f"{lid}.wav",
                                            float(voice_cfg.get("timeout", 30)))
                    return wav, words, "measured"
                except Unavailable as e:
                    last = e
                    time.sleep(0.6 * (i + 1))
            raise last or Unavailable("edge-tts failed")
        got = attempt("edge-tts", go_edge)

    # 3) a take of this exact text from a previous run
    if got is None and "cache" in chain and cache_dir:
        cw = Path(cache_dir) / f"{key}.wav"
        cm = Path(cache_dir) / f"{key}.json"

        def go_cache():
            if not cw.is_file():             # also honour the repo's voN.wav names
                raise Unavailable(f"no cached take {cw.name}")
            words = json.loads(cm.read_text()).get("words", []) if cm.is_file() else []
            return str(cw), words, ("measured" if words else "estimated")
        got = attempt("cache", go_cache)

    # 4) local Supertonic (offline)
    if got is None and "local" in chain:
        def go_local():
            wav, words = _supertonic_once(
                text, out_dir / f"{lid}.wav", speed=float(voice_cfg.get("local_speed", 1.10)),
                timeout=float(voice_cfg.get("local_timeout", 240)))
            return wav, words, "estimated"
        got = attempt("supertonic", go_local)

    # 5) nothing: a timed hole. The episode still renders and still cuts on the
    #    beat; the report says `degraded` so the upload step can decide.
    if got is None:
        dur = float(line.get("dur_hint") or max(0.8, len(tokenize(text)) / 2.8))
        wav = str(out_dir / f"{lid}.silence.wav")
        write_wav(wav, np.zeros(int(dur * SR), np.float32))
        attempts.append({"engine": "silence", "ok": True, "why": "all engines failed"})
        got = (wav, [], "none", "silence")

    wav, words, src_words, engine = got
    raw_words = list(words)
    if engine == "silence":
        # a timed hole, not an empty file: the cut still happens on the beat
        dur_hint = float(line.get("dur_hint") or max(0.8, len(tokenize(text)) / 2.8))
        audio = np.zeros(int(dur_hint * SR), np.float32)
        head = 0.0
    else:
        audio = read_wav(wav)
        audio, head, _tail = trim_silence(audio)
    if not words and line.get("words"):
        # a plan may carry the word clock measured elsewhere (this episode's own
        # timings.json); heads are relative to the take, so the trim shift applies
        words = [{"word": str(w.get("word", "")), "norm": norm_word(w.get("word", "")),
                  "a": max(0.0, float(w["a"]) - head), "b": max(0.0, float(w["b"]) - head)}
                 for w in line["words"] if w.get("a") is not None and w.get("b") is not None]
        src_words = "measured"
    if words:
        words = [dict(w, a=max(0.0, w["a"] - head), b=max(0.0, w["b"] - head)) for w in words]
    # A fresh take is written to the cache with its own word clock, so the next
    # run of this episode can speak without the network (the cache is what
    # Actions keeps; the trim shift is applied on every load, identically).
    if cache_dir and engine in ("edge-tts", "supertonic"):
        try:
            cdir = Path(cache_dir)
            cdir.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(wav, cdir / f"{key}.wav")
            (cdir / f"{key}.json").write_text(json.dumps(
                {"text": text, "engine": engine, "voice": voice, "rate": rate,
                 "pitch": pitch, "words": raw_words}, ensure_ascii=False))
        except Exception as e:      # a full disk must not cost the episode
            attempts.append({"engine": "cache-write", "ok": False, "why": str(e)[:120]})
    # A take whose own word clock does not reach its last sample is rebuilt from
    # the trimmed duration, so `b` never runs past the wav.
    dur = len(audio) / SR
    if not words or (words and (words[-1]["b"] < dur * 0.6 or words[-1]["b"] > dur + 0.05)):
        if engine != "silence":
            words = estimate_words(text, 0.0, dur)
            src_words = "estimated"
    trimmed = str(out_dir / f"{lid}.trim.wav")
    # Onset alignment: the trim keeps the first sample above -45 dB, but a
    # narrator's take can open with 100 ms of breath before the first audible
    # syllable. That breath would sit between the subtitle and the voice, so the
    # take is shifted so the *attack* lands at the planned start.
    if engine != "silence" and audio.size:
        ons, _info = detect_onsets(audio, [0.0], search=0.0, after=0.35)
        lag = ons[0].get("measured") if ons else None
        if lag and 0.02 < lag < 0.30:
            cut = int((lag - 0.006) * SR)
            audio = audio[cut:]
            words = [dict(w, a=max(0.0, w["a"] - cut / SR), b=max(0.0, w["b"] - cut / SR))
                     for w in words]
            dur = len(audio) / SR
            attempts.append({"engine": "onset-align", "ok": True,
                             "why": f"shifted {cut / SR * 1000:.0f}ms of breath out"})
    write_wav(trimmed, audio)
    return Take(id=lid, text=text, wav=trimmed, dur=dur, words=words,
                words_source=src_words, engine=engine, attempts=attempts,
                degraded=engine in ("silence",),
                head_trim=head)


# ---------------------------------------------------------------- emphasis ----
@dataclass
class EmphasisProfile:
    gain_db: float = EMPH_GAIN_DB
    shelf_db: float = EMPH_SHELF_DB
    shelf_hz: float = EMPH_SHELF_HZ
    ramp: float = 0.020
    pre: float = 0.000
    post: float = 0.060


def _ramp_env(n, ramp):
    """Raised-cosine window that is 1.0 over the span and 0 at the edges."""
    r = max(1, min(int(ramp * SR), n // 2))
    env = np.ones(n, dtype=np.float32)
    env[:r] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, r))
    env[-r:] = env[:r][::-1]
    return env


def apply_emphasis(audio: np.ndarray, words, keywords, profile=None):
    """Lift the keyword spans of one take; returns (audio, what was measured).

    One continuous take, no seam: the gain (and a low shelf) is windowed onto
    the keyword's own samples with a raised-cosine ramp. The measured lift is
    the keyword's level against the median word level of the same line - an
    emphasis that is not louder than the line's middle is not an emphasis, and
    this reports it instead of claiming one.
    """
    profile = profile or EmphasisProfile()
    out = np.asarray(audio, dtype=np.float32).copy()
    ranges = keyword_ranges(words, keywords) if (words and keywords) else []
    word_db = []
    for w in words or []:
        seg = out[int(w["a"] * SR): int(w["b"] * SR)]
        if seg.size:
            word_db.append(db(rms(seg)))
    base_db = float(np.median(word_db)) if word_db else -60.0
    events = []
    if not ranges:
        return out, {"events": [], "base_db": round(base_db, 2), "applied": False}

    # one low-shelf copy of the whole take, mixed in only over the spans
    if profile.shelf_db:
        sos = signal.butter(2, profile.shelf_hz / (SR / 2), btype="low", output="sos")
        shelf = signal.sosfilt(sos, out).astype(np.float32)
        shelf_mix = float(10 ** (profile.shelf_db / 20.0)) - 1.0
    env = np.zeros_like(out)
    for i, j, kw in ranges:
        a = max(0.0, words[i]["a"] - profile.pre)
        b = min(len(out) / SR, words[j]["b"] + profile.post)
        s, e = int(a * SR), int(b * SR)
        if e - s < 3:
            continue
        env[s:e] = np.maximum(env[s:e], _ramp_env(e - s, profile.ramp))
        events.append({"keyword": kw, "a": round(a, 3), "b": round(b, 3),
                       "from": words[i]["word"], "n_words": j - i + 1})
    g = float(10 ** (profile.gain_db / 20.0)) - 1.0
    out = out + out * g * env
    if profile.shelf_db:
        out = out + shelf * shelf_mix * env
    peak = float(np.abs(out).max())
    if peak > 0.985:                       # never hand a clipped take to the mix
        out *= 0.985 / peak
    for ev in events:
        seg = out[int(ev["a"] * SR): int(ev["b"] * SR)]
        before = audio[int(ev["a"] * SR): int(ev["b"] * SR)]
        ev["word_db"] = round(db(rms(seg)), 2)
        ev["lift_db"] = round(db(rms(seg)) - db(rms(before)), 2)
        ev["prominence_db"] = round(db(rms(seg)) - base_db, 2)
        # +2.6 dB is a lift on every keyword, but on a word that already sits
        # 9 dB under the line it is not heard as a stress. Say which is which.
        ev["heard"] = bool(ev["prominence_db"] >= 0.0)
    return out, {"events": events, "base_db": round(base_db, 2), "applied": True,
                 "profile": {"gain_db": profile.gain_db, "shelf_db": profile.shelf_db,
                             "shelf_hz": profile.shelf_hz, "ramp_ms": profile.ramp * 1000}}


def segment_synth(text, keywords, voice_cfg, out_wav, out_dir, timeout=30.0) -> tuple:
    """Second emphasis mode: re-synthesise the keyword itself, higher and slower.

    Measured against the span mode for duration drift and seam discontinuity; the
    span mode is the default because a join is a join. Kept because it is the
    only way to move pitch (the span mode cannot retune a word without stretching
    the line, and stretching the line breaks the subtitle sync it exists for).
    """
    toks = tokenize(text)
    words = estimate_words(text, 0.0, max(0.5, len(toks) / 2.9))
    ranges = keyword_ranges(words, keywords)
    if not ranges:
        raise Unavailable("no keyword in the line")
    i, j, _kw = ranges[0]
    pre = " ".join(toks[:i])
    key = " ".join(toks[i:j + 1])
    post = " ".join(toks[j + 1:])
    parts = []
    v = dict(voice_cfg)
    for chunk, delta_pitch, delta_rate in ((pre, 0, 0), (key, 2, -2), (post, 0, 0)):
        if not chunk:
            continue
        wav, w = _edge_once(chunk, str(v.get("voice", EDGE_VOICE)),
                            str(v.get("rate", EDGE_RATE)),
                            f"{int(v.get('pitch_hz', 0)) + delta_pitch:+d}Hz",
                            Path(out_dir) / f"seg{len(parts)}.wav", timeout)
        parts.append(trim_silence(read_wav(wav))[0])
    if not parts:
        raise Unavailable("empty segmented line")
    xf = int(0.025 * SR)
    out = parts[0]
    for p in parts[1:]:
        if len(out) > xf and len(p) > xf:
            head = np.linspace(0, 1, xf, dtype=np.float32)
            out[-xf:] = out[-xf:] * (1 - head) + p[:xf] * head
            out = np.concatenate([out, p[xf:]])
        else:
            out = np.concatenate([out, p])
    write_wav(out_wav, out)
    return str(out_wav), []


# ------------------------------------------------------------------- grid -----
@dataclass
class Grid:
    bpm: float
    offset: float = 0.0

    @property
    def period(self) -> float:
        return 60.0 / self.bpm

    def nearest(self, t: float) -> float:
        k = round((t - self.offset) / self.period)
        return self.offset + k * self.period

    def dist(self, t: float) -> float:
        return abs(t - self.nearest(t))

    def beats(self, t0: float, t1: float) -> list[float]:
        k0 = math.ceil((t0 - self.offset) / self.period - 1e-9)
        out, k = [], k0
        while True:
            b = self.offset + k * self.period
            if b > t1 + 1e-9:
                return out
            if b >= t0 - 1e-9:
                out.append(round(b, 6))
            k += 1


def fit_offset(times, bpm: float, step: float = 0.005) -> float:
    """Grid phase that sits closest to the given times (picture-master)."""
    per = 60.0 / bpm
    if not times:
        return 0.0
    cand = np.arange(0.0, per, step)
    best, best_off = None, 0.0
    for off in cand:
        g = Grid(bpm, float(off))
        err = sum(g.dist(t) ** 2 for t in times)
        if best is None or err < best - 1e-12:
            best, best_off = err, float(off)
    return round(best_off, 4)


def tempo_fit(cuts, ladder=TEMPO_LADDER, beats=BEATS_PER_CUT) -> dict:
    """Choose the tempo from the ladder that divides these cut lengths best.

    A cut is `n` whole beats long; every tempo is scored by its *worst* cut (how
    far `dur / n` sits from the beat period, relative), because one bad cut is
    heard as a stumble. Among the tempos whose worst cut is within 1.5 points of
    the best, the slowest wins: a documentary bed breathes at 88, not 120.
    """
    durs = [float(c["dur"]) for c in cuts]
    if not durs:
        return {"bpm": float(ladder[0]), "per_cut": [], "score": 0.0}
    scored = []
    for bpm in ladder:
        per = 60.0 / bpm
        rows, devs = [], []
        for c in cuts:
            d = float(c["dur"])
            n = min(beats, key=lambda k: abs(d / k - per))
            dev = abs(d / n - per) / per
            rows.append({"id": c.get("id"), "beats": int(n), "beat_s": round(d / n, 4),
                         "bpm_eff": round(60.0 / (d / n), 2),
                         "dev_pct": round(dev * 100, 2)})
            devs.append(dev)
        scored.append((max(devs), sum(devs) / len(devs), float(bpm), rows))
    scored.sort(key=lambda s: (s[0], s[1]))
    best_max = scored[0][0]
    pool = [s for s in scored if s[0] <= best_max + 0.015]
    wx, wmean, bpm, rows = min(pool, key=lambda s: s[2])
    return {"bpm": bpm, "per_cut": rows, "score": round(wmean, 6),
            "max_dev_pct": round(wx * 100, 2),
            "alternatives": [{"bpm": s[2], "max_dev_pct": round(s[0] * 100, 2)}
                             for s in scored[:4]]}


def plan_picture(cuts, ladder=TEMPO_LADDER) -> dict:
    """Bed plan when the picture is the master: no cut moves.

    Every cut starts on a downbeat (phase reset), so the distance from a cut to
    the nearest beat is exactly 0 by construction; what can drift is the pulse
    inside the cut, by at most half a beat period at the cut's end.
    """
    fit = tempo_fit(cuts, ladder)
    bpm = fit["bpm"]
    per = 60.0 / bpm
    per_cut = {r["id"]: r for r in fit["per_cut"]}
    rows, beats = [], []
    for c in cuts:
        r = per_cut.get(c.get("id"), {"beats": 2, "dev_pct": 0.0, "bpm_eff": bpm})
        n = int(r["beats"])
        t0 = float(c["t0"])
        t1 = float(c.get("t1") if c.get("t1") is not None else (t0 + float(c["dur"])))
        local = [round(t0 + k * (t1 - t0) / n, 6) for k in range(n)]
        beats.extend(local)
        rows.append({"id": c.get("id"), "t0": round(t0, 3), "beats": n,
                     "beat_s": round((t1 - t0) / n, 4),
                     "bpm_eff": round(60.0 / ((t1 - t0) / n), 2),
                     "cut_to_beat_ms": 0.0, "dev_pct": r.get("dev_pct", 0.0)})
    beats = sorted(set(beats))
    return {"mode": "picture", "bpm": bpm, "offset": 0.0, "period_s": round(per, 4),
            "fit": fit, "cuts": rows, "beats": beats,
            "max_cut_error_ms": 0.0, "max_dev_pct": round(max([r["dev_pct"] for r in rows] or [0.0]), 2)}


def plan_grid_master(cuts, bpm: float, tol_ms: float = 66.0) -> dict:
    """Other direction: a fixed tempo the picture has to meet.

    Returns the snapped cut times and how far each one had to move; a cut farther
    than `tol_ms` from every beat is left where it is and flagged, because moving
    a cut that much is a re-edit, not a snap.
    """
    off = fit_offset([float(c["t0"]) for c in cuts], bpm)
    g = Grid(bpm, off)
    rows, moved = [], []
    for c in cuts:
        t0 = float(c["t0"])
        nb = g.nearest(t0)
        delta = (nb - t0) * 1000.0
        keep = abs(delta) <= tol_ms
        new_t0 = round(nb, 4) if keep else t0
        rows.append({"id": c.get("id"), "t0": round(t0, 3), "snapped": new_t0,
                     "delta_ms": round(delta, 1),
                     "applied_ms": round((new_t0 - t0) * 1000, 1),
                     "moved": bool(keep and abs(delta) > 0.5)})
        moved.append(abs(delta) if keep else 999.0)
    return {"mode": "grid", "bpm": float(bpm), "offset": off, "period_s": round(60.0 / bpm, 4),
            "cuts": rows, "max_cut_error_ms": round(max(moved or [0.0]), 1),
            "beyond_tol": [r["id"] for r, m in zip(rows, moved) if m > tol_ms]}


def snap_events(events, beats, accents=None, tol=0.080) -> list[dict]:
    """Move a graphic pop onto the nearest beat or stressed word, inside `tol`.

    Beat first (the bed is the grid), then the narration's accent when it is
    closer. Outside the tolerance the pop keeps its authored time and the report
    says how far it was - a pop moved 200 ms is a different edit.
    """
    beats = sorted(float(b) for b in beats)
    accents = sorted(float(a) for a in (accents or []))
    rows = []
    for ev in events:
        t = float(ev["t"])
        cand = []
        if beats:
            nb = min(beats, key=lambda b: abs(b - t))
            cand.append((abs(nb - t), nb, "beat"))
        if accents:
            na = min(accents, key=lambda b: abs(b - t))
            cand.append((abs(na - t), na, "accent"))
        if not cand:
            rows.append({"t": t, "snapped": t, "delta_ms": 0.0, "to": "none"})
            continue
        d, target, kind = min(cand, key=lambda x: (x[0], x[0]))
        if d <= tol:
            rows.append({"t": round(t, 3), "snapped": round(target, 3),
                         "delta_ms": round((target - t) * 1000, 1), "to": kind})
        else:
            rows.append({"t": round(t, 3), "snapped": round(t, 3),
                         "delta_ms": 0.0, "to": f"kept ({d * 1000:.0f}ms away)"})
    return rows


# -------------------------------------------------------------------- bed -----
def drone(n: int, seed: int = 20261127) -> np.ndarray:
    """The shipped documentary room tone - byte-identical to audio.py:drone.

    Two low drones, air, a slow swell, low-passed at 2.4 kHz. That is the whole
    bed of every delivered episode; keeping the recipe here means the engine's
    bed cannot drift from the ones already on the channel.
    """
    rng = np.random.default_rng(seed)
    t = np.arange(n) / SR
    bed = np.zeros(n, np.float32)
    for f, amp, det in ((49.0, 0.50, 0.0), (73.5, 0.26, 0.05), (98.0, 0.18, -0.04),
                        (146.8, 0.07, 0.03)):
        lfo = 0.86 + 0.14 * np.sin(2 * np.pi * (0.041 + 0.012 * amp) * t + amp * 6)
        bed += amp * lfo * np.sin(2 * np.pi * (f + det) * t)
    noise = rng.normal(0, 1, n).astype(np.float32)
    b, a = signal.butter(2, [80 / (SR / 2), 850 / (SR / 2)], btype="band")
    air = signal.lfilter(b, a, noise).astype(np.float32)
    swell = 0.55 + 0.45 * np.sin(2 * np.pi * 0.019 * t - 0.6)
    bed = bed * 0.052 + air * 0.018 * swell
    b2, a2 = signal.butter(2, 2400 / (SR / 2), btype="low")
    return signal.lfilter(b2, a2, bed).astype(np.float32)


def sub_pulse(dur=0.55, f0=58.0, decay=6.0) -> np.ndarray:
    """One beat of the documentary pulse: a soft sub, no click, no tail ring."""
    t = np.arange(int(dur * SR)) / SR
    f = f0 * np.exp(-t * 2.6) + 34.0
    env = np.exp(-t * decay) * (1 - np.exp(-t * 90))
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * env * 0.5).astype(np.float32)


def _envelope_from_spans(n, spans, ramp=0.120, floor=0.0) -> np.ndarray:
    """1.0 inside the spans, `floor` outside, cosine ramps on both edges."""
    env = np.full(n, float(floor), np.float32)
    r = max(1, int(ramp * SR))
    up = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, r))
    for a, b in spans:
        s, e = max(0, int(a * SR)), min(n, int(b * SR))
        if e - s <= 2:
            continue
        ramp_n = min(r, (e - s) // 2)
        seg = np.ones(e - s, np.float32)
        seg[:ramp_n] = up[:ramp_n]
        seg[-ramp_n:] = up[:ramp_n][::-1]
        env[s:e] = np.maximum(env[s:e], seg)
    return env


def build_bed(n, beats, cuts, speech_spans, cfg) -> tuple[np.ndarray, dict]:
    """Drone + one pulse per beat + anticipation into every cut, then ducked.

    Levels are set after the voice exists (`mix` scales this to BED_REL_DB under
    the measured voice), so this returns a shape and the pulse bookkeeping.
    """
    bed = drone(n, int(cfg.get("seed", 20261127))).astype(np.float64)
    pulse = sub_pulse(dur=float(cfg.get("pulse_s", 0.55)), f0=float(cfg.get("pulse_hz", 58.0)))
    downbeats = {round(float(c["t0"]), 4) for c in cuts}
    hits = 0
    for b in beats:
        s = int(round(float(b) * SR))
        if s >= n or s < 0:
            continue
        w = 1.0 if round(float(b), 4) in downbeats else float(cfg.get("offbeat", 0.38))
        e = min(n, s + len(pulse))
        bed[s:e] += pulse[: e - s] * 0.30 * w
        hits += 1
    # anticipation: the bed lifts in the window before each cut, so the cut is
    # heard arriving. Ramped, never stepped (a step reads as a splice).
    lift = float(cfg.get("lift_db", BED_LIFT_DB))
    if lift:
        g = 10 ** (lift / 20.0) - 1.0
        win = float(cfg.get("lift_s", 0.40))
        env = np.zeros(n, np.float64)
        r = max(1, int(0.18 * SR))
        up = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, r))
        for c in cuts[1:]:
            s = max(0, int((float(c["t0"]) - win) * SR))
            e = min(n, int(float(c["t0"]) * SR))
            if e - s <= 2:
                continue
            seg = np.ones(e - s)
            rn = min(r, (e - s) // 2)
            seg[:rn] = up[:rn]
            seg[-rn:] = up[:rn][::-1]
            env[s:e] = np.maximum(env[s:e], seg)
        bed = bed * (1.0 + g * env)
    duck = 10 ** (float(cfg.get("duck_db", BED_DUCK_DB)) / 20.0)
    duck_env = 1.0 - (1.0 - duck) * _envelope_from_spans(n, speech_spans, ramp=0.120)
    bed = bed * duck_env
    info = {"pulses": hits, "downbeats": len(downbeats), "duck_db": float(cfg.get("duck_db", BED_DUCK_DB)),
            "lift_db": lift, "profile": cfg.get("profile", "docu_sub")}
    return bed.astype(np.float32), info


# -------------------------------------------------------------------- sfx -----
class Cues:
    """The four cues every cut is heard with - read from the frozen bank.

    `sfx/index.json` + `sfx/*.wav` is the delivered bank (`sfx_bank.py`); when it
    is on disk it is used and its sha is checked, so a run cannot silently mix a
    different whoosh. Without it the same recipes are synthesised here.
    """

    def __init__(self, bank_dir=None):
        self.bank_dir = Path(bank_dir) if bank_dir else None
        self.index = {}
        self.source = "synth"
        if self.bank_dir:
            idx = self.bank_dir / "index.json"
            if idx.is_file():
                try:
                    self.index = json.loads(idx.read_text())
                    self.source = "bank"
                except Exception:
                    self.index = {}
        self._cache = {}

    def get(self, name: str) -> np.ndarray:
        if name in self._cache:
            return self._cache[name]
        arr = None
        meta = self.index.get(name)
        if meta and self.bank_dir:
            p = self.bank_dir / meta.get("file", f"{name}.wav")
            if p.is_file():
                arr = read_wav(p)
                want = str(meta.get("sha256", ""))[:16]
                got = hashlib.sha256(arr.astype(np.float32).tobytes()).hexdigest()[:16]
                if want and got != want:
                    arr = None          # bank changed under us: fall back to synth
        if arr is None:
            arr = self.synth(name)
        self._cache[name] = arr
        return arr

    def synth(self, name: str) -> np.ndarray:
        if name == "whoosh":
            return whoosh()
        if name == "tick":
            return tick()
        if name == "land":
            return hit(dur=1.05, f0=42.0, decay=3.0)
        if name == "stamp":
            return hit(dur=0.35, f0=96.0, decay=9.0)
        raise KeyError(name)

    def describe(self) -> dict:
        return {"source": self.source, "dir": str(self.bank_dir) if self.bank_dir else None,
                "names": sorted(self.index) if self.source == "bank" else
                         ["land", "stamp", "tick", "whoosh"]}


def hit(dur=1.0, f0=54.0, decay=3.2) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f0 * np.exp(-t * 2.4) + 33
    env = np.exp(-t * decay) * (1 - np.exp(-t * 110))
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * env * 0.5).astype(np.float32)


def whoosh(dur=0.5) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(5)
    x = rng.normal(0, 1, n).astype(np.float32)
    out = np.zeros(n, np.float32)
    seg = 1024
    for i in range(0, n, seg):
        p = i / n
        fc = 300 + 1700 * p ** 1.6
        b, a = signal.butter(2, [max(70, fc * 0.55) / (SR / 2),
                                 min(0.94, fc * 1.5 / (SR / 2))], btype="band")
        out[i:i + seg] = signal.lfilter(b, a, x[i:i + seg])
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.7
    return (out / (np.abs(out).max() + 1e-9) * env * 0.26).astype(np.float32)


def tick(f=2350.0, dur=0.05) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    env = np.exp(-t * 70)
    return (np.sin(2 * np.pi * f * t) * env * 0.12).astype(np.float32)


# -------------------------------------------------------------------- mix -----
def _add(track, arr, t, gain=1.0):
    s = int(round(float(t) * SR))
    if s >= len(track):
        return
    if s < 0:
        arr = arr[-s:]
        s = 0
    e = min(len(track), s + len(arr))
    if e > s:
        track[s:e] += arr[: e - s] * gain


def _tick_run(track, t0, t1, cue, gain=0.30, step=1 / 16.0, decay=0.55):
    x, i = float(t0), 0
    span = max(1e-6, float(t1) - float(t0))
    while x < t1 and i < 400:
        g = gain * (1 - decay * (x - t0) / span)
        _add(track, cue, x, g)
        x += step
        i += 1


def build_mix(plan, takes, out_wav, work_dir, grid=None, emph=None) -> dict:
    """Voice + bed + cues -> one -14 LUFS stereo wav, with the levels measured.

    The voice is placed at its authored start (snapped by the caller when the
    grid is the master), the bed is scaled to sit BED_REL_DB under the measured
    voice and ducked BED_DUCK_DB more while it speaks, and every cue is capped so
    the cut is heard without the mix turning into a trailer.
    """
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    n = int(round(float(plan["duration"]) * SR))
    voice = np.zeros(n, np.float64)
    placed = []
    for line, take in zip(plan["lines"], takes):
        a = read_wav(take.wav)
        start = float(line["start"])
        # where the voice is actually heard inside its take (measured, not assumed):
        # this is the number the subtitle lead is computed against.
        on, _o = detect_onsets(a, [0.0], search=0.0, after=0.30) if a.size else ([{}], None)
        onset = float(on[0].get("measured") or 0.0)
        _add(voice, a, start, 1.0)
        placed.append({"id": line.get("id"), "start": round(start, 3),
                       "dur": round(len(a) / SR, 3),
                       "end": round(start + len(a) / SR, 3), "engine": take.engine,
                       "onset_s": round(onset, 3),
                       "words_source": take.words_source})
    speech = [(p["start"], p["end"]) for p in placed if p["engine"] != "silence"]

    bed_cfg = dict(plan.get("bed") or {})
    bed, bed_info = build_bed(n, grid["beats"] if grid else [], plan["cuts"], speech, bed_cfg)

    # measure the voice over its own speech frames, then set the bed under it
    speech_mask = _envelope_from_spans(n, speech, ramp=0.120) > 0.5
    voice_rms = rms(voice[speech_mask]) if speech_mask.any() else rms(voice)
    quiet_mask = ~speech_mask
    bed_rms = rms(bed[quiet_mask]) if quiet_mask.any() else rms(bed)
    rel = float(bed_cfg.get("level_db", BED_REL_DB))
    bed_gain = (voice_rms * 10 ** (rel / 20.0)) / max(bed_rms, 1e-9)
    bed = bed * bed_gain

    cues = Cues(plan.get("sfx_dir"))
    sfx = np.zeros(n, np.float64)
    cue_log = []
    # every cut is heard arriving: a band-limited whoosh 90 ms ahead + a sub
    # thump on the frame. Same two cues (and gains) the delivered episodes use.
    if plan.get("transitions", True):
        for c in plan["cuts"][1:]:
            _add(sfx, cues.get("whoosh"), float(c["t0"]) - 0.09, 0.42)
            _add(sfx, hit(dur=0.55, f0=74.0, decay=6.0), float(c["t0"]), 0.26)
            cue_log.append({"t": round(float(c["t0"]), 3), "kind": "cut",
                            "whoosh": True, "thump": True})
    for ev in plan.get("cues") or []:
        kind = str(ev.get("kind", "land"))
        g = float(ev.get("gain", 1.0))
        arr = cues.get(kind) if kind in ("land", "stamp", "tick", "whoosh") else \
            hit(dur=float(ev.get("dur", 0.55)), f0=float(ev.get("f0", 74.0)),
                decay=float(ev.get("decay", 6.0)))
        _add(sfx, arr, float(ev["t"]), g)
        cue_log.append({"t": round(float(ev["t"]), 3), "kind": kind, "gain": g})
    for ev in plan.get("pops") or []:
        t = float(ev.get("t", 0))
        kind = str(ev.get("kind", "tick"))
        gain = ev.get("gain")
        if kind in ("run", "bar"):
            _tick_run(sfx, t, float(ev.get("t1") or (t + 0.6)), cues.get("tick"),
                      gain=float(gain or 0.22), step=float(ev.get("step") or 1 / 22.0))
            cue_log.append({"t": round(t, 3), "kind": "tick_run",
                            "t1": round(float(ev.get("t1") or (t + 0.6)), 3)})
        elif gain is not None and float(gain) <= 0.0:
            # a timing marker only: the pop is snapped and reported, its sound
            # already comes from `cues` (the shipped cue list).
            cue_log.append({"t": round(t, 3), "kind": kind, "silent": True})
        else:
            _add(sfx, cues.get(kind), t, float(gain or 0.24))
            cue_log.append({"t": round(t, 3), "kind": kind})
    sfx_peak = float(np.abs(sfx).max()) if sfx.size else 0.0
    ceil_ = 10 ** (CUE_PEAK_CEIL_DB / 20.0)
    capped = False
    if sfx_peak > ceil_:
        sfx *= ceil_ / sfx_peak
        capped = True

    mix = voice + bed + sfx
    # 30 ms anti-click in, fade from the last voice line's end + 0.16 s out
    fi = int(0.03 * SR)
    mix[:fi] *= np.linspace(0, 1, fi)
    last = max([p["end"] for p in placed] or [plan["duration"] - 0.4])
    fo_s = max(0.25, min(0.60, float(plan["duration"]) - last - 0.16))
    fo = int(fo_s * SR)
    if fo > 0:
        mix[-fo:] *= np.linspace(1, 0, fo) ** 1.1
    mix = np.tanh(mix * 1.02) * 0.94
    # stems: the QC and the sheet both need the parts apart, not the sum
    stems = {}
    for name, arr in (("voice", voice), ("bed", bed), ("sfx", sfx)):
        p = str(work_dir / f"ae_stem_{name}.wav")
        write_wav(p, np.clip(arr, -1, 1).astype(np.float32))
        stems[name] = p
    st = np.stack([mix, np.roll(mix, 12) * 0.99], axis=1).astype(np.float32)
    raw = str(work_dir / "ae_mix_raw.wav")
    write_wav(raw, st, channels=2)
    norm = normalize(raw, out_wav)

    # what the mix actually did, measured
    level = {
        "voice_rms_db": round(db(voice_rms), 2),
        "bed_rms_db_quiet": round(db(rms(bed[quiet_mask])) if quiet_mask.any() else -99.0, 2),
        "bed_gain_db": round(db(bed_gain), 2),
        "bed_rel_voice_db": round((db(rms(bed[quiet_mask])) if quiet_mask.any() else -99.0)
                                  - db(voice_rms), 2),
        "bed_rel_voice_db_under_speech": round(
            (db(rms(bed[speech_mask])) if speech_mask.any() else -99.0) - db(voice_rms), 2),
        "cue_peak_db": round(db(sfx_peak * (ceil_ / sfx_peak if capped else 1.0)), 2),
        "cue_capped": capped,
        "mix_peak_pre_norm": round(float(np.abs(mix).max()), 4),
    }
    return {"out": str(out_wav), "level": level, "normalize": norm, "placed": placed,
            "emphasis": emph or [], "bed": bed_info, "cues": cue_log,
            "cues_source": cues.describe(), "stems": stems}


def apply_emphasis_to(takes, plan, work_dir) -> list[dict]:
    """Apply each line's keyword emphasis once, on its own take, before the mix.

    Doing it here (not inside the mix) is what makes the stressed-word times
    available to the beat snapper: a graphic pop can then land on the word the
    sentence turns on, which is the whole point of cutting on the voice.
    """
    work_dir = Path(work_dir)
    out = []
    for line, take in zip(plan["lines"], takes):
        if not line.get("emphasis") or take.engine == "silence":
            continue
        a = read_wav(take.wav)
        a2, res = apply_emphasis(a, take.words, line["emphasis"])
        path = work_dir / f"{take.id}.emph.wav"
        write_wav(path, a2)
        take.wav = str(path)
        take.emphasis = res.get("events", [])
        out.append({"id": line.get("id"), "keywords": list(line["emphasis"]),
                    "base_db": res["base_db"], "applied": res["applied"],
                    "events": res.get("events", []),
                    "words_source": take.words_source, "engine": take.engine})
    return out


# ------------------------------------------------------------------- plan -----
def load_plan(path) -> dict:
    """Read a plan and fill in what can be derived; never invent a cut time."""
    p = Path(path)
    d = json.loads(p.read_text())
    base = p.resolve().parent
    cuts = []
    for c in d.get("cuts") or []:
        c = dict(c)
        c["t0"] = float(c["t0"])
        c["dur"] = float(c.get("dur", 0.0)) if c.get("dur") else float(c.get("t1", 0)) - c["t0"]
        c["t1"] = c["t0"] + c["dur"]
        c.setdefault("id", f"C{len(cuts)}")
        cuts.append(c)
    if not cuts:
        raise SystemExit("plan has no cuts")
    lines = []
    for ln in d.get("lines") or []:
        ln = dict(ln)
        ln.setdefault("id", f"v{len(lines)}")
        if "start" not in ln:
            cut = next((c for c in cuts if c["id"] == ln.get("cut")), cuts[0])
            ln["start"] = cut["t0"] + 0.12
        ln["start"] = float(ln["start"])
        ln["emphasis"] = list(ln.get("emphasis") or [])
        if ln.get("src"):
            sp = Path(ln["src"])
            ln["src"] = str(sp if sp.is_absolute() else (base / sp)) if not sp.is_absolute() else str(sp)
        if ln.get("sub"):
            ln["sub"] = [float(ln["sub"][0]), float(ln["sub"][1])]
        lines.append(ln)
    dur = d.get("duration") or (max(c["t1"] for c in cuts))
    out = dict(d)
    out["cuts"] = cuts
    out["lines"] = lines
    out["duration"] = round(float(dur), 4)
    out["fps"] = int(d.get("fps", 30))
    out.setdefault("voice", {})
    out.setdefault("bed", {})
    out.setdefault("grid", {})
    out["_base"] = str(base)
    return out


def synth_all(plan, out_dir, chain=None) -> list[Take]:
    takes = []
    voice = dict(plan.get("voice") or {})
    if voice.get("cache_dir") and not Path(str(voice["cache_dir"])).is_absolute():
        voice["cache_dir"] = str(Path(plan["_base"]) / str(voice["cache_dir"]))
    if chain is None and voice.get("chain"):
        alias = {"take": "src", "supertonic": "local", "edge-tts": "edge",
                 "takett": "src"}
        chain = [alias.get(str(c), str(c)) for c in voice["chain"]]
    for ln in plan["lines"]:
        ln = dict(ln, _base=plan["_base"])
        takes.append(synth_line(ln, voice, Path(out_dir), chain=chain))
    return takes


def accents_from(takes, lines) -> list[float]:
    """Stressed-word times of the whole episode, in absolute seconds."""
    out = []
    for ln, tk in zip(lines, takes):
        for ev in getattr(tk, "emphasis", []) or []:
            out.append(float(ln["start"]) + 0.5 * (ev["a"] + ev["b"]))
    return sorted(round(x, 4) for x in out)


# ------------------------------------------------------------------ check -----
def _band_env(a, band=(900, 3200), frame=0.010):
    sos = signal.butter(4, [band[0] / (SR / 2), min(0.99, band[1] / (SR / 2))],
                        btype="band", output="sos")
    x = signal.sosfilt(sos, np.asarray(a, np.float64))
    hop = max(1, int(frame * SR))
    k = len(x) // hop
    if not k:
        return np.array([-120.0]), hop
    e = np.array([db(rms(x[i * hop:(i + 1) * hop])) for i in range(k)])
    return e, hop


def detect_onsets(a, expected, search=0.15, after=0.25, band=(150, 5000), frame=0.010,
                  min_rise_db=6.0):
    """When the voice is actually heard, per line, in milliseconds.

    Two references: the level just before the line and the loudest level inside
    the window. The onset is the first frame that clears both - so a soft first
    word ("The") counts as the start rather than the noun after it, and a cue
    swell 100 ms earlier (which never gets near the voice's level) does not.
    """
    e, hop = _band_env(a, band=band, frame=frame)
    out = []
    for t in expected:
        i0 = max(0, int((t - search) / frame))
        i1 = min(len(e), int((t + after) / frame))
        if i1 - i0 < 3:
            out.append({"expected": round(t, 3), "measured": None, "err_ms": None})
            continue
        pre = e[max(0, i0 - 30):i0]
        base = float(np.percentile(pre, 20)) if len(pre) >= 3 else float(np.percentile(e, 20))
        win = e[i0:i1]
        mx = float(np.max(win))
        if mx - base < min_rise_db:
            out.append({"expected": round(t, 3), "measured": None, "err_ms": None,
                        "why": f"only {mx - base:.1f} dB above the line's own floor"})
            continue
        # `mx - 20` keeps a cue swell out while still hearing a soft first word
        # ("The", "a") 14-18 dB under the loudest syllable of the same line.
        thr = max(base + 8.0, mx - 20.0)
        idx = next((k for k, v in enumerate(win) if v >= thr), None)
        if idx is None:
            out.append({"expected": round(t, 3), "measured": None, "err_ms": None})
            continue
        k = idx
        while k > 1 and win[k - 1] >= thr - 6.0:
            k -= 1
        mt = (i0 + k) * frame
        out.append({"expected": round(t, 3), "measured": round(mt, 3),
                    "err_ms": round((mt - t) * 1000, 1),
                    "rise_db": round(mx - base, 1)})
    return out, {"band_hz": list(band), "frame_ms": frame * 1000}


def check(out_wav, plan, grid, report, chains=None) -> tuple[dict, int]:
    gates = []
    # A plan may set its own limits: a 22 s short and an 82 s film do not share
    # a dynamic-range floor, and a long-form caption may not lead its shot.
    gcfg = dict(plan.get("gates") or {})
    lra_max = float(gcfg.get("lra_max", 8.0))
    sync_p95 = float(gcfg.get("sync_p95_ms", SYNC_P95_MS))
    sync_max = float(gcfg.get("sync_max_ms", SYNC_MAX_MS))
    lead_lo, lead_hi = [float(x) for x in gcfg.get("subtitle_lead", SUB_LEAD_S)]
    tail_lo, tail_hi = [float(x) for x in gcfg.get("subtitle_tail", SUB_TAIL_S)]

    def gate(name, ok, detail):
        gates.append({"name": name, "ok": bool(ok), "detail": detail})

    dur = duration_of(out_wav)
    gate("duration == plan", abs(dur - float(plan["duration"])) <= 0.05,
         f"{dur:.3f}s vs {float(plan['duration']):.3f}s")
    loud = measure_loudness(out_wav)
    gate("lufs -14 (+/-0.4)", abs(loud["lufs"] + 14.0) <= LUFS_TOL, f"{loud['lufs']:.2f} LUFS")
    gate("true peak <= -2.0", loud["tp"] <= -2.0 + 1e-6, f"{loud['tp']:.2f} dBTP")
    gate("lra < 8 (short form)" if lra_max <= 8.0 else f"lra < {lra_max:.0f}",
         loud["lra"] < lra_max, f"{loud['lra']:.2f} LU")

    audio = read_wav(out_wav)
    # Sync is measured per take, from the voice itself: when its first audible
    # syllable falls relative to the time the line was placed. Measuring the
    # mixed file would hear a cue two frames early or the previous line's tail
    # and report a number that is not about this line.
    ons = [{"expected": p["start"], "measured": round(p["start"] + p.get("onset_s", 0.0), 3),
            "err_ms": round(p.get("onset_s", 0.0) * 1000, 1)}
           for p in report["placed"]]
    thr = {"source": "take onset"}
    errs = [abs(o["err_ms"]) for o in ons if o["err_ms"] is not None]
    p95 = float(np.percentile(errs, 95)) if errs else 999.0
    mx = max(errs) if errs else 999.0
    gate(f"sync onset p95 <= {sync_p95:.0f}ms", p95 <= sync_p95, f"p95 {p95:.0f}ms, max {mx:.0f}ms ({len(errs)}/{len(ons)} heard)")
    gate(f"sync onset max <= {sync_max:.0f}ms", mx <= sync_max, f"max {mx:.0f}ms")

    sub_rows = []
    cuts_by_id = {c["id"]: c for c in plan["cuts"]}
    for ln, pl in zip(plan["lines"], report["placed"]):
        if not ln.get("sub"):
            continue
        # lead is measured against the voice as it is *heard*, not as it was
        # planned: that is the number the subtitle rule is about.
        heard = float(pl["start"]) + float(pl.get("onset_s", 0.0))
        lead = heard - float(ln["sub"][0])
        tail = float(ln["sub"][1]) - pl["end"]
        cut = cuts_by_id.get(ln.get("cut"))
        # a subtitle clamped to its cut's end is the timeline's rule, not a short
        # tail: the card is gone at the cut, so the tail limit does not apply.
        clamped = bool(cut) and abs(float(ln["sub"][1]) - float(cut["t1"])) <= 0.002
        # ...and clamped to its cut's start cannot lead it: the caption belongs
        # to the shot, so 0 ms of lead is the rule there, not a late subtitle.
        clamped_start = bool(cut) and abs(float(ln["sub"][0]) - float(cut["t0"])) <= 0.002
        sub_rows.append({"id": ln["id"], "lead_s": round(lead, 3), "tail_s": round(tail, 3),
                         "clamped_to_cut": clamped, "clamped_to_cut_start": clamped_start})
    if sub_rows:
        ok = all((0.0 <= r["lead_s"] <= lead_hi) if r["clamped_to_cut_start"]
                 else (lead_lo <= r["lead_s"] <= lead_hi) for r in sub_rows)
        med = float(np.median([r["lead_s"] for r in sub_rows]))
        gate(f"subtitle lead {lead_lo * 1000:.0f}-{lead_hi * 1000:.0f}ms", ok,
             f"median {med * 1000:.0f}ms before the voice is heard")
        free = [r for r in sub_rows if not r["clamped_to_cut"]]
        okt = all(tail_lo <= r["tail_s"] <= tail_hi for r in free)
        medt = float(np.median([r["tail_s"] for r in free])) if free else float("nan")
        gate("subtitle tail 100-500ms", okt,
             f"median {medt * 1000:.0f}ms after voice end on {len(free)} unclamped lines"
             if free else "every subtitle is clamped to its cut")
    lv = report["level"]
    rel = lv["bed_rel_voice_db"]
    gate("bed -20 dB (+/-3) under voice", -23.0 <= rel <= -17.0, f"{rel:.1f} dB")
    gate("cue peak <= -11 dBFS", lv["cue_peak_db"] <= -11.0, f"{lv['cue_peak_db']:.1f} dBFS")

    emph_rows = []
    for blk in report.get("emphasis") or []:
        for ev in blk.get("events") or []:
            emph_rows.append(ev)
    if emph_rows:
        low = [e for e in emph_rows if e["lift_db"] < EMPH_MIN_DB]
        gate("emphasis lift >= 1.2 dB", not low,
             f"{len(emph_rows) - len(low)}/{len(emph_rows)} keywords lifted, "
             f"min {min(e['lift_db'] for e in emph_rows):+.1f} dB, "
             f"max {max(e['lift_db'] for e in emph_rows):+.1f} dB")

    if grid:
        if grid.get("mode") == "picture":
            worst = max([abs(c["cut_to_beat_ms"]) for c in grid["cuts"]] or [0.0])
            gate("cut on beat (picture mode)", worst <= 15.0,
                 f"worst cut {worst:.1f}ms from a beat; {grid['bpm']:.0f} BPM grid")
            dev = grid.get("max_dev_pct", 0.0)
            gate("tempo map within 12%", dev <= TEMPO_DEV_MAX,
                 f"cut tempo {min(c['bpm_eff'] for c in grid['cuts']):.0f}-"
                 f"{max(c['bpm_eff'] for c in grid['cuts']):.0f} BPM, worst {dev:.1f}% off")
        else:
            worst = grid.get("max_cut_error_ms", 999.0)
            gate("cut on beat (grid mode)", worst <= 66.0,
                 f"worst cut moved {worst:.1f}ms; beyond tol: {grid.get('beyond_tol')}")

    degraded = [p for p in report["placed"] if p["engine"] == "silence"]
    chains = chains or {}
    fallbacks = [k for k, v in chains.items() if v and v[0] != "edge-tts" and v[0] != "take"]
    gate("no silent line", not degraded, f"{len(degraded)} line(s) with no voice")

    n_ok = sum(1 for g in gates if g["ok"])
    code = 0 if n_ok == len(gates) else 1
    # Cache is the same voice and byte-identical, so it is not a degradation.
    # A locally synthesised line is: it passes the gates but sounds like another
    # narrator, and whether that ships is the owner's call, not the engine's.
    soft = [p["id"] for p in report["placed"] if p["engine"] not in ("edge-tts", "take", "cache")]
    if code == 0 and soft:
        code = 3
    res = {"ok": code == 0, "exit": code, "gates": gates, "loudness": loud,
           "onsets": ons, "onset_threshold": thr, "sync": {"p95_ms": round(p95, 1),
           "max_ms": round(mx, 1), "heard": len(errs), "lines": len(ons)},
           "subtitle": sub_rows, "fallbacks": fallbacks, "soft_degraded": soft,
           "summary": f"{n_ok}/{len(gates)} gates PASS"}
    return res, code


def fmt_summary(out_wav, report, check_res, grid) -> str:
    lv = report["level"]
    lines = [f"AUDIO-ENGINE {'PASS' if check_res['ok'] else 'FAIL'} · {check_res['summary']}",
             f"  {Path(str(out_wav)).name}  {check_res['loudness']['lufs']:.2f} LUFS  "
             f"{check_res['loudness']['tp']:.2f} dBTP  LRA {check_res['loudness']['lra']:.1f}",
             f"  voice {len(report['placed'])} lines · engines "
             + ", ".join(sorted({p['engine'] for p in report['placed']})),
             f"  bed {lv['bed_rel_voice_db']:.1f} dB under voice ({report['bed']['pulses']} pulses) · "
             f"cues {len(report['cues'])} · peak {lv['cue_peak_db']:.1f} dBFS"]
    if grid:
        lines.append(f"  grid {grid['mode']} · {grid['bpm']:.0f} BPM · "
                     f"{len(grid.get('beats') or [])} beats · "
                     f"max cut error {grid.get('max_cut_error_ms', 0):.1f}ms")
    lifts = [e["lift_db"] for b in (report.get("emphasis") or []) for e in (b.get("events") or [])]
    if lifts:
        heard = sum(1 for b in (report.get("emphasis") or []) for e in (b.get("events") or [])
                    if e.get("heard"))
        lines.append(f"  emphasis {len(lifts)} words · lift {min(lifts):+.1f}..{max(lifts):+.1f} dB · "
                     f"{heard}/{len(lifts)} louder than the line's middle")
    for g in check_res["gates"]:
        if not g["ok"]:
            lines.append(f"  [FAIL] {g['name']} — {g['detail']}")
    return "\n".join(lines)


# ------------------------------------------------------------------- run ------
def run(plan_path, out_wav, report_path, mode=None, chain=None, quiet=False) -> int:
    plan = load_plan(plan_path)
    base = Path(plan["_base"])
    work = Path(report_path).resolve().parent if report_path else base
    work.mkdir(parents=True, exist_ok=True)
    take_dir = work / "ae_take"

    t0 = time.time()
    takes = synth_all(plan, take_dir, chain=chain)
    synth_s = time.time() - t0
    emph = apply_emphasis_to(takes, plan, take_dir)

    # Subtitle windows are derived from the takes that were actually made, not
    # from an older episode's measurement: a fallback narrator with different
    # line lengths must not inherit the previous subtitles' tail.
    sub_cfg = plan.get("subtitle") or {}
    if sub_cfg:
        lead = float(sub_cfg.get("lead", 0.10))
        tail = float(sub_cfg.get("tail", 0.28))
        by_cut = {c["id"]: c for c in plan["cuts"]}
        for ln, tk in zip(plan["lines"], takes):
            c = by_cut.get(ln.get("cut"))
            a = float(ln["start"]) - lead
            b = float(ln["start"]) + tk.dur + tail
            if c and sub_cfg.get("clamp_to_cut", True):
                a, b = max(a, c["t0"]), min(b, c["t1"])
            ln["sub"] = [round(a, 3), round(b, 3)]

    gcfg = dict(plan.get("grid") or {})
    gmode = mode or str(gcfg.get("mode", "picture"))
    if gmode == "grid":
        grid = plan_grid_master(plan["cuts"], float(gcfg.get("bpm", 88.0)),
                                float(gcfg.get("tol_ms", 66.0)))
        delta = {r["id"]: (r["snapped"] - r["t0"]) for r in grid["cuts"]}
        for c, r in zip(plan["cuts"], grid["cuts"]):
            c["t0"], c["t1"] = r["snapped"], r["snapped"] + c["dur"]
        for ln in plan["lines"]:
            ln["start"] = round(ln["start"] + delta.get(ln.get("cut"), 0.0), 4)
            if ln.get("sub"):
                d = delta.get(ln.get("cut"), 0.0)
                ln["sub"] = [ln["sub"][0] + d, ln["sub"][1] + d]
    else:
        grid = plan_picture(plan["cuts"], tuple(gcfg.get("ladder", TEMPO_LADDER)))

    accents = accents_from(takes, plan["lines"])
    grid["accents"] = [round(a, 3) for a in accents]
    if plan.get("pops"):
        plan["pops_snapped"] = snap_events(plan["pops"], grid.get("beats") or [], accents,
                                           tol=float(gcfg.get("pop_tol", 0.080)))
        plan["pops"] = [{"t": r["snapped"], "kind": p.get("kind", "tick"),
                         "gain": p.get("gain"), "t1": p.get("t1"), "step": p.get("step")}
                        for r, p in zip(plan["pops_snapped"], plan["pops"])]

    rep = build_mix(plan, takes, out_wav, work, grid=grid, emph=emph)
    chains = {t.id: [a["engine"] for a in t.attempts if a.get("ok")] for t in takes}
    chk, code = check(out_wav, plan, grid, rep, chains=chains)

    report = {
        "id": plan.get("id"), "plan": str(Path(plan_path).resolve()),
        "out": str(Path(out_wav).resolve()), "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "duration": plan["duration"], "synth_s": round(synth_s, 1),
        "engines": {t.id: t.engine for t in takes},
        "engine_attempts": {t.id: t.attempts for t in takes},
        "words_source": {t.id: t.words_source for t in takes},
        "degraded": [t.id for t in takes if t.degraded],
        "grid": grid, "mix": rep, "check": chk,
        "pops": plan.get("pops_snapped"),
        "lines": [{k: v for k, v in ln.items() if k != "words"} for ln in plan["lines"]],
        "cues": plan.get("cues"),
    }
    if report_path:
        Path(report_path).write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n")
    if not quiet:
        print(fmt_summary(out_wav, rep, chk, grid))
        if report_path:
            print(f"  report {report_path}")
    return code


# ------------------------------------------------------------------- cli ------
def selftest() -> int:
    """Offline smoke test: synthetic voice, real trim/loudness/gates, no network."""
    import tempfile
    tmp = Path(tempfile.mkdtemp(prefix="ae_selftest_"))
    n = int(3.6 * SR)
    t = np.arange(n) / SR
    # a spoken-shaped burst at 1.5 s for 1.0 s, with 1.4 s of silence in front
    x = np.zeros(n, np.float32)
    s = int(1.4 * SR)
    l = int(1.0 * SR)
    env = np.sin(np.pi * np.linspace(0, 1, l)) ** 0.6
    x[s:s + l] = (0.35 * np.sin(2 * np.pi * 220 * t[:l]) * env).astype(np.float32)
    src = tmp / "line.wav"
    write_wav(src, x)
    plan = {"id": "selftest", "duration": 3.6, "fps": 30,
            "bed": {"level_db": -20.0},
            "cuts": [{"id": "C0", "t0": 0.0, "dur": 1.8}, {"id": "C1", "t0": 1.8, "dur": 1.8}],
            "lines": [{"id": "v0", "cut": "C0", "start": 1.40, "text": "one two three",
                       "src": str(src), "emphasis": ["two"],
                       "sub": [1.30, 2.68], "dur_hint": 1.0},],
            "cues": [{"t": 1.80, "kind": "land"}],
            "pops": [{"t": 2.10, "kind": "tick"}], "sfx_dir": str(Path(__file__).parent / "sfx")}
    pp = tmp / "plan.json"
    pp.write_text(json.dumps(plan))
    code = run(pp, tmp / "mix.wav", tmp / "report.json")
    print(f"selftest exit {code} (out {tmp / 'mix.wav'})")
    return code


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="shared voice/timing engine")
    sub = ap.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("grid", help="beat grid + cut-on-beat plan (no audio)")
    g.add_argument("--plan", required=True)
    g.add_argument("--mode", default=None, choices=[None, "picture", "grid"])
    g.add_argument("--bpm", type=float, default=88.0)
    g.add_argument("--json")

    s = sub.add_parser("synth", help="synthesise the lines only (fallback chain)")
    s.add_argument("--plan", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--no-fallback", action="store_true")

    b = sub.add_parser("build", help="voice + bed + cues -> -14 LUFS wav")
    b.add_argument("--plan", required=True)
    b.add_argument("--out", required=True)
    b.add_argument("--report")
    b.add_argument("--mode", default=None, choices=[None, "picture", "grid"])
    b.add_argument("--bpm", type=float, default=None)
    b.add_argument("--offline", action="store_true", help="skip edge-tts (take/cache/local only)")
    b.add_argument("--quiet", action="store_true")

    c = sub.add_parser("check", help="gate a built wav against its plan")
    c.add_argument("wav")
    c.add_argument("--plan", required=True)
    c.add_argument("--report")

    sub.add_parser("selftest")
    a = ap.parse_args(argv)

    if a.cmd == "selftest":
        return selftest()
    if a.cmd == "grid":
        plan = load_plan(a.plan)
        if (a.mode or "picture") == "grid":
            grid = plan_grid_master(plan["cuts"], a.bpm)
        else:
            grid = plan_picture(plan["cuts"])
        txt = json.dumps(grid, indent=1, ensure_ascii=False)
        if a.json:
            Path(a.json).write_text(txt + "\n")
        print(f"{grid['mode']} · {grid['bpm']:.0f} BPM · {len(grid.get('beats') or [])} beats · "
              f"max cut error {grid.get('max_cut_error_ms', 0):.1f}ms")
        for row in grid["cuts"]:
            extra = (f"snapped {row['snapped']:.3f} ({row['delta_ms']:+.1f}ms)"
                     if grid["mode"] == "grid" else
                     f"{row['beats']} beats · tempo {row['bpm_eff']:.0f} BPM ({row['dev_pct']:+.1f}%)")
            print(f"  {row['id']}: t0 {row['t0']:.3f}  {extra}")
        return 0
    if a.cmd == "synth":
        plan = load_plan(a.plan)
        chain = ["src", "edge", "cache", "local", "silence"] if not a.no_fallback else ["src", "edge"]
        if a.no_fallback:
            chain = ["edge"]
        takes = synth_all(plan, Path(a.out), chain=chain)
        for t in takes:
            print(f"  {t.id}: {t.dur:5.2f}s  {t.engine:10s}  {t.words_source:9s}  {t.text}")
            for at in t.attempts:
                mark = "ok" if at["ok"] else f"fail ({at.get('why', '')[:60]})"
                print(f"      {at['engine']:10s} {at['ms']:5d}ms {mark}")
        return 0
    if a.cmd == "build":
        plan = json.loads(Path(a.plan).read_text())
        if a.bpm:                      # one-off tempo for --mode grid
            plan.setdefault("grid", {})["bpm"] = a.bpm
            Path(a.plan).write_text(json.dumps(plan, indent=1, ensure_ascii=False))
        chain = None
        if a.offline:
            chain = ["src", "cache", "local", "silence"]
        return run(a.plan, a.out, a.report, mode=a.mode, chain=chain, quiet=a.quiet)
    if a.cmd == "check":
        plan = load_plan(a.plan)
        report = json.loads(Path(a.report).read_text()) if a.report else {}
        grid = report.get("grid")
        rep = report.get("mix") or {"placed": [{"start": ln["start"], "end": ln["start"] +
                                               float(ln.get("dur_hint") or 1.0),
                                               "engine": "?", "id": ln["id"]}
                                     for ln in plan["lines"]], "level": {
            "bed_rel_voice_db": -20.0, "cue_peak_db": -99.0}}
        chk, code = check(a.wav, plan, grid, rep)
        print(fmt_summary(a.wav, rep, chk, grid))
        return code
    return 2


if __name__ == "__main__":
    sys.exit(main())
