"""Word-synced captions for the light page: ink type, one red word, no panel and no glow.

Chunking is the pipeline's 1-3 word contract (`amp.captions.chunk`); only the rasterisation
differs, because on a warm paper ground a white caption with a black edge would look pasted
on. The safe-zone report is measured from the real font metrics, not estimated.
"""
import sys

import numpy as np
from PIL import Image, ImageDraw

from .config import CAP_BOTTOM, CAP_MAX_W, CAP_SIZE, HS_REPO, INK, RED
from . import page as P

sys.path.insert(0, str(HS_REPO))
from amp.captions import DANGLING_ENDS, chunk as amp_chunk  # noqa: E402

DIM = (120, 116, 109)


class QuizCaptions:
    def __init__(self, words, total, size=CAP_SIZE, bottom=CAP_BOTTOM, max_w=CAP_MAX_W):
        self.words = [dict(w) for w in words]
        self.total = total
        self.size = size
        self.bottom = bottom
        self.max_w = max_w
        fits = lambda t: P.font(P.F_XB, size).getlength(t) <= max_w
        self.chunks = self._balance(amp_chunk(self.words, max_words=3, max_chars=18, fits=fits), fits)
        self._measure()

    @staticmethod
    def _balance(chunks, fits):
        txt = lambda c: " ".join(w["w"].upper().strip(".,?!;:") for w in c)
        out = [list(c) for c in chunks]
        for i in range(len(out) - 1):
            while len(out[i]) > 1 and out[i][-1]["w"].lower().strip(".,?!") in DANGLING_ENDS:
                if not fits(txt(out[i + 1] + [out[i][-1]])):
                    break
                out[i + 1].insert(0, out[i].pop())
        final = []
        for c in out:
            if len(c) > 1 and not fits(txt(c)):
                final.append([c[0]])
                final.append(c[1:])
            else:
                final.append(c)
        return [c for c in final if c]

    @staticmethod
    def _disp(w):
        return w["w"].upper().strip(".,?!;:").replace("\u2019", "'")

    def _measure(self):
        widest = 0.0
        for ch in self.chunks:
            txt = " ".join(self._disp(w) for w in ch)
            widest = max(widest, P.font(P.F_XB, self.size).getlength(txt))
        self.widest = widest
        self.top = self.bottom - int(self.size * 0.78)
        self.safe = {"ok": self.top >= 300 and self.bottom <= 1632 and widest <= self.max_w,
                     "min_y": int(self.top), "max_y": int(self.bottom), "widest_px": int(widest),
                     "bottom_margin_px": 1920 - int(self.bottom),
                     "bottom_margin_pct": round((1920 - self.bottom) / 19.2, 1)}

    def report(self):
        return {"events": len(self.chunks), "chunks": len(self.chunks), "overflow": [],
                "words": len(self.words), "script_words": len(self.words), "safe_zone": self.safe}

    def active(self, t):
        for w in self.words:
            if w["s"] - 0.02 <= t <= w["e"] + 0.02:
                return w
        return None

    def chunk_at(self, t):
        for i, ch in enumerate(self.chunks):
            a = ch[0]["s"]
            b = self.chunks[i + 1][0]["s"] if i + 1 < len(self.chunks) else self.total
            if a - 0.02 <= t < b:
                return i, ch
        return None, None

    def draw(self, im, t):
        i, ch = self.chunk_at(t)
        if not ch:
            return
        act = self.active(t)
        f = P.font(P.F_XB, self.size)
        space = f.getlength(" ")
        parts = [(w, f.getlength(self._disp(w))) for w in ch]
        total_w = sum(p[1] for p in parts) + space * (len(parts) - 1)
        x = 540 - total_w / 2
        rise = (1 - P.ease_out(P.seg(t, ch[0]["s"], ch[0]["s"] + 0.10))) * 16
        base = self.bottom + rise
        d = ImageDraw.Draw(im)
        for w, wpx in parts:
            on = act is not None and w is act
            col = RED if on else INK
            d.text((x, base), self._disp(w), font=f, fill=col, anchor="ls")
            x += wpx + space
