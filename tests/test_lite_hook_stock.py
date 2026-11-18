"""Unit tests for the lite_hook_stock mode (no render, no TTS).

    python3 -m pytest tests/test_lite_hook_stock.py -q      (or: python3 tests/test_lite_hook_stock.py)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from hs_pipeline.templates import lite_hook_stock as L  # noqa: E402

SPEC = {
    "format": "hs_lite_stock_v1", "id": "t_lite", "fps": 30, "size": [1080, 1920],
    "voice": "M1", "lang": "en", "speed": 1.0,
    "beats": [
        {"id": "hook", "kind": "image", "src": "assets/lite/hs_104/hook_a.jpg",
         "line": "Can a Faraday pouch hide an AI cheat?", "caption": "Can you hide the signal?"},
        {"id": "room", "kind": "image", "src": "assets/lite/hs_104/stock_exam_hall.jpg",
         "line": "It blocks the signal. That part works.", "caption": "Signal: blocked"},
        {"id": "chip", "kind": "image", "src": "assets/lite/hs_104/hook_a.jpg",
         "line": "But inside, the chip keeps working. It cooks.", "caption": "The chip still cooks",
         "overlays": [{"type": "box", "rect": [0.39, 0.43, 0.23, 0.14]}]},
    ],
}


def _spec(tmp_path, **kw):
    s = json.loads(json.dumps(SPEC))
    s.update(kw)
    p = tmp_path / "spec.json"
    p.write_text(json.dumps(s))
    return p


def test_load_defaults(tmp_path):
    s = L.load(_spec(tmp_path))
    assert s["pad"] == L.DEFAULTS["pad"] and s["voice"] == "M1"
    assert s["beats"][0]["kb"]["zoom"] == [1.0, 1.10]      # defaults filled in


def test_load_rejects_bad_format(tmp_path):
    p = _spec(tmp_path, format="hs_story_v1")
    try:
        L.load(p)
    except ValueError as e:
        assert "format" in str(e)
    else:
        raise AssertionError("bad format accepted")


def test_load_rejects_missing_src(tmp_path):
    s = json.loads(json.dumps(SPEC))
    s["beats"][1]["src"] = "assets/lite/nope.jpg"
    p = tmp_path / "s.json"
    p.write_text(json.dumps(s))
    try:
        L.load(p)
    except ValueError as e:
        assert "src not found" in str(e)
    else:
        raise AssertionError("missing src accepted")


def test_plan_waits_for_the_line_and_never_flashes(monkeypatch, tmp_path):
    s = L.load(_spec(tmp_path))
    durs = {"a": 1.2, "b": 0.4, "c": 3.0}
    wavs = [{"out": k} for k in durs]
    monkeypatch.setattr(L, "_speech_len", lambda p: durs[Path(p).name])
    pl = L.plan(s, wavs)
    b = pl["beats"]
    lead, pad, floor = s["lead_in"], s["pad"], s["min_beat"]
    assert b[0]["say_at"] == lead and abs(b[0]["say_end"] - (lead + 1.2)) < 1e-6
    assert b[0]["end"] == floor                                    # min_beat floor
    assert abs(b[1]["end"] - b[1]["start"] - floor) < 1e-9         # short line still the floor
    assert abs(b[2]["end"] - (b[2]["say_end"] + pad)) < 1e-6       # long line sets the cut
    assert [x["start"] for x in b] == sorted(x["start"] for x in b)
    assert abs(pl["total"] - b[-1]["end"]) < 1e-9


def test_two_lines_never_orphans_a_word():
    fits = lambda t: False
    out = L.two_lines("Thermal camera sees the heat", 10, fits)
    assert r"\N" in out
    a, b = out.split(r"\N")
    assert len(b.split()) > 1 and len(a.split()) > 1


def test_caption_cards_fit_and_cover_every_beat(monkeypatch, tmp_path):
    s = L.load(_spec(tmp_path))
    monkeypatch.setattr(L, "_speech_len", lambda p: 2.0)
    pl = L.plan(s, [{"out": "a"}, {"out": "b"}, {"out": "c"}])
    cards = L.caption_cards(s, pl)
    assert len(cards) == len(pl["beats"])
    for c in cards:
        for line in c["text"].split(r"\N"):
            assert L._font(c["size"]).getlength(line) <= L.CAPTION["max_px"] + 1
        assert c["start"] < c["end"]


def test_caption_rules_reject_a_dangling_end(tmp_path):
    s = L.load(_spec(tmp_path))
    s["beats"][0]["caption"] = "Thick cloth hides it"
    pl = {"beats": [{**b, "say_at": 0.2, "say_end": 2.2, "end": 2.8} for b in s["beats"]]}
    errs = L.captions_quality(s, pl)
    assert any("dangling" in e for e in errs)


def test_ass_has_captions_and_overlay_shapes(tmp_path, monkeypatch):
    s = L.load(_spec(tmp_path))
    monkeypatch.setattr(L, "_speech_len", lambda p: 2.0)
    pl = L.plan(s, [{"out": "a"}, {"out": "b"}, {"out": "c"}])
    rep = L.build_ass(s, pl, tmp_path / "x.ass")
    txt = (tmp_path / "x.ass").read_text()
    assert rep["cards"] == 3 and rep["overlays"] and rep["overlays"][0]["type"] == "box"
    assert txt.count("Style: Cap") == 1 and "\\p1" in txt
    # box outline only (no fill) so the subject under it stays visible
    assert "\\1a&HFF&" in txt


def test_overlay_in_the_bottom_band_is_refused(tmp_path, monkeypatch):
    s = L.load(_spec(tmp_path))
    s["beats"][2]["overlays"] = [{"type": "box", "rect": [0.2, 0.8, 0.3, 0.2]}]
    monkeypatch.setattr(L, "_speech_len", lambda p: 2.0)
    pl = L.plan(s, [{"out": "a"}, {"out": "b"}, {"out": "c"}])
    try:
        L.build_ass(s, pl, tmp_path / "x.ass")
    except ValueError as e:
        assert "bottom band" in str(e)
    else:
        raise AssertionError("overlay in the bottom band accepted")


def test_arrow_geometry_points_at_the_target():
    d = L._arrow_path((100, 100), (500, 400))
    nums = [float(x) for x in d.replace("m", "").replace("l", "").split()]
    pts = list(zip(nums[0::2], nums[1::2]))
    assert max(p[0] for p in pts) >= 490 and max(p[1] for p in pts) >= 390   # head reaches the tip
    assert min(len(pts), 7) == 7


def test_ffmpeg_is_resolvable():
    assert L.ensure_ffmpeg().endswith("ffmpeg")


if __name__ == "__main__":
    import inspect
    import tempfile

    class _MP:  # minimal monkeypatch
        def __init__(self): self.undo = []
        def setattr(self, obj, name, val):
            self.undo.append((obj, name, getattr(obj, name))); setattr(obj, name, val)

    fails = 0
    for name, fn in sorted(globals().items()):
        if not name.startswith("test_"):
            continue
        mp = _MP()
        try:
            with tempfile.TemporaryDirectory() as td:
                args = []
                for pname in inspect.signature(fn).parameters:
                    args.append(mp if pname == "monkeypatch" else Path(td))
                fn(*args)
            print("ok  ", name)
        except Exception as e:
            fails += 1
            print("FAIL", name, type(e).__name__, e)
        finally:
            for obj, nm, old in reversed(mp.undo):
                setattr(obj, nm, old)
    sys.exit(1 if fails else 0)
