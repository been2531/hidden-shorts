"""engine.thumbnail: the four compositions, and the rules a feed enforces.

The stills are pictures, so the tests check what can be measured: the frame size,
the words actually set on it and the size they were set at, the contrast under
them read from the pixels behind them, that a spec without a style still takes the
old film-frame path, and that a still is the subject plus one claim - no wordmark,
no value chip, no unit caption.
"""
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

HERE = Path(__file__).resolve().parent.parent          # longform/
sys.path.insert(0, str(HERE))

from engine import thumbnail as TH  # noqa: E402

SERIES = {"years": [1990, 2000, 2010, 2024],
          "series": [{"name": "JPN", "values": [1.5, 1.4, 1.3, 1.1]},
                     {"name": "KOR", "values": [1.6, 1.4, 1.1, 0.75]}],
          "title": [{"text": "Fertility"}]}

PLANS = {
    "split_vs": {"episode": {"data": {
        "thumbnail_hook": "SAME CRASH. 4.6× RICHER.",
        "thumbnail_style": {
            "layout": "split_vs", "ground": "paper", "accent": "#AE2B22",
            "sides": [{"code": "IRL", "flag": "ie"}, {"code": "GRC", "flag": "gr"}],
            "lines": ["SAME CRASH.", "4.6× RICHER."], "accent_line": 1}}}},
    "cliff_chart": {"episode": {"data": {
        "thumbnail_hook": "KOREA PASSED JAPAN. THEN WHAT?",
        "thumbnail_style": {
            "layout": "cliff_chart", "ground": "night", "accent": "#FF4B3E",
            "series": ["KOR"], "series_scene": "chart", "series_match": "fertility",
            "lines": ["KOREA PASSED JAPAN.", "THEN WHAT?"], "accent_line": 1,
            "end_value": "0.75"}}},
        "scenes": [{"scene": "chart", "params": {"panels": [SERIES]}}]},
    "hero_icon": {"episode": {"data": {
        "thumbnail_hook": "URANIUM VS WEATHER.",
        "thumbnail_style": {
            "layout": "hero_icon", "hero": "reactor_vs_turbine",
            "accent": "#FFC53D", "accent2": "#9FD3F0", "baseline": 0.66,
            "lines": ["URANIUM", {"t": "VS WEATHER.", "c": "accent2"}]}}}},
    "map_spotlight": {"episode": {"data": {
        "thumbnail_hook": "MALAYSIA THREW SINGAPORE OUT.",
        "thumbnail_style": {
            "layout": "map_spotlight", "ground": "night", "accent": "#FFC53D",
            "sea": "#062430", "land": "#E2D5BA",
            "map_box": [0, 0, 1280, 470],
            "panels": [{"window": [99.5, -2.5, 120.5, 8.0], "codes": ["MYS"],
                        "markers": [{"lon": 103.82, "lat": 1.35, "ring": True}]}],
            "stat": {"big": "8×", "xy": [770, 22]},
            "lines": ["MALAYSIA THREW", "SINGAPORE OUT."], "accent_line": 1}}}},
}


@pytest.mark.parametrize("layout", list(PLANS))
def test_every_layout_writes_a_1280x720_still_the_feed_can_read(layout, tmp_path):
    """The size YouTube takes, and type that clears 4.5:1 on the ground behind it."""
    got = TH.compose(PLANS[layout], tmp_path / f"{layout}.png")
    with Image.open(got["path"]) as im:
        assert im.size == (1280, 720)
    assert got["layout"] == layout
    assert got["title_px"] >= 88, got             # 22 px in a 320 px feed
    assert got["text_contrast"] >= 4.5, got
    assert got["kb"] <= 2000


@pytest.mark.parametrize("layout", list(PLANS))
def test_a_still_is_the_subject_and_one_claim(layout, tmp_path):
    """Nothing else is set on it: the lines in the spec are the lines on the still."""
    got = TH.compose(PLANS[layout], tmp_path / f"{layout}.png")
    st = TH.style_of(PLANS[layout])
    assert got["title"] == [l["t"] for l in TH.title_lines(st, PLANS[layout])]


def test_there_is_no_wordmark_and_no_value_chip_left():
    """The clutter the feed complains about is gone from the module, not just the specs."""
    for gone in ("wordmark", "chip", "arrow_down", "draw_spaced"):
        assert not hasattr(TH, gone), gone


def test_the_title_is_the_spec_title_not_the_hook(tmp_path):
    got = TH.compose(PLANS["split_vs"], tmp_path / "s.png")
    assert got["title"] == ["SAME CRASH.", "4.6× RICHER."]


def test_a_spec_without_a_title_falls_back_to_its_hook(tmp_path):
    plan = json.loads(json.dumps(PLANS["cliff_chart"]))
    del plan["episode"]["data"]["thumbnail_style"]["lines"]
    got = TH.compose(plan, tmp_path / "c.png")
    assert got["title"] == ["KOREA PASSED JAPAN.", "THEN WHAT?"]


def test_the_ground_comes_from_the_spec(tmp_path):
    def corner_lum(path):
        with Image.open(path) as im:
            return sum(im.convert("L").getpixel((5, 5)) for _ in (0,)) / 1
    paper = TH.compose(PLANS["split_vs"], tmp_path / "s.png")
    assert corner_lum(paper["path"]) > 180, "paper is a light field"
    night = TH.compose(PLANS["hero_icon"], tmp_path / "h.png")
    assert corner_lum(night["path"]) < 80, "the hero panel is a dark field"


def test_a_flag_is_a_locked_input(tmp_path, monkeypatch):
    """A flag that no longer hashes to its pinned value is an error, never a substitute."""
    assert TH.flag_img("ie").size[0] > 0
    monkeypatch.setattr(TH, "_LOCKED", {"flag_ie": {"sha256": "0" * 64}})
    monkeypatch.setattr(TH, "_FLAGS", {})
    with pytest.raises(ValueError, match="sha256"):
        TH.flag_img("ie")


def test_every_flag_on_disk_is_pinned_in_the_asset_lock():
    lock = json.loads((HERE / "assets.lock.json").read_text())["assets"]
    flags = sorted(p.stem for p in (HERE / "data" / "flags").glob("*.png"))
    assert flags, "no flags shipped"
    assert all(f"flag_{f}" in lock for f in flags)
    assert "geo_50m" in lock and (HERE / "data" / "geo" / lock["geo_50m"]["file"].split("/")[-1]).is_file()


def test_a_silhouette_is_the_specs_country_from_natural_earth():
    from engine import thumbgeo as GEO
    assert len(GEO.land("IRL")) == 1
    # Greece keeps its two big islands and drops the islets that read as paint specks
    assert 2 <= len(GEO.land("GRC", hard_min=0.02)) <= 4
    assert "GRC" not in json.dumps(GEO.land("IRL"))


def test_a_chart_without_its_series_is_an_error_not_a_guess(tmp_path):
    plan = {"episode": {"data": {"thumbnail_style": {"layout": "cliff_chart", "series": ["JPN", "KOR"]}}}}
    with pytest.raises(ValueError):
        TH.compose(plan, tmp_path / "x.png")


def test_a_chart_reads_the_built_plans_cuts_too(tmp_path):
    """A run composes from build/<id>/plan.json, where the panels sit under cuts."""
    plan = {"episode": {"data": PLANS["cliff_chart"]["episode"]["data"]},
            "cuts": [{"id": "C0", "scene": "open", "params": {}},
                     {"id": "C6", "scene": "chart", "params": {"panels": [SERIES]}}]}
    got = TH.compose(plan, tmp_path / "p.png")
    assert got["layout"] == "cliff_chart" and got["title_px"] >= 88


def test_a_chart_refuses_an_ambiguous_series(tmp_path):
    other = json.loads(json.dumps(SERIES))
    other["title"] = [{"text": "Over 65"}]
    plan = json.loads(json.dumps(PLANS["cliff_chart"]))
    plan["scenes"][0]["params"]["panels"].append(other)
    del plan["episode"]["data"]["thumbnail_style"]["series_match"]
    with pytest.raises(ValueError):
        TH.compose(plan, tmp_path / "x.png")


def test_a_style_that_is_not_one_of_the_four_is_refused():
    with pytest.raises(ValueError):
        TH.style_of({"episode": {"data": {"thumbnail_style": {"layout": "bars"}}}})


def test_no_style_keeps_the_old_film_frame_path():
    """Every spec that shipped before this change still gets a still, from the film."""
    assert TH.style_of({"episode": {"data": {"thumbnail_hook": "A B."}}}) is None
    assert TH.style_of({"episode": {"data": {"thumbnail_style": "map_spotlight"}}})["layout"] == "map_spotlight"


def test_the_week_fits_one_feed_sheet(tmp_path):
    entries = []
    for layout, plan in PLANS.items():
        entries.append((TH.compose(plan, tmp_path / f"{layout}.png")["path"], layout))
    sheet = TH.build_sheet(entries, tmp_path / "sheet.png", size=320, cols=4)
    with Image.open(sheet) as im:
        assert im.width >= 4 * 320 and im.height >= 180


def test_the_seven_episode_specs_all_carry_a_composition(tmp_path):
    """The week this was built for: every long-form spec names a layout and its claim."""
    specs = sorted((HERE / "episodes").glob("hidden_systems_*_90s.json"))
    assert len(specs) == 7
    grounds = set()
    for p in specs:
        doc = json.loads(p.read_text())
        plan = {"episode": {"data": doc["data"]}, "scenes": doc["scenes"]}
        st = TH.style_of(plan)
        assert st and st["layout"] in TH.STYLES, p.name
        assert TH.title_lines(st, plan), p.name
        got = TH.compose(plan, tmp_path / f"{doc['id']}.png")
        assert got["text_contrast"] >= 4.5, (p.name, got)
        assert got["title_px"] >= 88, (p.name, got)
        grounds.add((st["layout"], TH.ground_of(st)))
    assert len(grounds) >= 5, "seven stills must not look like one still"
    assert {g for _, g in grounds} == {"paper", "night"}, "the week uses both grounds"
