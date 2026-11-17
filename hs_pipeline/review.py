"""Independent review stage (pipeline QC, after the final render passes the
automatic gates).

Automatic gates cannot judge everything a viewer feels (dead air, a hand
that pops, sound that feels thin).  So a passing FINAL render is NOT ready
by itself: qc builds a review pack and pauses with ONE wake for the AI
(videoReview).  READY is written only after a score >= min_score has been
recorded for THIS exact mp4 (sha256) through the CLI:

  python3 -m hs_pipeline.review hs_102_fuel_nozzle --score 8 --by "videoReview" --notes "..."
  python3 -m hs_pipeline.review hs_102_fuel_nozzle --show

Pack (per run):  out/<ep>/review/contact_sheet.png  (dense: every 0.25 s)
                 out/<ep>/review/audio.png          (waveform + RMS dB + onsets + silences)
                 runs/<ep>/review_request.json      (what to review, rubric, CLI)"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from .common import ROOT, now, rel, run_dir

MIN_SCORE = 7.0
RUBRIC = [
    "first 0.5 s: visible + audible event, hook text readable",
    "no dead air: something salient changes at least every ~2.5 s, payoff hold <= 1.5 s",
    "sound: dense and synced (beds under flows/suction, SFX on every state change, no silence > 1 s)",
    "photo -> 2D transition: registered outline, nothing pops (hand carried as a line)",
    "principle part glow clearly visible; moving parts readable on a phone",
    "cuts: hard cuts, constant stage lens, no floating magnifier",
    "loop seam and payoff land; overall 'would I rewatch'",
]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def review_dir(ep: str) -> Path:
    return ROOT / "out" / ep / "review"


def request_path(ep: str) -> Path:
    return run_dir(ep) / "review_request.json"


def score_path(ep: str) -> Path:
    return run_dir(ep) / "review.json"


def contact_sheet(mp4: Path, out: Path, every_s: float = 0.25, cols: int = 8, w: int = 180) -> Path:
    """Dense contact sheet with timestamps (ffmpeg, nice 19)."""
    import math
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp4)],
                               capture_output=True, text=True).stdout.strip() or 0)
    n = max(1, int(math.ceil(dur / every_s)))
    rows = int(math.ceil(n / cols))
    vf = (f"fps=1/{every_s},scale={w}:-2,drawtext=text='%{{pts\\:hms}}':x=4:y=4:fontsize=14:fontcolor=white:"
          f"box=1:boxcolor=black@0.6,tile={cols}x{rows}:padding=3:color=white")
    out.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["nice", "-n", "19", "ffmpeg", "-v", "error", "-y", "-i", str(mp4), "-vf", vf, "-frames:v", "1", str(out)],
                       capture_output=True, text=True)
    if r.returncode != 0:   # drawtext may be missing (no fontconfig): plain tiles
        vf = f"fps=1/{every_s},scale={w}:-2,tile={cols}x{rows}:padding=3:color=white"
        subprocess.run(["nice", "-n", "19", "ffmpeg", "-v", "error", "-y", "-i", str(mp4), "-vf", vf, "-frames:v", "1", str(out)],
                       check=True)
    return out


def audio_plot(mp4: Path, out: Path, sr: int = 22050) -> dict:
    """Waveform + RMS (dB) + onset strength; marks silences > 1 s (RMS < -45 dBFS)."""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp4), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True).stdout
    x = np.frombuffer(raw, np.float32)
    hop = sr // 100
    nfr = max(1, len(x) // hop)
    fr = x[:nfr * hop].reshape(nfr, hop)
    rms = 20 * np.log10(np.sqrt((fr ** 2).mean(1)) + 1e-9)
    # onset strength: positive spectral flux
    win = 1024
    spec = []
    for i in range(nfr):
        seg = x[i * hop: i * hop + win]
        if len(seg) < win:
            seg = np.pad(seg, (0, win - len(seg)))
        spec.append(np.abs(np.fft.rfft(seg * np.hanning(win))))
    S = np.log1p(np.array(spec))
    flux = np.r_[0, np.maximum(0, np.diff(S, axis=0)).sum(1)]
    # transient = local peak standing well above its own 0.5 s neighbourhood
    # (a global threshold misses SFX that sit on a loud bed)
    on = []
    for i in range(1, nfr - 1):
        lo, hi = max(0, i - 25), min(nfr, i + 26)
        base = float(np.median(flux[lo:hi]))
        if flux[i] == flux[max(0, i - 5):i + 6].max() and flux[i] - base > max(30.0, 1.0 * base):
            if not on or i - on[-1] > 8:
                on.append(i)
    t = np.arange(nfr) / 100.0
    quiet = rms < -45
    sil, run0 = [], None
    for i, q in enumerate(list(quiet) + [False]):
        if q and run0 is None:
            run0 = i
        elif not q and run0 is not None:
            if (i - run0) / 100.0 > 1.0:
                sil.append([round(run0 / 100.0, 2), round(i / 100.0, 2)])
            run0 = None
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(3, 1, figsize=(14, 7), sharex=True)
    ax[0].plot(np.arange(len(x)) / sr, x, lw=0.3, color="#334")
    ax[0].set_ylabel("wave")
    ax[1].plot(t, rms, lw=0.8, color="#a33")
    ax[1].axhline(-45, ls="--", color="grey", lw=0.6)
    ax[1].set_ylabel("RMS dBFS")
    ax[2].plot(t, flux, lw=0.6, color="#36a")
    for i in on:
        for a in ax:
            a.axvline(i / 100.0, color="orange", lw=0.5, alpha=0.6)
    for a0, a1 in sil:
        for a in ax:
            a.axvspan(a0, a1, color="red", alpha=0.15)
    ax[2].set_ylabel("onset flux")
    ax[2].set_xlabel("s")
    ax[2].set_xticks(np.arange(0, t[-1] + 0.5, 0.5), minor=True)
    for a in ax:
        a.grid(True, which="both", lw=0.3, alpha=0.5)
    fig.suptitle(f"{mp4.name}: {len(on)} onsets, silences>1s: {sil or 'none'}")
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=90)
    plt.close(fig)
    return {"onsets_s": [round(i / 100.0, 2) for i in on], "silences_gt_1s": sil,
            "rms_db_median": round(float(np.median(rms)), 1)}


def make_request(ep: str, mp4: Path, story_hash: str, min_score: float = MIN_SCORE) -> dict:
    mp4 = Path(mp4)
    d = review_dir(ep)
    sheet = contact_sheet(mp4, d / "contact_sheet.png")
    au = audio_plot(mp4, d / "audio.png")
    req = {"ep": ep, "mp4": rel(mp4), "sha256": sha256(mp4), "story_hash": story_hash, "t": now(),
           "contact_sheet": rel(sheet), "audio_plot": rel(d / "audio.png"), "audio": au,
           "rubric": RUBRIC, "min_score": min_score, "who": "ai", "what": "videoReview",
           "record": f"python3 -m hs_pipeline.review {ep} --score <0-10> --by videoReview --notes \"...\"",
           "then": f"python3 -m hs_pipeline.run {ep}"}
    request_path(ep).write_text(json.dumps(req, indent=1, ensure_ascii=False))
    return req


def recorded(ep: str, mp4: Path) -> dict | None:
    """The recorded review for THIS mp4 (sha256 match) or None."""
    p = score_path(ep)
    if not p.exists():
        return None
    try:
        r = json.loads(p.read_text())
    except ValueError:
        return None
    return r if r.get("sha256") == sha256(Path(mp4)) else None


def record(ep: str, score: float, by: str, notes: str = "") -> dict:
    rq = request_path(ep)
    if not rq.exists():
        raise SystemExit(f"no review request for {ep} (qc writes it after a passing final render)")
    req = json.loads(rq.read_text())
    mp4 = ROOT / req["mp4"]
    if not mp4.exists() or sha256(mp4) != req["sha256"]:
        raise SystemExit("the mp4 changed since the review request - review the current render")
    if not (0 <= score <= 10):
        raise SystemExit("score must be 0..10")
    rec = {"ep": ep, "mp4": req["mp4"], "sha256": req["sha256"], "score": float(score), "by": by, "notes": notes,
           "min_score": req.get("min_score", MIN_SCORE), "pass": float(score) >= float(req.get("min_score", MIN_SCORE)),
           "t": now()}
    score_path(ep).write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    hist = run_dir(ep) / "review_history.jsonl"
    with open(hist, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ep")
    ap.add_argument("--score", type=float)
    ap.add_argument("--by", default="videoReview")
    ap.add_argument("--notes", default="")
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args(argv)
    if a.show or a.score is None:
        for p in (request_path(a.ep), score_path(a.ep)):
            print(p.name, p.read_text() if p.exists() else "(none)")
        return 0
    print(json.dumps(record(a.ep, a.score, a.by, a.notes), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
