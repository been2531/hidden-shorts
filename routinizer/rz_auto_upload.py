#!/usr/bin/env python3
"""Auto-upload watcher (no AI): when an APPROVED topic has every AI artifact (rz_ai_queue needs=[]), a rendered mp4 and
a QC pass (Hidden: out/<id>/summary.json qa_pass; GlobeFlip: <mp4>.qc.json from globeflip_render_watch), run the channel's upload step once -> rz_youtube_upload.py (private-first; the publish gate
schedules/publishes after the Studio thumbnail is confirmed). rz_youtube_upload enforces approval/QC/thumbnail/channel/
localizations/never-twice and raises one alert on refusal; this watcher retries only when meta.json or the mp4 changes.

  rz_auto_upload.py --once [--dry-run]     # report / do one pass
  rz_auto_upload.py --interval 600         # supervisor watcher
"""
import argparse, json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import rz_common as rz  # noqa: E402
import rz_ai_queue as aiq  # noqa: E402

NAME = "rz_auto_upload"


def qc_pass_hidden(st):
    try:
        s = json.load(open(os.path.join(os.path.dirname(st["mp4"]), "summary.json")))
        return bool(s.get("qa_pass")) and os.path.abspath(s.get("mp4", "")) == os.path.abspath(st["mp4"])
    except (OSError, ValueError):
        return False


def qc_pass_globeflip(st):
    """<mp4>.qc.json written by globeflip_render_watch: qa_pass, same path, same size+mtime (uploader re-checks sha256)."""
    mp4 = st.get("mp4") or ""
    try:
        q = json.load(open(mp4 + ".qc.json"))
        return (q.get("qa_pass") is True and os.path.abspath(q.get("mp4", "")) == os.path.abspath(mp4)
                and q.get("video_bytes") == os.path.getsize(mp4) and q.get("video_mtime") == int(os.path.getmtime(mp4)))
    except (OSError, ValueError, TypeError):
        return False


GF_UPLOADER = os.path.join(os.path.dirname(os.path.realpath(__file__)), "globeflip_upload_scheduled.py")


def candidates():
    out = []
    for ch, tid, a in aiq.approved_topics():
        st = aiq.status(ch, tid)
        if st["needs"]:
            out.append((ch, tid, None, f"waiting for AI step {st['needs']}")); continue
        if not st["rendered"]:
            out.append((ch, tid, None, "waiting for render")); continue
        if ch == "hidden":
            if not qc_pass_hidden(st):
                out.append((ch, tid, None, "waiting for QC pass (out/<id>/summary.json qa_pass)")); continue
            if os.path.exists(f"{aiq.HS}/publish/{tid}.main.upload.json"):
                out.append((ch, tid, None, "already uploaded")); continue
            cmd = ["python3", "tools/youtube_upload.py", f"publish/{tid}.json", "--confirm-upload"]; cwd = aiq.HS
        else:
            m = aiq._j(st["meta"]) or {}
            up = aiq._j(os.path.join(os.path.dirname(st["meta"]), "upload.json")) or {}
            if m.get("doNotUpload"):
                out.append((ch, tid, None, "meta.doNotUpload true")); continue
            if up.get("id"):
                out.append((ch, tid, None, f"already uploaded {up['id']}")); continue
            if not qc_pass_globeflip(st):
                out.append((ch, tid, None, "waiting for QC pass (<mp4>.qc.json from globeflip_render_watch)")); continue
            ep = os.path.dirname(st["meta"])
            # per-episode copy if present (older episodes), else the routinizer template (same code, delegates to rz_youtube_upload)
            up_py = f"{ep}/upload_scheduled.py" if os.path.exists(f"{ep}/upload_scheduled.py") else GF_UPLOADER
            cmd = ["python3", up_py, st["meta"], "--go"]; cwd = ep
        import rz_cadence
        m = aiq._j(st["meta"]) or {}
        when = m.get("publish_at_kst") or m.get("publishAt")
        if rz_cadence.retired_wait(ch, when):
            out.append((ch, tid, None, "waiting: meta uses a retired hour (no dawn) - not uploading; alert only if still unfixed within 24h of publish")); continue
        bad = rz_cadence.check(ch, when, tid)
        if bad:
            out.append((ch, tid, None, "CADENCE " + bad)); continue
        sig = f"{os.path.getmtime(st['meta']):.0f}:{os.path.getmtime(st['mp4']):.0f}"
        out.append((ch, tid, dict(cmd=cmd, cwd=cwd, sig=sig), "ready"))
    return out


def run_once(st, dry):
    did = []
    for ch, tid, job, why in candidates():
        key = f"{ch}:{tid}"
        if not job:
            rz.log(NAME, f"{key}: {why}")
            if why.startswith("CADENCE "):
                rz.alert(st, "upload_refused", f"{key}:cadence", f"{key}: {why[8:]} - fix the meta publish time (no question needed)",
                         severity="warn", repeat_hours=24 * 365, dry_run=dry)
            continue
        if st.data.setdefault("tried", {}).get(key) == job["sig"]:
            rz.log(NAME, f"{key}: already tried with these inputs (change meta/mp4 to retry)"); continue
        if dry:
            rz.log(NAME, f"{key}: DRY would run {' '.join(job['cmd'])}"); continue
        rz.log(NAME, f"{key}: uploading via {' '.join(job['cmd'])}")
        r = subprocess.run(job["cmd"], cwd=job["cwd"], capture_output=True, text=True, timeout=3600)
        st.data["tried"][key] = job["sig"]
        tail = rz.scrub((r.stdout + r.stderr)[-600:])
        if r.returncode == 0:
            rz.alert(st, "auto_uploaded", key, f"{key} uploaded private via unified uploader; publish gate waits for the Studio thumbnail. {tail[-300:]}",
                     severity="info", repeat_hours=24 * 365)
        else:
            rz.log(NAME, f"{key}: exit {r.returncode} (rz_youtube_upload alerted): {tail[-300:]}")
        did.append(key)
    if not dry:  # hidden only: post-processing thumbnail re-set, once per video+sha (GlobeFlip never gets thumbnails.set)
        r = subprocess.run(["python3", os.path.join(os.path.dirname(os.path.realpath(__file__)), "rz_youtube_upload.py"),
                            "thumb-reset", "--channel", "hidden"], capture_output=True, text=True, timeout=900)
        if r.stdout.strip() or r.returncode:
            rz.log(NAME, "thumb-reset: " + rz.scrub((r.stdout + r.stderr)[-400:]))
    st.save()
    return did


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--once", action="store_true"); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--interval", type=int, default=600)
    a = ap.parse_args()
    st = rz.State(NAME + ("_dry" if a.dry_run else ""))
    while True:
        try:
            d = run_once(st, a.dry_run); st.heartbeat(result="pass", uploaded=d, dry_run=a.dry_run)
        except Exception as e:  # noqa: BLE001
            rz.log(NAME, f"error {type(e).__name__}: {rz.scrub(str(e))[:200]}"); st.heartbeat(result="error")
        if a.once:
            return
        time.sleep(a.interval)


if __name__ == "__main__":
    main()
