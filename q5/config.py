"""Style 5 — NAME THAT INFRASTRUCTURE (Practical Engineering quiz family).

One real photograph, one 3-choice question, a 3-second countdown ring, an answer stamp and
two lines of principle. No presenter, no stock video, no glow: the page is a warm matte
sheet, the type is a crisp grotesque, and red is used once per beat.

Paths resolve from this file, so the package runs from a clean checkout:
    <repo>/q5/            this package            <repo>/nfmt/   shared snd + style QC
    <repo>/q5/refs/       the episode's photograph (+ ATTRIBUTION.md, CC BY-SA 4.0)
"""
from pathlib import Path

from nfmt import config

W, H, FPS, SR = config.W, config.H, config.FPS, config.SR

ROOT = Path(__file__).resolve().parent          # <repo>/q5
REPO = ROOT.parent                              # <repo>
HS_REPO = REPO
NFMT = REPO / "nfmt"
DOWN = REPO / "out" / "nfmt"

# ---- fonts (bundled with nfmt/assets/fonts)
F_XB = config.F_BOLD
F_B = config.F_BOLD
F_SB = config.F_SB
F_M = config.F_MED
F_R = config.F_REG

# ---- palette (4 colours: page, ink, red, white)
PAGE = (242, 239, 232)
INK = (20, 24, 28)
INK2 = (108, 104, 97)
RED = (196, 48, 36)
WHITE = (255, 255, 255)

# ---- grid (1080 x 1920, margins 60, captions bottom at 1560 = 18.75 % up)
M = 60
RIGHT = W - M
KICK_BASE = 222
RULE_Y = 248

Q_SIZE = 82
Q_X = M
Q_BASE1 = 344
Q_LEAD = 96

PX, PY, PW, PH = M, 500, 960, 560     # photo panel (1.714:1)

ROW_Y0 = 1180                          # option rows
ROW_H = 64
ROW_GAP = 72
ROW_X1 = RIGHT

BAR_Y0, BAR_H = 1180, 66               # answer bar

L1_BASE = 1314
L2_BASE = 1372
EX_SIZE = 30

CAP_BOTTOM = 1560
CAP_SIZE = 88
CAP_MAX_W = 860

OUT_MP4 = DOWN / "hs_style5_quiz.mp4"
OUT_SHEET = DOWN / "hs_style5_quiz_sheet.png"
PHOTO = str(ROOT / "refs" / "p00.jpg")
