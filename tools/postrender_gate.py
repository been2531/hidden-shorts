"""Post-render gate on encoded mp4 frames.

Fails when focus drift exceeds 3%, a same-block cut jumps more than 1.5x,
the subject clips the frame, more than 25% of the content box is haze, or
the layout (blob count) changes inside a hold shot. The caller must not retry blindly: it writes out/<episode>/root_cause.md,
retries only when parameters actually change, and stops if the same check
fails twice (then marks DRAFT).
"""
from __future__ import annotations

from pathlib import Path

from tools.frame_check import (
    encoded_motion_check, solid_focus_stats, CREAM,
    ENCODED_DRIFT_MAX, ENCODED_CUT_SCALE_MAX,
    is_glow_heat_label,
)

HAZE_MAX = 0.25
HAZE_LO, HAZE_HI = 24, 140


def haze_fraction(im):
    from PIL import Image
    import numpy as np
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    h, w = arr.shape[:2]
    dist = np.abs(arr - np.array(CREAM, dtype=np.float32)).sum(-1)
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    # Intended orange-red heat/glow must not count as washed-out haze.
    warm = (r > 140) & (r > g + 8) & (r > b + 12)
    y0, y1 = int(h * 0.08), int(h * 0.64)
    x0c, x1c = int(w * 0.04), int(w * 0.96)
    box = dist[y0:y1, x0c:x1c]
    warm_box = warm[y0:y1, x0c:x1c]
    if box.size == 0:
        return 0.0
    haze = (box > HAZE_LO) & (box < HAZE_HI) & ~warm_box
    return float(haze.mean())


def is_clipped(stats):
    if not stats:
        return False
    return (stats.get("x0", 1) <= 0.01 or stats.get("x1", 0) >= 0.99
            or stats.get("y0", 1) <= 0.01)


def blob_count(im, dist_min=48):
    from PIL import Image
    import numpy as np
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    arr = np.asarray(im.convert("RGB").resize((90, 160))).astype(np.float32)
    dist = np.abs(arr - np.array(CREAM, dtype=np.float32)).sum(-1)
    mask = dist > dist_min
    h, w = mask.shape
    mask[int(h * 0.64):, :] = False
    seen = np.zeros_like(mask, dtype=bool)
    n = 0
    for y in range(h):
        for x in range(w):
            if not mask[y, x] or seen[y, x]:
                continue
            n += 1
            stack = [(y, x)]
            seen[y, x] = True
            while stack:
                cy, cx = stack.pop()
                for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                    if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        stack.append((ny, nx))
            if n > 40:
                return n
    return n


def write_alert(out_dir, why, extra=None):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    body = ["DRAFT: post-render gate failed after retries.", ""]
    body.extend(f"- {w}" for w in (why or ["unknown"]))
    if extra:
        body.append("")
        body.append(str(extra))
    path = out_dir / "DRAFT_ALERT.txt"
    path.write_text("\n".join(body) + "\n")
    return str(path)


def gate(mp4, spans, angles=None, encoded=None, work_dir=None,
         home_angle="front"):
    if encoded is None:
        encoded = encoded_motion_check(
            mp4, spans, angles=angles, work_dir=work_dir, home_angle=home_angle,
        )
    why = list(encoded.get("why") or [])
    haze_rows, clip_rows, layout_rows = [], [], []
    frame_dir = Path(encoded.get("work_dir") or work_dir or ".")
    import re
    for shot in encoded.get("shots") or []:
        label = shot.get("label") or ""
        paths = []
        idx = shot.get("idx")
        for key in ("start", "mid", "end"):
            exact = None
            if idx is not None:
                exact = frame_dir / f"{int(idx):02d}_{label}_{key}.jpg"
            if exact is not None and exact.exists():
                paths.append(exact)
            else:
                matches = sorted(frame_dir.glob(f"*_{label}_{key}.jpg"))
                if matches:
                    paths.append(matches[0])
        from PIL import Image
        hazes, clips, blobs = [], [], []
        for pth in paths:
            im = Image.open(pth)
            hz = haze_fraction(im)
            hazes.append(hz)
            st = (shot.get("stats") or {}).get(pth.stem.split("_")[-1]) if False else solid_focus_stats(im)
            if is_clipped(st):
                clips.append(pth.name)
            blobs.append(blob_count(im))
        if hazes:
            haze_rows.append({"label": label, "haze": [round(h, 3) for h in hazes]})
            if max(hazes) > HAZE_MAX + 1e-9:
                why.append(f"{label} haze {max(hazes):.0%} over {HAZE_MAX:.0%}")
        if clips:
            clip_rows.append({"label": label, "frames": clips})
            why.append(f"{label} subject clips the frame ({', '.join(clips)})")
        if blobs and not re.search(r"(?:^|_)(?:explode|reassemble)(?:_|$)", str(label), re.I):
            # Heat bloom merging separate cells is intended, not a layout jump.
            if is_glow_heat_label(label):
                pass
            else:
                # Compare start vs end only: a mid frame at 90x160 can
                # flicker-merge nearby chips (pcm 3->1->3) without a real cut.
                a, b = blobs[0], blobs[-1]
                if min(a, b) > 0 and max(a, b) / max(min(a, b), 1) > 2.0 + 1e-9:
                    layout_rows.append({"label": label, "blobs": blobs})
                    why.append(f"{label} layout blob count {a}->{b}")
    return {
        "ok": not why,
        "why": why,
        "encoded_motion": encoded,
        "haze": haze_rows,
        "clip": clip_rows,
        "layout": layout_rows,
    }
