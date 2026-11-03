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

def _norm(t):
    import re
    return re.sub(r"[^a-z0-9]", "", t.lower())

def snap_to_script(ws, scenes):
    """Captions must show the SCRIPT, not ASR guesses ('roles' for 'rolls', dropped words). Per scene: diff-align ASR tokens to
    script tokens (difflib on normalised text); matched script words take the ASR times, unmatched ones are spread over the gap
    between their matched neighbours. ASR words outside every scene span are dropped. Returns (words, n_fixed_tokens)."""
    import difflib
    out, fixed = [], 0
    for text, a, b in scenes:
        toks = text.split(); got = [w for w in ws if a - 0.25 <= w["s"] <= b + 0.25]
        if not toks: continue
        if not got: out += spread_words([(text, a, b)]); fixed += len(toks); continue
        sm = difflib.SequenceMatcher(None, [_norm(t) for t in toks], [_norm(w["w"]) for w in got], autojunk=False)
        tim = [None] * len(toks)
        for i, j, n in sm.get_matching_blocks():
            for k in range(n): tim[i + k] = (got[j + k]["s"], got[j + k]["e"])
        fixed += sum(t is None for t in tim)
        i = 0
        while i < len(toks):
            if tim[i] is not None: i += 1; continue
            j = i
            while j < len(toks) and tim[j] is None: j += 1
            t0 = tim[i - 1][1] if i > 0 else max(a, got[0]["s"] if j == len(toks) and i == 0 else a)
            t1 = tim[j][0] if j < len(toks) else max(t0 + 0.05, min(b, got[-1]["e"]))
            if t1 <= t0: t1 = t0 + 0.05 * (j - i)
            seg = spread_words([(" ".join(toks[i:j]), t0, t1)])
            for k, w in enumerate(seg): tim[i + k] = (w["s"], w["e"])
            i = j
        out += [{"w": t, "s": round(x[0], 3), "e": round(max(x[1], x[0] + 0.02), 3)} for t, x in zip(toks, tim)]
    return sorted(out, key=lambda w: w["s"]), fixed

def words(wav, out_json, workdir, lang="en", fallback_scenes=None, retries=1, snap=True):
    ws, src = _words(wav, out_json, workdir, lang, fallback_scenes, retries)
    if snap and ws and fallback_scenes:
        ws, n = snap_to_script(ws, fallback_scenes); out_json.write_text(json.dumps(ws)); src += f"+script({n} fixed)"
    return ws, src

def _words(wav, out_json, workdir, lang="en", fallback_scenes=None, retries=1):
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
