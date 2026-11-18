"""Narration -> timeline (AUDIO FIRST).

The story carries the script as lines; each line is cut into caption-sized
chunks (<= ``captions.max_words`` words, <= ``captions.max_chars`` characters).
Every chunk is one TTS unit, so its start/end are measured, not guessed.
Words inside a chunk are spread by an estimated syllable weight -- phrase
sync is exact, word sync is a linear estimate (logged as ``word_source``).

story["narration"] = {
  "voice": "M1", "lang": "en", "speed": 1.22,
  "lines": [{"id": "hook", "text": "Smart glasses, inside an exam hall."}, ...]
}
story["segments"] = [{"id": "s1", "kind": "stock"|"cutaway", "narr": ["hook"], ...}, ...]

Timing rules (seconds, all overridable under story["timing"]):
  lead_in   0.30  before the first word
  comma_gap 0.10  between chunks of the same line
  line_gap  0.20  between lines
  seg_gap   0.26  extra silence where one visual segment hands over to the next
  tail      0.70  after the last word (the loop / CTA beat)
  min_seg   {"stock": 1.6, "cutaway": 4.0}  a visual never gets shorter
"""
from __future__ import annotations

import re

DEFAULTS = {"lead_in": 0.30, "comma_gap": 0.10, "line_gap": 0.20, "seg_gap": 0.26, "tail": 0.70,
            "min_seg": {"stock": 1.6, "cutaway": 4.0}}

_VOWEL = "aeiouy"


def syllables(word: str) -> int:
    """Rough English syllable count (vowel groups, silent final e)."""
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 1
    n = len(re.findall(rf"[{_VOWEL}]+", w))
    if w.endswith("e") and not w.endswith(("le", "ee")) and n > 1:
        n -= 1
    return max(1, n)


def split_words(text: str) -> list[str]:
    return [w for w in re.split(r"\s+", text.strip()) if w]


def chunk_line(text: str, max_words: int = 9, max_chars: int = 46) -> list[str]:
    """Cut a line into caption chunks at clause boundaries, then by size.

    A caption card is read in 1.5-3 s; anything longer splits at the nearest
    comma, and a clause with no comma splits into balanced halves so the card
    never breaks mid-phrase."""
    text = " ".join(split_words(text))
    if len(split_words(text)) <= max_words and len(text) <= max_chars:
        return [text]
    parts = [p.strip() for p in re.split(r"(?<=[,;:])\s+", text) if p.strip()]
    out = []
    for p in parts:
        ws = split_words(p)
        if len(ws) <= max_words and len(p) <= max_chars:
            out.append(p)
            continue
        # balanced split on the longest allowed prefix
        while ws:
            take = min(len(ws), max_words)
            while take > 1 and len(" ".join(ws[:take])) > max_chars:
                take -= 1
            out.append(" ".join(ws[:take]))
            ws = ws[take:]
    return out


def _word_times(text: str, t0: float, t1: float) -> list[dict]:
    ws = split_words(text)
    if not ws:
        return []
    wts = [syllables(w) + 0.6 for w in ws]          # +0.6: the pause after a word
    tot = sum(wts)
    span = max(0.05, (t1 - t0) - 0.05)
    out, acc = [], 0.0
    for w, wt in zip(ws, wts):
        a = t0 + span * acc / tot
        b = t0 + span * (acc + wt) / tot
        out.append({"w": w, "t0": round(a, 3), "t1": round(b, 3)})
        acc += wt
    return out


def build(story: dict, chunk_durs: dict[str, float]) -> dict:
    """chunk_durs: {chunk_id: measured seconds} -> full timeline dict."""
    t = {**DEFAULTS, **(story.get("timing") or {})}
    t["min_seg"] = {**DEFAULTS["min_seg"], **(t.get("min_seg") or {})}
    cp = story.get("captions") or {}
    maxw, maxc = int(cp.get("max_words", 9)), int(cp.get("max_chars", 46))
    narr = story.get("narration") or {}
    lines = narr.get("lines") or []
    segs = story.get("segments") or []
    seg_of_line = {}
    for s in segs:
        for lid in (s.get("narr") or []):
            seg_of_line[lid] = s["id"]
    chunks, clock = [], float(t["lead_in"])
    prev_line, prev_seg = None, None
    for li, line in enumerate(lines):
        for ci, text in enumerate(chunk_line(line["text"], maxw, maxc)):
            cid = f"{line['id']}_{ci}"
            dur = float(chunk_durs[cid])
            is_new_line = prev_line is not None and line["id"] != prev_line
            is_new_seg = prev_seg is not None and seg_of_line.get(line["id"], prev_seg) != prev_seg
            if chunks:
                clock += float(t["seg_gap"] if is_new_seg else (t["line_gap"] if is_new_line else t["comma_gap"]))
            chunks.append({"id": cid, "line": line["id"], "seg": seg_of_line.get(line["id"]), "text": text,
                           "t0": round(clock, 3), "t1": round(clock + dur, 3), "dur": round(dur, 3),
                           "words": _word_times(text, clock, clock + dur)})
            clock += dur
            prev_line, prev_seg = line["id"], seg_of_line.get(line["id"], prev_seg)
    end_voice = clock
    total = round(end_voice + float(t["tail"]), 3)

    # segment windows: first chunk in -> next segment's first chunk (or the tail)
    out_segs = []
    for s in segs:
        mine = [c for c in chunks if c["seg"] == s["id"]]
        if not mine:
            raise ValueError(f"segment {s['id']} has no narration chunk (narr={s.get('narr')})")
        s2 = dict(s)
        s2["t0"] = round(mine[0]["t0"] - (float(t["lead_in"]) if not out_segs else float(t["seg_gap"]) * 0.5), 3)
        s2["t0"] = max(0.0, s2["t0"])
        s2["voice_t0"], s2["voice_t1"] = mine[0]["t0"], mine[-1]["t1"]
        s2["chunks"] = [c["id"] for c in mine]
        out_segs.append(s2)
    for i, s in enumerate(out_segs):
        s["t1"] = out_segs[i + 1]["t0"] if i + 1 < len(out_segs) else total
        s["t1"] = round(s["t1"], 3)
        s["dur"] = round(s["t1"] - s["t0"], 3)
        # "from": a line id (or chunk id) + "lead": seconds -> an absolute window
        for key in ("overlay", "note"):
            if not isinstance(s.get(key), list):
                continue
            resolved = []
            for item in s[key]:
                it = dict(item)
                if it.get("from"):
                    hit = next((c for c in chunks if c["line"] == it["from"] or c["id"] == it["from"]), None)
                    if hit is None:
                        raise ValueError(f"segment {s['id']} {key} 'from' {it['from']!r} matches no line")
                    it["t0"] = round(max(s["t0"], hit["t0"] - float(it.get("lead", 0.0))), 3)
                    it["t1"] = round(s["t1"], 3)
                resolved.append(it)
            s[key] = resolved
        mn = float(t["min_seg"].get(s["kind"], 0.0))
        if s["dur"] < mn:                      # hold the last frame, never squeeze the voice
            s["dur"] = round(mn, 3)
            s["t1"] = round(s["t0"] + mn, 3)
    for i in range(1, len(out_segs)):          # re-flow so the windows stay contiguous
        if out_segs[i]["t0"] < out_segs[i - 1]["t1"]:
            out_segs[i]["t0"] = out_segs[i - 1]["t1"]
            out_segs[i]["dur"] = round(out_segs[i]["t1"] - out_segs[i]["t0"], 3)
    total = out_segs[-1]["t1"] if out_segs else total
    wpm = 60.0 * sum(len(split_words(c["text"])) for c in chunks) / max(0.1, end_voice - float(t["lead_in"]))
    return {"chunks": chunks, "segments": out_segs, "duration_s": round(float(total), 3),
            "end_voice": round(end_voice, 3), "word_source": "chunk-measured + syllable-weighted words",
            "wpm": round(wpm, 1), "n_words": sum(len(split_words(c["text"])) for c in chunks),
            "timing": t}
