"""SPEED RACE — @HiddenSystemsX 9:16 speed-comparison format.

Everything resolves from this file, so a clean checkout runs anywhere:

    <repo>/shortform_speed/config.py  -> PKG
    <repo>/shortform_speed/assets/fonts/  Anton / Inter / JetBrains Mono  (OFL)
    <repo>/amp/                       audio chain + loudness measurement (reused, not rebuilt)
    <repo>/nfmt/config.py             W/H/FPS/SR and the ffmpeg resolver (reused)

Only the race stage, its silhouettes and the voice clock are new code.
"""
import os
import shutil
from pathlib import Path

PKG = Path(__file__).resolve().parent
REPO = PKG.parent

W, H, FPS, SR = 1080, 1920, 30, 48000

OUT = Path(os.environ.get("HS_OUT") or (REPO / "out" / "shortform_speed"))
RUNS = Path(os.environ.get("HS_RUNS") or (REPO / "runs" / "shortform_speed"))
CACHE = Path(os.environ.get("HS_CACHE") or (REPO / "cache" / "shortform_speed"))

FONTS = PKG / "assets" / "fonts"
F_HERO = str(FONTS / "Anton.ttf")            # display numerals, headlines
F_BODY = str(FONTS / "Inter.ttf")            # sentences that must read as writing
F_MONO = str(FONTS / "JetBrainsMono.ttf")    # labels, units, readouts

SUPERTONIC_PY = os.environ.get("HS_SUPERTONIC_PY", "/workspace/venv-supertonic/bin/python")
NICE = ["nice", "-n", "19"]


def ffmpeg():
    """HS_FFMPEG, else $PATH, else the workspace's bundled static build."""
    return (os.environ.get("HS_FFMPEG") or shutil.which("ffmpeg")
            or ("/workspace/bin/ffmpeg" if Path("/workspace/bin/ffmpeg").exists() else "ffmpeg"))


def ffprobe():
    return (os.environ.get("HS_FFPROBE") or shutil.which("ffprobe")
            or ("/workspace/bin/ffprobe" if Path("/workspace/bin/ffprobe").exists() else "ffprobe"))


# ---- palette: one ink, one paper, two heats. Nothing else is allowed to carry meaning.
INK = (5, 7, 10)
INK2 = (11, 16, 22)
GRID = (60, 84, 104)
WHITE = (243, 249, 253)
DIM = (150, 176, 192)
ICE = (108, 226, 255)
HEAT = (255, 118, 34)
HEAT2 = (255, 186, 90)
CREAM = (250, 236, 220)

# ---- layout contract (1080x1920)
SAFE = {"top": 110, "bottom": 1856, "left": 60, "right": 1020}
HERO_Y = 250          # first baseline band of the headline block
STAGE_TOP = 700
STAGE_BOT = 1640
RAIL_Y = 120
FOOT_Y = 1846
