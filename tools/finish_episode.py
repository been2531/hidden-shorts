#!/usr/bin/env python3
"""One entrypoint for Hidden Systems episode finish.

    python3 tools/finish_episode.py hs_021 --dry-run
    python3 tools/finish_episode.py hs_021 --dry-run --skip-render --preview

Runs, in order:
  1. render (preview_episode / produce)
  2. pre- and post-render gates (from the produce log)
  3. frame-strip check (encoded-motion scrub strip)
  4. automated video review (tools/video_review.py)
  5. at most one root-cause-guarded re-render
  6. if everything passed: private/scheduled Hidden Systems upload
  7. Telegram notify (short, no paths); --immediate / wake-AI only on FAIL

--dry-run never uploads and never sends Telegram. It still evaluates gates
and prints a PASS/FAIL summary. --no-upload / --no-telegram stop just before
those steps on a real render.

By default the script detaches immediately (start_new_session) and writes a
running log plus finish_episode_report.json on exit so it can run unattended.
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
from amp.qa import (
    failed_check_ids,
    retry_is_allowed,
    same_checks_failed_twice,
    write_root_cause,
)
from amp.run import produce
from tools.video_review import write_review

NOTIFY = Path("/home/box/routinizer/notify_telegram.py")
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


def notify_telegram(passed: bool, ep_id: str, why: list[str], uploaded: bool, dry_run: bool) -> dict:
    status = "✅" if passed else "❌"
    title = f"{ep_id} 마무리 완료" if passed else f"{ep_id} 마무리 실패"
    result = telegram_result_text(passed, why, uploaded, dry_run)
    cmd = [
        sys.executable, str(NOTIFY),
        "--status", status,
        "--title", title,
        "--bot", BOT_NAME,
        "--task", ep_id,
        "--result", result,
    ]
    if not passed:
        cmd.append("--immediate")  # wake AI only on FAIL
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


def _detach(out_dir: Path, argv, log_path=None) -> int:
    log_path = Path(log_path) if log_path else (out_dir / "finish_episode.log")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    extra = list(argv) if argv is not None else sys.argv[1:]
    cmd = [sys.executable, "-u", str(Path(__file__).resolve())] + extra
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
    args = ap.parse_args(argv)

    sb_path = resolve_storyboard(args.episode)
    sb = json.loads(json.dumps(sblib.load(str(sb_path))))
    ep_id = sb["id"]
    out_dir = episode_out_dir(sb)
    out_dir.mkdir(parents=True, exist_ok=True)
    if not args.foreground and os.environ.get("FINISH_EPISODE_DETACHED") != "1":
        return _detach(out_dir, argv, log_path=args.log)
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
        log = run_render(sb_path, sb, mp4_path, width, height, fps)
        if not (log.get("mp4") or log.get("src")) and not mp4_path.is_file():
            why.append("render produced no mp4")
            steps["render"] = {"ok": False, "detail": "no mp4"}
        else:
            steps["render"] = {"ok": True}

        # At most one root-cause-guarded re-render (never in dry-run).
        ok0, why0 = gates_ok(log)
        attempts = list(log.get("render_attempts") or [])
        if (not ok0) and (not args.dry_run) and attempts:
            last_params = (attempts[-1].get("params") if attempts else None) or {"pipeline": "visuals+encode"}
            next_params = dict(last_params)
            # Only retry when the guard says the next attempt is actually different
            # (a real structural change). Do not invent a dummy param just to retry.
            allowed, reason = retry_is_allowed(last_params, next_params, attempts)
            if allowed and not same_checks_failed_twice(attempts):
                write_root_cause(mp4_path.parent / f"{mp4_path.stem}_work", log.get("qa"), log.get("postrender"), attempts)
                log = run_render(sb_path, sb, mp4_path, width, height, fps)
                steps["rerender"] = {"ok": True, "detail": "one guarded retry"}
            else:
                steps["rerender"] = {"ok": True, "skipped": reason or "same checks / same params"}
        elif not ok0 and args.dry_run:
            steps["rerender"] = {"ok": True, "skipped": "dry-run does not re-render"}

    work_dir = None
    if log and log.get("src"):
        work_dir = Path(log["src"]).parent
    elif mp4_path:
        guess = mp4_path.parent / f"{mp4_path.stem}_work"
        if guess.is_dir():
            work_dir = guess

    ok_g, why_g = gates_ok(log or {})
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

    if skip_telegram:
        note = {"skipped": "disabled (--no-telegram)" if args.no_telegram else "dry-run", "sent": False}
        steps["telegram"] = {"ok": True, "skipped": note["skipped"]}
    else:
        note = notify_telegram(passed, short if short.startswith("hs_") else ep_id, why, uploaded, dry_run=False)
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
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
