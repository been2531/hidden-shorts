"""Defaults for overlays and QC. Values are fractions of frame W/H unless named _px/_s."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]

# Repo fonts first (the look must be identical on any box: the old absolute
# /usr/share + /home/box paths silently fell back to PIL's bitmap default on a
# machine without them), then the owner box's system fonts.
FONT_CANDIDATES = (
    (str(_REPO / "brand/fonts/GeistMono-Variable.ttf"), "Bold"),
    (str(_REPO / "brand/fonts/Montserrat-Variable.ttf"), "ExtraBold"),
    ("/usr/share/fonts/truetype/sand-box/google/Montserrat/Montserrat-VariableFont_wght.ttf", "ExtraBold"),
    ("/home/box/.fonts/Pretendard-ExtraBold.otf", None),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", None),
)


@dataclass
class OverlayConfig:
    font_px_at_1080: float = 76.0         # label text size at 1080 wide (measured cap height 54-64 px)
    title_px_at_1080: float = 78.0        # hook sentence size
    pad_x_em: float = 0.62                # PLATE_PAD (x) in font ems
    pad_y_em: float = 0.34                # PLATE_PAD (y)
    plate_rgba: tuple = (255, 255, 255, 214)   # translucent pill
    text_rgb: tuple = (20, 20, 22)
    accent_rgb: tuple = (255, 106, 19)
    dark_rgb: tuple = (22, 22, 26)
    shadow_steps: tuple = ((0.0, 0.004, 0.006, 0.22), (0.0, 0.011, 0.020, 0.14))  # (dx, dy, blur, alpha) x W
    leader_px_at_1080: tuple = (10.0, 6.5, 3.2)  # outer dark, mid white, accent core widths
    marker_px_at_1080: tuple = (13.0, 9.5, 6.0)
    max_width: float = 0.88               # width clamp (<= 0.88 W)
    side_margin: float = 0.05             # SAFE_MARGIN left/right
    top_margin: float = 0.04
    bottom_empty: float = 0.15            # bottom 15% kept empty
    fade_s: float = 0.18
    supersample: int = 3                  # subpixel: draw at 3x, downsample
    slots: tuple = (                      # plate centres (x, y) - tried in order of fit
        (0.50, 0.14), (0.28, 0.20), (0.72, 0.20), (0.50, 0.72), (0.28, 0.70), (0.72, 0.70),
        (0.22, 0.46), (0.78, 0.46), (0.50, 0.27),
    )
    font_candidates: tuple = FONT_CANDIDATES


@dataclass
class QCConfig:
    duration_s: tuple = (12.0, 18.0)
    size: tuple | None = None             # e.g. (1080, 1920) for final; None = any
    occupancy_fail: float = 0.40          # main part < 40% of W or H fails
    occupancy_hi_fail: float = 0.86      # above this the part cannot stay framed
    fill_band: tuple = (0.50, 0.80)
    bg_missing_max: float = 0.0           # empty / background-missing ratio
    bottom_px_max: float = 0.002        # product pixels allowed in the bottom 15% band (AA noise)
    offscreen_max: int = 0
    label_overlap_max: float = 0.0
    label_ink_overlap_max: float = 0.50   # plate may cover <= 35% of its area with drawing
    label_text_px: tuple = (54.0, 64.0)   # measured text height at 1080 W (phone instant-read floor)
    labels_per_screen: int = 1
    words_per_label: tuple = (1, 2)
    text_dwell_s: float = 1.2             # TEXT_DWELL minimum
    text_dwell_per_word_s: float = 0.35
    text_lock_px: float = 0.01            # TEXT_LOCK: plate may not move
    anchor_jump_frac: float = 0.06        # leader tip may not jump > 6% W in one frame
    plate_pad_em: tuple = (0.5, 0.25)     # PLATE_PAD minimum (x, y) in ems
    jolt_ratio: float = 4.0               # 1-frame snap: delta > ratio x local median
    jolt_floor: float = 2.5               # ... and > this mean abs diff (0-255)
    frozen_delta: float = 0.06            # below this a frame pair is "frozen"
    frozen_max_s: float = 2.0             # no fully static stretch >= 2 s
    lufs_target: float = -14.0
    lufs_tol: float = 1.0
    true_peak_max: float = -1.0
    loop_seam_max: float = 6.0            # first/last frame mean abs diff (0-255)
    extra: dict = field(default_factory=dict)
