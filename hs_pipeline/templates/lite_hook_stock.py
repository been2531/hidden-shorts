"""hs_lite_stock — the light-token template: one JSON script -> a 9:16 short.

Owner brief (2026-11-18): a cheap, repeatable format that needs no per-episode
part coordinates. The writer authors ONE file (`stories/lite/<id>.json`,
`format: hs_lite_stock_v1`) and this module assembles everything else:

    0.0 - ~3 s   one high-quality 3D/cutaway hook image (also the thumbnail)
    3 s  - end   real stock photos/clips with Ken Burns moves + 1-2 emphasis
                 overlays, phrase captions, TTS narration, -14 LUFS mix

Per beat the JSON gives an image/clip, a Ken Burns move, one narration line and
one short caption. There is no word-level alignment step: each line is
synthesized on its own, its trimmed length sets the beat length, and the caption
is shown for that line's window (phrase sync, one card per line).

Reuse (no new media engine here):
  amp/tts.py       Supertonic synthesis + cache
  amp/audio.py     PCM read, silence trim, compression + -14 LUFS normalise
  amp/visuals.py   cover-fit still/footage + Ken Burns + caption scrim
  amp/render.py    raw RGB -> ffmpeg (libx264/aac, grain, ASS burn)
  amp/captions.py  caption chunking/quality rules (used by the QC gate)

CLI: python3 tools/lite_episode.py stories/lite/hs_104_lite_stock.json
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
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
    "pad": 0.50,            # silence after the line before the next cut
    "min_beat": 2.2,        # a still image never flashes shorter than this
    "scrim": 150,           # bottom scrim alpha for caption legibility
    "crossfade": 0.0,       # lite mode cuts hard (Shorts pacing)
}
CAPTION = {"size": 78, "line_chars": 18, "max_px": 900, "outline": 10, "shadow": 3,
           "margin_v": 470, "primary": "&H00FFFFFF", "outline_c": "&H00101010",
           "accent": "&H0000C8FF"}
OVERLAY_COLORS = {"amber": "&H0000C8FF", "cyan": "&H00FFE08A", "white": "&H00FFFFFF"}
SAFE_BOTTOM = 0.85          # captions/overlays never enter the bottom 15 %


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
        kb = b.setdefault("kb", {})
        kb.setdefault("zoom", [1.0, 1.10])
        kb.setdefault("pan", [[0.5, 0.5], [0.5, 0.5]])
        if len(kb["zoom"]) != 2 or len(kb["pan"]) != 2:
            raise ValueError(f"{b['id']}: kb.zoom/kb.pan take 2 values each")
        for ov in b.get("overlays", []):
            if ov["type"] not in ("box", "arrow"):
                raise ValueError(f"{b['id']}: overlay type must be box|arrow")
    return spec


# ---------------------------------------------------------------- timing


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


def caption_cards(spec, planned) -> list[dict]:
    """One card per beat line window, font-fitted so no line exceeds max_px."""
    cards = []
    for b in planned["beats"]:
        size = int(b.get("caption_size", CAPTION["size"]))
        while True:
            fits = lambda s, f=_font(size): f.getlength(s) <= CAPTION["max_px"]
            text = two_lines(b["caption"], CAPTION["line_chars"], fits)
            lines = text.split(r"\N")
            if size <= 44 or max(_font(size).getlength(l) for l in lines) <= CAPTION["max_px"]:
                break
            size -= 2
        cards.append({"text": text, "size": size, "start": round(b["say_at"] - 0.08, 3),
                      "end": round(min(b["end"] - 0.06, b["say_end"] + 0.45), 3), "beat": b["id"]})
    return cards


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


def build_ass(spec, planned, out_path, size=(1080, 1920)) -> dict:
    """Captions + the 1-2 emphasis overlays as one ASS file (libass burns it)."""
    W, H = size
    cards = caption_cards(spec, planned)
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{CAPTION_FONT},{CAPTION["size"]},{CAPTION["primary"]},&H00FFFFFF,{CAPTION["outline_c"]},&H00000000,0,0,0,0,100,100,0.5,0,1,{CAPTION["outline"]},{CAPTION["shadow"]},2,90,90,{CAPTION["margin_v"]},1
Style: Mark,{CAPTION_FONT},60,&H00FFFFFF,&H00FFFFFF,&H00101010,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev, overflow = [], []
    for c in cards:
        txt = c["text"]
        for line in txt.split(r"\N"):
            if _font(c["size"]).getlength(line) > 900:
                overflow.append({"beat": c["beat"], "line": line})
        body = txt.replace(r"\N", r"\N")
        ev.append(f"Dialogue: 0,{_t(c['start'])},{_t(c['end'])},Cap,,0,0,0,,"
                  f"{{\\fs{c['size']}\\pos(540,1470)\\fscx104\\fscy104\\t(0,110,\\fscx100\\fscy100)}}{body}")
    marks = []
    for b in planned["beats"]:
        for ov in b.get("overlays", []):
            at = b["start"] + float(ov.get("at", 0.35))
            dur = min(float(ov.get("dur", b["end"] - b["start"] - 0.4)), b["end"] - at - 0.05)
            if dur <= 0.15:
                continue
            col = OVERLAY_COLORS.get(ov.get("color", "amber"), OVERLAY_COLORS["amber"])
            x, y, w, h = ov.get("rect", [0.1, 0.1, 0.2, 0.2])
            if (y + h) > SAFE_BOTTOM:
                raise ValueError(f"{b['id']}: overlay box reaches the bottom band")
            if ov["type"] == "box":
                path = _box_path((int(x * 1080), int(y * 1920), int(w * 1080), int(h * 1920)))
                ev.append(f"Dialogue: 1,{_t(at)},{_t(at + dur)},Mark,,0,0,0,,"
                          f"{{\\an7\\p1\\bord8\\shad3\\1a&HFF&\\3c{col}\\4c&H00101010&\\4a&H50&\\fad(120,140)}}{path}")
            else:
                a = ov.get("from", [0.5, 0.4])
                t2 = ov.get("to", [0.5, 0.55])
                if max(max(a[1], t2[1]), a[1] + 0.0) > SAFE_BOTTOM:
                    raise ValueError(f"{b['id']}: arrow reaches the bottom band")
                pa = (int(a[0] * 1080), int(a[1] * 1920))
                pb = (int(t2[0] * 1080), int(t2[1] * 1920))
                ev.append(f"Dialogue: 1,{_t(at)},{_t(at + dur)},Mark,,0,0,0,,"
                          f"{{\\an7\\p1\\bord3\\shad2\\1c{col}\\3c&H00101010&\\4c&H00101010&\\4a&H40&\\fad(100,120)}}{_arrow_path(pa, pb)}")
            marks.append({"beat": b["id"], "type": ov["type"], "at": round(at, 2), "dur": round(dur, 2)})
    out_path = Path(out_path)
    out_path.write_text(head + "\n".join(ev) + "\n")
    return {"events": len(ev), "cards": len(cards), "overflows": overflow, "overlays": marks,
            "cards_preview": [(c["text"], c["start"], c["end"]) for c in cards]}


def captions_quality(spec, planned) -> list[str]:
    """Reuse the house caption rules (2-5 words, no dangling function word)."""
    from amp.captions import caption_quality_errors
    bad = []
    for b in planned["beats"]:
        for e in caption_quality_errors(b["caption"], label=f"caption[{b['id']}]"):
            bad.append(e)
    return bad


# ---------------------------------------------------------------- audio


def build_audio(spec, planned, out_path, target=-14.0) -> dict:
    """Place every line at its beat offset, compress + normalise to -14 LUFS."""
    import numpy as np
    from amp.audio import read_pcm, trim_silence, voice_process
    total = planned["total"]
    y = np.zeros(int(round(total * 48000)) + 4800, np.int32)
    for b in planned["beats"]:
        x = trim_silence(read_pcm(b["wav"]))
        s = int(round(b["say_at"] * 48000))
        e = min(len(y), s + len(x))
        y[s:e] += x[:e - s]
    y = np.clip(y, -32768, 32767).astype(np.int16)
    raw = Path(out_path).with_name("lite_track.wav")
    with wave.open(str(raw), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(48000)
        f.writeframes(y.tobytes())
    lufs = voice_process(raw, Path(out_path), target=target)
    return {"lufs": round(lufs, 2), "target": target, "dur": round(len(y) / 48000, 2)}


# ---------------------------------------------------------------- frames + encode


def _scenes(planned):
    scenes = []
    for b in planned["beats"]:
        vis = {"type": "still", "image": str(ROOT / b["src"]), "zoom": b["kb"]["zoom"],
               "pan": b["kb"]["pan"], "ease": b.get("ease", False), "label": b["id"]}
        scenes.append({"visual": vis})
    return scenes


def render(spec, planned, out_mp4, ass_path, wav_path, size=None, crf=19, preset="medium") -> dict:
    from amp import config as C, render as R, visuals as V
    W, H = size or tuple(spec["size"])
    fps = int(spec["fps"])
    # amp modules read W/H/FPS as module globals; pin them for this render.
    for mod in (C, R, V):
        mod.W, mod.H, mod.FPS = W, H, fps
    V.Renderer._big = staticmethod(lru_cache(maxsize=32)(V.Renderer._big.__wrapped__))
    sb = {"brand": "hidden_systems", "scenes": _scenes(planned), "scrim": int(spec["scrim"]),
          "scrim_color": (0, 0, 0), "chrome": False, "xfade": float(spec["crossfade"])}
    windows = [[b["start"], b["end"]] for b in planned["beats"]]
    rd = V.Renderer(sb, windows, [])
    grade = spec.get("grade") or "eq=contrast=1.04:saturation=1.03,vignette=angle=PI/8"
    ass_arg = f"{Path(ass_path)}:fontsdir={FONT_DIR}"
    n = R.encode(rd.frames(planned["total"]), Path(wav_path), ass_arg, "anull", Path(out_mp4),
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
    out = {"frames": int(len(frames)), "static_frames": int((diffs < 0.35).sum()),
           "min_diff": round(float(diffs.min()), 3), "mean_diff": round(float(diffs.mean()), 3)}
    out["loop_diff"] = round(float(np.abs(frames[0].astype(int) - frames[-1].astype(int)).mean()), 2)
    out["beat_motion"] = []
    for b in beats:
        i0, i1 = int(b["start"] * fps), min(int(b["end"] * fps), len(frames) - 1)
        seg = diffs[max(0, i0):max(1, i1)]
        out["beat_motion"].append({"beat": b["id"], "mean": round(float(seg.mean()) if len(seg) else 0.0, 2),
                                   "min": round(float(seg.min()) if len(seg) else 0.0, 2)})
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
    checks["no_static_hold"] = st["static_frames"] <= max(2, int(0.02 * st["frames"]))
    checks["every_beat_moves"] = all(m["mean"] > 0.6 for m in st["beat_motion"])
    checks["loop_closes"] = st["loop_diff"] <= 14.0
    checks["captions_clear_of_bottom_band"] = CAPTION["margin_v"] > 0.15 * size[1] and not report["overflows"]
    checks["caption_rules"] = not report["caption_errors"]
    checks["overlays_within_2"] = sum(len(b.get("overlays", [])) for b in planned["beats"]) <= 2
    checks["beats_2_5_plus"] = len(planned["beats"]) >= 4
    return {"pass": all(checks.values()), "checks": checks, "probe": p, "lufs": round(l, 2),
            "frames": st, "total_s": planned["total"]}
