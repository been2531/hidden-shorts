#!/usr/bin/env python3
"""engine.captions: the `.srt` is the narration clock, read one level finer than the subtitles.

No audio, no ffmpeg, no network: every case here is a plan (a line, its measured word clock,
its gated subtitle window) and what the caption file must say about it.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import engine  # noqa: E402,F401
from engine import captions as CAP  # noqa: E402

MAX_LINES = 2


def _clock(text: str, t0: float = 0.0, per_word: float = 0.34, gap: float = 0.06):
    """A measured word clock for `text`, laid out left to right."""
    words, t = [], t0
    for tok in text.split():
        words.append({"word": tok, "norm": CAP.norm_word(tok), "a": round(t, 3),
                      "b": round(t + per_word, 3)})
        t += per_word + gap
    return words, round(t - gap - t0 + per_word, 3)


def _line(text: str, start: float = 1.0, **kw) -> dict:
    words, dur = _clock(text, 0.0, kw.pop("per_word", 0.34))
    return dict(id="v1", cut="C0", start=start, text=text, words=words,
                dur_hint=dur, **kw)


# ------------------------------------------------------------------- clock -----
def test_timestamp_round_trip():
    for t in (0.0, 1.234, 61.5, 3723.004):
        assert abs(CAP.parse_ts(CAP.fmt_ts(t)) - t) < 0.0015
    assert CAP.fmt_ts(0) == "00:00:00,000"
    assert CAP.fmt_ts(3723.004) == "01:02:03,004"


def test_a_short_line_is_one_cue_with_the_first_word_and_the_gated_window():
    line = _line("Same start. Different ground.", start=86.9, sub=[86.8, 89.12])
    cues = CAP.cues_for_line(line)
    assert len(cues) == 1
    assert cues[0]["start"] == pytest.approx(86.8, abs=1e-3)      # the subtitle window's lead
    assert cues[0]["end"] == pytest.approx(89.12, abs=1e-3)      # and its tail
    assert cues[0]["text"] == "Same start. Different ground."
    assert cues[0]["source"] == "measured"


def test_a_long_line_is_split_at_its_punctuation_into_readable_cues():
    text = ("In nineteen sixty, these two countries earned the same money: "
            "two hundred and sixty-nine dollars a person.")
    cues = CAP.cues_for_line(_line(text, start=1.2, sub=[1.1, 7.15]))
    assert len(cues) == 2
    assert cues[0]["text"].endswith("same money:")
    assert cues[1]["text"].startswith("two hundred")
    for c in cues:
        assert len(c["text"]) <= CAP.MAX_CUE_CHARS
    # the split follows the measured voice: the second cue starts on its own first word
    assert cues[1]["start"] > cues[0]["end"]
    assert cues[1]["end"] == pytest.approx(7.15, abs=1e-3)


def test_no_cue_is_three_lines_wide():
    text = ("The Philippines is seven thousand six hundred and forty-one islands, "
            "with fresh water on almost every one.")
    cues = CAP.cues_for_line(_line(text, start=24.8, sub=[24.7, 31.0]))
    assert cues
    for c in cues:
        assert len(CAP.wrap(c["text"]).splitlines()) <= MAX_LINES, c["text"]


def test_wrap_is_balanced_and_never_wider_than_the_safe_area():
    assert CAP.wrap("In nineteen sixty, these two countries earned the same money:") == \
        "In nineteen sixty, these two\ncountries earned the same money:"
    assert len(CAP.wrap("short").splitlines()) == 1
    # a caption never becomes three lines, even when one column cannot hold its words
    assert len(CAP.wrap("word " * 40).splitlines()) == 2


def test_cues_never_overlap_and_keep_a_gap():
    text = ("Almost everyone lives on that coast. Inland there is almost nothing to live on. "
            "That is not a difference of degree. That is a different planet.")
    cues = CAP.cues_for_line(_line(text, start=19.6, sub=[19.5, 33.0], per_word=0.28))
    assert len(cues) == 2
    for a, b in zip(cues, cues[1:]):
        assert b["start"] >= a["end"] + CAP.MIN_GAP_S - 1e-6
        assert b["end"] > b["start"] >= 0


def test_every_cue_is_clamped_to_its_shot():
    line = _line("Sixty years later, one of them is one point six times richer. "
                 "And it is not the one with the rain.", start=7.5, sub=[7.4, 13.5])
    cut = dict(id="C1", t0=7.4, t1=12.0)          # the shot ends before the subtitle would
    cues = CAP.cues_for_line(line, cut)
    assert cues
    assert all(7.4 - 1e-6 <= c["start"] and c["end"] <= 12.0 + 1e-6 for c in cues)


def test_a_line_without_a_word_clock_is_timed_by_character_weight_and_says_so():
    text = "Here is the whole story in one line. Both start at the same point."
    line = dict(id="v10", cut="C6", start=64.2, text=text, dur_hint=3.47, sub=[64.1, 67.95])
    cues = CAP.cues_for_line(line)
    assert cues and all(c["source"] == "estimated" for c in cues)
    assert all(64.1 - 1e-6 <= c["start"] and c["end"] <= 67.95 + 1e-6 for c in cues)
    assert " ".join(c["text"] for c in cues).split() == text.split()


def test_a_word_clock_that_does_not_match_the_text_falls_back_instead_of_lying():
    line = _line("Geography set the starting line. Oil set the gap.", start=79.8,
                 sub=[79.7, 83.0])
    line["words"] = [dict(w, word="zzz") for w in line["words"]]
    cues = CAP.cues_for_line(line)
    assert cues and all(c["source"] == "estimated" for c in cues)


def test_a_clock_that_splits_a_figure_still_lines_up_with_the_text():
    # edge-tts emits `1` `·` `6` `×` for `1.6×` and one boundary for `11,960 dollars`
    text = "By nineteen eighty, Libya earned 15.6× what the Philippines did: 11,960 dollars a person."
    words = [{"word": w, "a": i * 0.4, "b": i * 0.4 + 0.32} for i, w in enumerate(
        ["By", "nineteen", "eighty", "Libya", "earned", "15", ".", "6", "×",
         "what", "the", "Philippines", "did", "11,960 dollars", "a", "person."])]
    line = dict(id="v8", cut="C4", start=50.9, text=text, words=words,
                dur_hint=7.54, sub=[50.8, 58.72])
    cues = CAP.cues_for_line(line)
    assert all(c["source"] == "measured" for c in cues)
    assert cues[0]["text"].startswith("By nineteen eighty")


# ------------------------------------------------------------------- file -----
def test_render_and_parse_round_trip():
    cues = [dict(start=1.1, end=4.216, text="In nineteen sixty, these two countries earned"),
            dict(start=4.356, end=7.145, text="two hundred and sixty-nine dollars a person.")]
    doc = CAP.render_srt(cues)
    assert doc.startswith("1\n00:00:01,100 --> 00:00:04,216\n")
    back = CAP.parse_srt(doc)
    assert [c["text"] for c in back] == [c["text"] for c in cues]
    assert back[1]["start"] == pytest.approx(4.356)


def test_empty_input_writes_an_empty_file_not_a_broken_one(tmp_path):
    p = CAP.write_srt(tmp_path / "x.en.srt", [])
    assert p.read_text(encoding="utf-8") == ""
    assert CAP.parse_srt("") == []


# ------------------------------------------------------- the shipped film -----
def test_the_episode_caption_file_covers_the_narration_inside_its_own_cuts(tmp_path):
    """The real spec: 16 narration lines, 9 cuts, 90.00 s - the file must obey all of it."""
    from engine import episode_builder as EB

    plan, _p = EB.build_plan(ROOT / "episodes" / "libya_vs_philippines.json",
                             out=tmp_path / "plan.json")
    cues = CAP.cues_for_lines(plan["lines"], plan["cuts"])
    assert len(cues) >= len(plan["lines"])
    cuts = {c["id"]: c for c in plan["cuts"]}
    lines = {ln["id"]: ln for ln in plan["lines"]}
    prev_end = -1.0
    for c in cues:
        ln = lines[c["id"]]
        cut = cuts[ln["cut"]]
        assert cut["t0"] - 1e-3 <= c["start"] and c["end"] <= cut["t1"] + 1e-3, (c, cut)
        assert c["start"] >= prev_end, (c, prev_end)
        assert c["end"] - c["start"] >= 0.5
        assert len(c["text"]) <= CAP.MAX_CUE_CHARS
        assert len(CAP.wrap(c["text"]).splitlines()) <= 2
        assert c["source"] == "measured"
        prev_end = c["end"]
    # every word of the narration appears once, in order
    said = " ".join(c["text"] for c in cues).split()
    want = " ".join(ln["text"] for ln in plan["lines"]).split()
    assert said == want
    st = CAP.stats(cues)
    assert st["first_s"] < plan["lines"][0]["start"]          # the caption leads the voice
    assert st["last_s"] <= plan["duration"]
    assert st["over_cps"] == 0, st
    doc = CAP.render_srt(cues)
    assert len(CAP.parse_srt(doc)) == len(cues)
