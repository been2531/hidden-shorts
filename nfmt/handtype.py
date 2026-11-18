"""Hand-written type: real handwriting faces, placed glyph by glyph with a small
rotation / baseline wobble, revealed the way a hand writes (left to right).

Why per glyph: a handwriting font set in one run still reads as a font — the spacing is
perfect and the baseline is dead level. Rotating each glyph a degree or two about its own
pen point, nudging the baseline, and letting the letters arrive one after another is what
turns it into a note on a page.
"""
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .ink_line import bite as _bite
from . import config

FONTS = config.FONTS
F_NOTE = str(FONTS / "Caveat-var.ttf")                    # quick pen note (numbers, asides)
F_LABEL = str(FONTS / "ArchitectsDaughter-Regular.ttf")   # diagram labels (technical hand)
F_CAP = str(FONTS / "Kalam-Bold.ttf")                     # captions (marker, legible at speed)
F_CAP_ALT = str(FONTS / "Kalam-Regular.ttf")

NOTE_W = 700     # Caveat variable weight


@lru_cache(maxsize=256)
def font(path, size, wght=None):
    f = ImageFont.truetype(path, int(round(size)))
    if wght is not None:
        try:
            f.set_variation_by_axes([wght])
        except Exception:
            pass
    return f


class Label:
    """A hand-written string: pre-rendered glyph sprites, per-glyph jitter, u reveal."""

    def __init__(self, text, path=F_LABEL, size=40, color=(30, 38, 52), seed=0, rot=1.8,
                 drop=1.5, tracking=0.0, wght=None, upper=False):
        self.text = text.upper() if upper else text
        self.path, self.size, self.color, self.wght = path, size, color, wght
        self.rot, self.drop, self.tracking = rot, drop, tracking
        f = font(path, size, wght)
        self.f = f
        rng = np.random.default_rng(1000 + seed)
        pad = int(size * 0.75) + 16
        self.base = pad + size * 1.45          # baseline measured from the sprite top
        h = int(self.base + size * 0.85)
        self.glyphs = []
        x = 0.0
        for ch in self.text:
            adv = f.getlength(ch)
            if ch != " ":
                w = max(4, int(math.ceil(adv)) + 2)
                sp = Image.new("RGBA", (w + pad * 2, h), (0, 0, 0, 0))
                ImageDraw.Draw(sp).text((pad, self.base), ch, font=f, fill=color + (255,),
                                        anchor="ls")
                sp.putalpha(_bite(sp.getchannel("A")))
                ang = float(rng.uniform(-self.rot, self.rot))
                if abs(ang) > 0.05:
                    sp = sp.rotate(ang, resample=Image.BICUBIC, center=(pad, self.base))
                self.glyphs.append((sp, x - pad, float(rng.uniform(-drop, drop))))
            x += adv + tracking
        self.width = float(x) - (tracking if self.text else 0.0)

    def draw(self, im, xy, u=1.0, anchor="ls", alpha=255):
        """xy is the pen position (left/baseline by default). u reveals characters."""
        if u <= 0:
            return
        n = max(1, len(self.glyphs))
        x, y = xy
        if anchor[0] == "m":
            x -= self.width / 2
        elif anchor[0] == "r":
            x -= self.width
        if anchor[1] == "m":
            y += self.size * 0.34
        elif anchor[1] == "t":
            y += self.size * 0.74
        k = u * n
        for i, (sp, gx, gy) in enumerate(self.glyphs):
            a = min(1.0, max(0.0, (k - i) * 2.6))
            if a <= 0:
                continue
            aa = int(255 * a) * alpha // 255
            rise = (1 - a) * 4.0
            pos = (int(round(x + gx)), int(round(y + gy - self.base - rise)))
            if aa >= 255:
                im.paste(sp, pos, sp)
            else:
                s2 = sp.copy()
                s2.putalpha(sp.getchannel("A").point(lambda v: v * aa // 255))
                im.paste(s2, pos, s2)


class Note(Label):
    """Handwritten asides/numbers in the pen hand (Caveat), looser than the labels."""

    def __init__(self, text, size=76, color=(30, 38, 52), seed=0, rot=2.4, drop=2.2,
                 tracking=0.0, wght=NOTE_W):
        super().__init__(text, F_NOTE, size, color, seed, rot, drop, tracking, wght)


class Tracked:
    """Small letter-spaced label (figure tags). No per-glyph jitter: these read as a
    pencil-block label, and jitter at this size only muddies them."""

    def __init__(self, text, path=F_LABEL, size=30, color=(60, 70, 86), tracking=6.0):
        self.text, self.path, self.size, self.color, self.tr = text, path, size, color, tracking
        self.f = font(path, size)
        self.width = sum(self.f.getlength(c) for c in text) + tracking * max(0, len(text) - 1)

    def draw(self, im, xy, u=1.0, anchor="ls", alpha=255):
        d = ImageDraw.Draw(im, "RGBA") if alpha < 255 else ImageDraw.Draw(im)
        x, y = xy
        if anchor[0] == "m":
            x -= self.width / 2
        elif anchor[0] == "r":
            x -= self.width
        n = len(self.text)
        for i, ch in enumerate(self.text):
            a = min(1.0, max(0.0, (u * n - i) * 2.4))
            if a <= 0:
                continue
            col = self.color if alpha >= 255 else self.color + (int(alpha * a),)
            d.text((x, y), ch, font=self.f, fill=col, anchor="ls")
            x += self.f.getlength(ch) + self.tr
