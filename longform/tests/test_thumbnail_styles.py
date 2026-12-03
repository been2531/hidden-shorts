"""engine.thumbnail: six compositions, and the rules a 320x180 feed enforces.

The stills are pictures, so the tests check what can be measured: the frame size,
the words actually set on it and the size they were set at, the contrast under
them, how much of the frame is ink at all, and that nothing on the still had to be
downloaded.  A spec without a style still takes the old film-frame path.
"""
import json
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent.parent          # longform/
sys.path.insert(0, str(HERE))

from engine import thumbnail as TH  # noqa: E402

SERIES = {"title": [{"text": "Fertility"}], "years": [1980, 2000, 2024],
          "series": [{"name": "JPN", "values": [1.8, 1.3, 1.1]},
                     {"name": "KOR", "values": [2.8, 1.5, 0.7]}]}

PLANS = {
    "bars": {"episode": {"data": {
        "thumbnail_hook": "URANIUM VS WEATHER.",
        "thumbnail_style": {"layout": "bars", "ground": "paper", "accent": "#F5C542",
                            "title": ["URANIUM", "VS WEATHER."],
                            "bars": [{"v": 70, "label": "70%"}, {"v": 0, "label": "0%"}]}}}},
    "number": {"episode": {"data": {
        "thumbnail_hook": "SAME CRASH. 4.6× RICHER.",
        "thumbnail_style": {"layout": "number", "ground": "dark", "accent": "#D97757",
                            "title": ["SAME CRASH.", "ONE GOT RICHER."], "value": "4.6×"}}}},
    "pair": {"episode": {"data": {
        "thumbnail_hook": "SAME OIL. ONE SAVED IT.",
        "thumbnail_style": {"layout": "pair", "ground": "paper", "accent": "#D97757",
                            "title": ["SAME OIL.", "ONE SAVED IT."],
                            "big": "$2T", "small": "$4K"}}}},
    "areas": {"episode": {"data": {
        "thumbnail_hook": "22× SMALLER. 4× THE CROP.",
        "thumbnail_style": {"layout": "areas", "ground": "dark", "accent": "#1F7A5A",
                            "title": ["22× SMALLER.", "4× THE CROP."], "ratio": 22}}}},
    "line": {"episode": {"data": {
        "thumbnail_hook": "KOREA PASSED JAPAN.",
        "thumbnail_style": {"layout": "line", "ground": "paper", "accent": "#5E6AD2",
                            "title": ["KOREA", "PASSED JAPAN."],
                            "series": {"name": "KOR", "match": "FERTILITY"}, "end": "0.75"}}},
        "scenes": [{"scene": "chart", "params": {"panels": [SERIES]}}]},
    "canal": {"episode": {"data": {
        "thumbnail_hook": "TWO CANALS. ONE NEEDS RAIN.",
        "thumbnail_style": {"layout": "canal", "ground": "paper", "accent": "#1F7A5A",
                            "title": ["TWO CANALS.", "ONE NEEDS RAIN."], "lift": "26 m"}}}},
}


@pytest.mark.parametrize("layout", list(PLANS))
def test_every_layout_writes_a_1280x720_still_the_feed_can_read(layout, tmp_path):
    """The size YouTube takes, type that clears 4.5:1, and a title that stays big."""
    got = TH.compose(PLANS[layout], tmp_path / f"{layout}.png")
    im = Image.open(got["path"])
    assert im.size == (1280, 720)
    assert got["layout"] == layout
    assert got["title_px"] >= TH.TITLE_MIN, got            # 22 px in a 320 px feed
    assert got["text_contrast"] >= 4.5, got
    assert got["kb"] <= 2000


@pytest.mark.parametrize("layout", list(PLANS))
def test_a_still_is_two_elements_and_keeps_its_whitespace(layout, tmp_path):
    """The brief in one number: art plus one title, and the rest of the frame empty."""
    got = TH.compose(PLANS[layout], tmp_path / f"{layout}.png")
    assert got["elements"] == 2
    assert got["ink"] <= 0.30, got                          # a crowded still fails here


@pytest.mark.parametrize("layout", list(PLANS))
def test_nothing_is_drawn_into_the_margin(layout, tmp_path):
    """M = 88 px on all four sides, and the title's floor at 656."""
    got = TH.compose(PLANS[layout], tmp_path / f"{layout}.png")
    im = Image.open(got["path"]).convert("RGB")
    st = TH.style_of(PLANS[layout])
    ground = TH.ground_of(st)
    diff = ImageChops.difference(im, Image.new("RGB", im.size, ground)).convert("L")
    box = diff.point(lambda v: 255 if v > 12 else 0).getbbox()
    assert box, "nothing was drawn"
    x0, y0, x1, y1 = box
    assert x0 >= TH.M - 4 and y0 >= TH.M - 4, box
    assert x1 <= 1280 - TH.M + 4 and y1 <= TH.TITLE_FLOOR + 4, box


def test_the_title_is_the_spec_title_not_the_hook(tmp_path):
    got = TH.compose(PLANS["number"], tmp_path / "n.png")
    assert got["title"] == ["SAME CRASH.", "ONE GOT RICHER."]


def test_a_spec_without_a_title_falls_back_to_its_hook(tmp_path):
    plan = json.loads(json.dumps(PLANS["number"]))
    del plan["episode"]["data"]["thumbnail_style"]["title"]
    got = TH.compose(plan, tmp_path / "n.png")
    assert got["title"] == ["SAME CRASH.", "4.6× RICHER."]


def test_the_ground_and_the_accent_come_from_the_spec(tmp_path):
    """paper + amber fills a bar amber; dark + terracotta sets the numeral in terracotta."""
    got = TH.compose(PLANS["bars"], tmp_path / "b.png")
    im = Image.open(got["path"]).convert("RGB")
    assert im.getpixel((5, 5)) == TH.PALETTE["paper"]
    got = TH.compose(PLANS["number"], tmp_path / "n.png")
    im = Image.open(got["path"]).convert("RGB")
    assert im.getpixel((5, 5)) == TH.PALETTE["obsidian"]


def test_an_accent_too_dark_for_paper_goes_back_to_ink(tmp_path):
    """Amber on paper is 1.3:1 - the claim is charcoal, the colour stays in the bar."""
    plan = json.loads(json.dumps(PLANS["bars"]))
    got = TH.compose(plan, tmp_path / "b.png")
    assert got["text_contrast"] >= 4.5
    im = Image.open(got["path"]).convert("RGB")
    # the title's second line is the accent line in the spec, and it is not amber
    counts = im.crop((88, 520, 700, 650)).getcolors(maxcolors=612 * 130) or []
    assert not any(col == TH.PALETTE["amber"] for _, col in counts)


def test_a_line_reads_the_films_own_series_and_refuses_an_ambiguous_one(tmp_path):
    got = TH.compose(PLANS["line"], tmp_path / "l.png")
    assert got["hero"]["points"] == 3
    # the same column in two panels, and the spec does not say which one
    other = json.loads(json.dumps(SERIES))
    other["title"] = [{"text": "Over 65"}]
    plan = json.loads(json.dumps(PLANS["line"]))
    plan["scenes"][0]["params"]["panels"].append(other)
    del plan["episode"]["data"]["thumbnail_style"]["series"]["match"]
    with pytest.raises(ValueError):
        TH.compose(plan, tmp_path / "x.png")


def test_a_line_without_its_series_is_an_error_not_a_guess(tmp_path):
    plan = {"episode": {"data": {"thumbnail_style": {"layout": "line",
                                                    "series": {"name": "KOR"}}}}}
    with pytest.raises(ValueError):
        TH.compose(plan, tmp_path / "x.png")


def test_a_style_that_is_not_one_of_the_six_is_refused():
    with pytest.raises(ValueError):
        TH.style_of({"episode": {"data": {"thumbnail_style": {"layout": "polymatter"}}}})


def test_no_style_keeps_the_old_film_frame_path():
    """Every spec that shipped before this change still gets a still, from the film."""
    assert TH.style_of({"episode": {"data": {"thumbnail_hook": "A B."}}}) is None
    assert TH.style_of({"episode": {"data": {"thumbnail_style": "canal"}}})["layout"] == "canal"


def test_the_engine_needs_no_downloaded_asset():
    """A new episode is a spec: no flag PNGs, no Natural Earth, no projector module."""
    assert not (HERE / "data" / "flags").exists()
    assert not (HERE / "data" / "geo").exists()
    assert not (HERE / "engine" / "thumbgeo.py").exists()
    lock = json.loads((HERE / "assets.lock.json").read_text())
    assert not [k for k in (lock.get("assets") or {}) if k.startswith(("flag_", "geo_"))]


def test_the_week_fits_one_feed_sheet(tmp_path):
    entries = []
    for layout, plan in PLANS.items():
        entries.append((TH.compose(plan, tmp_path / f"{layout}.png")["path"], layout))
    sheet = TH.build_sheet(entries, tmp_path / "sheet.png", size=320, cols=4)
    im = Image.open(sheet)
    assert im.width >= 4 * 320 and im.height >= 180


def test_the_seven_episode_specs_all_carry_a_composition(tmp_path):
    """The week this was built for: every long-form spec names a layout, a ground, a title."""
    specs = sorted((HERE / "episodes").glob("hidden_systems_*_90s.json"))
    assert len(specs) == 7
    grounds = set()
    for p in specs:
        doc = json.loads(p.read_text())
        st = TH.style_of({"episode": {"data": doc["data"]}})
        assert st and st["layout"] in TH.STYLES, p.name
        assert TH.title_lines(st, {"episode": {"data": doc["data"]}}), p.name
        grounds.add((st.get("ground", "paper"), st.get("accent")))
        got = TH.compose({"episode": {"data": doc["data"]}, "scenes": doc["scenes"]},
                         tmp_path / f"{doc['id']}.png")
        assert got["text_contrast"] >= 4.5, (p.name, got)
    assert len(grounds) == 7, "seven stills must not share one tone"
