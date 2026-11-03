"""Writes shotlib/objects/foldable_hinge.json: a GENERIC book-style foldable phone (no brand, no logo, no camera bump),
units = cm, fold axis = Y, screen faces +z when open, closed = both halves stand up (screen inside, phone on its spine).
Mechanism follows public teardown/CT descriptions of the 2026 iPhone Duo hinge (iFixit teardown, HTX CT scan via
iClarified, AppleInsider): the screen's bend zone curls into a teardrop/"waterdrop" when closed (CT ~3.85 mm), a chain of
watch-band links supports it, synchronising gears keep both halves at the same angle, springs press on cams for friction
so it holds at 15-145 deg. Apple: "over a hundred" hinge components. Our geometry is illustrative, not a replica.
Times are master-timeline seconds (T) stored as u = t / T for the `assembly` template."""
import json, math, pathlib
T = 38.4
u = lambda t: round(t / T, 5)
TEAL, AMBER = [0.015, 0.28, 0.30], [0.90, 0.52, 0.10]
TI = dict(color=[0.62, 0.60, 0.575], metal=0.92, rough=0.24, env_k=1.25)          # brushed-titanium rails/back          # warm titanium grey halves
CHROME = dict(color=[0.80, 0.82, 0.85], metal=1.0, rough=0.22)
LINKM = dict(color=[0.40, 0.42, 0.45], metal=1.0, rough=0.3)
BRASS = dict(color=[0.66, 0.38, 0.055], metal=1.0, rough=0.33)
GLASS = dict(color=[0.025, 0.03, 0.035], metal=0.2, rough=0.06, emit=[0.10, 0.85, 0.90], env_k=1.4)
W, H, HS, TB, TS = 6.0, 12.0, 11.6, 0.45, 0.03       # half width, body height, screen height, body / screen thickness
LC2, LN, BETA = 0.43, 0.17, 55.0                      # bend zone (per side): arc half-length, neck length, neck counter-bend
LB = LC2 + LN

# ---------------- fold-angle schedule: phi = per-half angle (0 open flat, 90 closed); open angle = 180 - 2 phi ----------------
def ang(open_deg): return (180 - open_deg) / 2
# v3 (owner 2026-11-03 22:28 KST: full hs_003-style script, ~11 lines): build order = core -> links -> cable -> spine -> halves -> screen,
# then mechanism: sync fold, SLOW close into the teardrop (end-on hold), slow 90 / 145 holds with cams squeezing springs,
# sweep toward 15 deg, magnet snap, then one real-speed open/close.
SLOW = 3.4
HERO_PHI = 55
PHI = [(0, HERO_PHI), (1.0, HERO_PHI), (2.5, 0),   # hero: half-open, lit wallpaper (+ crack line), held ~1 s, then bursts
       (17.2, 0), (18.8, 40), (19.2, 40), (19.2 + SLOW, 90),     # sync fold, slow close (teardrop)
       (28.8, 90), (30.0, HERO_PHI), (T, HERO_PHI)]               # closed: support bar presses (hot spot); reopen: crack, snapped link, loop
CLOSED_AT = [19.2 + SLOW]
def sm(x): return x * x * (3 - 2 * x)
def phi_at(t):
    for (a, pa), (b, pb) in zip(PHI, PHI[1:]):
        if a <= t <= b: return pa + (pb - pa) * (sm((t - a) / (b - a)) if b > a else 1)
    return PHI[-1][1]
# sample times: every 0.1 s while moving, endpoints of every hold
TS_ = sorted({round(t, 3) for (a, pa), (b, pb) in zip(PHI, PHI[1:]) for t in ([a, b] if pa == pb else [a + (b - a) * k / max(2, round((b - a) / 0.1)) for k in range(max(2, round((b - a) / 0.1)) + 1)])})

def curve(phi, n=240):
    """right half of the bend zone: list of (sigma, x, z, theta_rad) from the bulb bottom (origin) out to the panel joint."""
    s = (phi / 90) ** 1.5; A, B = math.radians(phi + BETA * s), math.radians(BETA * s)
    out, x, z, ds = [(0.0, 0.0, 0.0, 0.0)], 0.0, 0.0, LB / n
    for i in range(n):
        sg = (i + 0.5) * ds; th = A * sg / LC2 if sg < LC2 else A - B * (sg - LC2) / LN
        x += math.cos(th) * ds; z += math.sin(th) * ds; out.append(((i + 1) * ds, x, z, th))
    return out
def at_sigma(c, sg):
    for p, q in zip(c, c[1:]):
        if p[0] <= sg <= q[0]: f = (sg - p[0]) / (q[0] - p[0]); return [p[i] + (q[i] - p[i]) * f for i in (1, 2, 3)]
    return list(c[-1][1:])
def pose(sg, phi, side, d=0.0):
    """world (x, z, ry_deg) of a point at arc sigma (>=0) on side +1 (right) / -1 (left), offset d along the back normal."""
    x, z, th = at_sigma(curve(phi), sg)
    x, z = x + d * math.sin(th), z - d * math.cos(th)
    return side * x, z, -side * math.degrees(th)
def keyed(sg, side, d=0.0, y=0.0):
    x0, z0, r0 = pose(sg, 0, side, d); keys = []
    for t in TS_:
        x, z, r = pose(sg, phi_at(t), side, d); keys.append([u(t), [round(x - x0, 4), 0, round(z - z0, 4)], [0, round(r - r0, 3), 0]])
    keys.append([1, keys[-1][1], keys[-1][2]])
    return [x0, y, z0], [0, r0, 0], keys
def spin(side, k=1.0):   # gear / cam spin with its half (meshing pair turns opposite)
    ks = [[u(t), [0, 0, 0], [0, round(-side * k * phi_at(t), 3), 0]] for t in TS_]; return ks + [[1, ks[-1][1], ks[-1][2]]]

AT = dict(shafts=3.1, gears=3.6, cams=4.5, springs=5.2, links=7.1, cable=10.3, spine=11.9, right_body=13.5, left_body=13.8, screen=14.6, right_panel=15.0, left_panel=15.2)
FLY = u(0.7)
parts, actions = [], []
def add(name, geo, mat, pos, rot, at, explode, explode_rot=None, keys=None, sub=None, fly=FLY, **kw):
    p = dict(name=name, geo=geo, **mat, pos=pos, rot=rot, explode=explode, at=u(at), fly=fly, **kw)
    if explode_rot: p["explode_rot"] = explode_rot
    if sub: p["sub"] = sub
    parts.append(p)
    if keys: actions.append(dict(parts=[name], move=keys, ease="linear"))
# --- hinge core: shafts, sync gears, cams, springs (both ends), inside the spine cover
GZ, GX = -0.38, 0.16
for side, sn in ((1, "r"), (-1, "l")):
    add(f"shaft_{sn}", dict(type="cyl", r=0.035, h=11.2), CHROME, [side * GX, 5.6, GZ], [90, 0, 0], AT["shafts"] + (0.15 if side < 0 else 0), [side * 0.6, -1.0, -0.9])
    for e, ey in (("f", -1), ("b", 1)):
        add(f"gear_{sn}{e}", dict(type="gear", r=0.16, teeth=10, tooth=0.035, h=0.12, hole=0.036), BRASS, [side * GX, ey * 5.52 if ey < 0 else 5.52, GZ],
            [90, 0, 0] if ey < 0 else [-90, 0, 0], AT["gears"] + (0.15 if side < 0 else 0) + (0.3 if ey > 0 else 0), [side * 0.9, ey * 1.6, 0.9], [0, 0, 40], keys=spin(side))
        cam = [[0.11 + 0.045 * math.cos(2 * math.pi * k / 24) for k in range(24)]]
        add(f"cam_{sn}{e}", dict(type="extrude", shape=[[round(r * math.cos(2 * math.pi * k / 24), 4), round(r * math.sin(2 * math.pi * k / 24), 4)] for k, r in enumerate(cam[0])], depth=0.1),
            dict(color=AMBER, metal=0.3, rough=0.35), [side * GX, ey * 4.87 if ey < 0 else 4.87, GZ], [90, 0, 0] if ey < 0 else [-90, 0, 0],
            AT["cams"] + (0.15 if side < 0 else 0) + (0.3 if ey > 0 else 0), [side * 0.8, ey * 1.2, 1.1], [0, 0, 60])
        add(f"spring_{sn}{e}", dict(type="helix", r=0.07, wire=0.014, h=0.55, turns=7), CHROME, [side * GX, ey * 4.3, GZ], [90, 0, 0] if ey < 0 else [-90, 0, 0],
            AT["springs"] + (0.15 if side < 0 else 0) + (0.3 if ey > 0 else 0), [side * 0.7, ey * 0.8, 1.3])
        # cams turn with the half and ride on the spring: spring squeezes mid-travel, relaxes in the open/closed detents
        sc = [[u(t), [1, 1, round(1 - 0.3 * math.sin(math.radians(2 * phi_at(t))), 4)]] for t in TS_]; sc.append([1, sc[-1][1]])
        actions.append(dict(parts=[f"spring_{sn}{e}"], scale=sc, ease="linear"))
        ck = [[k[0], [0, round(-ey * 0.55 * (1 - sc[i][1][2]), 4), 0], k[2]] for i, k in enumerate(spin(side, 0.5))]
        actions.append(dict(parts=[f"cam_{sn}{e}"], move=ck, ease="linear"))
# --- watch-band link chain under the bend zone (follows the curve, offset to the back side)
for i, sg in enumerate([-0.48, -0.32, -0.16, 0.0, 0.16, 0.32, 0.48]):
    side = 1 if sg >= 0 else -1; pos, rot, keys = keyed(abs(sg), side, d=0.11)
    add(f"link_{i}", dict(type="box", size=[0.15, 11.2, 0.06], bevel=0.02), {**LINKM, **({"emit": [0.95, 0.06, 0.01]} if i == 3 else {})}, pos, rot, AT["links"] - 0.4 + 0.13 * i, [0.5 * (i - 3) + (1.8 if i >= 3 else -1.8), 0.5, -2.2], keys=keys)
# middle link snaps at a notch (CuriousHagi teardown/repro): jolt + red glow on link_3
actions.append(dict(parts=["link_3"], move=[[0, [0, 0, 0], [0, 0, 0]], [u(32.2), [0, 0, 0], [0, 0, 0]], [u(32.32), [0, 0, -0.035], [0, 9, 0]], [1, [0, 0, -0.035], [0, 9, 0]]], ease="out"))
actions.append(dict(parts=["link_3"], emit=[[0, 0], [u(31.6), 0], [u(32.2), 1.1], [u(35.4), 1.1], [u(36.4), 0], [1, 0]]))
# --- centre support bar under the middle of the screen. iFixit SUSPECTS it does not drop down far enough as the screen
# folds -> stress hot spot where the cable gap meets the central support. Shown: it rises into the folded screen (red glow).
add("support_bar", dict(type="box", size=[0.42, 11.0, 0.05], bevel=0.012), dict(color=[0.35, 0.33, 0.33], metal=0.9, rough=0.3, emit=[0.95, 0.06, 0.01]),
    [0, 0, -0.058], [0, 0, 0], 7.95, [0, -0.6, -2.0], fly=u(0.6))
actions.append(dict(parts=["support_bar"], move=[[0, [0, 0, 0]], [u(25.3), [0, 0, 0]], [u(26.3), [0, 0, 0.03]], [u(28.6), [0, 0, 0.03]], [u(29.4), [0, 0, 0]], [1, [0, 0, 0]]], ease="sine"))
actions.append(dict(parts=["support_bar"], emit=[[0, 0], [u(25.6), 0], [u(26.4), 1.1], [u(28.6), 1.1], [u(29.2), 0], [1, 0]]))
# --- spine / hinge cover (x-rays during the mechanism so the gears, cams and springs stay readable)
add("spine", dict(type="box", size=[0.94, 12.0, 0.36], bevel=0.16), dict(color=[0.44, 0.43, 0.42], metal=0.9, rough=0.28, env_k=1.2), [0, 0, -0.40], [0, 0, 0], AT["spine"], [4.2, 0.5, 2.6])   # arrives from above-right: clear of the low cable camera
# --- accordion-pleated flex cable across the gap (iFixit): a short copper ribbon under the links, pleats along the bend
def cable_profile(phi, n=49):
    out = []
    for k in range(n):
        sg = -LB + 2 * LB * k / (n - 1); side = 1 if sg >= 0 else -1
        out += [round(v, 4) for v in pose(abs(sg), phi, side, d=0.168 + 0.012 * math.sin(2 * math.pi * sg / 0.1))[:2]]
    return out
ck_ = [[u(t), cable_profile(phi_at(t))] for t in TS_]; ck_.append([1, ck_[-1][1]])
add("cable", dict(type="ribbon", h=1.0, thick=0.012, keys=ck_), dict(color=[0.78, 0.45, 0.16], metal=0.7, rough=0.3, side="double"), [0, -3.6, 0], [0, 0, 0], AT["cable"], [0, -1.2, -1.6], fly=u(0.7))
# generic camera plateau with three lenses (no logo) on the right half's back, near the -y end (hero camera side)
ZB = -TS - TB - 0.002
LENS = dict(color=[0.015, 0.018, 0.03], metal=0.4, rough=0.04, env_k=2.0)
BUMP = [dict(geo=dict(type="box", size=[2.0, 2.0, 0.12], bevel=0.3), pos=[-(W - 1.35), -4.4, ZB - 0.05], color=[0.55, 0.54, 0.53], metal=0.6, rough=0.3, env_k=1.3)]
for lx, ly in ((-(W - 1.8), -3.95), (-(W - 1.8), -4.85), (-(W - 0.9), -4.4)):
    BUMP += [dict(geo=dict(type="cyl", r=0.34, h=0.1), pos=[lx, ly, ZB - 0.1], rot=[180, 0, 0], **LENS),
             dict(geo=dict(type="torus", r=0.36, tube=0.045), pos=[lx, ly, ZB - 0.17], color=[0.80, 0.82, 0.85], metal=1.0, rough=0.18)]
BUMP += [dict(geo=dict(type="sphere", r=0.11), pos=[-(W - 0.9), -3.75, ZB - 0.1], color=[0.95, 0.9, 0.75], rough=0.3)]
# --- halves (body) and screen panels attach at the end of the bend zone
for side, sn in ((1, "right"), (-1, "left")):
    pos, rot, keys = keyed(LB, side)
    add(f"{sn}_body", dict(type="sphere", r=0.001), TI, pos, rot, AT[f"{sn}_body"], [side * 5.0, 0.0, -1.5], [0, side * -14, 0], keys=keys,
        sub=[dict(geo=dict(type="box", size=[W, H, TB], bevel=0.14), pos=[side * W / 2, 0, -TS - TB / 2 - 0.002], **TI),
             dict(geo=dict(type="box", size=[0.05, H - 1.6, TB * 0.55], bevel=0.02), pos=[side * (W + 0.005), 0, -TS - TB / 2 - 0.002], color=[0.50, 0.49, 0.48], metal=0.8, rough=0.3)]
            + (BUMP if side < 0 else []), fly=u(0.8))   # magnet strip (+ camera bump on the right half's back)
    pos, rot, keys = keyed(LB, side)
    add(f"{sn}_panel", dict(type="sphere", r=0.001), GLASS, pos, rot, AT[f"{sn}_panel"], [side * 1.0, 0.0, 3.2], keys=keys,
        sub=[dict(geo=dict(type="box", size=[W - 0.16, HS, TS]), pos=[side * (W - 0.16) / 2, 0, -0.013], **{**GLASS, "emit_map": "/project/assets/textures/hs005/wallpaper_generic.png"})], fly=u(0.6), emitStrength=0)
# --- bendable screen zone: ONE continuous ribbon (template geo 'ribbon') whose cross-section follows the bend curve
NP = 41
EXT = 0.02
def profile(phi):
    out = []
    for k in range(NP):
        sg = -LB + 2 * LB * k / (NP - 1); side = 1 if sg >= 0 else -1; x, z, th = pose(abs(sg), phi, side, d=-0.002)
        if k in (0, NP - 1): q = math.radians(abs(th)); x, z = x + side * EXT * math.cos(q), z + EXT * math.sin(q)   # run onto the panels: no seam
        out += [round(x, 4), round(z, 4)]
    return out
rk = [[u(t), profile(phi_at(t))] for t in TS_]; rk.append([1, rk[-1][1]])
add("screen", dict(type="ribbon", h=HS, thick=TS, keys=rk), {**GLASS, "side": "double"}, [0, 0, 0], [0, 0, 0], AT["screen"], [0, 0, 2.6], fly=u(0.6))
SEGS = ["screen"]
GEARS = [p["name"] for p in parts if p["name"].startswith("gear_")]
CAMS = [p["name"] for p in parts if p["name"].startswith("cam_")]
MAGS = ["right_body", "left_body"]
actions += [
 dict(parts=["spine"], alpha=[[0, 1], [u(16.6), 1], [u(17.2), 0.22], [u(35.6), 0.22], [u(36.4), 1], [1, 1]]),
 dict(parts=GEARS, emit=[[0, 0], [u(17.2), 0], [u(17.5), 0.55], [u(18.8), 0.55], [u(19.2), 0], [1, 0]]),
 dict(parts=SEGS, emit=[[0, 0.22], [u(0.9), 0.22], [u(1.3), 0], [u(20.6), 0], [u(21.4), 0.9], [u(24.4), 0.9], [u(24.8), 0], [u(29.4), 0], [u(30.0), 0.22], [1, 0.22]]),
 dict(parts=["right_panel", "left_panel"], emit=[[0, 1.0], [u(0.9), 1.0], [u(1.3), 0], [u(29.4), 0], [u(30.0), 1.0], [1, 1.0]]),   # lit wallpaper (hero + crack)
 dict(parts=CAMS, emit=[[0, 0], [u(17.2), 0], [u(17.5), 0.4], [u(18.8), 0.4], [u(19.2), 0], [1, 0]]),
 dict(parts=["cable"], emit=[[0, 0], [u(10.4), 0], [u(10.7), 0.5], [u(11.6), 0.5], [u(11.9), 0], [1, 0]]),
]
# ---------------- camera ----------------
H0 = [[-11.6, -17.4, 6.8], [0.9, -0.9, 2.6]]   # mirrored: right half's lit screen (crack) + left half's back (camera bump)                 # hero: half-open, lit screen + camera bump, first frame == last frame
WIDE_EX = [[3.0, -19.0, 14.0], [0, 0, 0.6]]
CORE = [[1.7, -8.4, 1.9], [0, -5.0, -0.35]]              # gears / cams / springs at the near end
CORE2 = [[1.2, -7.5, 1.45], [0, -4.9, -0.35]]
LINKS = [[2.4, -8.6, 1.2], [0, -4.2, -0.2]]              # link chain from low 3/4
CABLE = [[1.7, -6.4, -1.5], [0, -3.6, -0.2]]   # from below             # pleated cable close-up
SPINE = [[2.6, -10.5, 3.2], [0, -2.5, -0.3]]
WIDE = [[0.0, -18.0, 15.5], [0, 0.4, 0.0]]
SYNC = [[3.4, -13.5, 4.6], [0, -3.0, 1.4]]
END0 = [[0.35, -8.9, 0.75], [0, -5.8, 0.35]]             # end-on: the screen profile
END1 = [[0.2, -7.25, 0.45], [0, -5.8, 0.28]]             # push-in on the teardrop
HOT = [[0.15, -7.5, 0.1], [0, -5.8, 0.0]]             # bulb bottom: support bar meets the folded screen
CRACKV = [[-5.6, -10.8, 6.6], [1.8, -1.0, 1.7]]          # crack line across the right half's screen
LINKV = [[0.35, -8.4, 0.5], [0, -5.8, 0.2]]   # end-on at the hero angle: link chain around the bend             # under the hinge: the middle link
cam = [[0, *H0], [u(1.0), *H0], [u(2.3), *WIDE_EX], [u(2.9), *CORE], [u(5.8), *CORE2],
       [u(6.6), *LINKS], [u(9.2), [2.0, -7.9, 1.0], [0, -4.2, -0.2]], [u(10.0), *CABLE], [u(11.3), [1.4, -5.9, -1.3], [0, -3.6, -0.2]],
       [u(12.2), *SPINE], [u(12.9), *SPINE], [u(14.0), *WIDE], [u(16.6), *WIDE], [u(18.6), *SYNC], [u(19.2), *SYNC],
       [u(21.4), *END0], [u(22.6), *END0], [u(24.2), *END1], [u(24.9), *END1], [u(26.3), *HOT], [u(28.6), [0.12, -7.2, 0.08], [0, -5.8, 0.0]],
       [u(30.0), *CRACKV], [u(31.0), [-5.0, -10.0, 6.0], [1.8, -1.0, 1.7]], [u(31.9), *LINKV], [u(34.2), [0.25, -7.6, 0.35], [0, -5.8, 0.15]], [u(37.4), *H0], [1, *H0]]
# stylized crack (no photos): bright line from the centre of the screen toward the right edge, at the hero pose
import random
random.seed(5)
def crack_pts(n=26, L=4.2, y0=-1.6, y1=-0.4):
    x0e, z0e, rE = pose(LB, HERO_PHI, 1); th = math.radians(-rE); pts = []
    for k in range(n):
        f = k / (n - 1); s_ = 0.05 + f * (LB - 0.05 + L); y = y0 + (y1 - y0) * f + random.uniform(-0.07, 0.07) * (k % (n - 1) != 0)
        if s_ <= LB: x, z, _ = pose(s_, HERO_PHI, 1, d=-0.008)
        else: t = s_ - LB; x, z = x0e + t * math.cos(th) - 0.008 * math.sin(th), z0e + t * math.sin(th) + 0.008 * math.cos(th)
        pts.append([round(x, 4), round(y, 4), round(z, 4)])
    return pts
CRACK = crack_pts(); BR = CRACK[14:20]
br = [BR[0]] + [[p[0], p[1] - 0.25 * (i + 1) + random.uniform(-0.04, 0.04), p[2]] for i, p in enumerate(BR[1:])]
CR_ALPHA = [[0, 1], [u(1.0), 1], [u(1.1), 0], [u(29.95), 0], [u(30.0), 1], [1, 1]]
CR_GROW = [[0, 1], [u(1.1), 1], [u(1.15), 0], [u(30.0), 0], [u(30.9), 1], [1, 1]]
extras = [dict(type="stroke", pts=CRACK, r=0.022, color=[0.97, 0.98, 1.0], alpha=CR_ALPHA, grow=CR_GROW, seg=160),
          dict(type="stroke", pts=br, r=0.015, color=[0.97, 0.98, 1.0], alpha=CR_ALPHA, grow=[[0, 1], [u(1.1), 1], [u(1.15), 0], [u(30.5), 0], [u(31.0), 1], [1, 1]], seg=60)]
SEATS = sorted(set(round(v, 2) for v in AT.values()))
obj = dict(_doc="generic book-style foldable phone hinge (no brand/logo); built by tools/obj_foldable_hinge.py; master timeline T=%.1f s" % T,
           master_seconds=T, seats=AT, closed_at=CLOSED_AT, phi_keys=PHI, bg=[0.90, 0.865, 0.80], env=0.8, lens=36, near=0.8, view_offset=0.1, shadow_extent=10,
           contact_shadow=dict(pos=[0, 0, -0.53], size=[8.5, 7.5], opacity=0.24,
                               alpha=[[0, 1], [u(2.5), 1], [u(2.9), 0], [u(12.6), 0], [u(13.6), 1], [u(18.0), 1], [u(19.4), 0],
                                      [u(30.0), 0], [u(30.8), 1], [1, 1]]),
           timeline=dict(overshoot=1.5, float=0.10, float_cycles=3, pulse=0.03, shake=0.0),
           intro=dict(start=u(1.05), end=u(1.75), stagger=0.3),
           extras=extras, parts=parts, actions=actions, camera=dict(keys=cam, ease="sine"), stage=dict(bloom=False, logdepth=True))
out = pathlib.Path(__file__).resolve().parents[1] / "shotlib/objects/foldable_hinge.json"
out.write_text(json.dumps(obj)); print(out, len(parts), "parts", out.stat().st_size // 1024, "KB")
c = curve(90); print("closed: panel gap %.3f cm, bulb width %.3f cm, joint z %.3f" % (2 * c[-1][1], 2 * max(p[1] for p in c), c[-1][2]))
