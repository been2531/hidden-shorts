"""Writes shotlib/objects/roadster_thrusters.json: a GENERIC low two-seat electric supercar (no brand, no logo, not a replica)
illustrating what Tesla CLAIMED at the 2026-10-15 next-gen Roadster event (car not shipped; production promised for 2028):
two carbon-overwrapped pressure tanks (~600 L of high-pressure air, Rocket trim) feeding 10 cold-gas nozzles
(4 rear, 4 down at the corners, 2 front for yaw - per Electrek), 4 suction fans in the rear + ground seal (up to 2 g, Tesla),
hang upside down (Car and Driver), rear-thrust launch (0-60 0.81 s on the stage timer), hop (jump over the line-up).
units = metres, car nose toward -x, ground z = 0 (root origin). Times = master seconds T, stored as u = t / T."""
import json, math, pathlib
T = 44.6
u = lambda t: round(t / T, 5)
PAINT = dict(color=[0.50, 0.025, 0.03], metal=0.55, rough=0.24, env_k=1.5)
GLASS = dict(color=[0.018, 0.02, 0.026], metal=0.35, rough=0.05, env_k=2.0)
TIRE = dict(color=[0.035, 0.035, 0.04], metal=0.0, rough=0.75)
RIM = dict(color=[0.78, 0.79, 0.80], metal=1.0, rough=0.2)
CF = dict(color=[0.09, 0.095, 0.105], metal=0.35, rough=0.32, env_k=1.2, emit=[0.15, 0.75, 0.95])   # carbon tank (glows cyan when "charged")
CHROME = dict(color=[0.82, 0.83, 0.85], metal=1.0, rough=0.18)
NOZ = dict(color=[0.30, 0.30, 0.32], metal=1.0, rough=0.28, emit=[1.0, 0.55, 0.12], side="double")
FAN = dict(color=[0.04, 0.42, 0.45], metal=0.4, rough=0.35)
RUB = dict(color=[0.05, 0.05, 0.055], rough=0.8)
PLUME = dict(color=[0.70, 0.88, 1.0], emit=[0.6, 0.85, 1.0], rough=1.0, side="double", alpha=0.42, emitStrength=0.6)
STREAK = [0.05, 0.55, 0.62]
XF, XR, TRK, RW = -1.36, 1.26, 0.80, 0.355       # front / rear axle x, wheel centre |y|, wheel radius

# ---------------- body loft: sections [x, hw, zb, zt, pTop, pBot, zbSide] ----------------
def lerp(pts, x):
    for (a, va), (b, vb) in zip(pts, pts[1:]):
        if a <= x <= b: f = (x - a) / (b - a); f = f * f * (3 - 2 * f); return va + (vb - va) * f
    return pts[0][1] if x < pts[0][0] else pts[-1][1]
TOP = [(-2.16, 0.36), (-2.08, 0.50), (-1.85, 0.60), (-1.36, 0.70), (-0.70, 0.79), (-0.30, 0.83), (0.6, 0.86), (1.26, 0.90), (1.75, 0.88), (2.0, 0.82), (2.12, 0.66), (2.16, 0.50)]
HW = [(-2.16, 0.40), (-2.06, 0.72), (-1.85, 0.90), (-1.36, 0.985), (-0.75, 0.94), (0.05, 0.925), (0.7, 0.97), (1.26, 1.0), (1.8, 0.95), (2.08, 0.82), (2.16, 0.62)]
BOT = [(-2.16, 0.30), (-2.0, 0.17), (2.0, 0.17), (2.16, 0.30)]
def arch(x):
    for xw in (XF, XR):
        d = abs(x - xw); R = RW + 0.065
        if d < R: return round(0.30 + math.sqrt(R * R - d * d), 4)
    return None
secs = []
xs = [-2.16 + 4.32 * k / 120 for k in range(121)]
for x in xs: secs.append([round(x, 4), round(lerp(HW, x), 4), round(lerp(BOT, x), 4), round(lerp(TOP, x), 4), 2.4, 5.0, arch(x)])
CTOP = [(-0.78, 0.76), (-0.35, 0.98), (0.15, 1.12), (0.55, 1.13), (0.95, 1.03), (1.32, 0.86)]
CHW = [(-0.78, 0.60), (-0.3, 0.70), (0.3, 0.72), (0.9, 0.66), (1.32, 0.50)]
csecs = [[round(x, 4), round(lerp(CHW, x), 4), 0.72, round(lerp(CTOP, x), 4), 2.2, 4.0, None] for x in [-0.78 + 2.10 * k / 60 for k in range(61)]]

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
for i, y in enumerate((-0.55, -0.22, 0.22, 0.55)): NOZZLES.append((f"noz_rear{i}", [2.13, y, 0.40], [0, 90, 0], "rear"))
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
        sub=[dict(geo=dict(type="cyl", r=0.255, h=0.02, seg=40), pos=[0, 0, 0.262], **RIM),
             dict(geo=dict(type="array", count=5, radius=0.13, geo=dict(type="box", size=[0.2, 0.06, 0.03])), pos=[0, 0, 0.275], color=[0.86, 0.87, 0.88], metal=1.0, rough=0.16),
             dict(geo=dict(type="cyl", r=0.06, h=0.03), pos=[0, 0, 0.28], color=[0.12, 0.12, 0.13], metal=0.8, rough=0.3),
             dict(geo=dict(type="cyl", r=0.17, h=0.02, seg=32), pos=[0, 0, 0.255], color=[0.85, 0.12, 0.08], metal=0.4, rough=0.4)])
add("body", dict(type="loft", secs=secs, ring=72, belt=0.42, tub=0.60), {**PAINT, "side": "double"}, [0, 0, 0], [0, 0, 0], AT["body"], [0, 1.5, 6.0], fly=u(0.8))
add("canopy", dict(type="loft", secs=csecs, ring=56, belt=0.2), GLASS, [0, 0, 0], [0, 0, 0], AT["canopy"], [0, 1.2, 5.0], fly=u(0.6))
LIT = dict(color=[0.95, 0.96, 1.0], emit=[0.95, 0.97, 1.0], rough=0.2, emitStrength=1.4)
add("lights", dict(type="sphere", r=0.001), LIT, [0, 0, 0], [0, 0, 0], AT["lights"], [0, 0, 5.5], fly=u(0.4),
    sub=[dict(geo=dict(type="box", size=[0.30, 0.20, 0.035], bevel=0.015), pos=[-1.97, s * 0.66, 0.565], rot=[0, -24, s * 18], **LIT) for s in (-1, 1)]
       + [dict(geo=dict(type="box", size=[0.035, 1.30, 0.035], bevel=0.012), pos=[2.075, 0, 0.74], color=[0.8, 0.04, 0.03], emit=[1.0, 0.05, 0.03], rough=0.3)])
# road plank (S7: suction / upside down). Lives in root so it stays with the car; ground plane z = 0 = roll axis height
add("road", dict(type="box", size=[7.0, 2.8, 0.03]), dict(color=[0.25, 0.255, 0.27], rough=0.9), [0, 0, -0.015], [0, 0, 0], 0.0, [0, 0, 0], fly=u(0.01))
parts[-1]["sub"] = [dict(geo=dict(type="box", size=[0.6, 0.08, 0.034]), pos=[x, 0, 0.001], color=[0.95, 0.93, 0.85], rough=0.6) for x in (-2.8, -1.6, -0.4, 0.8, 2.0, 3.2)]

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
root_move = [[0, [0, 0, 0.55]], [u(1.0), [0, 0, 0.55]], [u(2.6), [0, 0, 0]], [u(19.6), [0, 0, 0]], [u(20.4), [0, 0, -0.035]], [u(22.4), [0, 0, -0.035]], [u(22.8), [0, 0, 0]],
             [u(29.7), [0, 0, 0]]]
for k in range(1, 24):
    t = 29.7 + 2.3 * k / 23; f = k / 23; root_move.append([u(t), [round(LX * f * f * (3 - 2 * f), 4), 0, 0]])
root_move += [[u(35.6), [LX, 0, 0]]]
for k in range(1, 21):
    t = 35.6 + 2.2 * k / 20; f = k / 20; root_move.append([u(t), [LX, 0, round(1.15 * math.sin(math.pi * f) ** 0.8, 4)]])
root_move += [[u(38.58), [LX, 0, 0]], [u(38.6), [0, 0, 0]], [u(41.9), [0, 0, 0]], [u(43.5), [0, 0, 0.55]], [1, [0, 0, 0.55]]]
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
H0 = [[-9.8, -5.8, 2.7], [0.3, 0, 0.7]]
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
def shift(c, dx, dz=0): return [[c[0][0] + dx, c[0][1], c[0][2] + dz], [c[1][0] + dx, c[1][1], c[1][2] + dz]]
cam = [[0, *H0], [u(1.0), *H0], [u(2.4), *EX], [u(4.0), *EX], [u(4.6), *TANK], [u(7.4), [-2.0, -4.2, 2.9], [0.3, 0.0, 0.5]],
       [u(7.8), *NOZR], [u(9.2), *NOZR], [u(9.6), *NOZU], [u(10.6), *NOZU], [u(11.0), [-4.6, -4.4, 1.0], [-1.2, 0, 0.35]], [u(12.0), [-4.4, -4.2, 1.0], [-1.2, 0, 0.35]],
       [u(12.4), *FANV], [u(15.2), [3.4, -2.9, -1.6], [1.4, 0, 0.2]], [u(15.6), *BODY], [u(18.0), [-5.8, -6.9, 2.1], [0.1, 0, 0.6]],
       [u(18.4), *SIDE], [u(22.4), [0.4, -7.6, 1.0], [0.4, 0, 0.3]], [u(22.7), *ROLL], [u(25.2), *ROLL2], [u(26.6), *ROLL2], [u(27.8), *ROLL], [u(28.1), *XR3],
       [u(29.7), *XR3], [u(32.0), *shift(SIDE, LX + 0.6)], [u(32.3), *shift(SIDE, LX + 0.6)], [u(35.0), *shift(SIDE, LX, 0.05)], [u(35.4), *shift([[0.4, -9.6, 1.6], [0.2, 0, 0.7]], LX)],
       [u(37.9), *shift([[0.4, -9.8, 1.6], [0.2, 0, 0.6]], LX)], [u(38.6), *XR3], [u(41.4), [-3.9, -6.3, 3.5], [0.6, 0, 0.45]], [u(43.6), *H0], [1, *H0]]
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
