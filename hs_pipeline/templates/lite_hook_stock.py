"""hs_lite_stock — the light-token template: one JSON script -> a 9:16 short.

Owner brief (2026-11-18): a cheap, repeatable format that needs no per-episode
part coordinates. The writer authors ONE file (`stories/lite/<id>.json`,
`format: hs_lite_stock_v1`) and this module assembles everything else:

    0.0 - ~3 s   one high-quality 3D/cutaway hook image (also the thumbnail)
    3 s  - end   real stock photos/clips with FlipCut-grade camera moves + 1-2
                 emphasis overlays, word-synced captions, TTS narration + SFX,
                 -14 LUFS mix

v2 (2026-11-18, user feedback "FlipCut 모듈 카피한 영상만큼 퀄리티 더 높여"):

  * **word-synced karaoke captions** — every line is aligned to its own TTS wav
    (faster-whisper `word_timestamps`, script-snapped with `amp.align.
    snap_to_script`; energy-onset + syllable-weight fallback when no ASR is
    installed). Captions are shown as 1-3 word chunks and the word being spoken
    turns accent-coloured, exactly like current Shorts/Reels captions.
  * **snap-burst camera** — a linear Ken Burns ramp is replaced by the FlipCut
    grammar (`work/ggt_v2/camera_burst.py`): a 0.5-0.7 s smootherstep burst that
    carries the whole travel and lands on the composition, then a micro creep for
    the rest of the beat, plus a 3 % zoom punch and a 2-frame flash on each cut.
  * **SFX layer** — synthesized whoosh/pop/impact events (ported from FlipCut's
    `modules/narrate._sfx_bank`, CC0-safe: generated, no files) at every cut, on
    overlay entrances and on the hook/payoff, mixed under the TTS to -14 LUFS.
  * **typography** — Montserrat ExtraBold 1-3 word cards, white base with amber
    active word, soft two-layer shadow (blurred black + hard outline) so the text
    reads on any frame, kept out of the bottom 15 %.

Reuse (no new media engine here):
  amp/tts.py       Supertonic synthesis + cache
  amp/align.py     ASR word timings + script snapping (difflib)
  amp/audio.py     PCM read, silence trim, compression + -14 LUFS normalise
  amp/captions.py  chunking rules (1-3 words, punctuation breaks, font fit)
  amp/render.py    raw RGB -> ffmpeg (libx264/aac, grain, ASS burn)

CLI: python3 tools/lite_episode.py stories/lite/hs_104_lite_stock.json
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import wave
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC_FORMAT = "hs_lite_stock_v1"
FONT_DIR = ROOT / "assets" / "fonts"
CAPTION_FONT = "Montserrat ExtraBold"
CAPTION_FONT_FILE = FONT_DIR / "Montserrat-ExtraBold.ttf"

DEFAULTS = {
    "fps": 30,
    "size": [1080, 1920],
    "voice": "M1",
    "lang": "en",
    "speed": 1.0,
    "lead_in": 0.15,        # silence before the line inside its beat
    "pad": 0.52,            # silence after the line before the next cut
    "min_beat": 2.2,        # a still image never flashes shorter than this
    "scrim": 150,           # bottom scrim alpha for caption legibility
    "crossfade": 0.0,       # lite mode cuts hard (Shorts pacing)
    "caption_accent": "amber",
    "asr_model": "base.en",
}
CAPTION = {"chunk_words": 3, "chunk_chars": 22, "max_px": 950, "sizes": [104, 96, 88, 80, 72],
           "outline": 7, "shadow": 2, "margin_v": 470, "y": 1368,
           "primary": "&H00FFFFFF", "outline_c": "&H00101010",
           "amber": "&H0000C8FF", "cyan": "&H00FFE08A"}
PLAY = (1080, 1920)          # ASS canvas: every coordinate below is in this space
OVERLAY_COLORS = {"amber": "&H0000C8FF", "cyan": "&H00FFE08A", "white": "&H00FFFFFF"}
SAFE_BOTTOM = 0.85          # captions/overlays never enter the bottom 15 %

# FlipCut camera grammar (ggt_v2/camera_burst.py, measured on the channel):
# a move is one 0.38-1.25 s smootherstep excursion that lands on the
# composition; holds drift (creep) instead of freezing.
MOTION = {"lead": 0.10, "burst": 0.58, "burst_min": 0.30, "burst_max": 0.85,
          "creep": 0.014,       # extra travel, as a fraction, during the crease after the burst
           "drift_zoom": 0.050,  # relative zoom amplitude of the hold's slow breath
           "drift_pan": 0.010,   # pan amplitude of the hold's slow push
          "punch": 0.028,       # zoom punch on the cut
          "punch_s": 0.16,
          "flash": 0.085,       # white flash alpha on the cut (2-3 frames)
          "flash_s": 0.075}
SFX_MIX = {"cut": -18.0, "hook": -11.0, "payoff": -12.5, "overlay": -15.0,
           "bed_db": -47.0,      # room tone (dBFS RMS): no digital silence anywhere
           "sfx_total": -3.0}    # cap on the summed SFX level vs voice (dB)


# ---------------------------------------------------------------- spec

def ensure_ffmpeg() -> str:
    """amp/render call `ffmpeg` by name; on this workspace it lives in /workspace/bin."""
    if shutil.which("ffmpeg"):
        return "ffmpeg"
    for cand in (Path("/workspace/bin"), ROOT / "bin"):
        if (cand / "ffmpeg").exists():
            os.environ["PATH"] = f"{cand}:{os.environ.get('PATH', '')}"
            return str(cand / "ffmpeg")
    raise RuntimeError("ffmpeg not found")


def load(path) -> dict:
    """Read + validate one lite script. Raises ValueError on an unusable spec."""
    p = Path(path)
    spec = json.loads(p.read_text())
    if spec.get("format") != SPEC_FORMAT:
        raise ValueError(f"{p}: format must be {SPEC_FORMAT}")
    if not spec.get("beats"):
        raise ValueError(f"{p}: no beats")
    for k, v in DEFAULTS.items():
        spec.setdefault(k, v)
    ids = set()
    for i, b in enumerate(spec["beats"]):
        b.setdefault("id", f"b{i + 1:02d}")
        if b["id"] in ids:
            raise ValueError(f"duplicate beat id {b['id']}")
        ids.add(b["id"])
        kind = b.get("kind", "image")
        if kind not in ("image", "video"):
            raise ValueError(f"{b['id']}: kind must be image|video")
        if not b.get("src"):
            raise ValueError(f"{b['id']}: src missing")
        if not (ROOT / b["src"]).exists():
            raise ValueError(f"{b['id']}: src not found: {b['src']}")
        if not b.get("line"):
            raise ValueError(f"{b['id']}: line (narration) missing")
        b["kind"] = kind
        b["caption"] = b.get("caption") or b["line"]
        b.setdefault("caption_mode", spec.get("caption_mode", "line"))
        kb = b.setdefault("kb", {})
        kb.setdefault("zoom", [1.0, 1.10])
        kb.setdefault("pan", [[0.5, 0.5], [0.5, 0.5]])
        if len(kb["zoom"]) != 2 or len(kb["pan"]) != 2:
            raise ValueError(f"{b['id']}: kb.zoom/kb.pan take 2 values each")
        mo = b.setdefault("motion", {})
        mo.setdefault("mode", spec.get("motion_mode", "burst"))
        for k, v in MOTION.items():
            mo.setdefault(k, v)
        if mo["mode"] not in ("burst", "linear"):
            raise ValueError(f"{b['id']}: motion.mode must be burst|linear")
        for ov in b.get("overlays", []):
            if ov["type"] not in ("box", "arrow"):
                raise ValueError(f"{b['id']}: overlay type must be box|arrow")
    return spec


# ---------------------------------------------------------------- timing

def greater(a, b):
    return a if a > b else b


def _wav_len(path) -> float:
    with wave.open(str(path)) as f:
        return f.getnframes() / float(f.getframerate())


def _speech_len(path) -> float:
    """Trimmed speech length (Supertonic pads a little silence at both ends)."""
    from amp.audio import read_pcm, trim_silence
    x = read_pcm(path)
    return len(trim_silence(x)) / 48000.0


def synthesize(spec, workdir) -> list[dict]:
    """One wav per beat line, through amp.tts (cached by text+voice+speed)."""
    from amp import tts
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    items = [{"text": b["line"], "out": str(workdir / f"line_{b['id']}.wav")} for b in spec["beats"]]
    tts.synthesize(items, spec["voice"], spec["lang"], spec["speed"], workdir)
    return items


def plan(spec, wavs) -> dict:
    """Beat windows from the trimmed line lengths.

    Each beat: [start, end) with the line placed at start+lead_in; a beat is at
    least `min_beat` long so stills never flash, and the next cut waits for the
    line plus `pad`. Cuts therefore land right before the next sentence starts.
    """
    beats, t = [], 0.0
    for b, w in zip(spec["beats"], wavs):
        d = _speech_len(w["out"])
        say_at = t + float(b.get("lead_in", spec["lead_in"]))
        say_end = say_at + d
        end = max(say_end + float(b.get("pad", spec["pad"])), t + float(b.get("min_beat", spec["min_beat"])))
        if b.get("hold_s"):
            end = max(end, t + float(b["hold_s"]))
        beats.append({**{k: v for k, v in b.items() if k != "line"}, "line": b["line"], "wav": w["out"],
                      "start": round(t, 3), "end": round(end, 3), "say_at": round(say_at, 3),
                      "say_end": round(say_end, 3), "speech_s": round(d, 3)})
        t = end
    return {"beats": beats, "total": round(t, 3), "fps": int(spec["fps"])}


# ---------------------------------------------------------------- word alignment

_WHISPER_WORKER = r'''
import sys, json, subprocess, numpy as np
from faster_whisper import WhisperModel
job = json.load(open(sys.argv[1]))
m = WhisperModel(job["model"], device="cpu", compute_type="int8", cpu_threads=2)
out = []
for it in job["items"]:
    pcm = subprocess.run(["ffmpeg","-v","error","-i",it["wav"],"-f","s16le","-ac","1","-ar","16000","-"],
                         capture_output=True, check=True).stdout
    a = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
    segs, _ = m.transcribe(a, word_timestamps=True, language=job["lang"], beam_size=1,
                           condition_on_previous_text=False)
    out.append([{"w": w.word.strip(), "s": round(w.start, 3), "e": round(w.end, 3)}
                for s in segs for w in s.words])
json.dump(out, open(sys.argv[2], "w"))
'''


@lru_cache(maxsize=1)
def _whisper_python() -> str | None:
    """Interpreter that can `import faster_whisper` (system python here)."""
    import importlib.util
    if importlib.util.find_spec("faster_whisper"):
        return sys.executable
    for cand in ("/workspace/venv-whisper/bin/python", "/workspace/venv-supertonic/bin/python"):
        if not Path(cand).exists():
            continue
        r = subprocess.run([cand, "-c", "import faster_whisper"], capture_output=True)
        if r.returncode == 0:
            return cand
    return None


def _asr_lines(items, lang, model, workdir) -> list[list[dict]] | None:
    """Word timings for several wavs in one model load; None when ASR is unavailable."""
    py = _whisper_python()
    if not py:
        return None
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    job = workdir / "asr_job.json"
    out = workdir / "asr_out.json"
    worker = workdir / "asr_worker.py"
    job.write_text(json.dumps({"items": [{"wav": str(it["wav"])} for it in items], "lang": lang, "model": model}))
    worker.write_text(_WHISPER_WORKER)
    try:
        subprocess.run([py, str(worker), str(job), str(out)], check=True, capture_output=True)
        return json.loads(out.read_text())
    except Exception:
        return None


def _syllables(word: str) -> int:
    w = re.sub(r"[^a-z]", "", word.lower())
    n = len(re.findall(r"[aeiouy]+", w))
    if w.endswith("e") and n > 1 and not w.endswith(("le", "ee", "ye")):
        n -= 1
    return max(1, n)


def _envelope(wav, hop=240):
    """RMS envelope at 5 ms (hop 240 @ 48 kHz), float 0..1."""
    import numpy as np
    from amp.audio import read_pcm, trim_silence
    x = trim_silence(read_pcm(wav)).astype(np.float32) / 32768.0
    n = len(x) // hop
    if n < 2:
        return np.zeros(1, np.float32), 0.0
    env = np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(axis=1))
    return env, len(x) / 48000.0


def _energy_align(wav, text) -> list[dict]:
    """Fallback: syllable weights place each word, then every boundary snaps to the
    nearest low-energy point (an onset/offset) within +-80 ms so it tracks the voice."""
    toks = text.split()
    if not toks:
        return []
    env, dur = _envelope(wav)
    if dur <= 0:
        return []
    hop_s = 0.005
    weights = [_syllables(t) + 0.6 * (len(t) / 6.0) for t in toks]
    tot = sum(weights)
    bounds, acc = [], 0.0
    for w in weights[:-1]:
        acc += w
        bounds.append(acc / tot * dur)
    snapped, prev = [], 0.02
    for b in bounds:
        i0 = max(1, int((b - 0.08) / hop_s))
        i1 = min(len(env) - 1, int((b + 0.08) / hop_s))
        idx = i0 + int(env[i0:i1 + 1].argmin()) if i1 > i0 else int(b / hop_s)
        t = min(max(idx * hop_s, prev + 0.04), dur - 0.04 * (len(bounds) - len(snapped)))
        snapped.append(t)
        prev = t
    edges = [0.0] + snapped + [dur]
    return [{"w": t, "s": round(edges[i], 3), "e": round(max(edges[i + 1], edges[i] + 0.04), 3)}
            for i, t in enumerate(toks)]


def _snap_boundaries(ws, wav, dur, win=0.05) -> list[dict]:
    """Pull each word boundary onto a local energy minimum (±`win` s) when there is
    a clear dip there — asr timestamps are approximate (and stretched on short
    clips), so this is what puts the cue on the actual syllable."""
    import numpy as np
    from amp.audio import read_pcm, trim_silence
    if not ws:
        return ws
    x = trim_silence(read_pcm(wav)).astype(np.float32) / 32768.0
    hop = 240
    n = len(x) // hop
    if n < 4:
        return ws
    env = np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(axis=1))
    out = []
    prev_end = 0.0
    for i, w in enumerate(ws):
        s = max(prev_end + 0.02, float(w["s"]))
        i0 = max(1, int((s - win) / 0.005))
        i1 = min(n - 2, int((s + win) / 0.005))
        if i1 > i0:
            seg = env[i0:i1 + 1]
            j = int(seg.argmin())
            if seg[j] < 0.85 * float(seg.max()):
                s = (i0 + j) * 0.005
        s = min(max(s, prev_end + 0.02), max(0.0, dur - 0.05))
        e = max(min(float(w["e"]), dur), s + 0.04)
        if i + 1 < len(ws):
            e = min(max(e, s + 0.04), max(s + 0.04, float(ws[i + 1]["s"])))
        else:
            e = min(dur, e)
        out.append({"w": w["w"], "s": round(s, 3), "e": round(max(e, s + 0.04), 3)})
        prev_end = e
    return out


def _fit_to_speech(ws, dur) -> list[dict]:
    """Linear-map ASR times onto the line's real speech span.

    Whisper's word timestamps are approximate and stretch on short clips (a 1.9 s
    line can come back as 2.2 s), so the first word is pinned to 0 and the last to
    the trimmed speech length before anything else is measured.
    """
    if not ws:
        return ws
    a0 = min(w["s"] for w in ws)
    a1 = max(w["e"] for w in ws)
    if a1 - a0 < 0.08 or dur <= 0:
        return ws
    k = dur / (a1 - a0)
    return [{"w": w["w"], "s": round((w["s"] - a0) * k, 3), "e": round((w["e"] - a0) * k, 3)} for w in ws]


def align(spec, planned, workdir) -> dict:
    """Word-level timings for every beat line (absolute seconds).

    Cache: cache/align/<sha1(line|lang|wav bytes)>.json, so a re-render reuses the
    alignment. ASR words are snapped to the script (`amp.align.snap_to_script`):
    captions must show the script, timed by the words whisper actually heard.
    """
    cache = ROOT / "cache" / "align"
    cache.mkdir(parents=True, exist_ok=True)
    items = []
    for b in planned["beats"]:
        data = Path(b["wav"]).read_bytes()
        key = hashlib.sha1(f"{b['line']}|{spec['lang']}|v2|".encode() + data).hexdigest()[:16]
        items.append({"beat": b["id"], "wav": Path(b["wav"]), "line": b["line"], "say_at": b["say_at"],
                      "dur": b["speech_s"], "cache": cache / f"{key}.json"})
    todo = [it for it in items if not it["cache"].exists()]
    if todo:
        lang = spec["lang"]
        model = spec.get("asr_model") or ("base.en" if lang == "en" else "small")
        asr = _asr_lines(todo, lang, model, Path(workdir) / "asr")
        from amp.align import merge_fragments, snap_to_script
        for i, it in enumerate(todo):
            ws = (asr[i] if asr and i < len(asr) else []) or []
            if ws:
                ws = merge_fragments(ws)
                snapped, fixed = snap_to_script(ws, [(it["line"], 0.0, it["dur"] + 0.4)])
                ntok = max(1, len(it["line"].split()))
                snapped = _fit_to_speech(snapped, it["dur"])
                snapped = _snap_boundaries(snapped, it["wav"], it["dur"])
                rec = {"words": snapped, "matched": round(1 - fixed / ntok, 3), "source": "asr"}
            else:
                rec = {"words": _energy_align(it["wav"], it["line"]), "matched": 0.0, "source": "energy"}
            it["cache"].write_text(json.dumps(rec))
    words, sources, matched = [], {}, []
    by_beat = {}
    for it in items:
        rec = json.loads(it["cache"].read_text())
        ws = [{"w": w["w"], "s": round(float(w["s"]) + it["say_at"], 3),
               "e": round(float(w["e"]) + it["say_at"], 3), "beat": it["beat"]} for w in rec["words"]]
        by_beat[it["beat"]] = ws
        words += ws
        sources[it["beat"]] = rec["source"]
        matched.append(float(rec.get("matched", 0.0)))
    words.sort(key=lambda w: w["s"])
    return {"words": words, "by_beat": by_beat, "source": sources,
            "matched": round(sum(matched) / len(matched), 3) if matched else 0.0,
            "asr": "asr" if all(v == "asr" for v in sources.values()) else "mixed"}


# ---------------------------------------------------------------- captions (ASS)

def _t(s: float) -> str:
    s = max(0.0, s)
    h = int(s // 3600)
    return f"{h}:{int(s % 3600 // 60):02d}:{s % 60:05.2f}"


def _font(size: int):
    from PIL import ImageFont
    return ImageFont.truetype(str(CAPTION_FONT_FILE), size)


def two_lines(text: str, line_chars: int, fits) -> str:
    """Balanced 2-line split (never a one-word orphan line)."""
    text = re.sub(r"\s+", " ", text).strip().upper()
    if fits(text):
        return text
    ws = text.split()
    best = None
    for i in range(1, len(ws)):
        a, b = " ".join(ws[:i]), " ".join(ws[i:])
        if len(b.split()) < 1:
            continue
        score = abs(len(a) - len(b)) + (8 if len(b.split()) == 1 else 0)
        if best is None or score < best[0]:
            best = (score, a, b)
    return best[1] + r"\N" + best[2] if best else text


def _fit_size(words: list[dict], start=None) -> int:
    """Largest caption size whose chunk fits max_px with the real font."""
    text = " ".join(w["w"] for w in words).upper()
    for s in ([start] if start else []) + CAPTION["sizes"]:
        if _font(s).getlength(text) <= CAPTION["max_px"]:
            return s
    return CAPTION["sizes"][-1]


def caption_cards(spec, planned) -> list[dict]:
    """Authored-caption cards (one per beat line window) — used when a beat sets
    `caption_mode: "authored"`, and kept for the phrase-card QC path."""
    cards = []
    for b in planned["beats"]:
        size = int(b.get("caption_size", CAPTION["sizes"][1]))
        while True:
            fits = lambda s, f=_font(size): f.getlength(s) <= CAPTION["max_px"]
            text = two_lines(b["caption"], CAPTION["chunk_chars"] + 6, fits)
            lines = text.split(r"\N")
            if size <= 44 or max(_font(size).getlength(l) for l in lines) <= CAPTION["max_px"]:
                break
            size -= 2
        cards.append({"text": text, "size": size, "start": round(b["say_at"] - 0.08, 3),
                      "end": round(min(b["end"] - 0.06, b["say_end"] + 0.45), 3), "beat": b["id"]})
    return cards


def karaoke_chunks(planned, aligned, max_words=None, max_chars=None) -> list[dict]:
    """1-3 word chunks from the aligned spoken words, with absolute word times.

    Chunks never span a beat; they break on punctuation (`amp.captions.chunk`) and
    on the font width, so a chunk is always readable as one card.
    """
    from amp.captions import chunk as chunker
    max_words = max_words or CAPTION["chunk_words"]
    max_chars = max_chars or CAPTION["chunk_chars"]
    out = []
    by_beat = aligned.get("by_beat", {})
    for b in planned["beats"]:
        ws = [dict(w) for w in by_beat.get(b["id"], []) if w["w"]]
        if not ws:
            continue
        if b.get("caption_mode") == "authored":
            out.append(_authored_chunk(b))
            continue
        fits = lambda s: _font(CAPTION["sizes"][-1]).getlength(s.upper()) <= CAPTION["max_px"]
        groups = chunker(ws, max_words=max_words, max_chars=max_chars, fits=fits)
        starts = [greater(b["start"] + 0.02, g[0]["s"] - 0.05) for g in groups]
        for gi, g in enumerate(groups):
            start = starts[gi] if gi == 0 else max(starts[gi], starts[gi - 1] + 0.12)
            if gi + 1 < len(groups):
                end = max(starts[gi + 1], start + 0.12)
            else:
                end = min(b["end"] - 0.04, max(g[-1]["e"] + 0.16, start + 0.3))
            starts[gi] = start
            out.append({"beat": b["id"], "words": g, "start": round(start, 3), "end": round(end, 3),
                        "text": " ".join(w["w"] for w in g).upper(), "size": _fit_size(g)})
    return out


def _authored_chunk(b) -> dict:
    """Authored `caption` text, timed across the beat's speech window by its own
    word count — used when the writer wants a punchier card than the line."""
    toks = b["caption"].split()
    a, z = b["say_at"], max(b["say_end"], b["say_at"] + 0.4)
    weights = [len(t) + 1 for t in toks]
    tot = sum(weights) or 1
    ws, t = [], a
    for tok, wt in zip(toks, weights):
        d = (z - a) * wt / tot
        ws.append({"w": tok, "s": round(t, 3), "e": round(t + d, 3), "beat": b["id"]})
        t += d
    return {"beat": b["id"], "words": ws, "start": round(a - 0.04, 3), "end": round(b["end"] - 0.04, 3),
            "text": b["caption"].upper(), "size": _fit_size(ws)}


def _chunk_states(ch) -> list[dict]:
    """Per-word highlight states inside one chunk: [start, end, active index]."""
    ws, out = ch["words"], []
    for i, w in enumerate(ws):
        s = greater(ch["start"], w["s"]) if i == 0 else max(ch["start"], w["s"])
        if i + 1 < len(ws):
            e = min(max(ws[i + 1]["s"], s + 0.05), ch["end"])
        else:
            e = ch["end"]
        if out and s < out[-1]["start"]:
            s = out[-1]["start"]
        if e <= s:
            e = s + 0.08
        out.append({"start": round(s, 3), "end": round(e, 3), "active": i})
    return out


def _markup(words, active, accent, base) -> str:
    parts = []
    for k, w in enumerate(words):
        if k:
            parts.append(" ")
        txt = w["w"].upper()
        if k == active:
            parts.append(r"{\1c" + accent + "}" + txt + r"{\1c" + base + "}")
        else:
            parts.append(txt)
    return "".join(parts)


def _box_path(rect):
    x, y, w, h = rect
    return f"m {x} {y} l {x + w} {y} {x + w} {y + h} {x} {y + h}"


def _arrow_path(a, b, head=62, shaft=24):
    """Filled arrow polygon: shaft rectangle + triangular head, in ASS px."""
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    ln = math.hypot(dx, dy) or 1.0
    ux, uy = dx / ln, dy / ln
    nx, ny = -uy, ux
    kx, ky = bx - ux * head, by - uy * head          # where the head starts
    p1 = (ax + nx * shaft / 2, ay + ny * shaft / 2)
    p2 = (kx + nx * shaft / 2, ky + ny * shaft / 2)
    p3 = (kx + nx * head * 0.62, ky + ny * head * 0.62)
    tip = (bx, by)
    p4 = (kx - nx * head * 0.62, ky - ny * head * 0.62)
    p5 = (kx - nx * shaft / 2, ky - ny * shaft / 2)
    p6 = (ax - nx * shaft / 2, ay - ny * shaft / 2)
    pts = [p1, p2, p3, tip, p4, p5, p6]
    d = "m " + " ".join(f"{int(px)} {int(py)}" for px, py in pts[:2])
    for px, py in pts[2:]:
        d += f" l {int(px)} {int(py)}"
    return d


def _ass_head() -> str:
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{CAPTION_FONT},{CAPTION["sizes"][1]},{CAPTION["primary"]},&H00FFFFFF,{CAPTION["outline_c"]},&H00000000,0,0,0,0,100,100,0.6,0,1,{CAPTION["outline"]},{CAPTION["shadow"]},5,0,0,0,1
Style: CapSh,{CAPTION_FONT},{CAPTION["sizes"][1]},&H00000000,&H00000000,&H00000000,&H00000000,0,0,0,0,100,100,0.6,0,1,0,0,5,0,0,0,1
Style: Mark,{CAPTION_FONT},60,&H00FFFFFF,&H00FFFFFF,&H00101010,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def build_ass(spec, planned, out_path, size=(1080, 1920), aligned=None) -> dict:
    """Karaoke caption chunks + the 1-2 emphasis overlays as one ASS file.

    Caption typography (2026-11-18): 1-3 words per card, white base, the word being
    spoken in accent colour, a soft blurred shadow layer under a hard outline, and
    a short pop-in on each new card. Everything sits above the bottom 15 % band.
    """
    W, H = PLAY
    accent = OVERLAY_COLORS.get(spec.get("caption_accent", "amber"), OVERLAY_COLORS["amber"])
    chunks = karaoke_chunks(planned, aligned or {"by_beat": {}}) if aligned else []
    cards = caption_cards(spec, planned)
    ev, overflow, caps = [], [], []
    y = CAPTION["y"]
    for ch in chunks:
        for st in _chunk_states(ch):
            body = _markup(ch["words"], st["active"], accent, CAPTION["primary"])
            plain = " ".join(w["w"] for w in ch["words"]).upper()
            pop = (f"\\fscx{108}\\fscy{108}\\t(0,95,\\fscx100\\fscy100)" if st["active"] == 0 else "")
            # soft shadow layer (blurred black, 2 px down) under the hard outline
            ev.append(f"Dialogue: 2,{_t(st['start'])},{_t(st['end'])},CapSh,,0,0,0,,"
                      f"{{\\an5\\pos({W // 2},{y + 3})\\fs{ch['size']}\\bord0\\shad0\\1a&H58&\\blur10}}{plain}")
            ev.append(f"Dialogue: 3,{_t(st['start'])},{_t(st['end'])},Cap,,0,0,0,,"
                      f"{{\\an5\\pos({W // 2},{y})\\fs{ch['size']}\\bord{CAPTION['outline']}"
                      f"\\shad{CAPTION['shadow']}{pop}}}{body}")
            caps.append({"beat": ch["beat"], "text": plain, "active": ch["words"][st["active"]]["w"],
                         "start": st["start"], "end": st["end"], "size": ch["size"]})
        if _font(ch["size"]).getlength(" ".join(w["w"] for w in ch["words"]).upper()) > CAPTION["max_px"]:
            overflow.append({"beat": ch["beat"], "line": ch["text"]})
    marks = []
    for b in planned["beats"]:
        for ov in b.get("overlays", []):
            at = b["start"] + float(ov.get("at", 0.35))
            dur = min(float(ov.get("dur", b["end"] - b["start"] - 0.4)), b["end"] - at - 0.05)
            if dur <= 0.15:
                continue
            col = OVERLAY_COLORS.get(ov.get("color", "amber"), OVERLAY_COLORS["amber"])
            x, yy, w, h = ov.get("rect", [0.1, 0.1, 0.2, 0.2])
            if (yy + h) > SAFE_BOTTOM:
                raise ValueError(f"{b['id']}: overlay box reaches the bottom band")
            if ov["type"] == "box":
                path = _box_path((int(x * W), int(yy * H), int(w * W), int(h * H)))
                ev.append(f"Dialogue: 1,{_t(at)},{_t(at + dur)},Mark,,0,0,0,,"
                          f"{{\\an7\\p1\\bord8\\shad3\\1a&HFF&\\3c{col}\\4c&H00101010&\\4a&H50&\\fad(120,140)}}{path}")
            else:
                a = ov.get("from", [0.5, 0.4])
                t2 = ov.get("to", [0.5, 0.55])
                if max(a[1], t2[1]) > SAFE_BOTTOM:
                    raise ValueError(f"{b['id']}: arrow reaches the bottom band")
                pa = (int(a[0] * W), int(a[1] * H))
                pb = (int(t2[0] * W), int(t2[1] * H))
                ev.append(f"Dialogue: 1,{_t(at)},{_t(at + dur)},Mark,,0,0,0,,"
                          f"{{\\an7\\p1\\bord3\\shad2\\1c{col}\\3c&H00101010&\\4c&H00101010&\\4a&H40&\\fad(100,120)}}{_arrow_path(pa, pb)}")
            marks.append({"beat": b["id"], "type": ov["type"], "at": round(at, 2), "dur": round(dur, 2)})
    out_path = Path(out_path)
    out_path.write_text(_ass_head() + "\n".join(ev) + "\n")
    return {"events": len(ev), "cards": len(chunks), "chunk_events": len(caps), "overflows": overflow,
            "overlays": marks, "chunks": len(chunks),
            "cards_preview": [(c["text"], c["start"], c["end"]) for c in (chunks or cards)],
            "caption_events": caps}


def captions_quality(spec, planned) -> list[str]:
    """House caption rules for the authored cards (2-5 words, no dangling end)."""
    from amp.captions import caption_quality_errors
    bad = []
    for b in planned["beats"]:
        if b.get("caption_mode") == "authored":
            for e in caption_quality_errors(b["caption"], label=f"caption[{b['id']}]"):
                bad.append(e)
    return bad


def caption_sync_report(chunks, aligned, planned, tol=0.12) -> dict:
    """How closely the on-screen chunks follow the aligned speech."""
    words = aligned.get("words") or []
    err = []
    for ch in chunks:
        for w in ch["words"]:
            if "s" in w:
                err.append(abs(max(ch["start"], w["s"]) - w["s"]))
    covered = sum(1 for b in planned["beats"] for w in aligned.get("by_beat", {}).get(b["id"], []))
    on_screen = sum(len(ch["words"]) for ch in chunks)
    span_err = 0.0
    for b in planned["beats"]:
        ws = aligned.get("by_beat", {}).get(b["id"], [])
        if ws:
            span_err = max(span_err, abs((ws[-1]["e"] - b["say_at"]) - b["speech_s"]))
    return {"chunks": len(chunks), "words_aligned": len(words), "words_on_screen": on_screen,
            "coverage": round(on_screen / covered, 3) if covered else 0.0,
            "span_err_s": round(span_err, 3),
            "max_offset_s": round(max(err), 3) if err else None}


# ---------------------------------------------------------------- SFX + audio

def _sfx_bank(seed=7) -> dict:
    """Synthesized SFX (no licensed files). Ported from FlipCut's
    `modules/narrate._sfx_bank`: whoosh (cut), stamp (impact), popb (entrance),
    label (tick). All CC0 by construction — we generate them here."""
    import numpy as np
    rng = np.random.default_rng(seed)
    SR = 48000

    def box(x, k):
        c = np.cumsum(np.concatenate([[0], x]))
        h = k // 2
        i = np.clip(np.arange(len(x)) - h, 0, len(x))
        j = np.clip(np.arange(len(x)) + k - h, 0, len(x))
        return (c[j] - c[i]) / k

    def t(d):
        return np.arange(int(d * SR)) / SR

    def env(d, a=0.005, r=8):
        x = t(d)
        return np.minimum(1, x / a) * np.exp(-x * r)

    def noise(d):
        return rng.normal(0, 1, int(d * SR))

    S = {}
    n0 = noise(0.38)
    n0 = n0 - np.convolve(n0, np.ones(40) / 40, "same")
    S["whoosh"] = box(n0, 6) * np.sin(np.pi * t(0.38) / 0.38) ** 3
    ts = t(0.65)
    S["impact"] = (np.sin(2 * np.pi * (95 - 60 * ts) * ts) * np.exp(-ts * 9) * np.minimum(1, ts / 0.002)
                   + 0.9 * box(noise(0.65), 2) * np.exp(-ts * 40)
                   + 0.35 * box(noise(0.65), 25) * np.exp(-ts * 7))
    S["pop"] = np.sin(2 * np.pi * (500 + 400 * t(0.07)) * t(0.07)) * env(0.07, 0.001, 55)
    S["tick"] = np.sin(2 * np.pi * (660 + 220 * t(0.05)) * t(0.05)) * env(0.05, 0.001, 70)
    S["boom"] = S["impact"] * 0.85 + 0.15 * box(noise(0.65), 8) * np.exp(-ts * 12)
    return S


def sfx_events(spec, planned) -> list[dict]:
    """Cut whooshes, overlay pops, the hook hit and the payoff hit."""
    if spec.get("sfx") is False:
        return []
    ev = []
    beats = planned["beats"]
    for i, b in enumerate(beats):
        if i == 0:
            ev.append({"at": 0.03, "kind": "impact", "gain_db": SFX_MIX["hook"], "beat": b["id"]})
        elif i == len(beats) - 1:
            ev.append({"at": b["start"] + 0.03, "kind": "boom", "gain_db": SFX_MIX["payoff"], "beat": b["id"]})
        else:
            ev.append({"at": b["start"] + 0.02, "kind": "whoosh", "gain_db": SFX_MIX["cut"], "beat": b["id"]})
        for ov in b.get("overlays", []):
            at = b["start"] + float(ov.get("at", 0.35))
            ev.append({"at": round(at, 3), "kind": "pop" if ov["type"] == "box" else "tick",
                       "gain_db": SFX_MIX["overlay"], "beat": b["id"]})
    return sorted(ev, key=lambda e: e["at"])


def _read_wav_f32(path):
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", "48000", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def _write_wav(path, x):
    import numpy as np
    y = np.clip(x, -1.0, 1.0)
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(48000)
        f.writeframes((y * 32767).astype(np.int16).tobytes())


def _room_tone(n, rms_db, seed=11):
    """Low rumble bed (exam-hall HVAC) so the mix has no digital silence."""
    import numpy as np
    rng = np.random.default_rng(seed)
    x = np.cumsum(rng.standard_normal(n // 8 + 3)).astype(np.float32)
    x = x - np.convolve(x, np.ones(2401) / 2401, "same")
    x = np.repeat(x, 8)[:n]
    if len(x) < n:
        x = np.pad(x, (0, n - len(x)))
    x = np.convolve(x, np.ones(48) / 48, "same")
    rms = float(np.sqrt(np.mean(x ** 2)) + 1e-12)
    out = x * (10 ** (rms_db / 20.0) / rms)
    t = np.arange(n) / 48000.0
    return (out * (0.85 + 0.15 * np.sin(2 * np.pi * 0.17 * t))).astype(np.float32)


def dead_air(path, thresh_db=-52.0, hop=480) -> float:
    """Longest run (s) whose 10 ms RMS sits below `thresh_db` — the 'no silent gap' gate."""
    import numpy as np
    x = _read_wav_f32(path)
    n = len(x) // hop
    if n < 2:
        return 0.0
    env = np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(axis=1))
    quiet = env < 10 ** (thresh_db / 20.0)
    best = cur = 0
    for q in quiet:
        cur = cur + 1 if q else 0
        best = max(best, cur)
    return round(best * hop / 48000.0, 3)


def build_audio(spec, planned, out_path, sfx=None, target=-14.0) -> dict:
    """Every line at its beat offset -> voice chain -> -14 LUFS, then the SFX layer
    (cut whooshes, overlay pops, hook/payoff hits) and a -44 dBFS room tone, with
    the summed mix re-normalised to the target."""
    import numpy as np
    from amp.audio import integrated_lufs, read_pcm, trim_silence, voice_process
    total = planned["total"]
    y = np.zeros(int(round(total * 48000)) + 4800, np.int32)
    for b in planned["beats"]:
        x = trim_silence(read_pcm(b["wav"]))
        s = int(round(b["say_at"] * 48000))
        e = min(len(y), s + len(x))
        y[s:e] += x[:e - s]
    y = np.clip(y, -32768, 32767).astype(np.int16)[: int(round(total * 48000))]
    raw = Path(out_path).with_name("lite_track.wav")
    with wave.open(str(raw), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(48000)
        f.writeframes(y.tobytes())
    voice_wav = Path(out_path).with_name("lite_voice.wav")
    voice_process(raw, voice_wav, target=target)
    v = _read_wav_f32(voice_wav)
    v = v[: int(round(total * 48000))] if len(v) > int(round(total * 48000)) else v
    n = len(v)
    rms = lambda a: float(np.sqrt(np.mean(a ** 2)) + 1e-12)
    vr = rms(v[np.abs(v) > 1e-4]) if np.any(np.abs(v) > 1e-4) else 0.05
    bank = _sfx_bank()
    fx = np.zeros(n, np.float32)
    evs = list(sfx or [])
    for ev in evs:
        x = bank[ev["kind"]]
        x = x * vr * 10 ** (ev["gain_db"] / 20.0) / rms(x[np.abs(x) > 1e-4])
        s = max(0, int(round(ev["at"] * 48000)))
        e = min(n, s + len(x))
        if e > s:
            fx[s:e] += x[: e - s]
    # SFX total never rides above the voice by more than `sfx_total` dB
    fr = rms(fx)
    cap = vr * 10 ** (SFX_MIX["sfx_total"] / 20.0)
    if fr > cap:
        fx *= cap / fr
    bed = _room_tone(n, SFX_MIX["bed_db"])
    mix = v + fx + bed
    tmp = Path(out_path).with_name("lite_mix_raw.wav")
    _write_wav(tmp, mix)
    got = integrated_lufs(tmp)
    gain = 10 ** ((target - got) / 20.0)
    mix = mix * gain
    peak = float(np.abs(mix).max())
    if peak > 0.93:
        mix *= 0.93 / peak
    _write_wav(Path(out_path), mix)
    lufs = integrated_lufs(Path(out_path))
    return {"lufs": round(lufs, 2), "target": target, "dur": round(n / 48000, 2),
            "sfx_events": evs, "sfx_count": len(evs),
            "bed_dbfs": SFX_MIX["bed_db"],
            "dead_air_s": dead_air(Path(out_path)),
            "mix_gain_db": round(20 * math.log10(gain), 2)}


# ---------------------------------------------------------------- frames + encode

def _smootherstep(u: float) -> float:
    u = 0.0 if u < 0 else (1.0 if u > 1 else u)
    return u * u * u * (u * (u * 6.0 - 15.0) + 10.0)


def motion_k(t: float, dur: float, mo: dict) -> float:
    """FlipCut camera grammar in one number: 0 at the cut, 1 on the composition.

    `lead` waits for the first word, the whole travel rides one smootherstep burst
    (`burst` s, velocity zero at both ends so it never jolts), then the hold creeps
    by `creep` instead of freezing.
    """
    lead = float(mo.get("lead", MOTION["lead"]))
    if mo.get("mode") == "linear":
        return min(1.0, max(0.0, t / max(dur, 0.1)))
    if t <= lead:
        return 0.0
    L = _burst_len(dur, mo)
    u = (t - lead) / L
    if u < 1.0:
        return _smootherstep(u)
    tail = max(1e-6, dur - (lead + L))
    creep = float(mo.get("creep", MOTION["creep"])) * min(1.0, (t - lead - L) / tail)
    return 1.0 + creep


def _burst_len(dur: float, mo: dict) -> float:
    lead = float(mo.get("lead", MOTION["lead"]))
    L = min(float(mo.get("burst", MOTION["burst"])), max(MOTION["burst_min"], 0.55 * max(dur - lead, 0.2)))
    return max(MOTION["burst_min"], L)


def camera_at(tl: float, dur: float, mo: dict) -> tuple[float, float, float]:
    """(zoom, cx, cy) for one beat at local time `tl`.

    The burst carries the authored travel and lands on the composition with zero
    velocity (smootherstep); the hold after it keeps a slow drift (`drift_zoom` /
    `drift_pan` per second) so no frame pair is a frozen still, and the cut itself
    gets a 2.8 % zoom punch that decays in `punch_s`.
    """
    z0, z1 = mo.get("zoom", [1.0, 1.10])
    (cx0, cy0), (cx1, cy1) = mo.get("pan", [[0.5, 0.5], [0.5, 0.5]])
    k = motion_k(tl, dur, mo)
    z = max(1.0, z0 + (z1 - z0) * k)
    cx = cx0 + (cx1 - cx0) * k
    cy = cy0 + (cy1 - cy0) * k
    if mo.get("mode") != "linear":
        lead = float(mo.get("lead", MOTION["lead"]))
        L = _burst_len(dur, mo)
        tail = max(0.0, tl - (lead + L))
        if tail > 0:
            t_tail = max(0.2, dur - (lead + L))
            # breathe: a gentle push that is exactly zero again at the beat's end,
            # so the last frame lands on the authored composition (loop closure)
            w = math.sin(math.pi * min(1.0, tail / t_tail))
            z *= 1.0 + float(mo.get("drift_zoom", MOTION["drift_zoom"])) * w
            d = float(mo.get("drift_pan", MOTION["drift_pan"])) * w * (1.0 if (cx1 - cx0) >= 0 else -1.0)
            cx += d
            cy -= 0.5 * d
    punch = float(mo.get("punch", MOTION["punch"]))
    if punch and 0 < tl < 0.35:
        z *= 1.0 + punch * math.exp(-tl / float(mo.get("punch_s", MOTION["punch_s"])))
    return z, cx, cy


@lru_cache(maxsize=32)
def _big(path: str, W: int, H: int):
    from PIL import Image
    src = Image.open(path).convert("RGB")
    iw, ih = src.size
    k = max(W / iw, H / ih)
    return src.resize((max(W, int(round(iw * k))), max(H, int(round(ih * k)))), Image.LANCZOS)


def _scrim(size, alpha):
    from PIL import Image, ImageDraw
    W, H = size
    g = Image.new("L", (1, H))
    d = ImageDraw.Draw(g)
    for y in range(H):
        d.point((0, y), int(alpha * max(0.0, min(1.0, (y - 1010) / 330))))
    mask = g.resize((W, H))
    return Image.new("RGB", (W, H), (0, 0, 0)), mask


def _beat_index(planned, t):
    beats = planned["beats"]
    lo, hi = 0, len(beats) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if beats[mid]["start"] <= t:
            lo = mid
        else:
            hi = mid - 1
    return lo


def frames(spec, planned, size=None):
    """RGB24 frames: snap-burst camera + cut punch/flash + caption scrim."""
    from PIL import Image
    W, H = size or tuple(spec["size"])
    fps = int(spec["fps"])
    total = planned["total"]
    beats = planned["beats"]
    scrim, mask = _scrim((W, H), int(spec["scrim"]))
    n_frames = int(round(total * fps))
    for i in range(n_frames):
        t = i / fps
        bi = _beat_index(planned, t)
        b = beats[bi]
        tl = t - b["start"]
        dur = max(0.15, b["end"] - b["start"])
        mo = {**b.get("kb", {}), **b.get("motion", {})}
        z, cx, cy = camera_at(tl, dur, mo)
        big = _big(str(ROOT / b["src"]), W, H)
        cw, ch = W / z, H / z
        x0 = min(max(0.0, cx * big.width - cw / 2), big.width - cw)
        y0 = min(max(0.0, cy * big.height - ch / 2), big.height - ch)
        im = big.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch))
        im.paste(scrim, (0, 0), mask)
        # The first frame of the episode is also its loop partner (the last frame):
        # keep it free of the cut punch/flash so the loop closes cleanly.
        flash = float(mo.get("flash", MOTION["flash"]))
        if flash and i >= 2 and tl < float(mo.get("flash_s", MOTION["flash_s"])) * 3:
            a = flash * math.exp(-tl / float(mo.get("flash_s", MOTION["flash_s"])))
            if a > 0.004:
                im = Image.blend(im, Image.new("RGB", (W, H), (255, 255, 255)), min(0.5, a))
        yield im.tobytes()


def render(spec, planned, out_mp4, ass_path, wav_path, size=None, crf=19, preset="medium") -> dict:
    from amp import config as C, render as R
    W, H = size or tuple(spec["size"])
    fps = int(spec["fps"])
    C.W, C.H, C.FPS = W, H, fps
    R.W, R.H, R.FPS = W, H, fps
    grade = spec.get("grade") or "eq=contrast=1.04:saturation=1.03,vignette=angle=PI/8"
    ass_arg = f"{Path(ass_path)}:fontsdir={FONT_DIR}"
    n = R.encode(frames(spec, planned, (W, H)), Path(wav_path), ass_arg, "anull", Path(out_mp4),
                 crf=crf, preset=preset, extra_vf=grade)
    return {"frames": n, "size": f"{W}x{H}", "fps": fps}


# ---------------------------------------------------------------- QC

def probe(mp4) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(mp4)],
                         capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), {})
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), {})
    fr = v.get("avg_frame_rate", "0/1").split("/")
    return {"duration": float(d["format"]["duration"]), "size": [v.get("width"), v.get("height")],
            "fps": round(float(fr[0]) / float(fr[1] or 1), 3), "vcodec": v.get("codec_name"),
            "acodec": a.get("codec_name"), "pix_fmt": v.get("pix_fmt"), "audio_sr": a.get("sample_rate"),
            "bytes": int(d["format"]["size"])}


def lufs(mp4) -> float:
    from amp.audio import integrated_lufs
    return integrated_lufs(mp4)


def frame_stats(mp4, fps, size, beats) -> dict:
    """Per-beat motion + loop-closure, measured on the encoded video."""
    import numpy as np
    W, H = size
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp4), "-vf", f"scale={W // 4}:{H // 4}",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    n = W // 4 * H // 4
    fr = np.frombuffer(raw, np.uint8)
    frames = fr[: (len(fr) // n) * n].reshape(-1, H // 4, W // 4).astype(np.int16)
    diffs = np.abs(np.diff(frames, axis=0)).mean(axis=(1, 2))
    out = {"frames": int(len(frames)), "static_frames": int((diffs < 0.15).sum()),
           "min_diff": round(float(diffs.min()), 3), "mean_diff": round(float(diffs.mean()), 3)}
    run = best = 0
    for d in diffs:
        run = run + 1 if d < 0.15 else 0
        best = max(best, run)
    out["static_run_s"] = round(best / float(fps), 3)
    out["loop_diff"] = round(float(np.abs(frames[0].astype(int) - frames[-1].astype(int)).mean()), 2)
    out["beat_motion"] = []
    for b in beats:
        i0, i1 = int(b["start"] * fps), min(int(b["end"] * fps), len(frames) - 1)
        seg = diffs[max(0, i0):max(1, i1)]
        # snap-burst signature: the move lives in the first second of the beat
        early = diffs[max(0, i0):max(1, min(i1, i0 + int(0.9 * fps)))]
        late = diffs[min(i1, i0 + int(0.9 * fps)):max(1, i1)]
        out["beat_motion"].append({"beat": b["id"],
                                   "mean": round(float(seg.mean()) if len(seg) else 0.0, 2),
                                   "min": round(float(seg.min()) if len(seg) else 0.0, 2),
                                   "early": round(float(early.mean()) if len(early) else 0.0, 2),
                                   "late": round(float(late.mean()) if len(late) else 0.0, 2)})
    return out


def fix_loudness(mp4, target=-14.0, tol=0.2, rounds=3) -> dict:
    """AAC + limiter drift a few tenths of a dB off target; re-mux the audio only
    (video stream copied) until the encoded file measures the target."""
    ensure_ffmpeg()
    from amp.audio import integrated_lufs
    got = integrated_lufs(mp4)
    steps = []
    for _ in range(rounds):
        d = target - got
        if abs(d) <= tol:
            break
        tmp = Path(mp4).with_name(Path(mp4).stem + "_lufs.mp4")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp4), "-c:v", "copy",
                        "-af", f"volume={d:.2f}dB,alimiter=limit=0.85:attack=2:release=60:level=disabled",
                        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(tmp)], check=True)
        Path(tmp).replace(mp4)
        prev, got = got, integrated_lufs(mp4)
        steps.append({"from": round(prev, 2), "applied_db": round(d, 2), "to": round(got, 2)})
    return {"lufs": round(got, 2), "target": target, "steps": steps}


def qc(spec, planned, mp4, size, report=None) -> dict:
    """Gates for the lite format. `pass` = every gate green."""
    report = report or {}
    p = probe(mp4)
    dur = p["duration"]
    lo, hi = spec.get("duration_range", [19.0, 26.0])
    checks = {
        "duration_in_range": lo <= dur <= hi,
        "size": list(p["size"]) == list(size),
        "fps": abs(p["fps"] - spec["fps"]) < 0.01,
        "codec_h264_aac": p["vcodec"] == "h264" and p["acodec"] == "aac",
        "pix_fmt": p["pix_fmt"] == "yuv420p",
    }
    l = lufs(mp4)
    checks["lufs_-14"] = abs(l - float(spec.get("target_lufs", -14.0))) <= 1.0
    st = frame_stats(mp4, spec["fps"], size, planned["beats"])
    checks["no_static_hold"] = st["static_run_s"] <= 0.35
    checks["every_beat_moves"] = all(m["mean"] > 0.6 for m in st["beat_motion"])
    # FlipCut camera grammar: the travel rides a burst at the head of the beat,
    # so the first 0.9 s of a beat moves more than the quiet hold that follows.
    burst_ok = sum(1 for m in st["beat_motion"] if m["early"] > max(1.0, m["late"] * 1.15))
    checks["snap_burst_signature"] = burst_ok >= max(2, int(0.6 * len(st["beat_motion"])))
    checks["loop_closes"] = st["loop_diff"] <= 14.0
    checks["captions_clear_of_bottom_band"] = CAPTION["margin_v"] > 0.15 * size[1] and not report.get("overflows")
    checks["caption_rules"] = not report.get("caption_errors")
    chunks = report.get("chunks") or []
    checks["chunks_1_3_words"] = bool(chunks) and all(1 <= len(c["words"]) <= CAPTION["chunk_words"] for c in chunks)
    sync = report.get("sync") or {}
    checks["word_sync"] = (sync.get("coverage", 0) >= 0.95
                           and (sync.get("max_offset_s") or 0) <= 0.15
                           and (sync.get("span_err_s") or 0) <= 0.20)
    checks["overlays_within_2"] = sum(len(b.get("overlays", [])) for b in planned["beats"]) <= 2
    aud = report.get("audio") or {}
    checks["sfx_layer"] = aud.get("sfx_count", 0) >= 4
    checks["no_dead_air"] = aud.get("dead_air_s", 99) <= 0.30
    checks["beats_2_5_plus"] = len(planned["beats"]) >= 4
    return {"pass": all(checks.values()), "checks": checks, "probe": p, "lufs": round(l, 2),
            "frames": st, "total_s": planned["total"]}
