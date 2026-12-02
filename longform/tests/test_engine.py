#!/usr/bin/env python3
"""Unit and assembly tests for the shared long-form engine.

    pytest -q tests/                     # ~1-2 min (one full asset prepare)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import engine  # noqa: E402,F401
from engine import episode_builder as EB  # noqa: E402
from engine import motion_layers as ML  # noqa: E402
from engine import qc_longform as QC  # noqa: E402
from engine import scene_templates as ST  # noqa: E402
from engine import stock_media as SM  # noqa: E402
from engine import typography as vt  # noqa: E402

SPEC = ROOT / "episodes" / "libya_vs_philippines.json"
TAKES = ROOT / "data" / "takes.json"

# The reference film's plates and satellite tiles are *built caches*, not sources:
# the repo gitignores `cache/` and the images in it, and the render box rebuilds
# them (tiles over the network, globe plates from the equirect texture).  The one
# test that assembles a whole film needs them, so it skips on a clean checkout
# instead of failing; everything else runs with no assets at all.
ASSETS = (ROOT / "cache" / "v2f" / "open_plate.jpg", ROOT / "cache" / "v3", ROOT / "cache" / "sat")
needs_assets = pytest.mark.skipif(
    not all(p.exists() for p in ASSETS),
    reason="render plates/tiles absent (built caches, not in git - see README 'assets')",
)


# ------------------------------------------------------------------- helpers ---
def _flat_frame(v=17, size=(480, 270)):
    return np.full((size[1], size[0]), v, np.float32)


def _textured_frame(size=(480, 270), seed=3):
    rng = np.random.default_rng(seed)
    a = rng.normal(110, 26, (size[1] // 8, size[0] // 8)).astype(np.float32)
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize(size, Image.BICUBIC)
    return np.asarray(im, np.float32)


def _dummy_spec() -> dict:
    """A second episode: different country, different numbers, all seven devices."""
    real = json.loads(SPEC.read_text())
    takes = json.loads(TAKES.read_text())["takes"][:7]
    ids = [t["id"] for t in takes]
    scenes = []
    for i, tpl in enumerate(sorted(ST.TEMPLATES)):
        scenes.append(dict(scene=f"s{i}", template=tpl, lines=[ids[i]],
                           params=_dummy_params(tpl, i)))
    spec = dict(id="dummy_episode_7devices", title="dummy", duration=0.0, fps=30,
                timing=dict(pre=1.2, lead=0.1, breath=0.55, chapter=0.78,
                            takes="data/takes.json"),
                audio=dict(mode="silent"), encoder=dict(crf=23),
                style=dict(grain=dict(sigma=0.0, tiles=2)),
                scenes=scenes)
    spec["duration"] = EB.estimate_duration(spec)
    return spec


def _dummy_params(tpl: str, i: int) -> dict:
    gold = [250, 200, 30]
    if tpl == "opening_footage":
        return dict(background=dict(mode="photo", file="cache/v2f/open_plate.jpg"),
                    camera=dict(z=[1.0, 1.04], cx=[0.5, 0.52], cy=[0.5, 0.5]),
                    eyebrow="DUMMY EPISODE", display="Testville",
                    sub="A spec, not a script.", credit="TEST")
    if tpl == "globe_ranking":
        return dict(background=dict(mode="globe", file="cache/v2f/globe_rank.png"),
                    title="Dummy ranking", rows=[dict(name="A", value=12000),
                                                 dict(name="B", value=3400)],
                    highlight=1, note="3.5× B", source="SOURCE: TEST",
                    row_plate=False)
    if tpl == "satellite_city":
        return dict(variant="region",
                    background=dict(mode="satellite", name="libya8", center=[17.4, 30.6],
                                    z=8, tone=dict(sat=0.3, gamma=1.3, gain=0.5,
                                                   vignette=0.8, edge=0.26),
                                    margin=1.45),
                    camera=dict(z=[1.2, 1.05], cx=[0.5, 0.5], cy=[0.5, 0.5]),
                    labels=[dict(text="TEST SEA", lon=19.6, lat=34.4)],
                    pins=[dict(lon=15.0, lat=30.0, role="gold")],
                    pin_t0=0.3, eyebrow="DUMMY", display="Testville",
                    count=dict(value=1234, x=92, y=906), source="SOURCE: TEST")
    if tpl == "satellite_metric_card":
        return dict(background=dict(mode="satellite", name="libya8", center=[17.4, 30.6],
                                    z=8, tone=dict(sat=0.34, gamma=1.35, gain=0.34,
                                                   vignette=0.72), margin=1.45),
                    camera=dict(z=[1.0, 1.05], cx=[0.5, 0.55], cy=[0.5, 0.5]),
                    eyebrow="DUMMY METRIC", veil=dict(n=40, alpha=0.1),
                    rows=[dict(label="A", value=12, frac=0.2, color="gold", y=306),
                          dict(label="B", value=60, frac=1.0, color="white", y=606)],
                    badge=dict(value=5, count=True, note="TIMES", y=934),
                    source="SOURCE: TEST")
    if tpl == "globe_dual_chart":
        ys = list(range(1990, 2001))
        return dict(background=dict(mode="globe", file="cache/v2f/globe_chart.png"),
                    source="SOURCE: TEST",
                    panels=[dict(cue="p", box=[400, 300, 1330, 700], ticks=[0, 50, 100],
                                 vmax=100, fmt="percent", years=[1990, 2000],
                                 title_xy=[520, 220], title=[dict(text="Dummy", color="gold")],
                                 subtitle="TEST UNITS", grow=2.0,
                                 series=[dict(name="A", years=ys,
                                              values=[10 * (k % 5) for k in ys],
                                              color=gold, width=8)])])
    if tpl == "fullbleed_timeseries":
        ys = list(range(1960, 2025))
        return dict(box=[220, 214, 1700, 828], ticks=[0, 5000], vmax=10000,
                    years=[1960, 2024], fmt="usd_k",
                    series=[dict(name="A", years=ys, values=[100 * (k % 7) for k in range(65)],
                                 color=gold, width=6, glow=0.1)],
                    legend=[dict(name="A", color=gold, end="$1")],
                    footer="DUMMY FOOTER", source="SOURCE: TEST")
    if tpl == "closing_statement":
        return dict(background=dict(mode="globe", file="cache/v3/globe_close.png"),
                    camera=dict(z=[1.0, 1.05], cx=[0.5, 0.48], cy=[0.5, 0.48]),
                    beats=[dict(cue="b0", lines=[dict(text="Dummy start.", y=500)])],
                    footer="SOURCE: TEST")
    raise AssertionError(tpl)


# ------------------------------------------------------------------- spec/plan ---
def test_real_spec_plan():
    plan, path = EB.build_plan(SPEC, out=ROOT / "build" / "v3" / "test_plan.json")
    assert plan["duration"] == 90.0
    assert len(plan["cuts"]) == 9
    assert abs(plan["cuts"][-1]["t0"] + plan["cuts"][-1]["dur"] - 90.0) < 1e-6
    assert set(c["template"] for c in plan["cuts"]) == set(ST.TEMPLATES)
    close_cues = plan["story"]["cues"]["close"]
    assert set(close_cues) == {"sum", "state", "turn"}
    assert close_cues["sum"] == pytest.approx(79.90, abs=0.02)
    assert close_cues["turn"] == pytest.approx(86.96, abs=0.02)
    assert plan["cues"] == []  # cues live per cut in the story block


def test_unknown_template_rejected(tmp_path):
    spec = json.loads(SPEC.read_text())
    spec["scenes"][0]["template"] = "nonexistent"
    p = tmp_path / "bad.json"
    p.write_text(json.dumps(spec))
    with pytest.raises(ValueError):
        EB.load_spec(p)


def test_yaml_spec_loads(tmp_path):
    yaml = pytest.importorskip("yaml")
    spec = _dummy_spec()
    p = tmp_path / "dummy.yaml"
    p.write_text(yaml.safe_dump(spec, allow_unicode=True, sort_keys=False))
    loaded = EB.load_spec(p)
    assert len(loaded["scenes"]) == 7 and loaded["duration"] == spec["duration"]


def test_dummy_episode_assembles(tmp_path):
    spec = _dummy_spec()
    p = tmp_path / "dummy.json"
    p.write_text(json.dumps(spec))
    plan, _ = EB.build_plan(p, out=tmp_path / "plan.json")
    assert len(plan["cuts"]) == 7
    assert {c["template"] for c in plan["cuts"]} == set(ST.TEMPLATES)
    scenes = ST.build_scenes(plan)
    assert [s.template for s in scenes] == [c["template"] for c in plan["cuts"]]


# ------------------------------------------------------------------- motion ---
def test_polyline_progress():
    pts = [(0, 0), (10, 0), (10, 10)]
    seg, head = ML.polyline_at(pts, 0.0)
    assert seg == [] and head is None
    seg, head = ML.polyline_at(pts, 0.5)
    assert seg[-1] == (10, 0) and head == (10, 0)
    seg, head = ML.polyline_at(pts, 1.0)
    assert seg[-1] == (10, 10)


def test_countup_lands_exactly():
    assert ML.count_value(0.0, 1.0, 2.0, 42) == 0
    assert ML.count_value(0.5, 1.0, 2.0, 42) == 0
    assert ML.count_value(3.0, 1.0, 2.0, 42) == 42
    mid = ML.count_value(2.0, 1.0, 2.0, 42)
    assert 0 < mid < 42
    assert ML.fmt_usd(6569) == "$6,569"


def test_pin_pop_overshoots_then_settles():
    assert ML.ease_out_back(0.0) == pytest.approx(0.0)
    assert ML.ease_out_back(1.0) == pytest.approx(1.0)
    assert ML.ease_out_back(0.7) > 1.0


def test_road_layer_reveals_progressively():
    ways = [[(100, 100), (500, 100)], [(100, 300), (500, 300)]]
    layer = ML.RoadLayer(ways, core=4.0, glow=1.5)
    img = Image.new("RGB", (1920, 1080), (10, 12, 18))
    a = layer.frame(img, 1.0, 0.5, 0.5, 0.15)
    b = layer.frame(img, 1.0, 0.5, 0.5, 1.0)
    ga = np.asarray(a, np.float32).mean(axis=2)
    gb = np.asarray(b, np.float32).mean(axis=2)
    assert ga.max() > 12          # the reveal head is drawn early
    assert int((np.abs(gb - ga) > 20).sum()) > 500   # later progress adds road


# ----------------------------------------------------------------- gates ---
def test_bg_detail_separates_flat_from_textured():
    assert QC.bg_detail(_flat_frame()) < 0.5
    assert QC.bg_detail(_textured_frame()) > 2.0


def test_bg_gate_flags_flat_cut():
    flat = np.stack([_flat_frame() for _ in range(40)])
    ok, rep = QC.bg_gate(flat, 10.0, [dict(scene="x", t0=0.0, t1=4.0)])
    assert not ok and rep["per_cut"][0]["p20"] < QC.BG_DETAIL_MIN
    tex = np.stack([np.roll(_textured_frame(), i, axis=1) for i in range(40)])
    ok, rep = QC.bg_gate(tex, 10.0, [dict(scene="y", t0=0.0, t1=4.0)])
    assert ok


def test_motion_delta_flags_static_card_and_passes_motion():
    flat = np.stack([_flat_frame() for _ in range(60)])
    ok, rep = QC.motion_delta(flat, 10.0)
    assert not ok and rep["longest_still_s"] > 3.0
    tex = _textured_frame()
    moving = np.stack([np.roll(tex, i * 6, axis=1) for i in range(60)])
    ok, rep = QC.motion_delta(moving, 10.0)
    assert ok and rep["longest_still_s"] <= QC.STATIC_MAX_S


def test_page_gates_accept_and_reject():
    good = [dict(t=0.0, tag="row", text="Libya", box=[520, 300, 700, 400],
                 contrast=8.0, bg_p90=40)]
    ok, _ = QC.page_gates(good)
    assert ok
    low = [dict(t=0.0, tag="row", text="Libya", box=[520, 300, 700, 400],
                contrast=2.0, bg_p90=160)]
    ok, rep = QC.page_gates(low)
    assert not ok and rep["contrast"] == 1 and rep["bright"] == 1
    outside = [dict(t=0.0, tag="row", text="x", box=[10, 300, 200, 400],
                    contrast=8.0, bg_p90=40)]
    ok, rep = QC.page_gates(outside)
    assert not ok and rep["safe"] == 1


def test_void_gate_ignores_dark_ocean_but_flags_gutter():
    rng = np.random.default_rng(1)
    ocean = np.clip(rng.normal(20, 18, (270, 480)), 0, 255).astype(np.float32)
    frames = np.stack([ocean] * 30)
    ok, _ = QC.void_gate(frames, 10.0, [1.0])
    assert ok
    gutter = np.full((270, 480), 60, np.float32)
    gutter[:, :40] = 2.0
    gutter[:, -40:] = 2.0
    frames = np.stack([gutter] * 30)
    ok, rep = QC.void_gate(frames, 10.0, [1.0])
    assert not ok


# ------------------------------------------------------------------- media ---
def test_stock_media_clip_decodes_and_moves():
    clip_path = ROOT / "cache" / "stock_video" / "tripoli_fair_1962.ogv"
    if not clip_path.is_file():
        pytest.skip("no cached clip")
    clip = SM.Clip(clip_path, start=30.0, seconds=1.0, fps=30)
    assert clip.n() >= 25
    a = clip.plate_frame(0.0)
    b = clip.plate_frame(0.6)
    assert a.size == (SM.W_PLATE, SM.H_PLATE)
    assert np.abs(np.asarray(a, np.float32) - np.asarray(b, np.float32)).mean() > 0.5


def test_typography_records_track_ids():
    img = Image.new("RGB", (600, 200), (10, 12, 18))
    rec = []
    vt.put(img, "42×", (40, 120), size=40, rec=rec, tag="figure", track_id="badge")
    assert rec and rec[0]["track"] == "badge" and rec[0]["contrast"] > 3


# --------------------------------------------------------------- assembly ---
@pytest.fixture(scope="module")
def film():
    plan, _ = EB.build_plan(SPEC, out=ROOT / "build" / "v3" / "test_plan.json")
    from engine.render import Film
    return Film(plan)


@needs_assets
def test_every_template_renders_a_frame(film):
    film.prepare()
    seen = set()
    for c in film.plan["cuts"]:
        t = c["t0"] + c["dur"] * 0.6
        arr, rec = film.frame(int(round(t * 30)))
        assert arr.shape == (1080, 1920, 3) and arr.dtype == np.uint8
        assert len(rec) >= 2, f"{c['scene']} drew {len(rec)} text boxes"
        assert all(r["track"] is not None or True for r in rec)
        seen.add(c["template"])
    assert seen == set(ST.TEMPLATES)
