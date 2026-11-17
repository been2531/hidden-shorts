#!/usr/bin/env python3
"""Recover the opening-real still from a rendered mp4.

`assets/real/*.jpg` is gitignored, so a fresh clone has the story but not the
photo.  The photo is only ever displayed inside the stage lens, so the lens
pixels of frame 0 can be inverse-mapped back into the 720x1280 photo canvas.
The burnt-in hook pill of the old render is inpainted (vertical interpolation
of the clean rows above/below), and the canvas outside the lens is filled by
edge mirroring (never displayed).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import av
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from flat2d import real_open  # noqa: E402
from flat2d.camera2d import plan_story_2d, LENS_CX, LENS_CY  # noqa: E402
from flat2d.render import load_style  # noqa: E402
from flat2d.scene import Scene  # noqa: E402

EP = sys.argv[1] if len(sys.argv) > 1 else "hs_104_exam_countermeasures"
STORY = ROOT / "stories" / f"{EP}.json"
MP4 = ROOT / "renders/2026-11-17" / f"{EP}.mp4"


def frame0(mp4):
    with av.open(str(mp4)) as c:
        for f in c.decode(video=0):
            return f.to_image()
    raise SystemExit("no frame")


def main():
    story = json.loads(STORY.read_text())
    op = story["opening_real"]
    media = ROOT / op["media"]
    print("episode", EP, "->", media)
    # placeholder with the right size so the plan can derive its pose
    W, H = 1080, 1920
    pw, ph = 720, 1280            # the 9:16 generation canvas these stills came from
    if not media.exists():
        media.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (pw, ph), (10, 10, 12)).save(media)
    scene = Scene(ROOT / story["asset"]["path"])
    plan = plan_story_2d(story, scene, W, H, 30, style=load_style())
    fr = plan["frames"][0]
    lens = fr["lens"]
    shot = np.asarray(frame0(MP4).convert("RGB"), np.float32)
    c = real_open.inverse_affine(op, pw, fr["pose"], W, H, scene.world[0])

    cx, cy, r = lens[0] * W, lens[1] * H, lens[2] * H
    r *= 0.995                      # stay inside the antialiased rim
    x0, x1 = int(max(0, cx - r)), min(W, int(cx + r) + 1)
    y0, y1 = int(max(0, cy - r)), min(H, int(cy + r) + 1)
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    inside = (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r
    sx = c[0] * xx + c[1] * yy + c[2]
    sy = c[3] * xx + c[4] * yy + c[5]
    px = np.clip(np.rint(sx).astype(int), 0, pw - 1)
    py = np.clip(np.rint(sy).astype(int), 0, ph - 1)

    acc = np.zeros((ph, pw, 3), np.float64)
    cnt = np.zeros((ph, pw), np.float64)
    m = inside
    np.add.at(acc, (py[m], px[m]), shot[y0:y1, x0:x1][m])
    np.add.at(cnt, (py[m], px[m]), 1)
    photo = np.zeros((ph, pw, 3), np.float32)
    got = cnt > 0
    photo[got] = (acc[got] / cnt[got][:, None]).astype(np.float32)

    # --- burnt-in hook pill -> photo space mask --------------------------
    # The pill's exact box comes from the label layout (same config the old
    # render used), so no threshold can mistake the dim classroom for it.
    from overlay_qc.config import OverlayConfig
    from overlay_qc.labels import plate_geometry
    cfg = OverlayConfig()
    title = story["hook"]["text"].upper()
    _pw_, phh, _tpx, _tw, _th, _pxp, _pyp = plate_geometry(title, W, cfg, title=True)
    tcy = float(story["hook"].get("slot_y", 0.135)) * H
    ya, yb = int(tcy - phh / 2) - 6, int(tcy + phh / 2) + 6
    lum = shot.mean(2)
    dark = np.zeros((H, W), bool)
    dark[max(0, ya):yb] = lum[max(0, ya):yb] < 60
    pm_img = Image.fromarray((dark * 255).astype(np.uint8), "L").filter(ImageFilter.MaxFilter(5))
    pill = np.asarray(pm_img) > 0
    pxs = np.rint(c[0] * xx + c[1] * yy + c[2]).astype(int)
    pys = np.rint(c[3] * xx + c[4] * yy + c[5]).astype(int)
    inpaint = np.zeros((ph, pw), bool)
    pil_here = pill[y0:y1, x0:x1]
    sel = inside & pil_here
    inpaint[pys[sel].clip(0, ph - 1), pxs[sel].clip(0, pw - 1)] = True
    inpaint = np.asarray(Image.fromarray((inpaint * 255).astype(np.uint8), "L")
                         .filter(ImageFilter.MaxFilter(9))) > 0
    ygrid = np.arange(ph)
    for x in range(pw):
        col = photo[:, x]
        bad = inpaint[:, x]
        if not bad.any():
            continue
        good = np.flatnonzero(~bad)
        if len(good) < 2:
            continue
        for ch in range(3):
            col[:, ch] = np.interp(ygrid, good, col[good, ch])
        photo[:, x] = col
    print(f"inpainted rows {ya}-{yb} -> {inpaint.sum()} photo px")

    # outside the lens: mirror-fill so the file is a complete 720x1280 photo
    holes = ~got
    if holes.any():
        img = Image.fromarray(np.clip(photo, 0, 255).astype(np.uint8))
        arr = np.asarray(img).copy()
        filled = got.copy()
        for _ in range(400):
            if filled.all():
                break
            grow = np.zeros_like(filled)
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                src = np.roll(arr, (dy, dx), (0, 1))
                srcf = np.roll(filled, (dy, dx), (0, 1))
                take = (~filled) & srcf
                arr[take] = src[take]
                grow |= take
            filled |= grow
        photo = arr.astype(np.float32)

    Image.fromarray(np.clip(photo, 0, 255).astype(np.uint8)).save(media, quality=95)
    print("wrote", media, media.stat().st_size)


if __name__ == "__main__":
    main()
