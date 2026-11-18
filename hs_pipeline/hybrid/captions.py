"""Narration captions for hybrid episodes: one chunk per card, word highlight.

Geometry contract (defaults, 1080x1920):
  band      y 0.665 .. 0.820 H   -- the text block never leaves this band,
                                   so the bottom 15 % (Shorts UI) stays clear
  width     <= 0.86 W            -- no side clipping under any crop/safe area
  font      Montserrat ExtraBold 72 px @1080 (house font, same family as the
            label plates), ivory #EDE6D3, the spoken word in signal cyan
  scrim     a soft vertical gradient behind the band only (photo-friendly);
            on the dark 2D cutaway it reads as a vignette, not a plate

Every card is laid out ONCE (stable word positions while the highlight moves),
and the layout is returned as records so the QC gate measures the same boxes
the renderer draws.
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from overlay_qc.config import OverlayConfig
from overlay_qc.labels import font, text_size

IVORY = (237, 230, 211)
CYAN = (67, 232, 255)

DEFAULT_BAND = (0.665, 0.820)
DEFAULT_FONT_PX = 84.0


class Captions:
    def __init__(self, W: int, H: int, style: dict | None = None, band=None, font_px: float | None = None,
                 max_width: float = 0.86, uppercase: bool = False, line_gap: float = 0.30,
                 max_lines: int = 3):
        self.W, self.H = W, H
        cp = (style or {}).get("captions") or {}
        self.band = tuple(band or cp.get("band") or DEFAULT_BAND)
        self.px = float(font_px or cp.get("font_px_at_1080", DEFAULT_FONT_PX)) * W / 1080.0
        self.max_w = max_width * W
        self.up = uppercase
        self.line_gap = line_gap
        self.max_lines = int(cp.get("max_lines", max_lines))
        self.cfg = OverlayConfig()
        self.f = font(int(round(self.px)), self.cfg.font_candidates)
        self.f_accent = self.f
        self._cache = {}

    # ------------------------------------------------------------------ layout
    def _wrap(self, words, f, max_w):
        space = text_size(" ", f)[0]
        lines, cur = [], []
        for w in words:
            trial = " ".join(cur + [w])
            if cur and text_size(trial, f)[0] > max_w:
                lines.append(cur)
                cur = [w]
            else:
                cur.append(w)
        if cur:
            lines.append(cur)
        return lines, space

    def layout(self, text: str) -> dict:
        """One card: <= 2 lines inside the band. The font shrinks (per card) until
        the words fit instead of splitting a card into a third line."""
        txt = text.upper() if self.up else text
        if txt in self._cache:
            return self._cache[txt]
        words = txt.split()
        px = self.px
        f = self.f
        lines, space = self._wrap(words, f, self.max_w)
        guard = 0
        while len(lines) > self.max_lines and guard < 14:
            px = max(self.px * 0.80, px * 0.94)
            f = font(int(round(px)), self.cfg.font_candidates)
            lines, space = self._wrap(words, f, self.max_w)
            guard += 1
        while len(lines) > self.max_lines and guard < 30:   # one huge token: shrink further
            guard += 1
            px = max(10.0, px * 0.9)
            f = font(int(round(px)), self.cfg.font_candidates)
            lines, space = self._wrap(words, f, self.max_w)
        heights = [text_size(" ".join(l), f)[1] for l in lines]
        line_h = max(heights) if heights else int(px)
        gap = int(px * self.line_gap)
        block_h = len(lines) * line_h + (len(lines) - 1) * gap
        y0 = self.band[0] * self.H + ((self.band[1] - self.band[0]) * self.H - block_h) / 2
        out_lines, widest = [], 0
        for li, row in enumerate(lines):
            widths = [text_size(w, f)[0] for w in row]
            total = sum(widths) + space * (len(row) - 1)
            widest = max(widest, total)
            x = (self.W - total) / 2
            y = y0 + li * (line_h + gap)
            placed = []
            for w, wd in zip(row, widths):
                placed.append({"w": w, "x": round(x, 2), "y": round(y, 2), "wpx": wd})
                x += wd + space
            out_lines.append(placed)
        lay = {"text": txt, "lines": out_lines, "block_h": block_h, "font": f, "font_px": round(px, 1),
               "box": [round((self.W - widest) / 2, 2), round(y0, 2), round((self.W + widest) / 2, 2),
                       round(y0 + block_h, 2)]}
        self._cache[txt] = lay
        return lay

    # ------------------------------------------------------------------ drawing
    def _scrim(self) -> Image.Image:
        if getattr(self, "_scrim_img", None) is not None:
            return self._scrim_img
        W, H = self.W, self.H
        # raised-cosine gradient: no visible edge on a bright photo, still ~150
        # alpha behind the glyphs (the caption reads over white or navy)
        top, bot = self.band[0] - 0.17, self.band[1] + 0.10
        ys = np.arange(H) / H
        u = np.clip((ys - top) / max(1e-6, (bot - top)), 0, 1)
        a = np.sin(np.pi * u) ** 1.15 * 152
        a[(ys < top) | (ys > bot)] = 0
        rgba = np.zeros((H, W, 4), np.uint8)
        rgba[..., 0], rgba[..., 1], rgba[..., 2] = 3, 6, 14
        rgba[..., 3] = a[:, None].astype(np.uint8)
        self._scrim_img = Image.fromarray(rgba, "RGBA")
        return self._scrim_img

    def _card(self, text: str) -> dict:
        """Static per-card layers, cropped to the block (a full-frame RGBA per
        card per word would be >300 MB of layers and OOM the box)."""
        lay = self.layout(text)
        if lay.get("_block") is not None:
            return lay
        x0, y0, x1, y1 = lay["box"]
        pad = int(self.px * 0.35)
        bx0, by0 = max(0, int(x0) - pad), max(0, int(y0) - pad)
        bx1, by1 = min(self.W, int(x1) + pad), min(self.H, int(y1) + pad)
        bbox = (bx0, by0, bx1, by1)
        size = (bx1 - bx0, by1 - by0)

        def _draw(fill, blur_first=False):
            im = Image.new("RGBA", size, (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            sw = max(2, int(self.px * 0.042))
            for line in lay["lines"]:
                for w in line:
                    d.text((w["x"] - bx0, w["y"] - by0), w["w"], font=lay["font"], fill=fill,
                           stroke_width=sw, stroke_fill=(4, 8, 16, 235))
            return im

        sh = Image.new("RGBA", size, (0, 0, 0, 0))
        ds = ImageDraw.Draw(sh)
        off = max(1, int(self.px * 0.045))
        for line in lay["lines"]:
            for w in line:
                ds.text((w["x"] - bx0 + off, w["y"] - by0 + off), w["w"], font=lay["font"], fill=(0, 0, 0, 200))
        block = Image.new("RGBA", size, (0, 0, 0, 0))
        block.alpha_composite(sh.filter(ImageFilter.GaussianBlur(radius=max(1, int(self.px * 0.07)))))
        block.alpha_composite(_draw(IVORY + (255,)))
        words = {}
        for li, line in enumerate(lay["lines"]):
            for w in line:
                ww = int(w["wpx"]) + 2 * int(self.px * 0.10) + 2
                wh = int(self.px * 1.1)
                wx, wy = int(w["x"]) - int(self.px * 0.10), int(w["y"]) - int(self.px * 0.05)
                size2 = (max(2, ww), max(2, wh))
                wl = Image.new("RGBA", size2, (0, 0, 0, 0))
                ImageDraw.Draw(wl).text((w["x"] - wx, w["y"] - wy), w["w"], font=lay["font"],
                                        fill=CYAN + (255,), stroke_width=max(2, int(self.px * 0.042)),
                                        stroke_fill=(4, 8, 16, 235))
                words[(li, w["w"])] = (wl, (wx, wy))
        lay["_block"], lay["_bbox"], lay["_words"] = block, bbox, words
        return lay

    def draw(self, img: Image.Image, chunk: dict, t: float) -> Image.Image:
        lay = self._card(chunk["text"])
        base = img.convert("RGBA")
        base.alpha_composite(self._scrim())
        base.alpha_composite(lay["_block"], lay["_bbox"][:2])
        active = None
        for w in chunk.get("words") or []:
            if w["t0"] <= t < w["t1"]:
                active = w["w"].upper() if self.up else w["w"]
                break
        if active is not None:
            for li, line in enumerate(lay["lines"]):
                for w in line:
                    if w["w"] == active:
                        im, pos = lay["_words"][(li, w["w"])]
                        base.alpha_composite(im, pos)
                        break
        return base.convert("RGB")

    # ------------------------------------------------------------------ records
    def records(self, timeline: dict) -> list[dict]:
        out = []
        for c in timeline["chunks"]:
            lay = self.layout(c["text"])
            out.append({"id": c["id"], "t0": c["t0"], "t1": c["t1"], "text": lay["text"],
                        "box": lay["box"], "n_lines": len(lay["lines"]), "lines": lay["lines"],
                        "words": [p["w"] for l in lay["lines"] for p in l],
                        "font_px": lay["font_px"]})
        return out
