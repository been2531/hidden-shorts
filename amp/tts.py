"""Local TTS: Supertonic (ONNX, CPU). Runs inside its own venv via subprocess."""
import json, subprocess
from .config import SUPERTONIC_PY, NICE

_WORKER = r'''
import sys, json, supertonic
job = json.load(open(sys.argv[1]))
tts = supertonic.TTS(model="supertonic-3", intra_op_num_threads=2)
st = tts.get_voice_style(job["voice"])
for it in job["items"]:
    w, _ = tts.synthesize(it["text"], voice_style=st, total_steps=8, speed=job["speed"], lang=job["lang"], silence_duration=0.0)
    tts.save_audio(w, it["out"])
'''

def synthesize(items, voice, lang, speed, workdir):
    """items: [{"text":..., "out": wav_path}] -> writes wavs."""
    job = workdir / "tts_job.json"; worker = workdir / "tts_worker.py"
    job.write_text(json.dumps({"items": items, "voice": voice, "lang": lang, "speed": speed}))
    worker.write_text(_WORKER)
    subprocess.run(NICE + [SUPERTONIC_PY, str(worker), str(job)], check=True)
