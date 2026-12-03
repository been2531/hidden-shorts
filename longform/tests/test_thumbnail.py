#!/usr/bin/env python3
"""engine.thumbnail: the 1280x720 still is a frame of the film, at a time that is all typed up.

A real 2-second clip is made with ffmpeg (no network), so the grab path itself is exercised:
the opening cut's type must be on screen at the picked time, the file must be 1280x720, the
spec's hook must land in the band, and a PNG heavier than YouTube's 2 MB limit must come back
as a JPEG instead of a refused upload.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import engine  # noqa: E402,F401
from engine import thumbnail as TH  # noqa: E402
from engine.render import ffmpeg_exe  # noqa: E402

PLAN = {
    "episode": {"title": "Norway and Venezuela Both Found Oil. Only One Got Rich",
                "data": {"thumbnail_hook": "SAME OIL. ONE GOT RICH."}},
    "cuts": [{"id": "C0", "t0": 1.1, "dur": 7.8782}, {"id": "C1", "t0": 8.98, "dur": 6.0}],
}


@pytest.fixture(scope="module")
def clip(tmp_path_factory) -> Path:
    """7 s of a moving, lit frame at the film's size - what `-ss` has to land inside."""
    p = tmp_path_factory.mktemp("thumb") / "film.mp4"
    subprocess.run([ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=7",
                    "-pix_fmt", "yuv420p", str(p)], check=True)
    return p


def test_the_picked_time_is_after_the_opening_type_and_inside_the_first_cut():
    t = TH.pick_time(PLAN)
    t0, dur = PLAN["cuts"][0]["t0"], PLAN["cuts"][0]["dur"]
    assert t0 + 1.35 <= t <= t0 + dur - 0.10, t


def test_no_cuts_still_gives_a_usable_time():
    assert TH.pick_time({}) == 1.6


def test_the_hook_is_the_spec_field_never_a_title():
    assert TH.hook_of(PLAN) == "SAME OIL. ONE GOT RICH."
    assert TH.hook_of({}) == ""


def test_the_still_is_the_film_at_1280x720(clip, tmp_path):
    got = TH.build_for_run(clip, PLAN, tmp_path / "x.thumbnail.png")
    p = Path(got["path"])
    assert p.suffix == ".png" and p.is_file()
    assert got["size"] == [1280, 720] and got["hook"] == "SAME OIL. ONE GOT RICH."
    with Image.open(p) as img:
        assert img.size == (1280, 720)
    # the band is drawn: the bottom rows are darker than the same rows of a hook-less still
    bare = TH.build_for_run(clip, {"cuts": PLAN["cuts"]}, tmp_path / "bare.thumbnail.png")
    def band_mean(path):
        with Image.open(path) as im:
            blob = im.convert("L").crop((0, 560, 1280, 700)).tobytes()
        return sum(blob) / len(blob)
    band_a, band_b = band_mean(p), band_mean(bare["path"])
    assert band_a < band_b, (band_a, band_b)


def test_a_jpg_out_is_written_as_jpeg(clip, tmp_path):
    got = TH.build_for_run(clip, PLAN, tmp_path / "x.thumbnail.jpg")
    with Image.open(got["path"]) as img:
        assert img.format == "JPEG" and img.size == (1280, 720)


def test_a_png_over_youtubes_limit_comes_back_as_a_jpeg(clip, tmp_path, monkeypatch):
    """YouTube refuses a custom thumbnail over 2 MB: the same pixels, smaller, instead."""
    monkeypatch.setattr(TH, "MAX_BYTES", 5000)
    got = TH.build_for_run(clip, PLAN, tmp_path / "x.thumbnail.png")
    assert got["path"].endswith(".jpg") and Path(got["path"]).is_file()
    assert not (tmp_path / "x.thumbnail.png").exists()
    assert Path(got["path"]).stat().st_size < 2_000_000


def test_a_time_past_the_film_is_an_error_not_an_empty_path(clip, tmp_path):
    with pytest.raises(RuntimeError, match="no frame"):
        TH.grab(clip, 30.0, tmp_path / "late.png")


def test_main_writes_the_file_and_prints_the_record(clip, tmp_path, capsys):
    pl = tmp_path / "plan.json"
    pl.write_text(json.dumps(PLAN))
    out = tmp_path / "ci_out" / "ep.thumbnail.png"
    assert TH.main(["--mp4", str(clip), "--plan", str(pl), "--out", str(out)]) == 0
    rec = json.loads(capsys.readouterr().out)
    assert rec["path"] == str(out) and out.is_file()
