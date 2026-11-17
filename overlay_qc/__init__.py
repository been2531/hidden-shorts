"""overlay_qc - channel-agnostic 2D overlay, audio bed and auto-QC (modules 3 + 4).

No Hidden Systems assumptions: inputs are frame size, label tracks (text +
lifetime + per-frame anchor + boxes to avoid), SFX events and plain RGB
frames. gymform.3d or any other short-form pipeline can import it as is.

  overlay_qc.labels   lifetime-locked label slots, pill plates, 3-layer leaders
  overlay_qc.audio    procedural mechanical SFX + drone bed, loudness to -14 LUFS
  overlay_qc.compose  composite overlays on rendered frames, encode with audio
  overlay_qc.qc       gates that block render/upload (returns why strings)
"""
from .config import OverlayConfig, QCConfig  # noqa: F401
