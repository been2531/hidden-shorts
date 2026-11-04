"""Dry test (no render, no network): hidden_render_watch result classification + bounded retry.
Regression for hs_004 11/04 11:32 KST: process returncode read as 0 (SIGCHLD ignored) while the pipeline printed
{"exit": 11, ... WebGL context ...} and wrote no summary.json -> must be render_fail + retry, never episode_ready."""
import json, os, signal, subprocess, sys, tempfile, time
T = tempfile.mkdtemp(); os.environ["ROUTINIZER_HOME"] = T; os.environ["HS_REPO"] = T + "/hs"
os.environ["HS_RENDER_RETRY_DELAY"] = "0"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
signal.signal(signal.SIGCHLD, signal.SIG_IGN)   # what the supervisor hands down ...
import rz_common as rz                            # ... and what rz_common must undo on import
import hidden_render_watch as w
fails = []
def check(lbl, got, want):
    ok = got == want; print(f"{'ok ' if ok else 'BAD'} {lbl}: {got!r}" + ("" if ok else f" (want {want!r})"))
    ok or fails.append(lbl)

check("SIGCHLD restored by rz_common", signal.getsignal(signal.SIGCHLD), signal.SIG_DFL)
check("child returncode survives", subprocess.run([sys.executable, "-c", "raise SystemExit(11)"]).returncode, 11)

OUT = T + "/hs/out/hs_x"; os.makedirs(OUT); os.makedirs(T + "/hs/storyboards"); LOG = T + "/r.log"
SB = T + "/hs/storyboards/hs_x.json"; json.dump(dict(id="hs_x"), open(SB, "w"))
GL = '{"exit": 11, "error": "shot render failed rc=0: [{\'ok\': False, \'error\': \'Error: THREE.WebGLRenderer: Error creating WebGL context.\'}]"}\n'
def run(log_text, code, summary=None, mp4_bytes=b"v", started=None):
    open(LOG, "w").write(log_text)
    for f in ("summary.json", "hs_x.mp4"):
        if os.path.exists(f"{OUT}/{f}"): os.rename(f"{OUT}/{f}", f"{OUT}/{f}.{time.time_ns()}")
    if summary is not None:
        if mp4_bytes is not None: open(f"{OUT}/hs_x.mp4", "wb").write(mp4_bytes)
        json.dump(dict(dict(mp4=f"{OUT}/hs_x.mp4"), **summary), open(f"{OUT}/summary.json", "w"))
    return w.classify(code, LOG, OUT, started if started is not None else time.time() - 5)[0]

check("hs_004 case: rc 0 + printed exit 11 + WebGL", run(GL, 0), "render_fail")
check("rc 11", run(GL, 11), "render_fail")
check("rc 0, no summary", run("ok\n", 0), "render_fail")
check("rc 0, zero duration", run("ok\n", 0, dict(qa_pass=True, duration_s=0)), "render_fail")
check("rc 0, empty mp4", run("ok\n", 0, dict(qa_pass=True, duration_s=40.1), mp4_bytes=b""), "render_fail")
check("rc 0, stale summary", run("ok\n", 0, dict(qa_pass=True, duration_s=40.1), started=time.time() + 60), "render_fail")
check("rc 0 + WebGL error in log, summary ok", run("THREE.WebGLRenderer: Error creating WebGL context.\n", 0, dict(qa_pass=True, duration_s=40.1)), "render_fail")
check("rc 0, QA pass, 40 s mp4", run("# hs_x PASS\n", 0, dict(qa_pass=True, duration_s=40.1)), "episode_ready")
check("rc 2, QA fail", run("# QA FAIL\n", 2, dict(qa_pass=False, duration_s=40.1, qa_failed=["lufs"])), "qa_fail")
check("rc 10", run('{"exit": 10, "error": "bad"}\n', 10), "bad_storyboard")
check("timeout", run("", "timeout"), "other_fail")

# bounded retry: 3 attempts per hash, only the last one alerts
st = rz.State("hidden_render"); runs = st.data.setdefault("runs", {}); h = "ab" * 32
item = dict(stem="hs_x", sb=SB, sha=h, approval=dict(approved_by="T", approved_at="x"))
kinds = []
for i in range(3):
    runs[h] = dict(stem="hs_x", status="running", started_ts=time.time(), attempts=i + 1, log=LOG)
    open(LOG, "w").write(GL)
    kinds.append((w.finish(st, item, h, 0, LOG, time.time()), runs[h]["status"]))
    if i < 2:
        check(f"attempt {i + 1} -> may start again", w._blocked(runs[h], SB + ".retry", "hs_x", h), None)
check("statuses", [k[1] for k in kinds], ["retry_wait", "retry_wait", "done"])
al = [json.loads(l) for l in open(T + "/alerts.jsonl")] if os.path.exists(T + "/alerts.jsonl") else []
check("exactly one alert, after attempt 3", [(a["kind"], a.get("attempts")) for a in al], [("render_fail", 3)])
check("done hash stays blocked", bool(w._blocked(runs[h], SB + ".retry", "hs_x", h)), True)
print("FAIL" if fails else "ALL OK", fails)
sys.exit(1 if fails else 0)
