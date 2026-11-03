"""Writes shotlib/objects/ballpoint_pen.json: a generic retractable click pen (no brand, no logo), 8 visible parts
(ball+tip grouped), units = cm, axis +Z, tip at z=0. Times are authored in master-timeline seconds (T = 30 s) and stored as
u = t / T for the `assembly` template; storyboard scene windows slice the same timeline, so ONE object file drives every shot.
Mechanism follows the cam/plunger/stop design of Parker patent US2971283A (cam turns 45 deg per click event, 90 deg per
in-or-out move; one press = two clicks). Narration does not state the angle."""
import json, pathlib
T = 30.0
u = lambda t: round(t / T, 5)
TEAL, ORANGE = [0.02, 0.30, 0.33], [0.95, 0.35, 0.04]
CHROME = dict(color=[0.80, 0.82, 0.85], metal=1.0, rough=0.22)
BRASS = dict(color=[0.85, 0.55, 0.18], metal=1.0, rough=0.25)
# seat times (s): real build order, one part every ~1-2.5 s
AT = dict(tip=3.6, refill=7.9, spring=10.5, front_barrel=11.9, cam=14.0, rear_barrel=15.0, clip=15.9, button=17.0)
parts = [
 dict(name="tip", geo=dict(type="lathe", pts=[[0.035, 0], [0.07, 0.03], [0.16, 0.52], [0.16, 0.72], [0.0, 0.72]]), **BRASS, pos=[0, 0, 0.42],
      explode=[0.6, -0.6, -1.0], explode_rot=[0, 25, 0], at=u(AT["tip"]), fly=u(0.9),
      sub=[dict(geo=dict(type="sphere", r=0.095), pos=[0, 0, -0.03], color=[0.30, 0.32, 0.36], metal=1.0, rough=0.1)]),   # 1 mm ball (drawn ~2 mm so it reads on a phone)
 dict(name="refill", geo=dict(type="cyl", r=0.13, h=10.4), color=[0.10, 0.22, 0.75], rough=0.3, pos=[0, 0, 1.12], explode=[-2.6, 1.5, 2.0], explode_rot=[0, 8, 0], at=u(AT["refill"]), fly=u(1.0),
      sub=[dict(geo=dict(type="cyl", r=0.135, h=0.3), pos=[0, 0, 10.4], color=[0.92, 0.92, 0.9]),          # end plug
           dict(geo=dict(type="torus", r=0.17, tube=0.045), pos=[0, 0, 1.78], color=[0.92, 0.92, 0.9])]),  # spring collar
 dict(name="spring", geo=dict(type="helix", r=0.21, wire=0.03, h=1.6, turns=9), **CHROME, pos=[0, 0, 1.3], explode=[0, 0, 2.7], at=u(AT["spring"]), fly=u(0.8)),
 dict(name="front_barrel", geo=dict(type="lathe", pts=[[0.10, 0], [0.33, 0.6], [0.45, 2.0], [0.47, 6.2], [0.43, 6.2], [0.41, 2.0], [0.29, 0.62], [0.075, 0.03]], seg=56),
      color=[0.62, 0.86, 0.93], alpha=0.7, rough=0.15, side="double", pos=[0, 0, 0], explode=[2.5, 2.0, 1.2], explode_rot=[0, -8, 0], at=u(AT["front_barrel"]), fly=u(0.9)),
 dict(name="cam", geo=dict(type="cyl", r=0.27, h=0.7), color=ORANGE, rough=0.4, pos=[0, 0, 11.5], explode=[-1.0, -0.6, 1.6], explode_rot=[25, 0, 0], at=u(AT["cam"]), fly=u(0.8),
      sub=[dict(geo=dict(type="array", count=8, radius=0.27, z=0.55, geo=dict(type="box", size=[0.16, 0.12, 0.3], bevel=0.02)), color=[1.0, 0.75, 0.2])]),
 dict(name="rear_barrel", geo=dict(type="lathe", pts=[[0.47, 0], [0.47, 5.9], [0.43, 6.2], [0.32, 6.2], [0.32, 6.0], [0.43, 5.9], [0.43, 0]], seg=56), color=TEAL, rough=0.35, side="double",
      pos=[0, 0, 6.2], explode=[2.5, 2.0, 2.4], explode_rot=[0, 8, 0], at=u(AT["rear_barrel"]), fly=u(0.9)),
 dict(name="clip", geo=dict(type="box", size=[0.1, 0.34, 3.6], bevel=0.04), **CHROME, pos=[0.6, 0, 10.4], explode=[1.6, 0.5, 0.8], explode_rot=[0, 0, 35], at=u(AT["clip"]), fly=u(0.7),
      sub=[dict(geo=dict(type="box", size=[0.25, 0.34, 0.3], bevel=0.04), pos=[-0.12, 0, 1.7]), dict(geo=dict(type="sphere", r=0.09), pos=[-0.06, 0, -1.75])]),
 dict(name="button", geo=dict(type="lathe", pts=[[0.0, 0], [0.3, 0], [0.3, 1.45], [0.25, 1.62], [0.0, 1.68]]), **CHROME, pos=[0, 0, 12.1], explode=[0.8, 0, 2.2], at=u(AT["button"]), fly=u(0.8),
      sub=[dict(geo=dict(type="array", count=2, radius=0.16, z=-0.3, geo=dict(type="box", size=[0.08, 0.1, 0.4])), color=[0.9, 0.9, 0.9])]),   # plunger fingers
]
# ---- click cycle: press (click 1) -> release, tip locks out (click 2) ... press (click 3) -> release, tip retracts (click 4)
PRESS, LOCK = -0.62, -0.5
p1, r1, p2, r2 = 18.3, 20.6, 24.0, 25.3
D_ = 0.3   # s per stroke
refill_move = [[0, [0, 0, 0]], [u(p1), [0, 0, 0]], [u(p1 + D_), [0, 0, PRESS]], [u(r1), [0, 0, PRESS]], [u(r1 + D_), [0, 0, LOCK]],
               [u(p2), [0, 0, LOCK]], [u(p2 + D_), [0, 0, PRESS]], [u(r2), [0, 0, PRESS]], [u(r2 + D_), [0, 0, 0]], [1, [0, 0, 0]]]
button_move = [[0, [0, 0, 0]], [u(0.05), [0, 0, 0]], [u(0.18), [0, 0, -0.35]], [u(0.32), [0, 0, 0]],        # hook: the click at second 0
               [u(p1), [0, 0, 0]], [u(p1 + D_), [0, 0, PRESS]], [u(r1), [0, 0, PRESS]], [u(r1 + D_), [0, 0, 0]],
               [u(p2), [0, 0, 0]], [u(p2 + D_), [0, 0, PRESS]], [u(r2), [0, 0, PRESS]], [u(r2 + D_), [0, 0, 0]], [1, [0, 0, 0]]]
cam_move = [[k[0], k[1], [0, 0, a]] for k, a in zip(refill_move, [0, 0, 45, 45, 90, 90, 135, 135, 180, 180])]   # 8-tooth cam: 180 deg == start pose
L = 1.6
spring_scale = [[k[0], [1, 1, (L + k[1][2]) / L]] for k in refill_move]
X0, X1, X2, X3 = 16.5, 17.2, 26.0, 26.8      # barrels fade to x-ray for the mechanism, back to solid before the loop point
actions = [
 dict(parts=["refill", "tip"], move=refill_move, ease="sine"),
 dict(parts=["cam"], move=cam_move, ease="sine"),
 dict(parts=["button"], move=button_move, ease="sine"),
 dict(parts=["spring"], scale=spring_scale, ease="sine"),
 dict(parts=["rear_barrel"], alpha=[[0, 1], [u(X0), 1], [u(X1), 0.22], [u(X2), 0.22], [u(X3), 1], [1, 1]]),
 dict(parts=["front_barrel"], alpha=[[0, 1], [u(X0), 1], [u(X1), 0.3], [u(X2), 0.3], [u(X3), 1], [1, 1]]),
 dict(parts=["tip"], emit=[[0, 0], [u(3.9), 0], [u(4.4), 0.8], [u(6.0), 0.8], [u(6.5), 0], [1, 0]]),          # ball/tip glints while narrated
 dict(parts=["cam"], emit=[[0, 0], [u(14.0), 0], [u(14.3), 0.5], [u(15.6), 0.5], [u(16.0), 0], [u(18.0), 0], [u(18.4), 0.6], [u(21.2), 0.6], [u(21.7), 0], [1, 0]]),
]
W0 = [[1.0, -18, 7.8], [0, 0, 7.6]]          # wide pose: first frame == last frame (assembled pen)
cam = [[0, *W0], [u(2.4), [0.8, -16.5, 7.2], [0, 0, 7.0]],
       [u(3.4), [1.8, -6.5, 1.2], [0, 0, 0.5]], [u(6.0), [1.0, -3.4, 0.7], [0, 0, 0.45]],        # tip + ball close-up
       [u(9.4), [3.0, -15, 5.0], [0, 0, 4.2]],                                                    # pull back along the refill
       [u(12.8), [-2.6, -10.5, 3.2], [0, 0, 2.6]],                                                # spring + front barrel
       [u(16.2), [2.8, -9.0, 11.2], [0, 0, 10.8]],                                                # cam + rear barrel + clip
       [u(17.6), [2.6, -7.5, 11.4], [0, 0, 11.3]], [u(20.4), [1.6, -4.6, 11.6], [0, 0, 11.6]],    # mechanism hold + push-in (the aha)
       [u(22.2), [1.6, -5.6, 0.8], [0, 0, 0.3]], [u(23.6), [1.4, -5.0, 0.6], [0, 0, 0.2]],        # tip locked out
       [u(24.6), [1.8, -8.0, 9.5], [0, 0, 9.5]],                                                  # second press (retract)
       [u(28.4), *W0], [1, *W0]]
obj = dict(_doc="generic retractable ballpoint (click) pen, no brand/logo; built by tools/obj_ballpoint_pen.py; master timeline T=30 s",
           master_seconds=T, seats=AT, clicks=[0.05, p1, r1, p2, r2], bg=[0.78, 0.86, 0.88], env=0.7, lens=40,
           root=dict(rot_deg=[0, 0, 0], spin_deg=[0, 0]),
           timeline=dict(overshoot=1.7, float=0.18, float_cycles=3, pulse=0.05, shake=0.03),
           intro=dict(start=u(0.35), end=u(1.0), stagger=0.3),
           parts=parts, actions=actions, camera=dict(keys=cam, ease="sine"), stage=dict(bloom=False))
out = pathlib.Path(__file__).resolve().parents[1] / "shotlib/objects/ballpoint_pen.json"
out.write_text(json.dumps(obj, indent=1)); print(out)
