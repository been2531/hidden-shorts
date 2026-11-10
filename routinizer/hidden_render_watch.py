#!/usr/bin/env python3
"""Hidden Systems render watcher: renders APPROVED storyboards with the one-command pipeline, never uploads.

Every --interval s (default 600):
  storyboards/<id>.json is rendered only if
    - storyboards/<id>.approved.json exists with {approved_by, approved_at, storyboard, sha256}, OR the topic is approved in
      /home/box/routinizer/approvals/hidden/<hs_NNN>.approved.json and rz_ai_queue says the storyboard is READY + objects exist,
    - sha256 == sha256(storyboards/<id>.json) right now (an edited storyboard needs a fresh approval),
    - that hash was never run before (state/hidden_render.json), unless storyboards/<id>.retry is newer than the last run
      (the marker is consumed when the retry starts),
    - tools/storyboard_check.py exits 0 (a READY board missing an action tag or likeness check is refused; no render).
      Caption/SFX/explode/camera defaults live in Hidden's amp.make_episode (not reimplemented here).
  Oldest approval first, ONE render at a time (single-instance lock + run lock), never while Shorts/FlipCut renders,
  blender, ffmpeg, another amp render, or loadavg > cores, and never STARTED inside a blackout window from
  hidden_render_config.json (default: Mon/Wed/Fri 09:00-11:30 KST, the FlipCut publish window).
  Command (repo working copy): nice -n 19 python3 -m amp.make_episode storyboards/<id>.json
  Result = classify(): the process exit code is NOT trusted alone. episode_ready needs exit 0 AND the pipeline's own
  printed {"exit": N} (if any) == 0 AND no WebGL/GPU-context error in the log AND a summary.json written by THIS run with
  qa_pass true, duration_s > 0 and a non-empty mp4. Anything else is a failure:
    2 qa_fail (video written, failing checks) | 10 bad_storyboard | 11 render_fail (incl. WebGL/context errors, missing
    or zero-duration output) | 12 / timeout / interrupted -> other_fail
  Retry: render_fail / other_fail are retried automatically (attempts per input hash, MAX_ATTEMPTS=3, RETRY_DELAY_S
  apart); only the final failed attempt raises ONE alert. qa_fail / bad_storyboard are content problems: one alert, no retry.
  Queue order: publish_at_kst of the topic (earliest first), then approval time; one render at a time.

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
MAX_ATTEMPTS = int(os.environ.get("HS_RENDER_MAX_ATTEMPTS", 3))
RETRY_DELAY_S = int(os.environ.get("HS_RENDER_RETRY_DELAY", 900))
RETRYABLE = ("render_fail", "other_fail")
GL_ERRORS = ("Error creating WebGL context", "WebGL context could not be created", "BindToCurrentSequence failed",
             "Could not create a WebGL context", "GPU process isn't usable", "GPU process exited unexpectedly")


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def run_storyboard_check(sb_path, repo=None):
    """(ok, detail) from Hidden's tools/storyboard_check.py. Missing checker fails closed."""
    repo = repo or REPO
    checker = os.path.join(repo, "tools", "storyboard_check.py")
    if not os.path.isfile(checker):
        return False, "tools/storyboard_check.py missing"
    try:
        p = subprocess.run(["nice", "-n", "19", sys.executable, checker, os.path.abspath(sb_path)],
                           cwd=repo, capture_output=True, text=True, timeout=90)
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, type(e).__name__
    detail = ((p.stdout or "") + (("\n" + p.stderr) if p.stderr else "")).strip()
    return p.returncode == 0, detail[:800]


def _storyboard_check_block(st, stem, sb, h, dry):
    """None if the board may render; otherwise a skip reason (and one deduped alert)."""
    ok, detail = run_storyboard_check(sb)
    if ok:
        return None
    errline = next((ln.strip() for ln in detail.splitlines() if "ERROR" in ln), None)
    if not errline:
        errline = (detail.splitlines() or ["failed"])[0]
    rz.alert(st, "bad_storyboard", f"{stem}:{h[:12]}",
             f"{stem}: storyboard_check failed; not rendering. {errline}",
             severity="error", repeat_hours=24 * 30, dry_run=dry,
             report=dict(detail=detail[:800], sha256=h))
    return f"storyboard_check failed: {errline}"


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
        retry = os.path.join(SB_DIR, stem + ".retry")
        why = _blocked(runs.get(h), retry, stem, h)
        if why:
            skipped.append((stem, why))
            continue
        why = _storyboard_check_block(st, stem, sb, h, dry)
        if why:
            skipped.append((stem, why))
            continue
        ready.append(dict(stem=stem, sb=sb, sha=h, approval=a, retry=retry if runs.get(h) else None, publish_at=""))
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
        retry = os.path.join(SB_DIR, stem + ".retry")
        why = _blocked(runs.get(h), retry, stem, h)
        if why:
            skipped.append((stem, why)); continue
        why = _storyboard_check_block(st, stem, sb, h, dry)
        if why:
            skipped.append((stem, why)); continue
        try:
            pub = str((json.load(open(hs["meta"], encoding="utf-8")) or {}).get("publish_at_kst") or "")
        except (OSError, ValueError, TypeError):
            pub = ""
        ready.append(dict(stem=stem, sb=sb, sha=h, retry=retry if runs.get(h) else None, publish_at=pub,
                          approval=dict(approved_by=a["approved_by"], approved_at=a.get("approved_at", ""), storyboard=f"{stem}.json", sha256=h,
                                        via=f"topic approval {ap}")))
    # earliest publish slot first (no publish date -> after dated ones), then approval time
    ready.sort(key=lambda r: (r.get("publish_at") or "9999", str(r["approval"]["approved_at"])))
    return ready, skipped


def _blocked(prev, retry, stem, h):
    """Why this input hash must not start now (None = may start)."""
    if not prev:
        return None
    st = prev.get("status")
    if st == "running":
        return "already running/interrupted"
    if os.path.exists(retry) and os.path.getmtime(retry) > prev.get("started_ts", 0):
        return None  # manual retry marker always wins
    if st == "retry_wait":
        left = prev.get("next_try_ts", 0) - time.time()
        return None if left <= 0 else f"attempt {prev.get('attempts')}/{MAX_ATTEMPTS} failed ({prev.get('kind')}); retry in {int(left // 60) + 1} min"
    return f"hash {h[:12]} already run (exit {prev.get('exit')}, {prev.get('kind')}); touch {stem}.retry to re-run"


def _last_exit_json(lines):
    """The pipeline prints {"exit": N, ...} as its last JSON line on failure; return N or None."""
    for l in reversed(lines):
        l = l.strip()
        if l.startswith("{") and '"exit"' in l:
            try:
                return json.loads(l).get("exit")
            except ValueError:
                continue
    return None


def classify(code, log_path, out_dir, started_ts):
    """(kind, reason). Never trusts the exit code alone (see module doc)."""
    try:
        text = open(log_path, encoding="utf-8", errors="replace").read()
    except (OSError, TypeError):
        text = ""
    if code == "timeout" or code == "interrupted":
        return "other_fail", f"render {code}"
    printed = _last_exit_json(text.splitlines())
    gl = next((m for m in GL_ERRORS if m in text), None)
    eff = code
    if code == 0 and isinstance(printed, int) and printed != 0:
        eff = printed  # process said 0 but the pipeline reported failure (e.g. SIGCHLD ignored -> returncode lost)
    if gl and eff in (0, 2):
        return "render_fail", f"WebGL/GPU context error in log ({gl})"
    if eff not in KIND:
        return "other_fail", f"exit {code}"
    if eff not in (0, 2):
        return KIND[eff], f"exit {eff}" + (f" (process {code})" if eff != code else "") + (f"; {gl}" if gl else "")
    sp = os.path.join(out_dir, "summary.json")
    try:
        if os.path.getmtime(sp) < started_ts - 1:
            return "render_fail", "summary.json is stale (not written by this run)"
        s = json.load(open(sp, encoding="utf-8"))
    except (OSError, ValueError) as e:
        return "render_fail", f"no summary.json ({type(e).__name__})"
    mp4 = s.get("mp4")
    if not (s.get("duration_s") or 0) > 0:
        return "render_fail", f"zero/missing duration ({s.get('duration_s')})"
    if not mp4 or not os.path.isfile(mp4) or os.path.getsize(mp4) == 0:
        return "render_fail", f"mp4 missing/empty ({mp4})"
    if s.get("qa_pass") is True and eff == 0:
        return "episode_ready", "QA PASS"
    return "qa_fail", f"QA FAIL {s.get('qa_failed')}"


# Same Chrome flags as shotlib/runner.mjs. Run from shotlib/ so 'puppeteer-core' resolves; ~1 s, no page load.
GL_PROBE_JS = """import puppeteer from 'puppeteer-core';
const b = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', headless: true,
  args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
try { const p = await b.newPage(); console.log(await p.evaluate(() => { const c = document.createElement('canvas');
  const g = c.getContext('webgl2') || c.getContext('webgl'); return g ? 'GL_OK ' + g.getParameter(g.VERSION) : 'GL_NO_CONTEXT'; })); }
finally { await b.close(); }"""


def gl_probe():
    """(ok, detail): can headless Chrome create a SwiftShader WebGL context right now? (11/04 11:32 hs_004 failed on this.)"""
    try:
        p = subprocess.run(["nice", "-n", "19", "node", "--input-type=module", "-e", GL_PROBE_JS], cwd=os.path.join(REPO, "shotlib"),
                           capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, type(e).__name__
    out = (p.stdout or "").strip().splitlines()
    ok = p.returncode == 0 and any(l.startswith("GL_OK") for l in out)
    return ok, (out[-1] if out else (p.stderr or "").strip()[-200:]) or f"rc {p.returncode}"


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
    old = runs.get(h) or {}
    manual = bool(item.get("retry") and os.path.exists(item["retry"]))
    attempts = (0 if manual else int(old.get("attempts") or (1 if old else 0))) + 1
    hist = (old.get("history") or []) + ([{k: old.get(k) for k in ("started", "exit", "kind", "reason", "log")}] if old else [])
    started_ts = time.time()
    runs[h] = dict(stem=stem, status="running", started=rz.iso(), started_ts=started_ts, pid=os.getpid(), log=log_path,
                   approved_by=item["approval"]["approved_by"], approved_at=item["approval"]["approved_at"],
                   attempts=attempts, history=hist[-10:])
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
    finish(st, item, h, code, log_path, started_ts, t0)


def _out_dir(stem, sb_path):
    try:
        sid = json.load(open(sb_path, encoding="utf-8")).get("id") or stem
    except (OSError, ValueError):
        sid = stem
    return os.path.join(REPO, "out", sid)


def finish(st, item, h, code, log_path, started_ts, t0=None):
    """Classify a finished/interrupted attempt; schedule a bounded retry or raise exactly one alert."""
    stem = item["stem"]
    runs = st.data.setdefault("runs", {})
    kind, reason = classify(code, log_path, _out_dir(stem, item["sb"]), started_ts)
    ok_like = kind in ("episode_ready", "qa_fail")
    rep = compact(stem, item["sb"], 0 if ok_like else 12, log_path)
    rep.update(exit=code, reason=reason)
    r = runs[h]
    r.update(exit=code, finished=rz.iso(), kind=kind, reason=reason)
    if t0 is not None:
        r["wall_s"] = round(time.time() - t0, 1)
    att = int(r.get("attempts") or 1)
    if kind in RETRYABLE and att < MAX_ATTEMPTS:
        r.update(status="retry_wait", next_try_ts=time.time() + RETRY_DELAY_S)
        rz.log(NAME, f"attempt {att}/{MAX_ATTEMPTS} failed: {stem} {kind} ({reason}); retry in {RETRY_DELAY_S // 60} min")
        st.save()
        return kind
    r["status"] = "done"
    msg = {"episode_ready": f"{stem}: QA PASS, {rep.get('duration_s')} s, {rep.get('mp4')}",
           "qa_fail": f"{stem}: QA FAIL {rep.get('qa_failed')}, video at {rep.get('mp4')}"}.get(
        kind, f"{stem}: {kind} after {att} attempt(s) - {reason}; see log_tail (touch {stem}.retry to re-run)")
    rz.alert(st, kind, f"{stem}:{h[:12]}" + (f":a{att}" if kind != "episode_ready" else ""), msg,
             severity="info" if kind == "episode_ready" else "error", repeat_hours=24 * 365, report=rep, sha256=h, attempts=att)
    st.save()
    return kind


def cycle(st, dry):
    hold = os.path.join(rz.ROOT, "state", "hidden_render_hold")
    if os.path.exists(hold):
        rz.log(NAME, "hold: hidden_render_hold present")
        st.heartbeat(result="held", reason="hidden_render_hold present", dry_run=dry)
        return
    runs = st.data.setdefault("runs", {})
    for h, r in list(runs.items()):  # a 'running' entry from a dead watcher = interrupted render (counts as one attempt)
        if r.get("status") == "running" and r.get("pid") != os.getpid() and not _pid_alive(r.get("pid")):
            if dry:
                continue
            sb = os.path.join(SB_DIR, r["stem"] + ".json")
            finish(st, dict(stem=r["stem"], sb=sb), h, "interrupted", r.get("log"), r.get("started_ts", 0))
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
    ok, gl = gl_probe()
    if not ok:  # transient GPU-process/context failure (memory pressure): wait, do not burn a render attempt
        n = st.data["gl_probe_fails"] = st.data.get("gl_probe_fails", 0) + 1
        rz.log(NAME, f"yield: WebGL probe failed ({rz.scrub(gl)[:200]}), consecutive={n}")
        if n >= 3:
            rz.alert(st, "webgl_unavailable", "probe", f"headless Chrome cannot create a WebGL context ({n} checks in a row): {rz.scrub(gl)[:200]}",
                     severity="error", repeat_hours=24, queue=[r["stem"] for r in ready])
        st.heartbeat(result="yielded", reason="webgl_probe_failed", detail=rz.scrub(gl)[:200], queue=[r["stem"] for r in ready])
        return
    st.data["gl_probe_fails"] = 0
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


def _pid_alive(pid):
    try:
        os.kill(int(pid), 0)
    except (OSError, TypeError, ValueError):
        return False
    try:  # same pid reused by another program?
        return "hidden_render_watch" in open(f"/proc/{int(pid)}/cmdline").read()
    except OSError:
        return False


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
