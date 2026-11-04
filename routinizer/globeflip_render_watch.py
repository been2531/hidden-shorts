#!/usr/bin/env python3
"""GlobeFlip render watcher: renders APPROVED GlobeFlip topics with the episode's own existing renderer, then writes the
automatic QC pass file the unified uploader needs. Never uploads, never sets thumbnails, never runs flipcut_sync.sh.

Every --interval s (default 600):
  For every topic approval /home/box/routinizer/approvals/globeflip/<topic_id>.approved.json (topic_id = episode folder
  slug under country/), the episode is a candidate when:
    - not uploaded yet (no upload.json id), meta.doNotUploadReason irrelevant (render only),
    - the AI step outputs it needs exist (rz_ai_queue.globeflip_status: script present; flipcut also needs meta.json with
      the fields flipcut's meta stage requires, else that stage fails),
    - a known render entrypoint exists (see FAMILY) -- otherwise it is skipped as "no render entrypoint" (idle, no guess),
    - its input hash (ggt shim + spec + lines + factcheck + tts takes) was never run, or is in retry_wait, or <slug>/.render_retry is
      newer than the last run.
  Earliest publishAt first, ONE render at a time: shares locks/hidden_render.run.lock with hidden_render_watch, yields to
  rz.box_busy() (any flipcut/geo_template/ffmpeg/blender/amp render), rz_loadgate, and the blackout windows.

RENDERER (GlobeFlip 11/04 answer): only flipcut episodes are rendered automatically.
  flipcut  country/<slug>/ggt/{ep_ggt.py,episode.json,lines.json}
           -> nice 19 venv-map python geo_template/flipcut.py build <slug> --release   (never --sync)
           QC  = exit 0 AND ggt/qc/flipcut_stages.json written by this run: NO stage with ok=false, every stage spec..package
                 ok/cached in this build (incl. flipcut's own qc stage), preflight PASS AND the mp4 the package stage wrote
                 (read from the package stage note; not a fixed pattern) fresh, non-empty, ffprobe duration in range with audio.
  lean     country/<slug>/render_*.py episodes are NOT auto-run (skip + log); Shorts Studio renders those by hand.
Result: episode_ready -> <mp4>.qc.json {qa_pass: true, video_sha256, ...} (rz_youtube_upload finds <video>.qc.json);
        qa_fail -> <mp4>.qc.json qa_pass false (a stale pass can never survive a failed re-render) + ONE alert, no retry;
        render_fail / other_fail -> retried (MAX_ATTEMPTS per input hash, RETRY_DELAY_S apart), ONE alert on the last.

  globeflip_render_watch.py --once --dry-run   # what it would render now; renders nothing, writes nothing
  globeflip_render_watch.py --interval 600     # LIVE loop (supervisor)
"""
import argparse, fcntl, glob, hashlib, json, os, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import rz_common as rz  # noqa: E402
import rz_loadgate as gate  # noqa: E402
import rz_ai_queue as aiq  # noqa: E402

NAME = "globeflip_render"
HERE = os.path.dirname(os.path.realpath(__file__))
CONFIG = os.environ.get("GF_RENDER_CONFIG", os.path.join(HERE, "globeflip_render_config.json"))
APPROVALS = os.path.join(rz.ROOT, "approvals", "globeflip")
LOG_DIR = os.path.join(rz.ROOT, "logs", "globeflip_render")
RUN_LOCK = os.path.join(rz.ROOT, "locks", "hidden_render.run.lock")   # shared: one heavy render on the box at a time
TIMEOUT_S = int(os.environ.get("GF_RENDER_TIMEOUT", 5400))
MAX_ATTEMPTS = int(os.environ.get("GF_RENDER_MAX_ATTEMPTS", 3))
RETRY_DELAY_S = int(os.environ.get("GF_RENDER_RETRY_DELAY", 900))
RETRYABLE = ("render_fail", "other_fail")
FC_STAGES = ("spec", "tts", "maps", "assets", "build", "factcheck", "thumb", "preflight", "render", "mix", "qc", "meta", "package")
CONTENT_STAGES = ("spec", "maps", "assets", "factcheck", "preflight", "mix", "meta")   # failure = content problem, no retry
GL_ERRORS = ("Error creating WebGL context", "WebGL context could not be created", "GPU process isn't usable")


def cfg():
    c = dict(ep_root=aiq.GF, flipcut="/workspace/next6/eng_test/geo_template/flipcut.py", py_map="/workspace/venv-map/bin/python",
             py_kokoro="/workspace/venv-kokoro/bin/python", takes="/workspace/next6/eng_test/tools/takes_nolock.py",
             release=True, length_s=[10, 180], blackout_kst=[])
    try:
        c.update(json.load(open(CONFIG, encoding="utf-8")))
        c["_ok"] = True
    except (OSError, ValueError) as e:
        c["_ok"] = False; c["_err"] = type(e).__name__
    c["ep_root"] = os.environ.get("GF_EP_ROOT", c["ep_root"])
    return c


def _j(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def lean_script(ep):
    for f in sorted(glob.glob(os.path.join(ep, "render_*.py"))):
        try:
            src = open(f, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        if "--preflight" in src and "--render" in src:
            return f
    return None


def family(ep):
    """('flipcut', ggt dir) or (None, skip reason). Lean render_*.py episodes are never auto-run (GlobeFlip 11/04)."""
    g = os.path.join(ep, "ggt")
    if all(os.path.isfile(os.path.join(g, f)) for f in ("ep_ggt.py", "episode.json", "lines.json")):
        return "flipcut", g
    if lean_script(ep):
        return None, f"lean renderer {os.path.basename(lean_script(ep))} is not auto-run (only flipcut.py episodes); render it by hand"
    return None, "no render entrypoint (need ggt/{ep_ggt.py,episode.json,lines.json} for flipcut.py build)"


def input_files(fam, ep, detail):
    return [os.path.join(detail, f) for f in ("ep_ggt.py", "episode.json", "lines.json", "FACTCHECK.json", "tts/takes.json")]


def input_hash(fam, ep, detail):
    h = hashlib.sha256(fam.encode())
    for p in input_files(fam, ep, detail):
        h.update(p.encode())
        if os.path.isfile(p):
            h.update(open(p, "rb").read())
    return h.hexdigest()


def stages_path(ep):
    return os.path.join(ep, "ggt", "qc", "flipcut_stages.json")


def package_mp4(ep, stages=None):
    """The mp4 flipcut's package stage wrote: its note lists paths relative to the episode folder (fc_post.package)."""
    s = stages if stages is not None else (_j(stages_path(ep)) or {})
    for tok in str((s.get("package") or {}).get("note") or "").split():
        if tok.endswith(".mp4"):
            return os.path.normpath(tok if os.path.isabs(tok) else os.path.join(ep, tok))
    return None


def _blocked(prev, retry, h):
    if not prev:
        return None
    st = prev.get("status")
    if st == "running":
        return "already running/interrupted"
    if os.path.exists(retry) and os.path.getmtime(retry) > prev.get("started_ts", 0):
        return None
    if st == "retry_wait":
        left = prev.get("next_try_ts", 0) - time.time()
        return None if left <= 0 else f"attempt {prev.get('attempts')}/{MAX_ATTEMPTS} failed ({prev.get('kind')}); retry in {int(left // 60) + 1} min"
    return f"inputs {h[:12]} already run ({prev.get('kind')}); touch .render_retry in the episode folder to re-run"


def candidates(st):
    c = cfg(); runs = st.data.setdefault("runs", {})
    ready, skipped = [], []
    for ap in sorted(glob.glob(os.path.join(APPROVALS, "*.approved.json"))):
        a = _j(ap) or {}
        tid = a.get("topic_id")
        if not tid or not a.get("approved_by") or a.get("channel", "globeflip") != "globeflip":
            continue
        ep = os.path.join(c["ep_root"], tid)
        if not os.path.isdir(ep):
            skipped.append((tid, f"episode folder {ep} missing (AI script step)")); continue
        up = _j(os.path.join(ep, "upload.json")) or {}
        if up.get("id"):
            skipped.append((tid, f"already uploaded {up['id']}")); continue
        s = aiq.globeflip_status(tid)
        if "script" in s["needs"]:
            skipped.append((tid, "waiting for AI step ['script']")); continue
        fam, detail = family(ep)
        if not fam:
            skipped.append((tid, detail)); continue
        meta = _j(os.path.join(ep, "meta.json"))
        if fam == "flipcut":
            miss = [k for k in aiq.FC_META_REQ if not (meta or {}).get(k) and (meta or {}).get(k) is not False]
            if miss:
                skipped.append((tid, f"waiting for AI step ['metadata'] (flipcut meta stage needs {miss})")); continue
        h = input_hash(fam, ep, detail)
        retry = os.path.join(ep, ".render_retry")
        why = _blocked(runs.get(h), retry, h)
        if why:
            skipped.append((tid, why)); continue
        ready.append(dict(tid=tid, ep=ep, fam=fam, detail=detail, sha=h, retry=retry if runs.get(h) else None,
                          mp4=package_mp4(ep), publish_at=str((meta or {}).get("publishAt") or ""),
                          approval=dict(approved_by=a["approved_by"], approved_at=a.get("approved_at", ""), file=ap)))
    ready.sort(key=lambda r: (r["publish_at"] or "9999", str(r["approval"]["approved_at"])))
    return ready, skipped


def commands(item, c):
    """[(label, argv, cwd, env_extra)]: the episode's own flipcut pipeline, gated + nice 19. Never --sync."""
    argv = ["nice", "-n", "19", c["py_map"], c["flipcut"], "build", item["tid"]] + (["--release"] if c.get("release", True) else [])
    return [("flipcut build", argv, os.path.dirname(os.path.dirname(c["flipcut"])), {})]


def probe(mp4):
    try:
        p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type", "-of", "json", mp4],
                           capture_output=True, text=True, timeout=60)
        j = json.loads(p.stdout or "{}")
        return float((j.get("format") or {}).get("duration") or 0), [s.get("codec_type") for s in j.get("streams", [])]
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return 0.0, []


def _video_ok(mp4, started_ts, length):
    if not mp4 or not os.path.isfile(mp4) or os.path.getsize(mp4) == 0:
        return "render_fail", f"mp4 missing/empty ({mp4})", None
    if os.path.getmtime(mp4) < started_ts - 1:
        return "render_fail", f"mp4 is stale (not written by this run): {mp4}", None
    dur, kinds = probe(mp4)
    if not dur > 0:
        return "render_fail", f"zero/unreadable duration ({mp4})", None
    if "audio" not in kinds:
        return "qa_fail", "no audio stream", dict(duration_s=dur, streams=kinds)
    if not (length[0] <= dur <= length[1]):
        return "qa_fail", f"duration {dur:.2f}s outside {length[0]}-{length[1]}s", dict(duration_s=dur, streams=kinds)
    return None, None, dict(duration_s=round(dur, 2), streams=kinds)


def classify(item, code, log_path, started_ts, c=None):
    """(kind, reason, checks). Never trusts the exit code alone. Sets item['mp4'] to the package stage's mp4 when known."""
    c = c or cfg()
    text = ""
    try:
        text = open(log_path, encoding="utf-8", errors="replace").read()
    except (OSError, TypeError):
        pass
    s = _j(stages_path(item["ep"])) or {}
    item["mp4"] = package_mp4(item["ep"], s) or item.get("mp4")   # on failure: the previous package mp4 (its old pass is revoked)
    if code in ("timeout", "interrupted"):
        return "other_fail", f"render {code}", {}
    gl = next((m for m in GL_ERRORS if m in text), None)
    if code != 0:
        st = next((x for x in CONTENT_STAGES + ("qc",) if f"stage {x} failed" in text), None)
        if st:
            return ("bad_input" if st in ("spec", "maps", "assets") else "qa_fail"), f"flipcut stage {st} failed (exit {code})", {}
        return "render_fail", f"exit {code}" + (f"; {gl}" if gl else ""), {}
    try:
        if os.path.getmtime(stages_path(item["ep"])) < started_ts - 1:
            return "render_fail", "flipcut_stages.json is stale (not written by this run)", {}
    except OSError:
        return "render_fail", "no flipcut_stages.json", {}
    failed = sorted(k for k, v in s.items() if not k.startswith("_") and isinstance(v, dict) and v.get("ok") is False)
    if failed:
        return "qa_fail", f"flipcut stage(s) failed: {failed}", {}
    lb = {x.get("stage"): x.get("status") for x in (s.get("_last_build") or {}).get("stages", [])}
    bad = [k for k in FC_STAGES if lb.get(k) not in ("ok", "cached") or not (s.get(k) or {}).get("ok")]
    if bad:
        return "render_fail", f"flipcut stages not ok in this build: {bad}", {}
    fc = str((s.get("factcheck") or {}).get("note", ""))
    if fc.startswith("WARN"):
        return "qa_fail", f"factcheck draft warnings: {fc[:160]}", {}
    if not str((s.get("preflight") or {}).get("note", "")).startswith("PASS"):
        return "qa_fail", "preflight not PASS", {}
    if gl:
        return "render_fail", f"WebGL/GPU context error in log ({gl})", {}
    if not package_mp4(item["ep"], s):
        return "render_fail", f"package stage wrote no mp4 (note: {str((s.get('package') or {}).get('note'))[:120]})", {}
    checks = dict(stages={k: lb.get(k) for k in FC_STAGES}, factcheck=fc[:160], preflight=s["preflight"].get("note"),
                  qc_stage=(s.get("qc") or {}).get("note"), package=(s.get("package") or {}).get("note"))
    k, why, v = _video_ok(item["mp4"], started_ts, c.get("length_s", [10, 180]))
    if k:
        return k, why, dict(checks, **(v or {}))
    return "episode_ready", "QC PASS", dict(checks, **v)


def write_qc(item, kind, reason, checks, log_path, dry=False):
    mp4 = item["mp4"]
    if not mp4 or not os.path.isfile(mp4):
        return None
    rec = dict(qa_pass=kind == "episode_ready", kind=kind, reason=reason, mp4=os.path.abspath(mp4), video_sha256=sha256(mp4),
               video_bytes=os.path.getsize(mp4), video_mtime=int(os.path.getmtime(mp4)), topic_id=item["tid"], family=item["fam"],
               input_sha256=item["sha"], checks=checks, render_log=log_path, by="routinizer globeflip_render_watch", at=rz.iso())
    path = mp4 + ".qc.json"
    if not dry:
        rz.atomic_write_json(path, rec)
    return path


def render(st, item):
    c = cfg(); os.makedirs(LOG_DIR, exist_ok=True)
    tid, h = item["tid"], item["sha"]
    log_path = os.path.join(LOG_DIR, f"{tid}_{h[:12]}_{rz.now().astimezone(rz.KST):%Y%m%d_%H%M}.log")
    runs = st.data.setdefault("runs", {}); old = runs.get(h) or {}
    manual = bool(item.get("retry") and os.path.exists(item["retry"]))
    attempts = (0 if manual else int(old.get("attempts") or (1 if old else 0))) + 1
    hist = (old.get("history") or []) + ([{k: old.get(k) for k in ("started", "exit", "kind", "reason", "log")}] if old else [])
    started_ts = time.time()
    runs[h] = dict(tid=tid, ep=item["ep"], fam=item["fam"], detail=item["detail"], mp4=item["mp4"], status="running", started=rz.iso(),
                   started_ts=started_ts, pid=os.getpid(), log=log_path, approved_by=item["approval"]["approved_by"], attempts=attempts,
                   history=hist[-10:])
    st.save()
    if manual:
        os.remove(item["retry"])
    code = 0
    with open(log_path, "w", encoding="utf-8") as lf:
        for label, argv, cwd, extra in commands(item, c):
            rz.log(NAME, "RUN", tid, label, "->", log_path)
            lf.write(f"[{label}] $ {' '.join(argv)}\n"); lf.flush()
            env = dict(gate.gated_env(), **extra)
            try:
                code = subprocess.run(argv, cwd=cwd, stdout=lf, stderr=subprocess.STDOUT, timeout=TIMEOUT_S, env=env).returncode
            except subprocess.TimeoutExpired:
                code = "timeout"
            lf.write(f"\n[{label}] exit {code}\n"); lf.flush()
            if code != 0:
                break
    return finish(st, item, h, code, log_path, started_ts)


def finish(st, item, h, code, log_path, started_ts):
    kind, reason, checks = classify(item, code, log_path, started_ts)
    r = st.data["runs"][h]
    r.update(exit=code, finished=rz.iso(), kind=kind, reason=reason, checks=checks)
    att = int(r.get("attempts") or 1)
    if kind in RETRYABLE and att < MAX_ATTEMPTS:
        r.update(status="retry_wait", next_try_ts=time.time() + RETRY_DELAY_S)
        rz.log(NAME, f"attempt {att}/{MAX_ATTEMPTS} failed: {item['tid']} {kind} ({reason}); retry in {RETRY_DELAY_S // 60} min")
        st.save(); return kind
    r["status"] = "done"
    qc = write_qc(item, kind, reason, checks, log_path) if kind in ("episode_ready", "qa_fail") else None
    r["qc_file"] = qc
    tail = []
    if kind != "episode_ready":
        try:
            tail = [rz.scrub(l)[:300] for l in open(log_path, encoding="utf-8", errors="replace").read().splitlines()[-20:]]
        except (OSError, TypeError):
            pass
    mf = (_j(os.path.join(item["ep"], "meta.json")) or {}).get("file")
    note = "" if not mf or os.path.abspath(mf) == os.path.abspath(item.get("mp4") or "") else f" NOTE meta.file is {mf}, not the packaged mp4 - the uploader refuses until meta.file points to it"
    msg = {"episode_ready": f"globeflip/{item['tid']}: QC PASS {checks.get('duration_s')} s -> {item['mp4']} (qc {qc}); auto-upload takes it from here (private-first, Mon/Wed/Fri 10:00 KST gate){note}",
           "qa_fail": f"globeflip/{item['tid']}: QC FAIL - {reason}; video {item['mp4']} (qc {qc}). Fix inputs and they re-render (new input hash)"}.get(
        kind, f"globeflip/{item['tid']}: {kind} after {att} attempt(s) - {reason}; touch {item['ep']}/.render_retry to re-run")
    rz.alert(st, kind if kind != "episode_ready" else "gf_episode_ready", f"globeflip:{item['tid']}:{h[:12]}" + (f":a{att}" if kind != "episode_ready" else ""),
             msg, severity="info" if kind == "episode_ready" else "error", repeat_hours=24 * 365, log=log_path, log_tail=tail, attempts=att)
    st.save(); return kind


def blackout(now=None):
    c = cfg()
    if not c["_ok"]:
        return f"config unreadable ({c['_err']})"
    t = (now or rz.now()).astimezone(rz.KST); hm = t.strftime("%H:%M")
    for w in c.get("blackout_kst", []):
        if t.isoweekday() in w.get("days", []) and w["start"] <= hm < w["end"]:
            return f"{w.get('name', 'blackout')} {w['start']}-{w['end']} KST"
    return None


def _pid_alive(pid):
    try:
        os.kill(int(pid), 0)
        return "globeflip_render_watch" in open(f"/proc/{int(pid)}/cmdline").read()
    except (OSError, TypeError, ValueError):
        return False


def cycle(st, dry):
    runs = st.data.setdefault("runs", {})
    for h, r in list(runs.items()):
        if r.get("status") == "running" and r.get("pid") != os.getpid() and not _pid_alive(r.get("pid")) and not dry:
            finish(st, dict(tid=r["tid"], ep=r["ep"], fam=r["fam"], detail=r["detail"], mp4=r["mp4"], sha=h), h, "interrupted", r.get("log"), r.get("started_ts", 0))
    ready, skipped = candidates(st)
    for tid, why in skipped:
        rz.log(NAME, "skip", tid, "-", why)
    if not ready:
        st.heartbeat(result="nothing_to_render", skipped=len(skipped), dry_run=dry); return None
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
        rz.log(NAME, f"WOULD RENDER {item['tid']} via {' '.join(commands(item, cfg())[0][1][4:])}"
                     + (f" - box busy now ({why}), would wait" if busy else " now"), f"queue={[r['tid'] for r in ready]}")
        st.heartbeat(result="dry_run", would_render=item["tid"], busy=why if busy else None); return item
    if busy:
        rz.log(NAME, "yield:", why); st.heartbeat(result="yielded", reason=why, queue=[r["tid"] for r in ready]); return None
    os.makedirs(os.path.dirname(RUN_LOCK), exist_ok=True)
    with open(RUN_LOCK, "a+") as lk:
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            st.heartbeat(result="run_lock_busy"); return None
        st.heartbeat(result="rendering", topic=item["tid"])
        render(st, item)
    st.heartbeat(result="rendered", topic=item["tid"], kind=runs[item["sha"]].get("kind")); return item


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true"); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--interval", type=int, default=600)
    a = ap.parse_args()
    with rz.SingleInstance(NAME + ("_dry" if a.dry_run else "")):
        st = rz.State(NAME + ("_dry" if a.dry_run else ""))
        if a.dry_run:
            live = _j(os.path.join(rz.ROOT, "state", NAME + ".json")) or {}
            st.data["runs"] = live.get("runs", {})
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
