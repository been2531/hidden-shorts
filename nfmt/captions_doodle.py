"""Word-synced captions for the doodle look.

Bold rounded grotesque, ink on the white page, each word tilted a degree and popped in on
its chunk — the convention every doodle channel uses (Domics, Ice Cream Sandwich): the type
is friendly, not editorial. A white halo does the work a caption box would do, so the words
can sit over a drawing without a panel behind them.
"""
import sys

from PIL import Image, ImageDraw

from .config import HS_REPO
from .draw import font
from .ink_line import bite as _bite
from . import config

sys.path.insert(0, str(HS_REPO))
from amp.captions import DANGLING_ENDS, chunk as amp_chunk  # noqa: E402

F_CAP = config.F_CAP_DOODLE
WGHT = 820
SIZE = 82
MAX_W = 900
BOTTOM = 1556
HALO = 9
INK = (20, 20, 20)
ACCENT = (226, 82, 60)


class DoodleCaptions:
    def __init__(self, words, total, size=SIZE, bottom=BOTTOM, max_w=MAX_W):
        self.words = [dict(w) for w in words]
        self.total = total
        self.size, self.bottom, self.max_w = size, bottom, max_w
        f = font(F_CAP, size, WGHT)
        fits = lambda txt: f.getlength(txt) <= max_w
        self.chunks = self._balance(amp_chunk(self.words, max_words=3, max_chars=18, fits=fits), fits)
        self._sprites = {}
        self._measure()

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
            widest = max(widest, font(F_CAP, self.size, WGHT).getlength(txt))
        self.widest = widest
        self.top = self.bottom - int(self.size * 0.78)
        self.safe = {"ok": self.top >= 1150 and self.bottom <= 1632 and widest <= self.max_w,
                     "min_y": int(self.top), "max_y": int(self.bottom), "widest_px": int(widest),
                     "bottom_margin_px": 1920 - int(self.bottom),
                     "bottom_margin_pct": round((1920 - int(self.bottom)) / 19.2, 1)}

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
            b = self.chunks[i + 1][0]["s"] if i + 1 < len(self.chunks) else self.total + 9
            if a - 0.02 <= t < b:
                return i, ch
        return None, None

    def _sprite(self, word, color, seed):
        key = (word, color)
        if key in self._sprites:
            return self._sprites[key]
        f = font(F_CAP, self.size, WGHT)
        txt = word.upper()
        adv = f.getlength(txt)
        pad = HALO + 8
        w = int(adv + 2 * pad)
        h = int(self.size * 1.9)
        base = int(self.size * 1.30)
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((pad, base), txt, font=f, fill=color + (255,), anchor="ls",
                                stroke_width=HALO, stroke_fill=(255, 255, 255, 255))
        ang = float((seed % 21 - 10) / 10.0) * 1.1
        im = im.rotate(ang, resample=Image.BICUBIC, center=(w / 2, base))
        im.putalpha(_bite(im.getchannel("A")))
        self._sprites[key] = (im, pad, adv, base)
        return self._sprites[key]

    def draw(self, im, t, bottom=None):
        i, ch = self.chunk_at(t)
        if not ch:
            return
        act = self.active(t)
        base_y = bottom if bottom is not None else self.bottom
        space = font(F_CAP, self.size, WGHT).getlength(" ")
        parts = []
        for w in ch:
            on = act is not None and w is act
            parts.append(self._sprite(w["w"], ACCENT if on else INK,
                                      seed=abs(hash(w["w"].upper())) % 997))
        total_w = sum(p[2] for p in parts) + space * (len(parts) - 1)
        x = 540 - total_w / 2
        u = min(1.0, max(0.0, (t - ch[0]["s"]) / 0.11))
        rise = (1 - u) * 16
        for sp, pad, adv, base in parts:
            out = sp
            if u < 0.99:
                out = sp.copy()
                out.putalpha(sp.getchannel("A").point(lambda v: int(v * (0.35 + 0.65 * u))))
            im.paste(out, (int(round(x - pad)), int(round(base_y + rise - base))), out)
            x += adv + space
