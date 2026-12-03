#!/usr/bin/env python3
"""One comparison sheet per CI run: a column per episode, the QA verdict on the header, three frames.

env: OUT_DIR (default ci_out), EPISODES (space separated; default: every *.qa.json in OUT_DIR)
Writes OUT_DIR/ci_sheet.jpg. Needs ffmpeg/ffprobe on PATH and Pillow.

The step's contract is "always a sheet, always exit 0": a render that failed leaves no mp4 and
the notify job runs on its own runner, so the directory may not exist at all (it is created),
a missing frame becomes a "no frame" cell, and if drawing itself throws, an error sheet is
written instead of failing the notification step.
"""
from __future__ import annotations

import io
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ci_common as C  # noqa: E402

FW, FH = 270, 480          # portrait (9:16 shorts) - the default, unchanged
LW, LH = 480, 270          # landscape (16:9 long form): the frame turned on its side
COL = {"PASS": (46, 160, 67), "WARN": (219, 171, 9), "FAIL": (207, 34, 46)}
FRACS = (0.15, 0.50, 0.85)
REPO = Path(__file__).resolve().parents[1]
FONT = REPO / "nfmt" / "assets" / "fonts" / "ArchivoBlack-Regular.ttf"


def ffmpeg(name: str = "ffmpeg") -> str:
    """$PATH first, then HS_FFMPEG, then imageio-ffmpeg's bundled build.

    The long-form runs pin imageio-ffmpeg (its own encoder) and may not have apt's
    ffmpeg on PATH; without this fallback every 16:9 film was measured as portrait
    and got the shorts' 270x480 tile.
    """
    import shutil
    hit = shutil.which(name)
    if hit:
        return hit
    if name == "ffmpeg":
        env = os.environ.get("HS_FFMPEG") or os.environ.get("LONGFORM_FFMPEG")
        if env:
            return env
        try:
            import imageio_ffmpeg
            return imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            pass
    return name


def font(size: int):
    from PIL import ImageFont
    try:
        if FONT.is_file():
            return ImageFont.truetype(str(FONT), size)
    except Exception:
        pass
    return ImageFont.load_default()


def duration(path: str):
    try:
        r = subprocess.run([ffmpeg("ffprobe"), "-v", "error", "-show_entries", "format=duration",
                            "-of", "csv=p=0", path], capture_output=True, text=True, timeout=60)
        return float(r.stdout.strip())
    except Exception:
        pass
    try:                                  # no ffprobe on this machine: read ffmpeg's banner
        import re
        r = subprocess.run([ffmpeg(), "-hide_banner", "-i", path], capture_output=True,
                           text=True, timeout=60)
        m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", r.stderr or "")
        if m:
            return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    except Exception:
        pass
    return None


def frame_size(path: str):
    """(w, h) of the video stream, or None.  ffprobe first, then ffmpeg's banner."""
    try:
        r = subprocess.run([ffmpeg("ffprobe"), "-v", "error", "-select_streams", "v:0",
                            "-show_entries", "stream=width,height", "-of", "csv=p=0", path],
                           capture_output=True, text=True, timeout=60)
        a, b = r.stdout.strip().split(",")[:2]
        if int(a) > 0 and int(b) > 0:
            return int(a), int(b)
    except Exception:
        pass
    try:
        r = subprocess.run([ffmpeg(), "-hide_banner", "-i", path], capture_output=True,
                           text=True, timeout=60)
        import re
        m = re.search(r"Video:.*?(\d{3,4})x(\d{3,4})", r.stderr)
        if m:
            return int(m.group(1)), int(m.group(2))
    except Exception:
        pass
    return None


def tile_for(path: str) -> tuple[int, int]:
    """A 16:9 film gets a 16:9 tile; anything else keeps the portrait column."""
    sz = frame_size(path) if path else None
    if sz and sz[0] > sz[1] * 1.2:
        return LW, LH
    return FW, FH


def frame(path: str, t: float, size: tuple[int, int] | None = None):
    from PIL import Image
    try:
        r = subprocess.run([ffmpeg(), "-nostdin", "-v", "error", "-ss", f"{t:.2f}", "-i", path,
                            "-frames:v", "1", "-vf",
                            "scale=%d:%d" % (size or (FW, FH)), "-f", "image2pipe",
                            "-vcodec", "png", "-"], capture_output=True, timeout=120)
        return Image.open(io.BytesIO(r.stdout)).convert("RGB")
    except Exception:
        return None


def _ensure_dir(path: str) -> str:
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    return d


def _save(sheet, path: str) -> str:
    """Save, creating the directory; fall back to the temp dir rather than lose the image."""
    try:
        _ensure_dir(path)
        sheet.save(path, quality=85)
        return path
    except Exception as e:  # uncreatable / read-only / full runner
        fallback = str(Path(tempfile.gettempdir()) / Path(path).name)
        try:
            sheet.save(fallback, quality=85)
        except Exception:
            pass
        print(f"WARN sheet not written to {path} ({type(e).__name__}: {e}); wrote {fallback}",
              file=sys.stderr)
        return fallback


def error_sheet(path: str, eps: list[str], err: BaseException):
    """A readable sheet for the case the sheet itself failed."""
    from PIL import Image, ImageDraw, ImageFont
    W = max(360, len(eps or ["(none)"]) * (FW + 8) + 8)
    try:
        im = Image.new("RGB", (W, 200), (18, 18, 22))
        d = ImageDraw.Draw(im)
        f = ImageFont.load_default()
        d.rectangle([0, 0, W, 64], fill=COL["FAIL"])
        d.text((10, 10), "CI SHEET FAILED", font=f, fill=(255, 255, 255))
        d.text((10, 80), f"{type(err).__name__}: {err}"[:160], font=f, fill=(240, 240, 240))
        d.text((10, 104), "episodes: " + " ".join(eps or ["(none)"]), font=f, fill=(220, 220, 220))
        d.text((10, 128), "this run produced no frames; see the render job log", font=f, fill=(200, 200, 200))
    except Exception as e:
        print(f"WARN could not draw an error sheet ({type(e).__name__}: {e})", file=sys.stderr)
        return None
    return _save(im, path)


def episodes(out: str) -> list[str]:
    listed = (os.environ.get("EPISODES") or "").split()
    if listed:
        return listed
    try:
        return sorted({p.name[: -len(C.SIDECAR_SUFFIX)] for p in Path(out).glob(f"*{C.SIDECAR_SUFFIX}")})
    except Exception:
        return []


def main() -> int:
    from PIL import Image, ImageDraw
    out = os.environ.get("OUT_DIR") or "ci_out"
    eps = episodes(out) or ["(none rendered)"]
    path = os.path.join(out, "ci_sheet.jpg")
    try:
        _ensure_dir(path)
        hf, sf = font(20), font(11)
        head_h = 96
        cols = []
        for e in eps:
            v = C.verdict(out, e)
            mp4 = v.get("mp4") or os.path.join(out, f"{e}.mp4")
            dur = duration(mp4) if os.path.isfile(mp4) else None
            cols.append((e, v, mp4, dur, tile_for(mp4)))
        W = sum(c[4][0] + 8 for c in cols) + 8
        H = head_h + len(FRACS) * (max(c[4][1] for c in cols) + 6) + 8
        sheet = Image.new("RGB", (W, H), (18, 18, 22))
        d = ImageDraw.Draw(sheet)
        x = 8
        for e, v, mp4, dur, (tw, th) in cols:
            tally = f"{v['qa_pass']}/{v['qa_total']}" if v["qa_total"] else "-"
            style = v.get("style", "N/A")
            d.rectangle([x, 4, x + tw, head_h - 4], fill=COL[v["status"]])
            d.text((x + 8, 6), e[:26], font=hf, fill=(255, 255, 255))
            d.text((x + 8, 34), f"{v['status']} {round(dur) if dur else '-'}s  QA {tally}  style {style}"
                   + (f"  {v['size_mb']} MB" if v.get("size_mb") else ""),
                   font=sf, fill=(255, 255, 255))
            d.text((x + 8, 54), (", ".join(v["fails"]) or "no failing gate")[:46], font=sf, fill=(255, 255, 255))
            d.text((x + 8, 72), (", ".join(v["fails"])[46:92]), font=sf, fill=(255, 255, 255))
            for j, fr in enumerate(FRACS):
                y = head_h + j * (max(c[4][1] for c in cols) + 6)
                im = frame(mp4, dur * fr, (tw, th)) if dur else None
                if im is None:
                    d.rectangle([x, y, x + tw, y + th], fill=(60, 60, 66))
                    d.text((x + 8, y + 8), "no frame", font=sf, fill=(220, 220, 220))
                else:
                    sheet.paste(im, (x, y))
                    d.text((x + 6, y + 4), f"t={dur * fr:.1f}s", font=sf, fill=(255, 255, 255))
            x += tw + 8
        path = _save(sheet, path)
        print("sheet", path, sheet.size)
    except Exception as e:  # the step promises a sheet and exit 0, even when it cannot draw one
        fallback = error_sheet(path, eps, e)
        print("sheet", fallback, "error fallback:", type(e).__name__, e, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
