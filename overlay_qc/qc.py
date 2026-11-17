"""Module 4 - auto-QC gate. Blocks render (plan gates) and upload (frame gates).

Every failure is a why string the self-fix classifier can parse:
    "qc: beat <i> <beat_id> <check> <metric> <op> <threshold>"
so tools/episode_fix_rules.classify() maps it to a rule + clamped delta.

Inputs are generic: a plan (per-frame focus/product boxes in 0..1 screen
coords, beat ids, camera phase), label layouts + per-frame label records,
per-frame image stats from compose.FrameStats, and audio measurements.
"""
from __future__ import annotations

import statistics

from flat2d.ink import ink_cover

from .config import OverlayConfig, QCConfig


def _ov(a, b):
    if not a or not b:
        return 0.0
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return max(0.0, w) * max(0.0, h)


def _fill(b):
    return 0.0 if not b else max(b[2] - b[0], b[3] - b[1])


def plan_gates(plan: dict, qc: QCConfig | None = None, oc: OverlayConfig | None = None) -> dict:
    """Analytic gates on the camera plan (cheap; run before any render)."""
    qc, oc = qc or QCConfig(), oc or OverlayConfig()
    frames = plan["frames"]
    fps = plan["fps"]
    why, rows = [], {}
    dur = plan.get("duration_s") or len(frames) / fps
    if not (qc.duration_s[0] - 1e-6 <= dur <= qc.duration_s[1] + 1e-6):
        why.append(f"qc: duration {dur:.2f} s outside {qc.duration_s[0]}-{qc.duration_s[1]} s")
    by_beat = {}
    for f in frames:
        by_beat.setdefault((f["beat"], f["beat_id"]), []).append(f)
    for (bi, bid), fs in by_beat.items():
        hold = [f for f in fs if f["phase"] != "burst"] or fs
        fills = [_fill(f["focus_box"]) for f in hold]
        # A burst hands framing from the old focus to the new one: the new
        # focus must be fully on screen from mid-burst (ease weight >= 0.5) on.
        settled = [f for f in fs if f.get("w", 1.0) >= 0.5]
        off = sum(1 for f in settled if (not f["focus_box"]) or f["focus_box"][0] < 0 or f["focus_box"][1] < 0
                  or f["focus_box"][2] > 1 or f["focus_box"][3] > 1)
        low = sum(1 for f in settled if f["focus_box"] and f["focus_box"][3] > 1 - oc.bottom_empty)
        # Owner rule 2026-11-17: the whole visible product (not just the
        # focus or the labels) stays out of the bottom band.
        # Every frame, bursts included: the pixel gate sees them all.
        plow = sum(1 for f in fs if f.get("product_box") and f["product_box"][3] > 1 - oc.bottom_empty + 1e-3)
        lo_fill, hi_fill = min(fills), max(fills)
        rows[bid] = {"fill_min": round(lo_fill, 3), "fill_max": round(hi_fill, 3), "offscreen_frames": off,
                     "bottom_band_frames": low, "product_bottom_frames": plow,
                     "product_bottom_max": round(max((f["product_box"][3] for f in fs if f.get("product_box")),
                                                     default=0.0), 4)}
        if lo_fill < qc.occupancy_fail:
            why.append(f"qc: beat {bi} {bid} occupancy {lo_fill:.3f} < {qc.occupancy_fail:.2f}")
        if hi_fill > qc.occupancy_hi_fail:
            why.append(f"qc: beat {bi} {bid} occupancy high {hi_fill:.3f} > {qc.occupancy_hi_fail:.2f}")
        if off > qc.offscreen_max:
            why.append(f"qc: beat {bi} {bid} offscreen clipping {off} frames > {qc.offscreen_max}")
        if low:
            why.append(f"qc: beat {bi} {bid} bottom band intrusion {low} frames > 0")
        elif plow:
            pm = rows[bid]["product_bottom_max"]
            why.append(f"qc: beat {bi} {bid} product bottom band {pm:.3f} > {1 - oc.bottom_empty:.2f} ({plow} frames)")
    # Camera grammar: no 1-frame snap in the plan (per-frame log-zoom spike vs
    # its neighbours) and no static run >= 2 s.
    for i, (bi, bid, z, med) in enumerate(zoom_spikes(frames, qc)):
        why.append(f"qc: beat {bi} {bid} jolt frame delta {z:.3f} > {qc.jolt_ratio:.1f}x local median (plan zoom)")
    st = static_plan_run(frames, fps)
    if st >= qc.frozen_max_s:
        why.append(f"qc: episode frozen plan {st:.2f} s > {qc.frozen_max_s:.2f}")
    return {"ok": not why, "why": why, "beats": rows, "static_max_s": round(st, 3)}


def _dist(f):
    e, t = f["cam"]["eye"], f["cam"]["target"]
    return sum((a - b) ** 2 for a, b in zip(e, t)) ** 0.5


def zoom_spikes(frames, qc: QCConfig, floor=0.06):
    """Per-frame |log distance change|; a spike > jolt_ratio x local median
    and > floor (6% scale change in one frame) is a 1-frame snap."""
    import math
    z = [abs(math.log(_dist(b) / _dist(a))) for a, b in zip(frames, frames[1:])]
    out = []
    for i, v in enumerate(z):
        win = z[max(0, i - 3):i] + z[i + 1:i + 4]
        med = statistics.median(win) if win else 0.0
        if v > floor and v > qc.jolt_ratio * max(med, 0.004):
            f = frames[i + 1]
            if f.get("cut"):
                continue  # authored hard cut at a shot boundary (shots camera)
            out.append((f["beat"], f["beat_id"], v, med))
    return out


def static_plan_run(frames, fps, eps=1e-6):
    best = run = 0
    for a, b in zip(frames, frames[1:]):
        same = all(abs(x - y) < eps for x, y in zip(a["cam"]["eye"] + a["cam"]["target"],
                                                     b["cam"]["eye"] + b["cam"]["target"]))
        same = same and all(a["parts"][k] == b["parts"].get(k) for k in a["parts"])
        run = run + 1 if same else 0
        best = max(best, run)
    return best / fps


def label_gates(lays, recs, plan, W, H, qc: QCConfig | None = None, oc: OverlayConfig | None = None,
                beat_of=None) -> dict:
    """1 label/screen, 1-2 words, overlap, TEXT_LOCK, anchor jumps, SAFE_MARGIN,
    bottom band, width clamp, TEXT_DWELL, PLATE_PAD."""
    qc, oc = qc or QCConfig(), oc or OverlayConfig()
    fps = plan["fps"]
    why = []
    frames = plan["frames"]

    def tag(lay):
        f = frames[min(len(frames) - 1, lay["f0"])]
        return f"beat {f['beat']} {f['beat_id']}"

    for lay in lays:
        if lay["title"]:
            continue
        words = len(lay["text"].split())
        if not (qc.words_per_label[0] <= words <= qc.words_per_label[1]):
            why.append(f"qc: {tag(lay)} label words {words} > {qc.words_per_label[1]}")
        x0, y0, x1, y1 = lay["box"]
        if (x1 - x0) > oc.max_width * W + 0.5:
            why.append(f"qc: {tag(lay)} label width {(x1 - x0) / W:.3f} > {oc.max_width:.2f}")
        if x0 < oc.side_margin * W - 0.5 or x1 > (1 - oc.side_margin) * W + 0.5 or y0 < oc.top_margin * H - 0.5:
            why.append(f"qc: {tag(lay)} label safe margin {min(x0, W - x1) / W:.3f} < {oc.side_margin:.2f}")
        if y1 > (1 - oc.bottom_empty) * H + 0.5:
            why.append(f"qc: {tag(lay)} label bottom band {y1 / H:.3f} > {1 - oc.bottom_empty:.2f}")
        dwell = lay["t1"] - lay["t0"]
        need = max(qc.text_dwell_s, qc.text_dwell_per_word_s * words + 0.8)
        if dwell < need - 1e-6:
            why.append(f"qc: {tag(lay)} text dwell {dwell:.2f} s < {need:.2f}")
        px = lay["font_px"]
        if lay["pad_x"] < qc.plate_pad_em[0] * px - 1e-6 or lay["pad_y"] < qc.plate_pad_em[1] * px - 1e-6:
            why.append(f"qc: {tag(lay)} plate pad {lay['pad_x'] / px:.2f} < {qc.plate_pad_em[0]:.2f}")
        # Instant-read size on a 1080-wide phone: the measured text height
        # (cap height x bbox, not the em size) must sit in the formula band.
        th1080 = lay["text_h"] * 1080.0 / W
        lo, hi = qc.label_text_px
        if th1080 < lo - 0.5:
            why.append(f"qc: {tag(lay)} label text height {th1080:.0f} px@1080 < {lo:.0f}")
        elif th1080 > hi + 0.5:
            why.append(f"qc: {tag(lay)} label text height {th1080:.0f} px@1080 > {hi:.0f}")
    # Per-frame checks.
    lock_bad, jump_bad, multi, overl, ink_bad = {}, {}, {}, {}, {}
    prev = {}
    for i, row in enumerate(recs):
        f = frames[min(i, len(frames) - 1)]
        key = f"beat {f['beat']} {f['beat_id']}"
        labels = [r for r in row if not r["title"]]
        if len(labels) > qc.labels_per_screen:
            multi[key] = multi.get(key, 0) + 1
        fb = f.get("focus_box")
        fbox = [fb[0] * W, fb[1] * H, fb[2] * W, fb[3] * H] if fb else None
        boxes = [r["box"] for r in row]
        for a in range(len(boxes)):
            for b in range(a + 1, len(boxes)):
                if _ov(boxes[a], boxes[b]) > qc.label_overlap_max:
                    overl[key] = overl.get(key, 0) + 1
        for r in labels:
            if fbox and _ov(r["box"], fbox) > qc.label_overlap_max:
                overl[key] = overl.get(key, 0) + 1
            # the plate may not sit on the drawing itself
            ink = r.get("ink") or []
            cov = ink_cover(r["box"], ink, W, H) if ink else 0.0
            if f.get("real") is None and cov > qc.label_ink_overlap_max:
                ink_bad[key] = max(ink_bad.get(key, 0.0), cov)
                break
            p = prev.get(r["id"])
            if p:
                if max(abs(u - v) for u, v in zip(p["box"], r["box"])) > qc.text_lock_px:
                    lock_bad[key] = lock_bad.get(key, 0) + 1
                if p["tip"] and r["tip"]:
                    j = max(abs(p["tip"][0] - r["tip"][0]), abs(p["tip"][1] - r["tip"][1]))
                    if j > qc.anchor_jump_frac * W:
                        jump_bad[key] = jump_bad.get(key, 0) + 1
            if r["tip"] and r["tip"][1] > (1 - oc.bottom_empty) * H + 0.5:
                why.append(f"qc: {key} marker bottom band {r['tip'][1] / H:.3f} > {1 - oc.bottom_empty:.2f}")
        prev = {r["id"]: r for r in row}
    for k, v in multi.items():
        why.append(f"qc: {k} labels per screen {v} frames > 0")
    for k, v in overl.items():
        why.append(f"qc: {k} label overlap {v} frames > 0")
    for k, v in ink_bad.items():
        why.append(f"qc: {k} label covers drawing {v:.2f} > {qc.label_ink_overlap_max:.2f} of its plate area")
    for k, v in lock_bad.items():
        why.append(f"qc: {k} text lock moved {v} frames > 0")
    for k, v in jump_bad.items():
        why.append(f"qc: {k} label jump {v} frames > 0")
    return {"ok": not why, "why": sorted(set(why), key=why.index)}


def frame_gates(stats: list[dict], plan: dict, qc: QCConfig | None = None) -> dict:
    """Pixel gates from compose.FrameStats rows: background missing / empty
    frames, 1-frame snaps (jolt), frozen stretches, loop seam."""
    qc = qc or QCConfig()
    fps = plan["fps"]
    frames = plan["frames"]
    why = []
    n = len(stats)
    bg_bad = [i for i, s in enumerate(stats) if s["bg_missing"] > qc.bg_missing_max]
    empty = [i for i, s in enumerate(stats) if s["content"] < 0.003]
    if bg_bad:
        worst = max(stats[i]["bg_missing"] for i in bg_bad)
        why.append(f"qc: background missing ratio {worst:.4f} > {qc.bg_missing_max:.4f} ({len(bg_bad)} frames)")
    if empty:
        why.append(f"qc: empty frames {len(empty)} > 0")
    # Pixel truth for the product bottom band (raw render, no overlays).
    pb_bad = [i for i, s in enumerate(stats) if s.get("bottom", 0.0) > qc.bottom_px_max]
    by = {}
    for i in pb_bad:
        f = frames[min(i, len(frames) - 1)]
        by.setdefault((f["beat"], f["beat_id"]), []).append(i)
    for (bi, bid), ii in by.items():
        worst = max(stats[i]["bottom"] for i in ii)
        why.append(f"qc: beat {bi} {bid} product bottom band pixels {worst:.4f} > {qc.bottom_px_max:.4f} "
                   f"({len(ii)} frames, first {ii[0]})")
    d = [s["delta"] for s in stats[1:]]
    jolts = []
    for i in range(len(d)):
        win = d[max(0, i - 3):i] + d[i + 1:i + 4]
        if not win:
            continue
        med = statistics.median(win)
        if d[i] > qc.jolt_floor and d[i] > qc.jolt_ratio * max(med, 0.25):
            if frames[min(i + 1, len(frames) - 1)].get("cut"):
                continue  # authored hard cut (shot boundary), not a snap
            jolts.append(i + 1)
    for i in jolts:
        f = frames[min(i, len(frames) - 1)]
        why.append(f"qc: beat {f['beat']} {f['beat_id']} jolt frame delta {d[i - 1]:.2f} > "
                   f"{qc.jolt_ratio:.1f}x local median (frame {i})")
    run = best = 0
    best_end = 0
    for i, x in enumerate(d):
        run = run + 1 if x < qc.frozen_delta else 0
        if run > best:
            best, best_end = run, i + 1
    if best / fps >= qc.frozen_max_s:
        f = frames[min(best_end, len(frames) - 1)]
        why.append(f"qc: beat {f['beat']} {f['beat_id']} frozen {best / fps:.2f} s > {qc.frozen_max_s:.2f}")
    seam = stats[-1].get("seam")
    if seam is not None and seam > qc.loop_seam_max:
        why.append(f"qc: loop seam diff {seam:.2f} > {qc.loop_seam_max:.2f}")
    return {"ok": not why, "why": why, "jolts": jolts, "frozen_max_s": round(best / fps, 3),
            "bg_missing_frames": len(bg_bad), "empty_frames": len(empty), "loop_seam": seam,
            "product_bottom_frames": len(pb_bad),
            "delta_median": round(statistics.median(d), 3) if d else None}


def audio_gates(audio: dict, qc: QCConfig | None = None) -> dict:
    qc = qc or QCConfig()
    why = []
    lufs, tp = audio.get("lufs"), audio.get("true_peak")
    if lufs is None or lufs != lufs or abs(lufs - qc.lufs_target) > qc.lufs_tol:
        why.append(f"qc: loudness {lufs} LUFS off {qc.lufs_target} by > {qc.lufs_tol}")
    if tp is not None and tp == tp and tp > qc.true_peak_max:
        why.append(f"qc: true peak {tp:.2f} > {qc.true_peak_max:.2f} dBTP")
    if audio.get("narration"):
        why.append("qc: narration present (spec: none)")
    return {"ok": not why, "why": why}


def encode_gates(probe: dict, qc: QCConfig | None = None) -> dict:
    qc = qc or QCConfig()
    why = []
    if qc.size and (probe.get("width"), probe.get("height")) != tuple(qc.size):
        why.append(f"qc: size {probe.get('width')}x{probe.get('height')} != {qc.size[0]}x{qc.size[1]}")
    dur = probe.get("duration")
    if dur is not None and not (qc.duration_s[0] - 0.05 <= dur <= qc.duration_s[1] + 0.05):
        why.append(f"qc: encoded duration {dur:.2f} s outside {qc.duration_s[0]}-{qc.duration_s[1]} s")
    if not probe.get("audio"):
        why.append("qc: audio stream missing")
    return {"ok": not why, "why": why}
