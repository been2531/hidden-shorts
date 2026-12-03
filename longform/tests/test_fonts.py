#!/usr/bin/env python3
"""engine.fonts / engine.ffmpeg: one resolution point each, and a loud failure."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import engine  # noqa: E402,F401
from engine import ffmpeg as FF  # noqa: E402
from engine import fonts as F  # noqa: E402


def test_every_inter_weight_the_engine_bakes_is_in_the_repo():
    for w in ("400", "500", "600", "700", "800"):
        p = F.inter(w)
        assert p.is_file() and p.parent == F.FONT_DIR
        assert p.read_bytes()[:4] == b"\x00\x01\x00\x00", "not a TrueType file"


def test_unknown_weight_names_the_known_ones():
    with pytest.raises(F.FontMissing) as e:
        F.inter("900")
    assert "800" in str(e.value)


def test_a_missing_font_dir_raises_instead_of_falling_back(monkeypatch, tmp_path):
    monkeypatch.setattr(F, "FONT_DIR", tmp_path)
    with pytest.raises(F.FontMissing):
        F.inter("600")


def test_korean_text_without_a_korean_face_is_an_error_not_boxes(monkeypatch, tmp_path):
    monkeypatch.setattr(F, "FONT_DIR", tmp_path)
    monkeypatch.setenv("LONGFORM_HANGUL_FONT", str(tmp_path / "nope.otf"))
    with pytest.raises(F.FontMissing):
        F.hangul()
    with pytest.raises(F.FontMissing):
        F.load_any("롱폼", 16)
    # Latin text still works without one
    monkeypatch.undo()
    F.load_any("longform", 16)


def test_has_hangul_reflects_what_is_on_the_machine(monkeypatch, tmp_path):
    monkeypatch.setattr(F, "FONT_DIR", tmp_path)
    monkeypatch.delenv("LONGFORM_HANGUL_FONT", raising=False)
    monkeypatch.setattr(F, "HANGUL_CANDIDATES", (str(tmp_path / "x.ttc"),))
    assert F.has_hangul() is False


def test_mono_never_raises():
    font = F.mono(13)
    assert font is not None


def test_ffmpeg_resolves_to_a_real_binary():
    exe = FF.ffmpeg_exe()
    assert Path(exe).is_file()
    v = FF.version_line()
    assert "ffmpeg version" in v


def test_ffmpeg_env_pointing_at_nothing_is_an_error(monkeypatch, tmp_path):
    monkeypatch.setenv("LONGFORM_FFMPEG", str(tmp_path / "no-ffmpeg"))
    with pytest.raises(FileNotFoundError):
        FF.ffmpeg_exe()
