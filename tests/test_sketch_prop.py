"""Unit, style, layout and motion tests for `sketch_prop` — no TTS and no mp4.

    python3 tests/test_sketch_prop.py

What is worth locking here is what a wrong drawing would still pass: a primitive whose window
falls outside the sentence's clock, a label that sits on a stroke, a colour that breaks the
paper gate, a "drawing" that is complete on the first frame, and a number the pen contradicts.
Each test measures the thing it claims, from the primitives or from a rendered frame.
"""
import math
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nfmt import morph_rail as M          # noqa: E402
from nfmt import sketch_prop as SK        # noqa: E402
from nfmt import style_qc                 # noqa: E402

DEMO = Path(__file__).resolve().parent.parent / "episodes" / "hs_mr_sketch_prop_demo.json"


def _words(line, t0=0.0, wps=3.3):
    out, step = [], 1.0 / wps
    for i, w in enumerate(line.split()):
        out.append({"w": w, "s": round(t0 + i * step, 3), "e": round(t0 + i * step + step * 0.85, 3)})
    return out


def _beat(d, a=0.0, b=4.0, words=None, prev=None, i=0):
    return M.Beat(i, d, a, b, words if words is not None else _words(d["say"]), prev)


def _plan(story):
    words, wins, t = [], [], M.DEFAULT_PADS["lead"]
    for b in story["beats"]:
        line = _words(b["say"], t)
        a = t - M.DEFAULT_PADS["lead"]
        end = t + len(line) / 3.3 + M.DEFAULT_PADS["tail"]
        wins.append((a, end))
        words.extend(line)
        t = end + M.DEFAULT_PADS["gap"]
    return M.plan(story["beats"], wins, words, story.get("opening"))


def _demo():
    return M.validate_story(M.load_story(DEMO))


def _beats():
    return _plan(_demo())


def _presets():
    """(name, params) for the three staged presets, with the map fed from the engine's asset."""
    a = M.country_art("US", M.MAP_CX, M.MAP_CY, M.MAP_W, M.MAP_H, None)
    return (
        ("map_to_subject", {"preset": "map_to_subject", "flag": "US"}, a[0], a[1]),
        ("blueprint_assemble", {"preset": "blueprint_assemble", "w_m": 27, "h_m": 12}, None, None),
        ("scale_metaphor", {"preset": "scale_metaphor", "items": [
            {"kind": "person", "m": 2, "w_m": 0.6, "label": "2 M"},
            {"kind": "box", "m": 36, "w_m": 13, "label": "APT"},
            {"kind": "tower", "m": 42, "w_m": 9, "label": "GRID"},
            {"kind": "hall", "m": 12, "w_m": 31, "label": "CAMPUS"}]}, None, None),
    )


# ------------------------------------------------------------------ the primitive
def test_every_preset_builds_primitives_on_one_clock():
    for name, P, rings, pin in _presets():
        prims = SK.expand(SK.preset_prims(name, P, rings, pin))
        assert len(prims) >= 30, (name, len(prims))
        for pr in prims:
            assert pr["k"] in SK.KINDS, (name, pr["k"])
            assert 0.0 <= pr["t0"] < pr["t1"] <= 1.0, (name, pr)
            assert pr.get("c", "ink") in SK.TONES, (name, pr.get("c"))
        ts = [pr["t0"] for pr in prims]
        assert ts == sorted(ts), f"{name}: primitives are not in the order the pen draws them"
        assert min(ts) <= 0.06, f"{name}: the pen does not start on the first frame"
        assert max(pr["t1"] for pr in prims) <= 1.0


def test_the_pen_covers_the_sentence_from_the_first_word_to_the_last():
    """At u=0 something is on paper and by u=1 the drawing is done — not a poster that appears."""
    for name, P, rings, pin in _presets():
        prims = SK.expand(SK.preset_prims(name, P, rings, pin))
        started = [pr for pr in prims if pr["t0"] <= 0.001]
        assert started, f"{name}: nothing is drawn at u=0"
        late = [pr for pr in prims if pr["t0"] >= 0.95]
        assert not late, f"{name}: {len(late)} strokes only start at the very end"


def test_the_drawing_grows_without_a_gap_or_a_jump():
    """The pen is continuous: the share of stroke length laid down only grows, a fifth of the way
    in the subject has started to exist, and by the last frame all of it is on paper."""
    for name, P, rings, pin in _presets():
        prims = SK.expand(SK.preset_prims(name, P, rings, pin))
        frac = [SK.ink(prims, k / 11.0) for k in range(12)]
        assert frac == sorted(frac), f"{name}: the ink goes backwards {frac}"
        assert frac[1] >= 0.01, f"{name}: only {frac[1]:.3f} of the drawing by u=0.09"
        assert frac[2] >= 0.08, f"{name}: only {frac[2]:.2f} of the drawing by u=0.18"
        assert frac[-1] >= 0.999, f"{name}: {frac[-1]:.3f} of the drawing by u=1"
        assert SK.drawn(prims, 0.0) >= 1 and SK.drawn(prims, 1.0) == len(prims)


def test_tones_are_the_engine_tones():
    assert SK.TONES == {"ink": M.INK, "mid": M.MID, "matte": M.MATTE, "red": M.RED,
                        "paper": M.PAPER}
    assert (SK.ART_TOP, SK.ART_BOTTOM, SK.GROUND) == (M.ART_TOP, M.ART_BOTTOM, SK.GROUND)


# ------------------------------------------------------------------ the page
def test_every_drawing_fits_the_art_band_and_the_frame():
    for name, P, rings, pin in _presets():
        L = SK.layout(SK.expand(SK.preset_prims(name, P, rings, pin)))
        bx = L["box"]
        assert -520 <= bx[0] and bx[2] <= 520, (name, bx)
        assert bx[1] >= SK.ART_TOP - 20 and bx[3] <= SK.ART_BOTTOM + 8, (name, bx)


def test_labels_sit_inside_the_safe_box_and_never_on_a_stroke():
    for name, P, rings, pin in _presets():
        prims = SK.expand(SK.preset_prims(name, P, rings, pin))
        L = SK.layout(prims)
        for tx in L["texts"]:
            b = tx["box"]
            assert -514 <= b[0] and b[2] <= 514, (name, tx)
            assert b[1] >= SK.LABEL_BOTTOM + 2 and b[3] <= SK.ART_BOTTOM + 1, (name, tx)
            assert len(tx["s"].split()) <= SK.TEXT_LIMITS["max_words"], (name, tx["s"])
            assert len(tx["s"]) <= SK.TEXT_LIMITS["max_chars"], (name, tx["s"])
        assert not SK.text_overlaps(L["texts"]), (name, SK.text_overlaps(L["texts"]))
        on = [r for r in SK.clearance(prims) if r["gap"] < M.SKETCH_LABEL_GAP]
        assert not on, (name, on)


def test_the_hall_label_is_the_hall_it_draws():
    """27 m x 12 m is not decoration: the label's ratio is the drawn ratio (the roof step is the
    0.94 m parapet the preset draws), so a writer cannot relabel the drawing into a different
    building."""
    prims = SK.expand(SK.preset_prims("blueprint_assemble", {"w_m": 27, "h_m": 12}))
    env = [p for p in prims if p["k"] == "poly" and len(p["pts"]) == 8][0]
    xs = [q[0] for q in env["pts"]]
    ys = [q[1] for q in env["pts"]]
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    assert abs((w / h) - (27 / (12 * 1.078))) < 0.03, (w, h)


def test_a_map_and_the_silhouette_device_draw_the_same_country():
    a = M.country_art("US", M.MAP_CX, M.MAP_CY, M.MAP_W, M.MAP_H, None)
    prims = SK.expand(SK.preset_prims("map_to_subject", {"preset": "map_to_subject"}, a[0], a[1]))
    rings = [p for p in prims if p["k"] == "poly" and p.get("close")]
    assert rings, "the map has no outline"
    assert len(rings[0]["pts"]) == len(a[0][0]), "the map ring was redrawn instead of reused"
    assert any(p["k"] == "dot" and p["c"] == "red" for p in prims), "no red pin"


def test_a_custom_subject_needs_no_preset():
    """Any subject is primitives: a hand-written three-stroke object validates and lays out."""
    body = {"say": "A box on legs, four metres tall, one red foot.", "device": "sketch_prop",
            "n": 4, "num_label": "4 M", "sub_label": "A BOX",
            "dev": {"prims": [
                {"k": "rect", "a": [-120, 1120], "b": [120, 1286], "w": 6, "c": "ink",
                 "fill": "matte", "t0": 0.0, "t1": 0.5},
                {"k": "line", "a": [-120, 1120], "b": [-160, 1020], "w": 4, "c": "ink",
                 "t0": 0.2, "t1": 0.7},
                {"k": "text", "at": [0, 1338], "s": "4 M", "size": 26, "c": "mid",
                 "anchor": "ms", "track": 5, "t0": 0.7, "t1": 0.9},
                {"k": "scan", "x0": -120, "x1": 120, "y0": 1100, "y1": 1300, "t0": 0.4,
                 "t1": 0.8}]}}
    M.validate_story({"version": 1, "kind": "device_demo", "id": "custom", "dur_range": [10, 30],
                      "research_sources": [{"id": "a", "url": "https://a.example", "fact": "a"},
                                           {"id": "b", "url": "https://b.example", "fact": "b"}],
                      "beats": [body, {**body, "say": "And one more line of five words here."}]})
    bt = _beat(body)
    L = M._dev_layout(bt)
    assert len(L["prims"]) >= 4 and L["box"][3] <= SK.ART_BOTTOM + 8


# ------------------------------------------------------------------ the style gate
def test_the_paper_gate_holds_on_a_finished_sketch():
    """A rendered frame per preset, measured with the same style metrics the build gates on:
    n90 <= 4 colours, sat_hi <= 0.03 (no field of red), paper >= 35 % of the frame."""
    story = _demo()
    beats = _plan(story)
    total = beats[-1].b + M.DEFAULT_PADS["tail"]
    M.TEXT.reset()
    r = M.Renderer(story, beats, total)
    with tempfile.TemporaryDirectory() as td:
        for bt in beats:
            t = bt.u1 - 0.02
            im = r.frame(t)
            p = Path(td) / f"{bt.i}.png"
            im.save(p)
            m = style_qc.metrics(Image.open(p))
            assert m["sat_hi"] <= 0.03, (bt.dev["preset"], m)
            assert m["n90"] <= 4, (bt.dev["preset"], m)
            assert m["bg"] >= 0.35, (bt.dev["preset"], m)
    rep = M.TEXT.report()
    assert rep["overlaps"] == [] and rep["outside"] == [] and rep["text_on_graphics"] == [], rep
    assert rep["pass"], rep


def test_red_is_one_mark_not_a_field():
    for name, P, rings, pin in _presets():
        prims = SK.expand(SK.preset_prims(name, P, rings, pin))
        red = [p for p in prims if p.get("c") == "red"]
        assert red, f"{name}: no red point"
        # the pin/feed/person is a dot, a short line or a filled body — never a long stroke
        for p in red:
            if p["k"] == "line":
                L = math.hypot(p["b"][0] - p["a"][0], p["b"][1] - p["a"][1])
                assert L < 90, (name, L)
            if p["k"] == "poly":
                assert len(p["pts"]) <= 4 and "fill" in p, (name, p["k"])


# ------------------------------------------------------------------ the clock
def test_the_word_boundary_clock_is_the_drawing_clock():
    """u is the sentence: 0 at the first word, 1 at the last word plus a breath, and monotone
    in between — no authored cue times anywhere in the JSON."""
    body = {"say": "One two three four five six seven eight nine ten eleven twelve.",
            "device": "sketch_prop", "n": 27, "num_label": "27 M", "sub_label": "A HALL",
            "dev": {"preset": "blueprint_assemble", "w_m": 27, "h_m": 12}}
    words = _words(body["say"], 1.0)
    bt = _beat(body, 1.0, 5.6, words)
    assert bt.dev_u(bt.u0) <= 0.02, bt.u0
    assert bt.dev_u(bt.u1) >= 0.99, bt.u1
    grid = [bt.dev_u(bt.u0 + (bt.u1 - bt.u0) * k / 20.0) for k in range(21)]
    assert grid == sorted(grid), "the drawing clock is not monotone"
    mid = bt.dev_u((bt.u0 + bt.u1) / 2.0)
    assert 0.35 <= mid <= 0.65, mid


def test_three_hundred_forty_five_is_one_number():
    """'three hundred and forty five' is 345 — the parser now carries the tens and ones after a
    hundred, so the count lands on the word that says the value."""
    ws = _words("A line of three hundred and forty five kilovolts.", 0.0)
    toks = M.number_tokens(ws)
    assert toks[0][0] == 345, toks
    ws2 = _words("One hundred and one racks.", 0.0)
    assert M.number_tokens(ws2)[0][0] == 101
    ws3 = _words("Two hundred and six.", 0.0)
    assert M.number_tokens(ws3)[0][0] == 206


# ------------------------------------------------------------------ the device in the engine
def test_the_device_is_registered_and_the_demo_carries_b_a_d_in_order():
    assert "sketch_prop" in M.DEVICES and "sketch_prop" in M.DRAW_DEVICES
    story = _demo()
    assert story["kind"] == "device_demo"
    assert [M.beat_device(b) for b in story["beats"]] == ["sketch_prop"] * 3
    assert [b["dev"]["preset"] for b in story["beats"]] == \
        ["map_to_subject", "blueprint_assemble", "scale_metaphor"]
    assert 18.0 <= story["dur_range"][0] < story["dur_range"][1] <= 22.0


def test_the_demo_lays_out_and_declares_growing_art():
    story = _demo()
    beats = _plan(story)
    q = M.layout_check(beats)
    assert q["pass"], q["fails"]
    for bt in beats:
        assert bt._sk["prims"], "the beat built no primitives"
        early = M.station_geometry(bt, M.Cam(bt.x, M.H / 2, 1.0), bt.u0 + 0.2 * (bt.u1 - bt.u0))
        late = M.station_geometry(bt, M.Cam(bt.x, M.H / 2, 1.0), bt.u1 - 0.01)
        assert early["art"] and late["art"]
        assert late["sketch"]["drawn"] > early["sketch"]["drawn"], (bt.i, early["sketch"], late["sketch"])
        assert late["sketch"]["drawn"] == late["sketch"]["prims"]


def test_validation_refuses_what_it_should():
    base = {"version": 1, "kind": "device_demo", "id": "bad", "dur_range": [10, 30],
            "research_sources": [{"id": "a", "url": "https://a.example", "fact": "a"},
                                 {"id": "b", "url": "https://b.example", "fact": "b"}]}
    ok = {"say": "A hall of racks, one red feed.", "device": "sketch_prop", "n": 27,
          "num_label": "27 M", "dev": {"preset": "blueprint_assemble", "w_m": 27, "h_m": 12}}
    M.validate_story({**base, "beats": [ok, {**ok, "say": "A second line of five words here."}]})
    cases = (
        ({**ok, "dev": {"preset": "no_such_preset"}}, "is not one of"),
        ({**ok, "dev": {"prims": [{"k": "blob", "t0": 0, "t1": 1}] * 3}}, "is not one of"),
        ({**ok, "dev": {"prims": [{"k": "line", "a": [0, 900], "b": [10, 900], "t0": 0.9,
                                   "t1": 0.2}] * 3}}, "is not inside"),
        ({**ok, "dev": {"preset": "blueprint_assemble", "w_m": 60, "h_m": 12}}, "outside 18-36"),
        ({**ok, "dev": {"preset": "scale_metaphor", "items": [
            {"kind": "hall", "m": 12}, {"kind": "submarine", "m": 30}]}}, "not one of"),
        ({**ok, "dev": {"preset": "scale_metaphor", "items": [
            {"kind": "hall", "m": 12, "label": "CAMPUS"}, {"kind": "box", "m": 36}]}}, "no subject"),
        ({**ok, "dev": {"preset": "map_to_subject"}}, "without an ISO 3166"),
    )
    for bad, needle in cases:
        try:
            M.validate_story({**base, "beats": [bad, {**ok, "say": "A second line of five words."}]})
            assert False, needle
        except SystemExit as e:
            assert needle in str(e), (needle, str(e))


def test_a_label_on_a_stroke_is_refused():
    body = {"say": "A box with a label on its own edge.", "device": "sketch_prop", "n": 4,
            "num_label": "4 M", "sub_label": "BOX",
            "dev": {"prims": [
                {"k": "rect", "a": [-120, 1120], "b": [120, 1286], "w": 6, "c": "ink",
                 "t0": 0.0, "t1": 0.5},
                {"k": "text", "at": [0, 1288], "s": "ON THE EDGE", "size": 26, "c": "mid",
                 "anchor": "ms", "track": 4, "t0": 0.5, "t1": 0.9},
                {"k": "line", "a": [-200, 900], "b": [200, 900], "w": 3, "c": "ink",
                 "t0": 0.1, "t1": 0.3}]}}
    story = {"version": 1, "kind": "device_demo", "id": "onstroke", "dur_range": [10, 30],
             "research_sources": [{"id": "a", "url": "https://a.example", "fact": "a"},
                                  {"id": "b", "url": "https://b.example", "fact": "b"}],
             "beats": [body, {**body, "say": "A second line of five words here."}]}
    try:
        M.validate_story(story)
        assert False, "a label inside a box's stroke was accepted"
    except SystemExit as e:
        assert "sit on a stroke" in str(e) or "safe box" in str(e), str(e)


if __name__ == "__main__":
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("ok   ", name)
            except AssertionError as e:
                fails += 1
                print("FAIL ", name, e)
    print("done —", "all pass" if not fails else f"{fails} failed")
    sys.exit(1 if fails else 0)
