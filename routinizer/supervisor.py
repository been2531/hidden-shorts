#!/usr/bin/env python3
"""Routinizer supervisor: keeps the nohup watchers alive (no cron/systemd on this box).

Every 60 s (nice 10), per watcher in supervisor_config.json:
  - adopt: a live process whose cmdline contains `match` (ignoring --dry-run/--once copies) = running, never double-started
  - missing -> start it detached (own session, stdin /dev/null, stdout+stderr >> log) + `watcher_restarted` alert
  - hung = heartbeat unchanged for > max_awake_hb_age_s of supervisor-awake time (freeze/suspend gaps don't count)
           AND the process has no child processes (a long render is not "hung") -> SIGTERM (then SIGKILL), restart
  - crash loop: > N restarts in the last hour -> stop restarting it, one `watcher_crashloop` alert (clears after 1 h quiet)
  - stale code: the watcher's script, any rz_*.py next to it, its <name>_config.json next to it, or ROOT/channels.json was
           modified after the process started -> restart it (info `watcher_reloaded`, not counted toward crash loop).
           Deferred while the watcher has child processes (never kills a render mid-way). The supervisor re-execs itself
           when supervisor.py changes. (11/04: hidden_render ran pre-rotation code -> KeyError 'time_kst' for 1 h.)
Alerts with severity "error" are also appended to state/alerts_for_routinizer.jsonl (rz_common.alert does the same).
Single instance (locks/supervisor.lock). Heartbeat: state/supervisor.heartbeat.json.

CLI:  supervisor.py            # loop (normally started via --ensure)
      supervisor.py --ensure   # one-shot: start the loop detached if not running; silent, fast, always exit 0
      supervisor.py --status   # short table
      supervisor.py --once     # one supervision pass in the foreground
"""
import fcntl
import json
import os
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
CONFIG = os.environ.get("RZ_SUPERVISOR_CONFIG", os.path.join(HERE, "supervisor_config.json"))
ROOT = os.environ.get("ROUTINIZER_HOME", "/home/box/routinizer")
LOCK = os.path.join(ROOT, "locks", "supervisor.lock")
STATE = os.path.join(ROOT, "state", "supervisor.json")
HB = os.path.join(ROOT, "state", "supervisor.heartbeat.json")
LOG = os.path.join(ROOT, "logs", "supervisor.log")
ALERTS = os.path.join(ROOT, "alerts.jsonl")
ERR_ALERTS = os.path.join(ROOT, "state", "alerts_for_routinizer.jsonl")
CHANNELS = os.path.join(ROOT, "channels.json")


def iso():
    return time.strftime("%Y-%m-%dT%H:%M:%S+09:00", time.localtime())


def log(*a):
    print(f"[{iso()}] [supervisor]", *a, flush=True)


def wjson(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def alert(kind, key, message, severity="warn", **extra):
    rec = dict(at=iso(), watcher="supervisor", kind=kind, key=key, severity=severity, message=message, dry_run=False, **extra)
    for path in [ALERTS] + ([ERR_ALERTS] if severity == "error" else []):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fcntl.flock(f, fcntl.LOCK_UN)
    log("ALERT", kind, key, message)


def procs():
    out = []
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            cmd = open(f"/proc/{pid}/cmdline", "rb").read().replace(b"\0", b" ").decode(errors="replace")
            stat = open(f"/proc/{pid}/stat").read()
            ppid = int(stat.rsplit(")", 1)[1].split()[1])
            if stat.rsplit(")", 1)[1].split()[0] == "Z":
                continue
        except (OSError, IndexError, ValueError):
            continue
        out.append((int(pid), ppid, cmd))
    return out


def find(ps, match):
    return [p for p, _, c in ps if match in c and "--dry-run" not in c and "--once" not in c
            and "supervisor.py" not in c and not c.startswith(("grep", "pgrep", "sh -c", "bash -c", "/bin/sh"))]


def hb_at(cfg_w):
    try:
        return json.load(open(os.path.join(ROOT, cfg_w["heartbeat"]))).get("at")
    except (OSError, ValueError):
        return None


_BOOT = None


def proc_start(pid):
    """Process start time (epoch s) from /proc/<pid>/stat field 22 + btime."""
    global _BOOT
    try:
        if _BOOT is None:
            _BOOT = next(int(l.split()[1]) for l in open("/proc/stat") if l.startswith("btime"))
        ticks = int(open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()[19])
        return _BOOT + ticks / os.sysconf("SC_CLK_TCK")
    except (OSError, ValueError, IndexError, StopIteration):
        return None


def code_files(w):
    """Files whose change means the running watcher is stale: its script, sibling rz_*.py, its <name>_config.json, channels.json."""
    script = next((a for a in w["argv"] if a.endswith(".py")), None)
    if not script:
        return []
    sp = os.path.realpath(os.path.join(w.get("cwd", ROOT), script))
    d = os.path.dirname(sp)
    import glob as _g
    stem = os.path.basename(sp)[:-3].replace("_watch", "").replace("_weekly", "")
    fs = [sp] + sorted(_g.glob(os.path.join(d, "rz_*.py"))) + [os.path.join(d, f"{stem}_config.json"), CHANNELS]
    return list(dict.fromkeys(os.path.realpath(f) for f in fs if os.path.exists(f)))


def stale(w, pid):
    """(newest changed file, its mtime) if any code file is newer than the process, else None."""
    t0 = proc_start(pid)
    if t0 is None:
        return None
    best = None
    for f in code_files(w):
        try:
            m = os.path.getmtime(f)
        except OSError:
            continue
        if m > t0 + 1 and (best is None or m > best[1]):
            best = (f, m)
    return best


def start(w):
    try:
        os.makedirs(os.path.dirname(os.path.join(ROOT, w["log"])), exist_ok=True)
        lf = open(os.path.join(ROOT, w["log"]), "a")
        p = subprocess.Popen(["nice", "-n", "10"] + w["argv"], cwd=w["cwd"], stdin=subprocess.DEVNULL, stdout=lf,
                             stderr=subprocess.STDOUT, start_new_session=True, close_fds=True, preexec_fn=_child_signals)
        lf.close()
        return p.pid
    except Exception as e:  # noqa: BLE001
        alert("watcher_restart_failed", w["name"], f"{w['name']} restart failed: {type(e).__name__}: {str(e)[:160]}",
              severity="error", log=w.get("log"))
        return None


def _child_signals():
    """Children must not inherit our SIGCHLD=SIG_IGN (it makes every subprocess returncode 0 and breaks Chrome/WebGL)."""
    signal.signal(signal.SIGCHLD, signal.SIG_DFL)


def stop(pid):
    try:
        os.kill(pid, signal.SIGTERM)
        for _ in range(20):
            time.sleep(0.5)
            os.kill(pid, 0)
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def load_state():
    try:
        return json.load(open(STATE))
    except (OSError, ValueError):
        return {}


def pass_once(st, awake_dt):
    cfg = json.load(open(CONFIG))
    nmax = cfg.get("crashloop_max_restarts_per_hour", 3)
    ps = procs()
    now = time.time()
    rows = []
    for w in cfg["watchers"]:
        s = st.setdefault(w["name"], dict(restarts=[], awake_since_hb=0, last_hb=None, crashloop=False))
        s["restarts"] = [t for t in s["restarts"] if now - t < 3600]
        pids = find(ps, w["match"])
        hb = hb_at(w)
        if hb != s["last_hb"]:
            s["last_hb"], s["awake_since_hb"] = hb, 0
        else:
            s["awake_since_hb"] += awake_dt
        why = None
        if not pids:
            why = "missing"
        elif s["awake_since_hb"] > w["max_awake_hb_age_s"]:
            kids = [p for p, pp, _ in ps if pp in pids]
            if not kids:
                why = f"hung (heartbeat {hb} unchanged for {int(s['awake_since_hb'])} s awake, no children)"
        reload_why = None
        if not why and pids:
            sf = stale(w, pids[0])
            if sf:
                kids = [p for p, pp, _ in ps if pp in pids]
                if kids:
                    rows.append((w["name"], "stale-deferred(busy)", pids, hb)); continue
                reload_why = f"stale code ({os.path.basename(sf[0])} changed {time.strftime('%H:%M:%S', time.localtime(sf[1]))} after start)"
        if reload_why:
            for p in pids:
                stop(p)
            pid = start(w)
            s["awake_since_hb"] = 0
            alert("watcher_reloaded", w["name"], f"{w['name']}: {reload_why}; restarted as pid {pid}", severity="info", pid=pid, log=w["log"])
            rows.append((w["name"], "reloaded", [pid], hb))
            continue
        if s.get("crashloop") and not s["restarts"]:
            s["crashloop"] = False
        if why and s.get("crashloop"):
            rows.append((w["name"], "CRASHLOOP-held", pids, hb))
            continue
        if why:
            if len(s["restarts"]) >= nmax:
                s["crashloop"] = True
                alert("watcher_crashloop", w["name"], f"{w['name']}: {len(s['restarts'])} restarts in the last hour; supervisor stopped "
                      f"restarting it. Check {w['log']}", severity="error", log=w["log"])
                rows.append((w["name"], "CRASHLOOP", pids, hb))
                continue
            for p in pids:
                stop(p)
            pid = start(w)
            s["restarts"].append(now)
            s["awake_since_hb"] = 0
            if not pid:
                rows.append((w["name"], "start-failed", [], hb))
                continue
            alert("watcher_restarted", w["name"], f"{w['name']} was {why}; restarted as pid {pid}", pid=pid, reason=why, log=w["log"])
            rows.append((w["name"], f"restarted({why.split(' ')[0]})", [pid], hb))
        else:
            rows.append((w["name"], "ok", pids, hb))
    return rows


def loop():
    os.makedirs(os.path.dirname(LOCK), exist_ok=True)
    lk = open(LOCK, "a+")
    try:
        fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return
    lk.seek(0); lk.truncate(); lk.write(str(os.getpid())); lk.flush()
    signal.signal(signal.SIGCHLD, signal.SIG_IGN)  # auto-reap restarted children
    st = load_state()
    interval = json.load(open(CONFIG)).get("interval_s", 60)
    last = time.time()
    log("started pid", os.getpid())
    me = os.path.realpath(__file__)
    my_start = time.time()
    while True:
        try:
            if os.path.getmtime(me) > my_start + 1:   # supervisor.py itself changed: re-exec (lock fd is CLOEXEC -> re-taken)
                log("supervisor.py changed; re-exec")
                os.execv(sys.executable, [sys.executable, "-u", me])
        except OSError:
            pass
        t = time.time()
        awake_dt = min(t - last, interval * 2)  # a freeze/suspend gap counts as at most 2 intervals
        last = t
        try:
            rows = pass_once(st, awake_dt)
            wjson(STATE, st)
            wjson(HB, dict(watcher="supervisor", at=iso(), pid=os.getpid(),
                           watchers={n: dict(status=s, pids=p, heartbeat=h) for n, s, p, h in rows}))
        except Exception as e:  # noqa: BLE001
            log("error", type(e).__name__, str(e)[:200])
        time.sleep(interval)


def running():
    try:
        with open(LOCK, "a+") as lk:
            fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(lk, fcntl.LOCK_UN)
            return False
    except BlockingIOError:
        return True
    except OSError:
        return True  # can't tell -> don't spawn


def ensure():
    try:
        if running():
            return
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        lf = open(LOG, "a")
        subprocess.Popen(["nice", "-n", "10", sys.executable, "-u", os.path.realpath(__file__)], cwd=ROOT,
                         stdin=subprocess.DEVNULL, stdout=lf, stderr=subprocess.STDOUT, start_new_session=True, close_fds=True)
    except Exception:  # noqa: BLE001  never fail the caller's shell
        pass


def status():
    try:
        hb = json.load(open(HB))
    except (OSError, ValueError):
        hb = {}
    print(f"supervisor: {'running' if running() else 'NOT running'} (lock pid {open(LOCK).read().strip() if os.path.exists(LOCK) else '-'}), heartbeat {hb.get('at')}")
    ps = procs()
    for w in json.load(open(CONFIG))["watchers"]:
        pids = find(ps, w["match"])
        print(f"  {w['name']:<22} {'alive ' + ','.join(map(str, pids)) if pids else 'DEAD':<16} hb {hb_at(w)}  "
              f"[{hb.get('watchers', {}).get(w['name'], {}).get('status', '-')}]")


if __name__ == "__main__":
    if "--ensure" in sys.argv:
        ensure()
    elif "--status" in sys.argv:
        status()
    elif "--once" in sys.argv:
        st = load_state()
        for r in pass_once(st, 0):
            print(*r)
        wjson(STATE, st)
    else:
        loop()
