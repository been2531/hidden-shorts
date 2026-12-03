#!/usr/bin/env python3
"""captions - the English `.srt` the film ships with, cut from the narration that was spoken.

A long-form episode already knows, before the mix exists, exactly when every word is
heard: `audio_engine` measures the edge-tts WordBoundary stream per take, `episode_builder`
places those takes on the timeline, and `audio_engine.run` writes the subtitle windows it
gated (`sub: [a, b]`, 20-200 ms before the voice, 100-500 ms after it).  The caption track
is that same clock read one level finer - no second transcription, no API call, 0 KRW:

    cue = a run of narration words, timed from its first word's onset to its last word's end

Two things this module refuses to do:

  * no invented text.  A cue is a slice of the line's own `text`; if a word clock is missing
    or does not line up with the text, the times inside the parent window are *estimated*
    from character weight and the cue says so (`source="estimated"`), exactly the way
    `audio_engine.estimate_words` flags a fallback take.
  * no cue outside its shot.  Every cue is clamped to the line's subtitle window, which is
    itself clamped to the cut (a caption never leads its shot, never lingers into the next).

Everything is a pure function of the plan/report JSON, so the tests run without audio,
network or ffmpeg:

    python -m engine.captions --plan build/<id>/plan.json --out ci_out/<id>.en.srt
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SRT_LANG = "en"
MAX_LINE_CHARS = 42          # a 16:9 safe two-line caption: 42 columns per line
MAX_CUE_CHARS = 2 * MAX_LINE_CHARS
MIN_CUE_CHARS = 18           # never leave a one-word orphan cue behind
MIN_CUE_S = 0.9
MIN_GAP_S = 0.04             # blank between two cues of the same line
CUE_LEAD_S = 0.06            # a cue appears this long before its first word
CUE_TAIL_S = 0.10
SUB_LEAD_S = 0.10            # audio_engine's own defaults, used when a line has no `sub`
SUB_TAIL_S = 0.28
CPS_WARN = 21.0              # Netflix-style reading speed; reported, never a gate

# punctuation that ends a thought (a good place to break a caption), strongest first
STRONG_END = (".", "?", "!", "…", ":", ";", "—")
WEAK_END = (",", "–", ")")


# ------------------------------------------------------------------- time -----
def fmt_ts(t: float) -> str:
    """Seconds -> `HH:MM:SS,mmm` (SRT's own clock)."""
    ms = int(round(max(0.0, float(t)) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def parse_ts(text: str) -> float:
    """`HH:MM:SS,mmm` -> seconds.  The reader the tests and the uploader share."""
    m = re.fullmatch(r"\s*(\d+):(\d{2}):(\d{2})[,.](\d{3})\s*", str(text))
    if not m:
        raise ValueError(f"not a SRT timestamp: {text!r}")
    h, mi, s, ms = (int(x) for x in m.groups())
    return h * 3600 + mi * 60 + s + ms / 1000.0


# ------------------------------------------------------------------- text -----
def norm_word(s: str) -> str:
    """Same normalisation audio_engine uses for its word clocks (`2,348.` -> `2348`)."""
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def tokens(text: str) -> list[str]:
    """Whitespace tokens with their punctuation kept (the break points live there)."""
    return [t for t in str(text).split() if t]


def ends_with(tok: str, marks) -> bool:
    core = tok.rstrip("\"'\u201d\u2019")
    return bool(core) and core.endswith(tuple(marks))


def _segments(toks: list[str], marks) -> list[tuple[int, int]]:
    """Token index ranges `[i, j]` split after each `marks` token (inclusive)."""
    out, start = [], 0
    for k, t in enumerate(toks):
        if ends_with(t, marks) and k < len(toks) - 1:
            out.append((start, k))
            start = k + 1
    if start < len(toks):
        out.append((start, len(toks) - 1))
    return out


def _chars(toks: list[str], a: int, b: int) -> int:
    return len(" ".join(toks[a:b + 1]))


def _split_long(toks: list[str], a: int, b: int) -> list[tuple[int, int]]:
    """A segment wider than one cue: break at commas, then at the most balanced word gap."""
    if _chars(toks, a, b) <= MAX_CUE_CHARS:
        return [(a, b)]
    parts = _segments(toks[a:b + 1], WEAK_END)
    parts = [(a + i, a + j) for i, j in parts]
    if len(parts) > 1 and all(_chars(toks, i, j) <= MAX_CUE_CHARS for i, j in parts):
        return parts
    # one run, no usable comma: split where the two halves are closest in width
    width = _chars(toks, a, b)
    best, best_score = None, None
    for k in range(a, b):
        left, right = _chars(toks, a, k), _chars(toks, k + 1, b)
        if left > MAX_CUE_CHARS or right > MAX_CUE_CHARS:
            continue
        score = abs(left - right)
        if best_score is None or score < best_score:
            best, best_score = k, score
    if best is None:                                  # a single word longer than a cue
        return [(a, b)]
    if width <= MAX_CUE_CHARS:
        return [(a, b)]
    return _split_long(toks, a, best) + _split_long(toks, best + 1, b)


def cue_ranges(text: str) -> list[tuple[int, int]]:
    """Which tokens go in each cue: sentence first, then commas, then a balanced break."""
    toks = tokens(text)
    if not toks:
        return []
    # 1) sentences, merged while they still fit one cue
    merged: list[tuple[int, int]] = []
    for a, b in _segments(toks, STRONG_END):
        if merged and _chars(toks, merged[-1][0], b) <= MAX_CUE_CHARS:
            merged[-1] = (merged[-1][0], b)
        else:
            merged.append((a, b))
    # 2) a sentence that is still too wide is broken at its own commas
    out: list[tuple[int, int]] = []
    for a, b in merged:
        out.extend(_split_long(toks, a, b))
    # 3) a trailing scrap too short to read on its own joins its neighbour
    fixed: list[tuple[int, int]] = []
    for a, b in out:
        if (fixed and _chars(toks, a, b) < MIN_CUE_CHARS
                and _chars(toks, fixed[-1][0], b) <= MAX_CUE_CHARS):
            fixed[-1] = (fixed[-1][0], b)
        else:
            fixed.append((a, b))
    return fixed


def wrap(text: str, width: int = MAX_LINE_CHARS) -> str:
    """One cue, at most two lines: the most balanced split that keeps both inside `width`.

    A caption is read as a block, so the two lines are balanced rather than filled to the
    right edge: `... these two countries earned` / `the same money:` is one glance, while a
    greedy fill of the same words breaks the sentence in a place the eye stumbles on.
    """
    toks = tokens(text)
    if not toks:
        return ""
    if len(" ".join(toks)) <= width:
        return " ".join(toks)
    best, best_score = None, None
    for k in range(len(toks) - 1):
        left, right = " ".join(toks[:k + 1]), " ".join(toks[k + 1:])
        if len(left) > width or len(right) > width:
            continue
        score = abs(len(left) - len(right))
        if best_score is None or score < best_score:
            best, best_score = (left, right), score
    if best:
        return best[0] + "\n" + best[1]
    # not even one split keeps both halves inside the column: split in the middle and let a
    # half overflow, because three lines is worse than a wide one (the chunker never asks
    k = len(toks) // 2
    return " ".join(toks[:k]) + "\n" + " ".join(toks[k:])


# ------------------------------------------------------------------ timing -----
def _estimate_words(text: str, a: float, b: float) -> list[dict]:
    """Character-weighted word times for a line without a word clock (flagged, never faked)."""
    toks = tokens(text)
    if not toks:
        return []
    weights = [max(1, len(norm_word(t))) for t in toks]
    total = float(sum(weights))
    t, out = float(a), []
    for tok, w in zip(toks, weights):
        d = (float(b) - float(a)) * w / total
        out.append({"word": tok, "a": t, "b": t + d})
        t += d
    return out


def _aligned(text: str, words: list[dict]) -> list[dict] | None:
    """The line's word clock in the text's token order, or None when it does not line up.

    edge-tts does not always emit one WordBoundary per word: a figure like `15.6×` arrives as
    `15` `·` `6` `×`, and `11,960 dollars` can arrive as one boundary.  So the match is done
    on the two normalised character streams (`15.6×` -> `156`), and each text token keeps the
    span of every clock entry that covers its characters.
    """
    toks = tokens(text)
    if not words:
        return None
    want = [norm_word(t) for t in toks]
    clock = [norm_word(w.get("word", "")) for w in words]
    if "".join(want) != "".join(clock):
        return None
    # character span of every text token and of every clock entry in those two streams
    tok_span, pos = [], 0
    for norm in want:
        tok_span.append((pos, pos + len(norm)))
        pos += len(norm)
    clk_span, pos = [], 0
    for norm in clock:
        clk_span.append((pos, pos + len(norm)))
        pos += len(norm)
    out = []
    for (a, b), raw in zip(tok_span, toks):
        hit = [k for k, (c0, c1) in enumerate(clk_span) if c1 > c0 and c0 < b and c1 > a]
        if not hit:                       # punctuation-only token: it has no sound of its own
            prev = out[-1]["b"] if out else float(words[0]["a"])
            nxt = next((float(words[k]["a"]) for k in range(len(clk_span))
                        if clk_span[k][0] >= b and clk_span[k][1] > clk_span[k][0]), prev)
            out.append({"word": raw, "a": prev, "b": max(prev, nxt)})
            continue
        out.append({"word": raw,
                    "a": min(float(words[k]["a"]) for k in hit),
                    "b": max(float(words[k]["b"]) for k in hit)})
    return out


def line_window(line: dict, cut: dict | None = None, *, lead=SUB_LEAD_S, tail=SUB_TAIL_S):
    """The subtitle window this line was gated on, or the one its duration implies."""
    start = float(line.get("start") or 0.0)
    dur = float(line.get("dur_hint") or line.get("dur") or 0.0)
    sub = line.get("sub")
    a, b = (float(sub[0]), float(sub[1])) if sub else (start - lead, start + dur + tail)
    if cut:
        a, b = max(a, float(cut["t0"])), min(b, float(cut.get("t1", b)))
    return round(a, 4), round(b, 4)


def cues_for_line(line: dict, cut: dict | None = None) -> list[dict]:
    """One narration line -> its cues, each `{start, end, text, source}`."""
    text = str(line.get("text") or "").strip()
    if not text:
        return []
    w0, w1 = line_window(line, cut)
    toks = tokens(text)
    words = _aligned(text, line.get("words") or [])
    source = "measured" if words else "estimated"
    start = float(line.get("start") or 0.0)
    if not words:
        # the clock stays relative to the line, like a measured one: `start` is added below
        words = _estimate_words(text, w0 - start, w1 - start)
    ranges = cue_ranges(text)

    raw = []
    for a, b in ranges:
        t0 = start + float(words[a]["a"])
        t1 = start + float(words[b]["b"])
        raw.append([t0, t1, " ".join(toks[a:b + 1])])
    if not raw:
        return []
    # the line's own window owns its ends: the first cue carries the gated lead, the last one
    # the gated tail (that is what the audio gates certified).
    raw[0][0] = min(raw[0][0], w0) if not line.get("sub") else w0
    raw[-1][1] = max(raw[-1][1], w1) if not line.get("sub") else w1

    cues: list[dict] = []
    for k, (t0, t1, txt) in enumerate(raw):
        a = t0 - (0.0 if k == 0 else CUE_LEAD_S)
        b = t1 + (0.0 if k == len(raw) - 1 else CUE_TAIL_S)
        a, b = max(w0, a), min(w1, b)
        if cues:
            a = max(a, cues[-1]["end"] + MIN_GAP_S)
        if a >= w1 - 0.05:
            # the shot is over before this cue could start: its words stay, in the last cue
            # (a caption may show them for less time; it may never drop them)
            cues[-1]["text"] = (cues[-1]["text"] + " " + txt).strip()
            continue
        if k < len(raw) - 1:                     # never run into the next cue's first word
            nxt = start + float(words[ranges[k + 1][0]]["a"]) - MIN_GAP_S
            if nxt > a + 0.2:
                b = min(b, nxt)
        if b - a < MIN_CUE_S:
            b = min(w1, a + MIN_CUE_S)
        cues.append({"start": round(a, 3), "end": round(b, 3), "text": txt, "source": source})
    return [c for c in cues if c["end"] > c["start"]]


def cuts_by_line(lines: list[dict], cuts: list[dict] | None) -> dict:
    """line id -> the cut it sits in (by the line's own `cut` id, else by its start time)."""
    out = {}
    cuts = cuts or []
    for ln in lines:
        cid = ln.get("cut")
        hit = next((c for c in cuts if c.get("id") == cid), None)
        if hit is None:
            t = float(ln.get("start") or 0.0)
            hit = next((c for c in cuts if float(c.get("t0", 0)) <= t + 1e-6
                        <= float(c.get("t1", 1e9))), None)
        if hit is not None:
            out[ln.get("id")] = hit
    return out


def cues_for_lines(lines: list[dict], cuts: list[dict] | None = None) -> list[dict]:
    """Every line's cues, in time order, with the line id attached."""
    by_id = cuts_by_line(lines, cuts)
    out = []
    for ln in sorted(lines, key=lambda x: float(x.get("start") or 0.0)):
        for c in cues_for_line(ln, by_id.get(ln.get("id"))):
            c["id"] = ln.get("id")
            out.append(c)
    return out


# ------------------------------------------------------------------ output -----
def render_srt(cues: list[dict]) -> str:
    """Cues -> the `.srt` document (UTF-8, LF; YouTube reads both this and CRLF)."""
    blocks = []
    for i, c in enumerate(cues, 1):
        blocks.append(f"{i}\n{fmt_ts(c['start'])} --> {fmt_ts(c['end'])}\n{wrap(c['text'])}")
    return "\n\n".join(blocks) + "\n" if blocks else ""


def stats(cues: list[dict]) -> dict:
    """What the file says about itself: cues, words, reading speed, the slowest cue."""
    words = sum(len(tokens(c["text"])) for c in cues)
    dur = sum(max(0.0, c["end"] - c["start"]) for c in cues)
    cps = [len(c["text"]) / max(0.2, c["end"] - c["start"]) for c in cues]
    est = sum(1 for c in cues if c.get("source") != "measured")
    return {"cues": len(cues), "words": words, "span_s": round(dur, 2),
            "first_s": round(cues[0]["start"], 2) if cues else None,
            "last_s": round(cues[-1]["end"], 2) if cues else None,
            "max_cps": round(max(cps), 1) if cps else None,
            "over_cps": sum(1 for x in cps if x > CPS_WARN),
            "estimated": est}


def parse_srt(text: str) -> list[dict]:
    """The inverse of `render_srt`, for tests and for anyone checking an uploaded file."""
    out = []
    for block in re.split(r"\n\s*\n", str(text).strip()):
        rows = [r for r in block.splitlines() if r.strip()]
        if len(rows) < 2:
            continue
        m = re.fullmatch(r"\s*(\S+)\s*-->\s*(\S+)\s*", rows[1])
        if not m:
            continue
        out.append({"start": parse_ts(m.group(1)), "end": parse_ts(m.group(2)),
                    "text": " ".join(rows[2:])})
    return out


def write_srt(path, cues: list[dict]) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(render_srt(cues), encoding="utf-8")
    return p


# --------------------------------------------------------------- run input -----
def lines_from_plan(plan: dict) -> tuple[list[dict], list[dict]]:
    """The lines and cuts of a written plan.json (episode_builder's own document)."""
    return list(plan.get("lines") or []), list(plan.get("cuts") or [])


def from_build(build_dir, audio: dict | None = None) -> tuple[list[dict], list[dict], str]:
    """The narration lines of a finished (or partial) run, with whatever clock it wrote.

    Prefers the mix's own report (`audio_report.json`, whose `sub` windows the audio gates
    certified) and falls back to the plan; the word clock comes from `plan_audio.json` (what
    the synthesiser actually placed) and then from `plan.json`.  Returns (lines, cuts, why).
    """
    bd = Path(build_dir)
    audio = audio or {}
    report_path = audio.get("report")
    lines, cuts, why = [], [], "plan"
    if report_path and Path(report_path).is_file():
        rep = json.loads(Path(report_path).read_text(encoding="utf-8"))
        lines = list(rep.get("lines") or [])
        words_src = Path(report_path).parent / "plan_audio.json"
        if not words_src.is_file():
            words_src = bd / "plan.json"
        if words_src.is_file():
            doc = json.loads(words_src.read_text(encoding="utf-8"))
            clock = {ln.get("id"): ln.get("words") or [] for ln in doc.get("lines") or []}
            cuts = list(doc.get("cuts") or [])
            for ln in lines:
                ln.setdefault("words", clock.get(ln.get("id")) or [])
        why = "audio report"
    if not lines:
        pp = bd / "plan.json"
        if pp.is_file():
            doc = json.loads(pp.read_text(encoding="utf-8"))
            lines, cuts = lines_from_plan(doc)
            why = "plan"
    return lines, cuts, why


def build_for_run(build_dir, out_path, audio: dict | None = None, lang: str = SRT_LANG) -> dict:
    """Write `<id>.<lang>.srt` for a run and return what it contains (empty when no narration)."""
    lines, cuts, why = from_build(build_dir, audio)
    cues = cues_for_lines(lines, cuts)
    if not cues:
        return {"path": None, "lang": lang, "source": why, "cues": 0}
    p = write_srt(Path(out_path), cues)
    st = stats(cues)
    st.update(path=str(p), lang=lang, source=why)
    return st


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="narration plan -> .srt (no audio, no network)")
    ap.add_argument("--plan", help="a plan.json (or a build dir holding plan.json)")
    ap.add_argument("--build", help="a build/<id>/ dir written by episode_builder")
    ap.add_argument("--out", required=True)
    ap.add_argument("--print", action="store_true", help="print the file after writing it")
    a = ap.parse_args(argv)
    if a.build:
        st = build_for_run(a.build, a.out)
    else:
        p = Path(a.plan)
        if p.is_dir():
            p = p / "plan.json"
        doc = json.loads(p.read_text(encoding="utf-8"))
        cues = cues_for_lines(*lines_from_plan(doc))
        st = dict(stats(cues), path=str(write_srt(a.out, cues)))
    print(json.dumps(st, ensure_ascii=False))
    if a.print:
        print(Path(st["path"]).read_text(encoding="utf-8"))
    return 0 if st.get("cues") else 2


if __name__ == "__main__":
    sys.exit(main())
