"""Thumbnail drafts: clean pen-processed shot frame (no captions) + big plain keyword text at the top (no box/underline)."""
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
import sys
sys.path.insert(0, '.')
from amp.config import FONT_TITLE
P = 'cache/pen/'
INK, RED, TEAL = (24, 26, 30), (200, 30, 25), (20, 120, 126)
def make(src, out, lines, y=150):
    im = Image.open(src).convert('RGB'); im = ImageEnhance.Contrast(im).enhance(1.08); d = ImageDraw.Draw(im)
    for txt, size, col in lines:
        fs = size; f = ImageFont.truetype(FONT_TITLE, fs)
        while f.getlength(txt) > 980: fs -= 6; f = ImageFont.truetype(FONT_TITLE, fs)
        d.text((540, y), txt, font=f, fill=col, anchor='ma', stroke_width=max(6, fs // 14), stroke_fill=(250, 249, 245)); y += int(fs * 1.08)
    im.save(out, quality=90); print(out)
S3 = lambda s, f: f"{P}assembly_{s}_2b69c310_93ea62_1080x1920/{f}.jpg"
jobs = {
 'hs_003_v1': (S3('7377b572ae0f', '0030'), [("CLICKY PEN", 190, INK), ("WHAT'S INSIDE?", 150, TEAL)]),
 'hs_003_v2': (S3('73a9324fbacd', '0040'), [("1 PRESS", 200, INK), ("2 CLICKS", 200, TEAL)]),
 'hs_003_v3': (S3(sys.argv[1] if len(sys.argv) > 1 else '133f57bcaef6', sys.argv[2] if len(sys.argv) > 2 else '0040'), [("CLICKY PEN", 190, INK), ("HIDDEN CAM", 190, RED)]),
 'hs_005_v1': ('cache/preview_hinge/pen/thumb_hero_2b69c310_93ea62_1080x1920/0001.jpg', [("iPHONE DUO", 190, INK), ("CRACKGATE", 190, RED)]),
 'hs_005_v2': ('cache/preview_hinge/pen/thumb_hero_2b69c310_93ea62_1080x1920/0001.jpg', [("iPHONE DUO", 190, INK), ("WHY IT CRACKS", 150, RED)]),
}
for k, (src, lines) in jobs.items(): make(src, f'out/thumbs/{k}.jpg', lines)
