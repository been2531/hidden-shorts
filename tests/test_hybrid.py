"""Hybrid format unit tests - no render, no TTS, no network.
Run: python3 tests/test_hybrid.py"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hs_pipeline.hybrid import timeline as TL  # noqa: E402
from hs_pipeline.hybrid import stock as STK  # noqa: E402
from hs_pipeline.hybrid import captions as CAP  # noqa: E402
from hs_pipeline.hybrid import qc as QCH  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STORY = ROOT / "stories" / "hs_103_hybrid_pilot.json"


def _story_lines():
    return json.loads(STORY.read_text())["narration"]["lines"]


def _timeline(speed_dur=1.5):
    st = json.loads(STORY.read_text())
    durs = {}
    for line in st["narration"]["lines"]:
        for ci, _t in enumerate(TL.chunk_line(line["text"], st["captions"]["max_words"],
                                              st["captions"]["max_chars"])):
            durs[f"{line['id']}_{ci}"] = speed_dur
    return st, TL.build(st, durs)


def test_chunk_line():
    assert TL.chunk_line("Smart glasses, inside an exam hall.", 12, 52) == ["Smart glasses, inside an exam hall."]
    # a clause that is too long splits at its comma, never mid-phrase
    parts = TL.chunk_line("Seconds later, the answer comes back on a small screen.", 12, 52)
    assert parts == ["Seconds later,", "the answer comes back on a small screen."], parts
    # every chunk respects the hard caps
    for p in parts + TL.chunk_line("A tiny radio sends each photo out to an AI.", 12, 52):
        assert len(p) <= 52 and len(p.split()) <= 12


def test_word_times_monotonic():
    ws = TL._word_times("That burst of radio is what a scanner listens for.", 1.0, 3.0)
    assert len(ws) == 10
    assert ws[0]["t0"] >= 0.999 and ws[-1]["t1"] <= 3.0001
    for a, b in zip(ws, ws[1:]):
        assert a["t1"] <= b["t0"] + 1e-6
    assert TL.syllables("transmitting") > TL.syllables("the")


def test_timeline_contiguous_and_complete():
    st, tl = _timeline()
    assert tl["segments"][0]["t0"] == 0.0
    for a, b in zip(tl["segments"], tl["segments"][1:]):
        assert abs(a["t1"] - b["t0"]) < 1e-6
        assert b["dur"] > 0
    assert abs(tl["segments"][-1]["t1"] - tl["duration_s"]) < 1e-6
    # every narration line landed in exactly one segment
    lines = {ln["id"] for ln in _story_lines()}
    seen = {c["line"] for c in tl["chunks"]}
    assert lines == seen, (lines, seen)
    # no chunk starts before the previous one ends
    for a, b in zip(tl["chunks"], tl["chunks"][1:]):
        assert a["t1"] <= b["t0"] + 1e-6
    # segments carry their voice window
    for s in tl["segments"]:
        assert s["voice_t0"] >= s["t0"] and s["voice_t1"] <= s["t1"] + 1e-6


def test_license_gate():
    assert STK.lic_ok("CC0")
    assert STK.lic_ok("Public domain")
    assert STK.lic_ok("CC BY 3.0")
    assert STK.lic_ok("PDM 1.0")
    assert not STK.lic_ok("CC BY-SA 4.0")     # share-alike is refused by default
    assert not STK.lic_ok("")
    assert not STK.lic_ok("Unknown")


def test_captions_inside_band():
    for W, H in ((540, 960), (1080, 1920)):
        c = CAP.Captions(W, H, {"captions": json.loads(STORY.read_text())["captions"]},
                         band=(0.650, 0.822), font_px=84, max_width=0.88, max_lines=3)
        for line in _story_lines():
            for text in TL.chunk_line(line["text"], 12, 52):
                lay = c.layout(text)
                x0, y0, x1, y1 = lay["box"]
                assert len(lay["lines"]) <= 3
                assert 0.05 * W - 0.5 <= x0 and x1 <= 0.95 * W + 0.5, (W, lay["box"])
                assert y1 <= 0.85 * H, (W, text, lay["box"])
                assert y0 >= 0.55 * H, (W, text, lay["box"])


def test_caption_gate_catches_bad_card():
    st, tl = _timeline()
    c = CAP.Captions(1080, 1920, {"captions": st["captions"]}, band=(0.650, 0.822), font_px=84, max_lines=3)
    recs = c.records(tl)
    assert QCH.caption_gates(recs, tl, 1080, 1920, band=(0.650, 0.822), max_lines=3)["ok"]
    bad = [dict(r) for r in recs]
    bad[0]["box"] = [10, 1700, 900, 1800]          # inside the UI-safe strip
    g = QCH.caption_gates(bad, tl, 1080, 1920, band=(0.650, 0.822), max_lines=3)
    assert not g["ok"] and any("UI-safe" in w for w in g["why"])


def test_edit_windows_resolve_from_line():
    st, tl = _timeline()
    s3 = [s for s in tl["segments"] if s["id"] == "s3"][0]
    burst = [c for c in tl["chunks"] if c["line"] == "burst"][0]
    ov = s3["overlay"][0]
    assert abs(ov["t0"] - max(s3["t0"], burst["t0"] - 0.45)) < 1e-6
    assert ov["t1"] == s3["t1"]


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok", name)
    print(f"{n} tests passed")
