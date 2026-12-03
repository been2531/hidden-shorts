#!/usr/bin/env python3
"""audio - the narration mix an episode plan is cut to.

Three modes, because a re-render and a new episode are different jobs:

  reuse   the v2 film's already-measured mix (90.00 s, -14.00 LUFS).  The v3
          timeline is derived from the same takes with the same rules, so the
          cuts land on the same words; the file is copied, never re-encoded.
  synth   a new episode: speak every line once through `audio_engine`, place
          the takes, run the bed/sfx mix.  This is the v2 `lf_audio` path, now
          driven by the episode spec instead of a module-level LINES table.
  silent  a bed of silence at the exact plan length - used by tests and by any
          picture-only pass, so the renderer never needs a mix to exist.

    python -m engine.audio --plan build/v3/plan.json
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

import engine  # noqa: F401
from engine.render import ffmpeg_exe

HERE = Path(__file__).resolve().parent.parent


def duration_of(path: Path) -> float:
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", str(path)],
                       capture_output=True, text=True)
    import re
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", r.stderr)
    if not m:
        return 0.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def ensure_mix(plan: dict, base: Path = HERE, out: Path | None = None) -> dict:
    """Produce (or reuse) the mix this plan's cuts were derived from."""
    a = plan.get("audio") or {}
    mode = a.get("mode", "reuse")
    dur = float(plan["duration"])
    out = Path(out or (base / "build" / "v3" / "mix.wav"))
    out.parent.mkdir(parents=True, exist_ok=True)

    if mode == "reuse":
        src = Path(a["path"])
        if not src.is_absolute():
            src = base / src
        if not src.is_file():
            raise FileNotFoundError(f"audio reuse source missing: {src}")
        d = duration_of(src)
        if abs(d - dur) > 0.12:
            raise ValueError(f"reused mix is {d:.2f}s, plan is {dur:.2f}s - not the same cut")
        if not out.is_file() or out.stat().st_size != src.stat().st_size:
            shutil.copyfile(src, out)
        return dict(mode=mode, path=str(out), seconds=round(d, 3))

    if mode == "silent":
        subprocess.run([ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error",
                        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                        "-t", f"{dur:.3f}", "-c:a", "pcm_s16le", str(out)], check=True)
        return dict(mode=mode, path=str(out), seconds=round(dur, 3))

    if mode == "synth":
        import audio_engine as AE

        voice = dict(a.get("voice") or (plan.get("voice") or {}))
        # a voice cache is a build artifact: keep it next to this episode's build,
        # never at a path that only exists on one machine
        if voice.get("cache_dir"):
            cd = Path(voice["cache_dir"])
            voice["cache_dir"] = str(cd if cd.is_absolute() else base / cd)
        take_dir = Path(a.get("take_dir") or (out.parent / "ae_take"))
        take_dir.mkdir(parents=True, exist_ok=True)
        takes = {}
        for ln in plan["lines"]:
            if not ln.get("src") or not Path(ln["src"]).is_file():
                tk = AE.synth_line(dict(id=ln["id"], text=ln["text"]), voice, take_dir)
                takes[ln["id"]] = dict(wav=tk.wav, words=tk.words, dur=round(tk.dur, 4))
                ln["src"] = str(tk.wav)
                ln["words"] = tk.words
                ln["dur_hint"] = round(tk.dur, 4)
        plan_path = out.parent / "plan_audio.json"
        plan_path.write_text(json.dumps(plan, ensure_ascii=False))
        rep = out.parent / "audio_report.json"
        AE.run(str(plan_path), str(out), str(rep))
        return dict(mode=mode, path=str(out), seconds=round(duration_of(out), 3),
                    takes=len(takes), report=str(rep))

    raise ValueError(f"unknown audio mode {mode!r}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    plan = json.loads(Path(a.plan).read_text())
    r = ensure_mix(plan, out=a.out and Path(a.out))
    print(json.dumps(r, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
