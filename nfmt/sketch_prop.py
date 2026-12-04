"""sketch_prop — the subject of the sentence, drawn by the pen from flat primitives.

The device exists because the twelve devices before it could draw a *comparison* (a field of
bodies, a bar, a gauge) but not the **thing the film is about**: a pylon, a hall, a city block.
Here the picture is a list of strokes, and the renderer is one loop over that list — so a new
subject is a new JSON object, never a new Python function.

    {"device": "sketch_prop",
     "dev": {"preset": "blueprint_assemble", "w_m": 27, "h_m": 12}}

## The primitive

One JSON object per stroke, in the station's own frame (x = px from the station centre, y =
world px on the sheet):

| k      | fields                                     | meaning                          |
|--------|--------------------------------------------|----------------------------------|
| `line` | `a`, `b`, `w`, `c`, `t0`, `t1`, `hd`       | one stroke                       |
| `poly` | `pts`, `close`, `fill`, `w`, `c`, `t0`, `t1`, `hd` | polyline / closed outline |
| `rect` | `a`, `b`, `fill`, `w`, `c`, `t0`, `t1`, `hd` | box, optional matte fill       |
| `circ` | `c0`, `r`, `fill`, `w`, `c`, `t0`, `t1`    | ring or disc                     |
| `arc`  | `c0`, `r`, `a0`, `a1`, `w`, `c`, `t0`, `t1`| a circular arc in degrees        |
| `dot`  | `c0`, `r`, `c`, `t0`, `t1`                 | filled disc (pins, insulators)   |
| `text` | `at`, `s`, `size`, `font`, `anchor`, `track`, `c`, `t0`, `t1` | 1-3 word label |
| `scan` | `x0`, `x1`, `y0`, `y1`, `w`, `t0`, `t1`    | a travelling section hairline    |

`t0..t1` is the stroke's window on the beat's own 0-1 clock (the sentence, from `dev_u`): at
stage `u` the pen has laid down `ease((u - t0) / (t1 - t0))` of the stroke's own arc length.
So a stage is literally "the pen has got this far", and the sentence's words are the only cue.
A block's fill arrives in the last third of its outline, so no grey slab ever floats before its
edge exists. `hd=1` adds the hand pass (0.9 px wander, 1.5-3.6 px overshoot) — a brush
parameter, not geometry, so the JSON stays exact.

`dash` and `hatch` are build-time helpers (a dotted wire, a section hatch): `expand()` turns them
into the eight kinds above before anything is drawn, so the renderer only ever sees those eight.

## The three staged presets (owner-approved concept sheet, 2026-11-19)

    map_to_subject      the country's own silhouette + a red pin, a dashed wire off the pin,
                        then the subject itself standing on the same ground
    blueprint_assemble  envelope -> racks and cooling plant -> the red feed bottleneck ->
                        dimensions and wall hatch, one layer at a time
    scale_metaphor      one ground line, one scale: the person, the block, the pylon and the
                        hall drawn in order, so the last one is measured by the first

Each is a pure function of its parameters that returns primitives — the same renderer draws
them, and `dev.prims` can hand the renderer a subject nobody wrote a preset for.

## What holds it to the paper

Paper `#F6F3EB`, matte `#DEDED6`, mid `#8A8A86`, ink `#141414`, red `#E63946` (one red mark per
drawing: the pin, the feed, the person). The art band is y 832-1352, the number sits at 700 and
the name row at 782, so nothing the pen draws can reach either. `layout()` returns the box and
every label box, `clearance()` the distance from each label to the nearest stroke — the engine's
`layout_check` and `text_qc` read those numbers instead of an eye.
"""
import math

# --- the sheet's five tones (the engine owns the same values; a test asserts they match) ------
PAPER = (246, 243, 235)   # #F6F3EB
INK = (20, 20, 20)        # #141414
MATTE = (222, 222, 214)   # #DEDED6
MID = (138, 138, 134)     # #8A8A86
RED = (230, 57, 70)       # #E63946
TONES = {"ink": INK, "mid": MID, "matte": MATTE, "red": RED, "paper": PAPER}

# --- the page contract (world px) -----------------------------------------------------------
ART_TOP = 832.0           # nothing in the art may start above this line
ART_BOTTOM = 1352.0       # nor below it (the rail is at 1430, captions at 1560)
LABEL_BOTTOM = 790.0      # the name row's own bottom
GROUND = 1286.0           # the ground line a subject stands on
SAFE_X = (20.0, 1060.0)   # a label may not leave the frame

KINDS = ("line", "poly", "rect", "circ", "arc", "dot", "text", "scan")
HELPERS = ("dash", "hatch")                      # expanded at build, never drawn
PRESETS = ("map_to_subject", "blueprint_assemble", "scale_metaphor")
STROKE_KINDS = ("line", "poly", "rect", "circ", "arc", "scan")
TEXT_LIMITS = {"max_words": 3, "max_chars": 30, "size": (18, 44)}
PEN_AMP = 0.9             # px of wander per stroke
PEN_OVER = (1.4, 3.6)     # px of overshoot at each end
FILL_FROM = 0.60          # a fill starts only after its outline is 60 % drawn


# ------------------------------------------------------------------ primitive constructors
def line(a, b, w=4.0, c="ink", t=(0.0, 1.0), al=1.0, hd=0):
    return {"k": "line", "a": [round(a[0], 2), round(a[1], 2)],
            "b": [round(b[0], 2), round(b[1], 2)], "w": w, "c": c,
            "t0": t[0], "t1": t[1], "al": al, "hd": hd}


def poly(pts, w=4.0, c="ink", close=False, t=(0.0, 1.0), al=1.0, hd=0, fill=None):
    return {"k": "poly", "pts": [[round(x, 2), round(y, 2)] for x, y in pts], "w": w, "c": c,
            "close": bool(close), "fill": fill, "t0": t[0], "t1": t[1], "al": al, "hd": hd}


def rect(x0, y0, x1, y1, w=4.0, c="ink", fill=None, t=(0.0, 1.0), al=1.0, hd=0):
    return {"k": "rect", "a": [round(x0, 2), round(y0, 2)], "b": [round(x1, 2), round(y1, 2)],
            "w": w, "c": c, "fill": fill, "t0": t[0], "t1": t[1], "al": al, "hd": hd}


def circ(cx, cy, r, w=3.0, c="ink", fill=None, t=(0.0, 1.0), al=1.0):
    return {"k": "circ", "c0": [round(cx, 2), round(cy, 2)], "r": round(r, 2), "w": w, "c": c,
            "fill": fill, "t0": t[0], "t1": t[1], "al": al}


def arc(cx, cy, r, a0, a1, w=3.0, c="ink", t=(0.0, 1.0), al=1.0):
    return {"k": "arc", "c0": [round(cx, 2), round(cy, 2)], "r": round(r, 2), "a0": a0,
            "a1": a1, "w": w, "c": c, "t0": t[0], "t1": t[1], "al": al}


def dot(cx, cy, r, c="red", t=(0.0, 1.0), al=1.0):
    return {"k": "dot", "c0": [round(cx, 2), round(cy, 2)], "r": round(r, 2), "c": c,
            "t0": t[0], "t1": t[1], "al": al}


def txt(x, y, s, size=26, c="mid", anchor="ms", track=5.0, font="label", t=(0.0, 1.0)):
    return {"k": "text", "at": [round(x, 2), round(y, 2)], "s": s, "size": size, "c": c,
            "anchor": anchor, "track": track, "font": font, "t0": t[0], "t1": t[1]}


def scan(x0, x1, y0, y1, w=2.6, c="red", t=(0.0, 1.0)):
    return {"k": "scan", "x0": round(x0, 2), "x1": round(x1, 2), "y0": round(y0, 2),
            "y1": round(y1, 2), "w": w, "c": c, "t0": t[0], "t1": t[1]}


def dash(pts, on=12.0, off=11.0, w=2.6, c="ink", t=(0.0, 1.0), hd=0):
    """A dotted run along a polyline; `expand` breaks it into short lines in walk order."""
    return {"k": "dash", "pts": [[round(x, 2), round(y, 2)] for x, y in pts], "on": on,
            "off": off, "w": w, "c": c, "t0": t[0], "t1": t[1], "hd": hd}


def hatch(x0, y0, x1, y1, step=11.0, ang=45.0, w=1.7, c="mid", t=(0.0, 1.0)):
    """45-degree section hatch inside a box; `expand` clips it to the box and orders it
    diagonally, so it draws the way a hand hatches a wall."""
    return {"k": "hatch", "a": [round(x0, 2), round(y0, 2)], "b": [round(x1, 2), round(y1, 2)],
            "step": step, "ang": ang, "w": w, "c": c, "t0": t[0], "t1": t[1]}


# ------------------------------------------------------------------ easing / pen texture
def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def fill_alpha(f):
    """A block's fill arrives with the last third of its outline, never before it."""
    if f <= FILL_FROM:
        return 0.0
    return min(1.0, (f - FILL_FROM) / 0.35)


def _plen(pts):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))


def cut_path(pts, f):
    """The first `f` of a polyline's own length."""
    if f <= 0.002 or len(pts) < 2:
        return None
    if f >= 0.999:
        return list(pts)
    want = _plen(pts) * f
    acc, out = 0.0, [pts[0]]
    for a, b in zip(pts, pts[1:]):
        seg = math.hypot(b[0] - a[0], b[1] - a[1])
        if acc + seg <= want:
            out.append(b)
            acc += seg
        else:
            r = (want - acc) / max(1e-6, seg)
            out.append((a[0] + (b[0] - a[0]) * r, a[1] + (b[1] - a[1]) * r))
            return out
    return out


def hand(pts, amp=PEN_AMP):
    """A steady hand: the line wanders a fraction of a pixel and overshoots both ends.

    Geometry stays exact in the JSON; this is the brush, applied at draw time only.
    """
    if len(pts) < 2:
        return list(pts)
    out, s = [], 0.0
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        seg = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, int(seg / 22))
        for k in range(n):
            t = k / float(n)
            x = a[0] + (b[0] - a[0]) * t
            y = a[1] + (b[1] - a[1]) * t
            ph = (a[0] * 0.017 + a[1] * 0.031) % 6.283
            d = amp * math.sin((s + seg * t) * 0.035 + ph)
            if seg > 1e-6:
                x, y = x - (b[1] - a[1]) / seg * d, y + (b[0] - a[0]) / seg * d
            out.append((x, y))
        s += seg
    out.append(pts[-1])
    p0, p1 = out[0], out[1] if len(out) > 1 else out[0]
    e0 = PEN_OVER[0] + (abs(p0[0] + p0[1]) % 1.7)
    ln = math.hypot(p0[0] - p1[0], p0[1] - p1[1]) or 1.0
    out[0] = (p0[0] + (p0[0] - p1[0]) / ln * e0, p0[1] + (p0[1] - p1[1]) / ln * e0)
    pn, pm = out[-1], out[-2]
    e1 = PEN_OVER[0] + (abs(pn[0] + pn[1]) % (PEN_OVER[1] - PEN_OVER[0]))
    ln = math.hypot(pn[0] - pm[0], pn[1] - pm[1]) or 1.0
    out[-1] = (pn[0] + (pn[0] - pm[0]) / ln * e1, pn[1] + (pn[1] - pm[1]) / ln * e1)
    return out


# ------------------------------------------------------------------ expanding the helpers
def _bezier(p0, p1, p2, n=30):
    return [((1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * p1[0] + u * u * p2[0],
             (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * p1[1] + u * u * p2[1])
            for u in (i / float(n) for i in range(n + 1))]


def _dash_lines(pr):
    pts, on, off = pr["pts"], pr["on"], pr["off"]
    segs = [(a, b, math.hypot(b[0] - a[0], b[1] - a[1])) for a, b in zip(pts, pts[1:])]
    total = sum(s[2] for s in segs)
    if total <= 0:
        return []
    out, acc, drawing = [], 0.0, True
    for a, b, seg in segs:
        s = 0.0
        while s < seg:
            step = min(on if drawing else off, seg - s)
            q0 = (a[0] + (b[0] - a[0]) * s / seg, a[1] + (b[1] - a[1]) * s / seg)
            q1 = (a[0] + (b[0] - a[0]) * (s + step) / seg,
                  a[1] + (b[1] - a[1]) * (s + step) / seg)
            if drawing:
                u0, u1 = (acc + s) / total, (acc + s + step) / total
                span = pr["t1"] - pr["t0"]
                out.append(line(q0, q1, pr["w"], pr["c"],
                                (pr["t0"] + span * u0, pr["t0"] + span * u1), pr.get("al", 1.0),
                                pr.get("hd", 0)))
            s += step
            drawing = not drawing
        acc += seg
    return out


def _hatch_lines(pr):
    x0, y0 = pr["a"]
    x1, y1 = pr["b"]
    ang = math.radians(pr["ang"])
    ca, sa = math.cos(ang), math.sin(ang)
    diag = math.hypot(x1 - x0, y1 - y0)
    n = int(diag / max(1.0, pr["step"])) + 2
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    res = []
    for i in range(-n, n + 1):
        ox, oy = cx + ca * i * pr["step"], cy + sa * i * pr["step"]
        nx, ny = -sa, ca
        ax, ay = ox - nx * diag, oy - ny * diag
        bx, by = ox + nx * diag, oy + ny * diag
        dx, dy = bx - ax, by - ay
        lo, hi, ok = 0.0, 1.0, True
        for p, q in ((-dx, ax - x0), (dx, x1 - ax), (-dy, ay - y0), (dy, y1 - ay)):
            if abs(p) < 1e-9:
                if q < 0:
                    ok = False
                    break
            else:
                r = q / p
                if p < 0:
                    lo = max(lo, r)
                else:
                    hi = min(hi, r)
        if not ok or hi - lo <= 0.02:
            continue
        res.append((ax + dx * lo, (ax + dx * lo, ay + dy * lo), (ax + dx * hi, ay + dy * hi)))
    res.sort(key=lambda r: r[0])
    m = max(1, len(res))
    span = pr["t1"] - pr["t0"]
    return [line(q0, q1, pr["w"], pr["c"],
                 (pr["t0"] + span * i / m, pr["t0"] + span * (i + 1) / m), pr.get("al", 1.0))
            for i, (_, q0, q1) in enumerate(res)]


def expand(prims):
    """dash / hatch -> the eight core kinds, then sort by the stroke's first moment."""
    out = []
    for pr in prims:
        if pr["k"] == "dash":
            out.extend(_dash_lines(pr))
        elif pr["k"] == "hatch":
            out.extend(_hatch_lines(pr))
        else:
            out.append(dict(pr))
    out.sort(key=lambda r: (r["t0"], 0 if r.get("fill") else 1))
    return out


# ------------------------------------------------------------------ preset A: the hall
def blueprint_assemble(P):
    """A 27 x 12 m data hall assembled in four stages, at whatever size `w_m`/`h_m` name.

    Everything is a fraction of the hall box (so the label and the drawing are one measurement):
    envelope -> rack row + cooling plant -> the red feed bottleneck -> dimensions + wall hatch.
    """
    w_m = float(P.get("w_m", 27.0))
    h_m = float(P.get("h_m", 12.0))
    s = min(740.0 / w_m, (GROUND - ART_TOP - 62.0) / h_m)
    Wd, Hd = w_m * s, h_m * s
    left = -Wd / 2.0
    right = Wd / 2.0

    def X(f):
        return left + f * Wd

    def Y(f):
        return GROUND - f * Hd

    G = GROUND
    par = 1.078                                   # the roof step, as a fraction of h
    style = PARAPET = 0.078
    wl, hl = P.get("w_label") or f"{w_m:g} m", P.get("h_label") or f"{h_m:g} m"
    p = [
        line((left - 1.9 * s, G), (right + 1.9 * s, G), 4.6, "ink", (0.0, 0.05), hd=1),
        poly([(X(0), G), (X(0), Y(1)), (X(0.347), Y(1)), (X(0.347), Y(par)),
              (X(0.653), Y(par)), (X(0.653), Y(1)), (X(1), Y(1)), (X(1), G)],
             7.0, "ink", t=(0.04, 0.20), hd=1),
        poly([(X(0.016), Y(0.943)), (X(0.347), Y(0.943))], 3.0, "ink", t=(0.13, 0.18)),
        poly([(X(0.653), Y(0.943)), (X(0.985), Y(0.943))], 3.0, "ink", t=(0.15, 0.20)),
        poly([(X(0.363), Y(1.043)), (X(0.637), Y(1.043))], 2.4, "ink", t=(0.16, 0.21)),
    ]
    # server rack row: cabinets on a pitch, under their cable tray
    p.append(line((X(0.04), Y(0.34)), (X(0.562), Y(0.34)), 2.0, "mid", (0.235, 0.255)))
    for i in range(7):
        x0 = X(0.048 + i * 0.0825)
        w = 0.0615 * Wd
        a = 0.245 + 0.018 * i
        p.append(rect(x0, Y(0.30), x0 + w, Y(0.054), 3.4, "ink", "matte", (a, a + 0.032)))
        for f in (0.24, 0.185, 0.132):
            p.append(line((x0 + 0.11 * w, Y(f)), (x0 + 0.83 * w, Y(f)), 2.0, "ink",
                          (a + 0.028, a + 0.042)))
        p.append(dot(x0 + w / 2.0, Y(0.083), 0.10 * w, "ink", (a + 0.036, a + 0.046)))
    # cooling plant: a louvre bank and two fans
    cx0, cx1 = X(0.645), X(0.97)
    p.append(rect(cx0, Y(0.61), cx1, Y(0.054), 4.6, "ink", "matte", (0.31, 0.35), hd=1))
    for f in (0.57, 0.535, 0.50):
        p.append(line((cx0 + 0.06 * (cx1 - cx0), Y(f)), (cx1 - 0.06 * (cx1 - cx0), Y(f)),
                      2.0, "mid", (0.345, 0.365)))
    fan_r = 0.048 * Wd
    for fx in (X(0.727), X(0.827)):
        p.append(circ(fx, Y(0.30), fan_r, 4.0, "ink", t=(0.355, 0.385)))
        for ang in (24, 144, 264):
            a = math.radians(ang)
            p.append(line((fx, Y(0.30)), (fx + 0.75 * fan_r * math.cos(a),
                                          Y(0.30) + 0.75 * fan_r * math.sin(a)),
                          2.8, "ink", (0.372, 0.388)))
        p.append(circ(fx, Y(0.30), 0.20 * fan_r, 2.6, "ink", t=(0.378, 0.392)))
    p.append(line((X(0.655), Y(0.11)), (X(0.96), Y(0.11)), 2.0, "mid", (0.378, 0.392)))
    # the one red point: the feed, bottlenecked where it meets the hall
    p.append(line((left - 1.65 * s, Y(0.21)), (X(0), Y(0.21)), 3.6, "red", (0.52, 0.58)))
    p.append(line((X(0), Y(0.21)), (X(0.045), Y(0.21)), 1.8, "red", (0.57, 0.62)))
    p.append(dot(X(0), Y(0.21), 0.36 * s, "red", (0.59, 0.66)))
    # wall section hatch, then the dimensions
    p.append(hatch(X(0), Y(0.955), X(0.026), G - 4, 11.0, 45, 1.7, "mid", (0.78, 0.88)))
    p.append(line((X(0), G + 1.75 * s), (X(1), G + 1.75 * s), 2.2, "mid", (0.80, 0.855)))
    for f in (0.0, 1.0):
        p.append(line((X(f), G + 1.75 * s - 7), (X(f), G + 1.75 * s + 7), 2.2, "mid",
                      (0.80, 0.82)))
    p.append(line((right + 0.70 * s, Y(1)), (right + 0.70 * s, G), 2.2, "mid", (0.84, 0.885)))
    p.append(line((right + 0.70 * s - 9, Y(1)), (right + 0.70 * s + 9, Y(1)), 2.2, "mid",
                  (0.84, 0.855)))
    p.append(line((right + 0.70 * s - 9, G), (right + 0.70 * s + 9, G), 2.2, "mid",
                  (0.855, 0.87)))
    p.append(txt(X(0.5), G + 1.32 * s, wl, 28, "mid", "ms", 5, t=(0.86, 0.92)))
    p.append(txt(right + 0.95 * s, Y(0.5), hl, 28, "mid", "lm", 5, t=(0.88, 0.94)))
    return p


# ------------------------------------------------------------------ preset B: map -> subject
def _tower(cx, base_y, h, base_hw, waist_hw, arms, w=4.0, c="ink", t=(0.0, 1.0), ins=20.0):
    """A lattice pylon: tapered legs, X bracing, cross-arms with insulator strings.

    `arms` = [(y, half_width), ...] top to bottom.
    """
    t0, t1 = t
    span = t1 - t0
    out = []
    waist_y = arms[-1][0] + (base_y - arms[-1][0]) * 0.34
    top_y = base_y - h

    def hw(y):
        if y >= waist_y:
            r = (base_y - y) / max(1e-6, base_y - waist_y)
            return base_hw + (waist_hw - base_hw) * r
        r = (waist_y - y) / max(1e-6, waist_y - top_y)
        return waist_hw + (waist_hw * 0.42 - waist_hw) * min(1.0, r)

    out.append(poly([(cx - base_hw, base_y), (cx - waist_hw, waist_y),
                     (cx - hw(top_y) + 1, top_y)], w, c, t=(t0, t0 + span * 0.40), hd=1))
    out.append(poly([(cx + base_hw, base_y), (cx + waist_hw, waist_y),
                     (cx + hw(top_y) - 1, top_y)], w, c, t=(t0, t0 + span * 0.40), hd=1))
    floors = 5
    for i in range(floors):
        ya = base_y + (top_y + 26 - base_y) * (i / float(floors))
        yb = base_y + (top_y + 26 - base_y) * ((i + 1) / float(floors))
        a = 0.10 + 0.055 * i
        out.append(line((cx - hw(ya), ya), (cx + hw(yb), yb), w * 0.5, c,
                        (t0 + span * a, t0 + span * (a + 0.05))))
        out.append(line((cx + hw(ya), ya), (cx - hw(yb), yb), w * 0.5, c,
                        (t0 + span * (a + 0.025), t0 + span * (a + 0.075))))
        out.append(line((cx - hw(yb), yb), (cx + hw(yb), yb), w * 0.45, c,
                        (t0 + span * (a + 0.05), t0 + span * (a + 0.08))))
    out.append(poly([(cx - hw(top_y + 26), top_y + 26), (cx, top_y),
                     (cx + hw(top_y + 26), top_y + 26)], w, c,
                    t=(t0 + span * 0.38, t0 + span * 0.48), hd=1))
    for i, (ay, ahw) in enumerate(arms):
        a = 0.48 + 0.09 * i
        out.append(line((cx - ahw, ay), (cx + ahw, ay), w, c,
                        (t0 + span * a, t0 + span * (a + 0.07)), hd=1))
        for sx in (-1, 1):
            tx = cx + sx * ahw
            out.append(line((tx, ay), (tx, ay + ins), w * 0.6, c,
                            (t0 + span * (a + 0.05), t0 + span * (a + 0.09))))
            out.append(dot(tx, ay + ins, 4.6, c, (t0 + span * (a + 0.08), t0 + span * (a + 0.10))))
    return out


def _catenary(x0, y0, x1, y1, sag, n=16):
    return [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n + sag * 4 * (i / n) * (1 - i / n))
            for i in range(n + 1)]


def map_to_subject(P, rings=None, pin=None):
    """The country's silhouette and its red pin, a dashed wire off the pin, then the subject.

    `rings`/`pin` come from the engine's own `country_art` (the same asset
    `country_silhouette` draws), already fitted into the map's box in the station frame.
    """
    if not rings:
        return []
    p = [line((-436.0, GROUND), (436.0, GROUND), 4.6, "ink", (0.0, 0.05), hd=1)]
    for i, r in enumerate(rings):
        p.append(poly(r, 3.8, "ink", close=True, fill="matte",
                      t=(0.02 + 0.04 * i, 0.20 + 0.02 * i), hd=1))
    pxy = pin or (-290.0, 1035.0)
    p.append(circ(pxy[0], pxy[1], 16.0, 2.6, "red", t=(0.16, 0.20)))
    p.append(dot(pxy[0], pxy[1], 5.0, "red", (0.17, 0.22)))
    # the dashed wire: pin -> the top-left insulator of the pylon
    cx_t = 220.0
    arms = [(916.0, 140.0), (984.0, 112.0), (1052.0, 86.0)]
    end = (cx_t - arms[0][1] + 4, arms[0][0] + 22)
    lead = _bezier((pxy[0] + 14, pxy[1] - 6),
                   ((pxy[0] + end[0]) / 2.0 + 24, (pxy[1] + end[1]) / 2.0 - 26), end, 30)
    p.append(dash(lead, 16, 13, 3.6, "ink", (0.26, 0.44)))
    p.extend(_tower(cx_t, GROUND, 420.0, 78.0, 24.0, arms, 4.4, "ink", (0.36, 0.72), ins=24))
    for i, (ay, ahw) in enumerate(arms):
        a = 0.78 + 0.04 * i
        p.append(poly(_catenary(cx_t + ahw, ay + 20, 505.0, ay + 46, 30), 2.2, "ink",
                      t=(a, a + 0.09)))
    return p


# ------------------------------------------------------------------ preset D: the scale
_ITEM_W = {"person": 0.6, "box": 13.0, "tower": 9.0, "hall": 31.0}
ITEM_W = _ITEM_W          # a default width per kind, in metres
ITEM_KINDS = tuple(_ITEM_W)


def _person(x0, w, h, t, c="red"):
    """A figure, 2 m, drawn as a filled pictogram — the way the engine draws a body.

    At 42 m of pylon a person is ~20 px tall, and five hairlines at that size read as a stray
    mark. Filled, the same 20 px is unmistakably a body — and a body is the whole point of a
    scale line: it is the thing every other height is read against.
    """
    cx = x0 + w / 2.0
    feet = GROUND
    hr = max(1.8, h * 0.125)
    head_y = feet - h + hr
    sh = feet - h * 0.76
    hip = feet - h * 0.44
    lw = max(1.8, h * 0.055)
    t0, t1 = t
    a, b = t0, t0 + (t1 - t0) * 0.55
    sw = max(3.0, h * 0.20)
    return [circ(cx, head_y, hr, 1.6, c, "red" if c == "red" else None, (a, a + (b - a) * 0.4)),
            poly([(cx - sw, sh), (cx + sw, sh), (cx + sw * 0.72, hip), (cx - sw * 0.72, hip)],
                 1.4, c, close=True, fill=("red" if c == "red" else None), t=(a, b)),
            line((cx - sw * 0.74, sh), (cx - sw * 1.55, sh + (hip - sh) * 0.75), lw, c,
                 (a, b)),
            line((cx + sw * 0.74, sh), (cx + sw * 1.55, sh + (hip - sh) * 0.75), lw, c,
                 (a, b)),
            line((cx - sw * 0.30, hip), (cx - sw * 0.55, feet), lw, c, (t0, t1)),
            line((cx + sw * 0.30, hip), (cx + sw * 0.55, feet), lw, c, (t0, t1))]


def _block(x0, w, h, t, c="ink"):
    """A building: its outline, then the window grid (mid), drawn after the shell is closed."""
    x1, y0 = x0 + w, GROUND - h
    t0, t1 = t
    out = [rect(x0, y0, x1, GROUND, max(3.0, w * 0.045), c, "matte", (t0, t0 + (t1 - t0) * 0.50),
                hd=1)]
    rows, cols = 6, 2
    for ci in range(cols):
        for ri in range(rows):
            wx0 = x0 + w * (0.13 + 0.42 * ci)
            wy0 = y0 + h * (0.07 + 0.145 * ri)
            a = t0 + (t1 - t0) * (0.46 + 0.005 * (ci * rows + ri))
            out.append(rect(wx0, wy0, wx0 + w * 0.32, wy0 + h * 0.075, max(1.4, w * 0.016),
                            "mid", t=(a, a + (t1 - t0) * 0.03)))
    out.append(line((x0 + w * 0.08, y0 + h * 0.03), (x1 - w * 0.08, y0 + h * 0.03),
                    max(1.8, w * 0.02), c, (t0 + (t1 - t0) * 0.40, t0 + (t1 - t0) * 0.50)))
    return out


def _hall(x0, w, h, t, c="ink"):
    """A data hall in section: roof step, rooftop unit, five bays."""
    x1 = x0 + w
    y0 = GROUND - h
    t0, t1 = t
    return [poly([(x0, GROUND), (x0, y0 + 0.06 * h), (x0 + 0.05 * w, y0),
                  (x1 - 0.05 * w, y0), (x1, y0 + 0.06 * h), (x1, GROUND)],
                 max(4.0, w * 0.021), c, t=(t0, t0 + (t1 - t0) * 0.72), hd=1)]


def scale_metaphor(P):
    """One ground line and one scale: each subject is drawn in order, so the last one is read
    against the first. Heights are metres; the scale is the one that fits both the band's
    height and its width, and it is the same number for every item.
    """
    items = P["items"]
    gap = float(P.get("gap_m", 2.4))
    max_m = max(float(it["m"]) for it in items)
    tot_w = sum(float(it.get("w_m") or _ITEM_W[it["kind"]]) for it in items) + gap * (len(items) - 1)
    s = min(900.0 / tot_w, (GROUND - ART_TOP - 12.0) / max_m)
    p = [line((-436.0, GROUND), (436.0, GROUND), 4.6, "ink", (0.0, 0.05), hd=1)]
    x = -tot_w * s / 2.0
    slots = []
    n = len(items)
    # person+block are the opening pair (they are the human scale), then the pylon, then the hall:
    # the staggers overlap so the first two are both on paper by a fifth of the sentence
    starts = (0.02, 0.08, 0.34, 0.56, 0.70)
    for i, it in enumerate(items):
        w = float(it.get("w_m") or _ITEM_W[it["kind"]]) * s
        h = float(it["m"]) * s
        a = starts[min(i, len(starts) - 1)]
        b = min(0.97, a + 0.22)
        kind = it["kind"]
        if kind == "person":
            p.extend(_person(x, w, h, (a, b)))
        elif kind == "box":
            p.extend(_block(x, w, h, (a, b)))
        elif kind == "tower":
            arms = [(GROUND - h + h * 0.07, w * 0.84), (GROUND - h + h * 0.18, w * 0.68),
                    (GROUND - h + h * 0.29, w * 0.54)]
            p.extend(_tower(x + w / 2.0, GROUND, h, w * 0.52, w * 0.15, arms,
                            max(2.4, w * 0.036), "mid", (a, b), ins=w * 0.15))
        elif kind == "hall":
            p.extend(_hall(x, w, h, (a, b)))
            p.extend([rect(x + 0.38 * w, GROUND - h - 0.09 * h, x + 0.62 * w, GROUND - h,
                           max(2.0, w * 0.010), "ink", "matte",
                           (a + (b - a) * 0.55, b))])
            for k in range(5):
                xx = x + w * (k + 0.5) / 5.0
                p.append(line((xx, GROUND - h + 0.07 * h), (xx, GROUND - 6),
                              max(2.0, w * 0.008), "ink",
                              (a + (b - a) * (0.62 + 0.03 * k), b)))
        slots.append((x, w, h, it.get("label") or ""))
        x += w + gap * s
    # labels under their own feet, and one dashed guide at the tallest top
    for (sx, sw, sh, lab) in slots:
        if lab:
            p.append(txt(sx + sw / 2.0, GROUND + 52, lab, 24, "mid", "ms", 5, t=(0.86, 0.94)))
    tall = max(slots, key=lambda q: q[2])
    gy = GROUND - tall[2]
    gx0 = tall[0] + tall[1] + 8
    p.append(dash([(gx0, gy), (432.0, gy)], 12, 10, 1.8, "mid", (0.88, 0.94)))
    for xx in (gx0, 432.0):
        p.append(line((xx, gy - 7), (xx, gy + 7), 1.6, "mid", (0.88, 0.90)))
    return p


def preset_prims(name, P, rings=None, pin=None):
    """The primitives of one preset, in the station frame (x from the station centre)."""
    if name == "blueprint_assemble":
        return blueprint_assemble(P)
    if name == "map_to_subject":
        return map_to_subject(P, rings, pin)
    if name == "scale_metaphor":
        return scale_metaphor(P)
    raise ValueError(f"sketch_prop: unknown preset {name!r} (one of {list(PRESETS)})")


# ------------------------------------------------------------------ measuring the page
def _text_size(pr):
    return max(4, int(round(pr.get("size", 26))))


def text_box(pr):
    """The box a label claims, measured with the face it is drawn in (no render needed)."""
    from . import draw as D
    from . import config
    size = _text_size(pr)
    s = pr["s"]
    track = float(pr.get("track") or 0.0)
    if pr.get("font") == "title" or size >= 40:
        f = D.font(config.F_PILL, size)
        w = f.getlength(s)
    else:
        f = D.font(config.F_LABEL, size)
        w = f.getlength(s) + track * max(0, len(s) - 1)
    anchor = pr.get("anchor") or "ms"
    x, y = pr["at"]
    x0 = x - (w if anchor[0] == "r" else (w / 2.0 if anchor[0] == "m" else 0.0))
    return [x0, y - size * 0.80, x0 + w, y + size * 0.20]


def _stroke_pts(pr):
    """The polyline a stroke's ink follows (open), for distance tests."""
    k = pr["k"]
    if k == "line":
        return [tuple(pr["a"]), tuple(pr["b"])]
    if k == "poly":
        pts = [tuple(q) for q in pr["pts"]]
        return pts + [pts[0]] if pr.get("close") else pts
    if k == "rect":
        (x0, y0), (x1, y1) = pr["a"], pr["b"]
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    if k in ("circ", "arc"):
        cx, cy = pr["c0"]
        r = pr["r"]
        if k == "circ":
            a0, a1 = -math.pi / 2.0, -math.pi / 2.0 + 2 * math.pi
        else:
            a0, a1 = math.radians(pr["a0"]), math.radians(pr["a1"])
        n = 48
        return [(cx + r * math.cos(a0 + (a1 - a0) * i / n),
                 cy + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
    if k == "scan":
        return [(pr["x0"], pr["y0"]), (pr["x0"], pr["y1"])]
    if k == "dot":
        return [(pr["c0"][0], pr["c0"][1])]
    return []


def _seg_dist(p, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 <= 1e-9:
        return math.hypot(p[0] - ax, p[1] - ay)
    t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
    return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))


def _box_seg_gap(box, a, b):
    """Distance from a box to a segment (0 when the segment crosses it)."""
    x0, y0, x1, y1 = box
    for q in (a, b):
        if x0 <= q[0] <= x1 and y0 <= q[1] <= y1:
            return 0.0
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    for p in corners:
        if _seg_dist(p, a, b) <= 0.001:
            return 0.0
    best = min([_seg_dist(a, corners[i], corners[i + 1]) for i in range(4)] +
               [_seg_dist(b, corners[i], corners[i + 1]) for i in range(4)] +
               [min(_seg_dist(q, a, b) for q in corners)])
    # a segment and a box can also interleave without a corner inside: test the crossing
    for i in range(4):
        if _cross(a, b, corners[i], corners[i + 1]):
            return 0.0
    return best


def _cross(a, b, c, d):
    def o(p, q, r):
        v = (q[1] - p[1]) * (r[0] - q[0]) - (q[0] - p[0]) * (r[1] - q[1])
        return 0 if abs(v) < 1e-9 else (1 if v > 0 else -1)
    o1, o2, o3, o4 = o(a, b, c), o(a, b, d), o(c, d, a), o(c, d, b)
    return o1 != o2 and o3 != o4


def layout(prims):
    """The drawing's box and every label box, measured from the primitives alone."""
    xs, ys = [], []
    texts = []
    for pr in prims:
        k = pr["k"]
        if k in ("line", "poly", "rect", "scan"):
            for q in _stroke_pts(pr):
                xs.append(q[0])
                ys.append(q[1])
        elif k in ("circ", "arc"):
            cx, cy = pr["c0"]
            r = pr["r"]
            xs.extend([cx - r, cx + r])
            ys.extend([cy - r, cy + r])
        elif k == "dot":
            cx, cy = pr["c0"]
            xs.extend([cx - pr["r"], cx + pr["r"]])
            ys.extend([cy - pr["r"], cy + pr["r"]])
        elif k == "text":
            b = text_box(pr)
            xs.extend([b[0], b[2]])
            ys.extend([b[1], b[3]])
            texts.append({"s": pr["s"], "box": b, "size": _text_size(pr)})
    if not xs:
        return {"box": [0, 0, 0, 0], "texts": [], "prims": prims}
    box = [min(xs) - 6, min(ys) - 6, max(xs) + 6, max(ys) + 6]
    return {"box": box, "texts": texts, "prims": prims}


def text_overlaps(texts, pad=2.0):
    """Pairs of label boxes that touch — the same rule `text_qc` applies to the canvas."""
    bad = []
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            a, b = texts[i]["box"], texts[j]["box"]
            if not (a[2] + pad <= b[0] or b[2] + pad <= a[0]
                    or a[3] + pad <= b[1] or b[3] + pad <= a[1]):
                bad.append([texts[i]["s"], texts[j]["s"], round(a[0]), round(b[0])])
    return bad


def clearance(prims, texts=None):
    """For each label, the distance to the nearest stroke (0 = a label sits on a line)."""
    L = layout(prims) if texts is None else {"texts": texts}
    strokes = [pr for pr in prims if pr["k"] in STROKE_KINDS]
    out = []
    for tx in L["texts"]:
        best = 1e9
        for pr in strokes:
            pts = _stroke_pts(pr)
            r = pr.get("r") if pr["k"] in ("circ", "arc", "dot") else 0.0
            for a, b in zip(pts, pts[1:]):
                best = min(best, _box_seg_gap(tx["box"], a, b) - (r or 0.0))
                if best <= 0:
                    break
            if best <= 0:
                break
        out.append({"s": tx["s"], "gap": round(best, 1)})
    return out


# ------------------------------------------------------------------ the renderer
def draw(p, prims, u, alpha=1.0, gate=True, t=0.0, ox=0.0):
    """Draw the primitives up to `u` (0-1 on the sentence's clock) with the pen.

    `ox` shifts the station frame to the world (the station's own x); nothing else about the
    drawing depends on where the station is.
    """
    def X(x):
        return x + ox

    for pr in prims:
        span = max(1e-6, pr["t1"] - pr["t0"])
        f = ease((u - pr["t0"]) / span)
        if f <= 0.002:
            continue
        k = pr["k"]
        col = TONES.get(pr.get("c", "ink"), INK)
        w = max(1.0, float(pr.get("w", 3.0)))
        a = alpha * float(pr.get("al", 1.0))
        if k in ("line", "poly"):
            pts = [(X(q[0]), q[1]) for q in ([pr["a"], pr["b"]] if k == "line" else pr["pts"])]
            closed = bool(k == "poly" and pr.get("close"))
            if pr.get("fill"):
                fa = fill_alpha(f)
                if fa > 0.01:
                    p.polygon(pts, TONES[pr["fill"]], a * fa)
            seq = pts + [pts[0]] if closed else pts
            seq = cut_path(seq, f)
            if seq and len(seq) >= 2:
                if pr.get("hd") and not closed:
                    seq = hand(seq)
                p.path(seq, col, w, a)
                for q in (seq[0], seq[-1]):
                    p.disc(q[0], q[1], w / 2.0, col, a)
        elif k == "rect":
            (x0, y0), (x1, y1) = pr["a"], pr["b"]
            if pr.get("fill"):
                fa = fill_alpha(f)
                if fa > 0.01:
                    p.rect(X(x0), y0, X(x1), y1, TONES[pr["fill"]], a * fa)
            seq = [(X(x0), y0), (X(x1), y0), (X(x1), y1), (X(x0), y1), (X(x0), y0)]
            seq = cut_path(seq, f)
            if seq and len(seq) >= 2:
                p.path(seq, col, w, a)
                for q in (seq[0], seq[-1]):
                    p.disc(q[0], q[1], w / 2.0, col, a)
        elif k == "circ":
            cx, cy = X(pr["c0"][0]), pr["c0"][1]
            r = pr["r"]
            if pr.get("fill"):
                fa = fill_alpha(f)
                if fa > 0.01:
                    p.disc(cx, cy, r, TONES[pr["fill"]], a * fa)
            n = max(28, int(r * 1.2))
            ring = [(cx + r * math.cos(-math.pi / 2.0 + 2 * math.pi * i / n),
                     cy + r * math.sin(-math.pi / 2.0 + 2 * math.pi * i / n))
                    for i in range(n + 1)]
            ring = cut_path(ring, f)
            if ring and len(ring) >= 2:
                p.path(ring, col, w, a)
        elif k == "arc":
            cx, cy = X(pr["c0"][0]), pr["c0"][1]
            r = pr["r"]
            a0, a1 = math.radians(pr["a0"]), math.radians(pr["a1"])
            n = max(16, int(abs(pr["a1"] - pr["a0"]) * r / 60.0))
            pts = [(cx + r * math.cos(a0 + (a1 - a0) * i / n),
                    cy + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
            pts = cut_path(pts, f)
            if pts and len(pts) >= 2:
                p.path(pts, col, w, a)
        elif k == "dot":
            r = pr["r"] * math.sqrt(min(1.0, f * 1.6))
            p.disc(X(pr["c0"][0]), pr["c0"][1], r, col, a)
        elif k == "scan":
            x = X(pr["x0"] + (pr["x1"] - pr["x0"]) * f)
            p.line((x, pr["y0"]), (x, pr["y1"]), col, w, a)
            for yy in (pr["y0"], pr["y1"]):
                p.line((x - 10, yy), (x + 10, yy), col, w, a)
        elif k == "text":
            fade = a * min(1.0, f * 1.4)
            if fade <= 0.02:
                continue
            size = _text_size(pr)
            at = (X(pr["at"][0]), pr["at"][1])
            if pr.get("font") == "title" or size >= 40:
                p.text(at, pr["s"], size, col, pr.get("anchor") or "ms", fade, t, "sketch", gate)
            else:
                p.tracked(at, pr["s"], size, col, fade, float(pr.get("track") or 0.0),
                          pr.get("anchor") or "ms", t, gate, "sketch")


def drawn(prims, u):
    """How many strokes the pen has started at `u` (the gate that proves the drawing grows)."""
    return sum(1 for pr in prims if u >= pr["t0"])


def _prim_len(pr):
    k = pr["k"]
    if k == "line":
        return math.hypot(pr["b"][0] - pr["a"][0], pr["b"][1] - pr["a"][1])
    if k == "poly":
        pts = [tuple(q) for q in pr["pts"]] + ([tuple(pr["pts"][0])] if pr.get("close") else [])
        return _plen(pts)
    if k == "rect":
        (x0, y0), (x1, y1) = pr["a"], pr["b"]
        return 2 * (abs(x1 - x0) + abs(y1 - y0))
    if k == "circ":
        return 2 * math.pi * pr["r"]
    if k == "arc":
        return abs(math.radians(pr["a1"] - pr["a0"])) * pr["r"]
    if k == "scan":
        return abs(pr["y1"] - pr["y0"])
    return 0.0


def ink(prims, u):
    """The share of the drawing's own stroke length the pen has laid down at `u`.

    Stroke COUNT is a poor measure for a map (one ring is one stroke of a thousand points); this
    is the length, so "how much of the subject exists" is the same question whether the subject
    is three lines or a coastline.
    """
    total = sum(_prim_len(pr) for pr in prims)
    if total <= 0:
        return 0.0
    got = 0.0
    for pr in prims:
        span = max(1e-6, pr["t1"] - pr["t0"])
        got += _prim_len(pr) * ease((u - pr["t0"]) / span)
    return got / total
