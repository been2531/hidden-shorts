"""Hidden Systems thumbnail style (default = "v5", owner-approved 2026-11-03):
Anton condensed, keyword line in ink (no stroke), short hook line in teal with wide tracking, faint soft shadow, no tilt,
no boxes / underlines, on the clean cream 3D frame. Text kept inside the mobile Shorts-grid safe box (x 110..970, y 220..1540)
and never over the object: the shot frame is shrunk + re-seated on a rebuilt cream plate to free headroom (reframe()).
Default style is secret: tight mechanism close-up, optional 0-3 words (Anton ink + teal subline).
Classic big-type cards are still available via --style classic.
Never overwrites out/thumbs/*_final.jpg without --allow-final.
Needs opencv: run with /workspace/venv-cv/bin/python."""
import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
W, H = 1080, 1920
SAFE = (110, 220, 970, 1540)
G = '/usr/share/fonts/truetype/sand-box/google/'
ANTON = G + 'Anton/Anton-Regular.ttf'
INK, TEAL = (22, 24, 28), (16, 112, 118)
STYLE = dict(font=ANTON, line1_px=200, line1_col=INK, line1_track=6, line2_px=104, line2_col=TEAL, line2_track=10,
             shadow=(0, 10, 22, 0.28), gap=0.12, max_w=SAFE[2] - SAFE[0] - 10)

def _obj_mask(a, thr=16):
    """object pixels = far from the local cream background (big median) or saturated."""
    import cv2
    g = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY); bg = cv2.medianBlur(cv2.resize(g, (W // 8, H // 8)), 31)
    bg = cv2.resize(bg, (W, H)); hsv = cv2.cvtColor(a, cv2.COLOR_RGB2HSV)
    m = ((np.abs(g.astype(int) - bg.astype(int)) > thr) | (hsv[..., 1] > 60)).astype(np.uint8) * 255
    return cv2.dilate(m, np.ones((9, 9), np.uint8))

def smooth_bg(a):
    """object-free smooth cream background of a frame (inpaint at 1/4 res, upsample, blur)."""
    import cv2
    m = cv2.dilate(_obj_mask(a, 12), np.ones((25, 25), np.uint8)); s = cv2.resize(a, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    p = cv2.inpaint(s, (cv2.resize(m, (W // 4, H // 4)) > 0).astype(np.uint8) * 255, 15, cv2.INPAINT_TELEA)
    return cv2.GaussianBlur(cv2.resize(p, (W, H), interpolation=cv2.INTER_CUBIC), (0, 0), 25).astype(np.float32)

def reframe(src, scale=0.70, top_fix=None, keep_top=()):
    """shrink the shot about bottom-centre; the margin is the frame's own smooth background edge-extended (so no seam),
    re-grained, with a feathered blend -> free headroom for the title. top_fix repairs an object cut by the original top edge."""
    import cv2
    a = np.asarray(Image.open(src).convert('RGB')); w, h = int(W * scale), int(H * scale); x0, y0 = (W - w) // 2, H - h
    bs = cv2.resize(smooth_bg(a), (w, h), interpolation=cv2.INTER_AREA)
    plate = cv2.copyMakeBorder(bs, y0, 0, x0, W - w - x0, cv2.BORDER_REPLICATE)
    plate = cv2.GaussianBlur(plate, (0, 0), 30)
    plate = plate + np.random.default_rng(7).normal(0, 2.0, (H, W, 1)).astype(np.float32)
    sm = np.asarray(Image.fromarray(a).resize((w, h), Image.LANCZOS)).astype(np.float32)
    f = 90; r = np.clip(np.minimum(np.arange(w), np.arange(w)[::-1]) / f, 0, 1); c = np.clip(np.minimum(np.arange(h), np.arange(h)[::-1]) / f, 0, 1)
    al = (r[None, :] * c[:, None])[..., None]
    for xa, xb in keep_top:   # objects cut by the original top edge stay fully opaque (no fade) in their columns
        xa, xb = int(xa * scale), int(xb * scale) + 1; al[:f, xa:xb] = 1.0
    out = plate.copy(); out[y0:, x0:x0 + w] = sm * al + plate[y0:, x0:x0 + w] * (1 - al)
    im = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    if top_fix: im = top_fix(im, scale, y0, lambda x: int(x0 + x * scale))
    return im, y0

def headline(im, line1, line2, top, st=STYLE):
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay); y = top; boxes = []
    for txt, px, col, tr in ((line1, st['line1_px'], st['line1_col'], st['line1_track']), (line2, st['line2_px'], st['line2_col'], st['line2_track'])):
        while True:
            f = ImageFont.truetype(st['font'], px); tw = sum(f.getlength(c) for c in txt) + tr * (len(txt) - 1)
            if tw <= st['max_w']: break
            px -= 4
        bb = d.textbbox((0, 0), txt, font=f); x = (W - tw) / 2
        for ch in txt: d.text((x, y - bb[1]), ch, font=f, fill=tuple(col) + (255,)); x += f.getlength(ch) + tr
        boxes.append(((W - tw) / 2, y, (W + tw) / 2, y + bb[3] - bb[1])); y += (bb[3] - bb[1]) + st['gap'] * px
    dx, dy, blur, op = st['shadow']
    sh = Image.new('RGBA', (W, H), (0, 0, 0, 0)); sh.putalpha(lay.split()[3].filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * op)))
    sh = sh.transform((W, H), Image.AFFINE, (1, 0, -dx, 0, 1, -dy))
    out = Image.alpha_composite(Image.alpha_composite(im.convert('RGBA'), sh), lay).convert('RGB')
    return out, (min(b[0] for b in boxes), boxes[0][1], max(b[2] for b in boxes), boxes[-1][3])

# ---------------------------------------------------------------- hs_003 (clicky pen), v3 exploded-parts frame
PEN = 'cache/pen/assembly_133f57bcaef6_2b69c310_93ea62_1080x1920/'
def pen_plunger_cap(im, scale, y0, X):
    """frame 0050 cuts the chrome plunger at y=0 (x 410..486). Extend it a little and add the rounded cap from frame 0026."""
    a = np.asarray(im).copy(); xl, xr = X(410), X(486) + 1
    ext = int(24 * scale / 0.68); strip = a[y0 + 4:y0 + 8, xl:xr].mean(0)
    for k in range(ext + 4): a[y0 - ext + k, xl:xr] = strip
    im = Image.fromarray(a)
    cap = Image.open(PEN + '0026.jpg').convert('RGB').crop((300, 16, 452, 96))   # cap rows; body width 142 px (305..447)
    cg = np.asarray(cap.convert('L')).astype(int); bgv = np.median(np.asarray(Image.open(PEN + '0026.jpg').convert('L'))[16:96, 520:600])
    m = Image.fromarray((np.clip((np.abs(cg - bgv) - 8) * 20, 0, 255)).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))
    k = (xr - xl) / 142.0; cw, ch = int(152 * k), int(80 * k)
    cap = ImageEnhance.Brightness(cap.resize((cw, ch), Image.LANCZOS)).enhance(0.96); m = m.resize((cw, ch), Image.LANCZOS)
    yb = y0 - ext; im.paste(cap, (xl - int(5 * k), yb - ch + int(4 * k)), m)
    return im

def _word_count(*parts):
    return sum(len((p or "").split()) for p in parts)


def secret_closeup(src, out, line1=None, line2=None, fill=0.82):
    """Crop the subject so it fills the frame. Text is optional and at most 3 words."""
    src, out = Path(src), Path(out)
    words = _word_count(line1, line2)
    if words > 3:
        raise SystemExit(f"secret thumb text is {words} words (max 3)")
    im = Image.open(src).convert("RGB")
    a = np.asarray(im)
    h, w = a.shape[:2]
    cream = np.array([230, 221, 204], dtype=np.int16)
    diff = np.abs(a.astype(np.int16) - cream).sum(axis=2)
    mask = diff > 48
    ys, xs = np.where(mask)
    if len(xs) < 20:
        crop = im
    else:
        x0, x1 = int(xs.min()), int(xs.max())
        y0, y1 = int(ys.min()), int(ys.max())
        bw, bh = max(1, x1 - x0), max(1, y1 - y0)
        target_h = int(round(bh / fill))
        target_w = int(round(target_h * 9 / 16))
        if target_w < bw:
            target_w = bw
            target_h = int(round(target_w * 16 / 9))
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        left = max(0, min(max(0, w - target_w), cx - target_w // 2))
        top = max(0, min(max(0, h - target_h), cy - target_h // 2))
        if target_w > w or target_h > h:
            crop = im
        else:
            crop = im.crop((left, top, min(w, left + target_w), min(h, top + target_h)))
    canvas = crop.resize((W, H), Image.LANCZOS)
    canvas = ImageEnhance.Contrast(canvas).enhance(1.06)
    tb = None
    if line1 or line2:
        canvas, tb = headline(canvas, (line1 or "").upper(), (line2 or "").upper(), top=220)
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out, quality=92, optimize=True)
    return str(out), tb


def build_hs_003(out='out/thumbs/hs_003_final.jpg'):
    im, y0 = reframe(PEN + '0050.jpg', 0.69, pen_plunger_cap, keep_top=[(405, 492)])
    im = ImageEnhance.Contrast(im).enhance(1.05)
    im, tb = headline(im, 'CLICKY PEN', 'HOW IT CLICKS', top=245)
    im.save(out, quality=92, optimize=True); return out, tb, y0

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--style", choices=("secret", "classic"), default="secret")
    ap.add_argument("--src", help="source still (required for secret)")
    ap.add_argument("--out", required=True, help="output jpg; *_final.jpg needs --allow-final")
    ap.add_argument("--line1", default="", help="optional Anton ink line")
    ap.add_argument("--line2", default="", help="optional teal subline")
    ap.add_argument("--allow-final", action="store_true", help="permit writing a *_final.jpg")
    args = ap.parse_args()
    out = Path(args.out)
    if out.name.endswith("_final.jpg") and not args.allow_final:
        raise SystemExit("refusing to write a *_final.jpg without --allow-final (owner approval required)")
    if args.style == "secret":
        if not args.src:
            raise SystemExit("--src is required for --style secret")
        path, tb = secret_closeup(args.src, out, args.line1 or None, args.line2 or None)
        print(path, "text_box", tb)
    elif args.src:
        im = Image.open(args.src).convert("RGB").resize((W, H), Image.LANCZOS)
        im, tb = headline(im, args.line1 or "CLICKY PEN", args.line2 or "HOW IT CLICKS", top=245)
        out.parent.mkdir(parents=True, exist_ok=True)
        im.save(out, quality=92, optimize=True)
        print(out, "text_box", [round(v) for v in tb])
    else:
        path, tb, y0 = build_hs_003(str(out))
        print(path, "text_box", [round(v) for v in tb], "scene_top", y0)
