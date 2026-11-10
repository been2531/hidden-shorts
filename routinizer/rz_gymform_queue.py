#!/usr/bin/env python3
"""GymForm 3D render queue runner.

Runs `nice -n19 python3 tools/rig3d/pipeline.py --exercise <slug>` one slug at
a time from state/gymform_queue.json, cwd /workspace/daily_info_reels (or
GYMFORM_REPO). Behind rz_loadgate, yields when the box is busy, never starts a
slug that has no exercises/<slug>.spec.yaml.

Does not edit the GymForm repo, does not call Telegram (the pipeline notifies
on its own), does not use the xAI API, grok.com, paid assets, or /workspace/bgm.
Upload still requires an approval file inside the pipeline.

Add slugs (does not start a run by itself):
  python3 /home/box/routinizer/repos/hidden-shorts-routinizer/routinizer/rz_gymform_queue.py enqueue <slug> [<slug>...]
  python3 .../rz_gymform_queue.py enqueue --held <slug>   # park until status is set back to queued

CLI: rz_gymform_queue.py [--interval 180] [--once] [--dry-run] [--no-telegram]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import rz_common as rz  # noqa: E402
import rz_loadgate as gate  # noqa: E402

NAME = "rz_gymform_queue"
KST = rz.KST
ROOT = rz.ROOT
REPO = os.environ.get("GYMFORM_REPO") or os.environ.get("GF_REPO") or "/workspace/daily_info_reels"
QUEUE = os.path.join(ROOT, "state", "gymform_queue.json")
AIQ = os.path.join(ROOT, "ai_queue", "fitness_studio.jsonl")
FITNESS_STUDIO_AGENT = "7c203a21-2233-41e0-92f1-189a01945890"
SLUG_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,63}$")
FRAME_RE = re.compile(r"^(f|m|id|g)_\d+\.(png|exr|jpg|jpeg)$", re.I)
KEEP_NAMES = {
    "sheet.png", "qc.json", "run.json", "cfg.json",
    "caption.txt", "caption_lint.json", "cover.png", "tts.json",
}
CLEAN_SUBDIRS = ("render", "grade", "render_pre")
TIMEOUT_S = int(os.environ.get("GYMFORM_TIMEOUT", str(8 * 3600)))
QUEUE_DOC = (
    "Ordered GymForm 3D render queue. Add slugs with: "
    "python3 /home/box/routinizer/repos/hidden-shorts-routinizer/routinizer/rz_gymform_queue.py "
    "enqueue <slug> [<slug>...]. Use --held to park a slug without running it. "
    "Statuses: queued, held, running, passed, failed, needs_spec."
)


def now_iso():
    return dt.datetime.now(KST).isoformat(timespec="seconds")


def validate_slug(slug):
    slug = str(slug or "").strip()
    if not SLUG_RE.fullmatch(slug):
        raise ValueError(f"invalid slug: {slug!r}")
    return slug


def default_queue():
    return {"_doc": QUEUE_DOC, "items": []}


def load_queue(path=None):
    path = path or QUEUE
    try:
        data = json.load(open(path, encoding="utf-8"))
    except FileNotFoundError:
        return default_queue()
    except ValueError:
        rz.log(NAME, "queue file is not valid JSON; starting empty")
        return default_queue()
    if not isinstance(data, dict):
        return default_queue()
    items = data.get("items")
    if not isinstance(items, list):
        data["items"] = []
    data.setdefault("_doc", QUEUE_DOC)
    return data


def save_queue(data, path=None, dry=False):
    path = path or QUEUE
    if dry:
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    rz.atomic_write_json(path, data)


def enqueue_slugs(slugs, held=False, path=None, dry=False):
    data = load_queue(path)
    status = "held" if held else "queued"
    out = []
    for raw in slugs:
        slug = validate_slug(raw)
        existing = next((it for it in data["items"] if it.get("slug") == slug), None)
        if existing:
            if existing.get("status") == "running":
                raise RuntimeError(f"{slug} is running; not changing status")
            existing["status"] = status
            existing["updated_at"] = now_iso()
            existing.pop("reason", None)
            out.append(existing)
        else:
            rec = {"slug": slug, "status": status, "updated_at": now_iso()}
            data["items"].append(rec)
            out.append(rec)
    save_queue(data, path, dry=dry)
    return out


def next_queued(data):
    for it in data.get("items") or []:
        if (it.get("status") or "") == "queued":
            try:
                return validate_slug(it.get("slug")), it
            except ValueError:
                continue
    return None, None


def set_item(data, slug, status, reason=None, extra=None, path=None, dry=False):
    rec = next((it for it in data["items"] if it.get("slug") == slug), None)
    if rec is None:
        rec = {"slug": slug}
        data["items"].append(rec)
    rec["status"] = status
    rec["updated_at"] = now_iso()
    if reason:
        rec["reason"] = reason
    elif status in ("queued", "running", "passed"):
        rec.pop("reason", None)
    if extra:
        rec.update(extra)
    save_queue(data, path, dry=dry)
    return rec


def spec_path(slug, repo=None):
    return os.path.join(repo or REPO, "exercises", f"{slug}.spec.yaml")


def has_spec(slug, repo=None):
    return os.path.isfile(spec_path(slug, repo))


def pipeline_cmd(slug, no_telegram=False):
    cmd = ["nice", "-n", "19", sys.executable, "tools/rig3d/pipeline.py", "--exercise", slug]
    if no_telegram:
        cmd.append("--no-telegram")
    return cmd


def parse_pipeline_result(stdout, returncode):
    pipeline_pass = None
    payload = None
    for line in reversed((stdout or "").splitlines()):
        line = line.strip()
        if line.startswith("{") and "pipeline_pass" in line:
            try:
                payload = json.loads(line)
                pipeline_pass = payload.get("pipeline_pass")
                break
            except ValueError:
                continue
    ok = returncode == 0 and pipeline_pass is True
    return ok, pipeline_pass, payload


def _hsh(parts):
    import hashlib
    return hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:16]


def existing_ids(path=None):
    path = path or AIQ
    have = set()
    if not os.path.isfile(path):
        return have
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        try:
            have.add(json.loads(line)["id"])
        except (ValueError, KeyError):
            continue
    return have


def append_ai(item, path=None, dry=False):
    """Append one Fitness Studio queue line. Dedupes by id. Never deletes."""
    path = path or AIQ
    iid = item["id"]
    if iid in existing_ids(path):
        rz.log(NAME, "ai_queue already has", iid)
        return iid, False
    if dry:
        rz.log(NAME, "ai_queue dry-run would append", iid)
        return iid, True
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(item, ensure_ascii=False) + "\n")
    rz.log(NAME, "ai_queue appended", iid)
    return iid, True


def ai_item(slug, step, brief, needs, why=None, paths=None, extra=None):
    iid = f"gymform3d:rig3d:{slug}:{step}:{_hsh([slug, step, brief, needs])}"
    item = {
        "id": iid,
        "bot": "fitness_studio",
        "agent_id": FITNESS_STUDIO_AGENT,
        "channel": "gymform3d",
        "topic_id": slug,
        "step": step,
        "needs": needs,
        "why": why or {},
        "paths": paths or {},
        "brief": brief,
        "created_at": now_iso(),
        "done_marker": f"exercises/{slug}.spec.yaml exists" if step == "needs_spec" else f"qc.json pass in output/_rig3d/{slug}",
        "status": "pending",
    }
    if extra:
        item.update(extra)
    return item


def queued_since(path, slug, step, since_iso):
    """True if the pipeline (or we) already appended a pending item for this slug/step this run."""
    path = path or AIQ
    if not os.path.isfile(path):
        return False
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        try:
            it = json.loads(line)
        except ValueError:
            continue
        if (it.get("topic_id") == slug and it.get("step") == step
                and it.get("status") == "pending" and (it.get("created_at") or "") >= since_iso):
            return True
    return False


def git_tracked(repo):
    try:
        p = subprocess.run(
            ["git", "-C", repo, "ls-files", "-z"],
            capture_output=True, check=False, timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return set()
    if p.returncode != 0:
        return set()
    out = set()
    for rel in (p.stdout or b"").split(b"\0"):
        if rel:
            out.add(os.path.realpath(os.path.join(repo, rel.decode("utf-8", "replace"))))
    return out


def _under(path, root):
    real = os.path.realpath(path)
    root = os.path.realpath(root)
    return real == root or real.startswith(root + os.sep)


def is_intermediate(name):
    if FRAME_RE.match(name):
        return True
    lower = name.lower()
    if lower.endswith((".part", ".tmp", ".blend1", ".exr")):
        return True
    if lower.endswith((".png", ".jpg", ".jpeg", ".exr")) and re.match(r"^(f|m|id|g)_", lower):
        return True
    return False


def cleanup_temps(slug, repo, started_ts, dry=False):
    """Delete this-run intermediate frames under output/_rig3d/<slug>/{render,grade,render_pre}.

    Only files whose mtime is at or after started_ts (created during this run).
    Keeps every .mp4, qc/sheet/run sidecars, and anything git-tracked.
    Never touches other slugs, shared caches, or paths outside the slug work dir.
    """
    repo = os.path.realpath(repo)
    work = os.path.join(repo, "output", "_rig3d", slug)
    if not os.path.isdir(work) or not _under(work, os.path.join(repo, "output", "_rig3d")):
        return []
    tracked = git_tracked(repo)
    deleted = []
    cutoff = started_ts - 1  # small clock skew
    for sub in CLEAN_SUBDIRS:
        d = os.path.join(work, sub)
        if not os.path.isdir(d) or not _under(d, work):
            continue
        for dirpath, dirnames, filenames in os.walk(d):
            if not _under(dirpath, work):
                dirnames[:] = []
                continue
            for name in filenames:
                if name in KEEP_NAMES or name.endswith(".mp4"):
                    continue
                if not is_intermediate(name):
                    continue
                path = os.path.join(dirpath, name)
                if not _under(path, work) or not os.path.isfile(path):
                    continue
                try:
                    mtime = os.path.getmtime(path)
                except OSError:
                    continue
                if mtime < cutoff:
                    continue
                real = os.path.realpath(path)
                if real in tracked:
                    continue
                if dry:
                    deleted.append(path)
                    continue
                try:
                    os.remove(path)
                    deleted.append(path)
                except OSError as e:
                    rz.log(NAME, "cleanup skip", path, e)
    rz.log(NAME, f"cleanup {slug}: {len(deleted)} intermediate files")
    return deleted


def run_pipeline(slug, repo, no_telegram=False, timeout=TIMEOUT_S):
    """Run the pipeline. Returns (ok, returncode, pipeline_pass, stdout_tail)."""
    cmd = pipeline_cmd(slug, no_telegram=no_telegram)
    env = gate.gated_env()
    # Refuse to pull in xAI / paid / bgm paths via our own env.
    env.pop("XAI_API_KEY", None)
    env.pop("OPENAI_API_KEY", None)
    rz.log(NAME, "run:", " ".join(cmd), "cwd=", repo)
    try:
        p = subprocess.run(
            cmd, cwd=repo, env=env, capture_output=True, text=True, timeout=timeout,
        )
    except subprocess.TimeoutExpired as e:
        out = ((e.stdout or "") + "\n" + (e.stderr or "")).strip()
        return False, 124, None, out[-4000:]
    out = ((p.stdout or "") + "\n" + (p.stderr or "")).strip()
    ok, pipeline_pass, _payload = parse_pipeline_result(p.stdout or "", p.returncode)
    return ok, p.returncode, pipeline_pass, out[-4000:]


def mark_needs_spec(data, slug, repo, dry=False, queue_path=None, aiq=None):
    spec = spec_path(slug, repo)
    brief = (
        f"rig3d {slug}: no exercises/{slug}.spec.yaml. Write the spec, then enqueue the slug "
        f"with rz_gymform_queue.py enqueue {slug}."
    )
    item = ai_item(
        slug, "needs_spec", brief, needs=["spec"],
        why={"spec": {"path": f"exercises/{slug}.spec.yaml", "limit": "file must exist", "rule": None}},
        paths={"spec": spec, "config": os.path.join(repo, "exercises", f"{slug}.yaml")},
    )
    append_ai(item, path=aiq, dry=dry)
    set_item(data, slug, "needs_spec", reason="missing exercises/<slug>.spec.yaml",
             path=queue_path, dry=dry)
    return item


def mark_failed(data, slug, reason, since_iso, dry=False, queue_path=None, aiq=None, extra=None, repo=None):
    set_item(data, slug, "failed", reason=reason, extra=extra, path=queue_path, dry=dry)
    # The pipeline already appends a rig3d_qc_review line on a QC fail. Only add our
    # own line when nothing was written for this slug during this run.
    if queued_since(aiq, slug, "rig3d_qc_review", since_iso) or queued_since(aiq, slug, "pipeline_failed", since_iso):
        rz.log(NAME, slug, "failure already in ai_queue; not duplicating")
        return None
    brief = f"rig3d {slug}: pipeline failed after its own retries ({reason}). Fix the spec or tools/rig3d, then enqueue again."
    work = os.path.join(repo or REPO, "output", "_rig3d", slug)
    item = ai_item(
        slug, "pipeline_failed", brief, needs=["pipeline_pass"],
        why={"pipeline_pass": {"value": False, "limit": True, "rule": None}},
        paths={"work": work, "qc": os.path.join(work, "qc.json")},
    )
    append_ai(item, path=aiq, dry=dry)
    return item


def cycle(st, dry=False, no_telegram=False, repo=None, busy_fn=None, run_fn=None,
          queue_path=None, aiq=None):
    repo = repo or REPO
    data = load_queue(queue_path)
    slug, _item = next_queued(data)
    if not slug:
        st.heartbeat(result="idle", queued=0, items=len(data.get("items") or []), dry_run=dry)
        rz.log(NAME, "queue empty or held; idle")
        return "idle"

    if busy_fn is None:
        def busy_fn():
            busy, why = rz.box_busy()
            if not busy:
                ok, gwhy = gate.check()
                if not ok:
                    return True, f"loadgate: {gwhy}"
            return busy, why
    busy, why = busy_fn()
    if busy:
        rz.log(NAME, "yield:", why, "next=", slug)
        st.heartbeat(result="yielded", reason=why, next=slug, dry_run=dry)
        return "yielded"

    if not has_spec(slug, repo):
        rz.log(NAME, slug, "missing spec; not running")
        mark_needs_spec(data, slug, repo, dry=dry, queue_path=queue_path, aiq=aiq)
        st.heartbeat(result="needs_spec", slug=slug, dry_run=dry)
        return "needs_spec"

    if dry:
        rz.log(NAME, "dry-run would run", " ".join(pipeline_cmd(slug, no_telegram=True)))
        st.heartbeat(result="dry_run", slug=slug, cmd=pipeline_cmd(slug, no_telegram=True))
        return "dry_run"

    started = time.time()
    started_iso = now_iso()
    set_item(data, slug, "running", path=queue_path)
    st.heartbeat(result="running", slug=slug)
    runner = run_fn or (lambda s: run_pipeline(s, repo, no_telegram=no_telegram))
    try:
        ok, rc, pipeline_pass, tail = runner(slug)
    except Exception as ex:  # noqa: BLE001
        ok, rc, pipeline_pass, tail = False, 1, None, rz.scrub(f"{type(ex).__name__}: {ex}")[:400]
        rz.log(NAME, slug, "runner error", tail)

    # Cleanup after every real run, success or failure, before changing status.
    try:
        cleanup_temps(slug, repo, started, dry=False)
    except Exception as ex:  # noqa: BLE001
        rz.log(NAME, "cleanup error", rz.scrub(str(ex)[:300]))

    extra = {"exit_code": rc, "pipeline_pass": pipeline_pass}
    if ok:
        set_item(data, slug, "passed", extra=extra, path=queue_path)
        st.heartbeat(result="passed", slug=slug, exit_code=rc)
        rz.log(NAME, slug, "passed")
        return "passed"

    reason = f"exit {rc}, pipeline_pass={pipeline_pass}"
    if tail and rc not in (0, None):
        # Keep the reason short and scrubbed; full logs stay in the pipeline output dir.
        reason = rz.scrub(reason + "; " + tail.replace("\n", " ")[-200:])
    mark_failed(data, slug, reason, started_iso, queue_path=queue_path, aiq=aiq, extra=extra, repo=repo)
    st.heartbeat(result="failed", slug=slug, reason=reason[:200])
    rz.log(NAME, slug, "failed", reason[:200])
    return "failed"


def cmd_status(path=None):
    data = load_queue(path)
    items = data.get("items") or []
    if not items:
        print("queue empty")
        return
    for it in items:
        line = f"{it.get('slug')}\t{it.get('status')}"
        if it.get("reason"):
            line += f"\t{it['reason']}"
        print(line)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--interval", type=int, default=180)
    ap.add_argument("--no-telegram", action="store_true",
                    help="pass --no-telegram to the pipeline (tests only)")
    sub = ap.add_subparsers(dest="cmd")
    en = sub.add_parser("enqueue", help="append or re-queue slugs")
    en.add_argument("slugs", nargs="+")
    en.add_argument("--held", action="store_true", help="park without running")
    sub.add_parser("status", help="print slug and status for each queue item")
    a = ap.parse_args(argv)

    if a.cmd == "enqueue":
        recs = enqueue_slugs(a.slugs, held=a.held, dry=a.dry_run)
        for r in recs:
            print(f"{r['slug']}\t{r['status']}")
        return
    if a.cmd == "status":
        cmd_status()
        return

    inst = NAME + ("_dry" if a.dry_run else "")
    with rz.SingleInstance(inst):
        st = rz.State(inst)
        while True:
            try:
                cycle(st, dry=a.dry_run, no_telegram=a.no_telegram or a.dry_run)
            except Exception as ex:  # noqa: BLE001
                rz.alert(st, "watcher_error", "cycle",
                         rz.scrub(f"{type(ex).__name__}: {str(ex)[:300]}"),
                         severity="error", dry_run=a.dry_run)
                st.heartbeat(result="error", error=rz.scrub(str(ex)[:300]))
            if not a.dry_run:
                st.save()
            if a.once:
                break
            time.sleep(a.interval)


if __name__ == "__main__":
    main()
