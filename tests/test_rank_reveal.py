#!/usr/bin/env python3
"""H2 rank_reveal: the table validates, every episode paints a legal frame, the clock is honest.

No network and no ffmpeg here: these are the checks that can fail from a bad JSON or a layout
change, which is what the CI pytest step is for. The rendered file itself is graded by
amp.qa (14 checks) + nfmt.style_qc inside `nfmt.build`, and by tools/rank_stills.py for the eyes.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from nfmt import build as B  # noqa: E402
from nfmt import config  # noqa: E402
from nfmt.formats import rank_reveal as R  # noqa: E402

EPISODES = ("hs_h2_gdp2075", "hs_h2_pop2050", "hs_h2_milex2024")


def meta(ep):
    return json.loads((config.REPO2 / "publish" / f"{ep}.json").read_text(encoding="utf-8"))


def test_the_format_is_registered():
    assert "rank_reveal" in B.registry()
    name, episode, m = B.resolve_target("hs_h2_gdp2075")
    assert (name, episode) == ("rank_reveal", "hs_h2_gdp2075")
    assert m["spec"]["rows"], "the episode file must carry its table"


def test_a_fixed_format_episode_is_not_handed_a_spec():
    """The six fixed-format shorts carry their story in the class. `nfmt.build` used to pass every
    episode's meta through, so `hs_f1_paper_diagram` died on "this format does not take a spec" —
    the PR's own sample-episode job caught it, this test keeps it caught."""
    for ep in ("hs_f1_paper_diagram", "hs_f3_minimal_icon"):
        name, episode, m = B.resolve_target(ep)
        spec = m if (m or {}).get("spec") else None
        assert spec is None
        assert B.make(name, spec) is not None


def test_a_plain_format_name_still_builds_the_default_episode():
    fmt = B.make("rank_reveal")
    assert fmt.episode_id == R.DEFAULT_EPISODE
    assert len(fmt.scenes) == fmt.n + 2, "poster + ten entries + outro"


@pytest.mark.parametrize("ep", EPISODES)
def test_every_publish_episode_validates_and_paints(ep):
    """The whole drawing path runs in a checkout with no TTS and no ffmpeg: one poster frame and
    one entry frame, at the size the channel ships."""
    fmt = R.RankReveal().load_spec(meta(ep))
    assert fmt.n == 10
    assert fmt.still(1.0).size == (1080, 1920)          # the poster
    assert fmt.still(6.2).size == (1080, 1920)          # a mid-countdown entry
    assert fmt.still(fmt.still(0).size and 31.0).size == (1080, 1920)   # the recap


@pytest.mark.parametrize("ep", EPISODES)
def test_the_printed_number_is_the_number_the_table_shows(ep):
    """The count-up endpoint must be exactly the printed display — otherwise a row that rounds
    (217.4893 -> 218) would end on one value and appear in the recap as another."""
    fmt = R.RankReveal().load_spec(meta(ep))
    for row in fmt.rows:
        assert fmt.value_str(row, 1.0) == str(row["display"]), row


@pytest.mark.parametrize("ep", EPISODES)
def test_no_text_box_crosses_another_or_leaves_the_column(ep):
    fmt = R.RankReveal().load_spec(meta(ep))
    windows = [[0.0, 2.2]] + [[2.2 + i * 2.4, 4.6 + i * 2.4] for i in range(fmt.n)]
    windows.append([2.2 + fmt.n * 2.4, 6.8 + fmt.n * 2.4])
    r = R.Renderer(fmt, R.RailCaptions([], windows[-1][1]), fmt.clock(windows, windows[-1][1]))
    rep = r.layout_report()
    assert rep["pass"], rep["problems"]


@pytest.mark.parametrize("ep", EPISODES)
def test_the_shortest_landing_word_is_inside_its_own_beat(ep):
    """The number lands on the word that speaks it: found from the last word of the country name."""
    fmt = R.RankReveal().load_spec(meta(ep))
    windows = [[0.0, 2.2]] + [[2.2 + i * 2.4, 4.6 + i * 2.4] for i in range(fmt.n)]
    windows.append([2.2 + fmt.n * 2.4, 6.8 + fmt.n * 2.4])
    words = []
    for k, sc in enumerate(fmt.scenes):
        a = windows[k][0]
        for j, w in enumerate(sc["text"].split()):
            words.append({"w": w, "s": round(a + 0.2 + j * 0.28, 3), "e": round(a + 0.45 + j * 0.28, 3)})
    tl = fmt.clock(windows, windows[-1][1], words)
    rows = [e for e in tl["stack"] if e["kind"] == "row"]
    assert len(rows) == fmt.n
    for e in rows:
        a, b = e["win"]
        assert a + 0.5 <= e["t_land"] <= b, (e["rank"], e["t_land"], e["win"])


def _bad(rows, **over):
    spec = json.loads(json.dumps(meta("hs_h2_gdp2075")["spec"]))
    spec["rows"] = rows
    spec.update(over)
    return spec


def test_a_table_that_climbs_with_its_rank_is_refused():
    rows = json.loads(json.dumps(meta("hs_h2_gdp2075")["spec"]["rows"]))
    rows[1]["value"] = 99.0          # rank 2 above rank 1
    with pytest.raises(R.SpecError) as e:
        R.validate_spec(_bad(rows))
    assert "descend" in str(e.value)


def test_a_name_that_cannot_be_set_is_refused():
    rows = json.loads(json.dumps(meta("hs_h2_gdp2075")["spec"]["rows"]))
    rows[0]["name"] = "UNITED STATES OF MICRONESIA"
    with pytest.raises(R.SpecError) as e:
        R.validate_spec(_bad(rows))
    assert "24" in str(e.value) or "set at" in str(e.value)


def test_a_masthead_line_that_runs_into_the_citation_is_refused():
    with pytest.raises(R.SpecError) as e:
        R.validate_spec(_bad(meta("hs_h2_gdp2075")["spec"]["rows"],
                             masthead=["THE TEN BIGGEST ECONOMIES OF THE ENTIRE WORLD"]))
    assert "640" in str(e.value)


def test_a_missing_scene_field_is_refused():
    rows = json.loads(json.dumps(meta("hs_h2_gdp2075")["spec"]["rows"]))
    del rows[3]["say"]
    with pytest.raises(R.SpecError) as e:
        R.validate_spec(_bad(rows))
    assert "say" in str(e.value)


def test_the_annotation_is_computed_from_the_table():
    fmt = R.RankReveal().load_spec(meta("hs_h2_gdp2075"))
    top = 57.0 + 52.5 + 51.5
    total = top + 13.7 + 13.1 + 12.3 + 10.4 + 8.7 + 8.1 + 7.6
    assert fmt.annot == f"THE TOP THREE ARE {round(100 * top / total):.0f}% OF THE TEN"


def test_captions_stay_in_the_safe_zone_and_cover_the_narration():
    fmt = R.RankReveal().load_spec(meta("hs_h2_milex2024"))
    words, t = [], 0.0
    for sc in fmt.scenes:
        for w in sc["text"].split():
            words.append({"w": w, "s": round(t, 3), "e": round(t + 0.24, 3)})
            t += 0.3
    caps = R.RailCaptions(words, t + 1.0)
    rep = caps.report()
    assert rep["events"] > 0
    assert rep["overflow"] == []
    assert rep["safe_zone"]["ok"]
    assert rep["words"] >= 0.75 * rep["script_words"]
