#!/usr/bin/env python3
"""qc_longform - the shared gates, measured on the delivered pixels.

v2's gate checked text: safe area, overlap, contrast on the measured ground,
motion of type, black gutters.  That is still necessary and is kept.  The five
things v2 could not see are the ones this module adds, because they are the five
defects the review found:

  bg_detail    every sampled frame must have real ground under it - the 60th
               percentile of per-cell high-pass detail.  A flat single-colour
               fill scores ~0; satellite imagery, a globe and textured ink all
               score well above the floor.  This is the gate that fails a
               'talking' card with nothing behind it.
  motion_delta the longest stretch of *consecutive near-identical frames*
               (grain removed first, so grain cannot fake motion).  A 6.5 s
               static closing card fails; a camera that moves, a line that
               draws, or a counter that runs passes.
  size         the delivered mp4 must land in the upload band (70-95 MB for
               90 s of 1080p30) - v2 shipped 164 MB at CRF 17.
  page/motion/void  inherited from v2.
  cuts/scene   per-cut rows for the proof sheet.

    python -m engine.qc_longform --mp4 ... --plan build/v3/plan.json \
        --traces build/v3/film_seg/traces_all.json --strip ... --proof ...
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

import engine  # noqa: F401
from engine import ffmpeg as _ff
from engine import fonts

HERE = Path(__file__).resolve().parent.parent
DL = Path(os.environ.get("LONGFORM_DOWNLOADS") or (HERE / "build" / "v3" / "cuts"))  # cut stills go here
W, H = 1920, 1080
MARGIN = 96
LUFS_TARGET, TP_CEIL, LRA_MAX = -14.0, -1.0, 10.0
FF = _ff.ffmpeg_exe()

BG_DETAIL_MIN = 2.0
BG_CELLS = (8, 5)                  # 8 x 5 cells over a 480 x 270 frame
STATIC_MAX_S = 3.0                 # longest allowed near-still stretch
MOVED_MIN = 0.25                   # % of pixels that must change per 0.1 s
SIZE_BAND = (70.0, 95.0)           # MB for a 90 s 1080p30 upload


_CHECKS: list | None = None          # set by run(): the gate ledger for the QA sidecar


def _ok(name, cond, detail="") -> bool:
    print(f"  {'PASS' if cond else 'FAIL'}  {name:44s} {detail}")
    if _CHECKS is not None:
        _CHECKS.append(dict(gate=name, passed=bool(cond), detail=str(detail)))
    return bool(cond)


# ------------------------------------------------------------------ probes ---
def probe(mp4: Path) -> dict:
    r = subprocess.run([FF, "-hide_banner", "-i", str(mp4)], capture_output=True, text=True)
    txt = r.stderr
    dur = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", txt)
    secs = (int(dur.group(1)) * 3600 + int(dur.group(2)) * 60 + float(dur.group(3))) if dur else 0.0
    v = re.search(r"Video: (\w+).*?(\d{3,4})x(\d{3,4}).*?, ([\d.]+) fps", txt)
    a = re.search(r"Audio: (\w+).*?(\d+) Hz, (\w+)", txt)
    bps = re.search(r"bitrate: (\d+) kb/s", txt)
    return dict(seconds=round(secs, 3), vcodec=v.group(1) if v else "?",
                w=int(v.group(2)) if v else 0, h=int(v.group(3)) if v else 0,
                fps=float(v.group(4)) if v else 0.0,
                acodec=a.group(1) if a else "-", ar=int(a.group(2)) if a else 0,
                ch=a.group(3) if a else "-",
                mb=round(mp4.stat().st_size / 1e6, 1),
                mbps=round(float(bps.group(1)) / 1000, 2) if bps else 0.0)


def loudness(mp4: Path) -> dict:
    r = subprocess.run([FF, "-hide_banner", "-nostats", "-i", str(mp4),
                        "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    block = r.stderr[r.stderr.rfind("Summary:"):]
    get = lambda k: float(re.search(k + r":\s+(-?[\d.]+)", block).group(1))  # noqa: E731
    try:
        return dict(I=get("I"), LRA=get("LRA"), TP=get("Peak"))
    except Exception:
        return dict(I=float("nan"), LRA=float("nan"), TP=float("nan"))


def grab(mp4: Path, t: float, out: Path) -> Image.Image:
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([FF, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{t:.3f}",
                    "-i", str(mp4), "-frames:v", "1", str(out)], check=True)
    return Image.open(out).convert("RGB")


def decode_small(mp4: Path, fps: float = 10.0, size=(480, 270)) -> np.ndarray:
    """The whole film as small grey frames (N, h, w) - the ground for both motion gates."""
    w, h = size
    cmd = [FF, "-hide_banner", "-loglevel", "error", "-i", str(mp4), "-an",
           "-vf", f"fps={fps},scale={w}:{h},format=gray", "-f", "rawvideo", "-"]
    r = subprocess.run(cmd, capture_output=True)
    a = np.frombuffer(r.stdout, np.uint8)
    n = len(a) // (w * h)
    return a[: n * w * h].reshape(n, h, w)


# ------------------------------------------------------------------- detail ---
def bg_detail(frame: np.ndarray) -> float:
    """60th percentile of per-cell high-pass energy: 'is there a world under this?'"""
    f = np.asarray(frame, np.float32)
    hp = np.abs(f - cv2.GaussianBlur(f, (0, 0), 3.0))
    cx, cy = BG_CELLS
    h, w = f.shape
    cells = []
    for j in range(cy):
        for i in range(cx):
            block = hp[j * h // cy:(j + 1) * h // cy, i * w // cx:(i + 1) * w // cx]
            cells.append(float(block.mean()))
    return float(np.percentile(cells, 60))


def bg_gate(frames: np.ndarray, fps: float, cuts: list | None = None) -> tuple:
    """A cut must have real ground under it for its whole length.

    The sustained measure is the 20th percentile of the cut's frames: one blend
    frame at a dissolve is not an empty background, but a card that stays flat
    for seconds is.  v2's flat cards measure 0.5-1.9; satellite, globe and
    textured ink measure 2.5-13.
    """
    if frames is None or len(frames) == 0:
        return _ok("bg_detail has frames", False, "no frames decoded"), {}
    if not cuts:
        cuts = [dict(scene="film", template="", t0=1.0, t1=len(frames) / fps - 0.9)]
    per_cut, all_flat, all_vals = [], 0, []
    for i, c in enumerate(cuts):
        t1 = c.get("t1") or (cuts[i + 1]["t0"] if i + 1 < len(cuts) else 1e9)
        ts = [j / fps for j in range(int(c["t0"] * fps), int(min(t1, len(frames) / fps) * fps))]
        ts = [t for t in ts if c["t0"] + 0.45 < t < t1 - 0.2 and 1.0 < t < len(frames) / fps - 0.9]
        if not ts:
            continue
        vals = np.array([bg_detail(frames[min(len(frames) - 1, int(round(t * fps)))]) for t in ts])
        flat = int((vals < BG_DETAIL_MIN).sum())
        all_flat += flat
        all_vals.extend(vals.tolist())
        per_cut.append(dict(scene=c["scene"], template=c.get("template", ""),
                            t0=round(c["t0"], 2), p20=round(float(np.percentile(vals, 20)), 2),
                            median=round(float(np.median(vals)), 2),
                            min=round(float(vals.min()), 2), flat=flat, n=len(vals)))
    worst = min(per_cut, key=lambda r: r["p20"]) if per_cut else dict(scene="-", p20=0.0)
    ok = _ok(f"bg_detail sustained >= {BG_DETAIL_MIN} (no flat cut)", worst["p20"] >= BG_DETAIL_MIN,
             f"worst cut {worst['scene']} p20 {worst['p20']:.2f} · "
             f"median {np.median(all_vals):.2f} · flat frames {all_flat}")
    return ok, dict(min=round(float(min(all_vals)), 2), median=round(float(np.median(all_vals)), 2),
                    p10=round(float(np.percentile(all_vals, 10)), 2),
                    flat_frames=all_flat, samples=len(all_vals), per_cut=per_cut)


def motion_delta(frames: np.ndarray, fps: float) -> tuple:
    """The longest stretch where the picture barely changes.

    A slow zoom over a blurred globe moves too few pixels for a mean-difference
    test to see it, and grain fakes motion wherever a mean-difference test is
    too strict.  So the measure is the share of pixels that actually change by
    more than coding noise (|d| > 8, after a 0.8 px blur), per 0.1 s: a static
    card measures 0.00 %, a drawing line or a moving camera 0.3-3 %.
    """
    if frames is None or len(frames) < 3:
        return _ok("motion_delta has frames", False, "no frames"), {}
    shares = np.zeros(max(0, len(frames) - 1), np.float32)
    prev = None
    for i, f in enumerate(frames):
        s = cv2.GaussianBlur(np.asarray(f, np.float32), (0, 0), 0.8)
        if prev is not None:
            shares[i - 1] = float((np.abs(s - prev) > 8).mean()) * 100.0
        prev = s
    still = shares < MOVED_MIN
    longest, run, at = 0, 0, 0.0
    for i, st in enumerate(still):
        run = run + 1 if st else 0
        if run > longest:
            longest, at = run, (i - run + 1) / fps
    longest_s = longest / fps
    ok = _ok(f"motion no near-still run > {STATIC_MAX_S:.1f} s", longest_s <= STATIC_MAX_S,
             f"longest {longest_s:.2f} s at ~{at:.1f} s · median {np.median(shares):.2f} %/0.1s")
    return ok, dict(longest_still_s=round(float(longest_s), 2), at=round(float(at), 2),
                    median_share=round(float(np.median(shares)), 2),
                    p10_share=round(float(np.percentile(shares, 10)), 2),
                    static_share=round(float(still.mean()), 3),
                    moved_min_pct=MOVED_MIN)


# --------------------------------------------------------------------- text ---
def page_gates(traces: list) -> tuple:
    ok = True
    bad_safe, bad_c, bad_text, bright, bad_ov = [], [], [], [], []
    for r in traces:
        x0, y0, x1, y1 = r["box"]
        if not (x0 >= MARGIN - 3 and x1 <= W - MARGIN + 3 and y0 >= MARGIN - 3
                and y1 <= H - MARGIN + 3):
            bad_safe.append((r["t"], r["tag"], r["box"]))
        need = 3.0 if r["tag"] == "figure" else 4.5
        if r["contrast"] < need - 1e-6:
            bad_c.append((r["t"], r["tag"], r["text"][:18], r["contrast"], need))
            if r["bg_p90"] >= 120:
                bright.append((r["t"], r["tag"], r["contrast"], r["bg_p90"]))
    by_t: dict = {}
    for r in traces:
        by_t.setdefault(r["t"], []).append(r)
    worst = 0
    for t, rows in by_t.items():
        for i in range(len(rows)):
            for j in range(i + 1, len(rows)):
                a, b = rows[i]["box"], rows[j]["box"]
                ox = max(0, min(a[2], b[2]) - max(a[0], b[0]))
                oy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
                if ox * oy > 0:
                    worst = max(worst, ox * oy)
                    if len(bad_ov) < 6:
                        bad_ov.append((t, rows[i]["tag"], rows[i]["text"][:16],
                                       rows[j]["tag"], rows[j]["text"][:16], ox * oy))
    ok &= _ok("safe  every word inside the 96 px margin", not bad_safe,
              f"{len(bad_safe)} outside" + (f" {bad_safe[:3]}" if bad_safe else ""))
    ok &= _ok("slots no two words overlap", worst == 0,
              f"worst {worst} px2" + (f" {bad_ov[:2]}" if bad_ov else ""))
    ok &= _ok("contrast type >= 4.5 / figure >= 3.0", not bad_c,
              f"{len(bad_c)} low" + (f" {bad_c[:4]}" if bad_c else ""))
    ok &= _ok("bright ground (p90 >= 120) >= 4.5", not bright,
              f"{len(bright)} low on sunlit ground" + (f" {bright[:3]}" if bright else ""))
    return ok, dict(safe=len(bad_safe), overlap_px2=int(worst), contrast=len(bad_c),
                    bright=len(bright), boxes=len(traces),
                    min_contrast=round(min((r["contrast"] for r in traces), default=0), 2))


def motion_text(traces: list, jump=32.0) -> tuple:
    rows = sorted(traces, key=lambda r: r["t"])
    open_by_key: dict = {}
    worst, snaps, ntr = 0.0, 0, 0
    for r in rows:
        k = (r.get("scene"), r["tag"], r["text"], r.get("track"))
        cands = [tr for tr in open_by_key.get(k, []) if 0 < r["t"] - tr["t"] <= 0.05]
        best, bd = None, 1e9
        for tr in cands:
            dist = max(abs(r["box"][0] - tr["box"][0]), abs(r["box"][1] - tr["box"][1]))
            if dist < bd:
                best, bd = tr, dist
        if best is not None:
            worst = max(worst, bd)
            if bd > jump:
                snaps += 1
            best["box"], best["t"] = r["box"], r["t"]
        else:
            open_by_key.setdefault(k, []).append(dict(box=r["box"], t=r["t"]))
            ntr += 1
        for kk in list(open_by_key):
            open_by_key[kk] = [tr for tr in open_by_key[kk] if r["t"] - tr["t"] <= 0.05]
    return _ok("motion no text snap (> 32 px in a frame)", snaps == 0,
               f"{ntr} tracks · worst step {worst:.1f} px · {snaps} snaps"), \
        dict(tracks=ntr, worst=round(worst, 1), snaps=snaps)


def void_gate(frames: np.ndarray, fps: float, times, edge=70, dark=10.0) -> tuple:
    """A gutter is a *uniform* black column, not a dark ocean or a night sky."""
    worst, bad = 0.0, []
    for t in times:
        i = min(len(frames) - 1, int(round(t * fps)))
        lum = np.asarray(frames[i], np.float32)
        e = int(edge * lum.shape[1] / W)
        for side, band in (("l", lum[:, :e]), ("r", lum[:, -e:])):
            share = float((band < dark).mean())
            flat = float(band.std())
            if share > 0.5 and flat < 6.0:
                bad.append((round(t, 2), side, round(share, 2), round(flat, 1)))
            worst = max(worst, share if flat < 6.0 else 0.0)
    return _ok("void no uniform black gutter at the edge", not bad,
               f"worst {worst * 100:.1f} % of an edge column" + (f" {bad[:3]}" if bad else "")), \
        dict(worst_pct=round(worst * 100, 1))


# ------------------------------------------------------------------- sheets ---
def strip(mp4: Path, out: Path, step=0.5, cols=12, thumb=(480, 270),
          work: Path | None = None) -> Path:
    tmp = Path(work or (HERE / "build" / "v3")) / "stripframes"
    tmp.mkdir(parents=True, exist_ok=True)
    for p in tmp.glob("*.png"):
        p.unlink()
    subprocess.run([FF, "-y", "-hide_banner", "-loglevel", "error", "-i", str(mp4),
                    "-vf", f"fps=1/{step},scale={thumb[0]}:{thumb[1]}",
                    str(tmp / "%04d.png")], check=True)
    files = sorted(tmp.glob("*.png"))
    rows = (len(files) + cols - 1) // cols
    gap, label_h = 4, 18
    tw, th = thumb
    sheet = Image.new("RGB", (cols * (tw + gap) + gap, rows * (th + gap + label_h) + gap),
                      (10, 12, 16))
    d = ImageDraw.Draw(sheet)
    font = fonts.mono(13)
    for i, f in enumerate(files):
        im = Image.open(f).convert("RGB")
        cx = gap + (i % cols) * (tw + gap)
        cy = gap + (i // cols) * (th + gap + label_h)
        sheet.paste(im, (cx, cy))
        d.text((cx + 3, cy + th + 2), f"{i * step:05.2f}s", fill=(196, 202, 210), font=font)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=88, optimize=True)
    return out


def cut_stills(mp4: Path, plan: dict, prefix: str = "hidden_systems_v3_cut",
               work: Path | None = None) -> list:
    out_paths = []
    stills = Path(work or (HERE / "build" / "v3")) / "qc"
    d = DL if work is None else (Path(work) / "cuts")
    d.mkdir(parents=True, exist_ok=True)
    for i, c in enumerate(plan["cuts"]):
        t = c["t0"] + c["dur"] * 0.62
        img = grab(mp4, t, stills / f"cut_{i:02d}.png")
        p = d / f"{prefix}_{i + 1:02d}_{c['scene']}.png"
        img.save(p)
        out_paths.append(str(p))
    return out_paths


# ---------------------------------------------------------------------- run ---
def run(mp4: Path, plan: dict, traces: Path | None = None, strip_path: Path | None = None,
        proof: Path | None = None, report: Path | None = None, work: Path | None = None) -> dict:
    global _CHECKS
    _CHECKS = []
    mp4 = Path(mp4)
    rep: dict = {}
    ok_all = True
    print("\n[file]")
    p = probe(mp4)
    rep["file"] = p
    ok_all &= _ok("1920x1080", p["w"] == W and p["h"] == H, f"{p['w']}x{p['h']}")
    ok_all &= _ok("30 fps", abs(p["fps"] - 30) < 0.01, f"{p['fps']}")
    ok_all &= _ok("length = plan", abs(p["seconds"] - plan["duration"]) < 0.06,
                  f"{p['seconds']:.2f} s vs plan {plan['duration']}")
    ok_all &= _ok("h264 + aac", p["vcodec"] == "h264" and p["acodec"] == "aac",
                  f"{p['vcodec']} / {p['acodec']} {p['ar']} Hz")
    ok_all &= _ok(f"size in {SIZE_BAND[0]:.0f}-{SIZE_BAND[1]:.0f} MB", 
                  SIZE_BAND[0] <= p["mb"] <= SIZE_BAND[1],
                  f"{p['mb']} MB · {p['mbps']} Mbps")

    print("\n[audio]")
    L = loudness(mp4)
    rep["audio"] = L
    ok_all &= _ok(f"loudness {LUFS_TARGET} LUFS +- 1", abs(L["I"] - LUFS_TARGET) <= 1.0,
                  f"{L['I']:.2f} LUFS")
    ok_all &= _ok(f"true peak <= {TP_CEIL} dBTP", L["TP"] <= TP_CEIL, f"{L['TP']:.2f} dBTP")
    ok_all &= _ok("LRA <= 10", L["LRA"] <= 10.0, f"{L['LRA']:.1f} LU")

    if traces and Path(traces).is_file():
        tr = json.loads(Path(traces).read_text())["traces"]
        print(f"\n[page]  {len(tr)} boxes")
        ok, r = page_gates(tr)
        ok_all &= ok
        rep["page"] = r
        print("\n[motion · text]")
        ok, r = motion_text(tr)
        ok_all &= ok
        rep["motion_text"] = r

    print("\n[frames]  decoded at 10 fps, 480x270")
    frames = decode_small(mp4)
    fps = 10.0
    print("\n[bg_detail]")
    ok, r = bg_gate(frames, fps, plan.get("cuts"))
    ok_all &= ok
    rep["bg_detail"] = r
    print("\n[motion · delta]")
    ok, r = motion_delta(frames, fps)
    ok_all &= ok
    rep["motion_delta"] = r
    print("\n[void]")
    globe_t = [c["t0"] + c["dur"] * 0.6 for c in plan["cuts"]
               if c.get("template") in ("globe_ranking", "globe_dual_chart")]
    ok, r = void_gate(frames, fps, globe_t)
    ok_all &= ok
    rep["void"] = r

    print("\n[cuts]")
    rep["cuts"] = cut_stills(mp4, plan, work=work)

    if strip_path:
        print("\n[strip]")
        out = strip(mp4, Path(strip_path), work=work)
        rep["strip"] = str(out)
        print(f"  {out}  {Image.open(out).size}")

    rep["ok"] = ok_all
    rep["checks"] = {g["gate"]: g["passed"] for g in _CHECKS}
    rep["check_details"] = _CHECKS
    _CHECKS = None
    if report:
        Path(report).parent.mkdir(parents=True, exist_ok=True)
        Path(report).write_text(json.dumps(rep, indent=1))
    print(f"\n{'ALL GATES PASS' if ok_all else 'SOME GATES FAILED'}")

    if proof:
        from engine.proof import build_proof
        build_proof(mp4, plan, rep, Path(proof))
    return rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mp4", required=True)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--traces", default=None)
    ap.add_argument("--strip", default=None)
    ap.add_argument("--proof", default=None)
    ap.add_argument("--report", default=None)
    a = ap.parse_args(argv)
    plan = json.loads(Path(a.plan).read_text())
    rep = run(Path(a.mp4), plan, a.traces and Path(a.traces), a.strip and Path(a.strip),
              a.proof and Path(a.proof), a.report and Path(a.report))
    return 0 if rep.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
