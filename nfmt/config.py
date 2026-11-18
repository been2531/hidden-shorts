"""Shared constants for the six @HiddenSystemsX formats.

Everything resolves relative to this file, so a clean checkout runs anywhere:

    <repo>/nfmt/config.py      -> PKG = <repo>/nfmt, REPO2 = <repo>
    <repo>/nfmt/assets/fonts/  the display faces (OFL, see nfmt/assets/fonts/LICENSE.md)
    <repo>/amp/                audio chain, -14 LUFS master, mp4 QA  (reused, not rebuilt)
    <repo>/q5/                 style-5 quiz package (registered inside nfmt.build)

Only the visual formats and the in-frame caption renderers are new code; loudness, mixing
and QA are the repo's own modules.
"""
import os
import shutil
from pathlib import Path

PKG = Path(__file__).resolve().parent          # <repo>/nfmt
REPO2 = PKG.parent                             # repo root (amp/, q5/, publish/ live here)
HS_REPO = REPO2                                # name the modules already import

W, H, FPS, SR = 1080, 1920, 30, 48000

# ---- where renders land: <repo>/out/nfmt unless HS_OUT says otherwise
OUT = Path(os.environ.get("HS_OUT") or (REPO2 / "out" / "nfmt"))
RUNS = Path(os.environ.get("HS_RUNS") or (REPO2 / "runs" / "nfmt"))
CACHE = Path(os.environ.get("HS_CACHE") or (REPO2 / "cache" / "nfmt"))

FONTS = PKG / "assets" / "fonts"


def ffmpeg():
    """ffmpeg binary: HS_FFMPEG, else $PATH, else the bare name (clear failure at first use)."""
    return os.environ.get("HS_FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"


# ---- fonts (bundled, OFL)
F_DISPLAY = str(FONTS / "ArchivoBlack-Regular.ttf")
F_HEAVY = str(FONTS / "Montserrat-Black.ttf")
F_BOLD = str(FONTS / "Montserrat-ExtraBold.ttf")
F_SB = str(FONTS / "Montserrat-SemiBold.ttf")
F_MED = str(FONTS / "Montserrat-SemiBold.ttf")
F_REG = str(FONTS / "Montserrat-Regular.ttf")
F_MONO = str(FONTS / "Montserrat-SemiBold.ttf")      # sheet tooling only
F_HAND = str(FONTS / "PatrickHand-Regular.ttf")
F_NOTE = str(FONTS / "Caveat-Variable.ttf")
F_MARKER = str(FONTS / "PermanentMarker-Regular.ttf")
F_CAP_DOODLE = str(FONTS / "Figtree-VF.ttf")
F_PILL = str(FONTS / "Poppins-ExtraBold.ttf")
F_LABEL = str(FONTS / "Poppins-Bold.ttf")

# ---- layout contract (1080x1920)
SAFE = {"top": 200, "bottom": 1632, "left": 60, "right": 940}   # bottom = 1920*0.85 -> 15% margin
CAP_BOTTOM = 1560        # caption block bottom edge
CAP_MAX_W = 860
CAP_SIZE = 92
CAP_MIN, CAP_MAX = 300, 1632

INK = (11, 14, 18)
WHITE = (245, 247, 250)
AMBER = (255, 176, 32)
RED = (255, 72, 60)
TEAL = (40, 214, 208)
SLATE = (150, 170, 190)
