"""Writes the reusable assembly object shotlib/objects/padlock.json (hs_014 pin-tumbler padlock; reusable for any keyed pin-tumbler lock).
Own procedural geometry, NO logo / text: generic laminated-steel padlock (9 riveted plates, 4 rivets), chrome U-shackle (toe + longer
heel leg), brass plug (+ cam bar on top), ghost pin chamber, 4 pin stacks (brass key pins of varying length, steel driver pins, helical
springs), teal shear line, two steel locking balls, the right key (brass, bitted to the stacks) and a wrong key (steel, pin 2 too high).
1 unit = 5 mm (body 8 x 6.8 x 4 units ~ 40 mm wide). Upright frame: plug axis +z (key enters from below), pins point +x, camera side -y.
For the pin beats the ROOT rotates -90 deg about y so the plug lies horizontal with pins pointing up (classic cutaway view).
Fade-in rule: every material alpha 1; fades only via alpha actions (asm_kit.Kit.finish). Master timeline = hs_014 episode seconds."""
import json, math, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from asm_kit import Kit, tube, CREAM, TEAL, ORANGE, LIGHTS
from hs014_common import windows, KEYS, ROOT
B = windows(); T = round(B[-1], 3); S = dict(zip(KEYS, B))
K = Kit(T); P, A, u = K.P, K.A, K.u
AL = {}
def AK(names, *pairs):
    for n in (names if isinstance(names, list) else [names]): AL.setdefault(n, []).extend(pairs)
STEEL = dict(color=[0.70, 0.72, 0.75], metal=0.9, rough=0.32, env_k=1.0)
CHROME = dict(color=[0.86, 0.87, 0.89], metal=1.0, rough=0.12, env_k=1.3, emit=TEAL)
BRASS = dict(color=[0.86, 0.66, 0.30], metal=0.85, rough=0.3, emit=[1.0, 0.75, 0.3])
DRIVER = dict(color=[0.42, 0.47, 0.55], metal=0.7, rough=0.3, emit=ORANGE)
SPRING = dict(color=[0.45, 0.47, 0.50], metal=0.8, rough=0.35, emit=TEAL)
GHOST = dict(color=[0.62, 0.66, 0.70], metal=0.4, rough=0.4, side="double")
WKEY = dict(color=[0.55, 0.60, 0.68], metal=0.9, rough=0.3)
BALL = dict(color=[0.85, 0.86, 0.88], metal=1.0, rough=0.1, emit=TEAL)
GT = dict(color=TEAL, emit=TEAL, rough=0.3)
DARK = dict(color=[0.08, 0.08, 0.09], rough=0.6)
# ---------------------------------------------------------------- body: 9 laminated plates + rivets
BX, BY, Z0, Z1, NPL = 4.0, 2.0, -3.2, 3.6, 9
TH = (Z1 - Z0) / NPL
def rrect(hx, hy, r, n=6):
    pts = []
    for cx, cy, a0 in ((hx - r, hy - r, 0), (-hx + r, hy - r, 90), (-hx + r, -hy + r, 180), (hx - r, -hy + r, 270)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n); pts.append([round(cx + r * math.cos(a), 4), round(cy + r * math.sin(a), 4)])
    return pts
PLATES = []
for i in range(NPL):
    nm = f"plate{i}"; PLATES.append(nm); sh = 0.03 * ((i % 3) - 1)
    P(nm, dict(type="extrude", shape=rrect(BX, BY, 0.9), depth=TH - 0.06, bevel=0.03), dict(STEEL, color=[0.70 + sh, 0.72 + sh, 0.75 + sh]), pos=(0, 0, Z0 + i * TH + 0.03))
RIV = []
for k, (x, y) in enumerate(((-3.3, -1.3), (3.3, -1.3), (-3.3, 1.3), (3.3, 1.3))):
    nm = f"rivet{k}"; RIV.append(nm)
    P(nm, dict(type="cyl", r=0.22, h=Z1 - Z0 + 0.12, seg=20), STEEL, pos=(x, y, Z0 - 0.06),
      sub=[dict(geo=dict(type="cyl", r=0.36, h=0.1, seg=24), pos=[0, 0, Z1 - Z0 + 0.06], **STEEL),
           dict(geo=dict(type="cyl", r=0.36, h=0.1, seg=24), pos=[0, 0, -0.04], **STEEL)])
# ---------------------------------------------------------------- shackle (toe left, heel right) + balls
LX, SR, STOP = 2.2, 0.55, 6.3
sh_pts = [[-LX, 0, 2.9], [-LX, 0, STOP]] + [[round(-LX * math.cos(math.pi * i / 16), 4), 0, round(STOP + LX * math.sin(math.pi * i / 16), 4)] for i in range(1, 16)] + [[LX, 0, STOP], [LX, 0, 2.3]]
P("shackle", tube(sh_pts, SR, 24), CHROME)
BZ = 3.15
P("ball_l", dict(type="sphere", r=0.42), BALL, pos=(-1.55, 0, BZ))
P("ball_r", dict(type="sphere", r=0.42), BALL, pos=(1.55, 0, BZ))
# ---------------------------------------------------------------- plug (+cam) / pin chamber / shear line
P("plug", dict(type="cyl", r=1.0, h=5.0, seg=48), BRASS, pos=(0, 0, -2.5),
  sub=[dict(geo=dict(type="box", size=[2.26, 0.9, 0.9], bevel=0.12), pos=[0, 0, 5.6], color=[0.72, 0.56, 0.26], metal=0.85, rough=0.3)])
P("chamber", dict(type="box", size=[2.5, 1.2, 4.6], bevel=0.1), GHOST, pos=(2.25, 0, 0))
P("shear", dict(type="box", size=[0.05, 1.3, 4.7]), GT, pos=(1.0, 0, 0))
X0, LD, XS = -0.35, 0.9, 3.25
PZ = [1.6, 0.55, -0.5, -1.55]
LK = [0.95, 0.65, 1.15, 0.8]
RIGHT = [0.4, 0.7, 0.2, 0.55]                 # lift that puts each split on the shear line (x = 1.0)
WRONG = [0.4, 1.05, 0.2, 0.55]                # pin 2 lifted too high -> key pin crosses the shear line
assert all(abs(X0 + LK[i] + RIGHT[i] - 1.0) < 1e-9 for i in range(4))
KP, DP, SP = [], [], []
for i, z in enumerate(PZ):
    KP.append(f"kpin{i}"); DP.append(f"dpin{i}"); SP.append(f"spring{i}")
    P(f"kpin{i}", dict(type="cyl", r=0.26, h=LK[i], seg=24), BRASS, pos=(X0, 0, z), rot=(0, 90, 0))
    P(f"dpin{i}", dict(type="cyl", r=0.26, h=LD, seg=24), DRIVER, pos=(X0 + LK[i] + 0.01, 0, z), rot=(0, 90, 0))
    L = XS - (X0 + LK[i] + LD)
    P(f"spring{i}", dict(type="helix", r=0.2, turns=7, h=L, wire=0.045), SPRING, pos=(XS, 0, z), rot=(0, -90, 0))
GR = dict(color=[0.95, 0.12, 0.10], emit=[1.0, 0.1, 0.08], emitStrength=1.0, rough=0.3)
P("jam", dict(type="torus", r=0.5, tube=0.07), GR, pos=(1.15, -0.6, PZ[1]), rot=(90, 0, 0))
# ---------------------------------------------------------------- keys (blade in the x-z plane, thickness y; origin on the plug axis)
def blade(lifts):
    h = [X0 + l for l in lifts]
    top = [[0.75, -3.8], [0.75, -2.25]]
    zs = PZ[::-1]; hs = h[::-1]
    for j, (z, hh) in enumerate(zip(zs, hs)):
        top += [[round(hh, 3), round(z - 0.17, 3)], [round(hh, 3), round(z + 0.17, 3)]]
        if j < 3: top.append([round(max(hh, hs[j + 1]) + 0.22, 3), round((z + zs[j + 1]) / 2, 3)])
    top += [[round(hs[-1] - 0.05, 3), 2.2], [-0.3, 2.45], [-0.85, 2.1]]
    return [[-0.85, -3.8]] + [[0.75, -3.8]] + top[1:]
def key(nm, lifts, mat):
    P(nm, dict(type="extrude", shape=blade(lifts), depth=0.3, bevel=0.02), mat, pos=(0, 0.15, 0), rot=(90, 0, 0),
      sub=[dict(geo=dict(type="cyl", r=1.55, h=0.3, seg=48), pos=[-0.05, -5.2, 0], **{k: v for k, v in mat.items() if k != "emit"}),
           dict(geo=dict(type="cyl", r=0.45, h=0.34, seg=32), pos=[-0.05, -5.85, -0.02], color=CREAM, rough=0.8)])
key("key", RIGHT, BRASS)
key("wkey", WRONG, WKEY)
# ---------------------------------------------------------------- timeline
PL, CY, PI, KY, WR, TU, HI, BK = (S[k] for k in KEYS[1:])
SIDE = ([6.3, 0, -0.8], [0, 22, 0]); OUT = ([0, 0, -7.0], [0, 0, 0]); IN = ([0, 0, 0], [0, 0, 0]); TURN = ([0, 0, 0], [0, 0, 90])
def mk(*pairs): return K.mkeys(*[(t, *st) for t, st in pairs])
A("key", move=mk((0, SIDE), (PL + 0.1, SIDE), (PL + 0.2, OUT), (KY + 0.2, OUT), (KY + 1.6, IN), (WR + 0.1, IN), (WR + 0.8, OUT), (TU + 0.5, OUT), (TU + 1.3, IN),
                 (TU + 2.4, IN), (TU + 3.2, TURN), (HI + 0.2, TURN), (HI + 1.0, IN), (HI + 1.1, IN), (HI + 2.2, SIDE)))
AK("key", (0, 1), (PL + 0.05, 1), (PL + 0.15, 0), (KY + 0.1, 0), (KY + 0.4, 1), (WR + 0.7, 1), (WR + 0.8, 0), (TU + 0.4, 0), (TU + 0.6, 1))
A("key", emit=K.akeys((KY + 2.8, 0), (KY + 3.2, 0.35), (KY + 4.2, 0.35), (KY + 4.6, 0), (HI + 2.2, 0), (HI + 2.6, 0.45), (HI + 4.6, 0.45), (HI + 5.0, 0)))
A("wkey", move=mk((0, OUT), (WR + 0.8, OUT), (WR + 1.6, IN), (TU + 0.0, IN), (TU + 0.6, OUT)))
AK("wkey", (0, 0), (WR + 0.7, 0), (WR + 0.9, 1), (TU + 0.5, 1), (TU + 0.6, 0))
# body: plates fan apart, then slide back and fade; rivets pull out; return during the history beat
for i, nm in enumerate(PLATES):
    dz = (i - (NPL - 1) / 2) * 0.55
    A(nm, move=K.mkeys((PL + 0.2, [0, 0, 0]), (PL + 1.5, [0, 0, dz]), (PL + 2.0, [0, 0, dz]), (PL + 3.2 + 0.05 * i, [0, 7.0, dz * 1.4]), (HI + 0.4, [0, 7.0, dz * 1.4]),
                       (HI + 1.6, [0, 0, dz]), (HI + 2.0, [0, 0, 0])))
AK(PLATES, (0, 1), (PL + 2.4, 1), (PL + 3.3, 0), (HI + 0.4, 0), (HI + 1.1, 1))
A(RIV, move=K.mkeys((PL + 0.1, [0, 0, 0]), (PL + 1.0, [0, 0, 9.0]), (HI + 1.6, [0, 0, 9.0]), (HI + 2.3, [0, 0, 0])))
AK(RIV, (0, 1), (PL + 0.6, 1), (PL + 1.0, 0), (HI + 1.6, 0), (HI + 2.0, 1))
# shackle + balls hidden while the root is rotated
AK(["shackle"], (0, 1), (CY + 0.3, 1), (CY + 0.8, 0), (TU + 1.6, 0), (TU + 2.2, 1))
AK(["ball_l", "ball_r"], (0, 1), (CY + 0.3, 1), (CY + 0.8, 0), (TU + 1.6, 0), (TU + 2.2, 1))
# plug ghosts for the cutaway; chamber + shear line only in the pin beats
AK("plug", (0, 1), (CY + 1.8, 1), (CY + 2.6, 0.3), (TU + 1.6, 0.3), (TU + 2.2, 1))
AK("chamber", (0, 0), (CY + 0.6, 0), (CY + 1.4, 0.22), (TU + 1.6, 0.22), (TU + 2.1, 0))
AK("shear", (0, 0), (PI + 4.3, 0), (PI + 4.7, 1), (TU + 1.6, 1), (TU + 2.1, 0))
A("shear", emit=K.akeys((PI + 4.4, 0.5), (KY + 2.6, 0.5), (KY + 3.0, 1.6), (KY + 4.3, 1.6), (KY + 4.7, 0.5)))
PINS = KP + DP + SP
AK(PINS, (0, 1), (TU + 1.8, 1), (TU + 2.3, 0), (BK + 1.0, 0))
# pin lifts: right key -> drop -> wrong key -> drop -> right key
def lift_keys(i, lifts_by_phase):
    return K.mkeys(*[(t, [l, 0, 0]) for t, l in lifts_by_phase])
for i in range(4):
    ph = [(0, 0), (KY + 1.7 + 0.15 * i, 0), (KY + 2.6 + 0.15 * i, RIGHT[i]), (WR + 0.15, RIGHT[i]), (WR + 0.7, 0), (WR + 1.6, 0), (WR + 2.1, WRONG[i]),
          (TU + 0.05, WRONG[i]), (TU + 0.6, 0), (TU + 1.3, 0), (TU + 1.7, RIGHT[i])]
    A([KP[i], DP[i]], move=lift_keys(i, ph))
    L = XS - (X0 + LK[i] + LD)
    A(SP[i], scale=[[0, [1, 1, 1]]] + [[u(t), [1, 1, round((L - l) / L, 4)]] for t, l in ph[1:]] + [[1, [1, 1, round((L - RIGHT[i]) / L, 4)]]], ease="sine")
# highlights: key pins, drivers, springs named; drivers block; wrong pin 2 glows red
A(KP, emit=K.akeys((PI + 1.4, 0), (PI + 1.8, 0.7), (PI + 2.6, 0.7), (PI + 3.0, 0)))
A(DP, emit=K.akeys((PI + 2.4, 0), (PI + 2.8, 0.9), (PI + 3.6, 0.9), (PI + 4.4, 0.0), (PI + 4.9, 1.1), (PI + 6.9, 1.1), (PI + 7.2, 0)))
A(SP, emit=K.akeys((PI + 3.2, 0), (PI + 3.6, 1.0), (PI + 4.4, 1.0), (PI + 4.8, 0)))
AK("jam", (0, 0), (WR + 2.0, 0), (WR + 2.3, 1), (TU + 0.0, 1), (TU + 0.3, 0))
# plug: jiggle (blocked) in the pin and wrong beats, real turn with the cam, back while hidden
J = lambda a: ([0, 0, 0], [0, 0, a])
A("plug", move=mk((0, J(0)), (PI + 5.6, J(0)), (PI + 5.9, J(5)), (PI + 6.2, J(-3)), (PI + 6.5, J(0)), (WR + 2.4, J(0)), (WR + 2.65, J(5)), (WR + 2.9, J(0)),
                  (TU + 2.4, J(0)), (TU + 3.2, J(90)), (HI + 1.6, J(90)), (HI + 2.4, J(0))))
# balls slip in, shackle pops; back beat: shackle snaps down, balls out
A("ball_l", move=K.mkeys((TU + 2.6, [0, 0, 0]), (TU + 3.2, [0.6, 0, 0]), (BK + 0.5, [0.6, 0, 0]), (BK + 1.0, [0, 0, 0])))
A("ball_r", move=K.mkeys((TU + 2.6, [0, 0, 0]), (TU + 3.2, [-0.6, 0, 0]), (BK + 0.5, [0.6 * 0 - 0.6, 0, 0]), (BK + 1.0, [0, 0, 0])))
A(["ball_l", "ball_r"], emit=K.akeys((TU + 2.4, 0), (TU + 2.8, 1.2), (TU + 3.6, 1.2), (TU + 4.0, 0)))
A("shackle", move=K.mkeys((TU + 3.3, [0, 0, 0]), (TU + 3.75, [0, 0, 1.25]), (BK + 0.5, [0, 0, 1.25]), (BK + 1.1, [0, 0, 0])), ease="sine")
A("shackle", emit=K.akeys((TU + 3.4, 0), (TU + 3.8, 0.2), (TU + 4.6, 0.2), (TU + 5.0, 0)))
for n, ks in AL.items():
    ks = sorted(ks, key=lambda q: q[0]); A(n, alpha=K.akeys(*ks))
parts, actions = K.finish()
# root: hero tilt -> upright -> rotate -90 about y for the pin cutaway -> back upright for the turn -> hero tilt
ROOTROT = [[0, [0, 0, -20]], [u(PL), [0, 0, -8]], [u(CY + 0.8), [0, 0, 0]], [u(CY + 2.6), [0, -90, 0]], [u(TU + 1.0), [0, -90, 0]], [u(TU + 2.2), [0, 0, 0]],
           [u(HI + 0.2), [0, 0, 0]], [u(HI + 2.4), [0, 0, -16]], [u(T), [0, 0, -16]], [1, [0, 0, -16]]]
# ---------------------------------------------------------------- camera (camera side -y)
HERO = [[-7.0, -36.0, 7.5], [0.6, 0, 1.0]]
PEEL = [[-6.0, -30.0, 5.5], [0, 0, 0.6]]
CYLV = [[-2.0, -20.0, 3.5], [0.6, 0, 0.8]]
PINV = [[0.2, -15.0, 2.4], [0.2, 0, 1.2]]
KEYV = [[2.5, -20.5, 2.4], [2.5, 0, 1.1]]
TURNV = [[-3.0, -23.0, 7.5], [0, 0, 3.7]]
HIST = [[-6.0, -36.0, 7.0], [1.6, 0, 1.0]]
BACK = [[-7.0, -36.0, 7.5], [0.6, 0, 1.0]]
cam = [[0, *HERO], [u(PL - 0.2), *HERO], [u(PL + 1.2), *PEEL], [u(CY + 0.4), *PEEL], [u(CY + 2.2), *CYLV], [u(PI - 0.2), *CYLV], [u(PI + 1.0), *PINV],
       [u(KY - 0.2), *PINV], [u(KY + 1.0), *KEYV], [u(TU + 0.8), *KEYV], [u(TU + 2.2), *TURNV], [u(HI + 0.3), *TURNV], [u(HI + 1.8), *HIST], [u(BK + 0.2), *HIST],
       [u(BK + 1.4), *BACK], [1, *BACK]]
obj = dict(_doc="pin-tumbler laminated padlock (own geometry, NO logo/text); tools/obj_padlock.py; 1 unit = 5 mm; master T = hs_014 episode seconds",
           master_seconds=T, scene_t=B, bg=CREAM, env=0.9, lens=40, near=0.2, view_offset=0.1, hemi=0.6, shadow_extent=30,
           lights=LIGHTS, contact_shadow=dict(pos=[0, 0, -7.2], size=[14, 14], opacity=0.14),
           timeline=dict(overshoot=1.2, float=0.0, float_cycles=1, pulse=0.0, shake=0.0),
           root=dict(rot=ROOTROT), parts=parts, actions=actions,
           camera=dict(keys=cam, ease="sine", lens=[[0, 40], [1, 40]]), stage=dict(bloom=False, logdepth=True),
           parts_index=dict(plate0="laminated body plates (plate0-8)", rivet0="rivets (rivet0-3)", shackle="U-shackle (toe left, heel right)", ball_l="locking ball left",
                            ball_r="locking ball right", plug="plug + cam bar", chamber="pin chamber (ghost)", shear="shear line", kpin0="key pins (kpin0-3)",
                            dpin0="driver pins (dpin0-3)", spring0="springs (spring0-3)", key="right key (brass)", wkey="wrong key (steel)"))
p = ROOT / "shotlib/objects/padlock.json"; p.write_text(json.dumps(obj, separators=(",", ":"))); print(p, "T", T, "parts", len(parts), "size", p.stat().st_size)
