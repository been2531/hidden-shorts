"""HS shorts formula gates (brand/hs_formula.json), for EVERY 2D episode.

The formula is distilled from existing studies (sources cited per rule in the
json and in docs/hs_formula.md).  These gates run on the plan + label layouts
BEFORE any render (tools/story_2d.run_story_2d), so a story that breaks the
formula never costs a render.  Thresholds come from the json only - change
the formula there (with a source), never here.

Default hook pattern is "question_first": the episode opens on the RESULT
(e.g. the nozzle clicking off) with a question as hook text.

Messages follow the qc grammar "qc: <scope> <check> <metric> <op> <threshold>".
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORMULA_PATH = ROOT / "brand" / "hs_formula.json"


def load_formula(path: Path | None = None) -> dict:
    return json.loads(Path(path or FORMULA_PATH).read_text())


def gate(formula: dict, rule: str) -> dict:
    return (formula["rules"].get(rule) or {}).get("gate") or {}


def sfx_list(story) -> list:
    ev = []
    for b in story["beats"]:
        ev.extend(b.get("sfx") or [])
    return sorted(ev, key=lambda e: e["t"])


def shots_of(plan) -> list:
    """[(t0, t1, i0, i1)] - shots split at hard cuts ("cut" frames)."""
    fr = plan["frames"]
    cuts = [f["i"] for f in fr if f.get("cut")]
    edges = [0] + cuts + [len(fr)]
    fps = plan["fps"]
    return [(a / fps, b / fps, a, b) for a, b in zip(edges, edges[1:]) if b > a]


def var_onsets(plan, still_s=0.2, eps=1e-4) -> list:
    """[(t, var, real)]: a var starts changing after >= still_s at rest (the
    first motion of each var counts).  real = photo cover at that time."""
    fr, fps = plan["frames"], plan["fps"]
    need = still_s * fps
    out, rest = [], {}
    for a, c in zip(fr, fr[1:]):
        for k in c["vars"]:
            if abs(c["vars"][k] - a["vars"].get(k, 0)) > eps:
                if rest.get(k, 10 ** 9) >= need:
                    out.append((c["t"], k, c.get("real")))
                rest[k] = 0
            else:
                rest[k] = rest.get(k, 10 ** 9) + 1
    return out


def formula_gates(story: dict, scene, plan: dict, lays: list, W: int, H: int, formula: dict | None = None) -> dict:
    from .visibility import part_visibility
    F = formula or load_formula()
    why, rows = [], {}
    fr, fps = plan["frames"], plan["fps"]
    dur = float(plan["duration_s"])
    sfx = sfx_list(story)
    pings = sorted(p["t"] for p in story.get("pings") or [])
    op = story.get("opening_real") or {}
    hook = story.get("hook") or {}
    pattern = hook.get("pattern", "question_first")
    pr = story.get("principle") or {}
    chain = [(c[0], float(c[1])) for c in pr.get("chain") or []]

    # length
    g = gate(F, "length")
    if not (g["min_s"] - 1e-6 <= dur <= g["max_s"] + 1e-6):
        why.append(f"qc: episode formula length {dur:.1f} s not in [{g['min_s']:.0f}, {g['max_s']:.0f}]")

    # hook (question-first default)
    g = gate(F, "hook")
    first_sfx = sfx[0]["t"] if sfx else None
    if first_sfx is None or first_sfx > g["sfx_by_s"] + 1e-6:
        why.append(f"qc: beat 0 {story['beats'][0]['id']} formula hook first sfx "
                   f"{first_sfx if first_sfx is not None else -1:.2f} s > {g['sfx_by_s']:.2f}")
    vis_ev = []
    if op and story.get("opening_real"):
        vis_ev.append(float(op.get("t1", 1.0)))                      # the scan peel starts moving
    vis_ev += [t for t in pings if not _covered(fr, t, fps)]
    vis_ev += [f["t"] for f in fr if f.get("cut")]
    vis_ev += [t for t, _k, real in var_onsets(plan) if real is None]
    ev0 = min(vis_ev) if vis_ev else None
    rows["hook_event_s"] = ev0
    if ev0 is None or ev0 > g["event_by_s"] + 1e-6:
        why.append(f"qc: beat 0 {story['beats'][0]['id']} formula hook visible event "
                   f"{ev0 if ev0 is not None else -1:.2f} s > {g['event_by_s']:.2f}")
    ht = hook.get("t") or [99, 99]
    if not hook.get("text") or float(ht[0]) > g["text_by_s"] + 1e-6:
        why.append(f"qc: beat 0 {story['beats'][0]['id']} formula hook text at {float(ht[0]):.2f} s > {g['text_by_s']:.2f}")
    if pattern == "question_first" and hook.get("text") and not hook["text"].strip().endswith("?"):
        why.append(f"qc: beat 0 {story['beats'][0]['id']} formula hook question_first text has no '?'")
    hp = pr.get("hook_part") or (pr.get("parts") or [None])[0]
    seen = None
    if hp:
        for f in fr:
            if f["t"] > g["principle_visible_by_s"] + 1e-6:
                break
            if f.get("real") is not None or hp in (f.get("hide") or ()):
                continue
            v = part_visibility(scene, f, W, H).get(hp)
            if v and v[0] >= 0.5:
                seen = f["t"]
                break
    rows["principle_visible_s"] = seen
    if hp and seen is None:
        why.append(f"qc: beat 0 {story['beats'][0]['id']} formula hook principle {hp} not visible by "
                   f"{g['principle_visible_by_s']:.2f} s")

    # camera: shots
    g = gate(F, "camera")
    shots = shots_of(plan)
    rows["shots"] = [[round(a, 2), round(b, 2)] for a, b, _, _ in shots]
    if len(shots) > g["max_shots"]:
        why.append(f"qc: episode formula shots {len(shots)} > {g['max_shots']}")
    for si, (a, b, i0, i1) in enumerate(shots):
        f0 = fr[i0]
        tag = f"beat {f0['beat']} {f0['beat_id']}"
        if b - a < g["min_shot_s"] - 1e-6:
            why.append(f"qc: {tag} formula shot {si} length {b - a:.2f} s < {g['min_shot_s']:.2f}")
        lz = [math.log(f["pose"][2]) for f in fr[i0:i1]]
        d = [y - x for x, y in zip(lz, lz[1:])]
        if d:
            up, dn = sum(1 for x in d if x > 1e-5), sum(1 for x in d if x < -1e-5)
            if up and dn:
                why.append(f"qc: {tag} formula shot {si} zoom direction changes ({up} in / {dn} out frames) > 0")
            rate = max(abs(x) for x in d) * fps
            if rate > g["max_zoom_rate_per_s"] + 1e-6:
                why.append(f"qc: {tag} formula shot {si} zoom rate {rate:.3f}/s > {g['max_zoom_rate_per_s']:.3f}")
            ratio = math.exp(max(lz) - min(lz))
            if ratio > g["push_max_ratio"] + 1e-6:
                why.append(f"qc: {tag} formula shot {si} push ratio {ratio:.3f} > {g['push_max_ratio']:.2f}")

    # rehook
    g = gate(F, "rehook")
    evs = sorted({0.0, dur} | {e["t"] for e in sfx} | set(pings) | {f["t"] for f in fr if f.get("cut")}
                 | {float(l.get("t0", 0)) for l in lays} | {t for t, _k, _r in var_onsets(plan)}
                 | ({float(op.get("t1", 1.0)), dur - float(op.get("scan_s", 0.55))} if story.get("opening_real") else set()))
    gaps = [(b - a, a) for a, b in zip(evs, evs[1:])]
    gmax = max(gaps) if gaps else (dur, 0.0)
    rows["rehook_max_gap_s"] = round(gmax[0], 3)
    if gmax[0] > g["max_gap_s"] + 1e-6:
        why.append(f"qc: episode formula rehook gap {gmax[0]:.2f} s at {gmax[1]:.2f} > {g['max_gap_s']:.2f}")

    # payoff / chain
    g = gate(F, "payoff")
    if chain:
        ts = [t for _, t in chain]
        for (pa, ta), (pb, tb) in zip(chain, chain[1:]):
            if tb - ta < g["min_link_gap_s"] - 1e-6:
                why.append(f"qc: episode formula chain {pa}->{pb} gap {tb - ta:.2f} s < {g['min_link_gap_s']:.2f}")
        pt = float(pr.get("payoff_t", ts[-1]))
        rows["payoff_t"] = pt
        if pt > g["payoff_by_frac"] * dur + 1e-6:
            why.append(f"qc: episode formula payoff at {pt:.2f} s > {g['payoff_by_frac']:.2f} x {dur:.1f}")
        if dur - pt < g["payoff_hold_s"] - 1e-6:
            why.append(f"qc: episode formula payoff hold {dur - pt:.2f} s < {g['payoff_hold_s']:.2f}")
        # links must be distinct in time: one beat cannot replay the chain
        if ts != sorted(ts):
            why.append("qc: episode formula chain links out of order")

    # text
    g = gate(F, "text")
    k = 1080.0 / W
    top, bot = g["safe_top_px_1920"] / 1920.0 * H, g["safe_bottom_px_1920"] / 1920.0 * H
    for bi, b in enumerate(story["beats"]):
        labs = b.get("labels") or ([b["label"]] if b.get("label") else [])
        if len(labs) > g["labels_per_beat"]:
            why.append(f"qc: beat {bi} {b['id']} formula labels per beat {len(labs)} > {g['labels_per_beat']}")
    for l in lays:
        tag = "hook" if l.get("title") else f"label {l.get('id')}"
        nw = len(l["text"].split())
        mx = g.get("hook_max_words", 5) if l.get("title") else g["max_words"]
        if nw > mx:
            why.append(f"qc: {tag} formula words {nw} > {mx}")
        need = g["hook_min_px_1080"] if l.get("title") else g["min_px_1080"]
        if l["font_px"] * k < need - 1e-6:
            why.append(f"qc: {tag} formula font {l['font_px'] * k:.0f} px@1080 < {need}")
        y0, y1 = l["box"][1], l["box"][3]
        if y0 < top - 0.5 or y1 > bot + 0.5:
            why.append(f"qc: {tag} formula safe area box y {y0 / H:.3f}-{y1 / H:.3f} outside "
                       f"[{top / H:.3f}, {bot / H:.3f}]")

    # sfx on every causal link
    g = gate(F, "sfx")
    for p, t in chain:
        if not any(abs(e["t"] - t) <= g["link_sync_s"] + 1e-6 for e in sfx):
            why.append(f"qc: episode formula sfx missing at chain link {p} {t:.2f} s (+-{g['link_sync_s']:.2f})")

    # loop: last frame = frame 0 (pose; photo fully back when the episode opens on it)
    a, z = fr[0], fr[-1]
    pd = max(abs(a["pose"][0] - z["pose"][0]) / plan["world"][0], abs(a["pose"][1] - z["pose"][1]) / plan["world"][0],
             abs(math.log(a["pose"][2] / z["pose"][2])))
    rows["loop_pose_diff"] = round(pd, 5)
    if pd > 0.01:
        why.append(f"qc: episode formula loop pose diff {pd:.4f} > 0.0100")
    if a.get("real") is not None and (z.get("real") is None or z["real"] > 1e-3):
        why.append(f"qc: episode formula loop last frame real {z.get('real')} != photo (0)")

    # title
    g = gate(F, "title")
    title = ((story.get("localization") or {}).get("en") or {}).get("title", "")
    core = re.sub(r"[\U0001F000-\U0001FFFF\u2600-\u27BF\uFE0F\s]+$", "", title)
    if not re.match(g["pattern"], core) or len(title) > g["max_chars"]:
        why.append(f"qc: episode formula title '{title}' does not match '{g['pattern']}' (<= {g['max_chars']} chars)")
    return {"ok": not why, "why": why, "rows": rows}


def _covered(frames, t, fps):
    f = frames[min(len(frames) - 1, max(0, int(round(t * fps))))]
    return f.get("real") is not None and f["real"] <= 0.5
