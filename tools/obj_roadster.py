"""Writes shotlib/objects/roadster_thrusters.json: v3 = shaped after the next-gen Tesla Roadster shown 2026-10-15
(research/roadster_ref/README.md): Ano-White wedge, cab-forward, long gold-tinted glass greenhouse tapering to a flat Kamm
tail, full-width thin front light bar (hidden headlights), full-width thin red tail bar, black rocker band + side camera winglet,
black rear diffuser with 4 round thrust ports in a row, pop-up rear wing (demo car), thin-blade dark/silver wheels.
NO Tesla 'T' logo / wordmark / plate text. Hero = hovering over a line-up of cars (the 'kickflip' demo jumped a Tesla line-up).
illustrating what Tesla CLAIMED at the 2026-10-15 next-gen Roadster event (car not shipped; production promised for 2028):
two carbon-overwrapped pressure tanks (~600 L of high-pressure air, Rocket trim) feeding 10 cold-gas nozzles
(4 rear, 4 down at the corners, 2 front for yaw - per Electrek), 4 suction fans in the rear + ground seal (up to 2 g, Tesla),
hang upside down (Car and Driver), rear-thrust launch (0-60 0.81 s on the stage timer), hop (jump over the line-up).
units = metres, car nose toward -x, ground z = 0 (root origin). Times = master seconds T, stored as u = t / T."""
import json, math, pathlib
T = 44.6
u = lambda t: round(t / T, 5)
PAINT = dict(color=[0.86, 0.865, 0.85], metal=0.12, rough=0.30, env_k=1.1)   # Ano White (satin)
GLASS = dict(color=[0.19, 0.115, 0.05], metal=0.75, rough=0.05, env_k=2.6)    # "Gold Glazed" tinted glass
TIRE = dict(color=[0.035, 0.035, 0.04], metal=0.0, rough=0.75)
RIM = dict(color=[0.07, 0.07, 0.075], metal=0.8, rough=0.3)                   # dark wheel face, silver blades on top
CF = dict(color=[0.09, 0.095, 0.105], metal=0.35, rough=0.32, env_k=1.2, emit=[0.15, 0.75, 0.95])   # carbon tank (glows cyan when "charged")
CHROME = dict(color=[0.82, 0.83, 0.85], metal=1.0, rough=0.18)
NOZ = dict(color=[0.30, 0.30, 0.32], metal=1.0, rough=0.28, emit=[1.0, 0.55, 0.12], side="double")
FAN = dict(color=[0.04, 0.42, 0.45], metal=0.4, rough=0.35)
RUB = dict(color=[0.05, 0.05, 0.055], rough=0.8)
PLUME = dict(color=[0.70, 0.88, 1.0], emit=[0.6, 0.85, 1.0], rough=1.0, side="double", alpha=0.42, emitStrength=0.6)
STREAK = [0.05, 0.55, 0.62]
XF, XR, TRK, RW = -1.34, 1.45, 0.76, 0.35   # v4: axles measured off the press side view (cd_15)       # front / rear axle x, wheel centre |y|, wheel radius

# ---------------- body loft: sections [x, hw, zb, zt, pTop, pBot, zbSide] ----------------
def lerp(pts, x):
    for (a, va), (b, vb) in zip(pts, pts[1:]):
        if a <= x <= b: f = (x - a) / (b - a); f = f * f * (3 - 2 * f); return va + (vb - va) * f
    return pts[0][1] if x < pts[0][0] else pts[-1][1]
# wedge: thin low nose -> straight rising hood line -> high flat Kamm tail (vertical cut, the end cap)
# v4 profile measured off cd_15 (side view): thin wedge nose (face 0.22-0.44), fender 0.72 over the front axle,
# belt rising 0.76 -> 0.90 to a high vertical Kamm tail
TOP = [(-2.16, 0.40), (-2.10, 0.47), (-1.8, 0.60), (-1.34, 0.70), (-1.0, 0.745), (0.0, 0.78), (1.0, 0.84), (1.6, 0.88), (2.1, 0.905), (2.16, 0.90)]
HW = [(-2.16, 0.74), (-2.08, 0.88), (-1.8, 0.95), (-1.34, 0.99), (-0.6, 0.965), (0.4, 0.955), (1.45, 1.0), (1.95, 0.985), (2.16, 0.95)]
BOT = [(-2.16, 0.25), (-2.05, 0.14), (2.0, 0.14), (2.16, 0.20)]
def lin(pts, x):   # v3: linear + smoothing (smoothstep per segment gave a wavy roofline)
    for (a, va), (b, vb) in zip(pts, pts[1:]):
        if a <= x <= b: return va + (vb - va) * (x - a) / (b - a)
    return pts[0][1] if x < pts[0][0] else pts[-1][1]
def sm(pts, x, w=0.18, n=9):
    return sum(lin(pts, x + w * (k / (n - 1) - 0.5)) for k in range(n)) / n
def arch(x):
    for xw in (XF, XR):
        d = abs(x - xw); R = RW + 0.065
        if d < R: return round(0.30 + math.sqrt(R * R - d * d), 4)
    return None
secs = []
xs = [-2.16 + 4.32 * k / 120 for k in range(121)]
for x in xs: secs.append([round(x, 4), round(sm(HW, x), 4), round(lerp(BOT, x), 4), round(sm(TOP, x), 4), round(2.6 + 2.9 * min(1, max(0, (x + 2.16) / 0.7)), 3), 6.0, arch(x)])   # chamfered nose corners -> crisp flat sides   # boxier, crisper sections
# long greenhouse: windshield starts just behind the front wheel, peaks mid-cabin, tapers (top view = teardrop) to just before the tail
# v4 greenhouse = gold glass shell + body-coloured frame bands (A-pillar/roof rail line, B-pillar, rear buttress)
CTOP = [(-1.24, 0.74), (-0.75, 0.92), (-0.25, 1.06), (0.25, 1.10), (0.7, 1.09), (1.1, 1.045), (1.6, 0.96), (1.95, 0.915)]
CHW = [(-1.24, 0.80), (-0.5, 0.80), (0.3, 0.77), (1.0, 0.66), (1.6, 0.46), (1.95, 0.22)]
CZB, CBELT, CPT = 0.58, 0.2, 4.0
cxs = [-1.24 + 3.19 * k / 90 for k in range(91)]
csecs = [[round(x, 4), round(sm(CHW, x, 0.3), 4), CZB, round(sm(CTOP, x, 0.3), 4), CPT, 4.0, None] for x in cxs]
def half_w(hw, zb, zt, belt, pt, pb, z):   # half-width of a loft section at height z (superellipse inverse)
    zm = zb + belt * (zt - zb)
    if z >= zt or z <= zb: return 0.0
    if z >= zm: s_ = ((z - zm) / (zt - zm)) ** (pt / 2); return hw * max(0.0, 1 - s_ * s_) ** (1 / pt)
    s_ = ((zm - z) / (zm - zb)) ** (pb / 2); return hw * max(0.0, 1 - s_ * s_) ** (1 / pb)
def cab_w(x, z): return half_w(sm(CHW, x, 0.3), CZB, sm(CTOP, x, 0.3), CBELT, CPT, 4.0, z)
RAIL = 0.075   # roof rail sits this far below the cabin crown -> along the windshield it reads as the A-pillar line
def band(xs, zfun, wfun, th):   # thin plate whose outer rim stands 6 mm proud of a surface -> a crisp line
    return [[round(x, 4), round(wfun(x, zfun(x)) + 0.006, 4), round(zfun(x) - th, 4), round(zfun(x) + th, 4), 8.0, 8.0, None] for x in xs]
rail = band([x for x in cxs if x < 1.9], lambda x: sm(CTOP, x, 0.3) - RAIL, cab_w, 0.011)
def slab(x0, x1, n=8):   # body-coloured slice from the belt up to the rail (B-pillar / buttress); top hidden under the crown
    out = []
    for k in range(n + 1):
        x = x0 + (x1 - x0) * k / n; zt = sm(CTOP, x, 0.3) - RAIL
        out.append([round(x, 4), round(max(cab_w(x, z) for z in [CZB + 0.02 + (zt - CZB - 0.02) * j / 12 for j in range(13)]) + 0.006, 4), CZB + 0.02, round(zt, 4), 8.0, 8.0, None])
    return out
bpil = slab(0.50, 0.58, 3)
butt = slab(1.08, 1.92, 14)
# ---------------- timeline ----------------
AT = dict(tank_a=4.7, tank_b=5.2, valve=5.8, rear=8.2, under=9.6, front=10.8, fans=12.6, skirt=14.4, wheels=15.8, body=16.8, canopy=17.3, lights=17.7)
FLY = u(0.7)
parts, actions = [], []
def add(name, geo, mat, pos, rot, at, explode, explode_rot=None, sub=None, fly=FLY, **kw):
    p = dict(name=name, geo=geo, **mat, pos=pos, rot=rot, explode=explode, at=u(at), fly=fly, **kw)
    if explode_rot: p["explode_rot"] = explode_rot
    if sub: p["sub"] = sub
    parts.append(p)
def capsule(r, L, n=10):
    pts = [[0.001, 0]] + [[round(r * math.sin(math.pi / 2 * k / n), 4), round(r - r * math.cos(math.pi / 2 * k / n), 4)] for k in range(1, n + 1)]
    pts += [[r, round(L - r, 4)]] + [[round(r * math.cos(math.pi / 2 * k / n), 4), round(L - r + r * math.sin(math.pi / 2 * k / n), 4)] for k in range(1, n)] + [[0.001, L]]
    return dict(type="lathe", pts=pts, seg=40)
# two carbon-overwrapped tanks: one in the passenger seat (Rocket trim drops the 2nd seat), one across behind the cabin
TA = dict(L=1.30, r=0.23)
add("tank_a", capsule(0.23, 1.30), CF, [-0.45, 0.36, 0.46], [0, 90, 0], AT["tank_a"], [-0.6, 1.6, 1.4], [0, 0, 30],
    sub=[dict(geo=dict(type="torus", r=0.232, tube=0.012), pos=[0, 0, z], **CHROME) for z in (0.25, 0.65, 1.05)])
add("tank_b", capsule(0.22, 1.24), CF, [1.05, -0.62, 0.50], [-90, 0, 0], AT["tank_b"], [1.2, -1.6, 1.6], [0, 0, -30],
    sub=[dict(geo=dict(type="torus", r=0.222, tube=0.012), pos=[0, 0, z], **CHROME) for z in (0.25, 0.62, 0.99)])
add("valve", dict(type="box", size=[0.22, 0.30, 0.16], bevel=0.03), dict(color=[0.66, 0.38, 0.055], metal=1.0, rough=0.3, emit=[1.0, 0.6, 0.15]), [1.55, 0, 0.42], [0, 0, 0], AT["valve"], [0.8, 0, 1.4])
# 10 nozzles: [name, pos, rot(deg) so +Z points out, group]
NOZZLES = []
for i, y in enumerate((-0.48, -0.16, 0.16, 0.48)): NOZZLES.append((f"noz_rear{i}", [2.11, y, 0.40], [0, 90, 0], "rear"))   # 4 round ports in a row in the diffuser (as on the real car)
for i, (x, y) in enumerate(((XF + 0.42, -0.52), (XF + 0.42, 0.52), (XR - 0.45, -0.52), (XR - 0.45, 0.52))): NOZZLES.append((f"noz_down{i}", [x, y, 0.19], [180, 0, 0], "under"))
NOZZLES += [("noz_front0", [-1.95, -0.62, 0.40], [90, 0, 0], "front"), ("noz_front1", [-1.95, 0.62, 0.40], [-90, 0, 0], "front")]
BELL = dict(type="lathe", pts=[[0.035, 0], [0.05, 0], [0.042, 0.05], [0.085, 0.15], [0.078, 0.152], [0.034, 0.052], [0.028, 0.002]], seg=32)
def dirv(rot):
    rx, ry = math.radians(rot[0]), math.radians(rot[1])   # +Z rotated by Rx then Ry (ZYX order, rz = 0)
    x, y, z = 0, -math.sin(rx), math.cos(rx); return [round(x * math.cos(ry) + z * math.sin(ry), 4), round(y, 4), round(-x * math.sin(ry) + z * math.cos(ry), 4)]
cnt = dict(rear=0, under=0, front=0)
for name, pos, rot, grp in NOZZLES:
    d = dirv(rot); k = cnt[grp]; cnt[grp] += 1
    add(name, BELL, NOZ, pos, rot, AT[grp] + 0.15 * k, [d[0] * 1.6, d[1] * 1.6 + (0.4 if pos[1] > 0 else -0.4), d[2] * 1.6 + 0.9])
    tip = [round(pos[j] + d[j] * 0.15, 4) for j in range(3)]
    add("plume_" + name[4:], dict(type="cyl", r=0.07, r2=0.30 if grp != "front" else 0.2, h=1.3 if grp == "rear" else (0.9 if grp == "under" else 0.6), seg=24), PLUME, tip, rot, 0.0, [0, 0, 0], fly=u(0.01))
# 4 suction fans in the rear underbody (Car and Driver) + ground-seal skirt
FANS = []
for i, (x, y) in enumerate(((1.25, -0.40), (1.25, 0.40), (1.72, -0.40), (1.72, 0.40))):
    FANS.append(f"fan{i}")
    add(f"fan{i}", dict(type="cyl", r=0.05, h=0.05), CHROME, [x, y, 0.20], [180, 0, 0], AT["fans"] + 0.18 * i, [0.3 * (i - 1.5), (0.9 if y > 0 else -0.9), -1.2],
        sub=[dict(geo=dict(type="array", count=9, radius=0.095, geo=dict(type="box", size=[0.12, 0.035, 0.012])), pos=[0, 0, 0.02], rot=[0, 0, 0], **FAN),
             dict(geo=dict(type="torus", r=0.175, tube=0.016), pos=[0, 0, 0.02], **CHROME)])
SK = dict(color=[0.06, 0.06, 0.065], rough=0.7)
add("skirt", dict(type="box", size=[3.0, 0.04, 0.12], bevel=0.015), SK, [0.0, 0.0, 0.09], [0, 0, 0], AT["skirt"], [0, 0, -1.4],
    sub=[dict(geo=dict(type="box", size=[3.0, 0.04, 0.12], bevel=0.015), pos=[0, 0.60, 0]), dict(geo=dict(type="box", size=[3.0, 0.04, 0.12], bevel=0.015), pos=[0, -0.60, 0]),
         dict(geo=dict(type="box", size=[0.04, 1.24, 0.12], bevel=0.015), pos=[-1.5, 0, 0]), dict(geo=dict(type="box", size=[0.04, 1.24, 0.12], bevel=0.015), pos=[1.5, 0, 0])],
    alpha=1.0)
parts[-1]["geo"] = dict(type="sphere", r=0.001)
# wheels: tyre + 5-spoke rim (axle = world y)
WHEELS = []
for i, (x, s) in enumerate(((XF, -1), (XF, 1), (XR, -1), (XR, 1))):
    WHEELS.append(f"wheel{i}")
    add(f"wheel{i}", dict(type="cyl", r=RW, h=0.27, seg=48), TIRE, [x, s * (TRK + 0.135), RW], [-90 if s > 0 else 90, 0, 0], AT["wheels"] + 0.12 * i, [0, 1.4, 1.2] if s > 0 else [0.0, 0.6, 4.0],
        sub=[dict(geo=dict(type="cyl", r=0.262, h=0.02, seg=48), pos=[0, 0, 0.262], **RIM),
             dict(geo=dict(type="torus", r=0.258, tube=0.011), pos=[0, 0, 0.276], color=[0.80, 0.81, 0.83], metal=1.0, rough=0.18),
             dict(geo=dict(type="array", count=6, radius=0.135, phase=8, geo=dict(type="box", size=[0.235, 0.032, 0.026])), pos=[0, 0, 0.278], color=[0.74, 0.75, 0.77], metal=1.0, rough=0.2),
             dict(geo=dict(type="cyl", r=0.045, h=0.03), pos=[0, 0, 0.28], color=[0.10, 0.10, 0.11], metal=0.8, rough=0.3)])
BLK = dict(color=[0.035, 0.036, 0.04], metal=0.3, rough=0.45)
def body_w(x, z): return half_w(sm(HW, x), lerp(BOT, x), sm(TOP, x), 0.40, 2.6 + 2.9 * min(1, max(0, (x + 2.16) / 0.7)), 6.0, z)
def crease_z(x): zb, zt = lerp(BOT, x), sm(TOP, x); zm = zb + 0.40 * (zt - zb); return zm + 0.55 * (zt - zm)
crease = band([-1.98 + 4.12 * k / 80 for k in range(81)], crease_z, body_w, 0.006)
ROCK = [[XF + 0.40, 0.13], [XR - 0.40, 0.13], [XR - 0.42, 0.40], [XF + 0.42, 0.25]]   # black lower band, tapers up to the rear
body_sub = [dict(geo=dict(type="extrude", shape=ROCK, depth=0.035), pos=[0, 1.0 if s > 0 else -0.965, 0], rot=[90, 0, 0], **BLK) for s in (-1, 1)]   # black rocker wedge
body_sub += [dict(geo=dict(type="loft", secs=crease, ring=48, belt=0.5), pos=[0, 0, 0], color=[0.70, 0.705, 0.70], metal=0.15, rough=0.35)]   # single side crease line
body_sub += [dict(geo=dict(type="box", size=[0.17, 0.05, 0.035], bevel=0.012), pos=[-0.80, s * 0.975, 0.56], rot=[0, 0, s * 8], **BLK) for s in (-1, 1)]   # camera winglet
body_sub += [dict(geo=dict(type="box", size=[0.06, 1.28, 0.07], bevel=0.02), pos=[-2.13, 0, 0.20], **BLK)]                         # front lower lip / intake
body_sub += [dict(geo=dict(type="box", size=[0.05, 1.74, 0.34], bevel=0.02), pos=[2.155, 0, 0.36], **BLK)]                          # rear diffuser panel (4 ports sit in it)
body_sub += [dict(geo=dict(type="box", size=[0.20, 1.86, 0.025], bevel=0.01), pos=[2.02, 0, 1.06], rot=[0, -6, 0], **BLK)]          # pop-up rear wing (demo car)
body_sub += [dict(geo=dict(type="box", size=[0.06, 0.03, 0.20], bevel=0.008), pos=[1.98, s * 0.42, 0.96], **BLK) for s in (-1, 1)]
body_sub += [dict(geo=dict(type="box", size=[0.24, 0.02, 0.12], bevel=0.008), pos=[2.03, s * 0.93, 1.03], **BLK) for s in (-1, 1)]   # wing end plates
add("body", dict(type="loft", secs=secs, ring=72, belt=0.40, tub=0.60), {**PAINT, "side": "double"}, [0, 0, 0], [0, 0, 0], AT["body"], [0, 1.5, 6.0], fly=u(0.8), sub=body_sub)
add("canopy", dict(type="loft", secs=csecs, ring=64, belt=CBELT), {**GLASS, "side": "double"}, [0, 0, 0], [0, 0, 0], AT["canopy"], [0, 1.2, 5.0], fly=u(0.6),
    sub=[dict(geo=dict(type="loft", secs=sec, ring=48, belt=0.5), pos=[0, 0, 0], **PAINT) for sec in (rail, bpil, butt)])
LIT = dict(color=[0.95, 0.96, 1.0], emit=[0.95, 0.97, 1.0], rough=0.2, emitStrength=1.4)
add("lights", dict(type="sphere", r=0.001), LIT, [0, 0, 0], [0, 0, 0], AT["lights"], [0, 0, 5.5], fly=u(0.4),
    sub=[dict(geo=dict(type="box", size=[0.025, 1.32, 0.040], bevel=0.008), pos=[-2.158, 0, 0.372], color=[0.03, 0.03, 0.035], rough=0.3),   # dark slot
         dict(geo=dict(type="box", size=[0.02, 1.26, 0.009], bevel=0.004), pos=[-2.168, 0, 0.372], **LIT)]                     # thin full-width front light bar (hidden headlights)
       + [dict(geo=dict(type="box", size=[0.03, 1.80, 0.03], bevel=0.01), pos=[2.165, 0, 0.86], color=[0.8, 0.04, 0.03], emit=[1.0, 0.05, 0.03], rough=0.3)])   # full-width red tail bar
# road plank (S7: suction / upside down). Lives in root so it stays with the car; ground plane z = 0 = roll axis height
add("road", dict(type="box", size=[7.0, 2.8, 0.03]), dict(color=[0.25, 0.255, 0.27], rough=0.9), [0, 0, -0.015], [0, 0, 0], 0.0, [0, 0, 0], fly=u(0.01))
parts[-1]["sub"] = [dict(geo=dict(type="box", size=[0.6, 0.08, 0.034]), pos=[x, 0, 0.001], color=[0.95, 0.93, 0.85], rough=0.6) for x in (-2.8, -1.6, -0.4, 0.8, 2.0, 3.2)]

# line-up = the demo 'kickflip' line-up (Model 3 blue, Model Y red, Cybertruck stainless): own simplified 3D, no logos.
# Root-space parts; actions counter the root so they stay put in the world. Hero/loop: parked side by side (seen in
# profile, the Roadster hovers over the Model Y). Hop (S10): turned 90 deg into a row the Roadster jumps over.
HV = 1.78   # hero hover height (Roadster bottom ~1.92 m clears the 1.62 m Model Y)
def car_loft(L, TOPp, HWp, zb, axles, wr, pt=3.6, n=56):
    def ar(x):
        for xw in axles:
            d = abs(x - xw); R = wr + 0.05
            if d < R: return round(wr - 0.03 + math.sqrt(R * R - d * d), 4)
        return None
    return [[round(x, 4), round(sm(HWp, x, 0.2), 4), zb, round(sm(TOPp, x, 0.2), 4), pt, 5.0, ar(x)] for x in [-L + 2 * L * k / n for k in range(n + 1)]]
def cab_loft(x0, x1, TOPp, HWp, zb, pt=3.0, n=30):
    return [[round(x, 4), round(sm(HWp, x, 0.25), 4), zb, round(sm(TOPp, x, 0.25), 4), pt, 4.0, None] for x in [x0 + (x1 - x0) * k / n for k in range(n + 1)]]
LG = dict(color=[0.05, 0.06, 0.075], metal=0.6, rough=0.08, env_k=2.2, side="double")   # dark tinted glass
def wheels(axles, wr, y, rim):
    out = []
    for wx in axles:
        for sy in (-1, 1):
            out.append(dict(geo=dict(type="cyl", r=wr, h=0.24, seg=40), pos=[wx, sy * (y - 0.20), wr], rot=[-90 * sy, 0, 0], **TIRE))
            out.append(dict(geo=dict(type="cyl", r=wr * 0.66, h=0.02, seg=40), pos=[wx, sy * (y + 0.04), wr], rot=[-90 * sy, 0, 0], **rim))
    return out
RIMD = dict(color=[0.22, 0.23, 0.25], metal=0.9, rough=0.3)
# Model 3 (2024 'Highland' proportions): 4.72 x 1.85 x 1.44 m, low rounded nose, fastback glass roof
M3 = dict(body=car_loft(2.36, [(-2.36, 0.56), (-2.2, 0.70), (-1.6, 0.80), (-1.0, 0.86), (0.4, 0.93), (1.8, 0.99), (2.3, 0.95), (2.36, 0.80)],
                        [(-2.36, 0.66), (-2.15, 0.86), (-1.4, 0.925), (1.4, 0.925), (2.2, 0.86), (2.36, 0.76)], 0.17, (-1.44, 1.44), 0.34),
          cab=cab_loft(-1.12, 1.9, [(-1.12, 0.84), (-0.4, 1.34), (0.3, 1.44), (1.1, 1.34), (1.9, 0.98)], [(-1.12, 0.76), (0.3, 0.74), (1.9, 0.56)], 0.80),
          axles=(-1.44, 1.44), wr=0.34, w=0.925, col=[0.05, 0.13, 0.42])
# Model Y (2025 'Juniper'): 4.79 x 1.92 x 1.62 m, taller crossover, hatch, full-width rear light bar
MY = dict(body=car_loft(2.39, [(-2.39, 0.62), (-2.2, 0.78), (-1.6, 0.90), (-1.0, 0.96), (0.4, 1.04), (1.8, 1.10), (2.3, 1.07), (2.39, 0.90)],
                        [(-2.39, 0.70), (-2.15, 0.90), (-1.4, 0.96), (1.4, 0.96), (2.2, 0.90), (2.39, 0.80)], 0.19, (-1.45, 1.45), 0.36),
          cab=cab_loft(-1.05, 2.25, [(-1.05, 0.93), (-0.3, 1.50), (0.4, 1.62), (1.3, 1.57), (2.0, 1.32), (2.25, 1.12)], [(-1.05, 0.78), (0.4, 0.78), (2.25, 0.62)], 0.90),
          axles=(-1.45, 1.45), wr=0.36, w=0.96, col=[0.62, 0.035, 0.035])
LINEUP = []
def add_lineup(i, spec, y):
    nm = f"lineup{i}"; LINEUP.append(nm)
    lp = dict(color=spec["col"], metal=0.55, rough=0.22, env_k=1.4, side="double")
    sub = [dict(geo=dict(type="loft", secs=spec["cab"], ring=48, belt=0.28), pos=[0, 0, 0], **LG)] + wheels(spec["axles"], spec["wr"], spec["w"], RIMD)
    sub += spec.get("extra", [])
    add(nm, dict(type="loft", secs=spec["body"], ring=48, belt=0.5), lp, [0.15, y, 0], [0, 0, 0], 0.0, [0, 0, 0], fly=u(0.01), sub=sub)
MY["extra"] = [dict(geo=dict(type="box", size=[0.02, 1.5, 0.03], bevel=0.008), pos=[2.385, 0, 0.98], color=[0.8, 0.04, 0.03], emit=[1.0, 0.05, 0.03], rough=0.3),
               dict(geo=dict(type="box", size=[0.02, 1.3, 0.02], bevel=0.006), pos=[-2.37, 0, 0.74], color=[0.95, 0.96, 1.0], rough=0.2)]
HL = dict(color=[0.95, 0.96, 1.0], emit=[0.9, 0.95, 1.0], rough=0.2)
TL = dict(color=[0.75, 0.04, 0.03], emit=[1.0, 0.05, 0.03], rough=0.3)
M3["extra"] = [dict(geo=dict(type="box", size=[0.30, 0.20, 0.03], bevel=0.01), pos=[-2.20, sy * 0.66, 0.70], rot=[0, -14, sy * 28], **HL) for sy in (-1, 1)] \
            + [dict(geo=dict(type="box", size=[0.12, 0.34, 0.06], bevel=0.015), pos=[2.30, sy * 0.66, 0.90], rot=[0, 0, sy * -18], **TL) for sy in (-1, 1)]
add_lineup(0, M3, -2.20)
add_lineup(1, MY, 0.0)
# Cybertruck: 5.68 x 2.03 x 1.79 m (body ~1.95 with our wheels), flat stainless panels, one straight roof line apex, light bars
CTW = 1.0
CTP = [[-2.8, 0.52], [-2.38, 0.52], [-2.22, 0.98], [-1.38, 0.98], [-1.22, 0.52], [1.22, 0.52], [1.38, 0.98], [2.22, 0.98], [2.38, 0.52], [2.8, 0.52],
       [2.8, 1.24], [-0.25, 1.95], [-2.8, 1.02]]
STEEL = dict(color=[0.62, 0.63, 0.64], metal=0.85, rough=0.38, env_k=1.2)
def on_roof(x, dz):   # point on the roof line (front slope / rear slope) offset by dz
    return 1.02 + (x + 2.8) * (0.93 / 2.55) + dz if x < -0.25 else 1.95 - (x + 0.25) * (0.71 / 3.05) + dz
ct_sub = [dict(geo=dict(type="extrude", shape=CTP, depth=2 * CTW, bevel=0.015), pos=[0, CTW, 0], rot=[90, 0, 0], **STEEL),
          dict(geo=dict(type="extrude", shape=[[-1.45, 1.36], [-0.32, 1.80], [1.05, 1.52], [1.05, 1.32]], depth=2 * CTW + 0.02), pos=[0, CTW + 0.01, 0], rot=[90, 0, 0], **LG),   # side windows
          dict(geo=dict(type="extrude", shape=[[-1.55, on_roof(-1.55, -0.05)], [-0.32, on_roof(-0.32, -0.05)], [-0.32, on_roof(-0.32, 0.012)], [-1.55, on_roof(-1.55, 0.012)]], depth=1.7), pos=[0, 0.85, 0], rot=[90, 0, 0], **LG),   # windshield
          dict(geo=dict(type="box", size=[0.02, 1.9, 0.02], bevel=0.006), pos=[-2.81, 0, 1.0], color=[0.95, 0.96, 1.0], emit=[0.9, 0.95, 1.0], rough=0.2),
          dict(geo=dict(type="box", size=[0.02, 1.9, 0.03], bevel=0.008), pos=[2.81, 0, 1.18], color=[0.8, 0.04, 0.03], emit=[1.0, 0.05, 0.03], rough=0.3)]
ct_sub += wheels((-1.8, 1.8), 0.42, 0.98, dict(color=[0.08, 0.08, 0.09], metal=0.5, rough=0.4))
LINEUP.append("lineup2")
add("lineup2", dict(type="sphere", r=0.001), STEEL, [0.15, 2.45, 0], [0, 0, 0], 0.0, [0, 0, 0], fly=u(0.01), sub=ct_sub)
# ---------------- actions ----------------
REAR = [n for n, *_ in NOZZLES if "rear" in n]; UNDER = [n for n, *_ in NOZZLES if "down" in n]; FRONT = [n for n, *_ in NOZZLES if "front" in n]
P = lambda names: ["plume_" + n[4:] for n in names]
def plume(names, on):   # alpha + length pulses; on = [(t0, t1), ...]
    a, s = [[0, 0]], [[0, [1, 1, 0.2]]]
    for t0, t1 in on:
        a += [[u(t0), 0], [u(t0 + 0.2), 1], [u(t1 - 0.25), 1], [u(t1), 0]]
        s += [[u(t0), [0.6, 0.6, 0.2]], [u(t0 + 0.25), [1, 1, 1]], [u(t1 - 0.25), [1, 1, 1]], [u(t1), [0.6, 0.6, 0.3]]]
    if a[1][0] == 0: a = a[1:]; s = s[1:]
    a.append([1, a[-1][1]]); s.append([1, s[-1][1]])
    actions.extend([dict(parts=P(names), alpha=a), dict(parts=P(names), scale=s)])
plume(REAR, [(29.6, 32.2)])
actions.append(dict(parts=P(UNDER), alpha=[[0, 1], [u(1.0), 1], [u(1.3), 0], [u(35.4), 0], [u(35.6), 1], [u(37.4), 1], [u(37.8), 0], [u(41.8), 0], [u(42.1), 1], [1, 1]]))
actions.append(dict(parts=P(UNDER), scale=[[0, [1, 1, 1]], [u(1.3), [1, 1, 1]], [u(1.35), [0.6, 0.6, 0.2]], [u(35.4), [0.6, 0.6, 0.2]], [u(35.7), [1, 1, 1.2]], [u(37.4), [1, 1, 1]], [u(37.8), [0.6, 0.6, 0.2]], [u(41.8), [0.6, 0.6, 0.2]], [u(42.2), [1, 1, 1]], [1, [1, 1, 1]]]))
plume(FRONT, [(36.2, 37.0)])
actions.append(dict(parts=REAR, emit=[[0, 0], [u(29.3), 0], [u(29.6), 0.8], [u(32.2), 0.8], [u(32.6), 0], [1, 0]]))
actions.append(dict(parts=UNDER, emit=[[0, 0.6], [u(1.0), 0.6], [u(1.3), 0], [u(9.8), 0], [u(10.1), 0.7], [u(10.6), 0.7], [u(10.9), 0], [u(35.4), 0], [u(35.6), 0.7], [u(37.6), 0.7], [u(37.9), 0], [u(41.8), 0], [u(42.1), 0.6], [1, 0.6]]))
actions.append(dict(parts=REAR, emit=[[0, 0], [u(8.4), 0], [u(8.7), 0.7], [u(9.2), 0.7], [u(9.5), 0], [u(29.3), 0], [u(29.6), 0.8], [u(32.2), 0.8], [u(32.6), 0], [1, 0]]))
actions.append(dict(parts=["tank_a", "tank_b"], emit=[[0, 0], [u(6.2), 0], [u(6.6), 0.65], [u(7.4), 0.65], [u(7.8), 0], [u(28.2), 0], [u(28.5), 0.65], [u(29.6), 0.65], [u(31.6), 0.1], [u(38.8), 0.1], [u(39.2), 0.45], [u(41.2), 0.45], [u(41.5), 0], [1, 0]]))
actions.append(dict(parts=["valve"], emit=[[0, 0], [u(28.4), 0], [u(28.7), 0.9], [u(31.6), 0.9], [u(32.0), 0], [1, 0]]))
XRAY = ["body", "canopy"]
actions.append(dict(parts=XRAY, alpha=[[0, 1], [u(18.3), 1], [u(18.8), 0.16], [u(22.6), 0.16], [u(22.9), 1], [u(28.0), 1], [u(28.3), 0.16], [u(30.6), 0.16], [u(31.4), 1], [u(38.62), 1], [u(38.66), 0.16], [u(41.4), 0.16], [u(41.8), 1], [1, 1]]))
actions.append(dict(parts=["lights"], alpha=[[0, 1], [u(18.3), 1], [u(18.8), 0.3], [u(22.6), 0.3], [u(22.9), 1], [u(28.0), 1], [u(28.3), 0.3], [u(30.6), 0.3], [u(31.4), 1], [u(38.62), 1], [u(38.66), 0.3], [u(41.4), 0.3], [u(41.8), 1], [1, 1]]))
# v2 framing fix: in the close-ups (tanks -> nozzles -> fans) the still-exploded wheels / body / canopy / lights floated at the
# top edge of frame. Lift them well out of shot while the camera swings in, and drop them back to their exploded pose
# during the next camera move, before each one flies in (wheels seat from 15.1 s, body from 16.0 s).
# v4: the two front nozzles' exploded pose floated as a tiny grey speck at the top of the tanks/rear-nozzle close-ups;
# lift them out of shot there too and bring them back during the swing to the underside view (they seat at 10.8 s)
actions.append(dict(parts=FRONT, move=[[0, [0, 0, 0]], [u(4.0), [0, 0, 0]], [u(4.5), [0, 0, 8.0]], [u(9.2), [0, 0, 8.0]], [u(9.6), [0, 0, 0]], [1, [0, 0, 0]]]))
actions.append(dict(parts=WHEELS, move=[[0, [0, 0, 0]], [u(4.0), [0, 0, 0]], [u(4.5), [0, 0, 7.0]], [u(11.9), [0, 0, 7.0]], [u(12.4), [0, 0, 0]], [1, [0, 0, 0]]]))
actions.append(dict(parts=["body", "canopy", "lights"], move=[[0, [0, 0, 0]], [u(4.0), [0, 0, 0]], [u(4.5), [0, 0, 9.0]], [u(15.2), [0, 0, 9.0]], [u(15.6), [0, 0, 0]], [1, [0, 0, 0]]]))
actions.append(dict(parts=["road"], alpha=[[0, 0], [u(18.2), 0], [u(18.6), 1], [u(23.0), 1], [u(23.25), 0], [u(25.0), 0], [u(25.3), 1], [u(26.5), 1], [u(26.75), 0], [u(27.7), 0], [u(27.95), 1], [u(28.1), 1], [u(28.4), 0], [1, 0]]))
# fans spin (rot about their own z): slow during build, spin up in S7, stop in S9; rotation keys accumulate
fk, ang, last = [[0, [0, 0, 0], [0, 0, 0]]], 0.0, 0.0
for t in [k * 0.1 for k in range(int(T * 10) + 1)]:
    w = 0 if t < 18.8 else (min(1, (t - 18.8) / 1.2) * 1500 if t < 28.0 else max(0, 1 - (t - 28.0) / 0.8) * 1500)
    ang += w * (t - last); last = t; fk.append([u(t), [0, 0, 0], [0, 0, round(ang, 1)]])
fk.append([1, fk[-1][1], fk[-1][2]])
for i, n in enumerate(FANS): actions.append(dict(parts=[n], move=fk, ease="linear"))
actions.append(dict(parts=FANS, emit=[[0, 0], [u(13.0), 0], [u(13.3), 0.35], [u(14.0), 0.35], [u(14.3), 0], [u(19.0), 0], [u(19.4), 0.35], [u(22.4), 0.35], [u(22.8), 0], [1, 0]]))
actions.append(dict(parts=["skirt"], emit=[[0, 0], [u(14.6), 0], [u(14.9), 0.5], [u(15.4), 0.5], [u(15.6), 0], [1, 0]]))
# wheel spin during the rear-thrust launch (axle = world y after the tyre's rx; spin is added on ry)
wk, ang, last = [[0, [0, 0, 0], [0, 0, 0]]], 0.0, 0.0
for t in [k * 0.05 for k in range(int(T * 20) + 1)]:
    v = 0.0
    if 29.7 <= t <= 32.0: f = (t - 29.7) / 2.3; v = 1.4 * f * f * (3 - 2 * f) * 0 + 1.4 * math.sin(math.pi * f) * 2.3 / 2   # m/s-ish
    ang += v / RW * 57.3 * (t - last) * 2.2; last = t; wk.append([u(t), [0, 0, 0], [0, round(-ang, 1), 0]])
wk.append([1, wk[-1][1], wk[-1][2]])
actions.append(dict(parts=WHEELS, move=wk, ease="linear"))
# ---------------- root: hover / squat / roll upside down / launch / hop ----------------
LX = -3.2
root_move = [[0, [0, 0, HV]], [u(1.0), [0, 0, HV]], [u(2.6), [0, 0, 0]], [u(19.6), [0, 0, 0]], [u(20.4), [0, 0, -0.035]], [u(22.4), [0, 0, -0.035]], [u(22.8), [0, 0, 0]],
             [u(29.7), [0, 0, 0]]]
for k in range(1, 24):
    t = 29.7 + 2.3 * k / 23; f = k / 23; root_move.append([u(t), [round(LX * f * f * (3 - 2 * f), 4), 0, 0]])
root_move += [[u(35.6), [LX, 0, 0]]]
# v4 hop = the kickflip jump: forward over the 3-car row (sine progress = same ease as the camera keys), peak 2.5 m
DX, HPK = -12.6, 2.5; LX2 = LX + DX
for k in range(1, 25):
    t = 35.6 + 2.2 * k / 24; f = k / 24
    root_move.append([u(t), [round(LX + DX * (0.5 - 0.5 * math.cos(math.pi * f)), 4), 0, round(HPK * math.sin(math.pi * f) ** 0.6, 4) if k < 24 else 0.0]])
root_move += [[u(38.58), [LX2, 0, 0]], [u(38.6), [0, 0, 0]], [u(41.9), [0, 0, 0]], [u(43.2), [0, 0, HV]], [1, [0, 0, HV]]]
# line-up: hero layout (parked side by side under the hovering car) <-> hop layout (a row across the jump), countering the root
HOPX = {"lineup0": LX - 4.58, "lineup2": LX - 6.66, "lineup1": LX - 8.77}    # Model 3, Cybertruck (tallest, under the peak), Model Y
HERO_Y = {"lineup0": -2.20, "lineup1": 0.0, "lineup2": 2.45}
for nm in LINEUP:
    def hop(rx, rz): return [round(HOPX[nm] - rx - 0.15, 4), round(-HERO_Y[nm], 4), round(-rz, 4)]
    R0, R9 = [0, 0, 0], [0, 0, 90]
    mv = [[0, [0, 0, -HV], R0], [u(1.0), [0, 0, -HV], R0], [u(2.6), [0, 0, 0], R0], [u(34.8), hop(LX, 0), R9]]
    mv += [[k[0], hop(k[1][0], k[1][2]), R9] for k in root_move if u(35.6) <= k[0] <= u(37.81)]
    mv += [[u(38.58), hop(LX2, 0), R9], [u(41.9), [0, 0, 0], R0], [u(43.2), [0, 0, -HV], R0], [1, [0, 0, -HV], R0]]
    actions.append(dict(parts=[nm], move=mv, ease="linear"))
actions.append(dict(parts=LINEUP, alpha=[[0, 1], [u(0.9), 1], [u(1.2), 0], [u(34.9), 0], [u(35.2), 1], [u(38.56), 1], [u(38.6), 0], [u(43.15), 0], [u(43.5), 1], [1, 1]]))
root_rot = [[0, [0, 0, 0]], [u(23.0), [0, 0, 0]], [u(25.2), [180, 0, 0]], [u(26.7), [180, 0, 0]], [u(27.8), [360, 0, 0]], [1, [360, 0, 0]]]
# ---------------- extras: air streaks (suction) + feed lines (valve -> rear nozzles); world space, root at origin then ----------------
def path(pts, n=30):
    out = []
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        for k in range(n if i < len(pts) - 2 else n + 1): f = k / n; out.append([round(a[j] + (b[j] - a[j]) * f, 4) for j in range(3)])
    return out
def smooth_pts(pts, it=3):
    for _ in range(it): pts = [pts[0]] + [[(pts[i - 1][j] + 2 * pts[i][j] + pts[i + 1][j]) / 4 for j in range(3)] for i in range(1, len(pts) - 1)] + [pts[-1]]
    return [[round(v, 4) for v in p] for p in pts]
extras = []
for i, y in enumerate((-0.40, 0.40, -0.15, 0.15)):
    fx = 1.25 if i % 2 == 0 else 1.72
    pts = smooth_pts(path([[-1.6, y * 1.3, 0.06], [0.2, y * 1.2, 0.07], [fx - 0.2, y, 0.12], [fx, y, 0.24], [2.3, y, 0.45], [3.3, y * 1.1, 0.75]], 12), 6)
    t0 = 19.4 + 0.35 * i
    extras.append(dict(type="stroke", pts=pts, r=0.022, color=STREAK, seg=140,
                       alpha=[[0, 0], [u(t0), 0], [u(t0 + 0.1), 1], [u(22.2), 1], [u(22.6), 0], [1, 0]], grow=[[0, 0], [u(t0), 0], [u(t0 + 1.4), 1], [1, 1]]))
for n, pos, rot, grp in NOZZLES:
    if grp != "rear": continue
    pts = smooth_pts(path([[1.55, 0, 0.42], [1.85, pos[1] * 0.6, 0.42], [2.05, pos[1], 0.40], [2.13, pos[1], 0.40]], 10), 4)
    extras.append(dict(type="stroke", pts=pts, r=0.018, color=[0.95, 0.55, 0.10], seg=60, alpha=[[0, 0], [u(28.3), 0], [u(28.4), 1], [u(29.9), 1], [u(30.3), 0], [1, 0]], grow=[[0, 0], [u(28.3), 0], [u(29.1), 1], [1, 1]]))
for nm, (x, y, z) in (("a", (-0.45, 0.36, 0.46)), ("b", (1.05, -0.0, 0.50))):
    pts = smooth_pts(path([[x + (0.65 if nm == "a" else 0), y, z], [1.2, y * 0.5, 0.44], [1.55, 0, 0.42]], 10), 4)
    extras.append(dict(type="stroke", pts=pts, r=0.02, color=[0.95, 0.55, 0.10], seg=60, alpha=[[0, 0], [u(28.2), 0], [u(28.3), 1], [u(29.9), 1], [u(30.3), 0], [1, 0]], grow=[[0, 0], [u(28.2), 0], [u(28.7), 1], [1, 1]]))
# ---------------- camera ([pos], [target]); root x follows during the launch / hop ----------------
H0 = [[-6.6, -11.2, 2.6], [0.1, 0, 1.15]]   # hovering car + line-up below
EX = [[-5.6, -9.6, 5.8], [0.2, 0, 0.9]]
TANK = [[-2.4, -4.6, 3.2], [0.3, 0.0, 0.5]]
NOZR = [[5.4, -4.2, 2.0], [1.3, 0, 0.35]]
NOZU = [[2.6, -5.6, -0.9], [0.4, 0, 0.25]]
FANV = [[3.8, -3.2, -1.8], [1.4, 0, 0.2]]
BODY = [[-5.4, -6.6, 2.0], [0.1, 0, 0.6]]
SIDE = [[0.4, -8.4, 1.2], [0.2, 0, 0.35]]
ROLL = [[-8.6, -3.6, 0.4], [0, 0, -0.1]]
ROLL2 = [[-8.0, -3.4, -1.0], [0, 0, -0.5]]
XR3 = [[-3.6, -6.0, 3.4], [0.6, 0, 0.45]]
HOPC = [[-0.6, -12.6, 2.1], [-0.6, 0, 1.75]]   # hop: pulled back to hold car + line-up, tracks the jump
def shift(c, dx, dz=0): return [[c[0][0] + dx, c[0][1], c[0][2] + dz], [c[1][0] + dx, c[1][1], c[1][2] + dz]]
cam = [[0, *H0], [u(1.0), *H0], [u(2.4), *EX], [u(4.0), *EX], [u(4.6), *TANK], [u(7.4), [-2.0, -4.2, 2.9], [0.3, 0.0, 0.5]],
       [u(7.8), *NOZR], [u(9.2), *NOZR], [u(9.6), *NOZU], [u(10.6), *NOZU], [u(11.0), [-4.6, -4.4, 1.0], [-1.2, 0, 0.35]], [u(12.0), [-4.4, -4.2, 1.0], [-1.2, 0, 0.35]],
       [u(12.4), *FANV], [u(15.2), [3.4, -2.9, -1.6], [1.4, 0, 0.2]], [u(15.6), *BODY], [u(18.0), [-5.8, -6.9, 2.1], [0.1, 0, 0.6]],
       [u(18.4), *SIDE], [u(22.4), [0.4, -7.6, 1.0], [0.4, 0, 0.3]], [u(22.7), *ROLL], [u(25.2), *ROLL2], [u(26.6), *ROLL2], [u(27.8), *ROLL], [u(28.1), *XR3],
       [u(29.7), *XR3], [u(32.0), *shift(SIDE, LX + 0.6)], [u(32.3), *shift(SIDE, LX + 0.6)], [u(35.0), *shift(SIDE, LX, 0.05)], [u(35.4), *shift(HOPC, LX)], [u(35.6), *shift(HOPC, LX)],
       [u(37.8), *shift(HOPC, LX2)], [u(38.58), *shift(HOPC, LX2)], [u(38.6), *XR3], [u(41.4), [-3.9, -6.3, 3.5], [0.6, 0, 0.45]], [u(43.6), *H0], [1, *H0]]
ZOOM = 0.8   # framing: all camera keys pulled toward their targets (car fills the 9:16 width)
cam = [[k[0], [round(k[2][j] + (k[1][j] - k[2][j]) * ZOOM, 3) for j in range(3)], k[2]] for k in cam]
SEATS = sorted(set(round(v, 2) for v in AT.values()))
obj = dict(_doc="generic electric supercar w/ cold-gas thrusters + suction fans (no brand/logo; illustrates Tesla's 2026-10-15 claims); built by tools/obj_roadster.py; T=%.1f s" % T,
           master_seconds=T, seats=AT, bg=[0.90, 0.865, 0.80], env=0.85, lens=34, near=0.1, view_offset=0.0, shadow_extent=7,
           lights=[[[5, -6, 9], 2.6, [1, 0.97, 0.9]], [[-7, -3, 4], 1.1, [0.65, 0.8, 1.0]], [[3, 7, 2], 0.9, [1.0, 0.86, 0.72]]],
           contact_shadow=dict(pos=[0, 0, 0.002], size=[5.4, 2.9], opacity=0.42,
                               alpha=[[0, 0.55], [u(1.0), 0.55], [u(2.6), 1], [u(2.8), 0], [u(15.6), 0], [u(16.8), 1], [u(22.9), 1], [u(23.1), 0], [u(27.9), 0], [u(28.2), 1], [u(29.8), 1], [u(30.3), 0], [u(38.6), 0], [u(38.65), 1], [u(42.0), 1], [u(43.5), 0.55], [1, 0.55]]),
           timeline=dict(overshoot=1.4, float=0.08, float_cycles=3, pulse=0.025, shake=0.0),
           intro=dict(start=u(1.05), end=u(1.75), stagger=0.3), root=dict(move=root_move, rot=root_rot),
           extras=extras, parts=parts, actions=actions, camera=dict(keys=cam, ease="sine"), stage=dict(bloom=False))
out = pathlib.Path(__file__).resolve().parents[1] / "shotlib/objects/roadster_thrusters.json"
out.write_text(json.dumps(obj)); print(out, len(parts), "parts", out.stat().st_size // 1024, "KB")
