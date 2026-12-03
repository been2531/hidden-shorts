#!/usr/bin/env python3
"""engine.plates: content-hash keys, locked downloads, and a loud missing list.

Nothing here touches the network: every download path is stubbed to fail if called,
which is itself the assertion - a plate pipeline that quietly fetched would fail
these tests instead of passing them.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import engine  # noqa: E402,F401
from engine import plates as PL  # noqa: E402


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("a test asked the network: plates must use the cache or a lock")
    monkeypatch.setattr(PL.net, "get_bytes", boom)


def test_globe_key_changes_with_any_parameter():
    a = PL.globe_params(dict(mode="globe", lon=45, lat=29, r=2520, blur=5))
    k1 = PL.key("globe", a)
    for patch in (dict(lon=46.0), dict(lat=30.0), dict(r=2600.0), dict(blur=6.0),
                  dict(zoom=5), dict(grade=dict(sat=0.6))):
        b = PL.globe_params(dict(dict(mode="globe", lon=45, lat=29, r=2520, blur=5), **patch))
        assert PL.key("globe", b) != k1, patch
    assert PL.key("globe", PL.globe_params(dict(mode="globe", lon=45, lat=29, r=2520, blur=5))) == k1


def test_key_carries_the_engine_version_and_the_locked_asset_digest(monkeypatch):
    p = PL.globe_params(dict(mode="globe"))
    k1 = PL.key("photo", p, ["tripoli_aerial"])
    k2 = PL.key("photo", p, [])
    assert k1 != k2, "the locked source's hash is part of the plate identity"
    monkeypatch.setattr(engine, "VERSION", "9.9-test")
    assert PL.key("photo", p, ["tripoli_aerial"]) != k1


def test_photo_plate_must_name_a_locked_asset():
    with pytest.raises(PL.PlateError):
        PL.photo_params(dict(mode="photo", query="Tripoli aerial"))
    with pytest.raises(PL.PlateError):
        PL.photo_params(dict(mode="photo", file="cache/v2f/open_plate.jpg"))
    p = PL.photo_params(dict(mode="photo", asset="tripoli_aerial", cx=0.5, cy=0.6))
    assert p["asset"] == "tripoli_aerial" and p["cy"] == 0.6


def test_unknown_asset_is_an_error_with_the_known_ids():
    with pytest.raises(PL.PlateError) as e:
        PL.asset("not_in_the_lock")
    assert "tripoli_aerial" in str(e.value)


def test_lock_entry_carries_url_sha_licence_and_credit():
    a = PL.asset("tripoli_aerial")
    assert a["url"].startswith("https://upload.wikimedia.org/")
    assert len(a["sha256"]) == 64 and a["license"] and a["credit"].startswith("PHOTO:")


def test_locked_download_is_refused_when_the_bytes_do_not_match(monkeypatch, tmp_path):
    monkeypatch.setattr(PL, "CACHE", tmp_path)
    monkeypatch.setattr(PL.net, "get_bytes", lambda *a, **k: b"not the pinned photograph")
    with pytest.raises(PL.PlateError) as e:
        PL._locked_file("tripoli_aerial")
    assert "does not match the lock" in str(e.value)


def test_requests_cover_background_and_ground_and_flag_the_ground():
    spec = json.loads((ROOT / "episodes" / "libya_vs_philippines.json").read_text())
    rows = PL.requests(spec)
    kinds = {r["kind"] for r in rows}
    assert kinds == {"globe", "photo", "satellite"}
    assert sum(1 for r in rows if r["where"] == "ground") == 1
    assert all(r["key"] for r in rows), "every plate is addressed by its content hash"


def test_the_reference_spec_declares_no_file_plates():
    spec = json.loads((ROOT / "episodes" / "libya_vs_philippines.json").read_text())
    for sc in spec["scenes"]:
        b = (sc.get("params") or {}).get("background") or {}
        assert "file" not in b, f"{sc['scene']} still points at a render-box file"
        g = b.get("ground")
        if isinstance(g, dict):
            assert "file" not in g, f"{sc['scene']} ground still points at a render-box file"


def test_warm_on_a_plate_free_spec_reports_nothing_missing(tmp_path):
    spec = dict(id="no_plates", duration=1.0, fps=30, timing={"takes": "data/takes.json"},
                scenes=[dict(scene="s", template="fullbleed_timeseries", lines=["v1"],
                             params=dict(background=dict(mode="field")))])
    p = tmp_path / "no_plates.json"
    p.write_text(json.dumps(spec))
    rep = PL.warm(p, quiet=True)
    assert rep["plates"] == [] and rep["missing"] == []


def test_missing_plate_is_listed_not_swallowed(tmp_path, monkeypatch):
    spec = dict(id="broken", duration=1.0, fps=30, timing={"takes": "data/takes.json"},
                scenes=[dict(scene="s", template="opening_footage", lines=["v1"],
                             params=dict(background=dict(mode="photo")))])
    p = tmp_path / "broken.json"
    p.write_text(json.dumps(spec))
    rep = PL.warm(p, quiet=True)
    assert len(rep["missing"]) == 1
    assert "asset" in rep["missing"][0]["error"]
