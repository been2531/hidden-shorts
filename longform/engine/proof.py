#!/usr/bin/env python3
"""proof - the before/after sheet: what changed, and the number that shows it.

Four rows, each a delivered v2 frame beside the v3 frame at the same instant, so
the comparison is between two real films rather than between a plan and a wish:

  1  the metric card   flat ink fill            -> satellite ground + counters
  2  the closing       one static card 6.5 s    -> three beats on a dimmed Earth
  3  the satellite city  roads baked on the cut -> roads revealed (two moments)
  4  the series        flat ink field           -> textured Earth ground

The table underneath is measured, not asserted: `bg_detail` (60th percentile of
per-cell high-pass), the longest near-still run, and the file size the encoder
actually produced.

    python -m engine.proof --v2 downloads/hidden_systems_polymatter_v2_90s.mp4 \
        --v3 downloads/hidden_systems_polymatter_v3_90s.mp4 --plan build/v3/plan.json \
        --out downloads/polymatter_v3_modules_proof.png
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import engine  # noqa: F401
from engine import qc_longform as QC

FF = imageio_ffmpeg.get_ffmpeg_exe()
HERE = Path(__file__).resolve().parent.parent          # longform/
METHOD = "gates-v3"                                    # both films measured by qc_longform's gates
PROOF_DIR = HERE / "build" / "v3" / "proof"            # frame cache for the sheet
DL = Path(os.environ.get("LONGFORM_DOWNLOADS", "/workspace/downloads"))   # where the films live
KR = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf"
TW, TH = 620, 349
PAD, GAP, HEAD, LABEL = 26, 14, 76, 44


def font(size):
    try:
        return ImageFont.truetype(KR, size)
    except Exception:
        return ImageFont.load_default()


def grab(mp4: Path, t: float) -> Image.Image:
    import hashlib
    tag = hashlib.sha1(str(Path(mp4).resolve()).encode()).hexdigest()[:6]
    p = PROOF_DIR / f"{Path(mp4).stem[-18:]}_{tag}_{t:05.1f}.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.is_file():
        import subprocess
        subprocess.run([FF, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{t:.3f}",
                        "-i", str(mp4), "-frames:v", "1", str(p)], check=True)
    return Image.open(p).convert("RGB")


def baseline(mp4: Path, plan_path: Path | None = None) -> dict:
    """The same two gates on the old film, so the table is like for like.

    Measured by `qc_longform` itself (bg_gate over the whole film, motion_delta), not by
    a second definition: the earlier sheet compared a blurred-diff still count against
    the gate's cell-share count, which reads ~1.6x more still time on the same film.
    """
    cache = HERE / "build" / "v3" / "v2_baseline.json"
    if cache.is_file():
        doc = json.loads(cache.read_text())
        if doc.get("method") == METHOD:
            return doc
    frames = QC.decode_small(mp4)
    _, bg = QC.bg_gate(frames, 10.0)
    _, md = QC.motion_delta(frames, 10.0)
    p = QC.probe(mp4)
    out = dict(method=METHOD, bg_min=bg["min"], bg_median=bg["median"],
               static_s=md["longest_still_s"], static_at=md["at"],
               mb=p["mb"], mbps=p["mbps"], seconds=p["seconds"])
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(out, indent=1))
    return out


def build_proof(v3_mp4: Path, plan: dict, rep: dict, out: Path,
                v2_mp4: Path | None = None) -> Path:
    v2_mp4 = Path(v2_mp4 or (DL / "hidden_systems_polymatter_v2_90s.mp4"))
    old = baseline(v2_mp4)
    rows = [
        ("① 지표 카드: 단색 잉크 배경 → 위성 지형 + 숫자 카운트업 · 배수 배지",
         [(v2_mp4, 36.0, "v2 · 단색 배경"), (v3_mp4, 36.0, "v3 · 위성 배경 + 카운터")]),
        ("② 클로징: 6.5초 정지 카드 → 성우 3비트에 맞춘 지구 배경 (2~3초 단위)",
         [(v2_mp4, 84.6, "v2 · 정지 텍스트"), (v3_mp4, 84.6, "v3 · 지구 + 비트")]),
        ("③ 위성 도시: 컷에 박힌 도로 → 진행 드로잉 + 핀 순차 팝인",
         [(v2_mp4, 22.2, "v2 · 컷 시점 정지"), (v3_mp4, 20.9, "v3 · 드로잉 중"),
          (v3_mp4, 23.0, "v3 · 완료")]),
        ("④ 풀블리드 시계열: 단색 필드 → 지구 텍스처 위 시계열",
         [(v2_mp4, 74.0, "v2 · 단색 필드"), (v3_mp4, 74.0, "v3 · 지구 텍스처")]),
    ]
    ncols = max(len(r[1]) for r in rows)
    w = PAD * 2 + ncols * TW + (ncols - 1) * GAP
    table_h = 250
    h = PAD + len(rows) * (HEAD + LABEL + TH + GAP) + table_h + PAD
    sheet = Image.new("RGB", (w, h), (11, 14, 19))
    d = ImageDraw.Draw(sheet)
    f_head = font(30)
    f_lab = font(21)
    f_tag = font(18)

    d.text((PAD, 18), "PolyMatter v3 · 개선 전/후 실측 시트", fill=(240, 244, 250), font=f_head)
    d.text((PAD + 520, 26), "같은 시각의 납품 MP4에서 직접 뽑은 프레임", fill=(150, 158, 170), font=f_tag)

    y = PAD + 46
    for title, tiles in rows:
        d.text((PAD, y), title, fill=(255, 214, 92), font=f_lab)
        y += LABEL
        for i, (mp4, t, tag) in enumerate(tiles):
            x = PAD + i * (TW + GAP)
            im = grab(Path(mp4), t).resize((TW, TH), Image.LANCZOS)
            sheet.paste(im, (x, y))
            col = (255, 214, 92) if "v3" in tag else (140, 148, 160)
            d.rectangle([x, y, x + TW - 1, y + TH - 1], outline=(40, 46, 56))
            d.text((x + 8, y + TH - 26), tag, fill=col, font=f_tag)
        y += TH + GAP

    # ---- measured table ----------------------------------------------------
    bd = rep.get("bg_detail") or {}
    md = rep.get("motion_delta") or {}
    p = rep.get("file") or {}
    ty = y + 10
    d.line([(PAD, ty - 8), (w - PAD, ty - 8)], fill=(48, 56, 68), width=2)
    d.text((PAD, ty), "실측 (게이트가 납품 파일에서 직접 계산)", fill=(240, 244, 250), font=f_lab)
    ty += 38
    cols = [PAD, PAD + 560, PAD + 860, PAD + 1160]
    for x, txt in zip(cols, ("항목", "v2 (164 MB · CRF 17)", "v3", "판정")):
        d.text((x, ty), txt, fill=(170, 178, 190), font=f_tag)
    ty += 30
    checks = [
        ("bg_detail 최소 (60th pct)", f"{old['bg_min']:.2f}", f"{bd.get('min', 0):.2f}",
         f"기준 {QC.BG_DETAIL_MIN} · 단색 배경 0건" if bd.get("flat_frames") == 0 else
         f"{bd.get('flat_frames')}프레임 미달"),
        ("bg_detail 중앙값", f"{old['bg_median']:.2f}", f"{bd.get('median', 0):.2f}",
         f"최소 {bd.get('min', 0):.2f} · p10 {bd.get('p10', 0):.2f}"),
        ("최장 정지 구간", f"{old['static_s']:.2f} s @ {old['static_at']:.0f}s",
         f"{md.get('longest_still_s', 0):.2f} s @ {md.get('at', 0):.0f}s",
         f"기준 {QC.STATIC_MAX_S:.1f} s"),
        ("파일 크기 / 비트레이트", f"{old['mb']:.0f} MB · {old['mbps']:.1f} Mbps",
         f"{p.get('mb', 0):.0f} MB · {p.get('mbps', 0):.1f} Mbps",
         f"목표 {QC.SIZE_BAND[0]:.0f}-{QC.SIZE_BAND[1]:.0f} MB"),
    ]
    for name, a, b, verdict in checks:
        d.text((cols[0], ty), name, fill=(226, 232, 240), font=f_tag)
        d.text((cols[1], ty), a, fill=(150, 158, 170), font=f_tag)
        d.text((cols[2], ty), b, fill=(255, 214, 92), font=f_tag)
        d.text((cols[3], ty), verdict, fill=(140, 200, 160), font=f_tag)
        ty += 30

    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=93, optimize=True)
    print(f"  proof {out}  {sheet.size}")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--v3", required=True)
    ap.add_argument("--v2", default=None)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--report", default=str(HERE / "build" / "v3" / "qc.json"))
    ap.add_argument("--out", default=str(DL / "polymatter_v3_modules_proof.png"))
    a = ap.parse_args(argv)
    plan = json.loads(Path(a.plan).read_text())
    rep = json.loads(Path(a.report).read_text()) if Path(a.report).is_file() else {}
    build_proof(Path(a.v3), plan, rep, Path(a.out), a.v2 and Path(a.v2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
