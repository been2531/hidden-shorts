"""Procedural scene renderer (Pillow). Scene types (visual.type):
  title        - kicker + big title, scale-in, accent bar
  flow         - vertical system diagram (nodes revealed on cue words), packet on side rail
  stats        - up to 3 big numbers that count up on cue + labels           (Hidden Systems)
  route        - cross-section path (e.g. land -> sea floor -> land), drawn on cue, pulse travels (Hidden Systems)
  timeline     - vertical event timeline, events revealed on cue               (Failure Autopsy)
  cause_effect - 1-3 cause boxes converge with arrows into an effect box       (Failure Autopsy)
Every diagram stays inside DIAGRAM zone; captions own the band below (see captions.MARGIN_V).
  footage      - pre-rendered frame sequence (e.g. Blender shots in blender/), frame-blended, cover-fit
  still        - image (photo / AI still) with Ken Burns zoom + pan
  sequence     - several footage/still shots in one narration scene, hard-cut on cue words ("shots": [{..., "cue": word}])
Any scene may add visual.key = {"text", "cue"?}: one short key number/term (the only on-screen text besides captions).
Transitions: short crossfade. Output: iterator of RGB bytes (W*H*3)."""
import math, re
from PIL import Image, ImageDraw, ImageFont
from .config import W, H, FPS, FONT_TITLE, FONT_BODY

BRAND = {"hidden_systems": {"bg": (9, 16, 30), "grid": (22, 38, 62), "accent": (56, 189, 248), "kicker": "HIDDEN SYSTEMS"},
         "failure_autopsy": {"bg": (18, 10, 10), "grid": (48, 26, 24), "accent": (249, 115, 22), "kicker": "FAILURE AUTOPSY"}}
XF = 0.25  # crossfade seconds
# Layout zones (px). Captions occupy ~1250-1370; nothing from a diagram may be drawn at y >= CAPTION_TOP.
DIAGRAM_TOP, DIAGRAM_BOTTOM = 470, 1130
CAPTION_TOP = 1240
SOURCE_Y = 1195
import glob, os
from functools import lru_cache
CUE_KEYS = {"flow": "nodes", "stats": "items", "route": "points", "timeline": "events", "cause_effect": "causes"}
GREY, DIM, WHITE = (150, 165, 185), (20, 28, 44), (255, 255, 255)

def ease(x): x = min(1, max(0, x)); return 1 - (1 - x) ** 3
def fade(c, k): return tuple(int(v * k) for v in c)
_fonts = {}
def F(path, size, idx=0):
    k = (path, max(8, int(size)), idx)
    if k not in _fonts: _fonts[k] = ImageFont.truetype(path, k[1], index=idx)
    return _fonts[k]
def FB(size): return F(FONT_BODY, size, 1)

def wrap(text, font, width):
    lines, cur = [], ""
    for wd in text.split():
        t = (cur + " " + wd).strip()
        if font.getlength(t) <= width or not cur: cur = t
        else: lines.append(cur); cur = wd
    return lines + ([cur] if cur else [])

def count_up(value, k):
    """'1.5M+ km' at k=0.5 -> '0.8M+ km'. Non-numeric values returned unchanged."""
    m = re.match(r"^([^\d]*)([\d][\d,]*\.?\d*)(.*)$", value)
    if not m or k >= 1: return value
    pre, num, post = m.groups(); dec = len(num.split(".")[1]) if "." in num else 0
    x = float(num.replace(",", "")) * k
    s = f"{x:,.{dec}f}" if "," in num else f"{x:.{dec}f}"
    return pre + s + post

class Renderer:
    def __init__(self, sb, windows, words):
        self.sb, self.win, self.words = sb, windows, words
        self.c = BRAND[sb["brand"]]
        g = Image.new("RGB", (W + 240, H + 240), self.c["bg"]); d = ImageDraw.Draw(g)
        for x in range(0, W + 240, 60): d.line([(x, 0), (x, H + 240)], fill=self.c["grid"], width=1 if x % 240 else 2)
        for y in range(0, H + 240, 60): d.line([(0, y), (W + 240, y)], fill=self.c["grid"], width=1 if y % 240 else 2)
        self.grid = g
        self.cues = [self._cue_times(i, s) for i, s in enumerate(sb["scenes"])]
        self._key_time = {}
        for i, s_ in enumerate(sb["scenes"]):
            kv = s_["visual"].get("key")
            if kv:
                a, b = self.win[i]; cue = re.sub(r"[^a-z0-9]", "", (kv.get("cue") or "").lower()); tk = 0.4
                for w in self.words:
                    if a <= w["s"] < b and cue and re.sub(r"[^a-z0-9]", "", w["w"].lower()).startswith(cue[:6]): tk = w["s"] - a; break
                self._key_time[id(kv)] = tk

    # ---- cue timing: each item reveals at the first narration word starting with its cue (fallback: evenly spaced)
    def _cue_times(self, i, s):
        v = s["visual"]; key = CUE_KEYS.get(v["type"])
        if v["type"] == "sequence": return self._shot_starts(i, v)
        if not key: return []
        items = list(v[key]) + ([v["effect"]] if v["type"] == "cause_effect" else [])
        a, b = self.win[i]; ws = [w for w in self.words if a <= w["s"] < b]
        n = len(items); out = []
        for k, it in enumerate(items):
            cue = re.sub(r"[^a-z0-9가-힣]", "", (it.get("cue") or it["label"]).lower()); t = None
            for w in ws:
                if re.sub(r"[^a-z0-9가-힣]", "", w["w"].lower()).startswith(cue[:6]) and (not out or w["s"] - a >= out[-1]):
                    t = w["s"] - a; break
            out.append(t if t is not None else max(out[-1] if out else 0, (b - a) * 0.75 * k / max(1, n - 1)))
        return out

    def bg(self, T):
        ox = int(120 + 60 * math.sin(T * 0.25)); oy = int((T * 18) % 240)
        return self.grid.crop((ox, oy, ox + W, oy + H))

    def header(self, d, v, t):
        if v.get("title"):
            d.text((W / 2, 300), v["title"], font=F(FONT_TITLE, 74), fill=fade(WHITE, ease(t / 0.5)), anchor="mm")
        if v.get("source_label"):
            d.text((W / 2, SOURCE_Y), "Source: " + v["source_label"], font=FB(30), fill=fade(GREY, ease((t - 0.5) / 0.5)), anchor="mm")

    def title(self, im, v, t, dur, cues):
        d = ImageDraw.Draw(im); acc = self.c["accent"]; k = ease(t / 0.6)
        d.text((W / 2, 640 - 30 * (1 - k)), v.get("kicker", self.c["kicker"]), font=F(FONT_TITLE, 48), fill=fade(acc, k), anchor="mm")
        size = int(118 * (0.85 + 0.15 * k)); ft = F(FONT_TITLE, size); lines = v["title"].split("\n")
        for j, ln in enumerate(lines):
            kk = ease((t - 0.12 * j) / 0.5)
            d.text((W / 2, 800 + j * int(size * 1.15) + 40 * (1 - kk)), ln, font=ft, fill=fade(WHITE, kk), anchor="mm")
        bw = int(520 * ease((t - 0.4) / 0.8)); y = 800 + len(lines) * int(size * 1.15) + 10
        d.rectangle([W / 2 - bw / 2, y, W / 2 + bw / 2, y + 10], fill=acc)
        if v.get("source_label"): self.header(d, {"source_label": v["source_label"]}, t)

    def flow(self, im, v, t, dur, cues):
        acc = self.c["accent"]; nodes = v["nodes"]; n = len(nodes)
        z = 1 + 0.05 * ease(t / max(dur, 0.1)); cx, cy = W / 2, 800
        def P(x, y): return (cx + (x - cx) * z, cy + (y - cy) * z)
        d = ImageDraw.Draw(im); self.header(d, v, t)
        top, bot = DIAGRAM_TOP, DIAGRAM_BOTTOM; step = (bot - top) / max(1, n - 1); bw, bh = 700, min(128, step - 34)
        pts = [(cx, top + k * step) for k in range(n)]
        for k in range(n - 1):
            p = ease((t - cues[k + 1] + 0.35) / 0.35) if t >= cues[k + 1] - 0.35 else 0
            if p > 0:
                (x0, y0), (x1, y1) = P(*pts[k]), P(*pts[k + 1]); y0 += bh / 2 * z; y1 -= bh / 2 * z
                d.line([(x0, y0), (x0, y0 + (y1 - y0) * p)], fill=acc, width=8)
                if p >= 1: d.polygon([(x1 - 18, y1 - 26), (x1 + 18, y1 - 26), (x1, y1 - 2)], fill=acc)
        last = max(j for j in range(n) if t >= cues[j]) if t >= cues[0] else -1
        if last >= 1:
            ph = (t * 0.6) % 1.0; seg = ph * last; k = int(seg); f = seg - k
            (x0, y0), (x1, y1) = P(*pts[k]), P(*pts[min(k + 1, n - 1)]); x0 -= bw / 2 * z + 30
            d.line([(x0, P(*pts[0])[1]), (x0, P(*pts[last])[1])], fill=fade(acc, 0.5), width=3)
            py = y0 + (y1 - y0) * f; d.ellipse([x0 - 16, py - 16, x0 + 16, py + 16], fill=WHITE, outline=acc, width=5)
        for k, node in enumerate(nodes):
            p = ease((t - cues[k]) / 0.35)
            if p <= 0: continue
            x, y = P(*pts[k]); s = (0.7 + 0.3 * p) * z
            box = [x - bw / 2 * s, y - bh / 2 * s, x + bw / 2 * s, y + bh / 2 * s]; active = k == last
            d.rounded_rectangle(box, radius=int(26 * s), fill=fade(acc, 0.22) if active else DIM, outline=acc if active else (90, 110, 140), width=6)
            d.text((box[0] + 40 * s, y), f"{k + 1:02d}", font=F(FONT_TITLE, 40 * s), fill=acc, anchor="lm")
            d.text((x + 30 * s, y), node["label"], font=FB(54 * s), fill=WHITE, anchor="mm")

    def stats(self, im, v, t, dur, cues):
        acc = self.c["accent"]; items = v["items"]; n = len(items); d = ImageDraw.Draw(im); self.header(d, v, t)
        step = (DIAGRAM_BOTTOM - DIAGRAM_TOP + 60) / n; vs = 150 if n <= 2 else 124
        for k, it in enumerate(items):
            p = ease((t - cues[k]) / 0.4)
            if p <= 0: continue
            y0 = DIAGRAM_TOP - 40 + k * step + 30 * (1 - p)
            d.rectangle([110, y0 + 10, 122, y0 + step - 50], fill=fade(acc, p))
            fs = vs
            while fs > 60 and F(FONT_TITLE, fs).getlength(it["value"]) > W - 220: fs -= 6  # auto-fit final value width
            d.text((160, y0), count_up(it["value"], ease((t - cues[k]) / 0.9)), font=F(FONT_TITLE, fs), fill=fade(acc, p))
            fl = FB(46)
            for j, ln in enumerate(wrap(it["label"], fl, 800)[:2]):
                d.text((164, y0 + vs * 1.08 + j * 58), ln, font=fl, fill=fade(WHITE, p))

    def route(self, im, v, t, dur, cues):
        acc = self.c["accent"]; pts_n = v["points"]; n = len(pts_n); d = ImageDraw.Draw(im); self.header(d, v, t)
        X0, X1, Y0, Y1 = 90, 990, DIAGRAM_TOP + 40, DIAGRAM_BOTTOM - 40
        pts = [(X0 + p["x"] * (X1 - X0), Y0 + p["y"] * (Y1 - Y0)) for p in pts_n]
        if v.get("ocean"):
            sea = Y0 + v.get("sea_level", 0.18) * (Y1 - Y0)
            d.rectangle([X0, sea, X1, Y1 + 40], fill=(12, 34, 60))
            wv = [(x, sea + 6 * math.sin(x / 40 + t * 2)) for x in range(X0, X1 + 1, 12)]
            d.line(wv, fill=(90, 160, 220), width=4)
            bed = [(X0, pts[0][1] + 14)] + [(x, y + 14) for x, y in pts] + [(X1, pts[-1][1] + 14)]
            d.polygon(bed + [(X1, Y1 + 40), (X0, Y1 + 40)], fill=(46, 52, 60))
            for side in (0, -1):  # land masses above sea level at both ends
                x = pts[side][0]; xe = X0 if side == 0 else X1
                d.polygon([(xe, sea - 40), (x, sea - 40), (x, pts[side][1] + 14), (xe, pts[side][1] + 14)], fill=(58, 66, 74))
        # progressive path: segment k drawn as point k+1 reveals
        drawn = [pts[0]] if t >= cues[0] else []
        for k in range(n - 1):
            p = ease((t - cues[k + 1] + 0.6) / 0.6) if t >= cues[k + 1] - 0.6 else 0
            if p <= 0: break
            (x0, y0), (x1, y1) = pts[k], pts[k + 1]; drawn.append((x0 + (x1 - x0) * p, y0 + (y1 - y0) * p))
        if len(drawn) >= 2:
            d.line(drawn, fill=acc, width=9, joint="curve")
            L = [math.dist(drawn[j], drawn[j + 1]) for j in range(len(drawn) - 1)]; tot = sum(L); pos = (t * 260) % max(tot, 1)
            for j, l in enumerate(L):
                if pos <= l:
                    f = pos / max(l, 1e-6); px = drawn[j][0] + (drawn[j + 1][0] - drawn[j][0]) * f; py = drawn[j][1] + (drawn[j + 1][1] - drawn[j][1]) * f
                    d.ellipse([px - 14, py - 14, px + 14, py + 14], fill=WHITE, outline=acc, width=4); break
                pos -= l
        fl = FB(40)
        for k, (x, y) in enumerate(pts):
            p = ease((t - cues[k]) / 0.35)
            if p <= 0: continue
            d.ellipse([x - 14, y - 14, x + 14, y + 14], fill=acc)
            lines = wrap(pts_n[k]["label"], fl, 300); above = pts_n[k].get("label_pos", "below") == "above"
            ly = y - 34 - 48 * len(lines) if above else y + 30
            for j, ln in enumerate(lines):
                anchor = "lm" if x < 260 else ("rm" if x > 820 else "mm"); lx = x - 10 if anchor == "lm" else (x + 10 if anchor == "rm" else x)
                pos = (max(X0, lx) if anchor == "lm" else lx, ly + 24 + j * 48)
                bb = d.textbbox(pos, ln, font=fl, anchor=anchor)
                d.rectangle([bb[0] - 10, bb[1] - 6, bb[2] + 10, bb[3] + 6], fill=fade(self.c["bg"], 1))
                d.text(pos, ln, font=fl, fill=fade(WHITE, p), anchor=anchor)

    def timeline(self, im, v, t, dur, cues):
        acc = self.c["accent"]; ev = v["events"]; n = len(ev); d = ImageDraw.Draw(im); self.header(d, v, t)
        lx = 190; step = (DIAGRAM_BOTTOM - DIAGRAM_TOP) / max(1, n - 1)
        last = max(j for j in range(n) if t >= cues[j]) if t >= cues[0] else -1
        if last >= 0:
            yend = DIAGRAM_TOP + last * step
            if last + 1 < n: yend += step * 0.25 * ease((t - cues[last]) / 1.0)
            d.line([(lx, DIAGRAM_TOP), (lx, yend)], fill=acc, width=6)
        for k, e in enumerate(ev):
            p = ease((t - cues[k]) / 0.35)
            if p <= 0: continue
            y = DIAGRAM_TOP + k * step; r = 20 if k == last else 14
            d.ellipse([lx - r, y - r, lx + r, y + r], fill=acc if k == last else self.c["bg"], outline=acc, width=5)
            x = lx + 60 + 30 * (1 - p)
            if e.get("when"): d.text((x, y - 34), e["when"], font=F(FONT_TITLE, 36), fill=fade(acc, p), anchor="lm")
            fl = FB(48 if k == last else 44)
            for j, ln in enumerate(wrap(e["label"], fl, 760)[:2]):
                d.text((x, y + 14 + j * 54), ln, font=fl, fill=fade(WHITE if k == last else GREY, p), anchor="lm")

    def cause_effect(self, im, v, t, dur, cues):
        acc = self.c["accent"]; cs = v["causes"]; n = len(cs); d = ImageDraw.Draw(im); self.header(d, v, t)
        gap = 30; bw = (W - 180 - gap * (n - 1)) / n; bh = 210; ytop = DIAGRAM_TOP
        eff_box = [W / 2 - 380, DIAGRAM_BOTTOM - 230, W / 2 + 380, DIAGRAM_BOTTOM - 20]; te = cues[n]
        pe = ease((t - te) / 0.5)
        for k, c in enumerate(cs):
            p = ease((t - cues[k]) / 0.35)
            if p <= 0: continue
            x0 = 90 + k * (bw + gap); box = [x0, ytop + 30 * (1 - p), x0 + bw, ytop + bh + 30 * (1 - p)]
            d.rounded_rectangle(box, radius=22, fill=DIM, outline=fade(acc, p), width=5)
            fl = FB(44 if n < 3 else 38); ls = wrap(c["label"], fl, bw - 40)[:3]
            y = (box[1] + box[3]) / 2 - (len(ls) - 1) * 26 - (24 if c.get("share") else 0)
            for j, ln in enumerate(ls): d.text(((box[0] + box[2]) / 2, y + j * 52), ln, font=fl, fill=fade(WHITE, p), anchor="mm")
            if c.get("share"): d.text(((box[0] + box[2]) / 2, box[3] - 36), c["share"], font=F(FONT_TITLE, 40), fill=fade(acc, p), anchor="mm")
            if pe > 0:  # arrow from cause to effect
                sx, sy = (box[0] + box[2]) / 2, box[3] + 10; ex, ey = W / 2 + (k - (n - 1) / 2) * 140, eff_box[1] - 12
                d.line([(sx, sy), (sx + (ex - sx) * pe, sy + (ey - sy) * pe)], fill=acc, width=7)
                if pe >= 1: d.polygon([(ex - 16, ey - 24), (ex + 16, ey - 24), (ex, ey)], fill=acc)
        if pe > 0:
            e = v["effect"]; glow = 0.6 + 0.4 * math.sin(t * 4) if pe >= 1 else pe
            d.rounded_rectangle(eff_box, radius=26, fill=fade(acc, 0.25 * pe), outline=fade(acc, glow), width=8)
            fl = F(FONT_TITLE, 64); ls = wrap(e["label"], fl, 700)[:2]; yc = (eff_box[1] + eff_box[3]) / 2 - (len(ls) - 1) * 36
            for j, ln in enumerate(ls): d.text((W / 2, yc + j * 72), ln, font=fl, fill=fade(WHITE, pe), anchor="mm")

    # ---- visual-first scene types
    @staticmethod
    @lru_cache(maxsize=8)
    def _load(path):
        im = Image.open(path).convert("RGB"); iw, ih = im.size; sc_ = max(W / iw, H / ih)
        im = im.resize((round(iw * sc_), round(ih * sc_)), Image.LANCZOS); x = (im.width - W) // 2; y = (im.height - H) // 2
        return im.crop((x, y, x + W, y + H))

    def footage(self, im, v, t, dur, cues, nested=False):
        files = self._files(v["frames"]); fps = v.get("src_fps", 15)
        spd = (len(files) - 1) / fps / max(dur, 0.1) if v.get("fit") else v.get("speed", 1.0)   # fit: shot spans exactly the beat
        x = max(0.0, (t + v.get("offset", 0.0)) * fps * spd); k = min(int(x), len(files) - 1); f = x - int(x)
        fr = self._load(files[k])
        if self.sb.get("frame_blend", True) and k + 1 < len(files) and f > 0.01: fr = Image.blend(fr, self._load(files[k + 1]), f)
        elif f > 0.5 and k + 1 < len(files): fr = self._load(files[k + 1])   # frame_blend false: nearest frame (crisp, no ghosting)
        im.paste(fr, (0, 0))
        if not nested: self._overlays(im, v, t, cues)

    # ---- sequence: several shots inside one narration scene, cut on cue words (beat changes every 2-4 s)
    def _shot_starts(self, i, v):
        a, b = self.win[i]; ws = [w for w in self.words if a <= w["s"] < b]; n = len(v["shots"]); out = [0.0]
        for k, sh in enumerate(v["shots"][1:], 1):
            cue = re.sub(r"[^a-z0-9]", "", (sh.get("cue") or "").lower()); t = None
            for w in ws:
                if cue and re.sub(r"[^a-z0-9]", "", w["w"].lower()).startswith(cue[:6]) and w["s"] - a > out[-1]: t = w["s"] - a - 0.05; break
            out.append(t if t is not None else (b - a) * k / n)
        return out

    def sequence(self, im, v, t, dur, cues):
        st = cues; k = max(j for j, x in enumerate(st) if x <= t + 1e-6)
        end = st[k + 1] if k + 1 < len(st) else dur
        sh = v["shots"][k]; getattr(self, sh["type"])(im, sh, t - st[k], end - st[k], [], nested=True)
        self._overlays(im, v, t, cues)

    def shot_spans(self):
        """Absolute (start, end, label) for every visual beat - used by QA 'beat length' check."""
        out = []
        for i, s_ in enumerate(self.sb["scenes"]):
            a, b = self.win[i]; v = s_["visual"]
            if v["type"] == "sequence":
                st = self.cues[i] + [b - a]
                out += [(round(a + st[k], 3), round(a + st[k + 1], 3), v["shots"][k].get("label", f"s{i}.{k}")) for k in range(len(v["shots"]))]
            else: out.append((a, b, v.get("label", f"s{i}")))
        return out

    @staticmethod
    @lru_cache(maxsize=16)
    def _files(pattern):
        fs = sorted(glob.glob(os.path.join(pattern, "*.png")) or glob.glob(os.path.join(pattern, "*.jpg"))) if os.path.isdir(pattern) else sorted(glob.glob(pattern))
        if not fs: raise FileNotFoundError(f"no frames for {pattern}")
        return tuple(fs)

    @staticmethod
    @lru_cache(maxsize=4)
    def _big(path):
        """Source scaled so it just covers W x H (cover-fit); Ken Burns crops inside it."""
        src = Image.open(path).convert("RGB"); iw, ih = src.size; k = max(W / iw, H / ih)
        return src.resize((round(iw * k), round(ih * k)), Image.LANCZOS)

    def still(self, im, v, t, dur, cues, nested=False):
        big = self._big(v["image"]); k = ease(t / max(dur, 0.1)) if v.get("ease", True) else min(1, t / max(dur, 0.1))
        z0, z1 = v.get("zoom", [1.0, 1.15]); (cx0, cy0), (cx1, cy1) = v.get("pan", [[0.5, 0.5], [0.5, 0.5]])
        z = max(1.0, z0 + (z1 - z0) * k); cx = cx0 + (cx1 - cx0) * k; cy = cy0 + (cy1 - cy0) * k
        cw, ch = W / z, H / z
        x0 = min(max(0, cx * big.width - cw / 2), big.width - cw); y0 = min(max(0, cy * big.height - ch / 2), big.height - ch)
        im.paste(big.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch)), (0, 0))
        if not nested: self._overlays(im, v, t, cues)

    def _overlays(self, im, v, t, cues):
        # bottom scrim keeps captions legible on bright imagery
        if not hasattr(self, "_scrim"):
            g = Image.new("L", (1, H)); [g.putpixel((0, y), int(self.sb.get("scrim", 170) * max(0, min(1, (y - 1050) / 300)))) for y in range(H)]
            self._scrim = (Image.new("RGB", (W, H), tuple(self.sb.get("scrim_color", (0, 0, 0)))), g.resize((W, H)))   # look "pen": paper-coloured
        im.paste(self._scrim[0], (0, 0), self._scrim[1])
        kv = v.get("key")
        if kv:
            tk = self._key_time.get(id(kv), 0.0) if hasattr(self, "_key_time") else 0.0
            p = ease((t - tk) / 0.35)
            hold = kv.get("hold", 3.0)
            if hold and t > tk + hold: p = min(p, 1 - ease((t - tk - hold) / 0.4))
            if p > 0:
                d = ImageDraw.Draw(im)
                if not hasattr(self, "_key_place"): self._key_place = {}
                if id(kv) not in self._key_place: self._key_place[id(kv)] = self._place_key(im, kv)
                txt, fs, cx, y0 = self._key_place[id(kv)]
                f = F(FONT_TITLE, fs); y = y0 - 20 * (1 - p)
                bb = d.multiline_textbbox((cx, y), txt, font=f, anchor="mm", align="center", spacing=8)
                if kv.get("style", self.sb.get("key_style")) == "plain":   # big ink text with a paper edge: no box, no rule (owner 2026-11-03)
                    pp, ink = (247, 246, 242), (28, 30, 34)
                    d.multiline_text((cx, y), txt, font=f, fill=tuple(int(pp[j] + (ink[j] - pp[j]) * p) for j in range(3)), anchor="mm", align="center", spacing=8,
                                     stroke_width=max(2, fs // 18), stroke_fill=pp)
                elif self.sb.get("look") == "pen":   # paper label, ink text, teal rule (brand pen look)
                    pp, ink, teal = (247, 246, 242), (28, 30, 34), (30, 150, 156)
                    mix = lambda c: tuple(int(pp[j] + (c[j] - pp[j]) * p) for j in range(3))
                    d.rounded_rectangle([bb[0] - 34, bb[1] - 22, bb[2] + 34, bb[3] + 22], radius=6, fill=pp, outline=mix(ink), width=3)
                    d.line([bb[0] - 10, bb[3] + 10, bb[2] + 10, bb[3] + 10], fill=mix(teal), width=5)
                    d.multiline_text((cx, y), txt, font=f, fill=mix(ink), anchor="mm", align="center", spacing=8)
                else:
                    d.rounded_rectangle([bb[0] - 34, bb[1] - 22, bb[2] + 34, bb[3] + 22], radius=18, fill=fade(self.c["bg"], 1), outline=fade(self.c["accent"], p), width=4)
                    d.multiline_text((cx, y), txt, font=f, fill=fade(WHITE, p), anchor="mm", align="center", spacing=8)

    def _place_key(self, im, kv):
        """Key label placement that avoids the subject: object mask = pixels far from the backdrop colour (median of the
        frame border); try top/upper/mid rows x centre/left/right (side slots wrap to 2 lines, smaller font) and keep the
        slot with the least overlap (ties -> preferred top centre). kv["pos"]=[cx, cy] (px) forces a position."""
        import numpy as np
        txt = kv["text"]
        def fit(t, maxw, fs=96):
            while fs > 40 and max(F(FONT_TITLE, fs).getlength(l) for l in t.split("\n")) > maxw: fs -= 4
            return fs
        if kv.get("pos"): return txt, fit(txt, W - 260, kv.get("size", 96)), kv["pos"][0], kv["pos"][1]   # kv["size"]: bigger key numbers
        a = np.asarray(im.resize((W // 4, H // 4))).astype(np.int16)
        border = np.concatenate([a[:4].reshape(-1, 3), a[-4:].reshape(-1, 3), a[:, :4].reshape(-1, 3), a[:, -4:].reshape(-1, 3)])
        bg = np.median(border, 0); mask = (np.abs(a - bg).sum(2) > 40).astype(np.float32)
        mask = np.maximum(mask, np.roll(mask, 3, 1)); mask = np.maximum(mask, np.roll(mask, -3, 1))   # margin around the object
        words = txt.split(); half = len(words) // 2
        two = " ".join(words[:half + (len(words) % 2)]) + "\n" + " ".join(words[half + (len(words) % 2):]) if len(words) > 1 else txt
        best = None
        for cy in (330, 520, 760, 1000):
            for side, t2, maxw in ((0, txt, W - 260), (-1, two, W * 0.36), (1, two, W * 0.36)):
                fs0 = fit(t2, maxw)
                for fs in range(fs0, 51, -8) if side else (fs0,):   # side slots shrink until clear of the subject
                    fnt = F(FONT_TITLE, fs); dr = ImageDraw.Draw(Image.new("L", (1, 1)))
                    bb = dr.multiline_textbbox((0, cy), t2, font=fnt, anchor="mm", align="center", spacing=8); hw = (bb[2] - bb[0]) / 2 + 34
                    cx = W / 2 if not side else (70 + hw if side < 0 else W - 70 - hw)   # side slots hug the frame edge (70 px margin)
                    x0, y0, x1, y1 = [int(v / 4) for v in (cx - hw, bb[1] - 22, cx + hw, bb[3] + 22)]
                    ov = mask[max(0, y0):y1, max(0, x0):x1].mean() if x1 > x0 and y1 > y0 else 1.0
                    score = 10 * ov + 0.02 * (cy != 330) + 0.03 * bool(side) + 0.004 * (96 - fs) / 4
                    if best is None or score < best[0]: best = (score, t2, fs, cx, cy)
                    if ov == 0: break
        return best[1], best[2], best[3], best[4]

    def scene_frame(self, i, t, T):
        v = self.sb["scenes"][i]["visual"]; a, b = self.win[i]
        im = self.bg(T)
        getattr(self, v["type"])(im, v, t, b - a, self.cues[i])
        if self.sb.get("chrome", True): ImageDraw.Draw(im).text((70, 120), self.c["kicker"], font=F(FONT_TITLE, 34), fill=self.c["accent"])
        return im

    def frames(self, total):
        nf = int(round(total * FPS))
        for f in range(nf):
            T = f / FPS
            i = next((k for k, (a, b) in enumerate(self.win) if a <= T < b), len(self.win) - 1)
            a, b = self.win[i]; im = self.scene_frame(i, T - a, T)
            xf = self.sb.get("xfade", XF)
            if xf > 0 and i + 1 < len(self.win) and T > b - xf:
                im = Image.blend(im, self.scene_frame(i + 1, 0.0, T), (T - (b - xf)) / xf)
            if self.sb.get("chrome", True): ImageDraw.Draw(im).rectangle([0, H - 10, int(W * T / total), H], fill=self.c["accent"])
            yield im.tobytes()
