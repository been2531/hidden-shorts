#!/usr/bin/env python3
"""One entrypoint for Hidden Systems episode finish.

    python3 tools/finish_episode.py hs_021 --dry-run
    python3 tools/finish_episode.py hs_021 --dry-run --skip-render --preview

Runs, in order (self-improving, Fitness Studio pattern):
  1. 540x960 preview render (produce; unchanged shots are cache hits)
  2. gates: pre/post render, frame strip, video review, rising QA bar
     (tools/rising_bar.py), ground truth (tools/ground_truth.py: likeness vs
     reference photos, pacing vs the V7-KnUtGAa4 reference short)
  3. each failing check carries a fix id + clamped param delta
     (tools/episode_fix_rules.py); apply_rules() steps only the failed shots'
     params and re-renders the preview, up to --max-iter (3). Root-cause guard:
     a fix that does not move its metric, a repeated param set, or clamped/
     no-rule checks stop the loop. Every step is logged to <out>/fixes.json.
  4. preview PASS -> one final 1080x1920 render with the winning params
  5. if everything passed: private/scheduled Hidden Systems upload
  6. Telegram: ✅ on PASS. AI is woken (Telegram 🙋 --immediate + one
     ai_queue item, step finish_qc_review) only for checks with no rule or an
     exhausted/stopped loop.

--dry-run never uploads and never sends Telegram. It still evaluates gates
and prints a PASS/FAIL summary. --no-upload / --no-telegram stop just before
those steps on a real render.

By default the script detaches immediately (start_new_session, nice 19) and
waits in the box load gate (<ROUTINIZER>/rz_loadgate.py, read-only, env ROUTINIZER or ~/routinizer)
before every render. It writes a running log plus finish_episode_report.json
on exit so it can run unattended.
Use --foreground to stay attached. Exit 0 on PASS, 1 on FAIL (child process).
The parent prints pid, log path, and report path, then exits 0.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from amp import storyboard as sblib
from amp.qa import write_root_cause
from amp.run import produce
from tools.video_review import write_review

from tools.episode_fix_rules import FixState, classify, needs_human
from tools import rising_bar
from tools import ground_truth

NOTIFY = Path(os.environ.get("RZ_NOTIFY_TELEGRAM") or (Path.home() / "routinizer" / "notify_telegram.py"))
AIQ = Path(os.environ.get("RZ_AI_QUEUE") or (Path.home() / "routinizer" / "ai_queue" / "hidden_systems.jsonl"))
ROUTINIZER = Path(os.environ.get("ROUTINIZER") or (Path.home() / "routinizer"))
FACT_PLACEHOLDER = "__SOURCED_FACT_REQUIRED__"
DEFAULT_PUBLISH_AT = "2026-11-16T19:00"
BOT_NAME = "Hidden Systems"


def resolve_storyboard(ep: str) -> Path:
    raw = ep.strip()
    if raw.endswith(".json"):
        p = Path(raw)
        if not p.is_absolute():
            p = (ROOT / p) if (ROOT / p).is_file() else Path(raw)
        if p.is_file():
            return p
    name = Path(raw).name
    cands = []
    for d in (ROOT / "stories",):  # story.json specs (hs_story_v1) win over legacy storyboards
        if (d / f"{name}.json").is_file():
            return d / f"{name}.json"
        hits = sorted(d.glob(f"{name}_*.json"))
        if hits:
            return hits[0]
    direct = ROOT / "storyboards" / f"{name}.json"
    if direct.is_file():
        cands.append(direct)
    cands.extend(sorted((ROOT / "storyboards").glob(f"{name}_*.json")))
    cands = [p for p in cands if p.is_file() and not p.name.startswith("_")]
    if not cands:
        raise SystemExit(f"FAIL: no storyboard for {ep!r}")
    return cands[0]


def episode_out_dir(sb: dict) -> Path:
    return ROOT / "out" / sb["id"]


def publish_meta_path(ep_id: str) -> Path | None:
    prefix = ep_id.split("_")[0] + "_" + ep_id.split("_")[1] if ep_id.count("_") >= 1 else ep_id
    # hs_021_ebike_battery -> hs_021
    short = "_".join(ep_id.split("_")[:2]) if ep_id.startswith("hs_") else ep_id
    for name in (f"{short}.json", f"{ep_id}.json"):
        p = ROOT / "publish" / name
        if p.is_file():
            return p
    return None


def load_existing_log(out_dir: Path, preview: bool) -> tuple[dict | None, Path | None]:
    """Return (log, mp4) for the newest finished render in out_dir."""
    cands = []
    if preview:
        cands.extend(sorted(out_dir.glob("preview_*_log.json"), key=lambda p: p.stat().st_mtime, reverse=True))
    cands.extend(sorted(out_dir.glob("render_log.json"), key=lambda p: p.stat().st_mtime, reverse=True))
    cands.extend(sorted(out_dir.glob("*_work/render_log.json"), key=lambda p: p.stat().st_mtime, reverse=True))
    seen = set()
    for path in cands:
        if path in seen:
            continue
        seen.add(path)
        try:
            log = json.loads(path.read_text())
        except Exception:
            continue
        mp4 = None
        if log.get("mp4") and Path(log["mp4"]).is_file():
            mp4 = Path(log["mp4"])
        elif log.get("src") and Path(log["src"]).is_file():
            mp4 = Path(log["src"])
        else:
            sid = path.parent.name.replace("_work", "")
            guess = path.parent / f"{(log.get('qa') or {}).get('id') or ''}"
            for g in (
                path.parent / f"{path.parent.name.replace('_work', '')}.mp4" if path.parent.name.endswith("_work") else None,
                out_dir / "preview_hs_021_540.mp4",
                out_dir / f"{path.parent.name}.mp4",
            ):
                if g and g.is_file():
                    mp4 = g
                    break
            work_mp4 = list(path.parent.glob("*.mp4"))
            if work_mp4 and mp4 is None:
                mp4 = max(work_mp4, key=lambda p: p.stat().st_mtime)
        if mp4:
            return log, mp4
    return None, None


def apply_preview_size(sb: dict, width: int, height: int, fps: int) -> dict:
    sb = json.loads(json.dumps(sb))
    sb["shot_defaults"] = {
        **sb.get("shot_defaults", {}),
        "width": width, "height": height, "fps": fps,
    }
    for sc in sb.get("scenes") or []:
        vis = sc.get("visual") or {}
        if vis.get("type") == "shot":
            vis["width"] = width
            vis["height"] = height
            vis["fps"] = fps
    sb["encode"] = {**sb.get("encode", {}), "crf": 20, "preset": "veryfast"}
    return sb


def run_render(sb_path: Path, sb: dict, mp4_path: Path, width: int, height: int, fps: int) -> dict:
    sb = apply_preview_size(sb, width, height, fps)
    mp4_path.parent.mkdir(parents=True, exist_ok=True)
    out_dir = mp4_path.parent / f"{mp4_path.stem}_work"
    dmin, dmax = (sb.get("duration_range") or [38, 40])[:2]
    log = produce(str(sb_path), sb, out_dir, dmin, dmax, verbose=False)
    src = out_dir / f"{sb['id']}.mp4"
    if src.is_file():
        shutil.copy2(src, mp4_path)
        log["mp4"] = str(mp4_path)
        log["src"] = str(src)
    summary = {
        "mp4": str(mp4_path),
        "src": str(src),
        "duration_s": log.get("total"),
        "qa": log.get("qa"),
        "prerender": log.get("prerender"),
        "postrender": log.get("postrender"),
        "publish_status": log.get("publish_status"),
        "alert": log.get("alert"),
        "video_review": log.get("video_review"),
        "blender_hook": log.get("blender_hook"),
        "steps": log.get("steps"),
        "spans": log.get("spans"),
        "root_cause": log.get("root_cause"),
        "render_attempts": log.get("render_attempts"),
    }
    (mp4_path.parent / f"{mp4_path.stem}_log.json").write_text(
        json.dumps(summary, indent=1, default=str)
    )
    return log


def strip_path_from(log: dict, work_dir: Path | None) -> Path | None:
    encoded = ((log.get("qa") or {}).get("encoded_motion") or log.get("encoded_motion") or {})
    raw = encoded.get("strip")
    if raw and Path(raw).is_file() and Path(raw).stat().st_size > 0:
        return Path(raw)
    if work_dir:
        for p in (
            work_dir / "scrub_strip.jpg",
            work_dir / f"{work_dir.name.replace('_work', '')}_encoded_motion" / "scrub_strip.jpg",
        ):
            if p.is_file() and p.stat().st_size > 0:
                return p
        hits = list(work_dir.rglob("scrub_strip.jpg"))
        if hits:
            return max(hits, key=lambda p: p.stat().st_mtime)
    return None


def gates_ok(log: dict) -> tuple[bool, list[str]]:
    why = []
    pre = log.get("prerender") or {}
    if pre and pre.get("ok") is False:
        why.extend(f"prerender: {w}" for w in (pre.get("why") or ["failed"]))
    post = log.get("postrender") or {}
    if post and post.get("ok") is False:
        why.extend(f"postrender: {w}" for w in (post.get("why") or ["failed"]))
    qa = log.get("qa") or {}
    if qa and qa.get("pass") is False:
        extra = list(qa.get("why") or [])
        extra += list(((qa.get("encoded_motion") or {}).get("why") or []))
        if extra:
            why.extend(f"qa: {w}" for w in extra)
        else:
            failed = [k for k, v in (qa.get("checks") or {}).items() if v is False]
            if failed:
                why.append("qa checks failed: " + ", ".join(failed))
            else:
                why.append("qa failed")
    return (not why), why


def telegram_result_text(passed: bool, why: list[str], uploaded: bool, dry_run: bool) -> str:
    if passed and uploaded:
        return "영상 검사가 통과했고 예약 업로드까지 마쳤습니다."
    if passed and dry_run:
        return "영상 검사가 통과했습니다. 지금은 시험 실행이라 올리지 않았습니다."
    if passed:
        return "영상 검사가 통과했습니다."
    head = (why[0] if why else "영상 검사가 실패했습니다.").split(": ", 1)[-1]
    # keep it short and path-free
    head = head.replace("/workspace", "").strip()
    if len(head) > 120:
        head = head[:117] + "..."
    return f"영상 검사가 실패했습니다. {head}"


def notify_telegram(passed: bool, ep_id: str, why: list[str], uploaded: bool, dry_run: bool,
                    wake_ai: bool = False) -> dict:
    status = "✅" if passed else ("🙋" if wake_ai else "❌")
    title = f"{ep_id} 마무리 완료" if passed else (f"{ep_id} 결정 필요" if wake_ai else f"{ep_id} 마무리 실패")
    result = telegram_result_text(passed, why, uploaded, dry_run)
    cmd = [
        sys.executable, str(NOTIFY),
        "--status", status,
        "--title", title,
        "--bot", BOT_NAME,
        "--task", ep_id,
        "--result", result,
    ]
    if wake_ai:
        cmd.append("--immediate")  # wake AI only for no-rule / exhausted loops
    info = {"cmd": cmd[1:], "status": status, "title": title, "result": result, "sent": False}
    if dry_run or not NOTIFY.is_file():
        info["skipped"] = "dry-run" if dry_run else "notifier missing"
        return info
    proc = subprocess.run(cmd, capture_output=True, text=True)
    info["sent"] = proc.returncode == 0
    info["returncode"] = proc.returncode
    return info


def run_upload(meta: Path, mp4: Path, publish_at: str, dry_run: bool) -> dict:
    cmd = [
        sys.executable, str(ROOT / "tools" / "youtube_upload.py"),
        str(meta),
        "--publish-at-kst", publish_at,
        "--dry-run" if dry_run else "--confirm-upload",
    ]
    # Local Hidden Systems validator. Do not hand a dry-run to Routinizer
    # (that writes publish/*.unified.json and needs a QC summary we may not have).
    env = dict(**{k: v for k, v in __import__("os").environ.items()})
    env["RZ_LEGACY_UPLOAD"] = "1"
    info = {"cmd": cmd[1:], "returncode": None, "ok": False}
    if dry_run:
        # Preview (540x960) cannot pass the 1080x1920 upload validator.
        try:
            import subprocess as sp
            probe = sp.run(
                ["ffprobe", "-v", "error", "-select_streams", "v:0",
                 "-show_entries", "stream=width,height", "-of", "csv=p=0", str(mp4)],
                capture_output=True, text=True, check=False,
            )
            wh = (probe.stdout or "").strip()
            info["resolution"] = wh
            if wh and wh != "1080,1920":
                info["ok"] = False
                info["skipped"] = f"dry-run upload skipped: file is {wh}, Hidden Systems needs 1080x1920"
                return info
        except Exception as e:
            info["probe_error"] = str(e)
        proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
        info["returncode"] = proc.returncode
        info["ok"] = proc.returncode == 0
        tail = "\n".join((proc.stdout or "").splitlines()[-8:])
        info["output_tail"] = tail
        return info
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
    info["returncode"] = proc.returncode
    info["ok"] = proc.returncode == 0
    info["output_tail"] = "\n".join((proc.stdout or "").splitlines()[-8:])
    return info


def summarize(passed: bool, steps: dict, why: list[str]) -> str:
    lines = ["PASS" if passed else "FAIL"]
    for name, row in steps.items():
        mark = "ok" if row.get("ok") else ("skipped" if row.get("skipped") else "FAIL")
        extra = row.get("detail") or row.get("skipped") or ""
        lines.append(f"  {name}: {mark}" + (f" ({extra})" if extra else ""))
    if why:
        lines.append("why:")
        for w in why[:12]:
            lines.append(f"  - {w}")
    return "\n".join(lines)


def write_finish_report(out_dir: Path, report: dict) -> Path:
    dest = out_dir / "finish_episode_report.json"
    dest.write_text(json.dumps(report, indent=2, default=str))
    return dest


def shot_labels(sb: dict) -> list[str]:
    return [((sc.get("visual") or {}).get("label")) for sc in sb.get("scenes") or []
            if (sc.get("visual") or {}).get("label")]


def unfilled_facts(sb: dict) -> list[str]:
    """Paths of sourced-fact placeholders (variant specs) that must be filled before render."""
    hits = []

    def walk(o, path):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, f"{path}.{k}" if path else k)
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, f"{path}[{i}]")
        elif isinstance(o, str) and FACT_PLACEHOLDER in o:
            hits.append(path)

    walk(sb, "")
    return hits


def be_nice():
    try:
        os.nice(max(0, 19 - os.nice(0)))
    except OSError:
        pass


def load_gate(args, what: str, log=print) -> dict:
    """Wait in the shared box load gate (read-only import; never edits Routinizer)."""
    if getattr(args, "no_gate", False):
        return {"skipped": "--no-gate"}
    try:
        if str(ROUTINIZER) not in sys.path:
            sys.path.insert(0, str(ROUTINIZER))
        import rz_loadgate as g
    except ImportError:
        return {"skipped": "rz_loadgate not found"}
    ok, why = g.check()
    if not ok and getattr(args, "no_wait", False):
        raise RuntimeError(f"box busy ({why}): not queued before {what} (--no-wait)")
    if not ok:
        log(f"box busy ({why}): waiting before {what}", flush=True)
        ok, why = g.wait(timeout=args.gate_timeout, poll=60)
        if not ok:
            raise RuntimeError(f"load gate timeout before {what}: {why}")
    os.environ["RZ_GATED"] = "1"  # children (node/ffmpeg) inherit it
    return {"ok": True, "why": why}


def enqueue_ai(ep_short: str, ep_id: str, checks: list[dict], state, report_path: Path,
               aiq: Path = AIQ) -> str | None:
    """One pending Hidden Systems QC-review item per distinct failure set."""
    import hashlib
    names = sorted(c["name"] for c in checks)
    iid = f"hidden:{ep_short}:finish_qc:{hashlib.sha1(json.dumps(names).encode()).hexdigest()[:10]}"
    have = set()
    if aiq.is_file():
        for line in aiq.read_text().splitlines():
            try:
                have.add(json.loads(line).get("id"))
            except ValueError:
                pass
    if iid in have:
        return iid
    item = {
        "id": iid, "bot": "hidden_systems", "channel": "hidden", "topic_id": ep_short,
        "step": "finish_qc_review", "needs": names,
        "why": {c["name"]: {"why": c["why"], "metric": c.get("metric"), "rule": c.get("fix")} for c in checks},
        "rules_tried": state.fixes if state else [],
        "stop_reason": state.stop_reason if state else None,
        "needs_human": state.needs_human if state else needs_human(checks),
        "paths": {"report": str(report_path), "fixes": str(report_path.parent / "fixes.json")},
        "brief": (f"{ep_id}: finish QC failed after rule fixes ({', '.join(names)}). Fix the engine/storyboard "
                  f"at the root, then re-run: python3 tools/finish_episode.py {ep_short} --no-upload"),
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "done_marker": f"finish_episode_report.json passed in {report_path.parent}", "status": "pending",
    }
    aiq.parent.mkdir(parents=True, exist_ok=True)
    with open(aiq, "a", encoding="utf-8") as f:
        f.write(json.dumps(item, ensure_ascii=False) + "\n")
    return iid


def resolve_ai(ep_short: str, aiq: Path = AIQ) -> list[str]:
    if not aiq.is_file():
        return []
    lines, done = aiq.read_text().splitlines(), []
    for i, line in enumerate(lines):
        try:
            it = json.loads(line)
        except ValueError:
            continue
        if it.get("topic_id") == ep_short and it.get("step") == "finish_qc_review" and it.get("status") == "pending":
            it.update({"status": "done", "done_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                       "resolution": "auto: finish_episode PASS"})
            lines[i] = json.dumps(it, ensure_ascii=False)
            done.append(it["id"])
    if done:
        tmp = aiq.with_suffix(".jsonl.tmp")
        tmp.write_text("\n".join(lines) + "\n")
        os.replace(tmp, aiq)
    return done


def shot_angles(log: dict) -> dict:
    """shot label -> camera angle from the encoded-motion QA (angle blocks)."""
    em = ((log or {}).get("qa") or {}).get("encoded_motion") or {}
    return {r["label"]: r.get("angle") for r in (em.get("shots") or []) if isinstance(r, dict) and r.get("label")}


class _Retired(Exception):
    pass


def truth_scores(sb_path: Path, sb: dict, log: dict, mp4: Path | None, out_dir: Path, args, it: int, th=None) -> dict:
    """Ground truth: pacing vs reference short (+ likeness vs reference photos)."""
    res = {"metrics": {}, "why": [], "pacing": None, "likeness": None}
    if getattr(args, "no_truth", False):
        res["skipped"] = "--no-truth"
        return res
    try:
        if not getattr(args, "legacy_camera_gates", False):
            # RETIRED 2026-11-17: the owner's new spec (Snap-Burst + Creep camera)
            # supersedes "one slow push-in per shot / hard cuts only / front
            # default"; the push-in-speed gate and V7-KnUtGAa4 pacing distance
            # would fight it. --legacy-camera-gates re-enables them for the record.
            res["pacing"] = {"retired": True}
            raise _Retired()
        ref = ground_truth.reference_profile()
        if mp4 and Path(mp4).is_file() and log.get("spans"):
            ours = ground_truth.profile_from_spans(mp4, log["spans"])
            pd = ground_truth.pacing_distance(ours, ref)
            # Advisory only: cut count, shot length and coverage are template
            # choices under the owner's fixed story order + safe-area rule.
            res["pacing"] = {"ours": ours, "ref_source": ref.get("source"), "advisory": True, **pd}
            res["advisory_why"] = list(pd.get("why") or [])
            if pd.get("distance") is not None:
                res["metrics"]["pacing_distance"] = pd["distance"]
            res["metrics"].update({"pacing_cut_count": ours.get("cut_count"),
                                   "pacing_mean_shot_s": ours.get("mean_shot_s"),
                                   "pacing_fill_median": ours.get("fill_median")})
            # Hard gate: push-in speed per shot (owner rule). Limit = the stricter
            # of the reference's fastest shot push and the rising bar.
            labels = [str(sp[2]) if len(sp) > 2 else f"shot{i}" for i, sp in enumerate(log["spans"])]
            limit = ground_truth.push_limit(ref)
            bar = (th or {}).get("push_rate_max") or {}
            if bar.get("value") is not None:
                limit = min(limit, float(bar["value"]))
            rates = ours.get("push_rates_s") or []
            pos = [r for r in rates if r is not None and r > 0]
            res["push"] = {"rates_s": dict(zip(labels, rates)), "limit": limit,
                           "ref_max": ground_truth.push_limit(ref), "bar": bar.get("source", "floor")}
            if pos:
                res["metrics"]["push_rate_max"] = round(max(pos), 4)
            res["why"].extend(ground_truth.push_gate(ours, labels, limit))
    except _Retired:
        pass
    except Exception as e:
        res["pacing_error"] = str(e)
    try:
        views = (sb.get("likeness") or {}).get("views") or []
        if views and not getattr(args, "no_likeness_render", False) and not getattr(args, "skip_render", False):
            from tools.likeness_check import render_view_stills
            load_gate(args, "likeness stills")
            stills = render_view_stills(sb, sb_path, [v for v in views if v.get("camera")],
                                        out_dir / "likeness_views" / f"iter{it}")
            lk = ground_truth.likeness_scores(sb, sb_path, {k: str(v) for k, v in stills.items()})
            res["likeness"] = lk
            res["metrics"].update(lk.get("metrics") or {})
            res["why"].extend(lk.get("why") or [])
    except Exception as e:
        res["likeness_error"] = str(e)
    return res


def evaluate(sb_path, sb, log, mp4, out_dir, args, it, th) -> dict:
    ok_g, why_g = gates_ok(log or {})
    truth = truth_scores(sb_path, sb, log or {}, mp4, out_dir, args, it, th)
    metrics = rising_bar.extract_metrics(log or {}, truth.get("metrics"))
    bar_why = rising_bar.gate(metrics, th)  # advisory metrics never produce rows
    why = list(why_g) + list(truth.get("why") or [])
    for w in bar_why:
        if "push-in rate" in w:
            continue  # the per-shot push gate already applied this bar, with shot names
        # Skip a bar row when the fixed gate already reported the same metric.
        if not any(rising_bar.LABEL.get(k, k) in w and rising_bar.LABEL.get(k, k) in g
                   for k in metrics for g in why_g):
            why.append(w)
    advisory = list(truth.get("advisory_why") or [])
    return {"ok": not why, "why": why, "metrics": metrics, "truth": truth, "bar_why": bar_why,
            "advisory": advisory}


def _detach(out_dir: Path, argv, log_path=None) -> int:
    log_path = Path(log_path) if log_path else (out_dir / "finish_episode.log")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    extra = list(argv) if argv is not None else sys.argv[1:]
    cmd = ["nice", "-n", "19", sys.executable, "-u", str(Path(__file__).resolve())] + extra
    env = os.environ.copy()
    env["FINISH_EPISODE_DETACHED"] = "1"
    report_path = out_dir / "finish_episode_report.json"
    with open(log_path, "a") as logf:
        logf.write(f"\n--- detached {time.strftime('%Y-%m-%d %H:%M:%S %Z')} {' '.join(cmd)} ---\n")
        logf.flush()
        proc = subprocess.Popen(
            cmd,
            stdout=logf,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            env=env,
            start_new_session=True,
            cwd=str(ROOT),
        )
    (out_dir / "finish_episode.pid").write_text(str(proc.pid) + "\n")
    print(f"detached pid={proc.pid} log={log_path}")
    print(f"summary={report_path}")
    return 0


def self_fix_loop(args, sb_path, sb, ep_id, short, out_dir, final_mp4, width, height, fps, steps, report):
    """540 preview -> classify -> apply_rules (failed shots only) -> re-render, up to max_iter.
    Final size render only after the preview passes. Returns (log, mp4)."""
    th = rising_bar.thresholds()
    report["_thresholds"] = th
    state = FixState(shot_labels(sb), max_iter=max(0, args.max_iter))
    fixes_path = out_dir / "fixes.json"
    pw, ph = 540, 960
    final_is_preview = (width, height) == (pw, ph)
    preview_mp4 = out_dir / f"preview_{short}_{pw}.mp4"
    iters, log, ev = [], None, None
    loop_allowed = not (args.dry_run or args.no_retry)
    it = 0
    while True:
        cur = state.apply_to(sb)
        gate_info = load_gate(args, f"preview iter {it}")
        t0 = time.time()
        log = run_render(sb_path, cur, preview_mp4, pw, ph, fps)
        ev = evaluate(sb_path, cur, log, preview_mp4, out_dir, args, it, th)
        state.angles = shot_angles(log) or state.angles
        checks = classify(ev["why"])
        row = {"iter": it, "size": f"{pw}x{ph}", "ok": ev["ok"], "wall_s": round(time.time() - t0, 1),
               "rerendered_shots": state.failed_shots() if it else "all (cache hits allowed)",
               "checks": checks, "metrics": ev["metrics"], "gate": gate_info}
        iters.append(row)
        print(f"[self-fix] iter {it}: {'PASS' if ev['ok'] else 'FAIL'} "
              f"{[c['name'] + '->' + str(c['fix']) for c in checks]}", flush=True)
        if ev["ok"] or not loop_allowed:
            if not ev["ok"]:
                state.needs_human = needs_human(checks)
                state.stop_reason = "dry-run (proposed only)" if args.dry_run else "--no-retry"
                state.apply_rules(checks, it + 1, "proposed") if args.dry_run else None
            break
        cont, did = state.step(checks, it + 1)
        state.write(fixes_path, {"episode": ep_id, "iterations": iters})
        if not cont:
            print(f"[self-fix] stop: {state.stop_reason}", flush=True)
            try:
                write_root_cause(out_dir, log.get("qa"), log.get("postrender"), log.get("render_attempts"))
            except Exception as e:
                row["root_cause_error"] = str(e)
            break
        for d in did:
            print(f"[self-fix] {d['rule']}: " + ", ".join(
                f"{c['shot']}.{c['path']} {c['old']}->{c['new']}" for c in d["changes"]), flush=True)
        it += 1
    state.write(fixes_path, {"episode": ep_id, "iterations": iters})
    steps["preview"] = {"ok": bool(ev and ev["ok"]),
                        "detail": f"{len(iters)} iteration(s); {state.stop_reason or 'passed'}"}
    steps["render"] = {"ok": bool(log and (log.get("mp4") or log.get("src")))}
    mp4 = preview_mp4
    if ev and ev["ok"] and not final_is_preview:
        load_gate(args, "final render")
        log = run_render(sb_path, state.apply_to(sb), final_mp4, width, height, fps)
        ev = evaluate(sb_path, state.apply_to(sb), log, final_mp4, out_dir, args, "final", th)
        mp4 = final_mp4
        steps["final_render"] = {"ok": ev["ok"], "detail": f"{width}x{height} with winning params"}
        if not ev["ok"]:
            state.stop_reason = "final render failed after preview pass (no loop at final size)"
            state.needs_human = needs_human(classify(ev["why"]))
    elif not final_is_preview:
        steps["final_render"] = {"ok": False, "skipped": "preview did not pass"}
    report["_final_eval"] = ev
    report["self_fix"] = {"iterations": len(iters), "stop_reason": state.stop_reason,
                          "needs_human": state.needs_human, "overrides": state.overrides,
                          "fixes": str(fixes_path), "_state": state}
    return log, mp4


def _seed_story_overrides(state: FixState, story: dict):
    """Start each beat's rule params from its authored values so a +0.05 step
    is relative to what the story asked for, not the global default."""
    from explainer.camera import beat_params
    for b in story["beats"]:
        bp = beat_params(story, b)
        state.overrides[b["id"]] = {"story_fill_aim": round(bp["fill_aim"], 4), "story_burst_s": bp["burst_s"],
                                    "story_creep_zoom": bp["creep_zoom"], "story_creep_orbit": bp["creep_orbit"]}
    state.seen = [state._snapshot()]


def story_finish(args, story_path: Path, story: dict, out_dir: Path) -> int:
    """Story spec (hs_story_v1) through the same self-fix rule loop:
    plan+label gates (no render) -> 540 preview -> frame/audio gates; each
    failure -> rule + clamped delta (max --max-iter); AI only for no-rule /
    exhausted. Upload is not wired for story specs in phase 1."""
    from tools import story_episode as SE
    ep_id = story["id"]
    steps, why = {}, []
    report = {"episode": ep_id, "format": story.get("format"), "passed": False,
              "dry_run": args.dry_run, "steps": steps, "why": why}
    state = FixState([b["id"] for b in story["beats"]], max_iter=max(0, args.max_iter))
    _seed_story_overrides(state, story)
    fixes_path = out_dir / "fixes.json"
    iters, log = [], None
    loop_allowed = not (args.dry_run or args.no_retry)
    pw = 540
    ph = 960
    it = 0
    try:
        while True:
            gate_info = {"skipped": "plan stage"}
            t0 = time.time()
            # Plan gates first: cheap, no render, no box load.
            log = SE.run_story(story_path, out_dir, pw, ph, overrides=state.apply_to_story(story), plan_only=True,
                               tag=f"preview_{ep_id}_{pw}")
            if not log["qa"]["why"] and getattr(args, "plan_only", False):
                log["qa"]["pass"] = True
                log["qa"]["stage"] = "plan (--plan-only)"
            elif not log["qa"]["why"]:
                gate_info = load_gate(args, f"story preview iter {it}")
                log = SE.run_story(story_path, out_dir, pw, ph, overrides=state.apply_to_story(story),
                                   tag=f"preview_{ep_id}_{pw}")
            cur_why = list(log["qa"]["why"])
            checks = classify(cur_why)
            ok = bool(log["qa"]["pass"])
            iters.append({"iter": it, "stage": log["qa"].get("stage"), "ok": ok, "checks": checks,
                          "wall_s": round(time.time() - t0, 1), "gate": gate_info,
                          "metrics": log.get("metrics")})
            print(f"[self-fix] story iter {it} ({log['qa'].get('stage')}): {'PASS' if ok else 'FAIL'} "
                  f"{[c['name'] + '->' + str(c['fix']) for c in checks]}", flush=True)
            if ok or not loop_allowed:
                if not ok:
                    state.needs_human = needs_human(checks)
                    state.stop_reason = "dry-run (proposed only)" if args.dry_run else "--no-retry"
                break
            cont, did = state.step(checks, it + 1)
            state.write(fixes_path, {"episode": ep_id, "iterations": iters})
            if not cont:
                print(f"[self-fix] stop: {state.stop_reason}", flush=True)
                break
            for d in did:
                print(f"[self-fix] {d['rule']}: " + ", ".join(
                    f"{c['shot']}.{c['path']} {c['old']}->{c['new']}" for c in d["changes"]), flush=True)
            it += 1
        state.write(fixes_path, {"episode": ep_id, "iterations": iters})
        passed = bool(log and log["qa"]["pass"])
        why.extend(log["qa"]["why"] if log else ["no run"])
        steps["preview"] = {"ok": passed, "detail": f"{len(iters)} iteration(s); {state.stop_reason or 'passed'}"}
        mp4 = log.get("mp4") if log else None
        if passed and not args.preview and not args.dry_run and not getattr(args, "plan_only", False):
            load_gate(args, "story final render")
            W = args.width or 1080
            H = args.height or 1920
            log = SE.run_story(story_path, out_dir, W, H, overrides=state.apply_to_story(story), tag=ep_id,
                               final=True)
            passed = bool(log["qa"]["pass"])
            mp4 = log.get("mp4")
            steps["final_render"] = {"ok": passed, "detail": f"{W}x{H}"}
            if not passed:
                why.extend(log["qa"]["why"])
                state.stop_reason = "final render failed after preview pass (no loop at final size)"
        else:
            steps["final_render"] = {"ok": False, "skipped": "--preview" if args.preview else
                                     ("dry-run" if args.dry_run else
                                      ("--plan-only" if getattr(args, "plan_only", False) else "preview did not pass"))}
        steps["upload"] = {"ok": True, "skipped": "story specs: upload not wired in phase 1 (owner decision)"}
        checks = classify(why)
        wake_ai = (not passed) and bool(needs_human(checks) or state.stop_reason or not checks)
        report.update({"passed": passed, "mp4": mp4, "wake_ai": wake_ai,
                       "self_fix": {"iterations": len(iters), "stop_reason": state.stop_reason,
                                    "needs_human": state.needs_human, "overrides": state.overrides,
                                    "fixes": str(fixes_path)},
                       "metrics": (log or {}).get("metrics"), "frames_png": (log or {}).get("frames_png"),
                       "plan_qc": (log or {}).get("plan_qc"), "frame_qc": (log or {}).get("frame_qc"),
                       "audio": (log or {}).get("audio"), "credits": story.get("credits"),
                       "localization_langs": sorted((story.get("localization") or {}).keys())})
        if wake_ai and not args.dry_run and not args.no_ai_queue:
            report["ai_queue"] = enqueue_ai(ep_id, ep_id, checks, state, out_dir / "finish_episode_report.json")
        if args.dry_run or args.no_telegram or getattr(args, "plan_only", False):
            steps["telegram"] = {"ok": True, "skipped": "dry-run" if args.dry_run else
                                 ("--plan-only" if getattr(args, "plan_only", False) else "disabled (--no-telegram)")}
        else:
            note = notify_telegram(passed, ep_id, why, False, dry_run=False, wake_ai=wake_ai)
            steps["telegram"] = {"ok": True, "detail": note.get("result")}
        if not getattr(args, "keep_frames", False):
            SE.cleanup_frames(out_dir)
        print(summarize(passed, steps, why), flush=True)
        return 0 if passed else 1
    except Exception as exc:
        why.append(str(exc))
        report["error"] = str(exc)
        print("FAIL")
        print(f"  error: {exc}")
        return 1
    finally:
        write_finish_report(out_dir, report)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("episode", help="episode id or storyboard path (e.g. hs_021)")
    ap.add_argument("--dry-run", action="store_true", help="evaluate only; never upload or send Telegram")
    ap.add_argument("--no-upload", action="store_true", help="stop before upload even if gates pass")
    ap.add_argument("--no-telegram", action="store_true", help="do not send Telegram even if gates pass")
    ap.add_argument("--skip-render", action="store_true", help="reuse the newest existing render")
    ap.add_argument("--preview", action="store_true", help="render at 540x960 (motion QA), not 1080x1920")
    ap.add_argument("--width", type=int)
    ap.add_argument("--height", type=int)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--publish-at-kst", default=DEFAULT_PUBLISH_AT)
    ap.add_argument("--foreground", action="store_true",
                    help="stay attached (default: detach and write a log)")
    ap.add_argument("--log", type=Path, help="log file when detached (default: <out>/finish_episode.log)")
    ap.add_argument("--max-iter", type=int, default=3, help="self-fix preview iterations (default 3)")
    ap.add_argument("--no-retry", action="store_true", help="evaluate once; no self-fix loop")
    ap.add_argument("--no-gate", action="store_true", help="skip the box load gate")
    ap.add_argument("--gate-timeout", type=int, default=6 * 3600)
    ap.add_argument("--no-ai-queue", action="store_true", help="never write the Hidden Systems ai_queue")
    ap.add_argument("--no-truth", action="store_true", help="skip likeness/pacing ground-truth gates")
    ap.add_argument("--no-likeness-render", action="store_true", help="score pacing only (no likeness stills)")
    ap.add_argument("--no-history", action="store_true", help="do not append to research/metrics/qa_history.jsonl")
    ap.add_argument("--keep-frames", action="store_true", help="story specs: keep rendered JPEG frames")
    ap.add_argument("--plan-only", action="store_true", help="story specs: plan + label gates only (no render)")
    ap.add_argument("--no-wait", action="store_true",
                    help="if the box is busy, stop instead of waiting in the load gate (never queue)")
    ap.add_argument("--legacy-camera-gates", action="store_true",
                    help="re-enable the retired push-in-speed / V7 pacing gates (legacy storyboards only)")
    args = ap.parse_args(argv)

    sb_path = resolve_storyboard(args.episode)
    from tools import story_episode as SE
    try:
        raw_spec = json.loads(Path(sb_path).read_text())
    except (OSError, ValueError):
        raw_spec = {}
    if SE.is_story(raw_spec):
        out_dir = ROOT / "out" / raw_spec["id"]
        out_dir.mkdir(parents=True, exist_ok=True)
        if not args.foreground and os.environ.get("FINISH_EPISODE_DETACHED") != "1":
            return _detach(out_dir, argv, log_path=args.log)
        be_nice()
        return story_finish(args, Path(sb_path), raw_spec, out_dir)
    sb = json.loads(json.dumps(sblib.load(str(sb_path))))
    ep_id = sb["id"]
    out_dir = episode_out_dir(sb)
    out_dir.mkdir(parents=True, exist_ok=True)
    if not args.foreground and os.environ.get("FINISH_EPISODE_DETACHED") != "1":
        return _detach(out_dir, argv, log_path=args.log)
    be_nice()
    holes = unfilled_facts(sb)
    if holes and not args.skip_render:
        print("FAIL")
        print(f"  sourced facts not filled ({len(holes)}): {', '.join(holes[:5])}")
        write_finish_report(out_dir, {"episode": ep_id, "passed": False, "why": ["sourced facts not filled"],
                                      "unfilled_facts": holes})
        return 1
    width = args.width or (540 if args.preview else 1080)
    height = args.height or (960 if args.preview else 1920)
    fps = args.fps
    tag = f"preview_{ep_id.split('_')[0]}_{ep_id.split('_')[1]}_{width}" if args.preview or width < 1080 else ep_id
    # preview_hs_021_540.mp4 matches the existing convention
    short = "_".join(ep_id.split("_")[:2])
    if width == 540 and height == 960:
        mp4_path = out_dir / f"preview_{short}_{width}.mp4"
    else:
        mp4_path = out_dir / f"{ep_id}.mp4"

    steps = {}
    why: list[str] = []
    log = None
    passed = False
    note = {}
    report = {
        "episode": ep_id,
        "passed": False,
        "dry_run": args.dry_run,
        "mp4": str(mp4_path) if mp4_path else None,
        "steps": steps,
        "why": why,
        "publish_at_kst": args.publish_at_kst,
    }

    try:
        return _run_finish(args, sb_path, sb, ep_id, short, out_dir, mp4_path, width, height, fps,
                           steps, why, report)
    except Exception as exc:
        why.append(str(exc))
        report["error"] = str(exc)
        print("FAIL")
        print(f"  error: {exc}")
        return 1
    finally:
        report["episode"] = ep_id
        report["steps"] = steps
        report["why"] = why
        write_finish_report(out_dir, report)


def _run_finish(args, sb_path, sb, ep_id, short, out_dir, mp4_path, width, height, fps, steps, why, report) -> int:
    log = None
    note = {}
    if args.skip_render:
        log, existing = load_existing_log(out_dir, preview=True)
        if not log or not existing:
            print("FAIL")
            print("  render: FAIL (no existing render to reuse)")
            why.append("no existing render to reuse")
            steps["render"] = {"ok": False, "detail": "no existing render to reuse"}
            return 1
        mp4_path = existing
        steps["render"] = {"ok": True, "skipped": f"reused existing {mp4_path.name}"}
    else:
        log, mp4_path = self_fix_loop(args, sb_path, sb, ep_id, short, out_dir, mp4_path,
                                      width, height, fps, steps, report)

    work_dir = None
    if log and log.get("src"):
        work_dir = Path(log["src"]).parent
    elif mp4_path:
        guess = mp4_path.parent / f"{mp4_path.stem}_work"
        if guess.is_dir():
            work_dir = guess

    ev = report.get("_final_eval") or evaluate(sb_path, sb, log or {}, mp4_path, out_dir, args, 99,
                                               rising_bar.thresholds())
    ok_g, why_g = ev["ok"], ev["why"]
    report["metrics"] = ev.get("metrics")
    report["truth"] = {k: v for k, v in (ev.get("truth") or {}).items() if k != "likeness"} | {
        "likeness": {n: {k: x for k, x in r.items() if k != "still_mask"} for n, r in
                     (((ev.get("truth") or {}).get("likeness") or {}).get("views") or {}).items()}}
    tr = ev.get("truth") or {}
    report["advisory"] = {"pacing_distance": (tr.get("pacing") or {}).get("distance"),
                          "pacing_parts": (tr.get("pacing") or {}).get("parts"),
                          "why": ev.get("advisory") or [], "blocking": False}
    steps["truth"] = {"ok": not any(w.startswith("truth:") for w in why_g),
                      "detail": f"push max {((tr.get('push') or {}).get('rates_s'))} limit "
                                f"{(tr.get('push') or {}).get('limit')}; pacing (advisory) "
                                f"{(tr.get('pacing') or {}).get('distance')}"}
    steps["bar"] = {"ok": not any(w.startswith("bar:") for w in why_g)}
    steps["prerender"] = {"ok": (log or {}).get("prerender", {}).get("ok", True)}
    if (log or {}).get("prerender", {}).get("why"):
        steps["prerender"]["detail"] = "; ".join((log["prerender"].get("why") or [])[:3])
    steps["postrender"] = {"ok": (log or {}).get("postrender", {}).get("ok", False) if (log or {}).get("postrender") is not None else False}
    if (log or {}).get("postrender", {}).get("why"):
        steps["postrender"]["detail"] = "; ".join((log["postrender"].get("why") or [])[:3])
    qa = (log or {}).get("qa") or {}
    steps["qa"] = {"ok": bool(qa.get("pass"))}
    why.extend(why_g)

    strip = strip_path_from(log or {}, work_dir)
    steps["strip"] = {"ok": bool(strip), "detail": strip.name if strip else "scrub_strip.jpg missing"}
    if not strip:
        why.append("frame strip missing")

    review_path = None
    try:
        dest = (work_dir or out_dir) / "video_review.md"
        review_path = write_review(
            {
                "prerender": (log or {}).get("prerender"),
                "postrender": (log or {}).get("postrender"),
                "qa": qa,
                "encoded_motion": qa.get("encoded_motion") or (log or {}).get("encoded_motion"),
                "publish_status": (log or {}).get("publish_status"),
            },
            dest,
        )
        text = Path(review_path).read_text()
        review_pass = "Overall: PASS" in text
        steps["video_review"] = {"ok": review_pass, "detail": Path(review_path).name}
        if not review_pass:
            why.append("video review FAIL")
    except Exception as e:
        steps["video_review"] = {"ok": False, "detail": str(e)}
        why.append(f"video review error: {e}")

    passed = bool(ok_g and strip and steps.get("video_review", {}).get("ok"))

    uploaded = False
    skip_upload = bool(args.dry_run or args.no_upload)
    skip_telegram = bool(args.dry_run or args.no_telegram)
    meta = publish_meta_path(ep_id)
    if skip_upload:
        steps["upload"] = {
            "ok": True,
            "skipped": "disabled (--no-upload)" if args.no_upload else "dry-run (nothing uploaded)",
        }
    elif passed and meta and mp4_path and mp4_path.is_file():
        up = run_upload(meta, mp4_path, args.publish_at_kst, dry_run=False)
        steps["upload"] = {"ok": up.get("ok"), "detail": up.get("output_tail", "")[:200]}
        uploaded = bool(up.get("ok"))
        if not uploaded:
            why.append("upload failed")
            passed = False
    elif passed and not meta:
        steps["upload"] = {"ok": False, "detail": "no publish/<ep>.json"}
        why.append("no publish metadata")
        passed = False
    else:
        steps["upload"] = {"ok": True, "skipped": "not attempted (gates failed)"}

    # Wake AI only for checks with no rule or a stopped/exhausted loop.
    checks = classify(why)
    loop = report.get("self_fix") or {}
    wake_ai = (not passed) and bool(needs_human(checks) or loop.get("stop_reason") or not checks)
    report["wake_ai"] = wake_ai
    if not args.dry_run and not args.no_history and not args.skip_render:
        th = report.get("_thresholds") or rising_bar.thresholds()
        rising_bar.append(ep_id, report.get("metrics") or {}, passed, th,
                          extra={"mp4_size": f"{width}x{height}", "iterations": loop.get("iterations")})
    ep_key = short if short.startswith("hs_") else ep_id
    if passed and not args.dry_run and not args.no_ai_queue:
        report["ai_queue_resolved"] = resolve_ai(ep_key)
    if wake_ai and not args.dry_run and not args.no_ai_queue:
        report["ai_queue"] = enqueue_ai(ep_key, ep_id, checks, loop.get("_state"),
                                        out_dir / "finish_episode_report.json")
    if skip_telegram:
        note = {"skipped": "disabled (--no-telegram)" if args.no_telegram else "dry-run", "sent": False}
        steps["telegram"] = {"ok": True, "skipped": note["skipped"]}
    else:
        note = notify_telegram(passed, ep_key, why, uploaded, dry_run=False, wake_ai=wake_ai)
        steps["telegram"] = {
            "ok": True,
            "skipped": note.get("skipped") or (None if note.get("sent") else "not sent"),
            "detail": note.get("result"),
        }

    summary = summarize(passed, steps, why)
    print(summary, flush=True)
    report["passed"] = passed
    report["dry_run"] = args.dry_run
    report["mp4"] = str(mp4_path) if mp4_path else None
    report["steps"] = steps
    report["why"] = why
    report["telegram"] = {k: note[k] for k in ("status", "title", "result", "sent", "skipped") if k in note} if note else {}
    report["publish_at_kst"] = args.publish_at_kst
    if isinstance(report.get("self_fix"), dict):
        report["self_fix"].pop("_state", None)
    report.pop("_final_eval", None)
    report["thresholds"] = report.pop("_thresholds", None)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
