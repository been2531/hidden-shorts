"""Build the sketch_prop demo strip from the DELIVERED mp4 — one row per preset, four stages.

    python3 tools/sketch_prop_strip.py episodes/hs_mr_sketch_prop_demo.json \
        --mp4 /workspace/downloads/hs_sketch_prop_demo.mp4 \
        --out /workspace/downloads/hs_sketch_prop_demo_strip.png

The stage times are not authored: the beats are re-planned on the same edge-tts word clock the
build used, then each stage u (0.20 / 0.45 / 0.75 / 1.00) is found by inverting `dev_u(t)`. So
a cell is the frame the film actually shows when the pen has got that far, decoded from the
encoded file — the sheet is evidence, not a re-render.

It also runs its own page QC: every label box on the sheet is measured, pairs are tested for
overlap, the paper/saturation gate is measured with the engine's own style metrics, and each
cell must carry ink (a blank cell would mean a stage fell outside the beat).
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nfmt import config                      # noqa: E402
from nfmt import engine                      # noqa: E402
from nfmt import morph_rail as M             # noqa: E402
from nfmt import style_qc                    # noqa: E402
from nfmt.draw import tracked as draw_tracked  # noqa: E402

PAPER = (246, 243, 235)
INK = (20, 20, 20)
MID = (138, 138, 134)
KR = "/workspace/.local/share/fonts/NotoSansKR.ttf"
STAGES = ((0.20, "20 %"), (0.45, "45 %"), (0.75, "75 %"), (1.00, "100 %"))
CROP = (0, 470, 1080, 1380)      # number, name row, art band and ground — no page margins
CELL_W, GAP, MARGIN = 258, 14, 40
ROW_HEAD, CAP_H, HEADERS = 46, 34, 192


def font(path, size, wght=None):
    f = ImageFont.truetype(path, max(4, int(round(size))))
    if wght is not None:
        try:
            f.set_variation_by_axes([wght])
        except Exception:                     # noqa: BLE001 — a static face simply has no axes
            pass
    return f


def put(d, at, s, f, color, anchor="lm", track=0.0, boxes=None, label=""):
    w = sum(f.getlength(c) for c in s) + track * max(0, len(s) - 1)
    x, y = at
    x0 = x - (w if anchor[0] == "r" else (w / 2.0 if anchor[0] == "m" else 0.0))
    draw_tracked(d, (x0, y), s, f, color, tracking=track, anchor="l" + anchor[1])
    asc, desc = f.getmetrics()
    if boxes is not None:
        boxes.append((label or s, x0, y - asc * 0.78, x0 + w, y + asc * 0.30))


def stage_time(bt, u, nxt=None):
    """The moment the film shows stage `u` of this beat's drawing (inverse of dev_u), kept
    inside the window where that station is actually on screen: after the camera has arrived and
    before it leaves for the next station."""
    lo = max(bt.u0, bt.arrive + 0.02, 0.0)
    hi = bt.b - 0.04
    if nxt is not None:
        hi = min(hi, nxt.pan_start - 0.06)
    if bt.sketch:                              # the sketch clock starts at 0.00 s by design
        lo = 0.0
    if bt.dev_u(hi) < u:
        return max(lo, hi)
    if bt.dev_u(lo) >= u:
        return lo
    for _ in range(60):
        mid = (lo + hi) / 2.0
        if bt.dev_u(mid) >= u:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("story")
    ap.add_argument("--mp4", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--name", default="hs_sketch_prop_demo_strip")
    a = ap.parse_args()

    story = M.validate_story(M.load_story(a.story))
    pads = dict(M.DEFAULT_PADS, **(story.get("pads") or {}))
    scenes = [{"text": b["say"], "hold": float(b.get("hold") or 0.0)} for b in story["beats"]]
    work = config.RUNS / f"morph_rail_{story['id']}" / "work"
    work.mkdir(parents=True, exist_ok=True)
    windows, total, words, _info, _bd = engine.narrate(
        scenes, work, story.get("voice") or engine.DEFAULT_VOICE, story.get("rate") or engine.DEFAULT_RATE,
        pads=pads)
    beats = M.plan(story["beats"], windows, words, story.get("opening"))

    rows = []
    for k, bt in enumerate(beats):
        nxt = beats[k + 1] if k + 1 < len(beats) else None
        row = []
        for u, lab in STAGES:
            t = stage_time(bt, u, nxt)
            im = style_qc.frame_at(a.mp4, t)
            if im is None:
                raise SystemExit(f"no frame at {t:.2f} s")
            row.append((im, t, u, lab))
        rows.append((bt, row))

    cw, ch = CELL_W, round(CELL_W * (CROP[3] - CROP[1]) / 1080.0)
    sw = MARGIN * 2 + cw * 4 + GAP * 3
    sh = HEADERS + len(rows) * (ROW_HEAD + ch + CAP_H) + 56
    sheet = Image.new("RGB", (sw, sh), PAPER)
    d = ImageDraw.Draw(sheet)
    boxes = []
    put(d, (MARGIN, 52), "morph_rail · sketch_prop 3종 연출 — 실제 렌더 프레임", font(KR, 36, 700),
        INK, track=0.2, boxes=boxes, label="h1")
    put(d, (MARGIN, 96),
        f"{story.get('title', [''])[0]} — B(map_to_subject) → A(blueprint_assemble) → "
        f"D(scale_metaphor) · {total:.1f} s",
        font(KR, 19, 500), MID, track=0.2, boxes=boxes, label="h2")
    put(d, (MARGIN, 126),
        "1080×1920 · 프리미티브 JSON만으로 렌더 · 왼쪽 맨 위가 포스터가 아니라 첫 펜 획이다",
        font(KR, 17, 400), MID, track=0.2, boxes=boxes, label="h2b")
    put(d, (MARGIN, 154),
        "PAPER #F6F3EB · GRID 25/100 · MATTE #DEDED6 · MID #8A8A86 · INK #141414 · RED #E63946  |  "
        "단계 u = 0.20 / 0.45 / 0.75 / 1.00 (문장의 단어 시계)", font(KR, 15, 400), MID,
        track=0.2, boxes=boxes, label="h3")
    d.line([(MARGIN, 172), (sw - MARGIN, 172)], fill=(210, 207, 199), width=2)

    y = HEADERS
    for bt, row in rows:
        pres = bt.dev["preset"]
        put(d, (MARGIN, y + 12), f"{bt.i} · {pres}", font(config.F_LABEL, 25), INK, track=0.3,
            boxes=boxes, label=f"row{bt.i}")
        put(d, (sw - MARGIN, y + 12), bt.sub_label, font(config.F_LABEL, 17), MID, anchor="rm",
            track=3.0, boxes=boxes, label=f"rowsub{bt.i}")
        d.line([(MARGIN, y + 34), (sw - MARGIN, y + 34)], fill=(220, 217, 209), width=1)
        y += ROW_HEAD
        for ci, (im, t, u, lab) in enumerate(row):
            fx = MARGIN + ci * (cw + GAP)
            cell = im.crop(CROP).resize((cw, ch), Image.LANCZOS)
            sheet.paste(cell, (fx, y))
            d.rectangle([fx - 1, y - 1, fx + cw, y + ch], outline=(208, 205, 197), width=1)
            put(d, (fx + 2, y + ch + 14), lab, font(config.F_LABEL, 15), INK, track=1.0,
                boxes=boxes, label=f"{bt.i}{ci}-pct")
            put(d, (fx + 52, y + ch + 14), f"t {t:.2f}s", font(config.F_LABEL, 15), MID,
                track=1.0, boxes=boxes, label=f"{bt.i}{ci}-t")
        y += ch + CAP_H
    put(d, (MARGIN, sh - 34),
        "각 칸은 인코딩된 MP4에서 뽑은 프레임이다 — 펜이 그 지점까지 간 순간(스케치 문장 시계의 역산).",
        font(KR, 16, 400), MID, track=0.2, boxes=boxes, label="foot")
    sheet.save(a.out)

    # ---- page QC ---------------------------------------------------------------------------
    arr = np.asarray(sheet.convert("RGB")).astype(np.float32)
    m = style_qc.metrics(sheet)
    fails = []
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            b1, b2 = boxes[i], boxes[j]
            ix = min(b1[3], b2[3]) - max(b1[1], b2[1])
            iy = min(b1[4], b2[4]) - max(b1[2], b2[2])
            if ix > 0 and iy > 0:
                fails.append(("TEXT_OVERLAP", b1[0], b2[0], round(ix), round(iy)))
    for b in boxes:
        if b[1] < 1 or b[2] < 1 or b[3] > sheet.size[0] - 1 or b[4] > sheet.size[1] - 1:
            fails.append(("TEXT_OUTSIDE", b[0]))
    cells = []
    for bt, row in rows:
        inks = []
        for ci, (im, t, u, lab) in enumerate(row):
            g = np.asarray(im.convert("L").crop(CROP)).astype(np.int16)
            ink = float((np.abs(g - 243) > 18).mean())
            inks.append(ink)
            cells.append({"beat": bt.i, "stage": lab, "t": round(t, 2), "ink": round(ink, 4)})
        if min(inks) < 0.004:
            fails.append(("BLANK_CELL", bt.i, round(min(inks), 4)))
        if any(inks[i] < inks[i - 1] * 0.9 for i in range(1, len(inks))):
            fails.append(("INK_NOT_GROWING", bt.i, [round(v, 4) for v in inks]))
        if inks[-1] < 0.05:
            fails.append(("DRAWING_NOT_COMPLETE", bt.i, round(inks[-1], 4)))
    rep = {"sheet": [sheet.size[0], sheet.size[1]], "text_boxes": len(boxes),
           "overlaps_or_outside": len(fails), "fails": fails[:10],
           "n90": m["n90"], "sat_hi": m["sat_hi"], "bg": m["bg"], "cells": cells,
           "pass": not fails and m["sat_hi"] <= 0.03 and m["bg"] >= 0.35}
    Path(a.out).with_suffix(".json").write_text(json.dumps(rep, indent=1, ensure_ascii=False))
    print(json.dumps(rep, indent=1, ensure_ascii=False))
    print("STRIP", "PASS" if rep["pass"] else "FAIL", "->", a.out)


if __name__ == "__main__":
    main()
