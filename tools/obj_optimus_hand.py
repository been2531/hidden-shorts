"""Writes shotlib/objects/optimus_hand.json: a humanoid-robot hand + forearm modelled after the hands Tesla showed for
Optimus V3 (Tesla AI Weibo teaser 2026-03-11, research/optimus_ref): slim human-proportioned hand in a black knit-glove
skin with dark-grey pads, black cuff past the wrist, champagne-gold satin forearm sleeve, black elbow ring. NO logo/wordmark.
Inside (illustrative, after Tesla's April-2026 patents, NOT a replica): 25 linear actuators in two rings around a central
rotary actuator in the forearm, 3 cables per finger (15) that converge at the wrist centre and fan out through the palm,
4 joints per finger (MCP + PIP + DIP shown), 2-axis wrist. Units = cm, Z up, fingers +Z, palm faces -Y (camera side),
thumb on +X. Finger poses are forward kinematics (Python) -> keyed world moves for the flat `assembly` template.
Times are master seconds (T), stored as u = t / T."""
import json, math, pathlib
import numpy as np
# Design timeline (seconds) per narration scene -> remapped onto the measured VO windows (tools/sb_hs007.py + probe),
# so every shot plays at 1x (mechanism holds stay slow) and the loop stays exact.
DESIGN_B = [0, 2.4, 4.6, 7.6, 11.0, 14.2, 17.6, 22.6, 26.4, 29.7, 33.6, 37.4, 40.0]
AUDIO_B = [0.0, 3.612, 6.582, 9.944, 12.989, 15.21, 17.356, 21.868, 25.051, 28.824, 33.256, 37.305, 39.412]   # VO probe 2026-11-04 (M1, 1.15, mech 0.88 + pauses)
MASTER_B = AUDIO_B or DESIGN_B
T = MASTER_B[-1]
def remap(t):
    for a, b, c, d in zip(DESIGN_B, DESIGN_B[1:], MASTER_B, MASTER_B[1:]):
        if a <= t <= b: return c + (d - c) * (t - a) / (b - a)
    return MASTER_B[-1]
u = lambda t: round(remap(t) / T, 5)          # design time -> u
um = lambda t: round(t / T, 5)                # master time -> u
ud = lambda d: round(d / T, 5)                # duration -> u
def sm(x): return x * x * (3 - 2 * x)
def track(keys, t):
    """keys [(t, value-or-tuple)], smoothstep between, hold outside."""
    if t <= keys[0][0]: return np.array(keys[0][1], float)
    for (a, va), (b, vb) in zip(keys, keys[1:]):
        if a <= t <= b:
            f = sm((t - a) / (b - a)) if b > a else 1.0; return np.array(va, float) + (np.array(vb, float) - np.array(va, float)) * f
    return np.array(keys[-1][1], float)
def Rx(a): a = math.radians(a); c, s = math.cos(a), math.sin(a); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
def Ry(a): a = math.radians(a); c, s = math.cos(a), math.sin(a); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def Rz(a): a = math.radians(a); c, s = math.cos(a), math.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
def euler(R):   # three.js order 'ZYX': R = Rz(c) Ry(b) Rx(a) -> [a, b, c] deg
    b = math.asin(max(-1, min(1, -R[2, 0]))); a = math.atan2(R[2, 1], R[2, 2]); c = math.atan2(R[1, 0], R[0, 0])
    return np.degrees([a, b, c])
def orient(p0, p1):   # rotation taking +Z onto p1-p0 -> (euler deg, length)
    d = np.array(p1, float) - np.array(p0, float); L = float(np.linalg.norm(d)); z = d / L
    b = math.degrees(math.asin(max(-1, min(1, z[0])))); a = math.degrees(math.atan2(-z[1], z[2]))   # R = Ry(b) Rx(a): z -> (sin b, -sin a cos b, cos a cos b)
    return [round(a, 3), round(b, 3), 0.0], L

# ---------------- palette (linear RGB) ----------------
KNIT = dict(color=[0.016, 0.016, 0.018], metal=0.0, rough=0.92, env_k=0.6)       # black knit glove skin
PAD = dict(color=[0.055, 0.056, 0.06], metal=0.0, rough=0.7, env_k=0.8)          # dark-grey tactile pads (teaser patches)
GOLD = dict(color=[0.62, 0.47, 0.28], metal=0.88, rough=0.3, env_k=1.25)         # champagne-gold satin sleeve
BLK = dict(color=[0.02, 0.02, 0.022], metal=0.3, rough=0.45)
ALU = dict(color=[0.72, 0.73, 0.75], metal=0.95, rough=0.28, env_k=1.2)          # aluminium bones / frame
CHROME = dict(color=[0.86, 0.87, 0.9], metal=1.0, rough=0.16)
GRAPH = dict(color=[0.075, 0.08, 0.09], metal=0.65, rough=0.33, env_k=1.2)       # actuator bodies
TEAL = [0.02, 0.62, 0.66]; AMBER = [0.95, 0.55, 0.12]
CABLE = dict(color=[0.80, 0.80, 0.78], metal=0.6, rough=0.35)

# ---------------- hand geometry ----------------
#        x     knuckle z  (proximal, middle, distal) len     radius
FING = {"index": (2.72, 10.0, (4.0, 2.4, 1.95), 0.90), "middle": (0.9, 10.35, (4.4, 2.75, 2.05), 0.93),
        "ring": (-0.95, 10.0, (4.1, 2.6, 1.95), 0.88), "pinky": (-2.72, 9.3, (3.3, 1.95, 1.75), 0.77)}
SPLAY = {"index": 6.0, "middle": 1.0, "ring": -3.5, "pinky": -8.0}     # deg about Y (+ = toward the thumb)
KY = 0.05                                      # knuckle y (palm frame)
THUMB_BASE = np.array([2.6, -0.6, 2.4]); THUMB_L = (4.0, 3.0, 2.5); THUMB_R = (1.04, 0.96, 0.93)
THUMB_B = Ry(33) @ Rz(-58)                     # points up/out to +X, flexes toward the palm centre (-X, -Y)

# ---------------- pose schedule ----------------
HERO = {"index": (10, 14, 8), "middle": (12, 16, 9), "ring": (14, 18, 10), "pinky": (17, 21, 12), "thumb": (6, 10, 12)}
OPEN = {"index": (0, 0, 0), "middle": (0, 2, 0), "ring": (0, 2, 0), "pinky": (2, 3, 0), "thumb": (0, 4, 4)}
def keys_for(f):
    h, o = HERO[f], OPEN[f]; K = [(0, h), (18.0, h), (18.8, o)]
    if f == "index":
        K += [(19.2, o), (22.0, (60, 88, 58)), (22.6, (60, 88, 58)), (23.4, o), (23.8, o), (25.6, (0, 12, 70)), (26.0, (0, 12, 70)), (26.6, o)]
    wave = {"pinky": 26.7, "ring": 27.15, "middle": 27.6, "index": 28.05, "thumb": 28.5}[f]
    curl = (55, 75, 45) if f != "thumb" else (25, 40, 45)
    K += [(wave, o), (wave + 0.5, curl), (wave + 1.05, o)]
    grip = {"index": (38, 48, 30), "middle": (40, 50, 32), "ring": (42, 52, 32), "pinky": (45, 55, 34), "thumb": (18, 26, 28)}[f]
    K += [(35.0, o), (36.2, grip), (36.8, grip), (38.6, h), (T, h)]
    return K
FKEYS = {f: keys_for(f) for f in list(FING) + ["thumb"]}
WRIST = [(0, 0), (29.8, 0), (31.8, 34), (32.6, 34), (33.4, 0), (T, 0)]
def hand_pose(t):
    """-> {name: (pos, R)} for every moving hand part at master time t."""
    Rp = Rx(float(track(WRIST, t))); out = {"palm": (np.zeros(3), Rp)}
    for f, (x, kz, Ls, r) in FING.items():
        ang = track(FKEYS[f], t); p = Rp @ np.array([x, KY, kz]); cum = 0.0
        for i, L in enumerate(Ls):
            cum += ang[i]; R = Rp @ Ry(SPLAY[f]) @ Rx(cum); out[f"{f}{i}"] = (p.copy(), R); p = p + R @ np.array([0, 0, L])
        out[f"{f}_tip"] = (p, R)
    ang = track(FKEYS["thumb"], t); p = Rp @ THUMB_BASE; cum = 0.0
    for i, L in enumerate(THUMB_L):
        cum += ang[i]; R = Rp @ THUMB_B @ Rx(cum); out[f"thumb{i}"] = (p.copy(), R); p = p + R @ np.array([0, 0, L])
    return out
# sample times: every 0.1 s inside any motion, plus hold endpoints
moving = sorted({k[0] for K in list(FKEYS.values()) + [WRIST] for k in K})
TS_ = sorted({round(x, 2) for a, b in zip(moving, moving[1:]) for x in np.linspace(a, b, max(2, int(round((b - a) / 0.1)) + 1))})
POSES = {t: hand_pose(t) for t in TS_}
REST = hand_pose(0.0)
def keyed(name, local_off=(0, 0, 0), Rl=None):
    """part riding on hand segment `name` with a local offset (+ local rotation Rl) -> (pos0, rot0, move keys)."""
    Rl = np.eye(3) if Rl is None else Rl
    lo = np.array(local_off, float); p0, R0 = REST[name]; P0 = p0 + R0 @ lo; E0 = euler(R0 @ Rl); keys = []; prev = E0.copy()
    for t in TS_:
        p, R = POSES[t][name]; P = p + R @ lo; E = euler(R @ Rl)
        E = prev + ((E - prev + 180) % 360 - 180); prev = E          # unwrap
        keys.append([u(t), [round(v, 4) for v in (P - P0)], [round(v, 3) for v in (E - E0)]])
    keys.append([1, keys[-1][1], keys[-1][2]])
    return [round(v, 4) for v in P0], [round(v, 3) for v in E0], keys

# ---------------- parts ----------------
parts, actions = [], []
FLY = ud(0.6)
def add(name, geo, mat, pos, rot, at, explode, explode_rot=None, keys=None, sub=None, fly=FLY, role="", **kw):
    p = dict(name=name, geo=geo, **mat, pos=pos, rot=rot, explode=explode, at=u(at), fly=fly, **kw)
    if explode_rot: p["explode_rot"] = explode_rot
    if sub: p["sub"] = sub
    p["_role"] = role; parts.append(p)
    if keys: actions.append(dict(parts=[name], move=keys, ease="linear"))
    return p
NUL = dict(type="sphere", r=0.001)
def capsule(r, L, tip=False):
    """lathe outline (axis +Z, base at 0): rounded at both ends, fuller fingertip."""
    e = r * (1.0 if tip else 0.55); n = 7; pts = [[0, -r * 0.35]]
    for k in range(1, n + 1): a = math.pi / 2 * k / n; pts.append([round(r * math.sin(a), 4), round(-r * 0.35 + r * 0.35 * (1 - math.cos(a)), 4)])
    top = L + (0.1 if tip else r * 0.3)
    for k in range(n, -1, -1): a = math.pi / 2 * k / n; pts.append([round(r * 0.98 * math.sin(a), 4), round(top - e + e * math.cos(a) if k else top, 4)])
    return dict(type="lathe", pts=pts, seg=40)

AT = {}
# --- forearm core: central rotary actuator + 25 linear actuators (16 outer + 9 inner ring)
add("rotary", dict(type="cyl", r=1.02, h=12.6), GRAPH, [0, 0, -22.2], [0, 0, 0], 4.6, [0, 0, -9.0], role="core",
    sub=[dict(geo=dict(type="cyl", r=1.12, h=1.0), pos=[0, 0, -0.2], **ALU), dict(geo=dict(type="torus", r=1.06, tube=0.09), pos=[0, 0, 11.9], color=TEAL, metal=0.2, rough=0.3, emit=TEAL, emitStrength=0.0),
         dict(geo=dict(type="cyl", r=0.55, h=1.4), pos=[0, 0, 12.6], **CHROME)])
ACT = []
def actuator(name, x, y, r, z0, h, at, ex):
    sub = [dict(geo=dict(type="cyl", r=r * 1.12, h=0.55), pos=[0, 0, h - 0.55], **ALU),            # collar
           dict(geo=dict(type="cyl", r=r * 1.12, h=0.4), pos=[0, 0, 0], **ALU),
           dict(geo=dict(type="cyl", r=0.09, h=2.6), pos=[0, 0, h], **CHROME),                     # piston rod
           dict(geo=dict(type="sphere", r=0.16), pos=[0, 0, h + 2.6], **CHROME)]
    add(name, dict(type="cyl", r=r, h=h), GRAPH, [round(x, 4), round(y, 4), z0], [0, 0, 0], at, ex, role="core", sub=sub); ACT.append(name)
OUT, INN = [], []
for k in range(16):
    a = 2 * math.pi * k / 16 + math.pi / 16; x, y = 2.5 * math.cos(a), 2.5 * math.sin(a); z0 = -20.4 + 0.9 * (k % 2)
    actuator(f"act_o{k}", x, y, 0.36, z0, 9.0, 5.0 + 0.075 * k, [round(4.5 * math.cos(a), 3), round(4.5 * math.sin(a), 3), -3.0 - 1.5 * (k % 3)]); OUT.append((x, y, z0 + 9.0 + 2.6 + 0.16))
for k in range(9):
    a = 2 * math.pi * k / 9; x, y = 1.42 * math.cos(a), 1.42 * math.sin(a); z0 = -19.6
    actuator(f"act_i{k}", x, y, 0.29, z0, 8.0, 6.25 + 0.06 * k, [round(3.0 * math.cos(a), 3), round(3.0 * math.sin(a), 3), -6.0]); INN.append((x, y, z0 + 8.0 + 2.6 + 0.16))
# --- elbow ring
add("elbow_ring", dict(type="cyl", r=3.72, r2=3.62, h=1.8), {**BLK, "rough": 0.6}, [0, 0, -24.3], [0, 0, 0], 7.0, [0, 0, -5.0], role="shell")
# --- forearm cables: 15 (3 per finger) from outer-ring rod tops to the wrist centre; finger f uses OUT[3i..3i+2]
WC = np.array([0.0, 0.0, -0.3])               # cable crossing point = wrist rotation centre (anti-crosstalk)
CAB_ORDER = ["thumb", "index", "middle", "ring", "pinky"]
CABS_F = {f: [] for f in CAB_ORDER}
for i in range(15):
    f = CAB_ORDER[i // 3]; k = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14][i]
    p0 = np.array(OUT[k]); mid = WC + np.array([0, 0, -2.6]) + 0.35 * np.array([p0[0], p0[1], 0]) / 2.5
    for j, (a_, b_) in enumerate(((p0, mid), (mid, WC))):
        rot, L = orient(a_, b_)
        add(f"cab_{i}_{j}", dict(type="cyl", r=0.045, h=round(L, 4), seg=8), CABLE, [round(v, 4) for v in a_], rot, 8.0 + 0.07 * i + 0.25 * j,
            [round(0.8 * p0[0], 3), round(0.8 * p0[1], 3), 2.5], fly=ud(0.5), role="cable"); CABS_F[f].append(f"cab_{i}_{j}")
# --- wrist: universal joint (forearm yoke static, hand yoke rides with the palm)
add("wrist_yoke_f", dict(type="box", size=[2.6, 0.5, 1.1], bevel=0.2), ALU, [0, 0, -1.55], [0, 0, 0], 11.0, [0, 0, -3.5], role="wrist",
    sub=[dict(geo=dict(type="box", size=[0.45, 0.6, 1.5], bevel=0.15), pos=[1.15, 0, 1.0], **ALU), dict(geo=dict(type="box", size=[0.45, 0.6, 1.5], bevel=0.15), pos=[-1.15, 0, 1.0], **ALU),
         dict(geo=dict(type="cyl", r=1.25, h=0.5), pos=[0, 0, -0.6], **GRAPH)])
add("wrist_cross", dict(type="cyl", r=0.2, h=2.5), CHROME, [-1.25, 0, -0.3], [0, 90, 0], 11.35, [0, -3.0, 0], role="wrist")
pos, rot, ks = keyed("palm", (0, 0, 0.55))
add("wrist_yoke_h", NUL, ALU, pos, rot, 11.7, [0, 0, 3.5], keys=ks, role="wrist",
    sub=[dict(geo=dict(type="box", size=[0.6, 0.45, 1.4], bevel=0.15), pos=[0, -1.05, -0.3], **ALU), dict(geo=dict(type="box", size=[0.6, 0.45, 1.4], bevel=0.15), pos=[0, 1.05, -0.3], **ALU),
         dict(geo=dict(type="box", size=[2.2, 2.3, 0.4], bevel=0.15), pos=[0, 0, 0.45], **ALU)])
# --- palm frame + knuckle bearings
pos, rot, ks = keyed("palm")
MC = [dict(geo=dict(type="box", size=[3.4, 0.6, 1.3], bevel=0.22), pos=[0.1, 0.5, 1.45], **ALU)]          # carpal base plate
for f, (x, kz, Ls, r) in FING.items():
    a_, b_ = np.array([x * 0.42, 0.5, 1.6]), np.array([x, 0.5, kz - 1.0]); rot_, L = orient(a_, b_)
    MC.append(dict(geo=dict(type="box", size=[0.72, 0.62, round(L, 3)], bevel=0.2), pos=[round(v, 4) for v in (a_ + b_) / 2], rot=rot_, **ALU))
MC.append(dict(geo=dict(type="box", size=[7.0, 0.5, 0.7], bevel=0.2), pos=[0.0, 0.5, 8.4], **ALU))             # transverse bar under the knuckles
MC.append(dict(geo=dict(type="box", size=[1.5, 0.6, 1.6], bevel=0.25), pos=[2.05, 0.3, 2.3], **CHROME))          # thumb base block
add("palm_frame", NUL, ALU, pos, rot, 12.2, [0, 3.5, 1.5], keys=ks, role="frame", sub=MC)
for f, (x, kz, Ls, r) in FING.items():
    add(f"knuckle_{f}", NUL, CHROME, pos, rot, 12.5 + 0.08 * list(FING).index(f), [x * 0.6, 2.0, 3.0], keys=ks, role="frame",
        sub=[dict(geo=dict(type="cyl", r=0.42, h=1.35), pos=[x - 0.675, KY, kz], rot=[0, 90, 0], **CHROME), dict(geo=dict(type="box", size=[1.1, 0.6, 1.6], bevel=0.15), pos=[x, 0.45, kz - 0.9], **ALU)])
# palm cables: wrist centre -> each finger base (palm frame), one bundle per finger (3 strands, fanned)
WCp = WC.copy()
for fi, f in enumerate(CAB_ORDER):
    tgt = THUMB_BASE + np.array([0, -0.1, 0]) if f == "thumb" else np.array([FING[f][0] - 0.3 * math.sin(math.radians(SPLAY[f])), -0.42, FING[f][1] - 0.3])
    for s in range(3):
        d = np.array([(s - 1) * 0.16, 0, 0]); rot_, L = orient(WCp + d * 0.2, tgt + d)
        _p, E0, keys = keyed("palm", tuple(WCp + d * 0.2), Ry(rot_[1]) @ Rx(rot_[0]))
        add(f"pcab_{f}{s}", dict(type="cyl", r=0.045, h=round(L, 4), seg=8), CABLE, _p, E0, 12.9 + 0.09 * fi + 0.03 * s,
            [0, -2.0, 1.5], keys=keys, fly=ud(0.5), role="cable"); CABS_F[f].append(f"pcab_{f}{s}")
# --- finger bones (aluminium + chrome joint pin) and knit skins (+ grey pads)
BONES, SKINS, PINS = [], [], []
for fi, (f, (x, kz, Ls, r)) in enumerate(list(FING.items()) + [("thumb", (0, 0, THUMB_L, THUMB_R[0]))]):
    Ls = THUMB_L if f == "thumb" else Ls
    for i, L in enumerate(Ls):
        rr = THUMB_R[i] if f == "thumb" else r * (1, 0.94, 0.9)[i]
        pos, rot, ks = keyed(f"{f}{i}")
        bw = rr * 1.15
        add(f"bone_{f}{i}", NUL, ALU, pos, rot, 14.3 + 0.28 * fi + 0.09 * i, [round(0.5 * (pos[0]), 3), -3.0 - 0.6 * i, 1.6 + 1.2 * i], keys=ks, role="bone",
            sub=[dict(geo=dict(type="box", size=[round(bw, 3), round(rr * 0.95, 3), round(L - 0.35, 3)], bevel=0.14), pos=[0, 0.05, round(L / 2, 3)], **ALU),
                 dict(geo=dict(type="cyl", r=round(rr * 0.42, 3), h=round(bw + 0.2, 3)), pos=[round(-(bw + 0.2) / 2, 3), 0, 0], rot=[0, 90, 0], **CHROME)])
        BONES.append(f"bone_{f}{i}")
        tip = i == len(Ls) - 1
        pads = []
        if tip: pads.append(dict(geo=dict(type="box", size=[round(rr * 1.2, 3), 0.3, round(L * 0.62, 3)], bevel=0.13), pos=[0, round(-rr * 0.86, 3), round(L * 0.55, 3)], **PAD))
        if i == 0 and f != "thumb": pads.append(dict(geo=dict(type="box", size=[round(rr * 1.15, 3), 0.3, round(L * 0.45, 3)], bevel=0.12), pos=[0, round(rr * 0.85, 3), round(L * 0.45, 3)], **PAD))
        add(f"skin_{f}{i}", capsule(round(rr, 3), L, tip), KNIT, pos, rot, 16.4 + 0.05 * fi + 0.04 * i, [round(0.9 * pos[0], 3), -5.5, 3.0 + 1.4 * i], keys=ks, role="skin", sub=pads or None)
        SKINS.append(f"skin_{f}{i}")
# finger tendon ribbons (palm side, through the phalanx channels): index highlighted during the pull
RIB = []
for f, (x, kz, Ls, r) in FING.items():
    K0 = np.array([x, KY, kz]); RF = Ry(SPLAY[f])
    def prof(t):
        P = POSES[t]; Rp = P["palm"][1]; pts = []
        p, R = P[f"{f}0"]; pts.append(p + R @ np.array([0, -0.38, -0.35]))
        for i, L in enumerate(Ls):
            p, R = P[f"{f}{i}"]
            for s_ in (0.15, 0.5, 0.85): pts.append(p + R @ np.array([0, -0.36 * (1, 0.94, 0.9)[i] * r / 0.8, s_ * L]))
        q = [RF.T @ (Rp.T @ w - K0) for w in pts]
        return [round(v, 4) for qq in q for v in (qq[1], qq[2])]
    rk = [[u(t), prof(t)] for t in TS_]; rk.append([1, rk[-1][1]])
    _p, _r, _k = keyed("palm", tuple(K0), RF @ Rz(90))
    add(f"tendon_{f}", dict(type="ribbon", h=0.24, thick=0.07, keys=rk), {**CABLE, "side": "double", "emit": TEAL}, _p, _r, 16.0 + 0.06 * list(FING).index(f), [0, -2.5, 0], keys=_k, fly=ud(0.5), role="cable", emitStrength=0)
    RIB.append(f"tendon_{f}")
# palm skin, thenar, back-of-hand pad
def smooth_closed(P, n=8):
    P = np.array(P, float); out = []
    for i in range(len(P)):
        p0, p1, p2, p3 = P[i - 1], P[i], P[(i + 1) % len(P)], P[(i + 2) % len(P)]
        for k in range(n):
            t = k / n; out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return [[round(a, 4), round(b, 4)] for a, b in out]
PALM_OUT = smooth_closed([(-2.4, 0.7), (-3.15, 3.0), (-3.45, 6.4), (-3.3, 8.75), (-2.0, 9.8), (0.9, 10.25), (2.75, 9.95), (3.45, 8.9),
                          (3.5, 6.6), (3.65, 4.3), (3.15, 2.1), (2.4, 0.7)])     # front view, palm frame (x, z); bevel adds ~0.6
BV = 0.62
_p, _r, _k = keyed("palm", (0, 0.62, 0), Rx(90))
add("palm_skin", dict(type="extrude", shape=PALM_OUT, depth=1.24, bevel=BV), KNIT, _p, _r, 16.25, [0, -6.0, 2.0], keys=_k, role="skin",
    sub=[dict(geo=dict(type="box", size=[4.6, 2.2, 0.3], bevel=0.13), pos=[0.1, 6.6, -BV - 0.04], **PAD)])      # back-of-hand pad (+Y)
# black cuff over the wrist + gold forearm sleeve (full shell, slides down off the arm)
CUFF_PTS = [[0, -3.6], [2.66, -3.6], [2.8, -3.45], [2.74, -1.6], [2.45, 0.0], [2.1, 0.65], [1.6, 0.95], [0, 0.95]]
add("cuff", dict(type="lathe", pts=CUFF_PTS, seg=48), KNIT, [0, 0, 0], [0, 0, 0], 17.3, [0, 0, 4.5], role="shell")
SL = [(-3.2, 2.76), (-5.5, 3.12), (-9.0, 3.5), (-13.0, 3.74), (-17.5, 3.78), (-20.8, 3.68), (-22.7, 3.58)]
sl_pts = [[0.0, -22.7]] + [[r, z] for z, r in reversed(SL)] + [[0.0, -3.2]]
add("sleeve", dict(type="lathe", pts=[[r, z] for r, z in sl_pts], seg=72), GOLD, [0, 0, 0], [0, 0, 0], 17.05, [0, 0, -16.0], role="shell", side="double",
    sub=[dict(geo=dict(type="torus", r=3.84, tube=0.022), pos=[0, 0, -14.6], color=[0.18, 0.13, 0.08], metal=0.5, rough=0.5)])   # thin seam line
# ---------------- visibility (no floaters): visible in hero/burst/overview, hidden until ~0.45 s before its fly-in ----------------
XR0, XR1, XR2, XR3 = 17.8, 18.6, 33.8, 34.6   # x-ray window (skin + sleeve ghosted)
GHOST = {"skin": 0.12, "shell": 0.1}
for p in parts:
    seat = p["at"] * T; fs = seat - p["fly"] * T
    h0, h1 = remap(3.9), remap(4.3)
    k = [[0, 1], [um(h0), 1], [um(h1), 0], [um(max(h1 + 0.01, fs - 0.15)), 0], [um(max(h1 + 0.02, fs - 0.02)), 1]]
    g = GHOST.get(p["_role"])
    if g is not None: k += [[u(XR0), 1], [u(XR1), g], [u(XR2), g], [u(XR3), 1]]
    k.append([1, 1])
    actions.append(dict(parts=[p["name"]], alpha=k))
for p in parts: p.pop("_role")
# ---------------- mechanism highlights ----------------
IDX_ACT = "act_o3"                       # index cables = OUT[3..5]
pull = [[0, [0, 0, 0]], [u(19.2), [0, 0, 0]], [u(22.0), [0, 0, -0.9]], [u(22.6), [0, 0, -0.9]], [u(23.4), [0, 0, 0]], [u(23.8), [0, 0, 0]],
        [u(25.6), [0, 0, -0.6]], [u(26.0), [0, 0, -0.6]], [u(26.6), [0, 0, 0]], [1, [0, 0, 0]]]
actions.append(dict(parts=[IDX_ACT, "act_o4"], move=pull, ease="sine"))
hl = [[0, 0], [u(18.9), 0], [u(19.3), 1.0], [u(22.6), 1.0], [u(23.2), 0], [u(23.7), 0], [u(24.0), 1.0], [u(26.0), 1.0], [u(26.5), 0], [1, 0]]
for n in parts:
    if n["name"] in ([IDX_ACT, "act_o4", "tendon_index"] + CABS_F["index"]): n["emit"] = TEAL
actions.append(dict(parts=[IDX_ACT, "act_o4", "tendon_index"] + CABS_F["index"], emit=hl))
# 22 DoF wave: all joint pins glow (bones carry the pins)
for n in parts:
    if n["name"].startswith("bone_"): n["emit"] = TEAL
actions.append(dict(parts=BONES, emit=[[0, 0], [u(26.6), 0], [u(26.9), 0.55], [u(29.4), 0.55], [u(29.8), 0], [1, 0]]))
# wrist bend: the crossing at the wrist centre glows (all cables + cross pin), fingers stay put
allc = [c for v in CABS_F.values() for c in v] 
for n in parts:
    if n["name"] in allc + ["wrist_cross"]: n["emit"] = TEAL
actions.append(dict(parts=[c for c in allc if c not in CABS_F["index"]] + ["wrist_cross"], emit=[[0, 0], [u(29.9), 0], [u(30.3), 0.9], [u(32.9), 0.9], [u(33.4), 0], [1, 0]]))
# catch: fingertip pads glow amber (touch sensors / wear) during the grip
for n in parts:
    if n["name"].startswith("skin_") and n["name"].endswith("2"):
        for s in n.get("sub", []): s["emit"] = AMBER
actions.append(dict(parts=[f"skin_{f}2" for f in list(FING) + ["thumb"]], emit=[[0, 0], [u(35.2), 0], [u(35.9), 0.8], [u(37.0), 0.8], [u(37.6), 0], [1, 0]]))
# ---------------- camera ----------------
H0 = [[11.5, -42.0, 31.0], [0.45, -0.5, 0.1]]                  # hero: 3/4 palm view, whole hand + forearm
WIDE = [[22.0, -78.0, 14.0], [0, 0, -1.5]]
WIDE2 = [[-8.0, -80.0, 15.0], [0, 0, -1.5]]                 # exploded overview
CORE = [[6.5, -15.5, -3.0], [0, 0, -11.5]]                 # actuator rings from above-front
CORE2 = [[5.0, -12.5, -5.0], [0, 0, -11.0]]
CABV = [[6.0, -15.5, 2.0], [0, 0, -3.5]]                   # cables converging to the wrist
WRV = [[6.5, -17.0, 6.0], [0, 0, 3.5]]                     # wrist joint + palm frame
HANDV = [[11.0, -37.0, 13.0], [0.3, 0, 8.5]]                 # whole hand (bones + skins)
IDX = [[21.0, -15.0, 12.0], [1.6, -1.0, 12.8]]              # index finger, side-front, x-ray
IDX2 = [[20.0, -14.5, 12.5], [1.8, -1.2, 13.0]]
DOF = [[13.0, -37.0, 14.0], [0.2, 0, 12.0]]                 # all five fingers
WSIDE = [[44.0, -14.0, 14.0], [0, -4.0, 12.5]]                # wrist bend in profile
TIPS = [[10.0, -27.0, 14.0], [0.6, -1.5, 10.0]]             # fingertip pads (catch)
cam = [[0, *H0], [u(0.68), *H0], [u(1.9), *WIDE], [u(4.0), *WIDE2], [u(4.6), *CORE], [u(7.4), *CORE2],
       [u(8.0), *CABV], [u(10.6), [5.5, -13.5, -0.5], [0, 0, -4.5]], [u(11.3), *WRV], [u(13.8), [6.0, -19.0, 8.0], [0, 0, 5.0]],
       [u(14.6), *HANDV], [u(17.6), [12.0, -36.0, 12.0], [0.6, 0, 8.0]], [u(18.8), *IDX], [u(22.6), *IDX2], [u(26.0), *IDX2],
       [u(26.8), *DOF], [u(29.4), *DOF], [u(30.2), *WSIDE], [u(33.2), *WSIDE], [u(34.4), *TIPS], [u(37.0), [9.5, -25.5, 13.5], [0.6, -1.5, 10.0]],
       [u(39.2), *H0], [1, *H0]]
obj_extra = dict(scene_t=[round(v, 3) for v in MASTER_B], remap=dict(design=DESIGN_B, master=[round(v, 3) for v in MASTER_B]), design_to_master={})
obj = dict(**obj_extra, _doc="Optimus-style humanoid hand + forearm (no logo); built by tools/obj_optimus_hand.py; master timeline T=%.1f s" % T,
           master_seconds=T, bg=[0.90, 0.865, 0.80], env=0.85, lens=36, near=0.5, view_offset=0.1, shadow_extent=34, hemi=0.55,
           lights=[[[6, -9, 10], 2.6, [1, 0.97, 0.92]], [[-8, -3, 5], 1.1, [0.75, 0.85, 1.0]], [[3, 8, 4], 1.4, [1.0, 0.9, 0.8]]],
           timeline=dict(overshoot=1.4, float=0.10, float_cycles=3, pulse=0.03, shake=0.0),
           intro=dict(start=u(0.68), end=u(1.35), stagger=0.3),
           parts=parts, actions=actions, camera=dict(keys=cam, ease="sine"), stage=dict(bloom=False, logdepth=True))
out = pathlib.Path(__file__).resolve().parents[1] / "shotlib/objects/optimus_hand.json"
out.write_text(json.dumps(obj)); print(out, len(parts), "parts", out.stat().st_size // 1024, "KB")
