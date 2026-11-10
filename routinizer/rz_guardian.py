#!/usr/bin/env python3
"""Keep the Routinizer supervisor alive after a box reboot or process kill.

No cron/systemd on this box. ~/.bashrc (before the interactive guard) runs
`rz_guardian.py --ensure` and `supervisor.py --ensure`. The guardian loop then
restarts supervisor if it dies. Individual loops are still restarted by
supervisor itself.

On a successful supervisor restart: queue a ⚠️ (21:00 digest) via notify_telegram.
On a failed restart, or more than N supervisor restarts in an hour: send ❌ immediately.

Also watches wake queues (ai_queue/*, state/notify_*.jsonl). Queue lines are never
expired here (kept until relayed/handled, >= 8 days). If unrelayed/unhandled items
are older than ~8 h, send exactly one ⚠️ per usage week (week starts Tuesday 11:40 KST):
title '사용량 소진, 리셋 후 재시도'. After the reset, one drain-check nudge if items
still sit (no spam).

CLI: rz_guardian.py [--interval 60] [--once] [--dry-run]
     rz_guardian.py --ensure
"""
from __future__ import annotations

import argparse, datetime as dt, glob, json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import rz_common as rz  # noqa: E402
import notify_telegram as NT  # noqa: E402
import supervisor as SV  # noqa: E402

NAME = "rz_guardian"
KST = rz.KST
ROOT = rz.ROOT
LOCK = os.path.join(ROOT, "locks", "rz_guardian.lock")
STATE = os.path.join(ROOT, "state", "rz_guardian.json")
HB = os.path.join(ROOT, "state", "rz_guardian.heartbeat.json")
LOG = os.path.join(ROOT, "logs", "rz_guardian.log")
NMAX = 3
STALE_S = 8 * 3600
NUDGE_AFTER_S = 45 * 60
RESET_WD, RESET_H, RESET_M = 2, 11, 40  # Tuesday 11:40 KST
SUPERVISOR_PY = os.path.join(HERE, "supervisor.py")
QDIR = os.path.join(ROOT, "ai_queue")
NOTIFY_GLOB = os.path.join(ROOT, "state", "notify_*.jsonl")


def load_state():
    try:
        return json.load(open(STATE, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(st):
    rz.atomic_write_json(STATE, st)


def usage_week_start(now):
    now = now.astimezone(KST)
    delta = (now.isoweekday() - RESET_WD) % 7
    start = (now - dt.timedelta(days=delta)).replace(hour=RESET_H, minute=RESET_M, second=0, microsecond=0)
    if now < start:
        start -= dt.timedelta(days=7)
    return start


def usage_week_id(now):
    return usage_week_start(now).strftime("%Y-%m-%dT%H:%M")


def _parse_ts(rec):
    for k in ("ts", "at", "created_at"):
        v = rec.get(k)
        if not v:
            continue
        try:
            t = dt.datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        except ValueError:
            continue
        if t.tzinfo is None:
            t = t.replace(tzinfo=KST)
        return t.astimezone(KST)
    return None


def _line_count(path):
    try:
        return sum(1 for line in open(path, encoding="utf-8") if line.strip())
    except OSError:
        return 0


def relayed_path(jsonl_path):
    return jsonl_path + ".relayed" if jsonl_path.endswith(".jsonl") else jsonl_path + ".relayed"


def ensure_relayed(jsonl_path):
    """Create a sibling .relayed counter at the current line count so old lines do not fire."""
    rp = jsonl_path.replace(".jsonl", ".relayed") if jsonl_path.endswith(".jsonl") else jsonl_path + ".relayed"
    # user-specified name for stock: state/notify_stock_manager.relayed
    if jsonl_path.endswith("notify_stock_manager.jsonl"):
        rp = os.path.join(os.path.dirname(jsonl_path), "notify_stock_manager.relayed")
    if jsonl_path.endswith("notify_globeflip.jsonl"):
        rp = os.path.join(os.path.dirname(jsonl_path), "notify_globeflip.relayed")
    if not os.path.isfile(rp):
        n = _line_count(jsonl_path) if os.path.isfile(jsonl_path) else 0
        os.makedirs(os.path.dirname(rp) or ".", exist_ok=True)
        with open(rp, "w", encoding="utf-8") as f:
            f.write(str(n) + "\n")
    return rp


def read_relayed(rp):
    try:
        return int(open(rp, encoding="utf-8").read().strip() or "0")
    except (OSError, ValueError):
        return 0


def scan_jsonl_after_cursor(path, now, stale_s=STALE_S):
    rp = ensure_relayed(path)
    cur = read_relayed(rp)
    n = 0
    try:
        lines = [l for l in open(path, encoding="utf-8") if l.strip()]
    except OSError:
        return 0
    for i, line in enumerate(lines):
        if i < cur:
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            rec = {}
        t = _parse_ts(rec) or now
        if (now - t).total_seconds() >= stale_s:
            n += 1
    return n


def scan_statused_queue(path, now, week_start, baseline_ids, stale_s=STALE_S):
    n = 0
    ids = set()
    try:
        fh = open(path, encoding="utf-8")
    except OSError:
        return 0, ids
    for line in fh:
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        iid = rec.get("id") or rec.get("key")
        if iid:
            ids.add(str(iid))
        status = rec.get("status")
        if status in ("done", "dropped"):
            continue
        # append-only event lines without status are handled via .relayed elsewhere
        if "status" not in rec and "needs" not in rec:
            continue
        if iid and str(iid) in baseline_ids:
            continue
        t = _parse_ts(rec)
        if t is None or t < week_start:
            continue
        if (now - t).total_seconds() >= stale_s:
            n += 1
    return n, ids


def discover_queues():
    qs = []
    for p in sorted(glob.glob(NOTIFY_GLOB)):
        if p.endswith(".relayed"):
            continue
        qs.append(("notify", p))
    stock_notify = os.path.join(ROOT, "state", "notify_stock_manager.jsonl")
    if not os.path.isfile(stock_notify):
        # still ensure the specified relay counter exists
        ensure_relayed(stock_notify)
    for p in sorted(glob.glob(os.path.join(QDIR, "*.jsonl"))):
        if ".bak" in os.path.basename(p):
            continue
        qs.append(("ai_queue", p))
    return qs


def stale_report(now, st, stale_s=STALE_S):
    """-> {queue_label: count} for unrelayed/unhandled items older than stale_s."""
    week_start = usage_week_start(now)
    baseline = set(st.get("baseline_pending_ids") or [])
    found = {}
    all_ids = set(baseline)
    for kind, path in discover_queues():
        label = os.path.relpath(path, ROOT) if path.startswith(ROOT) else path
        if kind == "notify":
            n = scan_jsonl_after_cursor(path, now, stale_s=stale_s)
        else:
            # event-log (no status/needs): cursor; statused: pending age
            sample = ""
            try:
                for line in open(path, encoding="utf-8"):
                    if line.strip():
                        sample = line
                        break
            except OSError:
                sample = ""
            rec = {}
            try:
                rec = json.loads(sample) if sample else {}
            except ValueError:
                rec = {}
            if rec and "status" not in rec and "needs" not in rec:
                n = scan_jsonl_after_cursor(path, now, stale_s=stale_s)
            else:
                n, ids = scan_statused_queue(path, now, week_start, baseline, stale_s=stale_s)
                all_ids |= ids
        if n:
            found[label] = n
    if not st.get("baseline_pending_ids"):
        st["baseline_pending_ids"] = sorted(all_ids)
    return found


def queue_label(path):
    p = str(path or "").lower()
    if "stock_manager" in p or "notify_stock" in p:
        return "종목 알림"
    if "globeflip" in p:
        return "GlobeFlip"
    if "hidden" in p:
        return "Hidden Systems"
    if "gymform" in p or "fitness" in p:
        return "GymForm"
    return "대기 작업"


def result_text(found):
    if not found:
        return "대기 항목 없음"
    bits = [f"{queue_label(k)} {v}건" for k, v in sorted(found.items())]
    return "아직 끝나지 않은 작업이 있어요. " + ", ".join(bits)


def send_usage_notice(title, found, dry=False, notify=None):
    item = {
        "status": NT.WARN, "title": title, "bot": "Routinizer",
        "action": "사용량 감시", "result": result_text(found), "todo": "없음",
        "kind": "usage_exhausted", "immediate": True,
    }
    fn = notify or NT.notify
    return fn(item, dry_run=dry, force=True)


def usage_tick(now, st, dry=False, notify=None, stale_s=STALE_S):
    found = stale_report(now, st, stale_s=stale_s)
    week = usage_week_id(now)
    start = usage_week_start(now)
    since = (now - start).total_seconds()
    out = {"week": week, "stale": found, "warned": False, "nudged": False}
    # At most one usage telegram per week (Tue 11:40 boundary). After reset, wait
    # 45 min for queues to drain (nudge if they do not). Exhaustion notice if
    # items are still sitting ~8 h later (or the watcher first sees them then).
    if not found or st.get("last_usage_notice_week") == week:
        return out
    if since >= stale_s:
        send_usage_notice("사용량 소진, 리셋 후 재시도", found, dry=dry, notify=notify)
        st["last_usage_notice_week"] = week
        st["warn_snapshot"] = found
        out["warned"] = True
    elif since >= NUDGE_AFTER_S:
        send_usage_notice("리셋 후 대기열 확인", found, dry=dry, notify=notify)
        st["last_usage_notice_week"] = week
        out["nudged"] = True
    return out


def notify_supervisor_event(ok, detail, dry=False, notify=None):
    # `detail` is kept for the caller/logs; Telegram gets a plain Korean line only.
    if ok:
        item = {
            "status": NT.WARN, "title": "자동 재시작", "bot": "Routinizer",
            "action": "자동 재시작",
            "result": "작업 관리가 멈춰 있어서 다시 시작했어요.",
            "kind": "watcher_restarted",
            "todo": "없음",
        }
        return (notify or NT.notify)(item, dry_run=dry)
    crash = "crash loop" in str(detail or "").lower() or "restarts/h" in str(detail or "")
    item = {
        "status": NT.FAIL, "title": "자동 재시작 실패", "bot": "Routinizer",
        "action": "자동 재시작",
        "result": ("작업 관리가 반복해서 멈춰서 재시작을 멈췄어요."
                   if crash else "작업 관리를 다시 시작하지 못했어요."),
        "kind": "watcher_restart_failed",
        "todo": "상태 확인", "immediate": True,
    }
    return (notify or NT.notify)(item, dry_run=dry, force=True)


def supervisor_alive():
    return SV.running()


def start_supervisor():
    try:
        SV.ensure()
        # ensure() is silent and returns None; re-check
        time.sleep(0.4)
        return supervisor_alive()
    except Exception as e:
        return False


def watch_supervisor(now, st, dry=False, notify=None):
    st.setdefault("sup_restarts", [])
    st["sup_restarts"] = [t for t in st["sup_restarts"] if now.timestamp() - t < 3600]
    if supervisor_alive():
        return {"supervisor": "ok"}
    if dry:
        return {"supervisor": "dead", "dry_run": True}
    if len(st["sup_restarts"]) >= NMAX:
        notify_supervisor_event(False, f"supervisor crash loop ({len(st['sup_restarts'])} restarts/h)", dry=dry, notify=notify)
        return {"supervisor": "crashloop"}
    ok = start_supervisor()
    st["sup_restarts"].append(now.timestamp())
    if ok:
        notify_supervisor_event(True, "supervisor was missing; restarted", dry=dry, notify=notify)
        return {"supervisor": "restarted"}
    notify_supervisor_event(False, "supervisor restart failed", dry=dry, notify=notify)
    return {"supervisor": "failed"}


def tick(dry=False, now=None, notify=None):
    now = now or dt.datetime.now(KST)
    if now.tzinfo is None:
        now = now.replace(tzinfo=KST)
    st = load_state()
    # seed stock + globeflip relay counters on every tick (idempotent)
    ensure_relayed(os.path.join(ROOT, "state", "notify_stock_manager.jsonl"))
    if os.path.isfile(os.path.join(ROOT, "state", "notify_globeflip.jsonl")):
        ensure_relayed(os.path.join(ROOT, "state", "notify_globeflip.jsonl"))
    sup = watch_supervisor(now, st, dry=dry, notify=notify)
    usage = usage_tick(now, st, dry=dry, notify=notify)
    if not dry:
        save_state(st)
        rz.atomic_write_json(HB, {"at": rz.iso(), "pid": os.getpid(), "supervisor": sup, "usage_week": usage.get("week")})
    return {"supervisor": sup, "usage": {k: usage[k] for k in ("week", "stale", "warned", "nudged")}}


def running():
    try:
        with open(LOCK, "a+") as lk:
            import fcntl
            fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(lk, fcntl.LOCK_UN)
            return False
    except BlockingIOError:
        return True
    except OSError:
        return True


def ensure():
    try:
        if running():
            return
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        lf = open(LOG, "a")
        subprocess.Popen(["nice", "-n", "10", sys.executable, "-u", os.path.realpath(__file__)],
                         cwd=ROOT, stdin=subprocess.DEVNULL, stdout=lf, stderr=subprocess.STDOUT,
                         start_new_session=True, close_fds=True)
    except Exception:
        pass


def loop(interval=60, dry=False):
    import fcntl
    os.makedirs(os.path.dirname(LOCK), exist_ok=True)
    lk = open(LOCK, "a+")
    try:
        fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return
    lk.seek(0); lk.truncate(); lk.write(str(os.getpid())); lk.flush()
    print(rz.iso(), "guardian started", os.getpid(), flush=True)
    while True:
        try:
            r = tick(dry=dry)
            print(rz.iso(), json.dumps(r, ensure_ascii=False, default=str), flush=True)
        except Exception as e:
            print(rz.iso(), "ERROR", type(e).__name__, rz.scrub(str(e))[:300], flush=True)
        time.sleep(interval)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--interval", type=int, default=60)
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--ensure", action="store_true")
    a = ap.parse_args()
    if a.ensure:
        ensure()
        return
    if a.once:
        print(json.dumps(tick(dry=a.dry_run), ensure_ascii=False, default=str))
        return
    loop(interval=a.interval, dry=a.dry_run)


if __name__ == "__main__":
    main()
