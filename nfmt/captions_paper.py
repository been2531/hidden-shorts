"""Word-synced captions for the paper look: dark ink on the page, no glass panel.

Same 1-3 word chunking contract as the rest of the pipeline (`amp.captions.chunk`), but the
words are set in a marker handwriting face, each word tilted a degree, and the active word
is the only red on the page. A thin paper-coloured halo keeps the type off the grid lines
without putting a box behind it.
"""
import sys

from PIL import Image, ImageDraw

from . import handtype as HT
from .ink_line import bite as _bite
from .config import HS_REPO

sys.path.insert(0, str(HS_REPO))
from amp.captions import DANGLING_ENDS, chunk as amp_chunk  # noqa: E402

SIZE = 80
MAX_W = 840
BOTTOM = 1530
TOP_MIN = 1180
HALO = 0


class PaperCaptions:
    def __init__(self, words, total, size=SIZE, bottom=BOTTOM, max_w=MAX_W,
                 ink=(28, 34, 46), hi=(176, 58, 46), paper=(243, 237, 224)):
        self.words = [dict(w) for w in words]
        self.total = total
        self.size, self.bottom, self.max_w = size, bottom, max_w
        self.ink, self.hi, self.paper = ink, hi, paper
        f = HT.font(HT.F_CAP, size)
        fits = lambda txt: f.getlength(txt) <= max_w
        self.chunks = self._balance(amp_chunk(self.words, max_words=3, max_chars=18, fits=fits), fits)
        self._sprites = {}
        self._measure()

    # ------------------------------------------------------------------ chunking
    @staticmethod
    def _balance(chunks, fits):
        txt = lambda c: " ".join(w["w"].upper() for w in c)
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

    def _measure(self):
        widest = 0.0
        for ch in self.chunks:
            txt = " ".join(w["w"].upper() for w in ch)
            widest = max(widest, HT.font(HT.F_CAP, self.size).getlength(txt))
        self.widest = widest
        self.top = self.bottom - int(self.size * 0.92) - HALO
        self.safe = {"ok": self.top >= TOP_MIN and self.bottom <= 1632 and widest <= self.max_w,
                     "min_y": int(self.top), "max_y": int(self.bottom), "widest_px": int(widest),
                     "bottom_margin_px": 1920 - int(self.bottom),
                     "bottom_margin_pct": round((1920 - int(self.bottom)) / 19.2, 1)}

    def report(self):
        return {"events": len(self.chunks), "chunks": len(self.chunks), "overflow": [],
                "words": len(self.words), "script_words": len(self.words), "safe_zone": self.safe}

    # ------------------------------------------------------------------ lookup
    def active(self, t):
        for w in self.words:
            if w["s"] - 0.02 <= t <= w["e"] + 0.02:
                return w
        return None

    def chunk_at(self, t):
        for i, ch in enumerate(self.chunks):
            a = ch[0]["s"]
            b = self.chunks[i + 1][0]["s"] if i + 1 < len(self.chunks) else self.total + 9
            if a - 0.02 <= t < b:
                return i, ch
        return None, None

    # ------------------------------------------------------------------ sprites
    def _sprite(self, word, color, scale, seed):
        key = (word.upper(), color, round(scale, 2))
        if key in self._sprites:
            return self._sprites[key]
        size = self.size * scale
        f = HT.font(HT.F_CAP, size)
        txt = word.upper()
        adv = f.getlength(txt)
        pad = HALO + 6
        w = int(adv + 2 * pad)
        h = int(size * 1.95)
        base = int(size * 1.38)
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((pad, base), txt, font=f, fill=color + (255,), anchor="ls",
                                stroke_width=HALO, stroke_fill=self.paper + (255,))
        ang = float((seed % 21 - 10) / 10.0) * 0.9      # -0.9 .. +0.9 degrees
        im = im.rotate(ang, resample=Image.BICUBIC, center=(w / 2, base))
        im.putalpha(_bite(im.getchannel("A")))
        self._sprites[key] = (im, pad, adv, base)
        return self._sprites[key]

    # ------------------------------------------------------------------ draw
    def draw(self, im, t, bottom=None, alpha=1.0):
        i, ch = self.chunk_at(t)
        if not ch:
            return
        act = self.active(t)
        base_y = (bottom if bottom is not None else self.bottom)
        space = HT.font(HT.F_CAP, self.size).getlength(" ")
        parts = []
        for w in ch:
            on = act is not None and w is act
            parts.append(self._sprite(w["w"], self.hi if on else self.ink,
                                     1.05 if on else 1.0, seed=abs(hash(w["w"].upper())) % 997))
        total_w = sum(p[2] for p in parts) + space * (len(parts) - 1)
        x = 540 - total_w / 2
        rise = (1 - min(1.0, max(0.0, (t - ch[0]["s"]) / 0.12))) * 14
        a = 255 * min(1.0, max(0.0, (t - ch[0]["s"]) / 0.10)) * alpha
        for sp, pad, adv, base in parts:
            out = sp
            if a < 254:
                out = sp.copy()
                out.putalpha(sp.getchannel("A").point(lambda v: int(v * a / 255)))
            im.paste(out, (int(round(x - pad)), int(round(base_y + rise - base))), out)
            x += adv + space
