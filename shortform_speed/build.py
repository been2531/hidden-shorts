"""Build one SPEED episode end to end.

    python3 -m shortform_speed.build shortform_speed/episodes/hs_speed_race_9x16.json \
        --out /workspace/downloads

Order matters and is the point of the format: the voice is synthesised first (median of three
takes), the word clock is measured on the take that wins, the beats and every cue are derived
from that clock, the picture is rendered against it, and only then is the bed and the SFX mixed
and mastered. Nothing on screen is timed by hand.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path

from . import config, film, music, voice


def encode(fr_iter, wav, out_mp4, crf=18, preset="medium"):
    cmd = [config.ffmpeg(), "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{config.W}x{config.H}",
           "-r", str(config.FPS), "-i", "-",
           "-i", str(wav),
           "-map", "0:v:0", "-map", "1:a:0",
           "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
           "-r", str(config.FPS), "-threads", "4",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
           "-movflags", "+faststart", "-shortest", str(out_mp4)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = 0
    for fr in fr_iter:
        p.stdin.write(fr)
        n += 1
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("ffmpeg encode failed")
    return n


def dense_sheet(mp4, out_jpg, step_s=0.4, cols=8, cell=(270, 480), n_frames=None):
    """0.4 s strip of the delivered file: exactly one cell per 0.4 s, no duplicated tail frame."""
    every = max(1, int(round(step_s * config.FPS)))
    if not n_frames:
        out = subprocess.run([config.ffmpeg(), "-v", "error", "-i", str(mp4), "-map", "0:v:0",
                              "-c", "copy", "-f", "null", "-"], capture_output=True, text=True).stderr
        n_frames = 0
    n_cells = max(1, (n_frames + every - 1) // every)
    rows = max(1, (n_cells + cols - 1) // cols)
    vf = (f"select='not(mod(n\\,{every}))',scale={cell[0]}:{cell[1]},"
          f"tile={cols}x{rows}:padding=4:margin=10:color=0x090c10")
    subprocess.run([config.ffmpeg(), "-y", "-v", "error", "-i", str(mp4), "-vf", vf,
                    "-frames:v", "1", "-fps_mode", "passthrough", "-q:v", "2", str(out_jpg)],
                   check=True)
    return {"cells": n_cells, "cols": cols, "rows": rows, "step_s": step_s, "path": str(out_jpg)}


def build(ep_path, out_dir=None, keep_work=True):
    t_all = time.time()
    ep = json.loads(Path(ep_path).read_text())
    sid = ep.get("id", "speed")
    run = config.RUNS / sid
    work = run / "work"
    work.mkdir(parents=True, exist_ok=True)
    log = {"id": sid, "steps": {}}

    t = time.time()
    clock = voice.build_clock(ep, work / "voice")
    log["steps"]["voice"] = round(time.time() - t, 1)
    log["total_s"] = clock["total"]
    log["lines"] = [{"say": l["say"], "start": l["start"], "dur": l["dur"]} for l in clock["lines"]]

    fl = film.Film(clock)
    log["beats"] = [{"name": b.name, "t0": round(b.t0, 2), "t1": round(b.t1, 2)} for b in fl.beats]
    log["cues"] = {k: round(v, 3) for k, v in fl.cues.items()}

    t = time.time()
    aud = music.build(clock, fl.beats, fl.cues, work)
    log["steps"]["audio"] = round(time.time() - t, 1)
    log["audio"] = aud

    t = time.time()
    mp4 = run / f"{sid}.mp4"
    n = encode(fl.frames(), aud["mix_wav"], mp4)
    log["steps"]["render"] = round(time.time() - t, 1)
    log["frames"] = n
    log["s_per_frame"] = round((time.time() - t) / max(1, n), 3)

    dest_dir = Path(out_dir) if out_dir else config.OUT
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / ep.get("out_name", f"{sid}.mp4")
    dest.write_bytes(mp4.read_bytes())
    log["mp4"] = str(dest)

    sheet = dest_dir / (Path(ep.get("out_name", f"{sid}.mp4")).stem + "_sheet_0.4s.jpg")
    log["sheet"] = dense_sheet(dest, sheet, n_frames=n)

    info = subprocess.run([config.ffmpeg(), "-hide_banner", "-i", str(dest)],
                          capture_output=True, text=True).stderr
    log["probe"] = [ln.strip() for ln in info.splitlines() if "Stream #" in ln or "Duration" in ln]
    log["loudness"] = music.measure(aud["mix_wav"])
    log["wall_s"] = round(time.time() - t_all, 1)
    (run / "build_log.json").write_text(json.dumps(log, indent=1, ensure_ascii=False))
    return log


def main():
    ap = argparse.ArgumentParser(description="SPEED — one continuous 9:16 race")
    ap.add_argument("episode")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    log = build(a.episode, a.out)
    print(json.dumps({k: log[k] for k in ("mp4", "total_s", "frames", "s_per_frame", "loudness",
                                         "steps", "sheet")}, indent=1))


if __name__ == "__main__":
    main()
