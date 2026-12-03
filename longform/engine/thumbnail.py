#!/usr/bin/env python3
"""thumbnail - the 1280x720 still YouTube gets, taken from the film itself.

The channel's rule is that nothing is designed by hand and nothing is drawn off
the film: the opening cut is already a full-bleed plate with the hook on it
(eyebrow, place, one line of thesis), so the thumbnail is a frame of that cut,
cropped to 16:9 and scaled to YouTube's 1280x720. The spec's 2-4 word
`thumbnail_hook` is then set in the film's own face over a bottom scrim, so the
still reads as one message at 320x180 in a feed. `tools/ci_yt_private_upload.py`
attaches the file with `thumbnails.set`; this module only produces it.

    python -m engine.thumbnail --mp4 ci_out/<id>.mp4 --plan build/<id>/plan.json \
        --out ci_out/<id>.thumbnail.png

The suffix picks the format: `.png` (lossless type, the default the CI writes) or
`.jpg`. YouTube refuses a thumbnail over 2 MB, so a PNG that heavy is saved as a
JPEG beside it and that path is returned instead.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import engine  # noqa: F401
from engine import ffmpeg as _ff
from engine.render import ffmpeg_exe

TW, TH = 1280, 720
MAX_BYTES = 2 * 1000 * 1000     # YouTube's hard limit for a custom thumbnail
JPEG_QUALITY = 92


def pick_time(plan: dict) -> float:
    """The frame where the opening cut's type is all up and the plate still moves.

    The opening template fades its eyebrow at 0.30 s, its display at 0.62 s and
    its sub line at 1.10 s, so a little before the cut's 62 % mark has every line
    on screen with the camera already moving (no fade-in darkness).
    """
    cuts = plan.get("cuts") or []
    first = cuts[0] if cuts else None
    if not first:
        return 1.6
    t0, dur = float(first["t0"]), float(first["dur"])
    t = t0 + max(1.35, dur * 0.55)
    return round(min(t, t0 + dur - 0.10), 3)


def grab(mp4: Path, t: float, out: Path) -> Path:
    """One frame from the delivered film, scaled to 1280x720 (the film is 16:9)."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    ff = ffmpeg_exe()
    # -q:v only means something to the JPEG encoder; PNG is lossless without it
    enc = (["-q:v", "2"] if out.suffix.lower() in (".jpg", ".jpeg")
           else ["-compression_level", "6"])
    subprocess.run([ff, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{t:.3f}",
                    "-i", str(mp4), "-frames:v", "1",
                    "-vf", f"scale={TW}:{TH}:flags=lanczos", *enc, str(out)],
                   check=True)
    if not out.is_file() or out.stat().st_size == 0:
        # a time past the film's end: say so instead of returning a path to nothing
        raise RuntimeError(f"no frame at {t:.3f}s in {mp4.name} (ffmpeg wrote nothing)")
    return out


def hook_of(plan: dict) -> str:
    """The 2-4 word hook the spec carries for the thumbnail (never longer)."""
    data = ((plan.get("episode") or {}).get("data") or {})
    return str(data.get("thumbnail_hook") or "").strip()


def _layouts(words: list[str]):
    """Every way this hook is set: one line, or two lines split at a word boundary."""
    yield [" ".join(words)]
    for cut in range(1, len(words)):
        yield [" ".join(words[:cut]), " ".join(words[cut:])]


def fit_lines(probe, words: list[str], font, size: int, avail: float):
    """The layout and size that put the hook biggest on the frame.

    The channel's thumbnails are read at 320x180, so the hook is set as large as it can be:
    for each candidate layout the size that makes its longest line fill `avail` is computed,
    and the layout with the largest such size wins (fewer lines break the tie; a break at a
    sentence end edges out a break mid-sentence).
    """
    best = None
    for lines in _layouts(words):
        longest = max(probe.textlength(l, font=font) for l in lines)
        fit = size if longest <= avail else int(size * avail / longest)
        at_sentence = len(lines) == 1 or lines[0].rstrip()[-1] in ".?!"
        score = (fit, -len(lines), at_sentence)
        if best is None or score > best[0]:
            best = (score, lines, fit)
    return best[1], best[2]


def draw_hook(img, hook: str, *, size: int = 104) -> None:
    """The hook in the film's own face over a full-width bottom band.

    The band is opaque enough to cover the film's own opening type, so the still
    reads as one message (hook) over one plate, not two type systems fighting.
    """
    if not hook:
        return
    from PIL import Image as _I, ImageDraw, ImageFilter
    from engine import fonts
    w, h = img.size
    avail = w - 2 * 76
    font = fonts.load(size, "800")
    probe = ImageDraw.Draw(img)
    words = hook.split()
    lines, size = fit_lines(probe, words, font, size, avail)
    font = fonts.load(size, "800")
    band_h = int(h * 0.54)
    scrim = _I.new("L", (w, h), 0)
    d = ImageDraw.Draw(scrim)
    for i in range(band_h):
        y = h - band_h + i
        frac = i / max(1, band_h - 1)
        d.line([(0, y), (w, y)], fill=int(255 * min(1.0, max(0.0, (frac - 0.10) / 0.34))))
    scrim = scrim.filter(ImageFilter.GaussianBlur(8))
    img.paste(_I.new("RGB", (w, h), (3, 6, 10)), (0, 0), scrim)
    d = ImageDraw.Draw(img)
    line_h = int(size * 1.06)
    y = h - 54 - line_h * len(lines)
    for i, line in enumerate(lines):
        col = (248, 192, 0) if i == len(lines) - 1 else (244, 247, 252)
        d.text((78 + 4, y + 4), line, font=font, fill=(0, 0, 0))
        d.text((78, y), line, font=font, fill=col)
        y += line_h


def save(img, out: Path) -> Path:
    """Write `img` to `out` in the format its suffix names; PNG over 2 MB becomes a JPEG."""
    p = Path(out)
    if p.suffix.lower() in (".jpg", ".jpeg"):
        img.save(p, quality=JPEG_QUALITY)
    else:
        img.save(p)
        if p.stat().st_size > MAX_BYTES:      # YouTube would refuse it; the same pixels, smaller
            small = p.with_suffix(".jpg")
            img.save(small, quality=JPEG_QUALITY)
            p.unlink(missing_ok=True)
            p = small
    return p


def build_for_run(mp4: Path, plan: dict, out: Path) -> dict:
    """The 1280x720 still at `<out>`, hook drawn; `path` is what is actually on disk."""
    t = pick_time(plan)
    p = grab(mp4, t, out)
    hook = hook_of(plan)
    from PIL import Image as _I
    img = _I.open(p).convert("RGB")
    if img.size != (TW, TH):                  # the film is 16:9; belt and braces
        img = img.resize((TW, TH), _I.LANCZOS)
    if hook:
        draw_hook(img, hook)
    p = save(img, p)
    return dict(path=str(p), at=t, size=[TW, TH], hook=hook or None,
                kb=round(p.stat().st_size / 1000, 1))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mp4", required=True)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    plan = json.loads(Path(a.plan).read_text())
    print(json.dumps(build_for_run(Path(a.mp4), plan, Path(a.out)), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
