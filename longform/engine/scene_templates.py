#!/usr/bin/env python3
"""scene_templates - the seven reusable long-form devices, parameterised by spec.

The v2 film hard-coded one episode's numbers into nine scene classes (43 KB, a
`v2_*` file per stage).  This module keeps the seven devices and takes every
number, name, place and time from the episode spec, so a different episode is a
different JSON file - not a different Python film:

  opening_footage        licensed footage (or photograph + camera move) + 3-step title
  globe_ranking          a zoomed Earth (no edge gutter) + a ranking + an emphasis figure
  satellite_city         Esri imagery + OSM roads drawn progressively + sequential pins
  satellite_metric_card  satellite ground (never a flat fill) + plates + counters + a badge
  globe_dual_chart       a zoomed Earth + two time-series panels + backplates
  fullbleed_timeseries   a textured full-bleed series + year markers + a moving cursor
  closing_statement      a dimmed Earth + two/three-line beats timed to the voice

Each scene owns `prepare()` (the expensive plate, built once and cached) and
`frame(t, dur, rec)`.  `rec` collects every drawn text box with the ground
measured under its glyphs, which is what `qc_longform` gates.

    python -m engine.scene_templates build/v3/plan.json --stills 31.8 55 84
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import engine  # noqa: F401  (path bootstrap)
import lf_globe as G
import lf_sat as SAT
import lf_tokens as LT
import stock_media as SM
from engine import motion_layers as ML
from engine import typography as vt

HERE = Path(__file__).resolve().parent.parent
CACHE = HERE / "cache" / "v3"
FIELD_CACHE = HERE / "cache" / "v2f"
W, H = LT.W, LT.H

GOLD, WHITE, SUB = vt.GOLD, vt.WHITE, vt.SUB
ORANGE = vt.ORANGE
DISPLAY_Y = 872
SUB_Y = 936
SOURCE_Y = 978
CREDIT_Y = 1006
SH_DISPLAY = ((2.0, 2.5, 0.40), (6.0, 12.0, 0.28))
PALETTE = {"gold": GOLD, "white": WHITE, "orange": ORANGE, "sub": SUB,
           "ink": (238, 242, 248)}


def color_of(v, default=WHITE):
    """A spec colour: a name from the film's palette, or an [r, g, b] list."""
    if v is None:
        return tuple(default)
    if isinstance(v, str):
        return PALETTE.get(v, tuple(default))
    return tuple(v)


# ---------------------------------------------------------------- ground art ---
def field_flat(grid=True, lift=(22, 34, 48)) -> np.ndarray:
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    base = np.zeros((H, W, 3), np.float32) + np.array((10, 15, 22), np.float32)
    r = np.sqrt(((xx - W * 0.52) / (W * 0.70)) ** 2 + ((yy - H * 0.44) / (H * 0.85)) ** 2)
    k = np.clip(1.0 - r, 0, 1)[:, :, None] ** 1.7
    base += k * np.array(lift, np.float32)
    if grid:
        g = ((xx % 192 < 1.2) | (yy % 192 < 1.2)).astype(np.float32)
        g = cv2.GaussianBlur(g, (0, 0), 0.8)
        base += g[:, :, None] * (255 * 0.038) * (0.35 + 0.65 * k)
    return np.clip(base, 0, 255)


_FIELDS: dict = {}


def field_bake(grid=True) -> Image.Image:
    key = "grid" if grid else "bare"
    if key in _FIELDS:
        return _FIELDS[key]
    FIELD_CACHE.mkdir(parents=True, exist_ok=True)
    p = FIELD_CACHE / ("field_flat.png" if grid else "field_bare.png")
    if not p.is_file():
        Image.fromarray(field_flat(grid).astype(np.uint8)).save(p)
    _FIELDS[key] = Image.open(p).convert("RGB")
    return _FIELDS[key]


def load_globe(key: str, *, lon, lat, r, zoom=6, grade=None, blur=6.0) -> Image.Image:
    """A cached Earth plate at 2x page size (no network on a re-render)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / f"globe_{key}.png"
    if not p.is_file():
        g = G.render(lon, lat, r, zoom=zoom, size=(W * 2, H * 2),
                     grade=grade or dict(gain=0.94, gamma=1.02, sat=0.68), shade=0.38)
        if blur:
            g = g.filter(ImageFilter.GaussianBlur(blur))
        g.save(p)
    return Image.open(p).convert("RGB")


def sat_plate(name, center, z, *, angle=0.0, tone=None, margin=1.55, blur=0.0):
    sp = SAT.SatPlate(name, center, z, angle=angle, tone_kw=tone or {}, margin=margin)
    img = sp.build()
    if blur:
        CACHE.mkdir(parents=True, exist_ok=True)
        p = CACHE / f"sat_{name}_b{blur:g}.png"
        if not p.is_file():
            img.filter(ImageFilter.GaussianBlur(blur)).save(p)
        img = Image.open(p).convert("RGB")
    return sp, img


def photo_plate(params: dict) -> tuple[Image.Image, str]:
    """A licensed still: an explicit cache file, or a Commons query (cached)."""
    if params.get("file"):
        p = Path(params["file"])
        if not p.is_absolute():
            p = HERE / p
        credit = ""
        c = p.with_suffix(".credit.txt")
        if c.is_file():
            credit = c.read_text().strip()
        return Image.open(p).convert("RGB"), credit
    hit = SM.try_pick(params["query"], prefer=params.get("prefer", ""))
    if hit is None:
        raise RuntimeError(f"no licensable still for {params['query']!r}")
    return SM.plate(SM.fetch(hit), zoom=params.get("zoom", 1.0),
                    cx=params.get("cx", 0.5), cy=params.get("cy", 0.5),
                    grade=params.get("grade", "night")), SM.credit(hit)


# ------------------------------------------------------------------- base ---
class Scene:
    template = ""

    def __init__(self, plan: dict, cut: dict):
        self.plan = plan
        self.cut = cut
        self.key = cut["scene"]
        self.p = cut.get("params") or {}
        self.t0 = float(cut.get("t0", 0.0))
        self.t1 = float(cut.get("t1", plan.get("duration", 90.0)))
        self.story = plan.get("story") or {}
        self.cues = (self.story.get("cues") or {}).get(self.key) or {}
        self.prepared = False
        self.bg = None
        self.sp = None
        self.mult = None
        self.credit_line = ""

    # -- timing --------------------------------------------------------------
    def cue(self, name: str, default: float) -> float:
        return float(self.cues.get(name, default))

    def ct(self, name: str, default: float) -> float:
        """Cue in scene-relative seconds."""
        return self.cue(name, self.t0 + default) - self.t0

    # -- background ----------------------------------------------------------
    def build_background(self) -> None:
        b = self.p.get("background") or {"mode": "field"}
        mode = b.get("mode", "field")
        if mode == "globe":
            if b.get("file"):
                fp = Path(b["file"])
                self.bg = Image.open(fp if fp.is_absolute() else HERE / fp).convert("RGB")
            else:
                self.bg = load_globe(b.get("key", "main"), lon=b.get("lon", -27.0),
                                     lat=b.get("lat", 6.0), r=b.get("r", 2600),
                                     zoom=b.get("zoom", 6), grade=b.get("grade"),
                                     blur=b.get("blur", 5.0))
        elif mode == "satellite":
            self.sp, self.bg = sat_plate(b["name"], tuple(b["center"]), b["z"],
                                         angle=b.get("angle", 0.0),
                                         tone=b.get("tone"), margin=b.get("margin", 1.55),
                                         blur=b.get("blur", 0.0))
        elif mode == "photo":
            self.bg, self.credit_line = photo_plate(b)
        elif mode == "field":
            self.bg = field_bake(b.get("grid", True))
        elif mode == "clip":
            clip = self.get_clip(b)
            self.bg = clip.frame(0.0)
        else:
            raise ValueError(f"unknown background mode {mode!r}")

    def get_clip(self, b: dict):
        from engine.stock_media import Clip, clip_credit, fetch_video, try_pick_video
        if getattr(self, "clip", None) is None:
            if b.get("file"):
                path = Path(b["file"])
                if not path.is_absolute():
                    path = HERE / path
            else:
                hit = try_pick_video(b["query"], prefer=b.get("prefer", ""))
                if hit is None:
                    return None
                path = fetch_video(hit)
                self.credit_line = clip_credit(hit)
            self.clip = Clip(path, start=b.get("start", 0.0),
                             seconds=b.get("seconds", 8.0), fps=int(self.plan.get("fps", 30)))
        return self.clip

    def camera(self, t: float, dur: float):
        c = self.p.get("camera") or {}
        u = ML.ease(t / max(1e-6, dur)) if c.get("ease", True) else min(1.0, t / max(1e-6, dur))
        z = c.get("z", [1.03, 1.07])
        cx = c.get("cx", [0.5, 0.5])
        cy = c.get("cy", [0.5, 0.5])
        return (z[0] + (z[1] - z[0]) * u, cx[0] + (cx[1] - cx[0]) * u,
                cy[0] + (cy[1] - cy[0]) * u)

    def ground(self, t: float, dur: float) -> Image.Image:
        z, cx, cy = self.camera(t, dur)
        arr = ML.crop_zoom(self.bg, z, cx, cy)
        if self.mult is not None:
            arr = ML.apply_mult(arr, self.mult)
        return Image.fromarray(arr)

    # -- type ----------------------------------------------------------------
    def source(self, img, text, y=SOURCE_Y, rec=None):
        if text:
            vt.put(img, text, (96, y), size=15, color=(196, 204, 214), weight="500",
                   track=0.13, alpha=0.92, shadow=vt.SH_TIGHT, tag="source", rec=rec)

    def credit(self, img, text, y=CREDIT_Y, rec=None, anchor="ls", x=96):
        if text:
            vt.put(img, text, (x, y), size=14, color=(184, 192, 204), weight="400",
                   track=0.10, alpha=0.88, shadow=vt.SH_TIGHT, tag="credit", rec=rec,
                   anchor=anchor)

    def eyebrow(self, img, text, y=130, alpha=1.0, rec=None, color=(206, 214, 222),
                size=27, x=96):
        if text:
            vt.put(img, text, (x, y), size=size, color=color, weight="500", track=0.18,
                   alpha=alpha, tag="eyebrow", rec=rec)

    def display(self, img, text, y=DISPLAY_Y, alpha=1.0, rec=None, size=132, x=92,
                color=WHITE, anchor="ls"):
        if text:
            vt.put(img, text, (x, y), size=size, color=color, weight="800", track=-0.022,
                   stroke=0.8, alpha=alpha, anchor=anchor, shadow=SH_DISPLAY,
                   tag="display", rec=rec)

    def sub(self, img, text, y=SUB_Y, alpha=1.0, rec=None):
        if text:
            vt.put(img, text, (96, y), size=32, color=(232, 236, 242), weight="500",
                   alpha=alpha, tag="sub", rec=rec)

    def prepare(self) -> None:
        if self.prepared:
            return
        self.build_background()
        self.mult = self.static_mult()
        self.prepared = True

    def static_mult(self):
        b = self.p.get("scrim") or {}
        return ML.scrim_stack(
            vignette_radius=b.get("vignette_radius", 1300.0),
            vignette_strength=b.get("vignette_strength", 0.22),
            bottom=tuple(b["bottom"]) if b.get("bottom") else None,
            bands=[tuple(x) for x in b.get("bands", [])],
            boxes=[(tuple(x[0]), x[1], x[2]) for x in b.get("boxes", [])],
            radials=[tuple(x) for x in b.get("radials", [])],
        )

    def frame(self, t: float, dur: float, rec: list) -> Image.Image:
        raise NotImplementedError


# ============================================================ opening_footage ===
class OpeningFootage(Scene):
    template = "opening_footage"

    def prepare(self):
        if self.prepared:
            return
        b = self.p.get("background") or {}
        if b.get("mode") == "clip":
            clip = self.get_clip(b)
            if clip is None or clip.n() == 0:
                # no licensable clip for this place: fall back to the photograph
                b = b.get("fallback") or {"mode": "photo", "query": b.get("query", "")}
                self.p = dict(self.p, background=b)
        self.cam0 = self.p.get("camera", {"z": [1.05, 1.16], "cx": [0.50, 0.53],
                                          "cy": [0.60, 0.55]})
        super().prepare()

    def frame(self, t, dur, rec):
        self.prepare()
        b = self.p.get("background") or {}
        if b.get("mode") == "clip" and getattr(self, "clip", None) is not None:
            z, cx, cy = self.camera(t, dur)
            u = min(1.0, t / max(1e-6, dur))
            ct = float(b.get("start_in", 0.0)) + t * float(b.get("speed", 1.0))
            ct = min(max(0.0, ct), max(0.0, self.clip.n() / 30.0 - 0.05))
            frame = self.clip.plate_frame(ct, zoom=z, cx=cx, cy=cy,
                                          grade=b.get("grade", "night"))
            arr = np.asarray(frame, np.float32)
            if self.mult is not None:
                arr = ML.apply_mult(arr, self.mult)
            img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
        else:
            img = self.ground(t, dur)
        a1 = ML.fade(t, 0.30, 0.55)
        a2 = ML.fade(t, 0.62, 0.65)
        a3 = ML.fade(t, 1.10, 0.65)
        self.eyebrow(img, self.p.get("eyebrow", ""), 130, alpha=a1, rec=rec,
                     color=(255, 214, 92), size=27)
        self.display(img, self.p.get("display", ""), DISPLAY_Y, alpha=a2, rec=rec)
        self.sub(img, self.p.get("sub", ""), SUB_Y, alpha=a3, rec=rec)
        cred = self.p.get("credit") or self.credit_line
        if cred:
            self.credit(img, cred, CREDIT_Y, rec=None, anchor="rs", x=1824)
        return img


# ============================================================= globe_ranking ===
class GlobeRanking(Scene):
    template = "globe_ranking"

    def prepare(self):
        if self.prepared:
            return
        super().prepare()
        self.rows = self.p.get("rows") or []
        self.hi = int(self.p.get("highlight", 0))
        self.prepared = True

    def static_mult(self):
        b = self.p.get("scrim") or {}
        boxes = b.get("boxes") or [[[360, 150, 1920, 860], 0.34, 210]]
        bands = b.get("bands") or [[1420, 1920, 0.34, 110]]
        return ML.scrim_stack(vignette_radius=b.get("vignette_radius", 1400.0),
                              vignette_strength=b.get("vignette_strength", 0.22),
                              bands=[tuple(x) for x in bands],
                              boxes=[(tuple(x[0]), x[1], x[2]) for x in boxes])

    def frame(self, t, dur, rec):
        self.prepare()
        img = self.ground(t, dur)
        vt.put(img, self.p.get("title", ""), (1824, 268), size=36, color=(238, 242, 248),
               weight="600", anchor="rs", alpha=ML.fade(t, 0.25), shadow=vt.SH_HEAVY,
               tag="title", rec=rec)
        for i, row in enumerate(self.rows):
            a = ML.fade(t, 0.55 + 0.07 * i, 0.40)
            col = GOLD if i == self.hi else WHITE
            y = 340 + i * 70
            if a > 0 and self.p.get("row_plate", True):
                vt.plate_tile(img, (505, y - 52, 1832, y + 14),
                              strength=float(self.p.get("row_plate_k", 0.55)) * max(a, 0.75),
                              feather=24)
            vt.put(img, row["name"], (520, y), size=54, color=col, weight="800",
                   track=-0.012, stroke=0.6, alpha=a, tag="row", rec=rec,
                   track_id=f"row{i}")
            val = row.get("value", 0)
            txt = ML.count_text(t, 0.70 + 0.07 * i, 0.85, val, ML.fmt_usd) if a > 0 else ""
            vt.put(img, txt, (1824, y), size=54, color=col, weight="800", track=-0.012,
                   stroke=0.6, alpha=a, anchor="rs", tag="figure", rec=rec,
                   track_id=f"val{i}")
        br = self.p.get("bracket")
        if br:
            ia, ib = int(br["a"]), int(br["b"])
            ya = 340 + ia * 70 - 20
            yb = 340 + ib * 70 - 20
            u = ML.ease((t - float(br.get("t0", 2.0))) / max(0.2, float(br.get("dur", 1.5))))
            if u > 0:
                y_mid = ya + (yb - ya) * u
                x0, x1 = float(br.get("x", 470)), float(br.get("x", 470)) + 16
                lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                dl = ImageDraw.Draw(lay)
                dl.line([(x0, ya), (x0, y_mid)], fill=(250, 198, 44, 235), width=3)
                dl.line([(x0, ya), (x1, ya)], fill=(250, 198, 44, 235), width=3)
                if u >= 0.995:
                    dl.line([(x0, yb), (x1, yb)], fill=(250, 198, 44, 235), width=3)
                img.paste(Image.alpha_composite(img.convert("RGBA"), lay).convert("RGB"))
                if br.get("label"):
                    lw = vt.tw(br["label"], 24, "700", 0.04)
                    la = ML.fade(t, float(br.get("t0", 2.0)) + 0.8, 0.5)
                    if la > 0:
                        vt.plate_tile(img, (x0 - 22 - lw, (ya + yb) / 2 - 14,
                                           x0 - 6, (ya + yb) / 2 + 18),
                                      strength=0.7 * max(la, 0.8), feather=10)
                    vt.put(img, br["label"], (x0 - 14, (ya + yb) / 2 + 10), size=24,
                           color=GOLD, weight="700", track=0.04, anchor="rs",
                           alpha=ML.fade(t, float(br.get("t0", 2.0)) + 0.8, 0.5),
                           tag="note", rec=rec)
        note = self.p.get("note")
        if note:
            nt = float(self.p.get("note_t", 2.6))
            nt = (float(self.p.get("bracket", {}).get("t0", 2.0))
                  + float(self.p.get("bracket", {}).get("dur", 1.5)) - 0.2) if self.p.get("bracket") else nt
            na = ML.fade(t, nt, 0.55)
            nw = vt.tw(note, 34, "700", 0.02)
            if na > 0:
                vt.plate_tile(img, (1824 - nw - 12, 892 - 38, 1830, 892 + 12),
                              strength=0.62 * max(na, 0.8), feather=12)
            vt.put(img, note, (1824, 892), size=34, color=GOLD, weight="700", track=0.02,
                   alpha=na, anchor="rs", tag="note", rec=rec, track_id="ratio")
        self.source(img, self.p.get("source", ""), rec=rec)
        return img


# ============================================================= satellite_city ===
class SatelliteCity(Scene):
    template = "satellite_city"

    def prepare(self):
        if self.prepared:
            return
        super().prepare()
        self.variant = self.p.get("variant", "city")
        self.road_layer = None
        r = self.p.get("roads")
        if r and self.sp is not None:
            try:
                ways = SAT.roads(tuple(r["bbox"]))
                keep = tuple(r.get("classes", ("motorway", "trunk")))
                ways = [w for w in ways if w["c"] in keep]
                page = [[self.sp.to_page(lon, lat) for lon, lat in w["pts"]] for w in ways]
                self.road_layer = ML.RoadLayer(page, core=float(r.get("core", 5.0)),
                                               glow=float(r.get("glow", 2.6)))
                print(f"    roads {self.key}: {len(page)} ways -> reveal layer")
            except Exception as e:                       # cached network only: a scene may not fail
                print(f"  ! roads unavailable for {self.key}: {e}")
        self.pins = self.p.get("pins") or []
        self.labels = self.p.get("labels") or []
        self.prepared = True

    def frame(self, t, dur, rec):
        self.prepare()
        z, cx, cy = self.camera(t, dur)
        arr = ML.crop_zoom(self.bg, z, cx, cy)
        if self.mult is not None:
            arr = ML.apply_mult(arr, self.mult)
        img = Image.fromarray(arr)
        ps = self.sp.plate.size if self.sp is not None else (W * 2, H * 2)

        # -- roads: revealed along their own length ---------------------------
        r = self.p.get("roads")
        if r and self.road_layer is not None:
            pr0 = float(r.get("t0", 0.35))
            prd = max(0.2, float(r.get("dur", 2.8)))
            frac = ML.ease((t - pr0) / prd)
            img = self.road_layer.frame(img, z, cx, cy, frac,
                                        glow_k=float(r.get("glow_k", 0.42)))

        # -- labels tied to the ground ---------------------------------------
        for lab in self.labels:
            x, y = ML.page_to_screen(*self.sp.to_page(lab["lon"], lab["lat"]), ps, z, cx, cy)
            if not (60 < x < W - 60 and 60 < y < H - 60):
                continue
            x = min(max(x, 150), W - 150)
            y = min(max(y, 175), H - 200)
            vt.put(img, lab["text"], (x, y), size=lab.get("size", 22),
                   color=color_of(lab.get("color"), (214, 226, 240)), weight="500",
                   track=lab.get("track", 0.22), anchor="ms",
                   alpha=ML.fade(t, float(lab.get("t", 0.3))) * 0.9,
                   shadow=vt.SH_HEAVY, tag="label", rec=rec)

        # -- pins: sequential pop-in, then one expanding ring each ------------
        pin_xy = []
        for p in self.pins:
            x, y = ML.page_to_screen(*self.sp.to_page(p["lon"], p["lat"]), ps, z, cx, cy)
            pin_xy.append((x, y, 19.0 if p.get("role") == "gold" else 11.0, p))
        p0 = float(self.p.get("pin_t0", 0.9))
        st = float(self.p.get("pin_stagger", 0.34))
        live = []
        for i, (x, y, rad, p) in enumerate(pin_xy):
            if not (-60 < x < W + 60 and -60 < y < H + 60):
                continue
            live.append(dict(x=x, y=y, role=p.get("role", "gold"), i=i))
        img = ML.draw_pin_rings(img, [(p["x"], p["y"],
                                      19.0 if p["role"] == "gold" else 11.0)
                                      for p in live], t, p0, st)
        started = [p for i, p in enumerate(live) if t >= p0 + i * st]
        if started:
            img = Image.alpha_composite(img.convert("RGBA"),
                                        self._pins_layer(live, t, p0, st)).convert("RGB")
        cb = self.p.get("callout")
        if cb and len(started) > int(cb.get("pin", 0)):
            p = started[int(cb.get("pin", 0))]
            ML.callout(img, p["x"], p["y"], cb.get("text", ""),
                       alpha=ML.fade(t, p0 + int(cb.get("pin", 0)) * st + 0.55, 0.5),
                       dx=cb.get("dx", 54), dy=cb.get("dy", -58), put=vt.put, size=22)

        hp = self.p.get("headplate")
        if hp:
            vt.plate_tile(img, tuple(hp["box"]), strength=float(hp.get("strength", 0.5)),
                          feather=float(hp.get("feather", 40)))
        a = ML.fade(t, 0.25)
        for h in self.p.get("heads", []):
            vt.put(img, h["text"], (h.get("x", 94), h.get("y", 214)), size=h.get("size", 62),
                   color=color_of(h.get("color"), WHITE), weight="800", track=-0.015,
                   stroke=0.6 if h.get("size", 62) >= 48 else 0.0, alpha=a,
                   tag=h.get("tag", "title"), rec=rec)
        if self.p.get("eyebrow"):
            self.eyebrow(img, self.p["eyebrow"], 132, alpha=a, rec=rec)
        if self.p.get("sub"):
            self.sub(img, self.p["sub"], SUB_Y, alpha=ML.fade(t, float(self.p.get("sub_t", 1.0))),
                     rec=rec)
        if self.p.get("display"):
            self.display(img, self.p["display"], 948, alpha=ML.fade(t, 1.15), rec=rec,
                         size=118, x=1824, anchor="rs")
        if self.p.get("count"):
            c = self.p["count"]
            txt = ML.count_text(t, float(c.get("t0", 0.55)), float(c.get("dur", 1.6)),
                                c["value"], ML.fmt_int)
            vt.put(img, txt, (c.get("x", 92), c.get("y", 906)), size=c.get("size", 132),
                   color=WHITE, weight="800", track=-0.02, stroke=0.8,
                   alpha=ML.fade(t, float(c.get("t0", 0.55))), shadow=SH_DISPLAY,
                   tag="display", rec=rec)
        self.source(img, self.p.get("source", ""), rec=rec)
        self.credit(img, self.p.get("credit", ""), CREDIT_Y, rec=None)
        return img

    def _pins_layer(self, live, t, p0, st):
        """Pins are drawn twice: rings under, bodies over (one composite each)."""
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        for i, p in enumerate(live):
            t_in = p0 + i * st
            if t < t_in:
                continue
            u = (t - t_in) / 0.34
            s = ML.ease_out_back(u, 1.35) if u < 1 else 1.0
            a = ML.clamp01(u * 1.6)
            x, y = p["x"], p["y"]
            r = (19.0 if p["role"] == "gold" else 11.0) * max(0.05, s)
            d.ellipse([x - r * 1.9, y - r * 1.9, x + r * 1.9, y + r * 1.9],
                      outline=(250, 198, 44, int(60 * a)), width=max(2, int(6 * s)))
            d.ellipse([x - r - 3, y - r - 3, x + r + 3, y + r + 3],
                      outline=(8, 12, 18, int(190 * a)), width=max(2, int(5 * s)))
            d.ellipse([x - r, y - r, x + r, y + r], fill=(12, 19, 27, int(238 * a)),
                      outline=(250, 198, 44, int(255 * a)), width=max(2, int(4 * s)))
            d.ellipse([x - 4 * s, y - 4 * s, x + 4 * s, y + 4 * s],
                      fill=(245, 248, 252, int(255 * a)))
        return ov


# ====================================================== satellite_metric_card ===
class SatelliteMetricCard(Scene):
    template = "satellite_metric_card"

    def prepare(self):
        if self.prepared:
            return
        super().prepare()
        self.prepared = True

    def _veil(self, img, t):
        """A sparse falling veil: 90 thin streaks, the card's own weather."""
        v = self.p.get("veil")
        if not v:
            return img
        n = int(v.get("n", 90))
        ln = float(v.get("len", 54))
        sp = float(v.get("speed", 150))
        alpha = float(v.get("alpha", 0.10))
        rng = np.random.default_rng(4242)
        xs = rng.uniform(0, W, n)
        ys = rng.uniform(0, H, n)
        vs = rng.uniform(0.55, 1.35, n)
        ls = rng.uniform(0.6, 1.4, n)
        al = rng.uniform(0.5, 1.0, n)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        for i in range(n):
            x = xs[i] + float(v.get("drift", 18.0)) * t
            y = (ys[i] + sp * vs[i] * t) % (H + 120) - 60
            L = ln * ls[i]
            a = int(255 * alpha * al[i])
            d.line([(x, y), (x - 3.0, y + L)], fill=(226, 236, 250, a), width=1)
        return Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")

    def frame(self, t, dur, rec):
        self.prepare()
        img = self.ground(t, dur)
        img = self._veil(img, t)
        vt.put(img, self.p.get("eyebrow", ""), (96, 152), size=27, color=SUB, weight="500",
               track=0.18, alpha=ML.fade(t, 0.2), tag="eyebrow", rec=rec)
        bar = self.p.get("bar") or {}
        x0 = float(bar.get("x0", 96))
        x1 = float(bar.get("x1", 1560))
        for i, row in enumerate(self.p.get("rows") or []):
            y_lab = float(row.get("y", 306 + i * 300))
            y_bar = y_lab + 86
            y_val = y_bar + 32
            a = ML.fade(t, float(row.get("t", 0.35 + i * 1.1)), 0.4)
            col = GOLD if row.get("color", "gold") == "gold" else (226, 232, 240)
            vt.put(img, row["label"], (x0, y_lab), size=40, color=col, weight="700",
                   track=0.06, alpha=a, tag="label", rec=rec)
            # the track, so a short bar reads as a bar and not a rule
            tr = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(tr).rectangle([x0, y_bar, x1, y_bar + 26],
                                         fill=(255, 255, 255, int(14 * a)))
            img.paste(Image.alpha_composite(img.convert("RGBA"), tr).convert("RGB"))
            f = ML.ease((t - float(row.get("t", 0.35)) - 0.18) / float(row.get("grow", 1.4)))
            frac = ML.clamp01(float(row["frac"]) * f)
            if frac > 0:
                self._bar(img, x0, x1, y_bar, 26, frac, col, a)
            val = row.get("value", 0)
            fmt = {"int": ML.fmt_int, "usd": ML.fmt_usd, "x": ML.fmt_x}.get(
                row.get("fmt", "int"), ML.fmt_int)
            txt = ML.count_text(t, float(row.get("t", 0.35)) + 0.15,
                                float(row.get("count", 1.2)), val, fmt)
            vx = x0 + int((x1 - x0) * float(row["frac"])) + 20
            if float(row["frac"]) >= 0.985:
                vx = x1 + 20
            vt.put(img, txt, (vx, y_val), size=84,
                   color=col if row.get("color") == "gold" else WHITE,
                   weight="800", track=-0.02, stroke=0.6, alpha=a, tag="figure", rec=rec,
                   track_id=f"val{i}")
        badge = self.p.get("badge")
        if badge:
            a3 = ML.fade(t, float(badge.get("t", 4.2)), 0.6)
            if badge.get("count"):
                txt = ML.count_text(t, float(badge.get("t", 4.2)), float(badge.get("dur", 1.1)),
                                    badge["value"], ML.fmt_x)
            else:
                txt = str(badge.get("text", ""))
            vt.put(img, txt, (1824, float(badge.get("y", 934))), size=120, color=GOLD,
                   weight="800", track=-0.02, stroke=0.6, alpha=a3, anchor="rs",
                   tag="figure", rec=rec)
            vt.put(img, badge.get("note", ""), (1824, float(badge.get("y", 934)) + 48),
                   size=24, color=SUB, weight="500", track=0.18, alpha=a3, anchor="rs",
                   tag="note", rec=rec)
        self.source(img, self.p.get("source", ""), rec=rec)
        self.credit(img, self.p.get("credit", ""), CREDIT_Y, rec=None)
        return img

    def _bar(self, img, x0, x1, y, h, frac, color, alpha):
        w = int((x1 - x0) * frac)
        if w <= 2:
            return
        pad = 34
        tx0, ty0 = max(0, int(x0 - pad)), max(0, int(y - pad))
        tx1, ty1 = min(W, int(x0 + w + pad)), min(H, int(y + h + pad))
        tile = Image.new("RGBA", (tx1 - tx0, ty1 - ty0), (0, 0, 0, 0))
        ImageDraw.Draw(tile).rectangle([x0 - tx0, y - ty0, x0 + w - tx0, y + h - ty0],
                                       fill=tuple(color) + (int(255 * alpha),))
        glow = tile.filter(ImageFilter.GaussianBlur(16))
        img.paste(Image.alpha_composite(img.convert("RGBA").crop((tx0, ty0, tx1, ty1)),
                                        glow).convert("RGB"), (tx0, ty0))
        img.paste(tile.convert("RGB"), (tx0, ty0), tile)


# ============================================================ globe_dual_chart ===
def grid_rows(img, box, ticks, vmax, alpha=0.22):
    if alpha <= 0.003:
        return
    x0, y0b, x1, y1b = box
    tile = Image.new("RGBA", (x1 - x0 + 2, y1b - y0b + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    for tk in ticks:
        y = y1b - (tk / vmax) * (y1b - y0b)
        d.rectangle([0, int(y - y0b), x1 - x0, int(y - y0b) + 1],
                    fill=(255, 255, 255, int(255 * alpha * 0.9)))
    img.paste(tile.convert("RGB"), (x0, y0b), tile)


def fast_line(img, pts, color, width, glow=0.0, shadow=(6.0, 0.55)):
    if pts is None or len(pts) < 2:
        return
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    pad = int(width * 3.2 + (abs(shadow[0]) if shadow else 0) + 10)
    x0 = max(0, int(min(xs)) - pad)
    y0 = max(0, int(min(ys)) - pad)
    x1 = min(W, int(max(xs)) + pad)
    y1 = min(H, int(max(ys)) + pad)
    if x1 <= x0 or y1 <= y0:
        return
    tile = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
    local = [(x - x0, y - y0) for x, y in pts]
    if shadow:
        dy, a = shadow
        sh = Image.new("RGBA", tile.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).line([(x, y + dy) for x, y in local],
                                fill=(0, 0, 0, int(255 * a)),
                                width=int(width + 5), joint="curve")
        tile = Image.alpha_composite(tile, sh.filter(ImageFilter.GaussianBlur(width * 0.55)))
    if glow:
        gl = Image.new("RGBA", tile.size, (0, 0, 0, 0))
        ImageDraw.Draw(gl).line(local, fill=tuple(color) + (int(255 * glow * 0.5),),
                                width=int(width * 2.6), joint="curve")
        tile = Image.alpha_composite(tile, gl.filter(ImageFilter.GaussianBlur(width * 1.1)))
    core = Image.new("RGBA", tile.size, (0, 0, 0, 0))
    dc = ImageDraw.Draw(core)
    dc.line(local, fill=tuple(color) + (255,), width=int(round(width)), joint="curve")
    for x, y in (local[0], local[-1]):
        dc.ellipse([x - width / 2, y - width / 2, x + width / 2, y + width / 2],
                   fill=tuple(color) + (255,))
    tile = Image.alpha_composite(tile, core)
    img.paste(tile.convert("RGB"), (x0, y0), tile)


def panel(img, box, *, ticks, vmax, axis_size=30, y_fmt, alpha=1.0, grid_alpha=0.22,
          mirrored=True, x_side=30, rec=None, tagp="axis", track_prefix="p"):
    x0, y0, x1, y1 = box
    grid_rows(img, box, ticks, vmax, grid_alpha * alpha)
    for tk in ticks:
        y = y1 - (tk / vmax) * (y1 - y0)
        vt.put(img, y_fmt(tk), (x0 - x_side, y + axis_size * 0.36), size=axis_size,
               color=(214, 222, 232), weight="600", anchor="rs", stroke=0.0,
               alpha=alpha, shadow=vt.SH_HEAVY, tag=tagp, rec=rec,
               track_id=f"{track_prefix}-L{tk}")
        if mirrored:
            vt.put(img, y_fmt(tk), (x1 + x_side, y + axis_size * 0.36), size=axis_size,
                   color=(214, 222, 232), weight="600", anchor="ls", stroke=0.0,
                   alpha=alpha, shadow=vt.SH_HEAVY, tag=tagp, rec=rec,
                   track_id=f"{track_prefix}-R{tk}")


def path_at(pts, frac):
    if frac <= 0:
        return []
    n = len(pts)
    k = int(frac * (n - 1))
    out = pts[: k + 1]
    rest = frac * (n - 1) - k
    if k + 1 < n and rest > 0:
        x0, y0 = pts[k]
        x1, y1 = pts[k + 1]
        out = out + [(x0 + (x1 - x0) * rest, y0 + (y1 - y0) * rest)]
    return out


class GlobeDualChart(Scene):
    template = "globe_dual_chart"

    def prepare(self):
        if self.prepared:
            return
        super().prepare()
        self.panels = self.p.get("panels") or []
        self.prepared = True

    def static_mult(self):
        b = self.p.get("scrim") or {}
        return ML.scrim_stack(
            vignette_radius=b.get("vignette_radius", 1330.0),
            vignette_strength=b.get("vignette_strength", 0.22),
            bands=[tuple(x) for x in b.get("bands", [[1330, 1570, 0.48, 76]])],
            boxes=[(tuple(x[0]), x[1], x[2]) for x in
                   (b.get("boxes") or [[[320, 40, 1520, 980], 0.22, 260]])])

    def pt(self, panel_d, yr, v):
        bx0, by0, bx1, by1 = panel_d["box"]
        y0, y1 = panel_d.get("years", [1960, 2024])
        x = bx0 + (yr - y0) / (y1 - y0) * (bx1 - bx0)
        y = by1 - min(1.0, v / panel_d["vmax"]) * (by1 - by0)
        return x, y

    def frame(self, t, dur, rec):
        self.prepare()
        img = self.ground(t, dur)
        for pn in self.panels:
            ct = self.ct(pn.get("cue", "panel"), 0.6)
            a = ML.fade(t, max(0.25, ct - 0.05), 0.55)
            if a <= 0:
                continue
            tx, ty = pn.get("title_xy", (520, 136))
            parts = pn.get("title", [])
            if parts and pn.get("title_plate", True):
                tw_all = sum(vt.tw(part["text"], 44, "800", -0.015) for part in parts) + 14 * (len(parts) - 1)
                vt.plate_tile(img, (tx - 12, ty - 46, tx + tw_all + 12, ty + 14),
                              strength=0.62 * max(a, 0.8), feather=14)
            x = tx
            for k, part in enumerate(parts):
                vt.put(img, part["text"], (x, ty), size=44,
                       color=GOLD if part.get("color") == "gold" else (
                           ORANGE if part.get("color") == "orange" else WHITE),
                       weight="800", track=-0.015, alpha=a, tag="title", rec=rec,
                       track_id=f"{pn.get('cue','p')}-title{k}")
                x += vt.tw(part["text"], 44, "800", -0.015) + 14
            vt.put(img, pn.get("subtitle", ""), (tx + 345, ty + 44), size=27, color=SUB,
                   weight="400", anchor="ms", alpha=a, tag="sub", rec=rec)
            panel(img, pn["box"], ticks=[x for x in pn["ticks"]], vmax=pn["vmax"],
                  y_fmt=lambda v, f=pn.get("fmt", "int"): (
                      f"${v // 1000}k" if f == "usd_k" and v else
                      ("$0" if f == "usd_k" else f"{v}%")),
                  alpha=a, rec=rec, track_prefix=pn.get("cue", "p"))
            grow = float(pn.get("grow", 4.6))
            frac = ML.ease((t - (ct + 0.55)) / grow)
            for s in pn.get("series", []):
                pts = [self.pt(pn, y, v) for y, v in zip(s["years"], s["values"])]
                f = min(1.0, frac * float(s.get("speed", 1.0)))
                seg = path_at(pts, f)
                if len(seg) > 1:
                    fast_line(img, seg, tuple(s["color"]), float(s.get("width", 8.0)),
                              glow=float(s.get("glow", 0.0)), shadow=(6.0, 0.55))
            for lb in pn.get("labels", []):
                x0, y0 = self.pt(pn, lb["year"], lb["value"])
                la = ML.fade(t, ct + float(lb.get("t", 2.4)))
                lsz = lb.get("size", 34)
                txt = lb["text"]
                if lb.get("count"):
                    txt = ML.count_text(t, ct + float(lb.get("t", 2.4)),
                                        float(lb.get("count_dur", 1.0)), lb["num"], ML.fmt_usd)
                lx, ly = x0 + lb.get("dx", 12), y0 + lb.get("dy", -14)
                if la > 0 and lb.get("plate", True):
                    lw = vt.tw(txt, lsz, "800", 0.0)
                    anchor_right = lb.get("dx", 12) < 0
                    bx0 = lx - lw - 10 if anchor_right else lx - 10
                    vt.plate_tile(img, (bx0, ly - lsz * 1.0, bx0 + lw + 20, ly + lsz * 0.25),
                                  strength=0.66 * max(la, 0.8), feather=10)
                vt.put(img, txt, (lx, ly), size=lsz,
                       color=color_of(lb.get("color"), (236, 240, 246)),
                       weight="800", alpha=la, tag="series", rec=rec,
                       track_id=f"{pn.get('cue','p')}-{lb['text']}")
            for lb in pn.get("notes", []):
                x0, y0 = self.pt(pn, lb["year"], lb["value"])
                na = ML.fade(t, ct + float(lb.get("t", 3.2)))
                nx, ny = x0 + lb.get("dx", 14), y0 + lb.get("dy", 0)
                nsz = lb.get("size", 26)
                if na > 0 and lb.get("plate", True):
                    w = vt.tw(lb["text"], nsz, "700", 0.0)
                    vt.plate_tile(img, (nx - 10, ny - nsz * 1.05, nx + w + 10, ny + nsz * 0.28),
                                  strength=0.62 * max(na, 0.8), feather=12)
                vt.put(img, lb["text"], (nx, ny), size=nsz,
                       color=color_of(lb.get("color"), (206, 222, 240)), weight="700",
                       alpha=na, tag="note", rec=rec,
                       track_id=f"{pn.get('cue','p')}-n-{lb['text']}")
            wl = pn.get("walker")
            if wl:
                y0w, y1w = wl.get("years", pn.get("years", [1960, 2024]))
                wu = min(1.0, max(0.0, (t - float(wl.get("t0", 0.6)))
                                  / max(0.1, float(wl.get("dur", 18.0)))))
                yr = y0w + (y1w - y0w) * wu
                wx, _ = self.pt(pn, yr, 0)
                lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                ImageDraw.Draw(lay).rectangle(
                    [int(wx) - 1, pn["box"][1] - 4, int(wx) + 1, pn["box"][3] + 4],
                    fill=(255, 255, 255, int(58 * a)))
                img.paste(Image.alpha_composite(img.convert("RGBA"), lay).convert("RGB"))
                for si, sr in enumerate(pn.get("series", [])):
                    ys_, vs_ = sr["years"], sr["values"]
                    if not (ys_[0] <= yr <= ys_[-1]):
                        continue
                    vv = float(np.interp(yr, ys_, vs_))
                    dx, dy = self.pt(pn, yr, vv)
                    col = tuple(sr["color"])
                    gl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                    gd = ImageDraw.Draw(gl)
                    gd.ellipse([dx - 13, dy - 13, dx + 13, dy + 13],
                               fill=col + (int(70 * a),))
                    img.paste(Image.alpha_composite(img.convert("RGBA"), gl).convert("RGB"))
                    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                    od = ImageDraw.Draw(ov)
                    od.ellipse([dx - 6, dy - 6, dx + 6, dy + 6],
                               fill=(255, 255, 255, int(235 * a)))
                    img.paste(Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB"))
            for mk in pn.get("markers", []):
                dm = ML.fade(t, ct + float(mk.get("t", 4.0)), 0.7)
                if dm <= 0:
                    continue
                x, _ = self.pt(pn, mk["year"], 0)
                lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                ImageDraw.Draw(lay).rectangle(
                    [int(x) - 1, pn["box"][1] - 6, int(x) + 2, pn["box"][3] + 6],
                    fill=(255, 255, 255, int(float(mk.get("alpha", 0.82)) * 255 * dm)))
                img.paste(Image.alpha_composite(img.convert("RGBA"), lay).convert("RGB"))
                vt.put(img, mk["label"], (x + 14, pn["box"][1] - 26), size=26, color=WHITE,
                       weight="700", track=0.06, alpha=dm, tag="note", rec=rec)
        self.source(img, self.p.get("source", ""), rec=rec)
        return img


# ======================================================== fullbleed_timeseries ===
class FullbleedTimeseries(Scene):
    template = "fullbleed_timeseries"

    def prepare(self):
        if self.prepared:
            return
        b = self.p.get("background") or {}
        self.bg = field_bake(True)
        self.ground_plate = None
        if b.get("ground"):
            try:
                gspec = b["ground"]
                if gspec.get("file"):
                    fp = Path(gspec["file"])
                    img = Image.open(fp if fp.is_absolute() else HERE / fp).convert("RGB")
                    bl = float(b.get("blur", self.p.get("blur", 0.0)))
                    self.ground_plate = img.filter(ImageFilter.GaussianBlur(bl)) if bl else img
                else:
                    _, self.ground_plate = sat_plate(gspec["name"], tuple(gspec["center"]),
                                                     gspec["z"], tone=gspec.get("tone"),
                                                     margin=b.get("margin", 1.55),
                                                     blur=float(b.get("blur", self.p.get("blur", 6.0))))
            except Exception as e:
                print(f"  ! ground plate unavailable: {e}")
        self.mult = self.static_mult()
        self.prepared = True

    def ground(self, t, dur):
        arr = np.asarray(self.bg, np.float32).copy()
        if self.ground_plate is not None:
            z, cx, cy = self.camera(t, dur)
            g = ML.crop_zoom(self.ground_plate, z, cx, cy).astype(np.float32)
            arr = ML.blend_ground(arr, g, float(self.p.get("ground_blend", 0.14)))
        arr = ML.apply_mult(np.clip(arr, 0, 255).astype(np.uint8), self.mult)
        return Image.fromarray(arr)

    def frame(self, t, dur, rec):
        self.prepare()
        img = self.ground(t, dur)
        box = self.p.get("box", [220, 214, 1700, 828])
        X0, Y0, X1, Y1 = box
        vmax = float(self.p.get("vmax", 16000))
        ticks = self.p.get("ticks", [0, 5000, 10000, 15000])
        y0, y1 = self.p.get("years", [1960, 2024])
        ct = self.ct(self.p.get("cue", "line"), 0.1)
        ce = self.ct(self.p.get("cue_end", "end"), 8.5)

        def px(yr):
            return X0 + (yr - y0) / (y1 - y0) * (X1 - X0)

        def py(v):
            return Y1 - min(1.0, v / vmax) * (Y1 - Y0)

        walk_end = float(self.p.get("walk_end", dur - 0.25))
        u = ML.ease((t - (ct + 0.2)) / max(0.1, walk_end - (ct + 0.2)))
        year = y0 + (y1 - y0) * min(1.0, u)

        grid_rows(img, box, ticks, vmax, 0.20)
        for tk in ticks:
            y = py(tk)
            lab = f"${tk // 1000}k" if tk else "$0"
            if self.p.get("fmt") == "percent":
                lab = f"{tk}%"
            vt.put(img, lab, (X0 - 26, y + 11), size=28, color=(214, 222, 232),
                   weight="600", anchor="rs", shadow=vt.SH_HEAVY, tag="axis", rec=rec,
                   track_id=f"Y-L{tk}")
            vt.put(img, lab, (X1 + 26, y + 11), size=28, color=(214, 222, 232),
                   weight="600", anchor="ls", shadow=vt.SH_HEAVY, tag="axis", rec=rec,
                   track_id=f"Y-R{tk}")
        vx = Image.new("RGBA", (X1 - X0 + 4, Y1 - Y0), (0, 0, 0, 0))
        dvx = ImageDraw.Draw(vx)
        for yr in range(int(y0), int(y1) + 1, 10):
            dvx.rectangle([int(px(yr) - X0), 0, int(px(yr) - X0) + 1, Y1 - Y0],
                          fill=(255, 255, 255, 34))
        img.paste(vx.convert("RGB"), (X0, Y0), vx)
        for yr in range(int(y0), int(y1) + 1, 10):
            vt.put(img, str(yr), (px(yr), 906), size=30, color=(214, 222, 232), weight="600",
                   anchor="ms", shadow=vt.SH_HEAVY, tag="axis", rec=rec)

        for s in self.p.get("series", []):
            keep = [(y, v) for y, v in zip(s["years"], s["values"]) if y <= year + 0.001]
            if len(keep) > 1:
                fast_line(img, [(px(y), py(v)) for y, v in keep], tuple(s["color"]),
                          float(s.get("width", 6.0)), glow=float(s.get("glow", 0.0)),
                          shadow=(4.0, 0.5))

        ly = 196
        e = ML.fade(t, ce + 4.0, 0.6)
        for k, s in enumerate(self.p.get("legend", [])):
            x = X0 + 44 + k * 330
            fast_line(img, [(x, ly - 10), (x + 32, ly - 10)], tuple(s["color"]), 7.0,
                      shadow=(4, 0.35))
            vt.put(img, s["name"], (x + 52, ly), size=30, color=WHITE, weight="700",
                   track=0.02, tag="legend", rec=rec, track_id=f"leg{k}")
            if e > 0 and s.get("end"):
                vt.put(img, s["end"], (x + 52 + vt.tw(s["name"], 30, "700", 0.02) + 14, ly),
                       size=30, color=tuple(s["color"]) if s.get("gold") else WHITE,
                       weight="700", alpha=e, tag="figure", rec=rec)
        vt.put(img, f"{int(round(year))}", (1824, 170), size=64, color=GOLD, weight="800",
               track=-0.01, anchor="rs", alpha=ML.fade(t, ct), tag="figure", rec=rec)
        vt.put(img, self.p.get("unit", "USD A PERSON"), (1824, 198), size=20, color=SUB,
               weight="500", track=0.18, anchor="rs", alpha=ML.fade(t, ct), tag="note", rec=rec)
        vt.put(img, self.p.get("footer", ""), (W / 2, 972), size=26, color=(206, 212, 220),
               weight="500", track=0.16, anchor="ms", alpha=0.95, tag="footer", rec=rec)
        self.source(img, self.p.get("source", ""), rec=rec)
        return img


# =========================================================== closing_statement ===
class ClosingStatement(Scene):
    template = "closing_statement"

    def prepare(self):
        if self.prepared:
            return
        super().prepare()
        self.prepared = True

    def frame(self, t, dur, rec):
        self.prepare()
        img = self.ground(t, dur)
        beats = self.p.get("beats") or []
        for i, b in enumerate(beats):
            b0 = self.ct(b.get("cue", f"beat{i}"), 0.15 + i * 3.4)
            b1 = (self.ct(beats[i + 1].get("cue", f"beat{i+1}"), b0 + 3.4)
                  if i + 1 < len(beats) else 1e9)
            a_in = ML.fade(t, b0, float(b.get("in", 0.55)))
            a_out = 1 - ML.fade(t, b1 - float(b.get("out", 0.38)), float(b.get("out", 0.38)))
            a = a_in * a_out
            if a <= 0.004:
                continue
            rise = (1 - a_in) * 18.0
            for ln in b.get("lines", []):
                vt.put(img, ln["text"], (ln.get("x", W / 2), ln.get("y", 508) + rise),
                       size=ln.get("size", 54),
                       color=color_of(ln.get("color"), (238, 242, 248)),
                       weight=ln.get("weight", "700"), track=ln.get("track", -0.01),
                       anchor=ln.get("anchor", "ms"), alpha=a,
                       stroke=ln.get("stroke", 0.0),
                       shadow=tuple(tuple(v) for v in ln.get("shadow", ())),
                       tag=ln.get("tag", "line"), rec=rec)
            if b.get("rule"):
                y = float(b["rule"]["y"])
                w = float(b["rule"].get("w", 340)) * ML.ease(min(1.0, a_in * 1.4))
                lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                ImageDraw.Draw(lay).rectangle([int(W / 2 - w / 2), int(y), int(W / 2 + w / 2),
                                               int(y) + 2],
                                              fill=(250, 198, 44, int(220 * a)))
                img.paste(Image.alpha_composite(img.convert("RGBA"), lay).convert("RGB"))
        a4 = ML.fade(t, float(self.p.get("footer_t", 6.9)), 0.7)
        ftxt = self.p.get("footer", "")
        if a4 > 0 and ftxt:
            fw = vt.tw(ftxt, 17, "400", 0.14)
            vt.plate_tile(img, (W / 2 - fw / 2 - 16, 956, W / 2 + fw / 2 + 16, 1000),
                          strength=0.86 * max(a4, 0.8), feather=14)
        vt.put(img, ftxt, (W / 2, 986), size=17, color=(150, 158, 170),
               weight="400", track=0.14, anchor="ms", alpha=a4 * 0.9, tag="footer", rec=rec)
        return img


TEMPLATES = {c.template: c for c in (OpeningFootage, GlobeRanking, SatelliteCity,
                                     SatelliteMetricCard, GlobeDualChart,
                                     FullbleedTimeseries, ClosingStatement)}


def build_scenes(plan: dict) -> list:
    """Instantiate every cut in film order, template by name, window from the plan."""
    cuts = plan["cuts"]
    out = []
    for i, c in enumerate(cuts):
        tpl = c.get("template") or c.get("scene")
        if tpl not in TEMPLATES:
            raise KeyError(f"cut {c.get('id')}: unknown template {tpl!r} "
                           f"(have {', '.join(sorted(TEMPLATES))})")
        sc = TEMPLATES[tpl](plan, c)
        sc.t0 = 0.0 if i == 0 else float(c["t0"])
        sc.t1 = float(cuts[i + 1]["t0"]) if i + 1 < len(cuts) else float(plan["duration"])
        out.append(sc)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("--stills", nargs="*", type=float, default=[])
    ap.add_argument("--out", default=str(HERE / "build" / "v3" / "still"))
    a = ap.parse_args(argv)
    plan = json.loads(Path(a.plan).read_text())
    scs = build_scenes(plan)
    for t in a.stills:
        sc = next((s for s in scs if s.t0 <= t < s.t1 or s is scs[-1]), scs[-1])
        rec: list = []
        img = sc.frame(t - sc.t0, sc.t1 - sc.t0, rec)
        p = Path(f"{a.out}_{t:05.1f}.png")
        p.parent.mkdir(parents=True, exist_ok=True)
        img.save(p)
        print(f"  {p}  scene={sc.key} boxes={len(rec)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
