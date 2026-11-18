"""Hybrid QC gates + the contact sheet the owner reviews.

Gates (each returns a why string when it fails):
  encode   1080x1920, 30 fps, H.264 + AAC, duration 20-25 s
  audio    -14 LUFS +/-1, true peak <= -1 dBTP, >= 55 % of the timeline voiced, no dead air
  captions every card inside 0.05-0.95 W and above the bottom 15 %, <= 0.86 W wide,
           cards never overlap in time, no wordless hole > 0.45 s inside the voice
  picture  a cutaway stretch >= 4 s, stock >= 5 s, no frozen run >= 1.5 s,
           caption band darker than the frame (the scrim actually works)
  license  every stock file in assets/stock/LICENSES.csv with CC0/PD/CC-BY
"""
from __future__ import annotations

import csv
from pathlib import Path

from PIL import Image, ImageDraw

from overlay_qc.labels import font
from overlay_qc.config import OverlayConfig


def encode_gates(probe: dict, W: int, H: int, fps: int, dur: tuple[float, float]) -> dict:
    why = []
    if probe.get("width") != W or probe.get("height") != H:
        why.append(f"encode: {probe.get('width')}x{probe.get('height')} != {W}x{H}")
    if abs(float(probe.get("fps") or 0) - fps) > 0.01:
        why.append(f"encode: fps {probe.get('fps')} != {fps}")
    if not probe.get("audio"):
        why.append("encode: no audio stream")
    for k in ("video_codec", "audio_codec"):
        v = probe.get(k)
        if v and (("264" not in v and k == "video_codec") or ("aac" not in v and k == "audio_codec")):
            why.append(f"encode: {k} {v} not H.264/AAC")
    d = float(probe.get("duration") or 0)
    if not (dur[0] <= d <= dur[1]):
        why.append(f"encode: duration {d:.2f}s outside {dur[0]}-{dur[1]}s")
    return {"ok": not why, "why": why}


def audio_gates(amix: dict, level: dict, lufs: float = -14.0, tol: float = 1.0, tp_max: float = -1.0,
                voiced_min: float = 0.55, dead_air_max: float = 1.8) -> dict:
    why = []
    if not (lufs - tol <= float(amix.get("lufs", -99)) <= lufs + tol):
        why.append(f"audio: integrated {amix.get('lufs')} LUFS outside {lufs}+/-{tol}")
    if float(amix.get("true_peak", 9)) > tp_max:
        why.append(f"audio: true peak {amix.get('true_peak')} > {tp_max} dBTP")
    if float(level.get("voiced_frac", 0)) < voiced_min:
        why.append(f"audio: narration voiced only {level.get('voiced_frac')} of the timeline")
    runs = [r for r in level.get("silent_runs") or [] if r >= dead_air_max]
    if runs:
        why.append(f"audio: dead air {runs}s inside the narration")
    if float(level.get("peak", 1)) < 0.05:
        why.append("audio: narration peak too low (silent take)")
    return {"ok": not why, "why": why, "lufs": amix.get("lufs"), "true_peak": amix.get("true_peak"),
            "voiced_frac": level.get("voiced_frac")}


def caption_gates(recs: list[dict], timeline: dict, W: int, H: int, band=None, max_w: float = 0.86,
                  side: float = 0.05, bottom_empty: float = 0.15, max_lines: int = 3) -> dict:
    why = []
    band = band or (0.665, 0.820)
    floor_y = (1 - bottom_empty) * H
    for r in recs:
        x0, y0, x1, y1 = r["box"]
        if x0 < side * W - 0.5 or x1 > (1 - side) * W + 0.5:
            why.append(f"caption {r['id']}: outside side margin ({x0:.0f}-{x1:.0f})")
        if y1 > floor_y + 0.5:
            why.append(f"caption {r['id']}: bottom {y1:.0f}px enters the UI-safe band ({floor_y:.0f})")
        if (x1 - x0) > max_w * W + 0.5:
            why.append(f"caption {r['id']}: width {(x1 - x0):.0f}px > {max_w * W:.0f}px")
        if y0 < band[0] * H - 0.06 * H or y1 > band[1] * H + 0.06 * H:
            why.append(f"caption {r['id']}: outside the caption band ({y0:.0f}-{y1:.0f})")
        if int(r.get("n_lines", len(r.get("lines") or []))) > max_lines:
            why.append(f"caption {r['id']}: {r.get('n_lines')} lines (max {max_lines})")
    for a, b in zip(recs, recs[1:]):
        if a["t1"] > b["t0"] + 1e-3:
            why.append(f"captions: {a['id']} and {b['id']} overlap in time")
        if b["t0"] - a["t1"] > 0.45:
            why.append(f"captions: {b['t0'] - a['t1']:.2f}s with no card between {a['id']} and {b['id']}")
    if recs and (recs[0]["t0"] > 0.6 or recs[-1]["t1"] < timeline["end_voice"] - 0.35):
        why.append("captions: do not cover the narration window")
    return {"ok": not why, "why": why, "cards": len(recs),
            "max_width_px": round(max((r["box"][2] - r["box"][0]) for r in recs), 1) if recs else 0,
            "lowest_px": round(max(r["box"][3] for r in recs), 1) if recs else 0,
            "floor_px": round(floor_y, 1)}


def picture_gates(stats: list[dict], timeline: dict, fps: int, cutaway_min: float = 4.0,
                  stock_min: float = 5.0, frozen_max: float = 1.5, max_jump: float = 34.0) -> dict:
    why = []
    by = {}
    for s in stats:
        by.setdefault(s["seg"], []).append(s)
    secs = {k: len(v) / fps for k, v in by.items()}
    kinds = {s["id"]: s["kind"] for s in timeline["segments"]}
    cut = sum(secs.get(i, 0) for i, sid in enumerate(kinds) if kinds[sid] == "cutaway")
    stock = sum(secs.get(i, 0) for i, sid in enumerate(kinds) if kinds[sid] == "stock")
    if cut < cutaway_min:
        why.append(f"picture: cutaway only {cut:.1f}s (< {cutaway_min}s)")
    if stock < stock_min:
        why.append(f"picture: stock only {stock:.1f}s (< {stock_min}s)")
    run = 0
    worst_frozen = 0.0
    for s in stats:
        if s["delta"] < 0.05:
            run += 1
            worst_frozen = max(worst_frozen, run / fps)
        else:
            run = 0
    if worst_frozen >= frozen_max:
        why.append(f"picture: frozen {worst_frozen:.2f}s (>= {frozen_max}s)")
    # a jump is allowed where the edit is intentional: a segment boundary (the
    # scan wipe) or a stills cut inside one stock segment
    jumps = [s["i"] for s in stats if s["delta"] > max_jump]
    edits = [s["t0"] for s in timeline["segments"]] + [s["t1"] for s in timeline["segments"]]
    for seg in timeline["segments"]:
        for c in seg.get("cut_at") or []:
            edits.append(seg["t0"] + float(c) * seg["dur"])
    bad = []
    for i in jumps:
        t = i / fps
        if not any(abs(t - e) <= 0.50 for e in edits):
            bad.append(i)
    if bad:
        why.append(f"picture: {len(bad)} unexplained hard jumps > {max_jump} (first at frame {bad[0]})")
    band = [s for s in stats if s["band_luma"] > s["luma"] * 0.9 + 12]
    if len(band) > 0.2 * len(stats):
        why.append(f"picture: caption band not darker than the frame on {len(band)} frames (scrim weak)")
    return {"ok": not why, "why": why, "cutaway_s": round(cut, 2), "stock_s": round(stock, 2),
            "frozen_max_s": round(worst_frozen, 2), "jumps": len(jumps), "jumps_unexplained": len(bad),
            "band_bright_frames": len(band)}


def license_gates(root: Path, files: list[str], allow_fn) -> dict:
    p = root / "assets" / "stock" / "LICENSES.csv"
    why = []
    rows = {}
    if p.exists():
        for r in csv.DictReader(p.open()):
            rows[r["file"]] = r
    for f in files:
        r = rows.get(Path(f).name)
        if not r:
            why.append(f"license: {Path(f).name} not recorded in assets/stock/LICENSES.csv")
        elif not allow_fn(r.get("license") or ""):
            why.append(f"license: {Path(f).name} has refused license {r.get('license')!r}")
        elif not r.get("source_url"):
            why.append(f"license: {Path(f).name} has no source URL")
    return {"ok": not why, "why": why, "recorded": len(rows)}


def sheet(mp4: Path, out_png: Path, W: int, H: int, band=(0.665, 0.820), times=None, cols=4) -> dict:
    """Contact sheet of the whole timeline with the caption band and the
    UI-safe line drawn on every cell (the sheet is what a human reviews)."""
    import subprocess

    from overlay_qc.ff import ffmpeg as _ffmpeg
    ff = _ffmpeg()
    out_png = Path(out_png)
    times = times or [0.4 + i * 1.55 for i in range(12)]
    tmp = out_png.parent / (out_png.stem + "_cells")
    tmp.mkdir(parents=True, exist_ok=True)
    cells = []
    for i, t in enumerate(times):
        f = tmp / f"c{i:02d}.jpg"
        subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.2f}", "-i", str(mp4),
                        "-frames:v", "1", "-q:v", "2", str(f)], check=False)
        if f.exists():
            cells.append((t, f))
    if not cells:
        raise RuntimeError("sheet: no frames extracted")
    cw, ch = W // 4, H // 4
    rows = (len(cells) + cols - 1) // cols
    pad, head = 10, 34
    sheet_im = Image.new("RGB", (cols * (cw + pad) + pad, rows * (ch + pad + head) + pad), (12, 16, 26))
    d = ImageDraw.Draw(sheet_im)
    f = font(20, OverlayConfig().font_candidates)
    for k, (t, fpath) in enumerate(cells):
        im = Image.open(fpath).convert("RGB").resize((cw, ch), Image.LANCZOS)
        x = pad + (k % cols) * (cw + pad)
        y = pad + (k // cols) * (ch + pad + head)
        sheet_im.paste(im, (x, y + head))
        d.text((x + 2, y + 6), f"{t:5.2f}s", font=f, fill=(237, 230, 211))
        d.rectangle([x, y + head + int(band[0] * ch), x + cw, y + head + int(band[1] * ch)],
                    outline=(67, 232, 255), width=2)
        d.rectangle([x, y + head + int(0.85 * ch), x + cw, y + head + ch], outline=(255, 90, 70), width=2)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet_im.save(out_png)
    return {"png": str(out_png), "cells": len(cells)}
