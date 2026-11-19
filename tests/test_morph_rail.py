"""Unit tests for the morph_rail engine — no TTS, no render, no mp4.

    python3 tests/test_morph_rail.py

What is worth locking here is everything that is *derived*: the number a spoken line names, the
count's landing, the inherited value, each device's geometry, and the camera's continuity. A wrong
derivation is silent — it renders and it passes the QA counters — so it is tested directly.
"""
import json
import math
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


def _beat(d, a, b, words, prev=None, i=0):
    return M.Beat(i, d, a, b, [w for w in words if a <= w["s"] < b], prev)


def _plan(story):
    ws, wins, t = [], [], 0.0
    for b in story["beats"]:
        w = _words(b["say"], t)
        ws += w
        wins.append([t, t + (len(w) / 3.3)])
        t += len(w) / 3.3 + 0.44
    return M.plan(story["beats"], wins, ws), t + 1.0


# ------------------------------------------------------------------ the clock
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
    d = {"say": "In Germany, twelve in a hundred sign up.", "device": "grid_100", "n": 100,
         "highlight": 12, "num_label": "12%", "sub_label": "GERMANY"}
    ws = _words(d["say"])
    bt = _beat(d, 0.0, 2.5, ws)
    land = [w for w in ws if w["w"].startswith("twelve")][0]
    assert abs(bt.num_end - land["e"]) < 0.01
    assert bt.v_start == 0 and bt.v_end == 12
    assert bt.count_at(bt.count_start - 0.1) == 0
    assert bt.count_at(bt.num_end + 0.01) == 12


def test_two_numbers_in_one_clause_count_from_the_first():
    d = {"say": "Asked the other way, forty two became eighty two.", "device": "grid_100", "n": 100,
         "highlight": 82, "num_label": "82%"}
    bt = _beat(d, 0.0, 3.0, _words(d["say"]))
    assert bt.v_start == 42 and bt.v_end == 82


def test_a_number_in_another_clause_is_not_the_from():
    d = {"say": "In one lab, forty two in a hundred said yes.", "device": "grid_100", "n": 100,
         "highlight": 42, "num_label": "42%"}
    bt = _beat(d, 0.0, 3.0, _words(d["say"]))
    assert bt.v_start == 0, "'one lab' must not make the count start at 1"


def test_same_field_carries_the_value_but_never_counts_backwards():
    first = {"say": "Twelve in a hundred in Germany.", "device": "grid_100", "n": 100,
             "highlight": 12, "num_label": "12%"}
    b0 = _beat(first, 0.0, 2.0, _words(first["say"]))
    b0.v_end = 12
    up = {"say": "Ninety nine in a hundred in Austria.", "device": "grid_100", "n": 100,
          "highlight": 99, "num_label": "99%"}
    b1 = _beat(up, 2.5, 5.0, _words(up["say"], 2.5), prev=b0)
    assert b1.v_start == 12
    down = {"say": "Twenty eight in a hundred in America.", "device": "grid_100", "n": 100,
            "highlight": 28, "num_label": "28%"}
    b1.v_end = 99
    b2 = _beat(down, 5.5, 8.0, _words(down["say"], 5.5), prev=b1)
    assert b2.v_start == 0, "a fall has to be said out loud"


def test_accent_keeps_the_red_under_the_paper_gate():
    small = {"say": "Twelve in a hundred sign up here.", "device": "grid_100", "n": 100,
             "highlight": 12, "num_label": "12%"}
    big = {"say": "Ninety nine in a hundred are donors.", "device": "grid_100", "n": 100,
           "highlight": 99, "num_label": "99%"}
    assert _beat(small, 0, 2, _words(small["say"])).accent == "figures"
    assert _beat(big, 0, 2, _words(big["say"])).accent == "headline"


# ------------------------------------------------------------------ the sheet
def test_layout_fits_the_frame_and_the_size_ladder():
    for n in (4, 12, 28, 42, 82, 99, 100):
        cells = M.field_layout(n, 540)
        assert len(cells) == n
        for c in cells:
            assert 40 < c["x"] < 1040, (n, c)
            assert M.ART_TOP - 30 <= c["feet"] - c["h"], (n, c)
            assert c["feet"] <= M.ART_BOTTOM + 1, (n, c)
        xs = sorted({round(c["x"], 1) for c in cells})
        assert min(b - a for a, b in zip(xs, xs[1:])) > 60, n
        # a seat is never taller than the row pitch: no field ever overlaps itself
        rows = sorted({round(c["feet"], 1) for c in cells})
        if len(rows) > 1:
            assert min(b - a for a, b in zip(rows, rows[1:])) >= 40, n


def test_motions_stay_inside_the_vetted_budget():
    assert all(v <= M.MOTION_MAX for k, v in M.MOTION.items() if k != "breath"), M.MOTION
    for k in ("camera", "enter", "count", "art", "draw"):
        assert 0.35 <= M.MOTION[k] <= 0.55, (k, M.MOTION[k])


def test_camera_is_monotonic_between_stations():
    story = M.validate_story(M.load_story(STORY))
    beats, t = _plan(story)
    assert [b.x for b in beats] == sorted(b.x for b in beats)
    prev = -1e9
    for k in range(200):
        x, y, z = M.camera(beats, k * t / 200, t)
        assert x >= prev - 12, "the camera only travels right (drift included)"
        prev = x
        assert 0.95 <= z <= 1.12, z


def test_the_world_grid_moves_with_the_camera():
    """The drafting sheet is drawn in world coordinates: pan the camera and every line moves."""
    from PIL import Image
    beats = [type("B", (), {"x": 540.0, "zoom": 1.0})]
    a = Image.new("RGB", (M.W, M.H), M.PAPER)
    M.draw_grid(a, M.Cam(540.0, 960.0, 1.0), 0.0, 40.0)
    b = Image.new("RGB", (M.W, M.H), M.PAPER)
    M.draw_grid(b, M.Cam(553.0, 960.0, 1.0), 0.0, 40.0)
    assert a.tobytes() != b.tobytes()
    # and the grid is faint: no line is darker than 8 % of ink into paper
    import numpy as np
    arr = np.asarray(a).astype(int)
    worst = float(np.abs(arr - np.array(M.PAPER)).max())
    assert 6 <= worst <= 22, worst


# ------------------------------------------------------------------ the story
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


def test_the_pilot_uses_all_five_devices():
    story = M.validate_story(M.load_story(STORY))
    used = {M.beat_device(b) for b in story["beats"]}
    assert used == set(M.DEVICES), used


def test_a_device_name_is_validated_and_a_legacy_mode_still_maps():
    story = json.loads(STORY.read_text())
    bad = json.loads(json.dumps(story))
    bad["beats"][0]["device"] = "hbar_compare_v2"
    try:
        M.validate_story(bad)
        assert False
    except SystemExit as e:
        assert "device" in str(e)
    assert M.beat_device({"mode": "morph"}) == "grid_100"
    assert M.beat_device({"mode": "rail"}) == "hbar_compare"
    assert M.beat_device({"mode": "morph", "device": "bubble_pack"}) == "bubble_pack"


def test_a_silhouette_beat_needs_a_country_we_can_draw():
    story = json.loads(STORY.read_text())
    bad = json.loads(json.dumps(story))
    bad["beats"][0].pop("flag")
    try:
        M.validate_story(bad)
        assert False
    except SystemExit as e:
        assert "silhouette" in str(e)
    bad = json.loads(json.dumps(story))
    bad["beats"][0]["flag"] = "XX"                 # a well-formed code with no outline
    try:
        M.validate_story(bad)
        assert False
    except SystemExit as e:
        assert "XX" in str(e)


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


def test_a_name_row_is_badge_then_name_centred_on_the_station():
    g = M.label_row_geom(540, M.LABEL_Y, "GERMANY", M.SUB_SIZE, "DE")
    assert g["badge"]["c"][0] - M.FLAG_D / 2 == g["row"][0]          # badge opens the row
    assert g["text_x"] == g["row"][0] + M.FLAG_D + M.FLAG_GAP        # then the gap, then the name
    assert abs((g["row"][0] + g["row"][2]) / 2 - 540) < 1.0          # centred on the station
    noflag = M.label_row_geom(540, M.LABEL_Y, "OPT IN", M.SUB_SIZE, None)
    assert "badge" not in noflag and noflag["text_x"] == noflag["row"][0]


# ------------------------------------------------------------------ the five devices
def test_country_asset_has_the_countries_the_channel_promises():
    shapes = M.country_shapes()
    for code in ("DE", "AT", "DK", "SE", "US", "FR", "GB", "JP", "KR", "CN", "IN", "BR", "NG",
                 "ID", "MX", "EG", "TR", "PL", "NL", "IT", "ES"):
        assert code in shapes, code
        d = shapes[code]
        assert d["rings"] and len(d["rings"][0]) >= 4, code
        assert d["box"][0] < d["box"][2] and d["box"][1] < d["box"][3], code


def test_a_silhouette_fits_its_box_and_keeps_its_pin_inside():
    for code in ("DE", "AT", "DK", "SE", "FR", "JP", "KR", "US", "BR", "ZA"):
        art = M.country_art(code, 540, 1092, 820, 520)
        assert art, code
        rings, (px, py), box = art
        assert box[0] >= 540 - 820 / 2 - 2 and box[2] <= 540 + 820 / 2 + 2, (code, box)
        assert box[1] >= 1092 - 520 / 2 - 2 and box[3] <= 1092 + 520 / 2 + 2, (code, box)
        assert box[0] <= px <= box[2] and box[1] <= py <= box[3], (code, box, px, py)
        # the outline is a closed pen line, not a scatter of dots
        for r in rings:
            assert len(r) >= 8, code


def test_a_far_exclave_does_not_shrink_the_country():
    """Alaska must not be fitted into the picture: the mainland stays big."""
    rings, pin, box = M.country_art("US", 540, 1092, 820, 520)
    assert (box[2] - box[0]) > 380, box


def test_hbar_rows_put_the_beat_last_as_the_key():
    story = M.validate_story(M.load_story(STORY))
    beats, _ = _plan(story)
    bt = [b for b in beats if b.device == "hbar_compare"][0]
    rows = M.hbar_layout(bt, 540)
    assert len(rows) == 1 + len(bt.comp)
    assert rows[-1]["key"] and rows[-1]["label"] == bt.sub_label
    for r in rows:
        assert 0 <= r["val"] <= 100
    # a bar's length is its share of the full width
    full = M.HBAR_X1 - M.HBAR_X0
    for r in rows:
        assert abs(r["w"] - full * r["val"] / 100.0) < 0.51, r
    # and the rows never overlap
    for a, b in zip(rows, rows[1:]):
        assert a["bar"][3] < b["label_y"], (a, b)


def test_bubble_area_is_proportional_to_the_share():
    story = M.validate_story(M.load_story(STORY))
    beats, _ = _plan(story)
    bt = [b for b in beats if b.device == "bubble_pack"][0]
    B = M.bubble_layout(bt, 540)
    vmax = max(b["val"] for b in B)
    for b in B:
        want = M.BUBBLE_R * math.sqrt(b["val"] / vmax)
        assert abs(b["r"] - want) < 0.01, b
    assert B[0]["key"] and B[0]["val"] == bt.own_val
    # bubbles never overlap
    for i in range(len(B)):
        for j in range(i + 1, len(B)):
            d = math.hypot(B[i]["c"][0] - B[j]["c"][0], B[i]["c"][1] - B[j]["c"][1])
            assert d > B[i]["r"] + B[j]["r"], (i, j, d)


def test_the_heavier_side_of_the_balance_rides_lower():
    story = M.validate_story(M.load_story(STORY))
    beats, _ = _plan(story)
    bt = [b for b in beats if b.device == "scale_balance"][0]
    L = M.balance_layout(bt, 540)
    own, other = L["own"][1], L["other"][1]
    assert own > other
    assert L["right"][1] > L["left"][1], "the own (heavier) pan hangs lower"
    assert abs(L["angle"]) <= math.radians(M.TILT_MAX) + 1e-9


def test_layout_check_passes_the_pilot_and_catches_an_overlong_row():
    story = M.validate_story(M.load_story(STORY))
    beats, _ = _plan(story)
    rep = M.layout_check(beats)
    assert rep["pass"], rep["fails"]
    assert {r["device"] for r in rep["stations"]} == set(M.DEVICES)
    long = M.Beat(0, {**story["beats"][0], "sub_label": "SIGNED A DONOR CARD IN GERMANY TODAY"},
                  0.0, 3.0, _words(story["beats"][0]["say"]), None)
    rep2 = M.layout_check([long])
    assert not rep2["pass"] and any("wide" in w for _, w in rep2["fails"]), rep2


def test_every_device_declares_the_geometry_the_verifier_measures():
    story = M.validate_story(M.load_story(STORY))
    beats, total = _plan(story)
    for bt in beats:
        g = M.station_geometry(bt, M.Cam(bt.x, 960, bt.zoom), bt.num_end + 0.2)
        assert "number" in g and len(g["number"]) == 4, bt.device
        assert "art" in g, bt.device
        assert g["number"][0] >= 0 and g["number"][2] <= M.W, bt.device
        if g.get("labels"):
            for lab in g["labels"]:
                assert lab["box"][0] >= 0 and lab["box"][2] <= M.W, (bt.device, lab)
                assert lab["box"][1] >= 0 and lab["box"][3] <= M.H, (bt.device, lab)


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
