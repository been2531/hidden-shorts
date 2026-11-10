"""Shared helpers for assembly-object builders (hs_010+): part/action collectors, keyed alpha/move helpers on master seconds,
tube/sweep meshes as 'poly' (pipes, channels, wires), the template quirk fix (parts that fade in keep material alpha 1, fades via
alpha actions only; zero-alpha segments are shrunk so hidden parts cast no shadow), and narration/window plumbing.
Usage: K = Kit(T); K.P(...); K.A(...); K.finish() -> (parts, actions)."""
import json, math, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
CREAM = [0.957, 0.937, 0.894]  # #F4EFE4
TEAL = [0.0, 0.62, 0.68]
ORANGE = [1.0, 0.45, 0.08]
LIGHTS = [[[6, -9, 12], 2.5, [1, 0.97, 0.92]], [[-8, -3, 5], 1.1, [0.75, 0.85, 1.0]], [[3, 8, 6], 1.3, [1.0, 0.9, 0.8]]]

def windows_for(sid):
    d = json.loads((ROOT / "cache" / f"tts_measure_{sid}" / "windows.json").read_text())
    return [w[0] for w in d["windows"]] + [d["total"]]

def nar_storyboard(sid, nar, voice="M1", lang="en", speed=1.15, pads=None):
    sc = []
    for n, src, beat, pause in nar:
        s = dict(narration=n, source=src)
        if beat: s["beat"] = beat
        if pause is not None: s["pause_after"] = pause
        sc.append(s)
    return dict(id=sid, voice=voice, lang=lang, speed=speed, pads=pads or dict(lead=0.1, gap=0.08, tail=0.12), scenes=sc)

class Kit:
    def __init__(self, T):
        self.T = T; self.parts = []; self.actions = []
    def u(self, t): return round(max(0.0, min(self.T, t)) / self.T, 5)
    def P(self, name, geo, mat, pos=(0, 0, 0), rot=None, sub=None, **kw):
        d = dict(name=name, geo=geo, **mat, pos=[round(v, 4) for v in pos], at=0.0, fly=0.0001, **kw)
        if rot: d["rot"] = list(rot)
        if sub: d["sub"] = sub
        self.parts.append(d); return d
    def A(self, names, **kw): self.actions.append(dict(parts=names if isinstance(names, list) else [names], **kw))
    def akeys(self, *pairs):   # (seconds, alpha)
        return [[0, pairs[0][1]]] + [[self.u(t), a] for t, a in pairs] + [[1, pairs[-1][1]]]
    def mkeys(self, *pairs):   # (seconds, [dx,dy,dz], [rx,ry,rz]?)
        k = lambda t, x: [t, *x[1:]]
        return [k(0, pairs[0])] + [k(self.u(x[0]), x) for x in pairs] + [k(1, pairs[-1])]
    def finish(self):
        for act in [x for x in self.actions if "alpha" in x]:
            ak, sk = act["alpha"], []
            for i in range(len(ak) - 1):
                (u0, a0), (u1, a1) = ak[i], ak[i + 1]
                v = [1e-4] * 3 if (a0 == 0 and a1 == 0) else [1, 1, 1]
                sk += [[u0 + (1e-5 if i else 0), v], [max(u0, u1 - 1e-5), v]]
            sk.append([1, sk[-1][1]])
            self.actions.append(dict(parts=act["parts"], scale=sk, ease="linear"))
        return self.parts, self.actions

def _frame(t):
    t = [c / (math.sqrt(sum(x * x for x in t)) or 1) for c in t]
    a = [0, 0, 1] if abs(t[2]) < 0.9 else [1, 0, 0]
    n = [t[1] * a[2] - t[2] * a[1], t[2] * a[0] - t[0] * a[2], t[0] * a[1] - t[1] * a[0]]
    l = math.sqrt(sum(x * x for x in n)); n = [x / l for x in n]
    b = [t[1] * n[2] - t[2] * n[1], t[2] * n[0] - t[0] * n[2], t[0] * n[1] - t[1] * n[0]]
    return n, b

def tube(pts, r, seg=12, caps=True):
    """poly tube along a polyline (parallel-transport-ish frames; fine for smooth pipes). r may be a list per point."""
    V, F = [], []
    rs = r if isinstance(r, list) else [r] * len(pts)
    prev_n = None
    for i, p in enumerate(pts):
        a, b = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
        t = [b[k] - a[k] for k in range(3)]
        n, bb = _frame(t)
        if prev_n is not None:   # keep frames from flipping: project previous normal
            tl = math.sqrt(sum(x * x for x in t)) or 1; tt = [x / tl for x in t]
            d = sum(prev_n[k] * tt[k] for k in range(3)); n = [prev_n[k] - d * tt[k] for k in range(3)]
            l = math.sqrt(sum(x * x for x in n)) or 1; n = [x / l for x in n]
            bb = [tt[1] * n[2] - tt[2] * n[1], tt[2] * n[0] - tt[0] * n[2], tt[0] * n[1] - tt[1] * n[0]]
        prev_n = n
        for k in range(seg):
            q = 2 * math.pi * k / seg; c, s = math.cos(q), math.sin(q)
            V.append([round(p[j] + rs[i] * (c * n[j] + s * bb[j]), 4) for j in range(3)])
    m = len(pts)
    for i in range(m - 1):
        for k in range(seg):
            a, b, c, d = i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + k, (i + 1) * seg + (k + 1) % seg
            F += [[a, b, c], [b, d, c]]
    if caps:
        for i, flip in ((0, True), (m - 1, False)):
            ci = len(V); V.append([round(x, 4) for x in pts[i]])
            for k in range(seg):
                a, b = i * seg + k, i * seg + (k + 1) % seg
                F.append([ci, b, a] if flip else [ci, a, b])
    return dict(type="poly", verts=V, faces=F)

def merge(*polys):
    V, F = [], []
    for p in polys:
        o = len(V); V += p["verts"]; F += [[a + o, b + o, c + o] for a, b, c in p["faces"]]
    return dict(type="poly", verts=V, faces=F)

def bezier(p0, p1, p2, p3=None, n=24):
    out = []
    for i in range(n + 1):
        t = i / n
        if p3 is None: out.append([(1 - t) ** 2 * p0[k] + 2 * (1 - t) * t * p1[k] + t * t * p2[k] for k in range(3)])
        else: out.append([(1 - t) ** 3 * p0[k] + 3 * (1 - t) ** 2 * t * p1[k] + 3 * (1 - t) * t * t * p2[k] + t ** 3 * p3[k] for k in range(3)])
    return out
