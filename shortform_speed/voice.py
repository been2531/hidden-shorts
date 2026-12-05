"""The clock: Supertonic narration first, then every cue is placed on the real speech.

`amp.tts` (the repo's Supertonic path) is reused for the synthesis itself. Three takes per
line are drawn with different sampling step counts, and the take whose spoken length is the
median wins, so one rushed or one dragging take cannot set the tempo of the film.

Supertonic returns a waveform and a duration, no word boundaries, so the words are recovered
from the audio with `faster-whisper` (base.en, cached locally) and aligned back onto the
script tokens with a fuzzy sequence match. Cue times are therefore measured on the take that
is actually in the film — not estimated from character counts.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

from . import config

TAKES = ((10, 1.10), (12, 1.10), (14, 1.10))   # (total_steps, speed) -> three different draws
DEFAULT_GAP = 0.20                             # silence between two spoken lines
LEAD = 0.30                                    # before the first word of the film
TAIL = 0.55                                    # after the last word


# ------------------------------------------------------------------ helpers
def _ff(args):
    subprocess.run([config.ffmpeg(), "-v", "error", "-y", *args], check=True)


def _probe(path) -> float:
    import soundfile as sf
    return float(sf.info(str(path)).duration)


def _synth_take(text: str, steps: int, speed: float, dest: Path, voice: str, lang: str):
    """One take through the supertonic venv (own process, 48 kHz mono out)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    raw = dest.with_suffix(".raw.wav")
    code = (
        "import supertonic, sys\n"
        'tts = supertonic.TTS(model="supertonic-3", intra_op_num_threads=3)\n'
        "st = tts.get_voice_style(sys.argv[1])\n"
        "w, d = tts.synthesize(sys.argv[2], voice_style=st, total_steps=int(sys.argv[4]), "
        "speed=float(sys.argv[5]), lang=sys.argv[6], silence_duration=0.0)\n"
        "tts.save_audio(w, sys.argv[3])\n"
    )
    subprocess.run(config.NICE + [config.SUPERTONIC_PY, "-c", code, voice, text, str(raw),
                                  str(steps), str(speed), lang],
                   check=True, capture_output=True, text=True)
    _ff(["-i", str(raw), "-ar", str(config.SR), "-ac", "1",
         "-af", "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
                "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
                "afade=t=in:d=0.004,areverse,afade=t=in:d=0.012,areverse",
         str(dest)])
    raw.unlink(missing_ok=True)
    return dest


# ------------------------------------------------------------------ words from the audio
_TOK = re.compile(r"[A-Za-z0-9']+")


def _norm_tokens(text: str):
    return [t for t in _TOK.findall(text.lower())]


def _spoken_words(wav: Path):
    """Word spans measured on the rendered take (faster-whisper, word timestamps)."""
    import soundfile as sf
    from faster_whisper import WhisperModel
    w, sr = sf.read(str(wav))
    if w.ndim > 1:
        w = w.mean(1)
    w = np.asarray(w, dtype=np.float32)
    n = max(1, int(len(w) * 16000 / sr))
    w16 = np.interp(np.linspace(0, len(w), n, endpoint=False), np.arange(len(w)), w).astype(np.float32)
    if "_WM" not in globals():
        globals()["_WM"] = WhisperModel("base.en", device="cpu", compute_type="int8")
    segs, _info = globals()["_WM"].transcribe(w16, word_timestamps=True, beam_size=1, language="en",
                                 condition_on_previous_text=False)
    out = []
    for s in segs:
        for wd in (s.words or []):
            for tok in _norm_tokens(wd.word):
                out.append((tok, float(wd.start), float(wd.end)))
    return out


def _align(tokens, spoken, dur):
    """Map script tokens onto measured word spans by fuzzy sequence alignment.

    Falls back to a length-weighted split for tokens the recogniser did not hear (numbers are
    often normalised, e.g. "one point two" -> "1 . 2"), so every token always gets a time.
    """
    import difflib
    a = list(tokens)
    b = [s[0] for s in spoken]
    spans = [None] * len(a)
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    for i, j, n in sm.get_matching_blocks():
        for k in range(n):
            spans[i + k] = (spoken[j + k][1], spoken[j + k][2])
    # fill each run of missing tokens between two anchors
    i = 0
    while i < len(a):
        if spans[i] is not None:
            i += 1
            continue
        j = i
        while j < len(a) and spans[j] is None:
            j += 1
        t0 = spans[i - 1][1] if i > 0 else 0.0
        t1 = spans[j][0] if j < len(a) else dur
        if t1 <= t0:
            t1 = t0 + 1e-3
        weights = [max(1, len(a[k])) for k in range(i, j)]
        tot = sum(weights)
        t = t0
        for k in range(i, j):
            d = (t1 - t0) * weights[k - i] / tot
            spans[k] = (t, t + d)
            t += d
        i = j
    return spans


# ------------------------------------------------------------------ the clock
def _pick_take(text, out_dir, voice, lang, speed_scale=1.0):
    takes = []
    for k, (steps, speed) in enumerate(TAKES):
        p = out_dir / f"take_{k}.wav"
        key = out_dir / f"take_{k}.key"
        sig = f"{voice}|{lang}|{steps}|{speed * speed_scale:.3f}|{text}"
        if p.is_file() and p.stat().st_size > 2000 and key.is_file() and key.read_text() == sig:
            takes.append((_probe(p), p))
            continue
        _synth_take(text, steps, speed * speed_scale, p, voice, lang)
        key.write_text(sig)
        takes.append((_probe(p), p))
    takes.sort(key=lambda x: x[0])
    return takes[1]          # median spoken length


def build_clock(ep, work: Path):
    """Synthesize every line, keep the median take, and lay the film out on the voice."""
    work.mkdir(parents=True, exist_ok=True)
    voice, lang = ep.get("voice", "M1"), ep.get("lang", "en")
    speed = float(ep.get("speed", 1.10))
    lines = list(ep["lines"])
    recs, durs, tokens = [], [], []
    for i, line in enumerate(lines):
        d, path = _pick_take(line["say"], work / f"line_{i:02d}", voice, lang, speed / 1.10)
        toks = _norm_tokens(line["say"])
        spoken = _spoken_words(path)
        spans = _align(toks, spoken, d)
        recs.append({"i": i, "say": line["say"], "wav": str(path), "dur": round(d, 3),
                     "tokens": toks, "spans": [[round(a, 4), round(b, 4)] for a, b in spans]})
        durs.append(d)
        tokens.append((toks, spans))
        print(f"  line {i}: {d:5.2f}s  {line['say']}", flush=True)

    starts, t = [], float(ep.get("lead", LEAD))
    for i, d in enumerate(durs):
        starts.append(t)
        gap = float(lines[i].get("gap", ep.get("gap", DEFAULT_GAP)))
        t += d + gap
    total = t - float(lines[-1].get("gap", ep.get("gap", DEFAULT_GAP))) + float(ep.get("tail", TAIL))

    # voice.wav = the lines on the timeline
    n = int(round(total * config.SR))
    buf = np.zeros(n, np.float64)
    import soundfile as sf
    for i, (a, d, rec) in enumerate(zip(starts, durs, recs)):
        w, sr = sf.read(rec["wav"])
        if sr != config.SR:
            raise RuntimeError(f"expected {config.SR} Hz, got {sr}")
        if w.ndim > 1:
            w = w.mean(1)
        s = int(round(a * config.SR))
        buf[s:s + len(w)] += w[: max(0, n - s)]
    sf.write(str(work / "voice.wav"), buf, config.SR)

    # word clock in film time
    words = []
    for rec, a in zip(recs, starts):
        for (tok, (s0, s1)) in zip(rec["tokens"], rec["spans"]):
            words.append({"line": rec["i"], "w": tok, "a": round(a + s0, 4), "b": round(a + s1, 4)})
    clock = {"total": round(total, 3), "lines": [dict(r, start=round(a, 4)) for r, a in zip(recs, starts)],
             "words": words, "voice_wav": str(work / "voice.wav"),
             "engine": "supertonic-3", "voice_name": voice, "speed": speed,
             "takes": [list(t) for t in TAKES]}
    (work / "clock.json").write_text(json.dumps(clock, indent=1))
    return clock


def cue(clock, line_i, phrase, which="a"):
    """Time of a phrase inside a line (first word of the phrase by default)."""
    toks = _norm_tokens(phrase)
    ws = [w for w in clock["words"] if w["line"] == line_i]
    seq = [w["w"] for w in ws]
    for i in range(len(seq) - len(toks) + 1):
        if seq[i:i + len(toks)] == toks:
            got = ws[i:i + len(toks)]
            return got[0]["a"] if which == "a" else got[-1]["b"]
    raise KeyError(f"phrase {phrase!r} not in line {line_i}")


if __name__ == "__main__":
    ep = json.loads(Path(sys.argv[1]).read_text())
    c = build_clock(ep, Path(sys.argv[2]))
    print("total", c["total"])
