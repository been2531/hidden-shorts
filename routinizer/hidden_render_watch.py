#!/usr/bin/env python3
"""Hidden Systems render watcher: renders APPROVED storyboards with the one-command pipeline, never uploads.

Every --interval s (default 600):
  storyboards/<id>.json is rendered only if
    - storyboards/<id>.approved.json exists with {approved_by, approved_at, storyboard, sha256}, OR the topic is approved in
      /home/box/routinizer/approvals/hidden/<hs_NNN>.approved.json and rz_ai_queue says the storyboard is READY + objects exist,
    - sha256 == sha256(storyboards/<id>.json) right now (an edited storyboard needs a fresh approval),
    - that hash was never run before (state/hidden_render.json), unless storyboards/<id>.retry is newer than the last run
      (the marker is consumed when the retry starts).
  Oldest approval first, ONE render at a time (single-instance lock + run lock), never while Shorts/FlipCut renders,
  blender, ffmpeg, another amp render, or loadavg > cores, and never STARTED inside a blackout window from
  hidden_render_config.json (default: Mon/Wed/Fri 09:00-11:30 KST, the FlipCut publish window).
  Command (repo working copy): nice -n 19 python3 -m amp.make_episode storyboards/<id>.json
  Exit codes -> alerts (watcher=hidden_render):
    0 episode_ready (QA verdict, duration, mp4, contact sheet, key QA numbers) | 2 qa_fail (failing checks)
    10 bad_storyboard | 11 render_fail | 12 other_fail (last 20 log lines, secrets scrubbed) | timeout/interrupted -> other_fail
  A failed hash is never retried automatically.

  hidden_render_watch.py --once --dry-run   # report what it would render now; renders nothing, writes no alerts
  hidden_render_watch.py --interval 600     # LIVE loop
"""
import argparse
import glob
import hashlib
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rz_common as rz  # noqa: E402
import rz_loadgate as gate  # noqa: E402  shared box load gate (foreground bot work first)
import rz_ai_queue as aiq  # noqa: E402  AI-step readiness (no AI, no network)

NAME = "hidden_render"
REPO = os.environ.get("HS_REPO", "/workspace/autonomous-media-pipeline")
SB_DIR = os.path.join(REPO, "storyboards")
LOG_DIR = os.path.join(rz.ROOT, "logs", "hidden_render")
TIMEOUT_S = int(os.environ.get("HS_RENDER_TIMEOUT", 3600))
REQUIRED = ("approved_by", "approved_at", "storyboard", "sha256")
TOPIC_APPROVALS = os.path.join(rz.ROOT, "approvals", "hidden")
CONFIG = os.environ.get("HS_RENDER_CONFIG", os.path.join(os.path.dirname(os.path.abspath(__file__)), "hidden_render_config.json"))
KIND = {0: "episode_ready", 2: "qa_fail", 10: "bad_storyboard", 11: "render_fail", 12: "other_fail"}


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def candidates(st, dry):
    """Return (ready[], skipped[(stem, reason)])."""
    runs = st.data.setdefault("runs", {})
    ready, skipped = [], []
    for ap in sorted(glob.glob(os.path.join(SB_DIR, "*.approved.json"))):
        stem = os.path.basename(ap)[: -len(".approved.json")]
        sb = os.path.join(SB_DIR, stem + ".json")
        try:
            a = json.load(open(ap, encoding="utf-8"))
        except ValueError:
            rz.alert(st, "bad_approval", stem, "approval sidecar is not valid JSON", dry_run=dry)
            skipped.append((stem, "approval not JSON"))
            continue
        miss = [k for k in REQUIRED if not a.get(k)]
        if miss:
            rz.alert(st, "bad_approval", stem, f"approval sidecar missing {miss}", dry_run=dry)
            skipped.append((stem, f"approval missing {miss}"))
            continue
        if os.path.basename(str(a["storyboard"])) != stem + ".json":
            rz.alert(st, "bad_approval", stem, f"approval names {a['storyboard']}, not {stem}.json", dry_run=dry)
            skipped.append((stem, "approval names another storyboard"))
            continue
        if not os.path.isfile(sb):
            skipped.append((stem, "storyboard file missing"))
            continue
        h = sha256(sb)
        if h != str(a["sha256"]).lower():
            rz.alert(st, "approval_stale", f"{stem}:{h[:12]}", f"{stem}.json changed after approval (approved {a['sha256'][:12]}, now {h[:12]}); not rendering until re-approved",
                     repeat_hours=24 * 30, dry_run=dry)
            skipped.append((stem, f"hash mismatch (approved {a['sha256'][:12]}, now {h[:12]})"))
            continue
        prev = runs.get(h)
        retry = os.path.join(SB_DIR, stem + ".retry")
        if prev:
            if prev.get("status") == "running":
                skipped.append((stem, "already running/interrupted"))
                continue
            if not (os.path.exists(retry) and os.path.getmtime(retry) > prev.get("started_ts", 0)):
                skipped.append((stem, f"hash {h[:12]} already run (exit {prev.get('exit')}); touch {stem}.retry to re-run"))
                continue
        ready.append(dict(stem=stem, sb=sb, sha=h, approval=a, retry=retry if prev else None))
    # topic approvals (owner picked the topic once; pt19u/pt21u): render as soon as the AI step made the storyboard READY
    # and every referenced shotlib object exists (rz_ai_queue.hidden_status) - no per-storyboard approval needed.
    have = {r["stem"] for r in ready} | {s for s, _ in skipped}
    for ap in sorted(glob.glob(os.path.join(TOPIC_APPROVALS, "*.approved.json"))):
        try:
            a = json.load(open(ap, encoding="utf-8"))
        except ValueError:
            continue
        tid = a.get("topic_id")
        if not tid or not a.get("approved_by"):
            continue
        hs = aiq.hidden_status(tid)
        sb = hs.get("storyboard")
        stem = os.path.basename(sb)[:-5] if sb and sb.endswith(".json") else None
        if not stem or stem in have or not os.path.isfile(sb):
            continue
        if not hs["render_ready"]:
            skipped.append((stem, f"topic {tid} approved; waiting for AI step {[n for n in hs['needs'] if n in ('script', 'assets')]}"))
            continue
        h = sha256(sb)
        prev = runs.get(h)
        retry = os.path.join(SB_DIR, stem + ".retry")
        if prev:
            if prev.get("status") == "running":
                skipped.append((stem, "already running/interrupted")); continue
            if not (os.path.exists(retry) and os.path.getmtime(retry) > prev.get("started_ts", 0)):
                skipped.append((stem, f"hash {h[:12]} already run (exit {prev.get('exit')}); touch {stem}.retry to re-run")); continue
        ready.append(dict(stem=stem, sb=sb, sha=h, retry=retry if prev else None,
                          approval=dict(approved_by=a["approved_by"], approved_at=a.get("approved_at", ""), storyboard=f"{stem}.json", sha256=h,
                                        via=f"topic approval {ap}")))
    ready.sort(key=lambda r: str(r["approval"]["approved_at"]))
    return ready, skipped


def blackout(now=None):
    """Return the name of the active blackout window (KST) or None. Config errors fail closed (= blackout)."""
    t = (now or rz.now()).astimezone(rz.KST)
    try:
        wins = json.load(open(CONFIG, encoding="utf-8")).get("blackout_kst", [])
    except (OSError, ValueError) as e:
        return f"config unreadable ({type(e).__name__})"
    hm = t.strftime("%H:%M")
    for w in wins:
        if t.isoweekday() in w.get("days", []) and w["start"] <= hm < w["end"]:
            return f"{w.get('name', 'blackout')} {w['start']}-{w['end']} KST"
    return None


def compact(stem, sb_path, code, log_path):
    """Build the compact report for the alert from summary.json / render_log.json / the run log."""
    try:
        sid = json.load(open(sb_path, encoding="utf-8")).get("id") or stem
    except ValueError:
        sid = stem
    out = os.path.join(REPO, "out", sid)
    rep = dict(storyboard=f"storyboards/{stem}.json", out_dir=out, log=log_path)
    if code in (0, 2):
        try:
            s = json.load(open(os.path.join(out, "summary.json")))
            rep.update(qa_pass=s.get("qa_pass"), qa_failed=s.get("qa_failed"), duration_s=s.get("duration_s"),
                       wall_min=round((s.get("wall_s") or 0) / 60, 1), mp4=s.get("mp4"), contact_sheet=s.get("contact_sheet"),
                       summary_md=os.path.join(out, "SUMMARY.md"), shots=s.get("shots"))
        except (OSError, ValueError) as e:
            rep["summary_error"] = str(e)[:120]
        try:
            q = json.load(open(os.path.join(out, "render_log.json"))).get("qa", {})
            rep["qa_notes"] = {k: q.get(k) for k in ("integrated_lufs", "true_peak_dbfs", "vo_onset_s", "black_segments", "silences") if k in q}
            if isinstance(q.get("checks"), dict):
                rep["qa_checks"] = f"{sum(1 for v in q['checks'].values() if v)}/{len(q['checks'])} pass"
        except (OSError, ValueError):
            pass
    else:
        try:
            lines = open(log_path, encoding="utf-8", errors="replace").read().splitlines()[-20:]
        except OSError:
            lines = []
        rep["log_tail"] = [rz.scrub(l)[:300] for l in lines]
    return rep


def render(st, item):
    os.makedirs(LOG_DIR, exist_ok=True)
    stem, h = item["stem"], item["sha"]
    log_path = os.path.join(LOG_DIR, f"{stem}_{h[:12]}_{rz.now().astimezone(rz.KST):%Y%m%d_%H%M}.log")
    runs = st.data.setdefault("runs", {})
    runs[h] = dict(stem=stem, status="running", started=rz.iso(), started_ts=time.time(), pid=os.getpid(), log=log_path,
                   approved_by=item["approval"]["approved_by"], approved_at=item["approval"]["approved_at"])
    st.save()  # persist before starting: a crash can never cause a silent re-render
    if item.get("retry") and os.path.exists(item["retry"]):
        os.remove(item["retry"])
    cmd = ["nice", "-n", "19", sys.executable, "-m", "amp.make_episode", f"storyboards/{stem}.json"]
    rz.log(NAME, "RENDER", stem, h[:12], "->", log_path)
    t0 = time.time()
    with open(log_path, "w", encoding="utf-8") as lf:
        try:
            p = subprocess.run(cmd, cwd=REPO, stdout=lf, stderr=subprocess.STDOUT, timeout=TIMEOUT_S, env=gate.gated_env())
            code = p.returncode
        except subprocess.TimeoutExpired:
            code = "timeout"
    if code not in KIND:
        rep = compact(stem, item["sb"], 12, log_path)
        rep["exit"] = code
        kind = "other_fail"
    else:
        rep = compact(stem, item["sb"], code, log_path)
        rep["exit"] = code
        kind = KIND[code]
    runs[h].update(status="done", exit=code, finished=rz.iso(), wall_s=round(time.time() - t0, 1), kind=kind)
    msg = {"episode_ready": f"{stem}: QA PASS, {rep.get('duration_s')} s, {rep.get('mp4')}",
           "qa_fail": f"{stem}: QA FAIL {rep.get('qa_failed')}, video at {rep.get('mp4')}"}.get(kind, f"{stem}: exit {code} ({kind}); see log_tail")
    rz.alert(st, kind, f"{stem}:{h[:12]}", msg, severity="info" if kind == "episode_ready" else "error",
             repeat_hours=24 * 365, report=rep, sha256=h)
    st.save()


def cycle(st, dry):
    runs = st.data.setdefault("runs", {})
    for h, r in runs.items():  # a 'running' entry from a dead watcher = interrupted render (never auto-retried)
        if r.get("status") == "running" and r.get("pid") != os.getpid():
            r.update(status="done", exit="interrupted", kind="other_fail")
            if not dry:
                rz.alert(st, "other_fail", f"{r['stem']}:{h[:12]}", f"{r['stem']}: render was interrupted (watcher stopped); touch {r['stem']}.retry to re-run",
                         severity="error", repeat_hours=24 * 365, report=dict(log=r.get("log"), log_tail=[rz.scrub(l)[:300] for l in _tail(r.get("log"))]))
    ready, skipped = candidates(st, dry)
    for stem, why in skipped:
        rz.log(NAME, "skip", stem, "-", why)
    if not ready:
        st.heartbeat(result="nothing_to_render", skipped=len(skipped), dry_run=dry)
        return
    busy, why = rz.box_busy()
    bo = blackout()
    if bo:
        busy, why = True, f"blackout: {bo}"
    elif not busy:
        ok, gwhy = gate.check()
        if not ok:
            busy, why = True, f"loadgate: {gwhy}"
    item = ready[0]
    if dry:
        rz.log(NAME, f"WOULD RENDER {item['stem']} (sha {item['sha'][:12]}, approved by {item['approval']['approved_by']} at {item['approval']['approved_at']})"
                     + (f" - but box busy now ({why}), would wait" if busy else " now (box idle)"), f"queue={[r['stem'] for r in ready]}")
        st.heartbeat(result="dry_run", would_render=item["stem"], busy=why if busy else None)
        return
    if busy:
        rz.log(NAME, "yield:", why)
        st.heartbeat(result="yielded", reason=why, queue=[r["stem"] for r in ready])
        return
    st.heartbeat(result="rendering", stem=item["stem"])
    with open(os.path.join(rz.ROOT, "locks", "hidden_render.run.lock"), "a+") as lk:
        import fcntl
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            st.heartbeat(result="run_lock_busy")
            return
        render(st, item)
    st.heartbeat(result="rendered", stem=item["stem"], exit=runs[item["sha"]].get("exit"))


def _tail(p, n=20):
    try:
        return open(p, encoding="utf-8", errors="replace").read().splitlines()[-n:]
    except (OSError, TypeError):
        return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--interval", type=int, default=600)
    a = ap.parse_args()
    with rz.SingleInstance(NAME + ("_dry" if a.dry_run else "")):
        st = rz.State(NAME + ("_dry" if a.dry_run else ""))
        if a.dry_run:  # judge against the LIVE run history, but never write it
            live = os.path.join(rz.ROOT, "state", NAME + ".json")
            if os.path.exists(live):
                st.data["runs"] = json.load(open(live)).get("runs", {})
        while True:
            try:
                cycle(st, a.dry_run)
            except Exception as ex:  # noqa: BLE001
                rz.alert(st, "watcher_error", "cycle", rz.scrub(f"{type(ex).__name__}: {str(ex)[:300]}"), severity="error", dry_run=a.dry_run)
                st.heartbeat(result="error", error=rz.scrub(str(ex)[:300]))
            if not a.dry_run:
                st.save()
            if a.once:
                break
            time.sleep(a.interval)


if __name__ == "__main__":
    main()
