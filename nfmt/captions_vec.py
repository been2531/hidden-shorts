"""Style-6 captions: 1-3 words, Montserrat ExtraBold white with a deep-indigo casing, the
active word in coral. Drawn into the frame (no libass) so the safe-zone report is measured.
"""
import sys

from PIL import ImageDraw

from . import draw as D
from .config import HS_REPO
from . import config

sys.path.insert(0, str(HS_REPO))
from amp.captions import DANGLING_ENDS, chunk as amp_chunk  # noqa: E402

F_CAP = config.F_BOLD
INK = (26, 14, 72)
HI = (255, 108, 92)
WHITE = (255, 255, 255)
CAP_BOTTOM = 1556


class VecCaptions:
    SIZE = 72
    STROKE = 9

    def __init__(self, words, total, size=None, bottom=CAP_BOTTOM, max_w=900, cuts=None):
        self.words = [dict(w) for w in words]
        self.total = total
        self.size = size or self.SIZE
        self.bottom = bottom
        self.max_w = max_w
        fits = lambda txt: D.font(F_CAP, self.size).getlength(txt) <= max_w
        self.chunks = self._balance(amp_chunk(self.words, max_words=3, max_chars=14, fits=fits), fits)
        if cuts:
            self.chunks = self._split_at(self.chunks, cuts)
        widest = max((self._w(c) for c in self.chunks), default=0.0)
        self.top = self.bottom - int(self.size * 0.76) - self.STROKE
        self.safe = {"ok": self.top >= 300 and self.bottom <= 1632 and widest <= max_w,
                     "min_y": int(self.top), "max_y": int(self.bottom), "widest_px": int(widest),
                     "bottom_margin_px": 1920 - int(self.bottom),
                     "bottom_margin_pct": round((1920 - int(self.bottom)) / 19.2, 1)}

    def _split_at(self, chunks, cuts):
        """A caption never straddles a narration line: a chunk that would start before a scene
        boundary and end after it is broken at the first word of the new scene."""
        out = []
        for ch in chunks:
            piece = []
            for w in ch:
                if piece and any(abs(w["s"] - c) < 0.14 for c in cuts):
                    out.append(piece)
                    piece = []
                piece.append(w)
            if piece:
                out.append(piece)
        return out

    @staticmethod
    def _txt(ch):
        return " ".join(w["w"].upper() for w in ch)

    def _w(self, ch):
        return D.font(F_CAP, self.size).getlength(self._txt(ch))

    def _balance(self, chunks, fits):
        out = [list(c) for c in chunks]
        for i in range(len(out) - 1):
            while len(out[i]) > 1 and out[i][-1]["w"].lower().strip(".,?!") in DANGLING_ENDS:
                if not fits(self._txt(out[i + 1] + [out[i][-1]])):
                    break
                out[i + 1].insert(0, out[i].pop())
        final = []
        for c in out:
            if len(c) > 1 and not fits(self._txt(c)):
                final.append([c[0]])
                final.append(c[1:])
            else:
                final.append(c)
        return [c for c in final if c]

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
        d = ImageDraw.Draw(im)
        f = D.font(F_CAP, self.size)
        space = f.getlength(" ")
        parts = []
        for w in ch:
            on = act is not None and w is act
            fw = D.font(F_CAP, int(self.size * 1.04)) if on else f
            parts.append((w, fw.getlength(w["w"].upper()), fw, on))
        tw = sum(p[1] for p in parts) + space * (len(parts) - 1)
        x = 540 - tw / 2
        rise = (1 - D.ease_out(D.seg(t, ch[0]["s"], ch[0]["s"] + 0.12))) * 26
        base = self.bottom + rise
        for w, wpx, fw, on in parts:
            col = HI if on else WHITE
            d.text((x, base), w["w"].upper(), font=fw, fill=col, anchor="ls",
                   stroke_width=self.STROKE, stroke_fill=INK)
            x += wpx + space
