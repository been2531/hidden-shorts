"""Beat-length QA without a render: python3 tools/beat_check.py storyboards/<id>.json [...]
Same TTS (cache), track, faster-whisper word timings and visuals.Renderer cue logic as amp.run.produce, then the qa.py
'beats_lo-hi' rule (qa_shorts.beat_range, default 1.5-4.0 s, +-0.05 tolerance) on Renderer.shot_spans(). No frames are rendered.
Exit 1 if any storyboard fails. Work files: cache/beat_check_<id>/. tools/fix_beats.py repairs failures."""
import json, sys, pathlib
R = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
from amp import tts, audio, align, visuals
from amp.run import MECH_SPEED, MECH_PAUSE

def measure(sb):
    """-> (windows, total, words, word_source, spans) exactly as the render pipeline would compute them."""
    work = R / "cache" / f"beat_check_{sb['id']}"; work.mkdir(parents=True, exist_ok=True)
    mech = {"speed_factor": MECH_SPEED, "pause_s": MECH_PAUSE, **sb.get("mechanism", {})}
    ism = [s.get("beat") == "mechanism" for s in sb["scenes"]]
    items = [{"text": s["narration"], "out": str(work / f"vo_{i:02d}.wav"),
              **({"speed": round(s.get("speed", sb["speed"] * mech["speed_factor"]), 3)} if ism[i] or "speed" in s else {})} for i, s in enumerate(sb["scenes"])]
    tts.synthesize(items, sb["voice"], sb["lang"], sb["speed"], work)
    pads = sb.get("pads", {})
    extra = [s.get("pause_after", mech["pause_s"] if ism[i] else 0.0) for i, s in enumerate(sb["scenes"])]
    win, total = audio.build_track([x["out"] for x in items], work / "vo.wav", extra=extra, **{k: pads[k] for k in ("lead", "gap", "tail") if k in pads})
    sp = audio.build_track.spans
    words, src = align.words(work / "vo.wav", work / "words.json", work, sb["lang"], fallback_scenes=[(s["narration"], *sp[i]) for i, s in enumerate(sb["scenes"])])
    return win, total, words, src, visuals.Renderer(sb, win, words).shot_spans()

def beat_range(sb): return tuple((sb.get("qa_shorts") or {}).get("beat_range", (1.5, 4.0)))
def ok(d, lo, hi): return lo - 0.05 <= d <= hi + 0.05

def report(sb, verbose=True):
    win, total, words, src, spans = measure(sb); lo, hi = beat_range(sb)
    fails = [(a, b, lab) for a, b, lab in spans if not ok(b - a, lo, hi)]
    print(f"{sb['id']}: total {total:.2f}s, {len(spans)} beats ({src}) -> {'PASS' if not fails else 'FAIL'}")
    if verbose:
        for a, b, lab in spans: print(f"   {a:6.2f}-{b:6.2f} {b - a:5.2f}s {lab}{'' if ok(b - a, lo, hi) else '  <-- OUT'}")
    return not fails

if __name__ == "__main__":
    res = [report(json.loads(pathlib.Path(a).read_text())) for a in sys.argv[1:]]
    sys.exit(0 if all(res) else 1)
