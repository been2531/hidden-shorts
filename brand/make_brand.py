"""Hidden Systems channel branding generator (PIL only, local, free).
Run: nice -n 19 python3 brand/make_brand.py
"""
import math, os
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = os.path.dirname(os.path.abspath(__file__))
G = "/usr/share/fonts/truetype/sand-box/google/"
GROTESK = G + "Space Grotesk/SpaceGrotesk-VariableFont_wght.ttf"
MONO = G + "JetBrains Mono/" + sorted(f for f in os.listdir(G + "JetBrains Mono") if f.endswith(".ttf") and "Italic" not in f)[0]

BG0 = (6, 10, 20)       # near-black navy
BG1 = (12, 24, 44)      # deep navy (glow centre)
CYAN = (0, 229, 255)
WHITE = (236, 244, 250)

def font(path, size, wght=None):
    f = ImageFont.truetype(path, size)
    if wght is not None:
        try:
            f.set_variation_by_axes([wght] if "Grotesk" in path else [wght])
        except Exception:
            pass
    return f

def radial_bg(w, h, cx, cy, r):
    img = Image.new("RGB", (w, h), BG0)
    glow = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(glow)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    glow = glow.filter(ImageFilter.GaussianBlur(r * 0.45))
    return Image.composite(Image.new("RGB", (w, h), BG1), img, glow)

def glow_layer(size, draw_fn, blur, strength=1.0):
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(layer))
    g = layer.filter(ImageFilter.GaussianBlur(blur))
    if strength != 1.0:
        a = g.split()[3].point(lambda v: min(255, int(v * strength)))
        g.putalpha(a)
    return g

def draw_grid(img, step, color, alpha):
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    w, h = img.size
    for x in range(0, w, step):
        d.line([(x, 0), (x, h)], fill=color + (alpha,), width=1)
    for y in range(0, h, step):
        d.line([(0, y), (w, y)], fill=color + (alpha,), width=1)
    img.alpha_composite(ov)

# ---------------- Profile A: HS monogram ----------------
def profile_monogram():
    S = 1600  # 2x supersample of 800
    img = radial_bg(S, S, S // 2, S // 2, S // 2).convert("RGBA")
    f = font(GROTESK, 860, 700)
    txt = "HS"
    d = ImageDraw.Draw(img)
    bb = d.textbbox((0, 0), txt, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    x = (S - tw) // 2 - bb[0]
    y = (S - th) // 2 - bb[1]
    hb = d.textbbox((0, 0), "H", font=f)
    sx = x + d.textlength("H", font=f)
    def letters(dd, hc, sc):
        dd.text((x, y), "H", font=f, fill=hc)
        dd.text((sx, y), "S", font=f, fill=sc)
    img.alpha_composite(glow_layer(img.size, lambda dd: dd.text((sx, y), "S", font=f, fill=CYAN + (200,)), 40))
    letters(d, WHITE, CYAN)
    # thin "scan line" cutting through the mark (x-ray hint)
    ly = S // 2 + 10
    img.alpha_composite(glow_layer(img.size, lambda dd: dd.line([(S*0.16, ly), (S*0.84, ly)], fill=CYAN + (255,), width=14), 18))
    d.line([(S * 0.16, ly), (S * 0.84, ly)], fill=BG0, width=22)
    d.line([(S * 0.16, ly), (S * 0.84, ly)], fill=CYAN, width=8)
    return img.convert("RGB").resize((800, 800), Image.LANCZOS)

# ---------------- Profile B: x-ray cube icon ----------------
def iso(cx, cy, s):
    # isometric cube vertices
    c, sn = math.cos(math.radians(30)), math.sin(math.radians(30))
    top = (cx, cy - s)
    return {
        "t": (cx, cy - s), "tl": (cx - s * c, cy - s * sn), "tr": (cx + s * c, cy - s * sn),
        "c": (cx, cy), "bl": (cx - s * c, cy + s * sn), "br": (cx + s * c, cy + s * sn),
        "b": (cx, cy + s),
    }

def profile_cube():
    S = 1600
    img = radial_bg(S, S, S // 2, S // 2, S // 2).convert("RGBA")
    d = ImageDraw.Draw(img)
    cx, cy, s = S // 2, S // 2 + 10, 530
    v = iso(cx, cy, s)
    # faces: top lighter, left/right darker (solid, simple)
    d.polygon([v["t"], v["tr"], v["c"], v["tl"]], fill=(28, 46, 72))
    d.polygon([v["tl"], v["c"], v["b"], v["bl"]], fill=(16, 28, 48))
    d.polygon([v["c"], v["tr"], v["br"], v["b"]], fill=(20, 36, 60))
    # cutaway: inner glowing core visible through the front corner
    k = 0.46
    inner = iso(cx, cy, s * k)
    core = [inner["t"], inner["tr"], inner["br"], inner["b"], inner["bl"], inner["tl"]]
    img.alpha_composite(glow_layer(img.size, lambda dd: dd.polygon(core, fill=CYAN + (255,)), 60, 1.2))
    d.polygon(core, fill=CYAN)
    d.line([inner["tl"], inner["c"], inner["tr"]], fill=(0, 150, 175), width=10)
    d.line([inner["c"], inner["b"]], fill=(0, 150, 175), width=10)
    # outer edges
    W = 34
    edges = [("t","tr"),("tr","br"),("br","b"),("b","bl"),("bl","tl"),("tl","t"),("tl","c"),("c","tr"),("c","b")]
    for a, b in edges:
        d.line([v[a], v[b]], fill=WHITE, width=W)
    for p in v.values():
        d.ellipse([p[0]-W/2, p[1]-W/2, p[0]+W/2, p[1]+W/2], fill=WHITE)
    return img.convert("RGB").resize((800, 800), Image.LANCZOS)

# ---------------- Banner ----------------
def banner():
    W, H = 2560, 1440
    SW, SH = 1546, 423
    sx0, sy0 = (W - SW) // 2, (H - SH) // 2
    img = radial_bg(W, H, W // 2, H // 2, 900).convert("RGBA")
    draw_grid(img, 64, (120, 170, 220), 14)
    # cable: gentle sine crossing the full width, below the text
    cy = H // 2 + 150
    pts = [(x, cy + 38 * math.sin(x / W * math.pi * 3 + 0.6)) for x in range(-20, W + 21, 8)]
    img.alpha_composite(glow_layer(img.size, lambda dd: dd.line(pts, fill=CYAN + (220,), width=10), 16))
    d = ImageDraw.Draw(img)
    d.line(pts, fill=CYAN, width=4)
    # pulse nodes on the cable
    for fx in (0.12, 0.31, 0.69, 0.88):
        x = int(W * fx); y = cy + 38 * math.sin(x / W * math.pi * 3 + 0.6)
        d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=BG0, outline=CYAN, width=4)
    # title
    f = font(GROTESK, 150, 700)
    title = "HIDDEN SYSTEMS"
    # letter spacing
    track = 14
    widths = [d.textlength(ch, font=f) for ch in title]
    tw = sum(widths) + track * (len(title) - 1)
    bb = d.textbbox((0, 0), "H", font=f)
    ty = H // 2 - 120 - bb[1] - (bb[3] - bb[1]) // 2 + 40
    x = (W - tw) / 2
    for ch, wdt in zip(title, widths):
        d.text((x, ty), ch, font=f, fill=WHITE)
        x += wdt + track
    # tagline
    fm = font(MONO, 44)
    try:
        fm.set_variation_by_axes([500])
    except Exception:
        pass
    tag = "HOW THE WORLD REALLY WORKS"
    tt = 6
    tws = [d.textlength(ch, font=fm) for ch in tag]
    ttw = sum(tws) + tt * (len(tag) - 1)
    x = (W - ttw) / 2
    tagy = H // 2 + 40
    for ch, wdt in zip(tag, tws):
        d.text((x, tagy), ch, font=fm, fill=CYAN)
        x += wdt + tt
    out = img.convert("RGB")
    # preview with safe-area outlines
    prev = out.copy().convert("RGBA")
    pd = ImageDraw.Draw(prev)
    pd.rectangle([sx0, sy0, sx0 + SW, sy0 + SH], outline=(255, 70, 70), width=4)
    # desktop max-visible area 2560x423 band + tablet 1855x423
    pd.rectangle([0, sy0, W - 1, sy0 + SH], outline=(255, 200, 0), width=2)
    tx0 = (W - 1855) // 2
    pd.rectangle([tx0, sy0, tx0 + 1855, sy0 + SH], outline=(120, 255, 120), width=2)
    lf = font(MONO, 30)
    pd.text((sx0 + 10, sy0 - 40), "SAFE AREA 1546x423 (all devices)", font=lf, fill=(255, 70, 70))
    pd.text((tx0 + 10, sy0 + SH + 10), "tablet 1855x423", font=lf, fill=(120, 255, 120))
    pd.text((10, sy0 + SH + 10), "desktop 2560x423", font=lf, fill=(255, 200, 0))
    pd.text((10, 10), "full image 2560x1440 = TV", font=lf, fill=(200, 200, 200))
    return out, prev.convert("RGB")

if __name__ == "__main__":
    profile_monogram().save(os.path.join(OUT, "profile_A_monogram.png"))
    profile_cube().save(os.path.join(OUT, "profile_B_cube.png"))
    b, p = banner()
    b.save(os.path.join(OUT, "banner_2560x1440.png"))
    p.save(os.path.join(OUT, "banner_safe_area_preview.png"))
    # circle-crop tiny previews (how YouTube shows it)
    for name in ("profile_A_monogram", "profile_B_cube"):
        im = Image.open(os.path.join(OUT, name + ".png")).resize((98, 98), Image.LANCZOS)
        m = Image.new("L", (98, 98), 0); ImageDraw.Draw(m).ellipse([0, 0, 97, 97], fill=255)
        bg = Image.new("RGB", (98, 98), (255, 255, 255)); bg.paste(im, (0, 0), m)
        bg.save(os.path.join(OUT, "preview_" + name + "_98px_circle.png"))
    print("done")
