"""Writes shotlib/objects/ballpoint_pen.json: a generic retractable click pen (no brand, no logo), 8 visible parts
(ball+tip grouped), units = cm, axis +Z, tip at z=0. Times are authored in master-timeline seconds (T = 30 s) and stored as
u = t / T for the `assembly` template; storyboard scene windows slice the same timeline, so ONE object file drives every shot.
Mechanism follows the cam/plunger/stop design of Parker patent US2971283A (cam turns 45 deg per click event, 90 deg per
in-or-out move; one press = two clicks). Narration does not state the angle."""
import json, pathlib
T = 33.4
u = lambda t: round(t / T, 5)
TEAL, AMBER, INKBLUE = [0.015, 0.28, 0.30], [0.90, 0.52, 0.10], [0.035, 0.07, 0.30]   # restrained palette: ink + teal + warm brass/amber
CHROME = dict(color=[0.80, 0.82, 0.85], metal=1.0, rough=0.22)
BRASS = dict(color=[0.66, 0.38, 0.055], metal=1.0, rough=0.33)   # deeper, more saturated brass (v2 read pale under ACES)
# seat times (s): real build order, one part every ~1-2.5 s
AT = dict(tip=3.6, refill=7.9, spring=10.5, front_barrel=11.9, cam=14.0, rear_barrel=15.0, clip=15.9, button=17.0)
parts = [
 dict(name="tip", geo=dict(type="lathe", pts=[[0.035, 0], [0.07, 0.03], [0.16, 0.52], [0.16, 0.72], [0.0, 0.72]]), **BRASS, pos=[0, 0, 0.42],
      explode=[-1.3, -0.4, -0.2], explode_rot=[0, 25, 0], at=u(AT["tip"]), fly=u(0.9),
      sub=[dict(geo=dict(type="sphere", r=0.095), pos=[0, 0, -0.03], color=[0.30, 0.32, 0.36], metal=1.0, rough=0.1)]),   # 1 mm ball (drawn ~2 mm so it reads on a phone)
 dict(name="refill", geo=dict(type="cyl", r=0.13, h=10.4), color=INKBLUE, rough=0.3, pos=[0, 0, 1.12], explode=[-2.3, 1.6, 0.5], explode_rot=[0, 8, 0], at=u(AT["refill"]), fly=u(1.0),
      sub=[dict(geo=dict(type="cyl", r=0.135, h=0.3), pos=[0, 0, 10.4], color=[0.92, 0.92, 0.9]),          # end plug
           dict(geo=dict(type="torus", r=0.17, tube=0.045), pos=[0, 0, 1.78], color=[0.92, 0.92, 0.9])]),  # spring collar
 dict(name="spring", geo=dict(type="helix", r=0.21, wire=0.03, h=1.6, turns=9), **CHROME, pos=[0, 0, 1.3], explode=[1.4, -0.2, 0.6], at=u(AT["spring"]), fly=u(0.8)),
 dict(name="front_barrel", geo=dict(type="lathe", pts=[[0.10, 0], [0.33, 0.6], [0.45, 2.0], [0.47, 6.2], [0.43, 6.2], [0.41, 2.0], [0.29, 0.62], [0.075, 0.03]], seg=56),
      color=[0.62, 0.86, 0.93], alpha=0.7, rough=0.15, side="double", pos=[0, 0, 0], explode=[2.0, 4.6, -0.8], explode_rot=[0, -8, 0], at=u(AT["front_barrel"]), fly=u(0.9)),
 dict(name="cam", geo=dict(type="cyl", r=0.27, h=0.7), color=AMBER, rough=0.35, metal=0.3, pos=[0, 0, 11.5], explode=[-1.5, -0.3, 0.6], explode_rot=[25, 0, 0], at=u(AT["cam"]), fly=u(0.8),
      sub=[dict(geo=dict(type="array", count=8, radius=0.27, z=0.55, geo=dict(type="box", size=[0.16, 0.12, 0.3], bevel=0.02)), color=[0.98, 0.78, 0.35])]),
 dict(name="rear_barrel", geo=dict(type="lathe", pts=[[0.47, 0], [0.47, 5.9], [0.43, 6.2], [0.32, 6.2], [0.32, 6.0], [0.43, 5.9], [0.43, 0]], seg=56), color=TEAL, rough=0.35, side="double",
      pos=[0, 0, 6.2], explode=[1.7, 5.2, -1.6], explode_rot=[0, 5, 0], at=u(AT["rear_barrel"]), fly=u(0.9)),
 dict(name="clip", geo=dict(type="box", size=[0.1, 0.34, 3.6], bevel=0.04), **CHROME, pos=[0.6, 0, 10.4], explode=[1.3, 0.4, 0.4], explode_rot=[0, 0, 35], at=u(AT["clip"]), fly=u(0.7),
      sub=[dict(geo=dict(type="box", size=[0.25, 0.34, 0.3], bevel=0.04), pos=[-0.12, 0, 1.7]), dict(geo=dict(type="sphere", r=0.09), pos=[-0.06, 0, -1.75])]),
 dict(name="button", geo=dict(type="lathe", pts=[[0.0, 0], [0.3, 0], [0.3, 1.45], [0.25, 1.62], [0.0, 1.68]]), **CHROME, pos=[0, 0, 12.1], explode=[-0.7, -0.1, 0.9], at=u(AT["button"]), fly=u(0.8),
      sub=[dict(geo=dict(type="array", count=2, radius=0.16, z=-0.3, geo=dict(type="box", size=[0.08, 0.1, 0.4])), color=[0.9, 0.9, 0.9])]),   # plunger fingers
]
# ---- click cycle (Parker US2971283A): press (click 1) -> release, tip locks out (click 2) ... press (click 3) -> release, retract (click 4)
# MECHANISM PACING (template default for assembly objects): the first cycle is authored in slow motion with a hold on every
# state (MECH_STROKE per move, MECH_HOLD on each state, cam turns as its own slow move after the stroke); the second cycle
# then runs at real speed (REAL_STROKE). Assembly beats seat one part every ~1-2.5 s; mechanism beats get 2-3x that.
MECH_STROKE, MECH_TURN, MECH_HOLD, REAL_STROKE = 0.8, 0.9, 0.5, 0.3
PRESS, LOCK = -0.62, -0.5
p1 = 18.7                       # slow press: button + cam travel down (18.7-19.5)
t1 = 19.7                       # cam turns one tooth (19.7-20.6) -> click 1, hold
r1 = 21.1                       # slow release: rises onto the ledge (21.1-21.9)
t2 = 22.0                       # cam turns again as it drops into the stop (22.0-22.9) -> click 2, hold to 23.4
p2, r2 = 27.3, 28.4             # real speed: press (click 3), release -> tip retracts (click 4)
refill_move = [[0, [0, 0, 0]], [u(p1), [0, 0, 0]], [u(p1 + MECH_STROKE), [0, 0, PRESS]], [u(r1), [0, 0, PRESS]], [u(r1 + MECH_STROKE), [0, 0, LOCK + 0.05]],
               [u(t2 + MECH_TURN * 0.6), [0, 0, LOCK + 0.05]], [u(t2 + MECH_TURN), [0, 0, LOCK]],                    # drops onto the ledge at the end of the turn
               [u(p2), [0, 0, LOCK]], [u(p2 + REAL_STROKE), [0, 0, PRESS]], [u(r2), [0, 0, PRESS]], [u(r2 + REAL_STROKE), [0, 0, 0]], [1, [0, 0, 0]]]
button_move = [[0, [0, 0, 0]], [u(0.05), [0, 0, 0]], [u(0.18), [0, 0, -0.35]], [u(0.32), [0, 0, 0]],        # hook: the click at second 0
               [u(p1), [0, 0, 0]], [u(p1 + MECH_STROKE), [0, 0, PRESS]], [u(r1), [0, 0, PRESS]], [u(r1 + MECH_STROKE), [0, 0, 0]],
               [u(p2), [0, 0, 0]], [u(p2 + REAL_STROKE), [0, 0, PRESS]], [u(r2), [0, 0, PRESS]], [u(r2 + REAL_STROKE), [0, 0, 0]], [1, [0, 0, 0]]]
cam_z = {k[0]: k[1][2] for k in refill_move}
def zat(t):   # refill z at master time t (linear between keys; good enough for cam keys that sit between strokes)
    ks = sorted(cam_z.items()); x = u(t)
    for (a, za), (b, zb) in zip(ks, ks[1:]):
        if a <= x <= b: return za + (zb - za) * ((x - a) / (b - a) if b > a else 0)
    return 0.0
cam_keys = [(0, 0), (p1, 0), (t1, 0), (t1 + MECH_TURN, 45), (t2, 45), (t2 + MECH_TURN, 90), (p2, 90), (p2 + REAL_STROKE, 135), (r2, 135), (r2 + REAL_STROKE, 180)]
cam_move = sorted({u(t): [u(t), [0, 0, round(zat(t), 4)], [0, 0, a]] for t, a in cam_keys}.values()) + [[1, [0, 0, 0], [0, 0, 180]]]   # 8-tooth cam: 180 deg == start pose
L = 1.6
spring_scale = [[k[0], [1, 1, (L + k[1][2]) / L]] for k in refill_move]
CLICKS = [0.05, t1 + MECH_TURN, t2 + MECH_TURN, p2 + REAL_STROKE, r2 + REAL_STROKE]
X0, X1, X2, X3 = 16.5, 17.2, 30.0, 30.8      # barrels fade to x-ray for the mechanism, back to solid before the loop point
actions = [
 dict(parts=["refill", "tip"], move=refill_move, ease="sine"),
 dict(parts=["cam"], move=cam_move, ease="sine"),
 dict(parts=["button"], move=button_move, ease="sine"),
 dict(parts=["spring"], scale=spring_scale, ease="sine"),
 dict(parts=["rear_barrel"], alpha=[[0, 1], [u(X0), 1], [u(X1), 0.22], [u(X2), 0.22], [u(X3), 1], [1, 1]]),
 dict(parts=["front_barrel"], alpha=[[0, 1], [u(X0), 1], [u(X1), 0.3], [u(X2), 0.3], [u(X3), 1], [1, 1]]),
 dict(parts=["tip"], emit=[[0, 0], [u(3.9), 0], [u(4.4), 0.8], [u(6.0), 0.8], [u(6.5), 0], [1, 0]]),          # ball/tip glints while narrated
 dict(parts=["cam"], emit=[[0, 0], [u(14.0), 0], [u(14.3), 0.5], [u(15.6), 0.5], [u(16.0), 0], [u(18.3), 0], [u(18.7), 0.6], [u(23.2), 0.6], [u(23.5), 0],
                          [u(26.8), 0], [u(27.1), 0.5], [u(28.9), 0.5], [u(29.3), 0], [1, 0]]),
]
# ---- "it writes": paper sheet fades in under the locked-out tip, the pen writes a short loop line, sheet fades out before retract
TIPZ = -0.205                                   # ball bottom when locked out (0.42 - 0.03 - 0.095 + LOCK)
import math
W1, W2 = 24.0, 25.9
stroke = [[1.5 * k / 40, 0.10 * math.sin(k / 40 * 5 * math.pi) - 0.05 * math.sin(k / 40 * 11 * math.pi), TIPZ + 0.02] for k in range(41)]
root_move = [[0, [0, 0, 0]], [u(W1), [0, 0, 0]]] + [[u(W1 + (W2 - W1) * k / 40), [x, y, 0]] for k, (x, y, _) in enumerate(stroke) if k % 4 == 0 and k] + \
            [[u(26.4), [0, 0, 0]], [1, [0, 0, 0]]]
extras = [dict(type="sheet", size=[5, 3.2, 0.02], pos=[0.8, 0.3, TIPZ - 0.012], color=[0.985, 0.98, 0.965], alpha=[[0, 0], [u(23.4), 0], [u(23.8), 1], [u(26.2), 1], [u(26.6), 0], [1, 0]]),
          dict(type="stroke", pts=stroke, r=0.022, color=INKBLUE, grow=[[0, 0], [u(W1), 0], [u(W2), 1], [1, 1]], alpha=[[0, 0], [u(W1), 0], [u(W1 + 0.05), 1], [u(26.2), 1], [u(26.6), 0], [1, 0]])]
H0 = [[1.6, -7.4, 14.2], [0, 0, 12.3]]         # hook: tight on the button (click), first frame == last frame
WIDE = [[1.0, -21.5, 11.5], [0, 0, 7.0]]        # elevated 3/4 wide (contact shadow visible)
MID = [[1.3, -21.0, 11.6], [0, 0, 7.7]]          # whole pen, real-speed cycle (button + tip both in frame)
TIPV = [[0.9, -4.8, 2.4], [0.7, 0, -0.1]]
cam = [[0, *H0], [u(0.4), *H0], [u(2.4), *WIDE],
       [u(3.4), [1.3, -4.4, 1.5], [0, 0, 0.55]], [u(6.0), [0.7, -2.7, 1.0], [0, 0, 0.45]],        # tip + ball close-up (gentle push-in)
       [u(9.4), [3.0, -15, 7.0], [0, 0, 4.4]],                                                    # pull back along the refill
       [u(12.8), [-2.6, -10.5, 4.6], [0, 0, 2.8]],                                                # spring + front barrel
       [u(16.2), [2.8, -9.5, 12.6], [0, 0, 10.8]],                                                # cam + rear barrel + clip
       [u(18.6), [2.6, -7.4, 12.4], [0, 0, 11.2]],                                                # x-ray settles: mechanism framing
       [u(19.6), [2.2, -6.3, 12.2], [0, 0, 11.3]], [u(21.0), [1.8, -5.2, 12.0], [0, 0, 11.3]],    # slow press -> push-in while the cam turns (hold)
       [u(22.0), [1.6, -4.9, 11.8], [0, 0, 11.4]], [u(23.4), [1.3, -4.3, 11.7], [0, 0, 11.45]],   # release -> drops onto the ledge (hold, closest)
       [u(23.402), *TIPV], [u(24.0), *TIPV], [u(26.6), [1.1, -4.2, 2.1], [0.8, 0, -0.1]],         # hard cut -> tip out + writes
       [u(26.602), *MID], [u(29.0), [1.2, -20.2, 11.3], [0, 0, 7.6]],                              # hard cut -> whole pen, real-speed cycle
       [u(31.0), *WIDE], [u(32.8), *H0], [1, *H0]]
obj = dict(_doc="generic retractable ballpoint (click) pen, no brand/logo; built by tools/obj_ballpoint_pen.py; master timeline T=33.4 s",
           master_seconds=T, seats=AT, clicks=CLICKS, mechanism=dict(stroke_s=MECH_STROKE, turn_s=MECH_TURN, hold_s=MECH_HOLD, real_stroke_s=REAL_STROKE), bg=[0.90, 0.865, 0.80], env=0.75, lens=40, view_offset=0.12,
           root=dict(rot_deg=[0, 0, 0], spin_deg=[0, 0], move=root_move),
           contact_shadow=dict(pos=[0, 0.3, -1.9], size=[2.8, 1.7], opacity=0.26,   # only in the wide shots (close-ups: it would fill the frame)
                              alpha=[[0, 0], [u(1.2), 0], [u(2.2), 1], [u(2.9), 1], [u(3.3), 0], [u(8.4), 0], [u(9.2), 1], [u(12.0), 1], [u(12.6), 0],
                                     [u(30.4), 0], [u(31.2), 1], [u(32.0), 1], [u(32.6), 0], [1, 0]]),
           extras=extras,
           timeline=dict(overshoot=1.7, float=0.14, float_cycles=3, pulse=0.05, shake=0.02),
           intro=dict(start=u(0.35), end=u(1.0), stagger=0.3),
           parts=parts, actions=actions, camera=dict(keys=cam, ease="sine"), stage=dict(bloom=False))
out = pathlib.Path(__file__).resolve().parents[1] / "shotlib/objects/ballpoint_pen.json"
out.write_text(json.dumps(obj, indent=1)); print(out)
