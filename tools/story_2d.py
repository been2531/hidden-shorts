#!/usr/bin/env python3
"""2D cross-section episodes (story "mode": "2d") through the same modules:

  flat2d.scene + camera2d -> plan (same schema as explainer.camera)
  plan gates (overlay_qc.qc) + 2D gates (flat2d.gates) + label gates  -> before any render
  flat2d.render (locked HS Signal look) -> JPEG frames
  overlay_qc labels / audio / compose -> mp4, then frame/audio/encode + aliasing gates

Called from tools/story_episode.run_story, so tools/finish_episode.py's
self-fix loop (rules in tools/episode_fix_rules.py) drives it unchanged.
"""
from __future__ import annotations

import copy
import dataclasses
import json
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

from flat2d import gates as G2  # noqa: E402
from flat2d.camera2d import plan_story_2d, to_screen  # noqa: E402
from flat2d.ink import ink_boxes  # noqa: E402
from flat2d.render import load_style, render_frames  # noqa: E402
from flat2d.scene import Scene  # noqa: E402
from overlay_qc import labels as LB  # noqa: E402
from overlay_qc import qc as QC  # noqa: E402
from overlay_qc.audio import mix  # noqa: E402
from overlay_qc.compose import compose  # noqa: E402
from overlay_qc.config import OverlayConfig, QCConfig  # noqa: E402


def overlay_cfg(style: dict) -> OverlayConfig:
    lab = style.get("label") or {}
    oc = OverlayConfig()
    kw = {}
    for k in ("plate_rgba", "text_rgb", "accent_rgb", "dark_rgb"):
        if k in lab:
            kw[k] = tuple(lab[k])
    if lab.get("font"):
        kw["font_candidates"] = (tuple(lab["font"]),) + tuple(oc.font_candidates)
    return dataclasses.replace(oc, **kw)


def episode_param(story, key, default):
    vals = [(b.get("params") or {}).get(key) for b in story["beats"]]
    vals = [v for v in vals if v is not None]
    return max(vals) if vals else default


def build_labels_2d(story, plan, W, H, cfg: OverlayConfig, style, scene=None, extra_reserved=()):
    """extra_reserved: boxes (frame px) every plate must avoid -- hybrid
    episodes reserve the narration caption band so a label can never sit under
    the burnt-in captions."""
    frames = plan["frames"]
    fps, n = plan["fps"], len(frames)
    ww = plan["world"][0]
    up = (style.get("label") or {}).get("uppercase", False)
    out, anchors = [], {}
    # Where the drawing is, per frame: a plate must not cover it (review_1117:
    # "SIGNAL BURST" sat on the housing, "ENTRY CHECK" on a grey box).
    ink = [ink_boxes(scene, f, W, H) if scene is not None else [] for f in frames]
    hook = story.get("hook")
    if hook and hook.get("text"):
        out.append({"id": "hook", "text": hook["text"].upper() if up else hook["text"], "t0": float(hook["t"][0]),
                    "t1": float(hook["t"][1]), "title": True, "slot": 0,
                    "slots": [(0.5, float(hook.get("slot_y", 0.135)))]})   # inside the formula safe top
    # Loop (HS formula): when the episode ends by re-covering the 2D with the
    # opening photo, the hook question returns as the photo comes back, so the
    # last frame IS frame 0 (photo + question) and the loop seam vanishes.
    reprise_t0 = None
    op = story.get("opening_real") or {}
    if hook and hook.get("text") and op and op.get("loop_back", True) and hook.get("reprise", True):
        dur = float(plan["duration_s"])
        from flat2d.real_open import loop_s
        reprise_t0 = dur - loop_s(op, float((style.get("scan") or {}).get("dur_s", 0.55)))
        out.append({"id": "hook_reprise", "text": out[0]["text"], "t0": reprise_t0, "t1": dur + 1.0, "title": True,
                    "slot": 0, "slots": out[0]["slots"]})
    for bi, b in enumerate(story["beats"]):
        lab = b.get("label")
        if not lab:
            continue
        pr = b.get("params") or {}
        burst = float(pr.get("burst_s", (story.get("camera") or {}).get("burst_s", 0.7)))
        lead = float(pr.get("label_lead_s", 0.0))
        t0 = b["t"][0] + max(0.15, burst * 0.6 - lead)
        t1 = b["t"][1] - 0.12
        if reprise_t0 is not None:
            t1 = min(t1, reprise_t0 - 0.05)   # clear before the hook question returns
        trk, avoid = [None] * n, [None] * n
        for f in frames:
            if not (t0 <= f["t"] < t1):
                continue
            sx, sy = to_screen(f["pose"], lab["at"], W, H, ww)
            trk[f["i"]] = (float(sx * W), float(sy * H))
            fb = f.get("focus_box")
            if fb:
                avoid[f["i"]] = [fb[0] * W, fb[1] * H, fb[2] * W, fb[3] * H]
        lid = f"b{bi}_{b['id']}"
        anchors[lid] = trk
        slot = pr.get("label_slot")
        out.append({"id": lid, "text": lab["text"].upper() if up else lab["text"], "t0": t0, "t1": t1,
                    "anchor": trk, "avoid": avoid, "ink": ink, "slot": None if slot is None or slot < 0 else int(slot),
                    "pad_scale": float(pr.get("plate_pad_scale", 1.0))})
    lays, reserved = [], []
    for lab in out:
        c2 = cfg
        if lab.get("pad_scale", 1.0) != 1.0:
            c2 = copy.copy(cfg)
            c2.pad_x_em *= lab["pad_scale"]
            c2.pad_y_em *= lab["pad_scale"]
        # Reserve the title box only for labels that are on screen with it
        # (a label after the hook may use the top slot).
        res = [bx for (bx, a, b) in reserved if a < lab["t1"] and lab["t0"] < b]
        res = res + list(extra_reserved or ())
        lay = LB.layout(lab, W, H, c2, fps, reserved=res if not lab.get("title") else ())
        lays.append(lay)
        if lab.get("title"):
            reserved.append((lay["box"], lab["t0"], lab["t1"]))
    return lays, LB.frame_records(lays, n, fps, W, H, cfg, anchors, ink=ink)


def bg_tolerance(style) -> float:
    """Background test threshold for the 2D look: the base 40 (grain, encode)
    plus the strongest contrast the BACKGROUND itself draws, the major
    drafting-grid line (alpha x |grid - ground|, summed over RGB).  Without it
    a 1 px major grid line at 1080 reads as 'background missing' (preview
    lines are softer, so 540 passed).  Cutaway content contrasts >> this."""
    g = style.get("grid") or {}
    if not g:
        return 40.0
    def hx(c):
        c = c.lstrip("#")
        return [int(c[i:i + 2], 16) for i in (0, 2, 4)]
    gr = hx(style.get("ground_center", style["ground"]))
    gc = hx(g.get("color", "#000000"))
    a = max(float(g.get("major_alpha", 0)), float(g.get("minor_alpha", 0)))
    return 40.0 + a * sum(abs(x - y) for x, y in zip(gc, gr))


def run_story_2d(story, story_path, out_dir, width=540, height=960, plan_only=False, tag=None, keep_png=True,
                 final=False, resume=False, frame_range=None) -> dict:
    """resume / frame_range: render in slices on a small box.

    A 435-frame 1080 render is ~4-5 min; when the worker's own call window is
    shorter than that, the same output directory can be filled in slices
    (``frame_range=(0, 150)``, then ``(150, 300)``, ...); the last call sees
    every frame present, skips the render and does audio / compose / gates."""
    from tools.story_episode import sfx_events
    try:
        os.nice(19 - os.nice(0))  # heavy work at nice 19 (owner rule)
    except OSError:
        pass
    fps = int(story.get("fps", 30))
    tag = tag or f"{story['id']}_{width}"
    work = Path(out_dir) / f"{tag}_work"
    work.mkdir(parents=True, exist_ok=True)
    style = load_style(ROOT / story["style"] if story.get("style") else None)
    qcc = QCConfig(size=tuple(story.get("size", (1080, 1920))) if final else None)
    oc = overlay_cfg(style)
    line_scale = float(episode_param(story, "line_scale", 1.0))
    ss = int(episode_param(story, "supersample", 3 if width <= 720 else 2))
    log = {"story": str(story_path), "id": story["id"], "mode": "2d", "size": f"{width}x{height}", "fps": fps,
           "credits": story.get("credits") or [], "license": story["asset"].get("license"), "steps": {},
           "style": style.get("name"), "supersample": ss, "line_scale": line_scale}
    scene = Scene(ROOT / story["asset"]["path"])
    plan = plan_story_2d(story, scene, width, height, fps, style=style)
    plan_path = work / "plan.json"
    plan_path.write_text(json.dumps(plan))
    pg = QC.plan_gates(plan, qcc, oc)
    p2 = G2.plan_gates_2d(story, scene, plan, style, width, height, line_scale=line_scale, final=final, root=ROOT)
    lays, recs = build_labels_2d(story, plan, width, height, oc, style, scene=scene)
    lg = QC.label_gates(lays, recs, plan, width, height, qcc, oc)
    from flat2d.formula import formula_gates
    fq = formula_gates(story, scene, plan, lays, width, height)   # HS shorts formula, every episode
    log["plan_qc"], log["plan2d_qc"], log["label_qc"], log["formula_qc"] = pg, p2, lg, fq
    log["labels"] = [{k: v for k, v in l.items() if k not in ("anchor", "avoid")} for l in lays]
    why = list(pg["why"]) + list(p2["why"]) + list(lg["why"]) + list(fq["why"])
    if why or plan_only:
        log["qa"] = {"pass": not why and not plan_only, "why": why, "stage": "plan"}
        log["steps"]["render"] = {"ok": False, "skipped": "plan gates failed" if why else "--plan-only"}
        (work / "story_log.json").write_text(json.dumps(log, indent=1, default=str))
        return log
    frames_dir = work / "frames"
    if frames_dir.exists() and not resume:
        shutil.rmtree(frames_dir)
    have = {p.name for p in frames_dir.glob("*.jpg")} if frames_dir.exists() else set()
    keep = sorted({int(round((b["t"][0] + (b["t"][1] - b["t"][0]) * 0.6) * fps)) for b in story["beats"]}
                  | {0, plan["n"] - 1} | {min(plan["n"] - 1, int(round(t * fps))) for t in (0.3, 0.5, 0.7)})
    keep = [min(plan["n"] - 1, k) for k in keep]
    need = {f"{i + 1:04d}.jpg" for i in range(plan["n"])}
    only = None
    if resume and need <= have:
        only = []                                   # every frame already rendered
    elif frame_range:
        only = range(int(frame_range[0]), min(plan["n"], int(frame_range[1])))
    try:
        if only == []:
            r = {"ok": True, "frames": 0, "wall_s": 0.0, "s_per_frame": None, "aa": {}, "real_f0_diff": None,
                 "resumed": True}
        else:
            r = render_frames(scene, style, plan, frames_dir, ss=ss, line_scale=line_scale, pings=story.get("pings"),
                              probe=set(keep), opening_real=story.get("opening_real"), only=only)
    except Exception as exc:  # surfaced to the loop as a render failure (needs_human)
        r = {"ok": False, "rc": 1, "errs": [repr(exc)[:200]]}
    log["steps"]["render"] = r
    missing = sorted(need - {p.name for p in frames_dir.glob("*.jpg")})
    if r["ok"] and missing:
        log["qa"] = {"pass": False, "why": [], "stage": "render-partial",
                     "missing": len(missing), "next": missing[0]}
        (work / "story_log.json").write_text(json.dumps(log, indent=1, default=str))
        return log
    if not r["ok"]:
        log["qa"] = {"pass": False, "why": [f"render failed rc={r.get('rc')}: {'; '.join(r.get('errs', []))[:200]}"],
                     "stage": "render"}
        (work / "story_log.json").write_text(json.dumps(log, indent=1, default=str))
        return log
    from flat2d.formula import frame_change_gate, glow_gate
    gg = glow_gate(story, scene, plan, frames_dir, width, height)   # principle glow visible (rendered frames)
    fcg = frame_change_gate(plan, frames_dir)                        # no sudden peel / re-cover / loop wrap
    gg["why"] = gg["why"] + fcg["why"]
    gg["frame_change"] = fcg["rows"]
    log["glow_qc"] = gg
    au = story.get("audio") or {}
    from flat2d.sound import bed_envelopes, default_beds
    beds = bed_envelopes(default_beds(story, scene), plan)        # state-driven beds (gurgle / whistle / suction)
    audio = mix(plan["duration_s"], sfx_events(story), work / "mix.wav", au.get("drone"), float(au.get("lufs", -14.0)),
                beds=beds, fps=fps)
    log["audio"] = audio
    from flat2d.formula import gate as _fg2, load_formula as _lf2
    from overlay_qc.richness import gate as _rich_gate, measure as _rich
    rg_cfg = _fg2(_lf2(), "audio_richness")
    if rg_cfg:                                                       # layered + full to the end (no thin tail)
        rich = _rich(work / "mix.wav")
        log["audio_richness"] = {k: v for k, v in rich.items() if k != "bands_per_window"}
        gg["why"] = gg["why"] + _rich_gate(rich, rg_cfg)
    mp4 = Path(out_dir) / f"{tag}.mp4"
    comp = compose(frames_dir, plan, lays, recs, work / "mix.wav", mp4, style["ground"], oc,
                   crf=17 if final else 20, preset="slow" if final else "veryfast",
                   keep_frames=keep if keep_png else None, frames_out=Path(out_dir) / f"{tag}_frames",
                   bg_tol=bg_tolerance(style))
    fg = QC.frame_gates(comp["stats"], plan, qcc)
    from flat2d.formula import gate as _fgate, load_formula
    seam_max = float(_fgate(load_formula(), "loop").get("loop_seam_max", 99))
    if fg.get("loop_seam") is not None and fg["loop_seam"] > seam_max:
        fg["ok"] = False
        fg["why"].append(f"qc: episode formula loop seam diff {fg['loop_seam']:.2f} > {seam_max:.2f}")
    ag = QC.audio_gates(audio, qcc)
    eg = QC.encode_gates(comp["probe"], qcc)
    aa_vals = list((r.get("aa") or {}).values())
    a2 = {"ok": True, "why": [], "aa_ratio": aa_vals}
    if aa_vals and min(aa_vals) < 0.18:
        a2 = {"ok": False, "why": [f"qc: episode aliasing edge aa ratio {min(aa_vals):.3f} < 0.18"], "aa_ratio": aa_vals}
    if r.get("real_f0_diff") is not None:
        a2["real_f0_diff"] = r["real_f0_diff"]
        if r["real_f0_diff"] < 12.0:   # frame 0 must visibly be the photo, not the 2D state
            a2["ok"] = False
            a2["why"].append(f"qc: beat 0 {story['beats'][0]['id']} opening real not visible at frame 0 diff {r['real_f0_diff']:.1f} < 12.0")
    log["frame_qc"], log["audio_qc"], log["encode_qc"], log["aa_qc"] = fg, ag, eg, a2
    log["probe"] = comp["probe"]
    log["mp4"] = str(mp4)
    log["frames_png"] = sorted(str(p) for p in (Path(out_dir) / f"{tag}_frames").glob("*.png"))
    (work / "frame_stats.json").write_text(json.dumps(comp["stats"]))
    why = fg["why"] + ag["why"] + eg["why"] + a2["why"] + gg["why"]
    log["qa"] = {"pass": not why, "why": why, "stage": "frames"}
    log["metrics"] = {
        "story_fill_min": min(v["fill_min"] for v in pg["beats"].values()),
        "story_jolts": len(fg["jolts"]), "story_frozen_max_s": fg["frozen_max_s"],
        "story_loop_seam": fg["loop_seam"], "story_lufs": audio.get("lufs"),
        "story_bg_missing_frames": fg["bg_missing_frames"], "aa_min": min(aa_vals) if aa_vals else None,
        "render_s_per_frame": r.get("s_per_frame"),
    }
    (work / "story_log.json").write_text(json.dumps(log, indent=1, default=str))
    return log
