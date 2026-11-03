"""Word timestamps via local faster-whisper (CPU int8). PCM is fed via ffmpeg
(file-path input breaks with av 19 in that venv - see ENVIRONMENT_AUDIT)."""
import json, subprocess
from .config import WHISPER_PY, WHISPER_MODEL, NICE

_WORKER = r'''
import sys, json, subprocess, numpy as np
from faster_whisper import WhisperModel
m = WhisperModel(sys.argv[3], device="cpu", compute_type="int8", cpu_threads=2)
pcm = subprocess.run(["ffmpeg","-v","error","-i",sys.argv[1],"-f","s16le","-ac","1","-ar","16000","-"],capture_output=True,check=True).stdout
a = np.frombuffer(pcm, np.int16).astype(np.float32)/32768
segs, _ = m.transcribe(a, word_timestamps=True, language=sys.argv[4], beam_size=1, condition_on_previous_text=False)
out = [{"w": w.word.strip(), "s": round(w.start,3), "e": round(w.end,3)} for s in segs for w in s.words]
json.dump(out, open(sys.argv[2], "w"))
'''

def _asr(wav, out_json, workdir, lang):
    worker = workdir / "asr_worker.py"; worker.write_text(_WORKER)
    model = WHISPER_MODEL if lang == "en" else "small"
    subprocess.run(NICE + [WHISPER_PY, str(worker), str(wav), str(out_json), model, lang], check=True)
    return merge_fragments(json.loads(out_json.read_text()))

def spread_words(scenes):
    """Fallback timing: scenes=[(text, speech_start, speech_end)]. Each word gets a slice of its
    scene's speech span proportional to its character length (+1 for the gap)."""
    out = []
    for text, a, b in scenes:
        toks = text.split()
        if not toks or b <= a: continue
        weights = [len(t) + 1 for t in toks]; tot = sum(weights); t = a
        for tok, wt in zip(toks, weights):
            d = (b - a) * wt / tot; out.append({"w": tok, "s": round(t, 3), "e": round(t + d, 3)}); t += d
    return out

def coverage_patch(ws, scenes, min_ratio=0.5):
    """Per-scene check: a scene whose speech span holds < min_ratio of its script tokens in ASR words
    (whisper sometimes drops whole stretches) gets spread_words timing for that scene instead. Returns (words, n_patched)."""
    out, patched = list(ws), 0
    for text, a, b in scenes:
        n = len(text.split()); got = [w for w in out if a - 0.2 <= w["s"] <= b + 0.2]
        if n and len(got) < min_ratio * n:
            out = [w for w in out if not (a - 0.2 <= w["s"] <= b + 0.2)] + spread_words([(text, a, b)]); patched += 1
    return sorted(out, key=lambda w: w["s"]), patched

def words(wav, out_json, workdir, lang="en", fallback_scenes=None, retries=1):
    """ASR word timings. Empty or badly incomplete result -> retry `retries` times -> per-scene spread_words patch
    (or full fallback). Returns (words, source): "asr", "asr_retry", "asr+spread(N scenes)", "fallback_spread"."""
    best = []
    for attempt in range(retries + 1):
        ws = _asr(wav, out_json, workdir, lang)
        if ws and fallback_scenes:
            fixed, n = coverage_patch(ws, fallback_scenes)
            if n == 0: out_json.write_text(json.dumps(ws)); return ws, ("asr" if attempt == 0 else "asr_retry")
            best = min([best, (n, fixed)], key=lambda x: x[0] if x else 1e9) if best else (n, fixed); continue
        if ws:
            out_json.write_text(json.dumps(ws)); return ws, ("asr" if attempt == 0 else "asr_retry")
    if best:
        out_json.write_text(json.dumps(best[1])); return best[1], f"asr+spread({best[0]} scenes)"
    if not fallback_scenes:
        return [], "empty"
    ws = spread_words(fallback_scenes); out_json.write_text(json.dumps(ws)); return ws, "fallback_spread"

def merge_fragments(ws):
    """Whisper splits 'check-in' into 'check' + '-in'; glue tokens starting with - ' % or '.x' (e.g. '0' '.37' '%' -> '0.37%', 'U' '.S.' -> 'U.S.') to the previous word."""
    out = []
    for w in ws:
        tok = w["w"]
        glue = tok[:1] in "-'’%" or (tok[:1] == "." and len(tok) > 1 and tok[1].isalnum())
        if out and tok and glue:
            out[-1] = {"w": out[-1]["w"] + w["w"], "s": out[-1]["s"], "e": w["e"]}
        else: out.append(dict(w))
    return out
