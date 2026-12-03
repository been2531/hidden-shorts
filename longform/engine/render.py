#!/usr/bin/env python3
"""render - the shared film renderer: one ffmpeg pipe, segment by segment.

The picture is built at 1920x1080 on the CPU, so the renderer stays deliberately
plain: a scene hands back a frame, the film adds its grain, its cut blend and
its fades, and the bytes go into one encoder.  Everything that is a *choice*
lives in the episode spec, not here:

  encoder   crf / maxrate / bufsize / preset / keyint - v3 ships CRF 19-20 with
            a VBV ceiling so a 90 s 1080p film lands in YouTube's 70-95 MB band
            (v2's CRF 17 was 164 MB), and `+faststart` so it plays before it
            finishes downloading.
  grain     sigma and tile count (grain is charged to the encoder as bitrate).
  fades     seconds of fade in at 0 and out at the end.

`traces` carries every drawn text box with the ground measured under it, so the
gate reads the delivered pixels rather than the scene's intent.

    python -m engine.render --plan build/v3/plan.json --out build/v3/film.mp4
    python -m engine.render --plan ... --still 36.2
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

import engine  # noqa: F401
import lf_tokens as LT
from engine import ffmpeg as _ffmpeg
from engine import scene_templates as ST

HERE = Path(__file__).resolve().parent.parent
W, H = LT.W, LT.H
DIS = 0.04


def ffmpeg_exe() -> str:
    return _ffmpeg.ffmpeg_exe()


class Film:
    def __init__(self, plan: dict | Path):
        self.plan = json.loads(Path(plan).read_text()) if not isinstance(plan, dict) else plan
        self.fps = int(self.plan.get("fps", 30))
        self.duration = float(self.plan["duration"])
        self.n = int(round(self.duration * self.fps))
        self.scenes = ST.build_scenes(self.plan)
        self.bounds = [(s.t0, s.t1) for s in self.scenes]
        style = self.plan.get("style") or {}
        g = style.get("grain") or {}
        self.sigma = float(g.get("sigma", 1.5))
        self.fades = style.get("fades") or {}
        self.grain = self._grain(int(g.get("tiles", 8)), self.sigma)
        self._prepared = False

    def _grain(self, n: int, sigma: float):
        rng = np.random.default_rng(20261202)
        return [rng.normal(0, sigma, (H, W, 1)).astype(np.float32) for _ in range(max(1, n))]

    def prepare(self):
        if self._prepared:
            return
        for s in self.scenes:
            s.prepare()
        self._prepared = True

    def at(self, t: float):
        for s, (t0, t1) in zip(self.scenes, self.bounds):
            if t0 - 1e-9 <= t < t1 - 1e-9:
                return s
        return self.scenes[-1]

    def raw(self, t: float):
        sc = self.at(t)
        rec: list = []
        img = sc.frame(t - sc.t0, sc.t1 - sc.t0, rec)
        for idx, s in enumerate(self.scenes):
            t0 = s.t0
            if t0 > 0 and t0 <= t < t0 + DIS and idx > 0:
                w = (t - t0) / DIS
                prev = self.scenes[idx - 1]
                a = prev.frame(t - prev.t0, prev.t1 - prev.t0, [])
                img = Image.blend(a, img, float(min(1.0, max(0.0, w))))
                break
        return img, rec

    def frame(self, i: int):
        t = i / self.fps
        img, rec = self.raw(t)
        a = np.asarray(img, np.float32)
        if self.sigma > 0:
            a = a + self.grain[i % len(self.grain)]
        k = 1.0
        fi = float(self.fades.get("in", 1.0))
        fo = float(self.fades.get("out", 0.9))
        if t < fi and fi > 0:
            k = float((t / fi) ** 1.5)
        if t > self.duration - fo and fo > 0:
            k *= float(((self.duration - t) / fo) ** 1.3)
        if k < 0.999:
            a = a * k + np.array((8, 12, 18), np.float32) * (1 - k) * 0.6
        return np.clip(a, 0, 255).astype(np.uint8), rec

    # -- encoder -------------------------------------------------------------
    def encoder_args(self) -> list:
        e = self.plan.get("encoder") or {}
        args = ["-c:v", "libx264", "-preset", str(e.get("preset", "medium")),
                "-crf", str(e.get("crf", 19)), "-pix_fmt", "yuv420p",
                "-profile:v", "high", "-tune", "film",
                "-g", str(int(e.get("keyint", self.fps * 2)))]
        if e.get("maxrate"):
            args += ["-maxrate", str(e["maxrate"]), "-bufsize", str(e.get("bufsize", "16M"))]
        if e.get("faststart", True):
            args += ["-movflags", "+faststart"]
        return args

    def render(self, out: Path, from_t: float = 0.0, to_t: float | None = None,
               trace_path: Path | None = None, quiet: bool = False) -> dict:
        self.prepare()
        out = Path(out)
        out.parent.mkdir(parents=True, exist_ok=True)
        i0 = int(round(from_t * self.fps))
        i1 = self.n if to_t is None else min(self.n, int(round(to_t * self.fps)))
        cmd = [ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
               "-r", str(self.fps), "-i", "-", "-an"] + self.encoder_args() + [str(out)]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                stderr=subprocess.PIPE)
        t_start = time.time()
        traces, samples = [], []
        try:
            for i in range(i0, i1):
                arr, rec = self.frame(i)
                try:
                    proc.stdin.write(arr.tobytes())
                except BrokenPipeError:
                    break
                tt = round(i / self.fps, 3)
                sc = self.at(tt)
                if trace_path is not None:
                    traces.extend(dict(r, t=tt, scene=sc.key) for r in rec)
                if (i - i0) % 15 == 0:
                    samples.append(dict(t=tt, scene=sc.key, boxes=[dict(r) for r in rec]))
                if not quiet and (i - i0) % 150 == 0:
                    el = time.time() - t_start
                    done = i - i0 + 1
                    print(f"  {done}/{i1 - i0}  {el:6.1f}s  {el / done * 1000:5.0f} ms/frame",
                          flush=True)
        finally:
            proc.stdin.close()
            err = proc.stderr.read().decode()[-1500:]
            proc.wait()
        if proc.returncode != 0:
            raise SystemExit(f"ffmpeg failed ({proc.returncode}):\n{err}")
        if trace_path is not None:
            trace_path.parent.mkdir(parents=True, exist_ok=True)
            trace_path.write_text(json.dumps(dict(fps=self.fps, traces=traces,
                                                  samples=samples), ensure_ascii=False))
        dt = time.time() - t_start
        return dict(out=str(out), frames=i1 - i0, seconds=round(dt, 1),
                    ms_per_frame=round(dt / max(1, i1 - i0) * 1000, 1),
                    mb=round(out.stat().st_size / 1e6, 1) if out.is_file() else 0.0)

    def render_segments(self, out: Path, seg: float = 12.0,
                        traces_dir: Path | None = None, quiet: bool = False) -> dict:
        """Render in independent segments and join them without re-encoding."""
        work = out.parent / (out.stem + "_seg")
        work.mkdir(parents=True, exist_ok=True)
        t0 = 0.0
        parts, trace_files, total = [], [], 0
        while t0 < self.duration - 1e-6:
            t1 = min(self.duration, t0 + seg)
            part = work / f"s_{int(t0 * 1000):06d}.mp4"
            tp = (traces_dir or work) / f"tr_{int(t0 * 1000):06d}.json"
            if not part.is_file() or part.stat().st_size < 1000:
                # write under a scratch name and rename when the encoder exits 0: a run
                # killed mid-segment (timeout, cancelled job) must not leave a file the
                # next run mistakes for a finished segment
                tmp_part = part.with_name(part.stem + ".partial.mp4")
                tmp_tr = tp.with_name(tp.stem + ".partial.json")
                r = self.render(tmp_part, from_t=t0, to_t=t1, trace_path=tmp_tr, quiet=quiet)
                tmp_part.replace(part)
                if tmp_tr.is_file():
                    tmp_tr.replace(tp)
                total += int(r["seconds"])
            parts.append(part)
            trace_files.append(tp)
            t0 = t1
        lst = work / "concat.txt"
        lst.write_text("\n".join(f"file '{p.resolve()}'" for p in parts) + "\n")
        ff = ffmpeg_exe()
        subprocess.run([ff, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat",
                        "-safe", "0", "-i", str(lst), "-c", "copy", str(out)], check=True)
        # merge the traces so one qc run sees the whole film
        all_tr = []
        for tp in trace_files:
            if tp.is_file():
                all_tr.extend(json.loads(tp.read_text())["traces"])
        merged = (traces_dir or work) / "traces_all.json"
        merged.write_text(json.dumps(dict(fps=self.fps, traces=all_tr), ensure_ascii=False))
        return dict(out=str(out), parts=len(parts), render_seconds=total,
                    mb=round(out.stat().st_size / 1e6, 1), traces=str(merged),
                    frames=len(all_tr))

    def still(self, t: float, out: Path) -> Path:
        self.prepare()
        i = int(round(t * self.fps))
        arr, rec = self.frame(i)
        out.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(arr).save(out)
        print(f"  {out}  t={t:.2f}  scene={self.at(t).key}  boxes={len(rec)}")
        return out


def mux(video: Path, audio: Path, out: Path, bitrate: str = "192k") -> dict:
    """Join picture and mix, keep the video stream untouched, faststart."""
    ff = ffmpeg_exe()
    cmd = [ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(video),
           "-i", str(audio), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
           "-c:a", "aac", "-b:a", bitrate, "-ar", "48000", "-shortest",
           "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)
    return dict(out=str(out), mb=round(out.stat().st_size / 1e6, 1))


def concat_parts(parts, out: Path) -> None:
    lst = out.parent / (out.stem + "_list.txt")
    lst.write_text("\n".join(f"file '{Path(p).resolve()}'" for p in parts) + "\n")
    subprocess.run([ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", "-f", "concat",
                    "-safe", "0", "-i", str(lst), "-c", "copy", str(out)], check=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--out", default=str(HERE / "build" / "v3" / "film.mp4"))
    ap.add_argument("--still", type=float, default=None)
    ap.add_argument("--still-out", default=None)
    ap.add_argument("--segment", type=float, default=12.0)
    a = ap.parse_args(argv)
    plan = json.loads(Path(a.plan).read_text())
    film = Film(plan)
    if a.still is not None:
        film.still(a.still, Path(a.still_out or (HERE / "build" / "v3" / f"still_{a.still:05.1f}.png")))
        return 0
    r = film.render_segments(Path(a.out), seg=a.segment)
    print(json.dumps(r, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
