"""Measure narration length before any render: python3 tools/tts_measure.py <storyboard.json|narration.json>
Same TTS (cache/tts), same mechanism speed/pause and pads as amp.run.produce -> prints per-scene windows + total (s).
Writes <work>/windows.json. Cheap (TTS only, 2 threads, nice 19)."""
import json, sys, pathlib
R = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
from amp import tts, audio
from amp.run import MECH_SPEED, MECH_PAUSE
sb = json.loads(pathlib.Path(sys.argv[1]).read_text())
work = R / "cache" / f"tts_measure_{sb['id']}"; work.mkdir(parents=True, exist_ok=True)
mech = {"speed_factor": MECH_SPEED, "pause_s": MECH_PAUSE, **sb.get("mechanism", {})}
ism = [s.get("beat") == "mechanism" for s in sb["scenes"]]
items = [{"text": s["narration"], "out": str(work / f"vo_{i:02d}.wav"),
          **({"speed": round(s.get("speed", sb["speed"] * mech["speed_factor"]), 3)} if ism[i] or "speed" in s else {})} for i, s in enumerate(sb["scenes"])]
tts.synthesize(items, sb["voice"], sb["lang"], sb["speed"], work)
pads = sb.get("pads", {})
extra = [s.get("pause_after", mech["pause_s"] if ism[i] else 0.0) for i, s in enumerate(sb["scenes"])]
win, total = audio.build_track([x["out"] for x in items], work / "vo.wav", extra=extra, **{k: pads[k] for k in ("lead", "gap", "tail") if k in pads})
for i, (s, w) in enumerate(zip(sb["scenes"], win)): print(f"{i:2d} {w[0]:6.2f}-{w[1]:6.2f} ({w[1]-w[0]:4.2f}s) {s['narration']}")
print(f"TOTAL {total:.2f}s  words {sum(len(s['narration'].split()) for s in sb['scenes'])}")
(work / "windows.json").write_text(json.dumps(dict(windows=win, total=total)))
