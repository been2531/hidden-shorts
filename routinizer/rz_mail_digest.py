#!/usr/bin/env python3
"""Owner reporting via Telegram (중현 님 2026-11-10: "텔레그램으로 다하는건 어때?").
Reads NEW lines of alerts.jsonl + state/alerts_for_routinizer.jsonl (byte cursors in state/rz_mail_digest.json; first run
starts at the end, history is never notified). Maps each alert through notify_telegram:
  ❌ 실패 / 🙋 결정 필요 -> send immediately (one message each)
  Cover-wait (thumb_needed, cover_needed, thumb_unconfirmed) -> 21:00 KST digest
  even if the status is 🙋 (one per video per day).
  ✅ 완료 / ⚠️ 주의 -> queue, flushed as one daily digest at 21:00 KST (one line per bot)
Weekly per-channel performance summary on Monday 21:00 KST.
Telegram wording is owner-facing only (no paths, commits, commands, or logs);
notify_telegram sanitizes every field including the digest and weekly summary.
Gmail (rz_notify_mail) and serious_for_chat writes are disabled, not deleted.
Skipped: dry_run lines, watcher_reloaded, single watcher_restarted, mail:false.
Dedupe by kind:key. Bodies pass rz_common.scrub (no tokens).
CLI: rz_mail_digest.py [--interval 300] [--once] [--dry-run]"""
import argparse, datetime as dt, json, os, re, shutil, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rz_common as C

ROOT = C.ROOT
SOURCES = {"alerts": os.path.join(ROOT, "alerts.jsonl"), "err": os.path.join(ROOT, "state", "alerts_for_routinizer.jsonl")}
STATE = os.path.join(ROOT, "state", "rz_mail_digest.json")
HB = os.path.join(ROOT, "state", "rz_mail_digest.heartbeat.json")
SERIOUS = os.path.join(ROOT, "state", "serious_for_chat.jsonl")
BATCH_S = 30 * 60
SKIP_KINDS = {"watcher_reloaded"}
ATTACH_MAX = 5 * 1024 * 1024
AUTH_RE = re.compile(r"token|auth|oauth|invalid_grant|reauth|credential|unauthori[sz]ed|401|403 forbidden", re.I)
FAIL_RE = re.compile(r"upload|publish|schedul", re.I)
FAIL_WORD = re.compile(r"fail|refus|error|missing|reject|quota|denied|blocked|unconfirmed", re.I)
SLOT_FIELDS = ("publishAt", "intended_publishAt", "publish_at", "slot", "scheduled_at")
KO = {"rig3d_ready_for_review": "GymForm 결과", "rig3d_needs_ai": "GymForm QC 실패", "auto_uploaded": "업로드",
      "scheduled": "예약", "episode_ready": "에피소드 준비", "gf_episode_ready": "GlobeFlip 준비", "qa_fail": "QC 실패",
      "upload_refused": "업로드 거부", "thumb_needed": "썸네일 필요", "watcher_restarted": "재시작", "watcher_error": "오류"}


def load_state():
    try: return json.load(open(STATE))
    except (OSError, ValueError): return {}


def save_state(st): C.atomic_write_json(STATE, st)


def read_new(st):
    """-> list of (src, rec). Cursor per source = byte offset; reset if the file shrank."""
    out, cur = [], st.setdefault("cursor", {})
    for src, path in SOURCES.items():
        try: size = os.path.getsize(path)
        except OSError: continue
        if src not in cur or cur[src] > size: cur[src] = size if src not in cur else 0
        with open(path, "rb") as f:
            f.seek(cur[src]); data = f.read()
        end = data.rfind(b"\n") + 1; cur[src] += end
        for line in data[:end].splitlines():
            try: out.append((src, json.loads(line)))
            except ValueError: pass
    return out


def _slot_hours(rec, now):
    for k in SLOT_FIELDS:
        v = rec.get(k)
        if isinstance(v, str):
            try: t = dt.datetime.fromisoformat(v.replace("Z", "+00:00"))
            except ValueError: continue
            if t.tzinfo is None: t = t.replace(tzinfo=C.KST)
            return (t - now).total_seconds() / 3600
    return None


def classify(rec, st, now):
    """-> None (skip) | 'serious' | 'normal'."""
    kind, sev = str(rec.get("kind", "")), rec.get("severity", "info")
    if rec.get("dry_run") or rec.get("mail") is False or kind in SKIP_KINDS: return None
    text = f"{kind} {rec.get('message', '')}"
    if kind == "watcher_crashloop": return "serious"
    if kind == "watcher_restarted":
        r = st.setdefault("restarts", {}); ts = [t for t in r.get(rec.get("key", "?"), []) if now.timestamp() - t < 3600]
        ts.append(now.timestamp()); r[rec.get("key", "?")] = ts
        return "serious" if len(ts) >= 3 else None
    if re.search(r"disk|space|ENOSPC|No space left", text, re.I) and sev in ("warn", "error"): return "serious"
    if sev == "error" and AUTH_RE.search(text): return "serious"
    if FAIL_RE.search(kind + " " + str(rec.get("message", ""))[:200]) and (sev == "error" or FAIL_WORD.search(kind)):
        h = _slot_hours(rec, now)
        if h is not None and h <= 48: return "serious"
    return "normal"


def disk_check(st, now):
    u = shutil.disk_usage("/")
    free_gb, pct = u.free / 1e9, 100 * u.used / u.total
    if free_gb < 5 or pct >= 96:
        day = f"{now:%Y%m%d}"
        if st.get("disk_alert_day") != day:
            st["disk_alert_day"] = day
            return {"at": now.isoformat(timespec="seconds"), "watcher": "rz_mail_digest", "kind": "disk_critical", "key": "/",
                    "severity": "error", "message": f"디스크 거의 가득: 여유 {free_gb:.1f} GB ({pct:.0f}% 사용)"}
    return None


def line_of(rec):
    k = rec.get("kind", ""); at = str(rec.get("at", ""))[11:16]
    return C.scrub(f"[{at}] {KO.get(k, k)} ({rec.get('watcher', '?')}): {rec.get('message', '')}"[:600])


def attachments(recs):
    out = []
    for r in recs:
        for p in ([r.get("sheet")] if r.get("sheet") else []) + list(r.get("attach") or []):
            if isinstance(p, str) and p not in out and os.path.isfile(p) and os.path.getsize(p) <= ATTACH_MAX: out.append(p)
    return out[:4]


def subject_for(recs, serious):
    if serious: return f"[Routinizer 긴급] {KO.get(recs[0].get('kind'), recs[0].get('kind'))}" + (f" 외 {len(recs)-1}건" if len(recs) > 1 else "")
    qc = [r for r in recs if "QC" in str(r.get("message", ""))]
    head = "QC 결과" if qc else KO.get(recs[0].get("kind"), "알림")
    return f"[Routinizer] {head}" + (f" 외 {len(recs)-1}건" if len(recs) > 1 else "")


def mail(subject, recs, dry, send=None):
    """Kept but unused: Gmail owner-reports are replaced by Telegram. Does not send."""
    print("MAIL disabled (replaced_by_telegram)", str(subject)[:80], flush=True)
    return {"sent": False, "disabled": "replaced_by_telegram"}


def tick(dry=False, now=None, send=None, notify=None):
    """Process new alerts into Telegram. send= is ignored (Gmail disabled).

    notify=, if given, is called with each item dict (tests). When notify is set,
    live Telegram sends are skipped (digest flush runs dry) so unit tests never hit the network.
    """
    import notify_telegram as NT
    now = now or dt.datetime.now(C.KST); st = load_state(); seen = st.setdefault("seen", {})
    if st.get("pending"):
        for rec in list(st["pending"]):
            item = NT.item_from_alert(rec, now=now, st={})
            if item and not NT.should_send_now(item):
                NT.queue_digest(item)
        st["pending"] = []
    new = read_new(st)
    d = disk_check(st, now)
    if d: new.append(("disk", d))
    immediate = queued = 0
    skip_net = notify is not None
    for src, rec in new:
        item = NT.item_from_alert(rec, now=now, st=st)
        if not item: continue
        k = f"{rec.get('kind')}:{rec.get('key', rec.get('message', '')[:80])}"
        now_flag = NT.should_send_now(item)
        if k in seen and not now_flag: continue
        if now_flag and seen.get(k) == item["status"]: continue
        seen[k] = item["status"]
        if notify:
            notify(item)
        if now_flag:
            if not skip_net:
                NT.notify(item, dry_run=dry)
            immediate += 1
        else:
            NT.queue_digest(item)
            queued += 1
    if len(seen) > 5000: st["seen"] = dict(list(seen.items())[-3000:])
    flush = NT.maybe_flush(now=now, dry_run=(dry or skip_net), st=st)
    if not dry: save_state(st)
    return {"new": len(new), "immediate": immediate, "queued": queued, "flush": flush}



def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--interval", type=int, default=300)
    ap.add_argument("--once", action="store_true"); ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    with C.SingleInstance("rz_mail_digest" + ("_dry" if a.dry_run else "")):
        while True:
            try: r = tick(a.dry_run); print(C.iso(), json.dumps(r), flush=True)
            except Exception as e: print(C.iso(), "ERROR", type(e).__name__, C.scrub(str(e))[:300], flush=True)
            if not a.dry_run: C.atomic_write_json(HB, {"at": C.iso(), "pid": os.getpid()})
            if a.once: break
            time.sleep(a.interval)


if __name__ == "__main__":
    main()
