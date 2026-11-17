"""Module 3a - labels: 1 label per screen, 1-2 words, lifetime-locked slots.

A label = {id, text, t0, t1, anchor: [(x, y) | None per frame], avoid:
[[x0, y0, x1, y1] | None per frame]} in frame pixels. layout() picks ONE
plate position for the label's whole life (TEXT_LOCK) from the slot list:
inside the safe margins, above the bottom-empty band, width <= 0.88 W, and
not overlapping any avoid box during its life. The leader tip follows the
anchor and is edge-clamped. Drawing is supersampled so pans/zooms move the
tip by sub-pixel amounts instead of 1-px steps.
"""
from __future__ import annotations

import math
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from flat2d.ink import ink_cover

from .config import OverlayConfig


@lru_cache(maxsize=16)
def font(px: int, cands: tuple) -> ImageFont.FreeTypeFont:
    for path, var in cands:
        try:
            f = ImageFont.truetype(path, px)
            if var:
                try:
                    f.set_variation_by_name(var)
                except Exception:
                    pass
            return f
        except OSError:
            continue
    return ImageFont.load_default()


def text_size(text, f):
    l, t, r, b = f.getbbox(text)
    return r - l, b - t, l, t


def plate_geometry(text, W, cfg: OverlayConfig, title=False):
    """(plate_w, plate_h, font_px, text_w, text_h, pad_x, pad_y) - width clamped to max_width*W."""
    px = (cfg.title_px_at_1080 if title else cfg.font_px_at_1080) * W / 1080.0
    while True:
        f = font(int(round(px)), cfg.font_candidates)
        tw, th, _, _ = text_size(text, f)
        pad_x, pad_y = cfg.pad_x_em * px, cfg.pad_y_em * px
        pw, ph = tw + 2 * pad_x, max(th, px * 0.74) + 2 * pad_y
        if pw <= cfg.max_width * W or px < 12:
            return pw, ph, int(round(px)), tw, th, pad_x, pad_y
        px *= 0.94


def _inside(box, W, H, cfg):
    x0, y0, x1, y1 = box
    return (x0 >= cfg.side_margin * W and x1 <= (1 - cfg.side_margin) * W and
            y0 >= cfg.top_margin * H and y1 <= (1 - cfg.bottom_empty) * H)


def _overlap(a, b):
    if not a or not b:
        return 0.0
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return max(0.0, w) * max(0.0, h)


def clamp_point(x, y, W, H, cfg, r=0.0):
    """Edge clamp for leader tips / markers (never under the bottom band)."""
    x = min(max(x, cfg.side_margin * W * 0.5 + r), W - cfg.side_margin * W * 0.5 - r)
    y = min(max(y, cfg.top_margin * H * 0.5 + r), (1 - cfg.bottom_empty) * H - r)
    return x, y


def layout(label: dict, W: int, H: int, cfg: OverlayConfig, fps: int, reserved=()):
    """Fix the plate box for the label's lifetime. Returns layout dict."""
    pw, ph, px, tw, th, pad_x, pad_y = plate_geometry(label["text"], W, cfg, label.get("title", False))
    f0, f1 = int(round(label["t0"] * fps)), int(round(label["t1"] * fps))

    def _boxes(v):
        """A frame entry may be one box or several (drawing ink + focus box)."""
        if not v:
            return []
        return [b for b in v if b] if isinstance(v[0], (list, tuple)) else [v]

    avoid = [b for fr_ in (label.get("avoid") or [])[f0:f1] for b in _boxes(fr_)]
    anchors = [a for a in (label.get("anchor") or [])[f0:f1] if a]
    ax = sum(a[0] for a in anchors) / len(anchors) if anchors else W / 2
    ay = sum(a[1] for a in anchors) / len(anchors) if anchors else H / 2
    # union-coverage of the drawing per frame (sampled): summing per-part boxes
    # double counts and a single long tube's bbox would veto every slot, so
    # the layout scores slots with the same metric the gate uses
    ink = label.get("ink") or []
    ink_frames = [i for i in range(f0, min(f1, len(ink))) if ink[i]][::3] or \
                 [i for i in range(f0, min(f1, len(ink)))]

    def ink_cost(box):
        if not ink_frames:
            return 0.0
        return max(ink_cover(box, ink[i], W, H, grid=60) for i in ink_frames)

    cands = []
    slots = list(label.get("slots") or cfg.slots)
    for si, (sx, sy) in enumerate(slots):
        cx, cy = sx * W, sy * H
        box = [cx - pw / 2, cy - ph / 2, cx + pw / 2, cy + ph / 2]
        # clamp into the safe area (keeps the slot's side)
        dx = max(0, cfg.side_margin * W - box[0]) - max(0, box[2] - (1 - cfg.side_margin) * W)
        dy = max(0, cfg.top_margin * H - box[1]) - max(0, box[3] - (1 - cfg.bottom_empty) * H)
        box = [box[0] + dx, box[1] + dy, box[2] + dx, box[3] + dy]
        ov = sum(_overlap(box, b) for b in avoid) + sum(_overlap(box, r) for r in reserved)
        dist = math.hypot((box[0] + box[2]) / 2 - ax, (box[1] + box[3]) / 2 - ay)
        cands.append({"slot": si, "box": box, "overlap": ov, "ink": ink_cost(box), "dist": dist,
                      "inside": _inside(box, W, H, cfg)})
    forced = label.get("slot")
    if forced is not None and 0 <= int(forced) < len(cands):
        pick = cands[int(forced)]
    else:
        ok = [c for c in cands if c["inside"] and c["overlap"] <= 0] or [c for c in cands if c["inside"]] or cands
        # least drawing under the plate first, then the nearest free slot that
        # still leaves a visible leader (>= 6% W)
        pick = min(ok, key=lambda c: (round(c["ink"] * 20), c["overlap"],
                                      c["dist"] if c["dist"] > 0.06 * W else 1e9 + c["dist"]))
    return {"id": label.get("id"), "text": label["text"], "title": bool(label.get("title")),
            "t0": label["t0"], "t1": label["t1"], "f0": f0, "f1": f1,
            "box": [round(v, 3) for v in pick["box"]], "slot": pick["slot"], "font_px": px,
            "text_w": tw, "text_h": th, "pad_x": pad_x, "pad_y": pad_y,
            "overlap": pick["overlap"], "ink": pick.get("ink", 0.0), "inside": pick["inside"], "candidates": len(cands)}


def alpha_at(lay, t, cfg):
    if t < lay["t0"] or t >= lay["t1"]:
        return 0.0
    # A label that opens the video (hook sentence at 0.0 s) is on from frame 0.
    fade_in = 1.0 if lay["t0"] <= 0 else (t - lay["t0"]) / cfg.fade_s
    a = min(1.0, fade_in, (lay["t1"] - t) / cfg.fade_s)
    return max(0.0, a)


def render_plate(lay, W, cfg: OverlayConfig) -> tuple[Image.Image, tuple[int, int]]:
    """Pill + 2-step soft shadow + text, once per label (the plate never moves)."""
    ss = cfg.supersample
    x0, y0, x1, y1 = lay["box"]
    margin = int(cfg.shadow_steps[-1][2] * W * 3 + cfg.shadow_steps[-1][1] * W + 4)
    ox, oy = math.floor(x0) - margin, math.floor(y0) - margin
    w, h = math.ceil(x1) + margin - ox, math.ceil(y1) + margin - oy
    img = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    rect = [(x0 - ox) * ss, (y0 - oy) * ss, (x1 - ox) * ss, (y1 - oy) * ss]
    rad = (y1 - y0) / 2 * ss
    for dx, dy, blur, a in cfg.shadow_steps:
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([rect[0] + dx * W * ss, rect[1] + dy * W * ss,
                                              rect[2] + dx * W * ss, rect[3] + dy * W * ss],
                                             radius=rad, fill=(0, 0, 0, int(255 * a)))
        sh = sh.filter(ImageFilter.GaussianBlur(blur * W * ss))
        img = Image.alpha_composite(img, sh)
    pl = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(pl).rounded_rectangle(rect, radius=rad, fill=cfg.plate_rgba)
    img = Image.alpha_composite(img, pl)
    f = font(lay["font_px"] * ss, cfg.font_candidates)
    tw, th, l, t = text_size(lay["text"], f)
    cx, cy = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
    ImageDraw.Draw(img).text((cx - tw / 2 - l, cy - th / 2 - t), lay["text"], font=f, fill=cfg.text_rgb + (255,))
    return img.resize((w, h), Image.LANCZOS), (ox, oy)


def leader_points(lay, tip):
    """Start on the plate edge nearest the tip (plate centre -> tip ray)."""
    x0, y0, x1, y1 = lay["box"]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    dx, dy = tip[0] - cx, tip[1] - cy
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return (cx, cy), tip
    sx = (x1 - x0) / 2 / abs(dx) if abs(dx) > 1e-6 else 1e9
    sy = (y1 - y0) / 2 / abs(dy) if abs(dy) > 1e-6 else 1e9
    s = min(sx, sy)
    return (cx + dx * s, cy + dy * s), tip


def render_leader(lay, tip, W, H, cfg: OverlayConfig) -> tuple[Image.Image, tuple[int, int]] | None:
    """3-layer high-contrast leader + marker, supersampled at float coords."""
    if tip is None:
        return None
    ss, k = cfg.supersample, W / 1080.0
    (sx, sy), (tx, ty) = leader_points(lay, tip)
    widths = [w * k for w in cfg.leader_px_at_1080]
    radii = [r * k for r in cfg.marker_px_at_1080]
    pad = max(radii) + max(widths) + 3
    ox, oy = math.floor(min(sx, tx) - pad), math.floor(min(sy, ty) - pad)
    w, h = math.ceil(max(sx, tx) + pad) - ox, math.ceil(max(sy, ty) + pad) - oy
    img = Image.new("RGBA", (max(1, w) * ss, max(1, h) * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    p0 = ((sx - ox) * ss, (sy - oy) * ss)
    p1 = ((tx - ox) * ss, (ty - oy) * ss)
    cols = [cfg.dark_rgb + (225,), (255, 255, 255, 255), cfg.accent_rgb + (255,)]
    for wd, c in zip(widths, cols):
        d.line([p0, p1], fill=c, width=max(1, int(round(wd * ss))))
        for p in (p0, p1):  # round caps
            r = wd * ss / 2
            d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=c)
    for r, c in zip(radii, cols):
        rr = r * ss
        d.ellipse([p1[0] - rr, p1[1] - rr, p1[0] + rr, p1[1] + rr], fill=c)
    return img.resize((max(1, w), max(1, h)), Image.LANCZOS), (ox, oy)


def frame_records(lays, n, fps, W, H, cfg, anchors, ink=None):
    """Per-frame record of what is on screen (for QC), tips edge-clamped.

    ink: optional per-frame list of normalised drawing boxes (see
    flat2d.ink) so the gate can prove no plate sits on the drawing."""
    rec = []
    for i in range(n):
        t = i / fps
        row = []
        for lay in lays:
            a = alpha_at(lay, t, cfg)
            if a <= 0:
                continue
            raw = (anchors.get(lay["id"]) or [None] * n)[i] if not lay["title"] else None
            tip = clamp_point(raw[0], raw[1], W, H, cfg, max(cfg.marker_px_at_1080) * W / 1080) if raw else None
            row.append({"id": lay["id"], "title": lay["title"], "box": lay["box"], "alpha": round(a, 3),
                        "tip": None if tip is None else [round(tip[0], 3), round(tip[1], 3)],
                        "tip_raw": raw})
        rec.append(row)
    if ink is not None:
        for i, row in enumerate(rec):
            for r in row:
                r["ink"] = ink[i] if i < len(ink) else []
    return rec


def composite(frame: Image.Image, i, fps, lays, recs, plates, cfg, W, H) -> Image.Image:
    base = frame.convert("RGBA")
    for r in recs[i]:
        lay = next(l for l in lays if l["id"] == r["id"])
        a = r["alpha"]
        layers = []
        if r["tip"] is not None:
            ld = render_leader(lay, r["tip"], W, H, cfg)
            if ld:
                layers.append(ld)
        layers.append(plates[lay["id"]])
        for img, (ox, oy) in layers:
            if a < 1:
                img = img.copy()
                img.putalpha(img.getchannel("A").point(lambda v: int(v * a)))
            _paste_clip(base, img, ox, oy)
    return base.convert("RGB")


def _paste_clip(base, img, ox, oy):
    cx, cy = max(0, -ox), max(0, -oy)
    ex = min(img.width, base.width - ox)
    ey = min(img.height, base.height - oy)
    if ex <= cx or ey <= cy:
        return
    img = img.crop((cx, cy, ex, ey))
    base.alpha_composite(img, (ox + cx, oy + cy))
