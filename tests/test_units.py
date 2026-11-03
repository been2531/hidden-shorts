"""Fast unit tests (no TTS/ASR/render). Run: python3 tests/test_units.py"""
import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from amp import align, captions, storyboard, audio

def test_merge_fragments():
    ws = [{"w": "after", "s": 0, "e": 1}, {"w": "check", "s": 1, "e": 2}, {"w": "-in?", "s": 2, "e": 3}]
    m = align.merge_fragments(ws); assert [w["w"] for w in m] == ["after", "check-in?"] and m[1]["e"] == 3

def test_chunk_breaks_on_punct_and_len():
    ws = [{"w": x, "s": i, "e": i + 1} for i, x in enumerate("At check-in, it gets a barcode tag.".split())]
    ch = captions.chunk(ws); assert [" ".join(w["w"] for w in c) for c in ch][0] == "At check-in,"
    assert all(len(c) <= 3 for c in ch)

def test_caption_overflow_detected():
    ws = [{"w": "Supercalifragilisticexpialidocious-extraordinarily", "s": 0, "e": 1}]
    with tempfile.TemporaryDirectory() as d:
        r = captions.build_ass(ws, Path(d) / "c.ass", 2.0); assert r["overflow"] and r["events"] == 1

def test_storyboard_validation():
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "s.json"; p.write_text(json.dumps({"id": "x", "brand": "nope", "lang": "en", "scenes": [{"narration": "", "visual": {"type": "zz"}}]}))
        try: storyboard.load(p); assert False
        except ValueError as e: assert "brand" in str(e) and "empty narration" in str(e)
    assert storyboard.load("storyboards/smoke_hidden_systems_baggage.json")["voice"] == "M1"

if __name__ == "__main__":
    fs = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for f in fs: f(); print("PASS", f.__name__)
    print(f"{len(fs)} passed")
