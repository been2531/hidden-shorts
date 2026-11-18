"""The one photograph: a real finger-joint expansion joint on a bridge deck.

Source: Wikimedia Commons, "2018-10-22 (835) Bridge expansion joint at Donaubrücke in Krems
an der Donau, Austria.jpg" by GT1976, CC BY-SA 4.0 (see refs/ATTRIBUTION.md). The crop is the
toothed section, graded flat and neutral (no glow, no blur, no colour cast) so it reads as
photography, not as a render.
"""
import numpy as np
from PIL import Image

from . import page as P

# crop inside the 1920x1440 source, 1.714:1, with headroom for the 1.0-1.08 push-in
SRC_CROP = (480, 776, 1520, 1383)     # x0, y0, x1, y1 -> 1040 x 607


def _grade(im):
    a = np.asarray(im, np.float32)
    lum = (0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2])[:, :, None]
    a = lum + (a - lum) * 0.94                       # -6 % saturation
    a = (a - 128.0) * 1.055 + 128.0                  # gentle S-less contrast
    a[:, :, 2] += 2.0                                # a hair cooler, no cast
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")


class PhotoPanel:
    PW, PH = 960, 560

    def __init__(self, src, crop=SRC_CROP):
        im = Image.open(src).convert("RGB").crop(crop)
        self.src = _grade(im)
        self.w, self.h = self.src.size
        self.flat = self.frame(1.0)

    def frame(self, z=1.0, ax=0.5, ay=0.54):
        """Panel image at zoom z (1.0-1.08) around a normalised anchor."""
        z = P.clamp(z, 1.0, 1.12)
        w, h = self.w / z, self.h / z
        x0 = P.clamp(ax * self.w - w / 2, 0, self.w - w)
        y0 = P.clamp(ay * self.h - h / 2, 0, self.h - h)
        return self.src.crop((int(x0), int(y0), int(x0 + w), int(y0 + h))).resize((self.PW, self.PH),
                                                                                Image.LANCZOS)

    def map_pt(self, x, y, z, ax=0.5, ay=0.54):
        """Panel coordinate (0..960, 0..560) -> displayed coordinate at zoom z."""
        z = P.clamp(z, 1.0, 1.12)
        w, h = self.w / z, self.h / z
        x0 = P.clamp(ax * self.w - w / 2, 0, self.w - w)
        y0 = P.clamp(ay * self.h - h / 2, 0, self.h - h)
        cx = x0 * self.PW / self.w          # window origin in panel coordinates
        cy = y0 * self.PH / self.h
        return cx + (x - cx) * z, cy + (y - cy) * z, z
