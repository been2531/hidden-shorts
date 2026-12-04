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

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nfmt import morph_rail as M          # noqa: E402

STORY = Path(__file__).resolve().parent.parent / "episodes" / "hs_mr_default.json"
DEMO = Path(__file__).resolve().parent.parent / "episodes" / "hs_mr_v3_demo.json"
PILOT_DEVICES = {"grid_100", "country_silhouette", "hbar_compare", "scale_balance", "bubble_pack"}


def _words(line, t0=0.0, wps=3.3):
    out, n = [], len(line.split())
    step = 1.0 / wps
    for i, w in enumerate(line.split()):
        out.append({"w": w, "s": round(t0 + i * step, 3), "e": round(t0 + i * step + step * 0.85, 3)})
    return out


def _beat(d, a, b, words, prev=None, i=0):
    return M.Beat(i, d, a, b, [w for w in words if a <= w["s"] < b], prev)


def _plan(story, opening=None):
    ws, wins, t = [], [], 0.0
    for b in story["beats"]:
        w = _words(b["say"], t)
        ws += w
        wins.append([t, t + (len(w) / 3.3)])
        t += len(w) / 3.3 + 0.44
    return M.plan(story["beats"], wins, ws, story.get("opening") if opening is None else opening), t + 1.0


# ------------------------------------------------------------------ the clock
def test_number_tokens_reads_the_way_the_voice_says_it():
    cases = {
        "twelve in a hundred": [12, 100],   # 'a hundred' is a denominator: harmless noise
        "ninety nine in a hundred": [99, 100],
        "forty two": [42],
        "eighty two": [82],
        "a hundred and sixty one": [161],   # hundreds carry their tens and ones: one number
        "one hundred two": [102],
        "three hundred forty five": [345],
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
    assert used == PILOT_DEVICES, used
    assert PILOT_DEVICES < set(M.DEVICES)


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
    assert {r["device"] for r in rep["stations"]} == PILOT_DEVICES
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


# ------------------------------------------------------------------ v3: the four features
def _demo():
    return M.validate_story(M.load_story(DEMO))


def _ink(a, box):
    return M._ink_in(a, box)


def test_opening_hook_makes_the_first_frame_a_poster():
    story = _demo()
    assert story["opening"]["hook"] is True
    beats, total = _plan(story)
    b0 = beats[0]
    assert b0.hook and b0.device == "country_silhouette"
    assert b0.num_in <= 0 and b0.arrive <= -M.MOTION["draw"]
    assert abs(b0.count_at(0.0) - b0.target) < 1e-6, "the hook's number is already its value"
    r = M.Renderer(story, beats, total)
    r.caps = None
    for t in (0.0, 0.10, 0.20):
        im = r.frame(t)
        a = np.asarray(im.convert("RGB")).astype(np.int16)
        g = M.station_geometry(b0, M.Cam(*M.camera(beats, t, total)), t)
        assert g["number"] is not None, t
        assert _ink(a, g["number"]) >= 0.04, (t, "the number is missing from the poster")
        assert _ink(a, g["art"]) >= 0.008, (t, "the art is missing from the poster")


def test_opening_hook_can_be_switched_off_in_json():
    story = _demo()
    beats, _ = _plan(story, {"hook": False})
    b0 = beats[0]
    assert not b0.hook and b0.num_in > 0
    assert b0.count_at(0.0) != b0.target
    off = json.loads(DEMO.read_text())
    off["opening"] = {"hook": True, "by": 0.9}
    try:
        M.validate_story(off)
        assert False
    except SystemExit as e:
        assert "opening.by" in str(e)


def test_a_sketch_opening_keeps_the_number_and_draws_the_art_on_the_line():
    """opening.hook == "sketch": the poster's number is complete at 0.00 s, and the art is a
    first stroke that keeps growing until the end of the line — no finished poster sitting still."""
    story = _demo()
    beats, total = _plan(story, {"hook": "sketch", "by": 0.20})
    b0 = beats[0]
    assert b0.hook and b0.sketch and b0.device == "country_silhouette"
    assert b0.arrive <= -M.MOTION["draw"] and b0.num_in <= 0
    assert abs(b0.count_at(0.0) - b0.target) < 1e-6, "the number is the poster from the first frame"
    assert b0.prog(0.0) < 0.02 and b0.prog(0.10) < 0.30
    assert b0.prog(b0.b - 0.60) >= 0.99, "the drawing is finished with the line"
    assert b0.prog(0.25 * b0.b) < b0.prog(0.75 * b0.b) < 1.0
    # a value the story does not use is refused, so the mode is a word and not a truthy string
    bad = json.loads(DEMO.read_text())
    bad["opening"] = {"hook": "slow"}
    try:
        M.validate_story(bad)
        assert False
    except SystemExit as e:
        assert "opening.hook" in str(e)

    r = M.Renderer(story, beats, total)
    r.caps = None
    last = None
    for t in (0.02, 0.10, 0.20, 0.55 * b0.b, b0.b - 0.70):
        a = np.asarray(r.frame(t).convert("RGB")).astype(np.int16)
        g = M.station_geometry(b0, M.Cam(*M.camera(beats, t, total)), t)
        assert _ink(a, g["number"]) >= 0.04, (t, "the number must be the poster")
        art = _ink(a, g["art"])
        if last is not None:
            assert art >= last - 0.004, (t, "the drawing never loses ink")
        last = art
    assert last >= 0.03, "the drawing completes before the line ends"


def test_link_geometry_lands_in_the_whitespace_before_the_destination():
    beats, _ = _plan(_demo())
    b0 = beats[0]
    L = M.link_layout(b0)
    assert L and b0.links[0]["flag"] == "US"
    gap = b0.links[0]["gap"]
    sb, db = L["src"]["box"], L["dst"]["box"]
    assert sb[2] < db[0], "the two silhouettes must leave a gap for the stroke"
    assert db[0] - L["end"][0] >= gap - 0.5, "the head lands in the gap, not on the country"
    assert not M._pt_in_box(L["end"], db, -6) and not M._pt_in_box(L["end"], sb, -6)
    assert L["start"][0] >= sb[2], "the stroke leaves from outside the source outline"
    length = 0.0
    for a, b in zip(L["pts"], L["pts"][1:]):
        length += math.hypot(b[0] - a[0], b[1] - a[1])
        assert not M._pt_in_box(a, sb, -1) and not M._pt_in_box(a, db, -1)
        assert M.ART_TOP <= a[1] <= M.ART_BOTTOM and 24 <= a[0] <= M.W - 24
    assert length >= 90, length


def test_link_draws_red_dashes_and_one_head():
    story = _demo()
    beats, total = _plan(story)
    b0 = beats[0]
    L = M.link_layout(b0)
    r = M.Renderer(story, beats, total)
    r.caps = None
    cam = M.Cam(*M.camera(beats, b0.num_end + 0.1, total))
    im = r.frame(b0.num_end + 0.1)
    a = np.asarray(im.convert("RGB")).astype(np.int16)
    x0, x1 = int(cam.X(L["start"][0])) + 4, int(cam.X(L["end"][0])) + 30
    y0, y1 = int(cam.Y(min(p[1] for p in L["pts"]))) - 20, int(cam.Y(max(p[1] for p in L["pts"]))) + 20
    win = a[max(0, y0):y1, max(0, x0):x1]
    red = (win[:, :, 0] > 170) & (win[:, :, 1] < 120) & (win[:, :, 2] < 130)
    assert red.sum() >= 150, red.sum()
    # the dashes leave paper between them: the stroke is not one solid line
    rows = red.any(0)
    gaps = sum(1 for k in range(1, len(rows)) if rows[k - 1] and not rows[k])
    assert gaps >= 3, gaps


def test_link_validation_refuses_what_it_should():
    base = json.loads(DEMO.read_text())
    cases = [
        (lambda s: s["beats"][1].update({"link_to": {"flag": "MX"}}), "link_to"),
        (lambda s: s["beats"][0].update({"link_to": {"flag": "MX"}}), "own country"),
        (lambda s: s["beats"][0].update({"link_to": {"flag": "ZZ"}}), "no silhouette"),
        (lambda s: s["beats"][0].update({"link_to": {"flag": "US",
                                                      "label": "THE UNITED STATES OF AMERICA"}}),
         "label"),
        (lambda s: s["beats"][0].update({"link_to": [{"flag": "US"}, {"flag": "CA"}]}),
         "more than one flow"),
        (lambda s: s["beats"][0].update({"link_to": {"flag": "US", "curve": 1.4}}), "curve"),
    ]
    for patch, needle in cases:
        bad = json.loads(json.dumps(base))
        patch(bad)
        try:
            M.validate_story(bad)
            assert False, needle
        except SystemExit as e:
            assert needle in str(e), (needle, str(e))


def test_gauge_maps_its_scale_and_the_needle_lands_on_the_point():
    beats, _ = _plan(_demo())
    bt = [b for b in beats if b.device == "arc_gauge"][0]
    L = M.gauge_layout(bt, 540)
    assert (L["lo"], L["hi"], L["value"]) == (0.0, 2500.0, 2000.0)
    assert abs(L["pt"](0, 100)[0] - 440) < 1e-6 and abs(L["pt"](0, 100)[1] - M.GAUGE_CY) < 1e-6
    assert abs(L["pt"](2500, 100)[0] - 640) < 1e-6
    assert abs(L["pt"](1250, 100)[1] - (M.GAUGE_CY - 100)) < 1e-6, "the middle of the scale is its top"
    majors = [t for t in L["ticks"] if t["major"]]
    assert len(majors) == 6 and len(L["ticks"]) == 26
    assert L["ticks"][-1]["v"] == 2500 and L["ticks"][-1]["major"]
    assert abs(bt.count_at(bt.num_end + 0.01) - 2000) < 1e-6
    v = bt.count_at(bt.num_end + 0.01)
    tip = L["pt"](v, L["r"] - 34)
    assert abs(math.hypot(tip[0] - 540, tip[1] - M.GAUGE_CY) - (M.GAUGE_R - 34)) < 1e-6
    dot = L["pt"](L["value"], L["r"])
    assert abs(math.hypot(dot[0] - 540, dot[1] - M.GAUGE_CY) - M.GAUGE_R) < 1e-6
    assert abs(math.degrees(math.atan2(dot[1] - M.GAUGE_CY, dot[0] - 540)) % 360 - L["angle"]) < 0.01
    assert L["box"][1] >= M.ART_TOP and L["box"][3] <= M.ART_BOTTOM
    for lab in L["labels"]:
        b = M.TEXT.box(lab["pt"], lab["text"], lab["size"], "ms", 0.0, "label")
        assert b[1] >= M.LABEL_BOTTOM, (lab["role"], b)
        assert b[0] >= 20 and b[2] <= M.W - 20, (lab["role"], b)


def test_gauge_validation_refuses_what_it_should():
    base = json.loads(DEMO.read_text())
    cases = [
        (lambda s: s["beats"][2].pop("gauge"), "gauge block"),
        (lambda s: s["beats"][2]["gauge"].update({"max": 1500}), "outside"),
        (lambda s: s["beats"][2]["gauge"].update({"min": 3000}), "max > min"),
        (lambda s: s["beats"][2]["gauge"].update({"major": 40, "minor": 10}), "major ticks"),
        (lambda s: s["beats"][2]["gauge"].update({"prev": 4000}), "prev"),
    ]
    for patch, needle in cases:
        bad = json.loads(json.dumps(base))
        patch(bad)
        try:
            M.validate_story(bad)
            assert False, needle
        except SystemExit as e:
            assert needle in str(e), (needle, str(e))


def test_trend_runs_left_to_right_and_ends_on_its_red_point():
    beats, _ = _plan(_demo())
    bt = [b for b in beats if b.device == "trend_line"][0]
    L = M.trend_layout(bt, 540)
    xs = [p[0] for p in L["points"]]
    ys = [p[1] for p in L["points"]]
    assert xs == sorted(xs) and xs[0] == 540 + M.TREND_DX0 and xs[-1] == 540 + M.TREND_DX1
    assert ys == sorted(ys, reverse=True), "a rising value is a falling y"
    assert abs(bt.count_at(bt.num_end + 0.01) - 3.6) < 1e-6
    assert L["end"] == (xs[-1], min(ys))
    half = M._poly_partial(L["points"], 0.5)
    assert 2 <= len(half) <= len(L["points"])
    assert math.hypot(half[-1][0] - xs[0], half[-1][1] - ys[0]) > 100
    sb = M.TEXT.box(L["start_pt"], L["start_text"], 30, "ls", 0.0, "value")
    assert M._box_poly_gap(sb, L["points"]) >= 6, "the start value sits on the line"
    assert sb[0] >= 20 and sb[3] <= M.ART_BOTTOM
    for tk in L["ticks"]:
        b = M.TEXT.box((tk["x"], M.TREND_AXIS_Y + M.TREND_LABEL_DY),
                       f"{int(round(tk['year']))}", 26, "ms", 3.0, "label")
        assert b[0] >= 20 and b[2] <= M.W - 20 and b[3] <= M.ART_BOTTOM, b


def test_trend_validation_refuses_what_it_should():
    base = json.loads(DEMO.read_text())
    cases = [
        (lambda s: s["beats"][3].pop("trend"), "trend block"),
        (lambda s: s["beats"][3]["trend"].update({"end": 2.0}), "trend ends at"),
        (lambda s: s["beats"][3]["trend"].update({"points": [[2001, 1], [2005, 2], [2003, 3]]}),
         "strictly increase"),
        (lambda s: s["beats"][3]["trend"].update(
            {"points": [[2000, 1], [2001, 1], [2002, 1], [2003, 1], [2004, 1], [2005, 1], [2006, 2]]}),
         "2-6"),
        (lambda s: s["beats"][3]["trend"].update({"max": 2.0}), "outside"),
    ]
    for patch, needle in cases:
        bad = json.loads(json.dumps(base))
        patch(bad)
        try:
            M.validate_story(bad)
            assert False, needle
        except SystemExit as e:
            assert needle in str(e), (needle, str(e))


def test_the_v3_story_carries_all_four_features_and_lays_out():
    story = _demo()
    devs = [M.beat_device(b) for b in story["beats"]]
    assert "arc_gauge" in devs and "trend_line" in devs
    assert any(b.get("link_to") for b in story["beats"])
    assert story["opening"]["hook"] is True
    beats, total = _plan(story)
    rep = M.layout_check(beats)
    assert rep["pass"], rep["fails"]
    for bt in beats:
        g = M.station_geometry(bt, M.Cam(*M.camera(beats, bt.num_end + 0.3, total)),
                               bt.num_end + 0.3)
        assert g.get("art") and g.get("number"), bt.device
        if bt.device == "arc_gauge":
            assert g["gauge"]["needle"] and g["gauge"]["dot"]
        if bt.device == "trend_line":
            assert g["trend"]["end"] and len(g["trend"]["years"]) == 5
        if bt.links:
            assert g["flow"]["end"] and g["destination"]


# ------------------------------------------------------------------ the five drawing devices
FIVE = Path(__file__).resolve().parent.parent / "episodes" / "hs_mr_5devices.json"
DRAW5 = ("xray_slice", "loupe_zoom", "block_stack", "branch_ripple", "tilt_balance")


def _five():
    return M.validate_story(M.load_story(FIVE))


def _beat_of(device, **kw):
    """A one-beat story body for a drawing device, so a geometry test does not need the episode."""
    base = {"say": "One two three four five six seven eight.", "device": device, "n": kw.pop("n", 10),
            "num_label": kw.pop("num_label", "10"), "sub_label": kw.pop("sub_label", "A LABEL")}
    base.update(kw)
    return base


def test_the_five_drawing_devices_are_registered_and_validated():
    assert set(DRAW5) <= set(M.DEVICES)
    story = _five()
    used = [M.beat_device(b) for b in story["beats"]]
    for d in DRAW5:
        assert d in used, d
    assert story["beats"][0]["device"] == "xray_slice" and story["opening"]["hook"] is True


def test_xray_cap_area_is_the_share_it_claims():
    """The cap is solved from its chord: (theta - sin theta) / 2pi = part / of."""
    for part, of in ((22, 100), (8, 100), (3, 40), (1, 9), (1, 2)):
        b = _beat_of("xray_slice", n=of, num_label="", dev={"part": part, "of": of})
        bt = _beat(b, 0.0, 3.0, _words(b["say"]))
        L = M.xray_layout(bt)
        theta = 2 * L["half"]
        area = (theta - math.sin(theta)) / (2 * math.pi)
        assert abs(area - part / of) < 0.01, (part, of, area)
        assert L["c"][1] - L["R"] >= M.ART_TOP, "the disc leaves the art band"
        assert L["c"][1] + L["R"] <= M.ART_BOTTOM
        assert L["box"][2] <= M.W - 16, "the lifted cap runs out of the frame"


def test_xray_validation_refuses_what_it_should():
    ok = {"say": "Eight in a hundred, cut out.", "device": "xray_slice", "n": 100,
          "num_label": "8%", "dev": {"part": 8, "of": 100}}
    M._validate_dev(0, ok, "xray_slice")
    for bad, needle in (
        ({**ok, "dev": {"part": 60, "of": 100}}, "half of of"),
        ({**ok, "dev": {"part": 8, "of": 1000}}, "one share"),
        ({**ok, "dev": {"part": 8, "of": 100, "shape": "bar"}}, "disc"),
    ):
        try:
            M._validate_dev(0, bad, "xray_slice")
            assert False, needle
        except SystemExit as e:
            assert needle in str(e), (needle, str(e))


def test_loupe_lens_finds_the_highlighted_seat_inside_the_band():
    for n, cols, idx, lr in ((100, 10, 63, 150), (100, 10, 3, 150), (64, 8, 13, 160),
                             (400, 20, 399, 96), (4, 2, 0, 170)):
        b = _beat_of("loupe_zoom", n=1, num_label="1%", dev={"field_n": n, "cols": cols,
                                                              "highlight_idx": idx,
                                                              "lens_r": lr})
        bt = _beat(b, 0.0, 4.0, _words(b["say"]))
        L = M.loupe_layout(bt)
        row, col = divmod(idx, cols)
        assert abs(L["hx"] - (L["x0"] + col * L["pitch"])) < 1e-6
        assert L["hy"] - L["lens_r"] >= M.LABEL_BOTTOM + 4, (idx, L["hy"] - L["lens_r"])
        assert L["hy"] + L["lens_r"] <= M.ART_BOTTOM - 4
        assert L["box"][0] >= 0 and L["box"][2] <= M.W


def test_loupe_validation_refuses_what_it_should():
    ok = {"say": "One in a hundred, found.", "device": "loupe_zoom", "n": 1,
          "num_label": "1%", "dev": {"field_n": 100, "highlight_idx": 4}}
    M._validate_dev(0, ok, "loupe_zoom")
    for bad, needle in (
        ({**ok, "dev": {"field_n": 3}}, "field_n"),
        ({**ok, "dev": {"field_n": 100, "cols": 40}}, "cols"),
        ({**ok, "dev": {"field_n": 100, "pitch": 90}}, "pitch"),
        ({**ok, "dev": {"field_n": 100, "highlight_idx": 100}}, "highlight_idx"),
        ({**ok, "dev": {"field_n": 100, "lens_r": 300}}, "lens_r"),
        ({**ok, "dev": {"field_n": 100, "field_shape": "square"}}, "field_shape"),
    ):
        try:
            M._validate_dev(0, bad, "loupe_zoom")
            assert False, needle
        except SystemExit as e:
            assert needle in str(e), (needle, str(e))


def test_the_stack_counts_its_own_floors():
    b = _beat_of("block_stack", n=10, num_label="10", dev={"floors": 10})
    bt = _beat(b, 0.0, 5.0, _words(b["say"]))
    span = bt.u1 - bt.u0
    seen = [bt.count_at(bt.u0 + (k / 50.0) * span) for k in range(51)]
    assert seen == sorted(seen), "the count never goes back down"
    assert seen[0] == 0 and seen[-1] == 10
    assert all(float(v).is_integer() for v in seen), "it counts floors, not a running average"
    assert bt.stack_landed(bt.u1) == 10
    L = M.stack_layout(bt)
    assert L["top"] >= M.ART_TOP
    tall = _beat(_beat_of("block_stack", n=12, num_label="12", dev={"floors": 12}), 0.0, 5.0, [])
    assert M.stack_layout(tall)["top"] >= M.ART_TOP
    for bad, needle in (
        (_beat_of("block_stack", n=10, num_label="10", dev={"floors": 9}), "one count"),
        (_beat_of("block_stack", n=20, num_label="20", dev={"floors": 20}), "2-12"),
    ):
        try:
            M._validate_dev(0, bad, "block_stack")
            assert False, needle
        except SystemExit as e:
            assert needle in str(e), (needle, str(e))


def test_the_branch_ends_on_branch_to_the_levels_nodes():
    for B, LV in ((2, 3), (3, 2), (3, 1), (2, 1), (4, 1)):
        nodes = B ** LV
        b = _beat_of("branch_ripple", n=nodes, num_label=str(nodes), dev={"branch": B, "levels": LV})
        bt = _beat(b, 0.0, 4.0, _words(b["say"]))
        L = M.branch_layout(bt)
        assert L["nodes"] == nodes
        assert len(L["levels"][LV]) == nodes
        assert L["box"][0] >= 0 and L["box"][2] <= M.W
        assert L["box"][3] <= M.ART_BOTTOM
    for bad, needle in (
        (_beat_of("branch_ripple", n=9, num_label="9", dev={"branch": 2, "levels": 3}), "node count"),
        (_beat_of("branch_ripple", n=6, num_label="6", dev={"branch": 5, "levels": 1}), "2-4"),
        (_beat_of("branch_ripple", n=81, num_label="81", dev={"branch": 3, "levels": 4}), "1-3"),
    ):
        try:
            M._validate_dev(0, bad, "branch_ripple")
            assert False, needle
        except SystemExit as e:
            assert needle in str(e), (needle, str(e))


def test_the_beam_answers_the_heavier_side():
    prev = 0.0
    for lv, rv in ((1, 2), (1, 12), (1, 100)):
        b = _beat_of("tilt_balance", n=int(rv), num_label=str(int(rv)),
                     dev={"left_val": lv, "right_val": rv})
        bt = _beat(b, 0.0, 4.0, _words(b["say"]))
        L = M.tilt_layout(bt)
        assert L["right"][1] > L["left"][1], "the heavier pan rides lower"
        assert abs(L["deg"]) <= M.TILT_MAX_D + 1e-6
        assert L["deg"] > prev, "a heavier weight tilts further"
        prev = L["deg"]
        assert L["box"][0] >= 0 and L["box"][2] <= M.W and L["box"][3] <= M.ART_BOTTOM
    for bad, needle in (
        (_beat_of("tilt_balance", n=12, num_label="12", dev={"left_val": 5, "right_val": 5}), "1.2x"),
        (_beat_of("tilt_balance", n=12, num_label="12", dev={"left_val": 0, "right_val": 12}), "0.1"),
    ):
        try:
            M._validate_dev(0, bad, "tilt_balance")
            assert False, needle
        except SystemExit as e:
            assert needle in str(e), (needle, str(e))


def test_the_dev_clock_is_the_sentence_not_the_pads():
    story = _five()
    beats, _ = _plan(story)
    for bt in beats:
        if not bt.dev:
            continue
        assert bt.u0 <= bt.a and bt.u1 <= bt.b + 1e-6, bt.device
        if bt.hook:
            assert bt.dev_u(0.0) == 1.0, "the hook's drawing is already complete at 0.00 s"
        else:
            assert bt.dev_u(bt.u0) == 0.0
            assert bt.dev_u(bt.u1 + 0.5) == 1.0


def test_the_five_device_story_lays_out_and_declares_its_geometry():
    story = _five()
    beats, total = _plan(story)
    rep = M.layout_check(beats)
    assert rep["pass"], rep["fails"]
    got = {r["device"] for r in rep["stations"]}
    assert set(DRAW5) <= got, got
    for bt in beats:
        t = bt.num_end + 0.30
        g = M.station_geometry(bt, M.Cam(*M.camera(beats, t, total)), t)
        assert g.get("art") and len(g["art"]) == 4, bt.device
        if bt.device in DRAW5:
            assert g.get("number"), bt.device
            assert g["art"][0] >= 0 and g["art"][2] <= M.W, bt.device
            L = M._dev_layout(bt)
            assert L["box"][1] >= M.LABEL_BOTTOM and L["box"][3] <= M.ART_BOTTOM + 2, bt.device
            if bt.sub_label:
                assert g.get("label") and g["label"]["box"][1] >= 0
    devices = {bt.device: g for bt in beats for g in [M.station_geometry(
        bt, M.Cam(bt.x, 960, 1.0), bt.num_end + 0.3)]}
    assert devices["loupe_zoom"]["lens"]["r"] >= M.LOUPE_LENS[0]
    assert devices["block_stack"]["stack"]["of"] == 5
    assert devices["branch_ripple"]["branch"]["nodes"] == 8
    assert abs(devices["tilt_balance"]["tilt"]["deg"]) <= M.TILT_MAX_D


def test_each_drawing_device_puts_ink_where_it_says():
    """The declared art box carries a drawing and the number is where the log says it is."""
    story = _five()
    beats, total = _plan(story)
    r = M.Renderer(story, beats, total)
    r.caps = None
    for bt in beats:
        if not bt.dev:
            continue
        t = bt.u0 + 0.94 * (bt.u1 - bt.u0)
        cam = M.Cam(*M.camera(beats, t, total))
        g = M.station_geometry(bt, cam, t)
        im = r.frame(t)
        a = np.asarray(im.convert("RGB")).astype(np.int16)
        assert g.get("art"), bt.device
        art = M._ink_in(a, g["art"])
        assert art >= 0.012, (bt.device, art)
        if bt.device != "block_stack" or bt.stack_landed(t) > 0:
            assert M._ink_in(a, g["number"]) >= 0.03, (bt.device, "the number is missing")


def test_a_value_named_late_is_measured_after_it_lands():
    """A gauge or a trend is measured once its red point / ink line exists, not at a midpoint a
    late-spoken number has not reached yet."""
    late = {"say": "But a new line still takes five years at best, fifteen at worst.",
            "device": "arc_gauge", "n": 15, "num_label": "15 YRS", "sub_label": "TO BUILD",
            "gauge": {"min": 0, "max": 20, "prev": 5}}
    w = _words(late["say"])
    bt = M.Beat(0, late, 0.0, len(w) / 3.3 + 0.4, w, None)
    t1, t2 = M.geo_sample_times(bt, None)
    assert bt.num_end > 0.55 * (t2 - bt.arrive), "the number lands late in this line"
    assert t1 >= bt.num_end + 0.19, (t1, bt.num_end)
    assert t1 < t2
    early = dict(late, say="Fifteen years at worst, five at best, for one new line.",
                 num_label="15 YRS")
    w2 = _words(early["say"])
    bt2 = M.Beat(0, early, 0.0, len(w2) / 3.3 + 0.4, w2, None)
    t1b, _ = M.geo_sample_times(bt2, None)
    assert t1b >= bt2.arrive + 0.34, "an early number keeps the station measured mid-line"


def test_a_dev_block_on_a_non_drawing_device_is_refused():
    story = json.loads(FIVE.read_text())
    bad = json.loads(json.dumps(story))
    bad["beats"][5]["dev"] = {"part": 1}
    try:
        M.validate_story(bad)
        assert False
    except SystemExit as e:
        assert ".dev belongs" in str(e), str(e)


# ------------------------------------------------------------------ year_span
EP03 = Path(__file__).resolve().parent.parent / "episodes" / "hs_mr_ep03.json"


def _ep03():
    return M.validate_story(M.load_story(EP03))


def test_year_span_is_a_ruler_whose_spans_keep_their_real_length():
    """A period is read as a length, not as a needle on a dial: every interval on one ruler, at
    the ratio the numbers themselves have."""
    beats, total = _plan(_ep03())
    bt = [b for b in beats if b.device == "year_span"][0]
    L = M.span_layout(bt, 540)
    assert (L["lo"], L["hi"]) == (0.0, 15.0)
    assert L["x1"] > L["x0"]
    key = [r for r in L["rows"] if r["key"]][0]
    other = [r for r in L["rows"] if not r["key"]][0]
    assert (key["from"], key["to"]) == (5.0, 15.0) and (other["from"], other["to"]) == (1.0, 3.0)
    # the same scale for every row: a 10-year span is 5x the 2-year one on the page
    assert abs((key["x1"] - key["x0"]) / (other["x1"] - other["x0"]) - 5.0) < 1e-6
    assert abs(L["X"](0) - L["x0"]) < 1e-9 and abs(L["X"](15) - L["x1"]) < 1e-9
    assert len(L["ticks"]) == 16 and [t["v"] for t in L["ties" if False else "labels"]] == [0, 5, 10, 15]
    assert L["box"][1] >= M.ART_TOP and L["box"][3] <= M.ART_BOTTOM
    # the number counts 5 -> 15 and lands on the word that says fifteen
    assert bt.v_start == 5.0 and abs(bt.count_at(bt.num_end + 0.01) - 15.0) < 1e-6
    assert bt.count_at(bt.num_end - 1.0) < 15.0
    for lab in L["labels"]:
        b = M.TEXT.box((lab["x"], L["ay"] + M.SPAN_LABEL_DY), lab["text"], 26, "ms", 3.0,
                       "label")
        assert b[0] >= 20 and b[2] <= M.W - 20 and b[3] <= M.ART_BOTTOM, (lab, b)


def test_year_span_lays_out_and_declares_what_it_draws():
    beats, total = _plan(_ep03())
    rep = M.layout_check(beats)
    assert rep["pass"], rep["fails"]
    bt = [b for b in beats if b.device == "year_span"][0]
    g = M.station_geometry(bt, M.Cam(*M.camera(beats, bt.num_end + 0.30, total)), bt.num_end + 0.30)
    assert g.get("art") and len(g["art"]) == 4
    sp = g["span"]
    assert sp["ticks"] == 16 and sp["value"] == 15.0 and abs(sp["now"] - 15.0) < 1e-6
    assert sp["cap"] and sp["axis"][1][0] > sp["axis"][0][0]
    key = [r for r in sp["rows"] if r["key"]][0]
    assert abs(key["w_now"] - key["w_px"]) < 1.0, "the key span is drawn to its end"


def test_year_span_validation_refuses_what_it_should():
    base = json.loads(EP03.read_text())
    i = [k for k, b in enumerate(base["beats"]) if b.get("device") == "year_span"][0]
    cases = [
        (lambda s: s["beats"][i].pop("span"), "span block"),
        (lambda s: s["beats"][i]["span"].update({"max": 0, "min": 15}), "max > min"),
        (lambda s: s["beats"][i]["span"].update({"rows": [{"label": "A", "from": 5, "to": 15}]}),
         "compares 2-3"),
        (lambda s: s["beats"][i]["span"]["rows"][0].update({"to": 14}), "exactly one interval"),
        (lambda s: s["beats"][i]["span"]["rows"][1].update({"from": 7, "to": 3}), "before it starts"),
        (lambda s: s["beats"][i]["span"]["rows"][1].update({"from": -2, "to": 3}), "outside the ruler"),
        (lambda s: s["beats"][i]["span"].update({"minor": 0.5}), "one ruler"),
        (lambda s: s["beats"][i].update({"device": "hbar_compare"}), "belongs to year_span"),
    ]
    for patch, needle in cases:
        bad = json.loads(json.dumps(base))
        patch(bad)
        try:
            M.validate_story(bad)
            assert False, needle
        except SystemExit as e:
            assert needle in str(e), (needle, str(e))


# ------------------------------------------------------------------ the clock the owner asked for
def test_a_drawing_is_finished_before_the_beat_ends():
    """Post-finish hold: dev_u = 1.0 at least HOLD_TAIL before the beat ends, and it stays 1.0
    (the finished drawing is read, not cut mid-stroke by the next pan)."""
    beats, _ = _plan(_five())
    devs = [b for b in beats if b.dev]
    assert devs
    for bt in devs:
        assert bt.b - bt.u1 >= M.HOLD_TAIL - 1e-6, (bt.device, bt.b - bt.u1)
        assert abs(bt.dev_u(bt.u1) - 1.0) < 1e-9, bt.device
        assert bt.dev_u(bt.b - 0.01) == 1.0, bt.device
        assert bt.u1 - bt.u0 >= 0.4, bt.device


def test_the_pen_is_already_on_the_sheet_when_the_camera_lands():
    """No bare paper at t_rel = 0: the pen starts ENTRY_LEAD before the landing and a head start
    of the sentence's drawing is on paper when the station is framed."""
    beats, _ = _plan(_five())
    for bt in beats:
        if not bt.dev or bt.i == 0:
            continue
        assert bt.u0 <= bt.arrive - M.ENTRY_LEAD + 1e-6, (bt.device, bt.u0, bt.arrive)
        assert bt.dev_u(bt.arrive) >= M.ENTRY_SHARE * 0.70, (bt.device, bt.dev_u(bt.arrive))
        # the head start never outruns the sentence for long: the pen's own clock takes over
        assert bt.dev_u(bt.u1) == 1.0 and bt.entry_u(bt.u1) <= M.ENTRY_SHARE + 1e-9


def test_the_number_is_never_cut_off_by_the_next_station():
    """`read_hold_needs` measures the air each number still needs, and the build gives it to the
    line before re-planning, so a late number is read for READ_HOLD before the pan."""
    story = _ep03()
    beats, _ = _plan(story)
    need = M.read_hold_needs(beats)
    assert len(need) == len(beats) and all(v >= 0 for v in need)
    late = {"say": "None of it is tall: a person two metres, a block thirty six, the pylon forty two.",
            "device": "grid_100", "n": 42, "highlight": 42, "num_label": "42 M"}
    first = {"say": "The highest voltage America runs starts as a pin on a map today.",
             "device": "grid_100", "n": 76, "highlight": 76, "num_label": "76%"}
    w0 = _words(first["say"])
    b0 = M.Beat(0, first, 0.0, w0[-1]["e"] + 0.40, w0, None)
    w = _words(late["say"], b0.b)
    bt = M.Beat(1, late, b0.b, b0.b + (len(w) / 3.3) - 0.25, w, b0)
    assert M.read_hold_needs([b0, bt])[1] > 0.2, "a number on the last word needs the air"
    # plan_notes says so out loud in the build log
    assert any("before the beat ends" in n for n in M.plan_notes([b0, bt]))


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
