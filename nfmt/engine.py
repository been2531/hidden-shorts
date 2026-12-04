"""edge-tts narration engine — the one voice path for all six formats.

Every format narrates through this module: one mp3 per line, cached by (text, voice, rate),
decoded to 48 kHz mono, plus the service's own `WordBoundary` events. That matters because the
caption clock is then a *measurement* of the audio that ships, not an ASR guess snapped to the
script (the earlier Supertonic path needed whisper on every build and still drifted ~80 ms).

What this module owns:
  * `synthesize`  — mp3 per line (cached) + boundary list, decoded to wav.
  * `build_track` — the same concat-with-pads timeline `amp.audio.build_track` produces
                    (identical lead/gap/tail/extra arithmetic), plus where each line's audio
                    really starts and how much lead-in was trimmed, so boundary times can be
                    mapped onto the final track clock (including the mp3 decoder's priming
                    delay, which is measured per build, not assumed).
  * `map_to_script` — checks that each line's boundary tokens match its script tokens one to
                    one and returns the words to caption from; a count mismatch is reported in
                    the build log instead of silently shifting captions.
"""
import asyncio
import hashlib
import json
import subprocess
import time
import wave

import numpy as np

from . import config

SR = config.SR
FFMPEG = config.ffmpeg()
CACHE = config.CACHE / "tts_edge"

DEFAULT_VOICE = "en-US-AndrewMultilingualNeural"
DEFAULT_RATE = "+8%"
# Voices that were A/B'd on the channel's first six episodes:
#   en-US-AndrewMultilingualNeural  +8%  styles 1-5 (crisp, information-first)
#   en-US-BrianMultilingualNeural   +0%  style 6 (softer narration read)
VOICES = ("en-US-AndrewMultilingualNeural", "en-US-BrianMultilingualNeural")


# ------------------------------------------------------------------ synthesis
def _key(text, voice, rate):
    return hashlib.sha1(f"{text}|{voice}|{rate}|edge".encode()).hexdigest()[:20]


async def _stream(text, voice, rate):
    import edge_tts
    c = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    audio, bd = [], []
    async for ch in c.stream():
        if ch["type"] == "audio":
            audio.append(ch["data"])
        elif ch["type"] == "WordBoundary":
            bd.append({"w": ch["text"], "s": round(ch["offset"] / 1e7, 4),
                       "e": round((ch["offset"] + ch["duration"]) / 1e7, 4)})
    return b"".join(audio), bd


def _stream_retry(text, voice, rate, tries=6):
    """The service sometimes answers a request with no audio at all, and during a busy window it
    does so for most requests; measured 2026-12-04 at ~50 % empty replies, with the successful ones
    taking up to 19 s. Retry with a widening backoff instead of hammering it (6 tries, ~18 s of
    sleep at worst), so one busy window costs a slow build, not a failed one."""
    last = None
    for k in range(tries):
        try:
            data, bd = asyncio.run(_stream(text, voice, rate))
            if data:
                return data, bd
        except Exception as e:                      # noqa: BLE001 — any transport error is worth a retry
            last = e
        time.sleep(min(6.0, 1.2 * 1.7 ** k))
    raise RuntimeError(f"edge-tts gave no audio for {text!r}" + (f": {last}" if last else ""))


def _to_wav(mp3, wav):
    subprocess.run([FFMPEG, "-y", "-v", "error", "-i", str(mp3), "-ac", "1", "-ar", str(SR),
                    "-c:a", "pcm_s16le", str(wav)], check=True)


def synthesize(items, voice=DEFAULT_VOICE, rate=DEFAULT_RATE, workdir=None, throttle=0.6):
    """items: [{"text":..., "out": wav_path}]. Fills `it["wav"]` (48 kHz mono) and `it["bd"]`.

    A new line waits `throttle` seconds before its first request: twelve lines fired back to back
    is what pushes the service into the empty-reply window (`_stream_retry`)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    for i, it in enumerate(items):
        k = _key(it["text"], voice, rate)
        mp3, js = CACHE / f"{k}.mp3", CACHE / f"{k}.json"
        if not (mp3.exists() and js.exists()):
            if i and throttle:
                time.sleep(throttle)
            data, bd = _stream_retry(it["text"], voice, rate)
            mp3.write_bytes(data)
            js.write_text(json.dumps({"voice": voice, "rate": rate, "text": it["text"],
                                      "bd": bd}, indent=0))
        else:
            bd = json.loads(js.read_text())["bd"]
        out = it["out"] if str(it["out"]).endswith(".wav") else str(it["out"]) + ".wav"
        _to_wav(mp3, out)
        it["wav"], it["bd"] = str(out), bd
    return items


# ------------------------------------------------------------------ timeline
def _read_pcm(path):
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-f", "s16le",
                          "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16)


def _trim(x, thr=300):
    """amp.audio.trim_silence's rule, but it also returns the head it removed (in samples)."""
    idx = np.where(np.abs(x.astype(np.int32)) > thr)[0]
    if len(idx) == 0:
        return x, 0
    a = max(0, idx[0] - int(0.03 * SR))
    b = min(len(x), idx[-1] + int(0.08 * SR))
    return x[a:b], a


def build_track(wavs, bds, out_wav, lead=0.25, gap=0.45, tail=0.6, extra=None):
    """Concat the lines with pads (the arithmetic of amp.audio.build_track) and put the boundary
    times on the final clock. Returns (windows, total_s, words, info)."""
    parts, t = [np.zeros(int(lead * SR), np.int16)], lead
    windows, words, info = [], [], []
    n = len(wavs)
    trimmed = []
    for w in wavs:
        trimmed.append(_trim(_read_pcm(w)))
    # An mp3 decoded by ffmpeg keeps the encoder's priming samples, so the decoded audio of
    # every line starts a few tens of ms later than the service clock says. Measure it once per
    # build (first voiced sample vs first boundary, median over lines) and shift the whole clock.
    delays = [max(0.0, (cut / SR + 0.03) - bd[0]["s"]) for (x, cut), bd in zip(trimmed, bds) if bd]
    delays = [min(d, 0.12) for d in delays]
    delay = float(np.median(delays)) if delays else 0.0
    for i, (w, bd) in enumerate(zip(wavs, bds)):
        x, cut = trimmed[i]
        audio_t0 = t                                   # where this line's audio starts
        start = 0.0 if i == 0 else t - gap / 2
        parts.append(x)
        t += len(x) / SR
        ex = float((extra or [0] * n)[i] or 0)
        pad = (tail if i == n - 1 else gap) + ex
        parts.append(np.zeros(int(pad * SR), np.int16))
        end = t + (pad if i == n - 1 else ex + (pad - ex) / 2)
        t += pad
        windows.append([round(start, 3), round(end, 3)])
        off = audio_t0 + delay - cut / SR               # mp3 clock -> decoded -> track clock
        for b in bd:
            words.append({"w": b["w"], "s": round(float(b["s"] + off), 3),
                          "e": round(float(b["e"] + off), 3), "i": i})
        info.append({"i": i, "track_start": round(audio_t0, 3), "trim_s": round(cut / SR, 4),
                     "scene_start": round(start, 3), "n_bd": len(bd),
                     "dur": round(len(x) / SR, 3), "decoder_delay_s": round(delay, 4)})
    y = np.concatenate(parts)
    with wave.open(str(out_wav), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes(y.tobytes())
    return windows, len(y) / SR, words, info


def map_to_script(words, scenes):
    """Line by line, do the boundary tokens match the script tokens one to one?

    Boundaries arrive per line (`i`), so no time-window guessing is involved: a count match means
    the caption clock is measured, and the line keeps the script's own token — punctuation
    included, because the chunker breaks clauses on it. On a mismatch the service's tokens are
    used as they are and the line is reported in the build log.
    """
    lines = {}
    for w in words:
        lines.setdefault(w.get("i", 0), []).append(w)
    report, out = [], []
    for i, sc in enumerate(scenes):
        toks = sc["text"].split()
        got = lines.get(i, [])
        ok = len(toks) == len(got)
        report.append({"i": i, "script": len(toks), "bd": len(got), "match": ok})
        src = toks if ok else [w["w"] for w in got]
        out += [{"w": t, "s": w["s"], "e": w["e"]} for t, w in zip(src, got)]
    out.sort(key=lambda w: w["s"])
    return out, report


def narrate(scenes, work, voice=DEFAULT_VOICE, rate=DEFAULT_RATE, pads=None):
    """Whole narration for a format: synthesise every line, build the padded track, put the
    measured word boundaries on the track clock. Returns (windows, total, words, info, bd_report)."""
    work.mkdir(parents=True, exist_ok=True)
    items = [{"text": s["text"], "out": str(work / f"vo_{i:02d}.wav")} for i, s in enumerate(scenes)]
    synthesize(items, voice, rate, work)
    extra = [float(s.get("hold", 0.0)) for s in scenes]
    windows, total, words_all, info = build_track(
        [x["wav"] for x in items], [x["bd"] for x in items], work / "vo.wav",
        extra=extra, **(pads or {}))
    words, bd_report = map_to_script(words_all, scenes)
    return windows, total, words, info, bd_report
