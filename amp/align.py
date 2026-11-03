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

def words(wav, out_json, workdir, lang="en"):
    worker = workdir / "asr_worker.py"; worker.write_text(_WORKER)
    model = WHISPER_MODEL if lang == "en" else "small"
    subprocess.run(NICE + [WHISPER_PY, str(worker), str(wav), str(out_json), model, lang], check=True)
    ws = merge_fragments(json.loads(out_json.read_text()))
    out_json.write_text(json.dumps(ws)); return ws

def merge_fragments(ws):
    """Whisper splits 'check-in' into 'check' + '-in'; glue tokens starting with - or ' to the previous word."""
    out = []
    for w in ws:
        if out and w["w"][:1] in "-'’" :
            out[-1] = {"w": out[-1]["w"] + w["w"], "s": out[-1]["s"], "e": w["e"]}
        else: out.append(dict(w))
    return out
