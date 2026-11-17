#!/usr/bin/env python3
"""Render one story.json through the 4 modules (spec 2026-11-17).

    python3 tools/story_episode.py stories/hs_101_ceiling_fan.json --width 540 --plan-only
    python3 tools/story_episode.py stories/hs_101_ceiling_fan.json --width 540

  1. Asset Normalizer  (explainer.asset_normalizer) -> parts_index.json
  2. Camera & Explode  (explainer.camera)           -> plan.json (per-frame poses)
     plan + label gates run HERE, before any render (cheap self-fix)
  3. Three.js render   (shotlib/templates/explainer.js via runner.mjs)
  4. Overlay & audio   (overlay_qc.labels / audio / compose)
  5. Frame/audio/encode gates (overlay_qc.qc)

run_story() returns a log whose ``qa`` = {pass, why} is what
tools/finish_episode.py's self-fix loop classifies. Overrides (from
episode_fix_rules.FixState) arrive as {beat_id|"episode": {param: value}}.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from explainer.asset_normalizer import index_for_story  # noqa: E402
from explainer.camera import plan_story, project  # noqa: E402
from overlay_qc import labels as LB  # noqa: E402
from overlay_qc import qc as QC  # noqa: E402
from overlay_qc.audio import mix  # noqa: E402
from overlay_qc.compose import compose  # noqa: E402
from overlay_qc.config import OverlayConfig, QCConfig  # noqa: E402

STORY_FORMAT = "hs_story_v1"

# FixState param -> where it lands in the story (beat.params key / episode key)
BEAT_PARAM = {
    "story_fill_aim": "fill_aim", "story_target_lift": "target_lift", "story_burst_s": "burst_s",
    "story_creep_zoom": "creep_zoom", "story_creep_orbit": "creep_orbit",
    "story_ease_smooth": "ease_smooth", "label_slot": "label_slot", "label_lead_s": "label_lead_s",
    "plate_pad_scale": "plate_pad_scale", "story_bottom_margin": "bottom_margin",
    # 2D mode (flat2d)
    "story2d_flow_speed": "flow_speed", "story2d_line_scale": "line_scale", "story2d_supersample": "supersample",
    "story2d_snap_attack_s": "snap_attack_s",
}


def is_story(d: dict) -> bool:
    return isinstance(d, dict) and d.get("format") == STORY_FORMAT


def load_story(path: Path) -> dict:
    s = json.loads(Path(path).read_text())
    if not is_story(s):
        raise ValueError(f"{path}: not a {STORY_FORMAT} story")
    for k in ("id", "asset", "beats"):
        if k not in s:
            raise ValueError(f"{path}: missing {k}")
    lic = (s["asset"].get("license") or {}).get("license", "")
    if lic not in ("CC0", "CC0-1.0", "CC-BY", "CC-BY-4.0", "CC-BY-3.0", "Public Domain"):
        raise ValueError(f"{path}: asset license {lic!r} is not CC0/CC-BY")
    for k in ("en", "hi", "es", "pt"):
        if k not in (s.get("localization") or {}):
            raise ValueError(f"{path}: localization.{k} missing (title/description en/hi/es/pt)")
    return s


def apply_overrides(story: dict, overrides: dict | None) -> dict:
    s = copy.deepcopy(story)
    ov = overrides or {}
    for b in s["beats"]:
        for key in (b["id"], "episode"):
            for param, v in (ov.get(key) or {}).items():
                if param in BEAT_PARAM:
                    b.setdefault("params", {})[BEAT_PARAM[param]] = v
        if (b.get("params") or {}).get("ease_smooth", 0) >= 1:
            b.setdefault("camera", {})["ease"] = "smootherstep"
    return s


def build_labels(story, plan, index, W, H, cfg: OverlayConfig):
    """Label tracks: one per beat label + the hook sentence (title)."""
    frames = plan["frames"]
    fps, n = plan["fps"], len(frames)
    aspect = W / H
    out, anchors = [], {}
    hook = story.get("hook")
    if hook and hook.get("text"):
        out.append({"id": "hook", "text": hook["text"], "t0": float(hook["t"][0]), "t1": float(hook["t"][1]),
                    "title": True, "slot": 0, "slots": [(0.5, 0.10)]})
    for bi, b in enumerate(story["beats"]):
        lab = b.get("label")
        if not lab:
            continue
        pr = b.get("params") or {}
        burst = float(pr.get("burst_s", (story.get("camera") or {}).get("burst_s", 0.7)))
        lead = float(pr.get("label_lead_s", 0.0))
        t0 = b["t"][0] + max(0.15, burst * 0.6 - lead)
        t1 = b["t"][1] - 0.12
        part = lab["target"]
        c = index["parts"][part]["centre"]
        a = lab.get("anchor") or [0, 0, 0]
        trk, avoid = [None] * n, [None] * n
        for f in frames:
            if not (t0 <= f["t"] < t1):
                continue
            off = f["parts"][part]["off"]
            p = [c[0] + a[0] + off[0], c[1] + a[1] + off[1], c[2] + a[2] + off[2]]
            s, z = project([p], f["cam"]["eye"], f["cam"]["target"], f["cam"]["fov"], aspect)
            if z[0] > 0:
                trk[f["i"]] = (float(s[0][0] * W), float(s[0][1] * H))
            fb = f.get("focus_box")
            if fb:
                avoid[f["i"]] = [fb[0] * W, fb[1] * H, fb[2] * W, fb[3] * H]
        lid = f"b{bi}_{b['id']}"
        anchors[lid] = trk
        slot = pr.get("label_slot")
        out.append({"id": lid, "text": lab["text"], "t0": t0, "t1": t1, "anchor": trk, "avoid": avoid,
                    "slot": None if slot is None or slot < 0 else int(slot),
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
        lay = LB.layout(lab, W, H, c2, fps, reserved=res if not lab.get("title") else ())
        lays.append(lay)
        if lab.get("title"):
            reserved.append((lay["box"], lab["t0"], lab["t1"]))
    recs = LB.frame_records(lays, n, fps, W, H, cfg, anchors)
    return lays, recs


def sfx_events(story):
    ev = []
    for b in story["beats"]:
        ev.extend(b.get("sfx") or [])
    return sorted(ev, key=lambda e: e["t"])


def render_frames(story, index, plan_path: Path, frames_dir: Path, W, H, fps, threads_cpus="0-2") -> dict:
    if frames_dir.exists():
        shutil.rmtree(frames_dir)  # no stale frames from a previous iteration
    frames_dir.mkdir(parents=True)
    job = [{"template": "explainer", "width": W, "height": H, "fps": fps,
            "seconds": float(story.get("duration_s") or story["beats"][-1]["t"][1]),
            "out": str(frames_dir), "quality": 0.92, "version": int(time.time()),
            "params": {"model": story["asset"]["path"], "index": index,
                       "plan_url": "/project/" + str(plan_path.resolve().relative_to(ROOT)),
                       "bg": story.get("background", "#F4EFE4"), "inserts": story.get("inserts") or [],
                       "stage": {"bloom": False, "shadows": False, "exposure": story.get("exposure", 0.95)}}}]
    jobs = frames_dir.parent / "jobs.json"
    jobs.write_text(json.dumps(job))
    cmd = ["nice", "-n", "19"]
    if shutil.which("taskset") and threads_cpus:
        cmd += ["taskset", "-c", threads_cpus]
    cmd += ["node", str(ROOT / "shotlib" / "runner.mjs"), str(jobs)]
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT / "shotlib"),
                       env={**os.environ, "RZ_GATED": os.environ.get("RZ_GATED", "1")})
    lines = [json.loads(x) for x in p.stdout.splitlines() if x.strip().startswith("{")]
    info = next((x for x in lines if "out" in x), {})
    return {"ok": p.returncode == 0 and info.get("ok", False), "rc": p.returncode, "wall_s": round(time.time() - t0, 1),
            "s_per_frame": info.get("s_per_frame"), "errs": (info.get("errs") or [])[:5],
            "stderr": (p.stderr or "")[-600:]}


def run_story(story_path: Path, out_dir: Path, width=540, height=960, overrides=None, plan_only=False,
              tag=None, keep_png=True, final=False) -> dict:
    story = apply_overrides(load_story(story_path), overrides)
    if story.get("mode") == "2d":
        from tools.story_2d import run_story_2d
        return run_story_2d(story, story_path, out_dir, width, height, plan_only=plan_only, tag=tag,
                            keep_png=keep_png, final=final)
    fps = int(story.get("fps", 30))
    tag = tag or f"{story['id']}_{width}"
    work = Path(out_dir) / f"{tag}_work"
    work.mkdir(parents=True, exist_ok=True)
    qcc = QCConfig(size=tuple(story.get("size", (1080, 1920))) if final else None)
    oc = OverlayConfig()
    log = {"story": str(story_path), "id": story["id"], "size": f"{width}x{height}", "fps": fps,
           "overrides": overrides or {}, "credits": story.get("credits") or [],
           "license": story["asset"].get("license"), "steps": {}}
    index = index_for_story(story)
    (work / "parts_index.json").write_text(json.dumps(index, indent=1))
    plan = plan_story(story, index, width, height, fps)
    plan_path = work / "plan.json"
    plan_path.write_text(json.dumps(plan))
    pg = QC.plan_gates(plan, qcc, oc)
    lays, recs = build_labels(story, plan, index, width, height, oc)
    lg = QC.label_gates(lays, recs, plan, width, height, qcc, oc)
    log["plan_qc"], log["label_qc"] = pg, lg
    log["labels"] = [{k: v for k, v in l.items() if k not in ("anchor", "avoid")} for l in lays]
    why = list(pg["why"]) + list(lg["why"])
    if why or plan_only:
        log["qa"] = {"pass": not why and not plan_only, "why": why, "stage": "plan"}
        log["steps"]["render"] = {"ok": False, "skipped": "plan gates failed" if why else "--plan-only"}
        (work / "story_log.json").write_text(json.dumps(log, indent=1, default=str))
        return log
    frames_dir = work / "frames"
    r = render_frames(story, index, plan_path, frames_dir, width, height, fps)
    log["steps"]["render"] = r
    if not r["ok"]:
        log["qa"] = {"pass": False, "why": [f"render failed rc={r['rc']}: {'; '.join(r['errs'])[:200]}"], "stage": "render"}
        (work / "story_log.json").write_text(json.dumps(log, indent=1, default=str))
        return log
    au = story.get("audio") or {}
    audio = mix(plan["duration_s"], sfx_events(story), work / "mix.wav", au.get("drone"), float(au.get("lufs", -14.0)))
    log["audio"] = audio
    keep = []
    for b in story["beats"]:
        keep.append(int(round((b["t"][0] + (b["t"][1] - b["t"][0]) * 0.6) * fps)))
    keep = sorted({min(plan["n"] - 1, k) for k in keep} | {0, plan["n"] - 1})
    mp4 = Path(out_dir) / f"{tag}.mp4"
    comp = compose(frames_dir, plan, lays, recs, work / "mix.wav", mp4, story.get("background", "#F4EFE4"), oc,
                   crf=17 if final else 20, preset="slow" if final else "veryfast",
                   keep_frames=keep if keep_png else None, frames_out=Path(out_dir) / f"{tag}_frames")
    fg = QC.frame_gates(comp["stats"], plan, qcc)
    ag = QC.audio_gates(audio, qcc)
    eg = QC.encode_gates(comp["probe"], qcc)
    log["frame_qc"], log["audio_qc"], log["encode_qc"] = fg, ag, eg
    log["probe"] = comp["probe"]
    log["mp4"] = str(mp4)
    log["frames_png"] = sorted(str(p) for p in (Path(out_dir) / f"{tag}_frames").glob("*.png"))
    (work / "frame_stats.json").write_text(json.dumps(comp["stats"]))
    why = fg["why"] + ag["why"] + eg["why"]
    log["qa"] = {"pass": not why, "why": why, "stage": "frames"}
    log["metrics"] = {
        "story_fill_min": min(v["fill_min"] for v in pg["beats"].values()),
        "story_jolts": len(fg["jolts"]), "story_frozen_max_s": fg["frozen_max_s"],
        "story_loop_seam": fg["loop_seam"], "story_lufs": audio.get("lufs"),
        "story_bg_missing_frames": fg["bg_missing_frames"],
    }
    (work / "story_log.json").write_text(json.dumps(log, indent=1, default=str))
    return log


def cleanup_frames(out_dir: Path):
    """Delete bulky per-frame JPEGs (keeps mp4, PNG samples, logs)."""
    for d in Path(out_dir).glob("*_work/frames"):
        shutil.rmtree(d, ignore_errors=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("story", type=Path)
    ap.add_argument("--width", type=int, default=540)
    ap.add_argument("--plan-only", action="store_true")
    ap.add_argument("--keep-frames", action="store_true", help="keep rendered JPEG frames")
    a = ap.parse_args(argv)
    st = load_story(a.story)
    W = a.width
    H = int(round(W * 16 / 9))
    out = ROOT / "out" / st["id"]
    log = run_story(a.story, out, W, H, plan_only=a.plan_only)
    if not a.keep_frames:
        cleanup_frames(out)
    print(json.dumps({"pass": log["qa"]["pass"], "why": log["qa"]["why"], "mp4": log.get("mp4")}, indent=1))
    return 0 if (log["qa"]["pass"] or (a.plan_only and not log["qa"]["why"])) else 1


if __name__ == "__main__":
    raise SystemExit(main())
