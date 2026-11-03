"""Local TTS: Supertonic (ONNX, CPU). Runs inside its own venv via subprocess."""
import json, subprocess
from .config import SUPERTONIC_PY, NICE

_WORKER = r'''
import sys, json, supertonic
job = json.load(open(sys.argv[1]))
tts = supertonic.TTS(model="supertonic-3", intra_op_num_threads=2)
st = tts.get_voice_style(job["voice"])
for it in job["items"]:
    w, _ = tts.synthesize(it["text"], voice_style=st, total_steps=8, speed=it.get("speed", job["speed"]), lang=job["lang"], silence_duration=0.0)
    tts.save_audio(w, it["out"])
'''

def _key(text, voice, lang, speed):
    import hashlib
    return hashlib.sha1(json.dumps([text, voice, lang, speed, "supertonic-3", 8]).encode()).hexdigest()[:16]

def synthesize(items, voice, lang, speed, workdir):
    """items: [{"text":..., "out": wav_path}] -> writes wavs.
    Cache cache/tts/<key>.wav (text+voice+lang+speed): re-runs / look variants (e.g. look "pen") reuse the exact same audio."""
    import shutil
    from .config import ROOT
    cdir = ROOT / "cache" / "tts"; cdir.mkdir(parents=True, exist_ok=True)
    miss = []
    for it in items:
        c = cdir / f"{_key(it['text'], voice, lang, it.get('speed', speed))}.wav"   # per-item speed (mechanism beats)
        if c.exists(): shutil.copyfile(c, it["out"])
        else: miss.append({**it, "_cache": str(c)})
    if not miss: return
    items = [{k: m[k] for k in ("text", "out", "speed") if k in m} for m in miss]
    job = workdir / "tts_job.json"; worker = workdir / "tts_worker.py"
    job.write_text(json.dumps({"items": items, "voice": voice, "lang": lang, "speed": speed}))
    worker.write_text(_WORKER)
    subprocess.run(NICE + [SUPERTONIC_PY, str(worker), str(job)], check=True)
    for m in miss: shutil.copyfile(m["out"], m["_cache"])
