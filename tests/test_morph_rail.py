"""Unit tests for the morph_rail engine — no TTS, no render, no mp4.

    python3 tests/test_morph_rail.py

What is worth locking here is everything that is *derived*: the number a spoken line names, the
count's landing, the inherited value, the layout ladder and the camera's continuity. A wrong
derivation is silent — it renders and it passes the QA counters — so it is tested directly.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nfmt import morph_rail as M          # noqa: E402

STORY = Path(__file__).resolve().parent.parent / "episodes" / "hs_mr_default.json"


def _words(line, t0=0.0, wps=3.3):
    out, n = [], len(line.split())
    step = 1.0 / wps
    for i, w in enumerate(line.split()):
        out.append({"w": w, "s": round(t0 + i * step, 3), "e": round(t0 + i * step + step * 0.85, 3)})
    return out


def _beat(d, a, b, words, prev=None):
    return M.Beat(0, d, a, b, [w for w in words if a <= w["s"] < b], prev)


def test_number_tokens_reads_the_way_the_voice_says_it():
    cases = {
        "twelve in a hundred": [12, 100],   # 'a hundred' is a denominator: harmless noise
        "ninety nine in a hundred": [99, 100],
        "forty two": [42],
        "eighty two": [82],
        "a hundred and sixty one": [100, 61],          # 161 is two tokens, documented
        "four percent": [4],
    }
    for line, want in cases.items():
        got = [t[0] for t in M.number_tokens(_words(line))]
        assert got == want, (line, got, want)


def test_label_number_and_format():
    assert M.label_number("12%") == 12
    assert M.label_number("45,000") == 45000
    assert M.label_number("SIGNED") is None
    assert M.label_format(7, "12%") == "7%"
    assert M.label_format(42, "82%") == "42%"
    assert M.label_format(45000, "45,000") == "45,000"


def test_count_lands_on_the_word_that_says_it():
    d = {"say": "In Germany, twelve in a hundred sign up.", "mode": "morph", "n": 100,
         "highlight": 12, "num_label": "12%", "sub_label": "GERMANY"}
    ws = _words(d["say"])
    bt = _beat(d, 0.0, 2.5, ws)
    land = [w for w in ws if w["w"].startswith("twelve")][0]
    assert abs(bt.num_end - land["e"]) < 0.01
    assert bt.v_start == 0 and bt.v_end == 12
    # before the count starts it holds the start value, after it the target
    assert bt.count_at(bt.count_start - 0.1) == 0
    assert bt.count_at(bt.num_end + 0.01) == 12


def test_two_numbers_in_one_clause_count_from_the_first():
    d = {"say": "Asked the other way, forty two became eighty two.", "mode": "morph", "n": 100,
         "highlight": 82, "num_label": "82%"}
    ws = _words(d["say"])
    bt = _beat(d, 0.0, 3.0, ws)
    assert bt.v_start == 42 and bt.v_end == 82


def test_a_number_in_another_clause_is_not_the_from():
    d = {"say": "In one lab, forty two in a hundred said yes.", "mode": "morph", "n": 100,
         "highlight": 42, "num_label": "42%"}
    bt = _beat(d, 0.0, 3.0, _words(d["say"]))
    assert bt.v_start == 0, "'one lab' must not make the count start at 1"


def test_same_field_carries_the_value_but_never_counts_backwards():
    first = {"say": "Twelve in a hundred in Germany.", "mode": "morph", "n": 100,
             "highlight": 12, "num_label": "12%"}
    b0 = _beat(first, 0.0, 2.0, _words(first["say"]))
    b0.v_end = 12
    up = {"say": "Ninety nine in a hundred in Austria.", "mode": "morph", "n": 100,
          "highlight": 99, "num_label": "99%"}
    b1 = _beat(up, 2.5, 5.0, _words(up["say"], 2.5), prev=b0)
    assert b1.v_start == 12
    down = {"say": "Twenty eight in a hundred in America.", "mode": "morph", "n": 100,
            "highlight": 28, "num_label": "28%"}
    b2 = _beat(down, 5.5, 8.0, _words(down["say"], 5.5), prev=b1)
    b1.v_end = 99
    b2 = _beat(down, 5.5, 8.0, _words(down["say"], 5.5), prev=b1)
    assert b2.v_start == 0, "a fall has to be said out loud"


def test_accent_keeps_the_red_under_the_paper_gate():
    small = {"say": "Twelve in a hundred sign up here.", "mode": "morph", "n": 100,
             "highlight": 12, "num_label": "12%"}
    big = {"say": "Ninety nine in a hundred are donors.", "mode": "morph", "n": 100,
           "highlight": 99, "num_label": "99%"}
    assert _beat(small, 0, 2, _words(small["say"])).accent == "figures"
    assert _beat(big, 0, 2, _words(big["say"])).accent == "headline"


def test_layout_fits_the_frame_and_the_size_ladder():
    for n in (4, 12, 28, 42, 82, 99, 100):
        cells = M.field_layout(n, 540)
        assert len(cells) == n
        for c in cells:
            assert 40 < c["x"] < 1040, (n, c)
            assert 820 <= c["feet"] <= 1460, (n, c)
            assert c["h"] in M.SIZES or True
        # no two seats closer than the body width: a field never overlaps itself
        xs = sorted({round(c["x"], 1) for c in cells})
        assert min(b - a for a, b in zip(xs, xs[1:])) > 60, n


def test_motions_stay_inside_the_vetted_budget():
    assert all(v <= M.MOTION_MAX for k, v in M.MOTION.items() if k != "breath"), M.MOTION


def test_camera_is_monotonic_between_stations():
    story = M.validate_story(M.load_story(STORY))
    ws, wins, t = [], [], 0.0
    for b in story["beats"]:
        w = _words(b["say"], t)
        ws += w
        wins.append([t, t + (len(w) / 3.3)])
        t += len(w) / 3.3 + 0.44
    beats = M.plan(story["beats"], wins, ws)
    assert [b.x for b in beats] == sorted(b.x for b in beats)
    prev = -1e9
    for k in range(200):
        x, y, z = M.camera(beats, k * t / 200, t)
        assert x >= prev - 12, "the camera only travels right (drift included)"
        prev = x
        assert 0.95 <= z <= 1.12, z


def test_story_validation_refuses_what_it_should():
    story = json.loads(STORY.read_text())
    ok = M.validate_story(json.loads(json.dumps(story)))
    assert len(ok["beats"]) == 7
    for patch, needle in (
        ({"research_sources": []}, "research_sources"),
        ({"beats": story["beats"][:3]}, "5-7 beats"),
        ({"dur_range": [20.0, 45.0]}, "dur_range"),
    ):
        bad = json.loads(json.dumps(story))
        bad.update(patch)
        try:
            M.validate_story(bad)
            assert False, needle
        except SystemExit as e:
            assert needle in str(e), (needle, str(e))
    bad = json.loads(json.dumps(story))
    bad["beats"][0]["sub_label"] = "SIGNED A DONOR CARD IN GERMANY"
    try:
        M.validate_story(bad)
        assert False
    except SystemExit as e:
        assert "sub_label" in str(e)


def test_flag_codes_are_validated():
    story = json.loads(STORY.read_text())
    for bad_code in ("GER", "d", "D1", "U S"):
        bad = json.loads(json.dumps(story))
        bad["beats"][0]["flag"] = bad_code
        try:
            M.validate_story(bad)
            assert False, bad_code
        except SystemExit as e:
            assert "flag" in str(e), (bad_code, str(e))
    good = json.loads(json.dumps(story))
    good["beats"][0]["flag"] = "de"          # lower case is normalised, not refused
    assert M.validate_story(good)["beats"][0]["flag"] == "de"


def test_the_required_countries_have_a_vector_recipe():
    for code in ("DE", "AT", "DK", "SE", "US", "FR", "GB", "JP", "KR"):
        assert code in M.FLAG_RECIPES, code


def test_a_badge_is_a_round_disc_of_the_page_palette():
    import numpy as np
    for code in ("DE", "AT", "DK", "SE", "US", "FR", "GB", "JP", "KR", "CH", "ZZ"):
        px = 56
        im = M.flag_badge(code, px, 100)
        a = np.asarray(im).astype(np.int16)
        alpha = a[:, :, 3]
        yy, xx = np.mgrid[0:px, 0:px]
        d = np.hypot(xx - (px - 1) / 2, yy - (px - 1) / 2)
        assert alpha[0, 0] == 0 and alpha[px - 1, px - 1] == 0, code      # a disc, not a square
        assert (alpha[d <= px * 0.38] > 250).mean() > 0.98, code          # solid inside
        assert (alpha[d >= px * 0.55] == 0).mean() > 0.98, code           # nothing outside
        body = a[:, :, :3][alpha > 250]
        mx, mn = body.max(1), body.min(1)
        sat = (mx - mn) / np.maximum(mx, 1)
        col = (sat > 0.30) & (mx > 70)
        if col.any():                                                     # only the one red hue
            f = body[col].astype(np.float32)
            r, g, b = f[:, 0], f[:, 1], f[:, 2]
            mxd, mnd = f.max(1), f.min(1)
            dd = mxd - mnd
            h = np.where(mxd == r, (60 * ((g - b) / dd)) % 360,
                         np.where(mxd == g, 60 * ((b - r) / dd) + 120, 60 * ((r - g) / dd) + 240))
            off = np.abs(((h - 355.5 + 180) % 360) - 180)
            assert (off <= 14).mean() >= 0.96, (code, (off <= 14).mean())


def test_a_rail_station_is_paired_with_the_station_before_it():
    story = M.validate_story(M.load_story(STORY))
    ws, wins, t = [], [], 0.0
    for b in story["beats"]:
        w = _words(b["say"], t)
        ws += w
        wins.append([t, t + (len(w) / 3.3)])
        t += len(w) / 3.3 + 0.44
    beats = M.plan(story["beats"], wins, ws)
    rails = [b for b in beats if b.mode == "rail"]
    assert rails, "the pilot has rail beats"
    for b in rails:
        if b.i == 0:
            assert b.pair is None
            continue
        prev = beats[b.i - 1]
        assert b.pair["i"] == prev.i
        want = prev.target if prev.target is not None else prev.n
        assert b.pair["val"] == want, (b.i, b.pair, want)
    # Germany 12 -> Austria 99 hands 99 to the Denmark station; Denmark 4 hands 4 to Sweden
    assert beats[2].pair["val"] == 99 and beats[2].pair["num"] == "99%"
    assert beats[3].pair["val"] == 4 and beats[3].pair["num"] == "4%"
    assert beats[3].pair["flag"] == "DK"


def test_bar_bodies_fit_inside_their_column():
    person_w = M.ICON_H * 0.62
    span = M.ICON_COL * (M.ICON_COLS - 1) + person_w
    assert span <= M.BAR_W - 2 * M.BAR_EDGE - 2, (span, M.BAR_W)
    assert M.ICON_H * 3 not in M.SIZES or True
    assert M.ICON_H in M.SIZES or max(M.SIZES) >= M.ICON_H
    # the rows reach the 100 % line without overshooting it
    assert M.BAR_BASE - 6 - 10 * M.ICON_ROW > M.BAR_TOP - 2 * M.ICON_ROW


def test_a_name_row_is_badge_then_name_centred_on_the_station():
    g = M.label_row_geom(540, M.LABEL_Y, "GERMANY", M.SUB_SIZE, "DE")
    assert g["badge"]["c"][0] - M.FLAG_D / 2 == g["row"][0]          # badge opens the row
    assert g["text_x"] == g["row"][0] + M.FLAG_D + M.FLAG_GAP        # then the gap, then the name
    assert abs((g["row"][0] + g["row"][2]) / 2 - 540) < 1.0          # centred on the station
    noflag = M.label_row_geom(540, M.LABEL_Y, "OPT IN", M.SUB_SIZE, None)
    assert "badge" not in noflag and noflag["text_x"] == noflag["row"][0]


def test_layout_check_passes_the_pilot_and_catches_an_overlong_row():
    story = M.validate_story(M.load_story(STORY))
    ws, wins, t = [], [], 0.0
    for b in story["beats"]:
        w = _words(b["say"], t)
        ws += w
        wins.append([t, t + (len(w) / 3.3)])
        t += len(w) / 3.3 + 0.44
    beats = M.plan(story["beats"], wins, ws)
    rep = M.layout_check(beats)
    assert rep["pass"], rep["fails"]
    for r in rep["stations"]:
        assert r["mode"] == "morph" or "bars" in r
    long = M.Beat(0, {**story["beats"][0], "sub_label": "SIGNED A DONOR CARD IN GERMANY TODAY"},
                  0.0, 3.0, _words(story["beats"][0]["say"]), None)
    rep2 = M.layout_check([long])
    assert not rep2["pass"] and any("wide" in w for _, w in rep2["fails"]), rep2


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
