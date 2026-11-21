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
        {"id": "room", "kind": "image", "src": "assets/lite/hs_104/stock_exam_hall2.jpg",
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


def _words(text, t0, step=0.4):
    return [{"w": w, "s": round(t0 + k * step, 3), "e": round(t0 + (k + 1) * step - 0.05, 3)}
            for k, w in enumerate(text.split())]


def _planned(spec, dur=3.0):
    return {"beats": [{**b, "start": i * dur, "end": (i + 1) * dur, "say_at": i * dur + 0.2,
                       "say_end": i * dur + dur - 0.5, "speech_s": dur - 0.7}
                      for i, b in enumerate(spec["beats"])], "total": dur * len(spec["beats"]), "fps": 30}


def test_load_defaults(tmp_path):
    s = L.load(_spec(tmp_path))
    assert s["pad"] == L.DEFAULTS["pad"] and s["voice"] == "M1"
    assert s["beats"][0]["kb"]["zoom"] == [1.0, 1.10]      # defaults filled in
    assert s["beats"][0]["motion"]["mode"] == "burst"       # FlipCut camera grammar is the default
    assert s["beats"][0]["caption_mode"] == "line"          # captions follow the spoken line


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
    pl = _planned(s)
    cards = L.caption_cards(s, pl)
    assert len(cards) == len(pl["beats"])
    for c in cards:
        for line in c["text"].split(r"\N"):
            assert L._font(c["size"]).getlength(line) <= L.CAPTION["max_px"] + 1
        assert c["start"] < c["end"]


def test_caption_rules_reject_a_dangling_end(tmp_path):
    s = L.load(_spec(tmp_path))
    s["beats"][0]["caption_mode"] = "authored"
    s["beats"][0]["caption"] = "Thick cloth hides it"
    pl = _planned(s)
    errs = L.captions_quality(s, pl)
    assert any("dangling" in e for e in errs)


def test_karaoke_chunks_are_1_to_3_words_and_never_overlap(tmp_path):
    s = L.load(_spec(tmp_path))
    pl = _planned(s)
    by_beat, all_w = {}, []
    for b in pl["beats"]:
        ws = _words(b["line"], b["say_at"], step=0.33)
        for w in ws:
            w["beat"] = b["id"]
        by_beat[b["id"]] = ws
        all_w += ws
    chunks = L.karaoke_chunks(pl, {"by_beat": by_beat, "words": all_w})
    assert chunks, "no chunks"
    for c in chunks:
        assert 1 <= len(c["words"]) <= L.CAPTION["chunk_words"]
        assert c["start"] < c["end"]
        assert L._font(c["size"]).getlength(c["text"]) <= L.CAPTION["max_px"]
    for a, b in zip(chunks, chunks[1:]):
        if a["beat"] == b["beat"]:
            assert a["end"] <= b["start"] + 1e-6, (a, b)
    # every spoken word ends up on screen once
    assert sum(len(c["words"]) for c in chunks) == len(all_w)


def test_highlight_states_advance_through_the_chunk():
    ch = {"start": 1.0, "end": 2.2,
          "words": [{"w": "IT", "s": 1.02, "e": 1.2}, {"w": "COOKS.", "s": 1.35, "e": 1.9}]}
    st = L._chunk_states(ch)
    assert [x["active"] for x in st] == [0, 1]
    assert st[0]["start"] <= 1.02 and st[1]["start"] >= 1.35 and st[1]["end"] == 2.2
    txt = L._markup(ch["words"], 1, L.CAPTION["amber"], L.CAPTION["primary"])
    assert L.CAPTION["amber"] in txt and txt.startswith("IT ")


def test_camera_burst_lands_on_the_composition_and_the_hold_never_freezes():
    mo = {**L.MOTION, "zoom": [1.0, 1.16], "pan": [[0.45, 0.5], [0.55, 0.5]], "mode": "burst", "creep": 0.0}
    z0, cx0, _ = L.camera_at(0.0, 2.6, mo)
    assert abs(z0 - 1.0) < 0.01 and abs(cx0 - 0.45) < 1e-6          # starts on the cut
    zmid, cxmid, _ = L.camera_at(L.MOTION["lead"] + L.MOTION["burst"] / 2, 2.6, mo)
    assert z0 < zmid < 1.16 and cx0 < cxmid < 0.55                  # burst carries the travel
    zend, cxend, _ = L.camera_at(2.6, 2.6, mo)
    assert abs(zend - 1.16) < 1e-6 and abs(cxend - 0.55) < 1e-6      # lands exactly, no jolt
    # the hold between burst and cut keeps moving (breath/creep)
    z1, _, _ = L.camera_at(1.3, 2.6, mo)
    z2, _, _ = L.camera_at(1.5, 2.6, mo)
    assert abs(z2 - z1) > 1e-4


def test_cut_punch_is_a_short_zoom_spike():
    base = {**L.MOTION, "zoom": [1.0, 1.1], "pan": [[0.5, 0.5], [0.5, 0.5]]}
    zp, _, _ = L.camera_at(0.01, 2.5, base)
    zn, _, _ = L.camera_at(0.01, 2.5, {**base, "punch": 0})
    assert zp > zn and zp < zn * 1.05          # a punch, not a jump cut
    zh, _, _ = L.camera_at(0.4, 2.5, base)
    assert zh > zp                              # and it is gone within the burst


def test_asr_times_are_fitted_to_the_real_speech_span():
    """Whisper stretches short clips (a 1.9 s line can report 2.2 s). The words
    must be re-fitted to the line's trimmed speech length before they are used."""
    ws = [{"w": "A", "s": 0.0, "e": 0.5}, {"w": "B", "s": 0.6, "e": 1.2}, {"w": "C", "s": 1.3, "e": 2.2}]
    fit = L._fit_to_speech(ws, 1.9)
    assert abs(fit[0]["s"]) < 1e-6 and abs(fit[-1]["e"] - 1.9) < 1e-3
    assert fit[1]["s"] < fit[2]["s"] and fit[0]["e"] <= fit[1]["s"]


def test_sfx_events_cover_cuts_overlays_and_the_ends(tmp_path):
    s = L.load(_spec(tmp_path))
    pl = _planned(s)
    ev = L.sfx_events(s, pl)
    kinds = [e["kind"] for e in ev]
    assert kinds[0] == "impact"                                     # hook hit
    assert "boom" in kinds and "whoosh" in kinds and "pop" in kinds  # payoff, cuts, overlay
    assert all(0 <= e["at"] <= pl["total"] for e in ev)


def test_sfx_can_be_switched_off(tmp_path):
    s = L.load(_spec(tmp_path, sfx=False))
    assert L.sfx_events(s, _planned(s)) == []


def test_dead_air_measures_a_real_gap(tmp_path):
    import numpy as np
    x = np.zeros(48000 * 2, np.float32)
    x[0:24000] = 0.1 * np.sin(2 * np.pi * 220 * np.arange(24000) / 48000)
    x[60000:84000] = 0.1 * np.sin(2 * np.pi * 220 * np.arange(24000) / 48000)
    p = tmp_path / "gap.wav"
    L._write_wav(p, x)
    gap = L.dead_air(p)
    assert 0.7 <= gap <= 0.8                                        # 1.25 s onset - 0.5 s tail


def test_ass_coordinates_are_in_the_1080x1920_canvas(tmp_path):
    """A preview render (540 wide) must not shift captions/overlays: the ASS is
    always authored in PlayRes 1080x1920."""
    s = L.load(_spec(tmp_path))
    pl = _planned(s)
    by_beat = {b["id"]: [dict(w, beat=b["id"]) for w in _words(b["line"], b["say_at"], 0.3)] for b in pl["beats"]}
    rep = L.build_ass(s, pl, tmp_path / "x.ass", size=(540, 960), aligned={"by_beat": by_beat})
    txt = (tmp_path / "x.ass").read_text()
    assert rep["cards"] >= 3 and rep["overlays"] and rep["overlays"][0]["type"] == "box"
    assert "\\pos(540," in txt                       # canvas centre, not 270
    assert "\\p1" in txt and "\\1a&HFF&" in txt       # box is an outline only
    assert "Style: CapSh" in txt                     # soft shadow layer exists


def test_overlay_in_the_bottom_band_is_refused(tmp_path):
    s = L.load(_spec(tmp_path))
    s["beats"][2]["overlays"] = [{"type": "box", "rect": [0.2, 0.8, 0.3, 0.2]}]
    pl = _planned(s)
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
        def setattr(self, obj, name, val): self.undo.append((obj, name, getattr(obj, name))); setattr(obj, name, val)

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
