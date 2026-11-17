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
            ev.add(float(plan["duration_s"]) - ss)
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
    wipe0 = dur - float(op.get("scan_s", 0.55)) if story.get("opening_real") and op.get("loop_back", True) else dur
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
