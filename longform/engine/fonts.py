#!/usr/bin/env python3
"""fonts - the one place the long form asks for a typeface.

The engine used to carry three hard-coded font paths: Inter inside the repo, and
on the render box a Korean face at `/usr/share/fonts/pickle-hwp/...` for the
contact sheets, plus DejaVu for strip labels.  A clean CI runner has none of
that, and a missing file used to fall back to Pillow's 11 px bitmap - a sheet
that looks fine in the log and unreadable on screen.

Now:

  inter(weight)   the five bundled Inter files (`fonts/`, OFL).  Missing -> error.
  hangul()        Korean type, only needed for Korean sheet labels.  Looked up in
                  LONGFORM_HANGUL_FONT, then the repo's fonts dir, then the
                  distro's Noto CJK (the CI installs fonts-noto-cjk).  Missing ->
                  FontMissing; there is no silent Latin fallback that would print
                  boxes instead of words.
  mono(size)      a small label face for strips/sheets: DejaVu if present, else
                  Pillow's scalable default.  Labels are not typography; this one
                  is allowed not to exist.

Env: LONGFORM_FONTS (a directory with Inter-*.ttf), LONGFORM_HANGUL_FONT (a file).
"""
from __future__ import annotations

import os
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent          # longform/
FONT_DIR = Path(os.environ.get("LONGFORM_FONTS") or (HERE / "fonts"))
WEIGHTS = {"400": "Inter-400.ttf", "500": "Inter-500.ttf", "600": "Inter-600.ttf",
           "700": "Inter-700.ttf", "800": "Inter-800.ttf"}
HANGUL_CANDIDATES = (
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJKkr-Regular.otf",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansKR-Regular.ttf",
)
MONO_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/dejavu/DejaVuSansMono.ttf",
)


class FontMissing(RuntimeError):
    """A face the film needs is not on this machine - said out loud, not swapped."""


def inter(weight: str | int = "400") -> Path:
    w = str(weight)
    if w not in WEIGHTS:
        raise FontMissing(f"no Inter weight {w!r} (have {sorted(WEIGHTS)})")
    p = FONT_DIR / WEIGHTS[w]
    if not p.is_file():
        raise FontMissing(f"Inter {w} missing: {p} (set LONGFORM_FONTS or restore longform/fonts)")
    return p


def hangul() -> Path:
    env = os.environ.get("LONGFORM_HANGUL_FONT")
    if env:
        p = Path(env)
        if p.is_file():
            return p
        raise FontMissing(f"LONGFORM_HANGUL_FONT points at a missing file: {p}")
    for p in (FONT_DIR / "NotoSansCJKkr-Regular.otf", FONT_DIR / "NotoSansKR-Regular.ttf"):
        if p.is_file():
            return p
    for c in HANGUL_CANDIDATES:
        if Path(c).is_file():
            return Path(c)
    raise FontMissing("no Korean font: install fonts-noto-cjk, bundle one in longform/fonts, "
                      "or set LONGFORM_HANGUL_FONT")


def has_hangul() -> bool:
    try:
        hangul()
        return True
    except FontMissing:
        return False


def load(size: int, weight: str | int = "400"):
    from PIL import ImageFont
    return ImageFont.truetype(str(inter(weight)), size)


def load_hangul(size: int):
    from PIL import ImageFont
    return ImageFont.truetype(str(hangul()), size)


def load_any(text: str, size: int, weight: str | int = "400"):
    """A face that can actually draw `text`: Korean if the string needs it."""
    if any("\uac00" <= ch <= "\ud7a4" for ch in str(text)):
        return load_hangul(size)
    return load(size, weight)


def mono(size: int):
    """A small label face.  Falls back to Pillow's scalable default, never fails."""
    from PIL import ImageFont
    env = os.environ.get("LONGFORM_MONO_FONT")
    for c in ([env] if env else []) + list(MONO_CANDIDATES):
        if c and Path(c).is_file():
            try:
                return ImageFont.truetype(str(c), size)
            except Exception:
                pass
    try:
        return ImageFont.load_default(size)          # Pillow >= 10.1: scalable
    except TypeError:
        return ImageFont.load_default()


def report() -> dict:
    """What a preflight prints: which face resolved, from where."""
    out = {}
    for w in sorted(WEIGHTS):
        try:
            out[w] = str(inter(w))
        except FontMissing as e:
            out[w] = f"MISSING ({e})"
    try:
        out["hangul"] = str(hangul())
    except FontMissing:
        out["hangul"] = "MISSING (only needed for Korean sheet labels)"
    return out
