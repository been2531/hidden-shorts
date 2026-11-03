"""Procedural scene renderer (Pillow). Scene types:
  title - kicker + big title, scale-in, growing accent bar, drifting blueprint grid
  flow  - vertical system diagram; each node revealed on its narration cue word,
          edges draw in, a 'packet' travels the path, slow camera push-in
Transitions: short crossfade between scenes. Output: iterator of RGB bytes (W*H*3)."""
import math, re
from PIL import Image, ImageDraw, ImageFont
from .config import W, H, FPS, FONT_TITLE, FONT_BODY

BRAND = {"hidden_systems": {"bg": (9, 16, 30), "grid": (22, 38, 62), "accent": (56, 189, 248), "kicker": "HIDDEN SYSTEMS"},
         "failure_autopsy": {"bg": (18, 10, 10), "grid": (48, 26, 24), "accent": (249, 115, 22), "kicker": "FAILURE AUTOPSY"}}
XF = 0.25  # crossfade seconds
# Layout zones (px). Captions occupy ~1250-1360 (see captions.MARGIN_V); diagram must end above.
DIAGRAM_TOP, DIAGRAM_BOTTOM = 470, 1130  # node centres; with 5% push-in + half box the max y stays < 1230

def ease(x): x = min(1, max(0, x)); return 1 - (1 - x) ** 3
_fonts = {}
def F(path, size, idx=0):
    k = (path, size, idx)
    if k not in _fonts: _fonts[k] = ImageFont.truetype(path, size, index=idx)
    return _fonts[k]

class Renderer:
    def __init__(self, sb, windows, words):
        self.sb, self.win, self.words = sb, windows, words
        self.c = BRAND[sb["brand"]]
        g = Image.new("RGB", (W + 240, H + 240), self.c["bg"]); d = ImageDraw.Draw(g)
        for x in range(0, W + 240, 60): d.line([(x, 0), (x, H + 240)], fill=self.c["grid"], width=1 if x % 240 else 2)
        for y in range(0, H + 240, 60): d.line([(0, y), (W + 240, y)], fill=self.c["grid"], width=1 if y % 240 else 2)
        self.grid = g
        self.cues = [self._cue_times(i, s) for i, s in enumerate(sb["scenes"])]

    def _cue_times(self, i, s):
        v = s["visual"]
        if v["type"] != "flow": return []
        a, b = self.win[i]; ws = [w for w in self.words if a <= w["s"] < b]
        n = len(v["nodes"]); out = []
        for k, node in enumerate(v["nodes"]):
            cue = (node.get("cue") or node["label"]).lower(); t = None
            for w in ws:
                if re.sub(r"[^a-z0-9가-힣]", "", w["w"].lower()).startswith(cue[:5]) and (not out or w["s"] >= out[-1]):
                    t = w["s"] - a; break
            out.append(t if t is not None else (b - a) * 0.75 * k / max(1, n - 1))
        return out

    def bg(self, T):
        ox = int(120 + 60 * math.sin(T * 0.25)); oy = int((T * 18) % 240)
        return self.grid.crop((ox, oy, ox + W, oy + H))

    def title(self, im, v, t, dur):
        d = ImageDraw.Draw(im); acc = self.c["accent"]
        k = ease(t / 0.6)
        kick = v.get("kicker", self.c["kicker"]); fk = F(FONT_TITLE, 48)
        d.text((W / 2, 640 - 30 * (1 - k)), kick, font=fk, fill=tuple(int(c * k) for c in acc), anchor="mm")
        size = int(118 * (0.85 + 0.15 * k)); ft = F(FONT_TITLE, size)
        lines = v["title"].split("\n")
        for j, ln in enumerate(lines):
            kk = ease((t - 0.12 * j) / 0.5)
            d.text((W / 2, 800 + j * int(size * 1.15) + 40 * (1 - kk)), ln, font=ft, fill=tuple(int(255 * kk) for _ in range(3)), anchor="mm")
        bw = int(520 * ease((t - 0.4) / 0.8)); y = 800 + len(lines) * int(size * 1.15) + 10
        d.rectangle([W / 2 - bw / 2, y, W / 2 + bw / 2, y + 10], fill=acc)

    def flow(self, im, v, t, dur, cues):
        acc = self.c["accent"]; nodes = v["nodes"]; n = len(nodes)
        z = 1 + 0.05 * ease(t / max(dur, 0.1))  # camera push-in
        cx, cy = W / 2, 860
        def P(x, y): return (cx + (x - cx) * z, cy + (y - cy) * z)
        d = ImageDraw.Draw(im)
        hk = ease(t / 0.5)
        d.text((W / 2, 300), v.get("title", ""), font=F(FONT_TITLE, 74), fill=tuple(int(255 * hk) for _ in range(3)), anchor="mm")
        top, bot = DIAGRAM_TOP, DIAGRAM_BOTTOM; step = (bot - top) / max(1, n - 1); bw, bh = 700, min(128, step - 34)
        pts = [(cx, top + k * step) for k in range(n)]
        for k in range(n - 1):  # edges
            p = ease((t - cues[k + 1] + 0.35) / 0.35) if t >= cues[k + 1] - 0.35 else 0
            if p > 0:
                (x0, y0), (x1, y1) = P(*pts[k]), P(*pts[k + 1])
                y0 += bh / 2 * z; y1 -= bh / 2 * z
                d.line([(x0, y0), (x0, y0 + (y1 - y0) * p)], fill=acc, width=8)
                if p >= 1: d.polygon([(x1 - 18, y1 - 26), (x1 + 18, y1 - 26), (x1, y1 - 2)], fill=acc)
        last = max(j for j in range(n) if t >= cues[j]) if t >= cues[0] else -1
        if last >= 1:  # packet travelling the revealed path
            ph = (t * 0.6) % 1.0; seg = ph * last; k = int(seg); f = seg - k
            (x0, y0), (x1, y1) = P(*pts[k]), P(*pts[min(k + 1, n - 1)])
            x0 -= bw / 2 * z + 30; x1 -= bw / 2 * z + 30  # travel on a side rail, not over labels
            px, py = x0 + (x1 - x0) * f, y0 + (y1 - y0) * f
            d.line([(x0, P(*pts[0])[1]), (x0, P(*pts[last])[1])], fill=tuple(int(c * 0.5) for c in acc), width=3)
            d.ellipse([px - 16, py - 16, px + 16, py + 16], fill=(255, 255, 255), outline=acc, width=5)
        for k, node in enumerate(nodes):  # boxes
            p = ease((t - cues[k]) / 0.35)
            if p <= 0: continue
            x, y = P(*pts[k]); s = (0.7 + 0.3 * p) * z
            box = [x - bw / 2 * s, y - bh / 2 * s, x + bw / 2 * s, y + bh / 2 * s]
            active = k == max(j for j in range(n) if t >= cues[j])
            fill = tuple(int(c * 0.22) for c in acc) if active else (20, 28, 44)
            d.rounded_rectangle(box, radius=int(26 * s), fill=fill, outline=acc if active else (90, 110, 140), width=6)
            d.text((box[0] + 40 * s, y), f"{k + 1:02d}", font=F(FONT_TITLE, int(40 * s)), fill=acc, anchor="lm")
            d.text((x + 30 * s, y), node["label"], font=F(FONT_BODY, int(54 * s), 1), fill=(255, 255, 255), anchor="mm")
    def scene_frame(self, i, t, T):
        s = self.sb["scenes"][i]; v = s["visual"]; a, b = self.win[i]
        im = self.bg(T)
        if v["type"] == "title": self.title(im, v, t, b - a)
        else: self.flow(im, v, t, b - a, self.cues[i])
        # brand bug top-left + progress bar
        d = ImageDraw.Draw(im); d.text((70, 120), self.c["kicker"], font=F(FONT_TITLE, 34), fill=self.c["accent"])
        return im

    def frames(self, total):
        nf = int(round(total * FPS))
        for f in range(nf):
            T = f / FPS
            i = next((k for k, (a, b) in enumerate(self.win) if a <= T < b), len(self.win) - 1)
            a, b = self.win[i]; im = self.scene_frame(i, T - a, T)
            if i + 1 < len(self.win) and T > b - XF:
                im = Image.blend(im, self.scene_frame(i + 1, 0.0, T), (T - (b - XF)) / XF)
            d = ImageDraw.Draw(im); d.rectangle([0, H - 10, int(W * T / total), H], fill=self.c["accent"])
            yield im.tobytes()
