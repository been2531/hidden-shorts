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

import numpy as np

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


def salient_events(story, plan, lays, ambient=()) -> list:
    """Times of SALIENT change: a visible state change (var onset or settle,
    not ambient vars), a new label, a hard cut, a chain link, the real-photo
    scan start/end.  Not counted: flow particles, pings, camera creep, grain,
    SFX on their own."""
    fr = plan["frames"]
    ev = set()
    amb = set(ambient)
    for t, k, real in var_onsets(plan) + var_settles(plan):
        if k in amb or (real is not None and real <= 0.3):
            continue                       # under the photo: not visible
        ev.add(round(t, 4))
    ev |= {float(l.get("t0", 0)) for l in lays}
    ev |= {f["t"] for f in fr if f.get("cut")}
    ev |= {float(c[1]) for c in (story.get("principle") or {}).get("chain") or []}
    op = story.get("opening_real") or {}
    if op:
        t1, ss = float(op.get("t1", 1.0)), float(op.get("scan_s", 0.55))
        ev |= {t1, t1 + ss}
        if op.get("loop_back", True):
            from .real_open import loop_s as _ls
            ev.add(float(plan["duration_s"]) - _ls(op))
    return sorted(ev)


def var_settles(plan, still_s=0.2, eps=1e-4) -> list:
    """[(t, var, real)]: a var stops changing (the new state lands)."""
    fr = plan["frames"]
    out, moving = [], {}
    for a, c in zip(fr, fr[1:]):
        for k in c["vars"]:
            m = abs(c["vars"][k] - a["vars"].get(k, 0)) > eps
            if moving.get(k) and not m:
                out.append((c["t"], k, c.get("real")))
            moving[k] = m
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
            if hp in (f.get("hide") or ()):
                continue
            if f.get("real") is not None and not _above_peel(scene, f, hp, W, H, op):
                continue                    # still (partly) under the photo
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

    # rehook: SALIENT changes only (v4 root cause: pings + tick SFX + flow
    # particles counted as "events", so a 4 s static payoff passed a 3 s gate)
    g = gate(F, "rehook")
    sal = salient_events(story, plan, lays, ambient=g.get("ambient_vars", []))
    evs = sorted({0.0, dur} | set(sal))
    gaps = [(b - a, a) for a, b in zip(evs, evs[1:])]
    gmax = max(gaps) if gaps else (dur, 0.0)
    rows["rehook_max_gap_s"] = round(gmax[0], 3)
    if gmax[0] > g["max_gap_s"] + 1e-6:
        why.append(f"qc: episode formula rehook gap {gmax[0]:.2f} s at {gmax[1]:.2f} > {g['max_gap_s']:.2f} "
                   f"(salient changes only)")
    from .real_open import loop_s as _loop_s
    wipe0 = dur - _loop_s(op) if story.get("opening_real") and op.get("loop_back", True) else dur
    last = max([t for t in sal if t < wipe0 - 1e-6] or [0.0])
    tail = wipe0 - last
    rows["static_tail_s"] = round(tail, 3)
    gp = gate(F, "payoff")
    if gp.get("static_tail_max_s") is not None and tail > gp["static_tail_max_s"] + 1e-6:
        why.append(f"qc: episode formula static tail {tail:.2f} s before the loop > {gp['static_tail_max_s']:.2f}")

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

    # sound: links, onsets, density, silence, bed
    from .sound import bed_envelopes, coverage, default_beds
    g = gate(F, "sfx")
    for p, t in chain:
        if not any(abs(e["t"] - t) <= g["link_sync_s"] + 1e-6 for e in sfx):
            why.append(f"qc: episode formula sfx missing at chain link {p} {t:.2f} s (+-{g['link_sync_s']:.2f})")
    beds = default_beds(story, scene)
    benv = bed_envelopes(beds, plan)
    bed_vars = {b["var"] for b in beds}
    amb = set(gate(F, "rehook").get("ambient_vars", []))
    miss = [(t, k) for t, k, _r in var_onsets(plan) if k not in bed_vars and k not in amb
            and not (_r is not None and _r <= 1e-4)            # reset under the full photo: invisible
            and not any(abs(e["t"] - t) <= g.get("onset_sync_s", 0.2) + 1e-6 for e in sfx)]
    for t, k in miss:
        why.append(f"qc: episode formula sfx unsynced state change {k} at {t:.2f} s (no sfx within "
                   f"{g.get('onset_sync_s', 0.2):.2f} s, no bed)")
    for si, (a, b, i0, i1) in enumerate(shots):
        nsfx = sum(1 for e in sfx if a - 1e-6 <= e["t"] < b - 1e-6)
        if nsfx < g.get("min_sfx_per_shot", 0):
            why.append(f"qc: beat {fr[i0]['beat']} {fr[i0]['beat_id']} formula sfx per shot {nsfx} < {g['min_sfx_per_shot']}")
    cov = coverage(story, plan, benv, sfx)
    run, best, at = 0, 0, 0
    for i, c in enumerate(cov):
        run = 0 if c else run + 1
        if run > best:
            best, at = run, i
    rows["silent_max_s"] = round(best / fps, 3)
    rows["beds"] = [b["kind"] + ":" + b["var"] for b in beds]
    if best / fps > g.get("silent_max_s", 99) + 1e-6:
        why.append(f"qc: episode formula silent {best / fps:.2f} s ending {at / fps:.2f} s > {g['silent_max_s']:.2f} "
                   f"(no sfx, no active bed)")
    dr = (story.get("audio") or {}).get("drone")
    if g.get("bed_min_db") is not None and (dr is False or float((dr or {}).get("level_db", -20)) < g["bed_min_db"]):
        why.append(f"qc: episode formula drone bed missing or < {g['bed_min_db']:.0f} dB")

    # size: action parts readable on a phone while they act
    g = gate(F, "size")
    if g:
        acts = pr.get("action_parts") or [c[0] for c in chain]
        ww = plan["world"][0]
        worst = {}
        for fa, fb in zip(fr, fr[1:]):
            if fb.get("real") is not None or fb.get("cut"):
                continue
            for pid in acts:
                if pid in (fb.get("hide") or ()):
                    continue
                ba, bb = scene.bbox([pid], fa["vars"]), scene.bbox([pid], fb["vars"])
                if not ba or not bb or ba == bb:
                    continue          # not acting in this frame
                z = fb["pose"][2]
                L_, S_ = sorted((max(0.0, bb[2] - bb[0]), max(0.0, bb[3] - bb[1])), reverse=True)
                sz = math.sqrt(L_ * max(S_, 0.25 * L_)) * z / ww     # thin parts (curves) count by length
                if sz < worst.get(pid, (9, 0))[0]:
                    worst[pid] = (sz, fb["t"])
        rows["action_size_w"] = {k: round(v[0], 4) for k, v in worst.items()}
        for pid, (sz, t) in worst.items():
            if sz < g["action_min_w"] - 1e-6:
                why.append(f"qc: episode formula action part {pid} size {sz:.3f} W at {t:.2f} s < {g['action_min_w']:.3f}")

    # lens: close-ups keep the stage lens (no floating magnifier)
    g = gate(F, "camera")
    if g.get("lens_constant"):
        radii = {round(f["lens"][2], 3) for f in fr if f.get("lens")}
        ring = any(f["lens"][3] > 0.01 for f in fr if f.get("lens"))
        if len(radii) > 1 or ring:
            why.append(f"qc: episode formula lens not constant (radii {sorted(radii)}{', ringed magnifier' if ring else ''})")

    # transition: hand outline carried through the peel
    g = gate(F, "transition")
    if g and story.get("opening_real") and "hand" in scene.by_id:
        t_end = float(op.get("t1", 1.0)) + float(op.get("scan_s", 0.55))
        h = [(f["t"], f["vars"].get("hand", 0.0)) for f in fr]
        if h[0][1] < 0.99:
            why.append("qc: beat 0 formula transition hand outline not on at frame 0")
        fade = next((t for t, v in h if v < 0.99), dur)
        if fade < t_end + g["hand_fade_after_s"] - 1e-6:
            why.append(f"qc: beat 0 formula transition hand fades at {fade:.2f} s < peel end {t_end:.2f} + {g['hand_fade_after_s']:.2f}")
        if float(op.get("outline_lead_s", 0.0)) < g["outline_lead_s"] - 1e-6:
            why.append(f"qc: beat 0 formula transition outline lead {float(op.get('outline_lead_s', 0.0)):.2f} s < {g['outline_lead_s']:.2f}")

    # thickness: every part that MOVES on screen (auto-detected, not only the
    # chain links - v5 root cause: the latch pin/stem/lever were never
    # measured, and bbox size says nothing about a 3 px line) must be drawn
    # at least min_px thick (at 1080 W) while it moves
    g = gate(F, "thickness")
    if g:
        ww = plan["world"][0]
        thin = {}
        for fa, fb in zip(fr, fr[1:]):
            if fb.get("real") is not None or fb.get("cut"):
                continue
            hide = set(fb.get("hide") or ())
            ia = {it["id"]: it for it in scene.items(fa["vars"])}
            for it in scene.items(fb["vars"]):
                pid = it["id"]
                if pid in hide or pid in g.get("exempt", []) or it["opacity"] < 0.3 or pid not in ia:
                    continue
                if it["style"] in ("cut", "cavity", "vessel", "fluid") or scene.by_id[pid].get("kind") == "flow":
                    continue                       # housings / channels / fluids are not linkage
                ga, gb = ia[pid]["geo"], it["geo"]
                if len(ga) != len(gb) or all(len(x) == len(y) and np.allclose(x, y, atol=0.3) for (x, _), (y, _) in zip(ga, gb)):
                    continue                       # not moving in this frame
                th = part_thickness(scene.by_id[pid], gb) * fb["pose"][2] * 1080.0 / ww
                if th < thin.get(pid, (1e9, 0))[0]:
                    thin[pid] = (th, fb["t"])
        rows["moving_thickness_px"] = {k: round(v[0], 1) for k, v in thin.items()}
        for pid, (th, t) in sorted(thin.items()):
            if th < g["min_px"] - 1e-6:
                why.append(f"qc: episode formula moving part {pid} thickness {th:.1f} px at {t:.2f} s < {g['min_px']:.1f} px @1080")

    # causal continuity: consecutive chain links shown in different shots
    # must share an on-screen anchor across every cut between them (v5 root
    # cause: air hole -> diaphragm hard cut, nothing in common on screen)
    g = gate(F, "continuity")
    if g:
        cuts = [i for i, f in enumerate(fr) if f.get("cut")]
        anchors_all = pr.get("anchors") or {}
        for (pa, ta), (pb, tb) in zip(chain, chain[1:]):
            for ci in [i for i in cuts if ta < fr[i]["t"] <= tb]:
                cand = [pa, pb] + list(anchors_all.get(f"{pa}->{pb}", [])) + list(pr.get("anchor_parts", []))
                ok = [pid for pid in cand if pid in scene.by_id and
                      _on_screen(scene, fr[ci - 1], pid, W, H, g["min_visible"]) and
                      _on_screen(scene, fr[ci], pid, W, H, g["min_visible"])]
                rows.setdefault("continuity", []).append({"link": f"{pa}->{pb}", "cut_t": fr[ci]["t"], "anchors": ok})
                if not ok:
                    why.append(f"qc: episode formula continuity {pa}->{pb} cut at {fr[ci]['t']:.2f} s has no shared on-screen anchor")

    # causal change (review_1117c: hs_103 payoff "detector catches the burst"
    # never appeared - the detector screen was static, the label pointed at a
    # dead screen). Every chain link and the payoff part must VISIBLY change
    # state inside its own beat: mean |dGray| in the part's screen box,
    # rendered 2D-only at the beat's first pose (camera motion and pings
    # excluded), between the beat start and its most different frame.
    g = gate(F, "causal_change")
    if g:
        cc = causal_change(story, scene, plan, W, H, g)
        rows["causal_change"] = cc["rows"]
        why += cc["why"]

    # structure: a framed cutaway must carry a mechanism (not grey boxes)
    g = gate(F, "structure")
    if g:
        sg = structure_gate(story, scene, plan, W, H, g)
        rows["structure"] = sg["rows"]
        why += sg["why"]

    # trace shape (review_1117c: lumpy auto-traced housing, floating hand
    # scribbles passed the 3 px curvature gate - wobble is mid-scale)
    g = gate(F, "trace_shape")
    if g:
        ts = trace_shape(scene, plan, g)
        rows["trace_shape"] = ts["rows"]
        why += ts["why"]

    # loop state: the 2D under the photo (peel and re-cover) shows what the
    # photo shows (hs_103: photo detector spiking + LED lit, 2D screen dead)
    pv = op.get("photo_vars") if story.get("opening_real") else None
    if any(p.get("readout") for p in scene.raw["parts"]) and story.get("opening_real") and not pv:
        why.append("qc: beat 0 formula loop state: readout parts exist but opening_real.photo_vars is not declared")
    if pv:
        bad = []
        for f in fr:
            if f.get("real") is not None and float(f["real"]) < 0.999:
                for k, v in pv.items():
                    if abs(float(f["vars"].get(k, scene.defaults.get(k, 0.0))) - float(v)) > 0.05:
                        bad.append((round(f["t"], 2), k))
        rows["loop_state_mismatch"] = bad[:6]
        if bad:
            why.append(f"qc: episode formula loop state: 2D under the photo differs from the photo at "
                       f"{bad[0][0]:.2f} s ({bad[0][1]}); {len(bad)} frame-vars")

    # transition rate (plan side): peel / re-cover long enough, feathered
    g = gate(F, "transition")
    if g and story.get("opening_real"):
        from .real_open import loop_s as _ls2
        for k, v, mn in (("scan_s", float(op.get("scan_s", 0.55)), g.get("peel_min_s", 0)),
                         ("loop_scan_s", _ls2(op) if op.get("loop_back", True) else 99, g.get("loop_min_s", 0)),
                         ("feather", float(op.get("feather", 0.0)), g.get("feather_min", 0)),
                         ("anticipation_s", float(op.get("anticipation_s", 0.0)), g.get("anticipation_min_s", 0))):
            if v < mn - 1e-6:
                why.append(f"qc: beat 0 formula transition {k} {v:.2f} < {mn:.2f}")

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


def part_thickness(p, geo) -> float:
    """World-unit thickness of a part as drawn: stroked open path -> stroke
    width; closed shape -> 2 * area / perimeter (a long bar of width w gives
    ~w), max over its polygons."""
    sk = (p.get("stroke") or {}).get("w")
    best = 0.0
    for g, closed in geo:
        g = np.asarray(g, float)
        if len(g) < 2:
            continue
        if not closed:
            best = max(best, float(sk or 2.0))
            continue
        x, y = g[:, 0], g[:, 1]
        area = 0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))
        per = float(np.sum(np.hypot(np.diff(np.r_[x, x[0]]), np.diff(np.r_[y, y[0]]))))
        if per > 0:
            best = max(best, 2 * area / per, float(sk or 0) * 0)
    return best


def _above_peel(scene, f, pid, W, H, op) -> bool:
    """At least half of the part's screen height is above the peel band
    (already 2D, photo alpha 0) - the same 0.5 share part_visibility uses;
    mirrors render._real_layer's band position."""
    from .camera2d import box_screen
    b = scene.bbox([pid], f["vars"])
    if not b:
        return False
    sb = box_screen(f["pose"], b, W, H, scene.world[0])
    ln = f.get("lens")
    ly0, ly1 = (max(0.0, ln[1] - ln[2]), min(1.0, ln[1] + ln[2])) if ln and ln[2] > 0 else (0.0, 1.0)
    F = max(3.0 / H, float(op.get("feather", 0.0)))
    w = float(f["real"])
    top = ly0 - F - 4.0 / H + (ly1 - ly0 + F + 8.0 / H) * w      # band top: photo alpha 0 above it
    hgt = max(1e-6, sb[3] - sb[1])
    return (top - sb[1]) / hgt >= 0.5


def _on_screen(scene, f, pid, W, H, min_visible) -> bool:
    """>= min_visible of the part's screen bbox inside the frame (and the stage lens)."""
    from .camera2d import box_screen
    b = scene.bbox([pid], f["vars"])
    if not b or pid in (f.get("hide") or ()):
        return False
    sb = box_screen(f["pose"], b, W, H, scene.world[0])
    if f.get("lens") and f["lens"][2] > 0:
        ln = f["lens"]
        lx0, lx1 = ln[0] - ln[2] * H / W, ln[0] + ln[2] * H / W
        ly0, ly1 = ln[1] - ln[2], ln[1] + ln[2]
    else:
        lx0, ly0, lx1, ly1 = 0, 0, 1, 1
    ix = max(0.0, min(sb[2], lx1, 1) - max(sb[0], lx0, 0))
    iy = max(0.0, min(sb[3], ly1, 1) - max(sb[1], ly0, 0))
    area = max(1e-9, (sb[2] - sb[0]) * (sb[3] - sb[1]))
    if (sb[2] - sb[0]) < 1e-6 or (sb[3] - sb[1]) < 1e-6:     # a line: use length overlap
        return (ix if sb[3] - sb[1] < 1e-6 else iy) / max(1e-9, max(sb[2] - sb[0], sb[3] - sb[1])) >= min_visible
    return ix * iy / area >= min_visible


def _covered(frames, t, fps):
    f = frames[min(len(frames) - 1, max(0, int(round(t * fps))))]
    return f.get("real") is not None and f["real"] <= 0.5


def glow_gate(story, scene, plan, frames_dir, W, H, F=None) -> dict:
    """Rendered-frame check (formula rules.glow): the principle (hook) part's
    signal-red glow stands out from its surround right after the reveal and
    at its chain beat.  frames_dir holds {i+1:04d}.jpg."""
    from pathlib import Path
    from PIL import Image
    from .camera2d import box_screen
    from .glowcheck import glow_contrast
    F = F or load_formula()
    g = gate(F, "glow")
    out = {"ok": True, "why": [], "rows": []}
    pr = story.get("principle") or {}
    # the glowing KEY part of the principle: principle.glow_part, else the hook part
    part = pr.get("glow_part") or pr.get("hook_part") or (pr.get("parts") or [None])[0]
    if not g or not part:
        return out
    if part not in scene.by_id or not (scene.by_id[part].get("glow") or scene.by_id[part].get("style") == "key"):
        out["ok"] = False
        out["why"].append(f"qc: episode formula glow part {part} is not a glowing KEY part (set principle.glow_part)")
        return out
    fps, n = plan["fps"], plan["n"]
    op = story.get("opening_real") or {}
    t_rev = float(op.get("t1", 0.0)) + float(op.get("scan_s", 0.0)) + 0.1 if op else 0.0
    t_rev = max(t_rev, float(gate(F, "hook").get("principle_visible_by_s", 1.2)) if not op else t_rev)
    ts = [("reveal", t_rev)] + [("chain", float(t) + 0.2) for p, t in (pr.get("chain") or []) if p == part] + \
         [("glow_t", float(t)) for t in (pr.get("glow_t") or [])]
    for tag, t in ts:
        i = min(n - 1, int(round(t * fps)))
        f = plan["frames"][i]
        fp = Path(frames_dir) / f"{i + 1:04d}.jpg"
        if not fp.exists() or (f.get("real") is not None and f["real"] < 0.999):
            continue
        b = box_screen(f["pose"], scene.bbox([part], f["vars"]), W, H, plan["world"][0])
        if not b:
            continue
        c = glow_contrast(Image.open(fp), [b[0] * W, b[1] * H, b[2] * W, b[3] * H], W)
        out["rows"].append({"tag": tag, "t": round(t, 2), "contrast": round(c, 3)})
        if c < g["contrast_min"]:
            out["ok"] = False
            out["why"].append(f"qc: episode formula glow {part} contrast {c:.2f} at {t:.2f} s ({tag}) < {g['contrast_min']:.2f}")
    return out


def frame_change_gate(plan, frames_dir, F=None) -> dict:
    """Rendered-frame check (formula rules.transition max_frame_change): mean
    |dGray| (270x480) between consecutive frames, hard cuts exempt, plus the
    loop wrap last -> first.  Catches a sudden peel / re-cover that the
    pixel-equal seam check (last == first) cannot see."""
    from pathlib import Path
    from PIL import Image
    F = F or load_formula()
    g = gate(F, "transition")
    out = {"ok": True, "why": [], "rows": {}}
    if not g or not g.get("max_frame_change"):
        return out
    fr = plan["frames"]

    def ld(i):
        p = Path(frames_dir) / f"{i + 1:04d}.jpg"
        return np.asarray(Image.open(p).convert("L").resize((270, 480), Image.BILINEAR), np.float32) if p.exists() else None
    prev, worst, worst_t = ld(0), 0.0, 0.0
    first = prev
    for i in range(1, len(fr)):
        cur = ld(i)
        if cur is None or prev is None:
            prev = cur
            continue
        if not fr[i].get("cut"):
            d = float(np.abs(cur - prev).mean())
            if d > worst:
                worst, worst_t = d, fr[i]["t"]
        prev = cur
    wrap = float(np.abs(prev - first).mean()) if prev is not None and first is not None else 0.0
    out["rows"] = {"max_frame_change": round(worst, 2), "at_s": worst_t, "loop_wrap": round(wrap, 2)}
    lim = float(g["max_frame_change"])
    if worst > lim + 1e-6:
        out["ok"] = False
        out["why"].append(f"qc: episode formula transition frame change {worst:.2f} at {worst_t:.2f} s > {lim:.2f}")
    if wrap > lim + 1e-6:
        out["ok"] = False
        out["why"].append(f"qc: episode formula loop wrap change {wrap:.2f} > {lim:.2f}")
    return out


def causal_change(story, scene, plan, W, H, g) -> dict:
    from .camera2d import box_screen
    from .render import Renderer, load_style
    fr = plan["frames"]
    pr = story.get("principle") or {}
    beats = story["beats"]
    links = [(p, float(t), "link") for p, t in (pr.get("chain") or [])]
    pay = pr.get("payoff_part")
    why, rows = [], []
    if not pay:
        why.append("qc: episode formula causal: principle.payoff_part not declared")
    else:
        pp = scene.by_id.get(pay)
        if not pp or not (pp.get("readout") or pp.get("payoff_ok")):
            why.append(f"qc: episode formula causal: payoff part {pay} is not a readout/effect part "
                       f"(the promised result must be what changes on screen)")
        links.append((pay, float(pr.get("payoff_t", beats[-1]["t"][0])), "payoff"))
        pbi = next((i for i, b in enumerate(beats) if b["t"][0] - 1e-6 <= float(pr.get("payoff_t", beats[-1]["t"][0])) < b["t"][1] + 1e-6),
                   len(beats) - 1)
        at = (beats[pbi].get("label") or {}).get("at")
        if not (pp or {}).get("readout"):
            at = None          # mechanical effect payoffs (payoff_ok) carry a summary label instead
        if isinstance(at, dict) and at.get("part") and at["part"] != pay:
            why.append(f"qc: beat {pbi} {beats[pbi]['id']} formula causal: payoff label points at {at['part']}, "
                       f"not the payoff part {pay}")
        elif isinstance(at, (list, tuple)) and len(at) == 2:
            fpay = min(fr, key=lambda f: abs(f["t"] - float(pr.get("payoff_t", beats[-1]["t"][0]))))
            bbs = [b_ for b_ in (scene.bbox([pay], f["vars"]) for f in fr
                                 if beats[pbi]["t"][0] <= f["t"] < beats[pbi]["t"][1]) if b_]
            bb = [min(b_[0] for b_ in bbs), min(b_[1] for b_ in bbs), max(b_[2] for b_ in bbs), max(b_[3] for b_ in bbs)] if bbs else None
            if bb:
                mx, my = 0.1 * (bb[2] - bb[0]) + 6, 0.1 * (bb[3] - bb[1]) + 6
                if not (bb[0] - mx <= at[0] <= bb[2] + mx and bb[1] - my <= at[1] <= bb[3] + my):
                    why.append(f"qc: beat {pbi} {beats[pbi]['id']} formula causal: payoff label anchor "
                               f"{[round(v) for v in at]} is not on the payoff part {pay}")
    sw, sh = 270, int(round(270 * H / W))
    R = Renderer(scene, load_style(story.get("style")), sw, sh, ss=1)
    for pid, t, kind in links:
        bi = next((i for i, b in enumerate(beats) if b["t"][0] - 1e-6 <= t < b["t"][1] + 1e-6), None)
        if bi is None or pid not in scene.by_id:
            why.append(f"qc: episode formula causal: {kind} {pid} at {t:.2f} s has no beat / part")
            continue
        a, b = beats[bi]["t"]
        idx = [i for i, f in enumerate(fr) if a <= f["t"] < b]
        if bi == len(beats) - 1 and story.get("opening_real"):
            idx = [i for i in idx if fr[i].get("real") is None]     # before the re-cover
        if not idx:
            continue
        ref = fr[idx[0]]
        boxes = []
        for i in idx[::2]:
            bb = scene.bbox([pid], fr[i]["vars"])
            if bb:
                boxes.append(box_screen(ref["pose"], bb, sw, sh, scene.world[0]))
        if not boxes:
            why.append(f"qc: beat {bi} {beats[bi]['id']} formula causal: {kind} {pid} never drawn in its beat")
            continue
        x0 = max(0, int(min(q[0] for q in boxes) * sw)); y0 = max(0, int(min(q[1] for q in boxes) * sh))
        x1 = min(sw, int(math.ceil(max(q[2] for q in boxes) * sw)) + 1); y1 = min(sh, int(math.ceil(max(q[3] for q in boxes) * sh)) + 1)
        if x1 - x0 < 2 or y1 - y0 < 2:
            why.append(f"qc: beat {bi} {beats[bi]['id']} formula causal: {kind} {pid} off screen in its beat")
            continue

        own = _state_vars(scene, pid, fr)

        def grab(f):
            ff = {k: v for k, v in f.items() if k not in ("real", "label", "cut")}
            # only the link's own state moves; everything else is frozen at the beat's
            # first frame, so a wave or flow sweeping across the region is not credited
            ff["vars"] = {**ref["vars"], **{k: v for k, v in f["vars"].items() if k in own}}
            ff["pose"] = ref["pose"]
            ff["lens"] = ref.get("lens")
            ff["shot_pose"] = ref.get("shot_pose")
            im = R.render(ff).convert("L")
            return np.asarray(im, np.float32)[y0:y1, x0:x1]
        r0 = grab(ref)
        best, bt = 0.0, ref["t"]
        for i in idx[2::2]:
            d = float(np.abs(grab(fr[i]) - r0).mean())
            if d > best:
                best, bt = d, fr[i]["t"]
        rows.append({"part": pid, "kind": kind, "beat": beats[bi]["id"], "delta": round(best, 1), "at_s": round(bt, 2)})
        if best < g["min_delta"] - 1e-6:
            why.append(f"qc: beat {bi} {beats[bi]['id']} formula causal: {kind} {pid} does not visibly change in its beat "
                       f"(delta {best:.1f} < {g['min_delta']:.1f})")
    return {"why": why, "rows": rows}


def _shape_class(p, geo) -> str:
    k = p.get("kind", "path")
    if k == "circle":
        return "circle"
    if k == "tube":
        return "tube"
    if k == "spring":
        return "spring"
    if k == "rect":
        return "rect_round" if float(p.get("r", 0)) > 2.0 else "rect_sharp"
    if any(not c for _g, c in geo):
        return "line"
    return "path"


def structure_gate(story, scene, plan, W, H, g) -> dict:
    """Cutaway structure: the mechanism the camera frames must BE a mechanism.

    review_1117 (hs_103 3/10 with every gate green, hs_104 the same): a beat
    framed three grey rectangles and a dot - each check passed (a part was on
    screen, a readout changed, the label pointed at it) and the drawing still
    said nothing about how the thing works.  For every close-up beat:

      * enough distinct parts in the framed region to carry a mechanism;
      * every housing the beat frames (a subject part that encloses others)
        holds >= min_internal_parts drawn inside it (a cross-section has
        internals, a grey box does not);
      * the parts are polymorphic: >= min_shape_classes shape classes and at
        most max_plain_share of them plain unadorned rectangles.

    Analytic (plan + parts), runs before any render.
    """
    from .camera2d import box_screen
    beats = story["beats"]
    fr = plan["frames"]
    ww = plan["world"][0]
    why, rows = [], {}
    for bi, b in enumerate(beats):
        subj = b.get("_frame_parts") or (b.get("frame") or {}).get("parts") \
            if isinstance(b.get("frame"), dict) else b.get("_frame_parts")
        if b.get("shot_pose") or not subj:
            continue                      # wide / photo beats are not judged
        subj = [s for s in subj if isinstance(s, str) and s in scene.by_id]
        if not subj:
            continue
        t = b["t"][0] + 0.6 * (b["t"][1] - b["t"][0])
        f = min(fr, key=lambda q: abs(q["t"] - t))
        reg = f.get("focus_box")
        if not reg:
            continue
        x0, y0, x1, y1 = [max(0.0, reg[0]), max(0.0, reg[1]), min(1.0, reg[2]), min(1.0, reg[3])]
        rarea = max(1e-6, (x1 - x0) * (y1 - y0))
        hide = tuple(f.get("hide") or ())
        seen = {}
        for it in scene.items(f["vars"], hide=hide):
            if it["opacity"] < 0.25:
                continue
            bb = scene.bbox([it["id"]], f["vars"])
            sb = box_screen(f["pose"], bb, W, H, ww) if bb else None
            if not sb:
                continue
            cx, cy = (max(0.0, sb[0]) + min(1.0, sb[2])) / 2, (max(0.0, sb[1]) + min(1.0, sb[3])) / 2
            if not (x0 <= cx <= x1 and y0 <= cy <= y1):
                continue
            area = max(0.0, min(1.0, sb[2]) - max(0.0, sb[0])) * max(0.0, min(1.0, sb[3]) - max(0.0, sb[1]))
            if area < 0.002:
                continue
            p = scene.by_id[it["id"]]
            seen[it["id"]] = {"area": area, "class": _shape_class(p, it["geo"]), "z": it["z"],
                              "plain": (p.get("kind") == "rect" and float(p.get("r", 0)) <= 2.0
                                        and not p.get("stroke") and not p.get("opacity")), "sb": sb, "bb": bb, "it": it}
        if len(seen) < g["min_parts"]:
            why.append(f"qc: beat {bi} {b['id']} formula structure: {len(seen)} parts in frame "
                       f"< {g['min_parts']} (too abstract)")
        classes = sorted({v["class"] for v in seen.values()})
        rows[f"{b['id']}_classes"] = classes
        if len(classes) < g["min_shape_classes"]:
            why.append(f"qc: beat {bi} {b['id']} formula structure: {len(classes)} shape classes {classes} "
                       f"< {g['min_shape_classes']} (grey boxes read alike)")
        plain = [k for k, v in seen.items() if v["plain"]]
        share = len(plain) / max(1, len(seen))
        rows[f"{b['id']}_plain_share"] = round(share, 2)
        if share > g["max_plain_share"] + 1e-6:
            why.append(f"qc: beat {bi} {b['id']} formula structure: plain rectangles {len(plain)}/{len(seen)} "
                       f"= {share:.2f} > {g['max_plain_share']:.2f} ({','.join(plain[:4])})")
        # housing internals: a subject part that encloses others must hold them
        for pid in subj:
            v = seen.get(pid)
            if not v or not v["bb"]:
                continue
            hb = v["bb"]
            if v["area"] < 0.10 * rarea:
                continue                       # not a housing in this framing
            inside = [k for k, q in seen.items() if k != pid and q["bb"] and q["z"] >= v["z"] and
                      hb[0] <= q["bb"][0] and q["bb"][2] <= hb[2] and hb[1] <= q["bb"][1] and q["bb"][3] <= hb[3]]
            rows[f"{b['id']}_{pid}_internals"] = len(inside)
            if len(inside) < g["min_internal_parts"]:
                why.append(f"qc: beat {bi} {b['id']} formula structure: housing {pid} contains "
                           f"{len(inside)} parts < {g['min_internal_parts']} (no inner structure)")
    return {"why": why, "rows": rows}


def _part_vars(o, acc):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("var", "hide_below_var") and isinstance(v, str):
                acc.add(v)
            else:
                _part_vars(v, acc)
    elif isinstance(o, list):
        for v in o:
            _part_vars(v, acc)
    return acc


def _state_vars(scene, pid, fr):
    """Vars that change the link part itself: its own vars plus those of overlay parts
    (z >= its z) whose centre sits inside its box (a node's glow / flash / core)."""
    def box(q):
        for f in fr[::max(1, len(fr) // 40)]:
            b = scene.bbox([q], f["vars"])
            if b:
                return b
        return None
    p = scene.by_id[pid]
    own = _part_vars({k: v for k, v in p.items() if k != "id"}, set())
    b = box(pid)
    if not b:
        return own
    z = p.get("z", 0)
    for q in scene.raw["parts"]:
        if q["id"] in (pid, "body") or q.get("z", 0) < z:
            continue
        c = box(q["id"])
        if c and b[0] <= (c[0] + c[2]) / 2 <= b[2] and b[1] <= (c[1] + c[3]) / 2 <= b[3] \
                and (c[2] - c[0]) * (c[3] - c[1]) <= 1.5 * (b[2] - b[0]) * (b[3] - b[1]):
            own |= _part_vars({k: v for k, v in q.items() if k != "id"}, set())
    return own


def _hull_dev(pts):
    from scipy.spatial import ConvexHull
    P = np.asarray(pts, float)
    if len(P) < 4:
        return 0.0
    h = P[ConvexHull(P).vertices]
    A, B = h, np.roll(h, -1, 0)
    best = 0.0
    for q in P:
        AB = B - A
        L2 = np.maximum(1e-9, (AB ** 2).sum(1))
        u = np.clip(((q - A) * AB).sum(1) / L2, 0, 1)
        d = np.sqrt((((A + AB * u[:, None]) - q) ** 2).sum(1)).min()
        best = max(best, float(d))
    return best


def _inflections(pts, step):
    P = np.asarray(pts, float)
    seg = np.sqrt((np.diff(P, axis=0) ** 2).sum(1))
    L = np.r_[0, np.cumsum(seg)]
    if L[-1] < 3 * step:
        return 0, float(L[-1])
    s = np.arange(0, L[-1], step)
    Q = np.c_[np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])]
    d = np.diff(Q, axis=0)
    ang = np.arctan2(d[:, 1], d[:, 0])
    turn = (np.diff(ang) + np.pi) % (2 * np.pi) - np.pi
    sig = turn[np.abs(turn) > math.radians(6)]
    n = int((np.diff(np.sign(sig)) != 0).sum()) if len(sig) > 1 else 0
    return n, float(L[-1])


def trace_shape(scene, plan, g) -> dict:
    """Traced / convex housings: max distance from the convex hull (px at the
    closest final zoom, 1080 wide); traced open lines (the hand): inflections
    per 100 px.  A canonical device is convex; a clean outline line bends
    one way at a time."""
    zmax = max(f["pose"][2] for f in plan["frames"])
    k = zmax * 1080.0 / scene.world[0]
    why, rows = [], {}
    for p in scene.raw["parts"]:
        if p["id"] == "body" or not (p.get("traced") or p.get("convex") or p["id"] == "hand"):
            continue
        for gpts, closed in scene._geo.get(p["id"], []):
            P = np.asarray(gpts, float)
            if P.min() < -1000:          # parked off-world
                continue
            if closed and (p.get("traced") or p.get("convex")):
                dev = _hull_dev(P) * k
                rows[p["id"]] = {"hull_dev_px": round(dev, 1)}
                if dev > g["max_hull_dev_px"] + 1e-6:
                    why.append(f"qc: episode formula trace shape {p['id']} outline {dev:.1f} px off its convex hull "
                               f"> {g['max_hull_dev_px']:.1f} (lumpy)")
            elif not closed:
                n, L = _inflections(P, 6.0 / k)
                per = n / max(1e-6, L * k / 100.0)
                rows[p["id"]] = {"inflections_per_100px": round(per, 2)}
                if per > g["max_line_inflections_per_100px"] + 1e-6:
                    why.append(f"qc: episode formula trace shape {p['id']} line wobbles ({per:.2f} inflections / 100 px "
                               f"> {g['max_line_inflections_per_100px']:.2f}; stray scribble)")
    return {"why": why, "rows": rows}
