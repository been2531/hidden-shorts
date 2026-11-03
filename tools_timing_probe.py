"""Probe: TTS + align only -> scene windows and beat lengths (no render). python3 tools_timing_probe.py storyboards/x.json"""
import sys, json
from pathlib import Path
from amp import storyboard, tts, audio, align, visuals
sb = storyboard.load(sys.argv[1]); work = Path("out") / sb["id"] / "probe"; work.mkdir(parents=True, exist_ok=True)
items = [{"text": s["narration"], "out": str(work / f"vo_{i:02d}.wav")} for i, s in enumerate(sb["scenes"])]
tts.synthesize(items, sb["voice"], sb["lang"], sb["speed"], work)
pads = sb.get("pads", {}); windows, total = audio.build_track([x["out"] for x in items], work / "vo.wav", **pads)
words, src = align.words(work / "vo.wav", work / "words.json", work, sb["lang"], fallback_scenes=[(s["narration"], *audio.build_track.spans[i]) for i, s in enumerate(sb["scenes"])])
r = visuals.Renderer(sb, windows, words)
print("total", round(total, 2), "src", src, "first word", words[0])
for a, b, l in r.shot_spans(): print(f"{l:10s} {a:6.2f}-{b:6.2f}  {b-a:4.2f}s")
