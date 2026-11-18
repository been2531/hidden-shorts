"""The 2D cross-section half of a hybrid episode.

An existing 2D story (its ``parts.json``, beats and animated tracks) is the
asset: this module takes ONE window of it, retimes that window to the
narration's measured duration, and renders the frames in the locked HS Signal
look with its label plates burnt in.  Nothing is redrawn, so a hybrid episode
inherits every module of the 2D episode it borrows from.

    story = build(src_story, window=(3.0, 10.2), duration=9.4, drop=("hook",))
    info  = render(story, parts_json, out_dir, 1080, 1920, caption_band=[...])
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from ..retime import remap

ROOT = Path(__file__).resolve().parents[2]


def _scale_keys(keys, t0, scale):
    return [[round((k[0] - t0) * scale, 4)] + list(k[1:]) for k in keys]


def build(src: dict, window: tuple[float, float], duration: float, drop=("hook",), labels=None,
          keep_audio=False, fill: float | None = None) -> dict:
    """Retimed copy of ``src`` covering ``window`` seconds, lasting ``duration``.

    ``fill`` (0.50-0.80) re-frames every beat tighter for the hybrid insert: the
    2D window here is a shorter, phone-first insert than a whole 2D episode, so
    the subject should read at a glance. The brand's clear-bottom rule still
    applies (camera2d lifts the framing instead of letting it cross the band)."""
    t0, t1 = float(window[0]), float(window[1])
    if t1 <= t0:
        raise ValueError(f"cutaway window must be forward: {window}")
    scale = float(duration) / (t1 - t0)
    st = copy.deepcopy(src)
    st.pop("opening_real", None)          # no photo peel: the stock layer precedes it
    if "hook" in drop:
        st.pop("hook", None)
    st["mode"] = "2d"
    st["duration_s"] = round(float(duration), 3)
    st["hybrid_source"] = {"story": src.get("id"), "window": [t0, t1], "scale": round(scale, 4)}

    beats = []
    for b in st.get("beats") or []:
        a, e = float(b["t"][0]), float(b["t"][1])
        if b.get("id") in drop:
            continue
        if e <= t0 or a >= t1:
            continue
        nb = copy.deepcopy(b)
        nb["t"] = [round(max(0.0, (a - t0) * scale), 3), round(min(duration, (e - t0) * scale), 3)]
        if fill is not None:
            nb.setdefault("params", {})["fill_aim"] = float(fill)
        if labels and b.get("id") in labels:
            txt = labels[b["id"]]
            if txt is None:
                nb.pop("label", None)
            else:
                nb["label"] = {**(nb.get("label") or {}), "text": txt}
        beats.append(nb)
    if not beats:
        raise ValueError(f"no beats inside cutaway window {window}")
    beats[0]["t"][0] = 0.0
    beats[-1]["t"][1] = round(float(duration), 3)
    for a, b in zip(beats, beats[1:]):                 # keep the beat chain contiguous
        b["t"][0] = a["t"][1]
    st["beats"] = beats

    st["tracks"] = {k: _scale_keys(v, t0, scale) for k, v in (st.get("tracks") or {}).items()}
    pings = []
    for p in st.get("pings") or []:
        if t0 <= float(p.get("t", -1)) <= t1:
            q = copy.deepcopy(p)
            q["t"] = round((float(p["t"]) - t0) * scale, 3)
            pings.append(q)
    st["pings"] = pings
    pr = st.get("principle") or {}
    for k in ("payoff_t", "hook_event_t"):
        if pr.get(k) is not None:
            pr[k] = round(max(0.0, (float(pr[k]) - t0) * scale), 3)
    if isinstance(pr.get("glow_t"), (list, tuple)):
        pr["glow_t"] = [round(max(0.0, (float(g) - t0) * scale), 3) for g in pr["glow_t"]]
    if not keep_audio:
        st.pop("audio", None)
    return st


def render(story: dict, parts_json: Path | str, out_dir: Path | str, W: int, H: int, caption_band=None,
           ss: int | None = None, line_scale: float = None, log=print) -> dict:
    """Render the cutaway frames (JPEG) with label plates burnt in."""
    from flat2d.camera2d import plan_story_2d
    from flat2d.render import load_style, render_frames
    from flat2d.scene import Scene
    from overlay_qc import labels as LB
    from tools.story_2d import build_labels_2d, episode_param, overlay_cfg

    out_dir = Path(out_dir)
    frames_dir = out_dir / "cutaway_frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    story = copy.deepcopy(story)
    fmt = episode_param(story, "supersample", 2 if W >= 1080 else 3)
    ss = int(ss if ss is not None else fmt)
    line_scale = float(line_scale if line_scale is not None else episode_param(story, "line_scale", 1.0))
    style = load_style(ROOT / story["style"] if story.get("style") else None)
    scene = Scene(Path(parts_json) if Path(parts_json).is_absolute() else ROOT / parts_json)
    fps = int(story.get("fps", 30))
    plan = plan_story_2d(story, scene, W, H, fps, style=style)
    (out_dir / "cutaway_plan.json").write_text(json.dumps(plan))
    oc = overlay_cfg(style)
    band = [float(v) for v in (caption_band or [])]
    band_box = None
    if len(band) == 2:                       # (y0, y1): the whole caption band, plus its scrim margin
        band_box = [0.0, max(0.0, (band[0] - 0.09)) * H, float(W), min(1.0, band[1] + 0.03) * H]
    elif len(band) == 4:
        band_box = [band[0] * W, band[1] * H, band[2] * W, band[3] * H]
    lays, recs = build_labels_2d(story, plan, W, H, oc, style, scene=scene,
                                 extra_reserved=[band_box] if band_box else ())
    r = render_frames(scene, style, plan, frames_dir, ss=ss, line_scale=line_scale, pings=story.get("pings"))
    plates = {lay["id"]: LB.render_plate(lay, W, oc) for lay in lays}
    from PIL import Image
    n = plan["n"]
    for i in range(n):
        fp = frames_dir / f"{i + 1:04d}.jpg"
        im = Image.open(fp).convert("RGB")
        LB.composite(im, i, fps, lays, recs, plates, oc, W, H).save(fp, quality=95, subsampling=0)
    log(f"  cutaway: {n} frames @{W}x{H} ss={ss}, {len(lays)} labels, "
        f"{r.get('wall_s')}s ({r.get('s_per_frame')} s/frame)")
    return {"frames_dir": str(frames_dir), "n": n, "fps": fps, "labels": [
        {k: v for k, v in l.items() if k in ("id", "text", "t0", "t1", "box", "inside")} for l in lays],
        "render": {k: v for k, v in r.items() if k != "aa"}, "plan_path": str(out_dir / "cutaway_plan.json"),
        "story": story, "band_box": band_box, "ss": ss}
