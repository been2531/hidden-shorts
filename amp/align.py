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
segs, _ = m.transcribe(a, word_timestamps=True, language=sys.argv[4], beam_size=1)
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

def words(wav, out_json, workdir, lang="en", fallback_scenes=None, retries=1):
    """ASR word timings. Empty result -> retry `retries` times -> fall back to spread_words(fallback_scenes).
    Returns (words, source) where source in {"asr", "asr_retry", "fallback_spread"}."""
    for attempt in range(retries + 1):
        ws = _asr(wav, out_json, workdir, lang)
        if ws:
            out_json.write_text(json.dumps(ws)); return ws, ("asr" if attempt == 0 else "asr_retry")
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
