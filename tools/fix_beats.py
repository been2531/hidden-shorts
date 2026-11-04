"""Repair qa 'beats_1.5-4.0s' failures in an assembly storyboard without rendering: python3 tools/fix_beats.py storyboards/<id>.json [...]
For every scene whose visual beats (as amp.visuals.Renderer.shot_spans would cut them, via tools/beat_check.measure) fall outside
qa_shorts.beat_range, re-plans the cut points on narration word starts so every beat is inside the range, staying as close as possible
to the original cuts (and shot count). Each new beat is a slice of the same continuous object timeline: window = [t0/T, t1/T] in episode
time (assembly objects use master_seconds = episode seconds), fit=True, so the animation plays in real time and a split long shot is
two seamless holds ('<label>_hold'). Cue = the exact word at the cut, chosen so the renderer's prefix search cannot hit an earlier word.
Narration, sfx, keys and status are untouched. Scenes that already pass are untouched. Writes the storyboard in place, then re-checks."""
import itertools, json, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from beat_check import measure, beat_range, ok, report
norm = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())

def plan(dur, cands, orig_cuts, lo, hi, kmax=3):
    lo_, hi_ = lo + 0.05, hi - 0.05                     # aim inside the tolerance band
    best = None
    for k in range(0, kmax + 1):
        for cs in itertools.combinations(cands, k):
            ts = [0.0] + [c for c, _ in cs] + [dur]
            if not all(lo_ <= ts[j + 1] - ts[j] <= hi_ for j in range(len(ts) - 1)): continue
            mid = [c for c, _ in cs]
            cost = (sum(min((abs(o - c) for c in mid), default=dur) for o in orig_cuts) + sum(min((abs(o - c) for o in orig_cuts), default=0.0) for c in mid)
                    + 0.8 * abs(k - len(orig_cuts)) + 0.05 * sum(abs(ts[j + 1] - ts[j] - 2.8) for j in range(len(ts) - 1)))
            if best is None or cost < best[0]: best = (cost, cs)
    return best

def fix(path):
    path = pathlib.Path(path); sb = json.loads(path.read_text())
    win, total, words, src, spans = measure(sb); lo, hi = beat_range(sb); T = None; changed = []
    k = 0
    for i, sc in enumerate(sb["scenes"]):
        v = sc["visual"]; shots = v["shots"] if v["type"] == "sequence" else [v]
        mine = spans[k:k + len(shots)]; k += len(shots)
        if all(ok(b - a, lo, hi) for a, b, _ in mine): continue
        a, b = win[i]; dur = b - a
        ws = [w for w in words if a <= w["s"] < b]
        cands, seen = [], []
        for j, w in enumerate(ws):
            n6 = norm(w["w"])[:6]
            if j and n6 and not any(norm(x).startswith(n6) for x in seen):
                c = round(w["s"] - a - 0.05, 3)
                if c > 0: cands.append((c, w["w"]))
            seen.append(w["w"])
        orig = [s0 - a for s0, _, _ in mine[1:]]
        best = plan(dur, cands, orig, lo, hi)
        if best is None: print(f"  scene {i}: {dur:.2f}s cannot be cut into {lo}-{hi}s beats on word starts - needs narration/scene change"); continue
        cs = best[1]; ts = [0.0] + [c for c, _ in cs] + [dur]
        oint = [(s0 - a, e0 - a) for s0, e0, _ in mine]
        T = T or json.loads((pathlib.Path(__file__).resolve().parents[1] / f"shotlib/objects/{shots[0]['object']}.json").read_text())["master_seconds"]
        new, prev = [], None
        for j in range(len(ts) - 1):
            s0, e0 = ts[j], ts[j + 1]
            src_i = max(range(len(shots)), key=lambda q: max(0.0, min(e0, oint[q][1]) - max(s0, oint[q][0])))
            sh = json.loads(json.dumps(shots[src_i])); sh.pop("cue", None)
            if src_i == prev: sh["label"] = sh.get("label", f"s{i}") + "_hold"
            prev = src_i
            sh["seconds"] = round(e0 - s0, 2); sh["params"] = dict(sh.get("params", {}), window=[round((a + s0) / T, 5), round(min(a + e0, T) / T, 5)])
            if j: sh["cue"] = re.sub(r"[^\w'-]", "", cs[j - 1][1])
            new.append(sh)
        before = [round(e - s, 2) for s, e, _ in mine]
        if len(new) == 1:
            keep = {kk: vv for kk, vv in v.items() if kk not in ("type", "shots")} if v["type"] == "sequence" else {}
            sc["visual"] = {**new[0], **keep}
        else:
            keep = {kk: vv for kk, vv in v.items() if kk not in ("type", "shots", "label", "template", "object", "seconds", "params", "fit", "cue")}
            for sh in new:                                  # overlays (keys) live on the sequence, not on nested shots
                kk = sh.pop("key", None)
                if kk and "key" not in keep: keep["key"] = kk
            sc["visual"] = dict(type="sequence", shots=new, **keep)
        changed.append(f"scene {i}: {before} -> {[round(ts[j + 1] - ts[j], 2) for j in range(len(ts) - 1)]} ({' | '.join(s.get('label', '?') + ('@' + s['cue'] if s.get('cue') else '') for s in new)})")
    path.write_text(json.dumps(sb, indent=1, ensure_ascii=False))
    print(sb["id"], "changed:" if changed else "no change"); [print("  " + c) for c in changed]
    return report(sb, verbose=False)

if __name__ == "__main__":
    res = [fix(a) for a in sys.argv[1:]]
    sys.exit(0 if all(res) else 1)
