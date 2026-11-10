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


NOTIFY_GF = os.path.join(rz.ROOT, "state", "notify_globeflip.jsonl")


def upload_record(channel, tid):
    """Newest uploaded rz record for this topic (uploads/<channel>/<sha>.json) or None."""
    import glob
    recs = [aiq._j(p) or {} for p in glob.glob(os.path.join(rz.ROOT, "uploads", channel, "*.json"))]
    recs = [r for r in recs if r.get("topic_id") == tid and r.get("video_id") and r.get("state") != "superseded"]
    return sorted(recs, key=lambda r: r.get("uploaded_at") or "")[-1] if recs else None


def after_globeflip_upload(st, tid, s):
    """GlobeFlip: pending 'cover' item in ai_queue/shorts_studio.jsonl + one relayable line in state/notify_globeflip.jsonl."""
    rec = upload_record("globeflip", tid)
    if not rec:
        rz.log(NAME, f"globeflip:{tid}: uploaded but no rz upload record with video_id found - cover item not queued"); return None
    vid = rec["video_id"]
    pk = aiq._j(os.path.join(os.path.dirname(s["meta"]), "package.json")) or {}
    cover = s.get("cover") or pk.get("cover") or rec.get("thumb")
    it = aiq.add_cover_item(tid, vid, cover, title=pk.get("title"), cover_t=pk.get("cover_t"))
    line = dict(at=rz.iso(), to="GlobeFlip", kind="cover_needed", topic_id=tid, videoId=vid, url=f"https://youtube.com/shorts/{vid}",
                studio_edit=it["studio_edit"], cover=cover, cover_t=pk.get("cover_t"), intended_publishAt=rec.get("intended_publishAt"),
                text=f"{tid} uploaded PRIVATE as {vid}. Set the cover in Studio by uploading exactly {cover} (hero frame {pk.get('cover_t')} s); "
                     f"never thumbnails.set. The publish gate schedules {rec.get('intended_publishAt')} once the served thumbnail matches that file.")
    with open(NOTIFY_GF, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    rz.alert(st, "cover_needed", f"globeflip:{tid}:{vid}", line["text"],
             severity="info", url=line["url"], channel="globeflip",
             videoId=vid, title=pk.get("title") or rec.get("title"),
             studio_edit=line.get("studio_edit"), repeat_hours=24 * 365)
    return line


GF_UPLOADER = os.path.join(os.path.dirname(os.path.realpath(__file__)), "globeflip_upload_scheduled.py")


HOLD = os.path.join(rz.ROOT, "state", "upload_hold.json")


def held(ch, now=None):
    """state/upload_hold.json {"<channel>": {"until": epoch_s, "reason": ...}}: no uploads for that channel until then (expires by itself)."""
    import rz_ggt
    return rz_ggt.held("upload", ch, now)


def ggt_qc_current(st, tpl):
    """GGT: the QC pass must come from a build on the CURRENT template commit and after the last rz_ggt release."""
    import rz_ggt
    q = aiq._j((st.get("mp4") or "") + ".qc.json") or {}
    if not tpl or not tpl.get("ok"):
        return f"template check failed: {(tpl or {}).get('reason')}"
    if q.get("template_commit") != tpl["commit"]:
        return f"QC pass is for template {str(q.get('template_commit'))[:7]}, branch head is {tpl['commit'][:7]} - waiting for the rebuild"
    fa = rz_ggt.force_after(st["topic_id"])
    at = q.get("at_ts") or (rz.parse_time(q.get("at")).timestamp() if rz.parse_time(q.get("at")) else 0)
    if fa and at < fa:
        return "QC pass predates the last rz_ggt release - waiting for the rebuild"
    return None


def candidates():
    out = []; tpl = None
    for ch, tid, a in aiq.approved_topics():
        act = None
        hd, why = held(ch)
        if hd:
            out.append((ch, tid, None, f"upload hold ({why})")); continue
        st = aiq.status(ch, tid)
        if st["needs"]:
            out.append((ch, tid, None, f"waiting for AI step {st['needs']}")); continue
        if not st["rendered"]:
            out.append((ch, tid, None, "waiting for render")); continue
        if ch == "hidden":
            if not qc_pass_hidden(st):
                out.append((ch, tid, None, "waiting for QC pass (out/<id>/summary.json qa_pass)")); continue
            import rz_publish_hold as ph
            rec = upload_record(ch, tid)
            act, why = ph.hidden_upload_action(tid, st.get("mp4"), rec,
                                               upload_json_exists=os.path.exists(f"{aiq.HS}/publish/{tid}.main.upload.json"),
                                               channel=ch)
            if act == "skip":
                out.append((ch, tid, None, why)); continue
            cmd = ["python3", "tools/youtube_upload.py", f"publish/{tid}.json", "--confirm-upload"]; cwd = aiq.HS
        else:
            m = aiq._j(st["meta"]) or {}
            up = aiq._j(os.path.join(os.path.dirname(st["meta"]), "upload.json")) or {}
            if m.get("doNotUpload"):
                out.append((ch, tid, None, "meta.doNotUpload true")); continue
            if up.get("id"):
                out.append((ch, tid, None, f"already uploaded {up['id']}")); continue
            rr = upload_record("globeflip", tid)
            if rr:
                out.append((ch, tid, None, f"already uploaded {rr['video_id']} (rz upload record)")); continue
            if not qc_pass_globeflip(st):
                out.append((ch, tid, None, "waiting for QC pass (<mp4>.qc.json from globeflip_render_watch)")); continue
            if st.get("family") == "ggt":
                import rz_ggt
                tpl = tpl or rz_ggt.template_state()
                why = ggt_qc_current(st, tpl)
                if why:
                    out.append((ch, tid, None, why)); continue
            ep = os.path.dirname(st["meta"])
            # per-episode copy if present (older episodes), else the routinizer template (same code, delegates to rz_youtube_upload)
            up_py = f"{ep}/upload_scheduled.py" if os.path.exists(f"{ep}/upload_scheduled.py") else GF_UPLOADER
            cmd = ["python3", up_py, st["meta"], "--go"]; cwd = ep
        import rz_cadence
        m = aiq._j(st["meta"]) or {}
        when = m.get("publish_at_kst") or m.get("publishAt") or st.get("publish_at")
        if rz_cadence.retired_wait(ch, when):
            out.append((ch, tid, None, "waiting: meta uses a retired hour (no dawn) - not uploading; alert only if still unfixed within 24h of publish")); continue
        bad = rz_cadence.check(ch, when, tid)
        if bad:
            out.append((ch, tid, None, "CADENCE " + bad)); continue
        sig = f"{os.path.getmtime(st['meta']):.0f}:{os.path.getmtime(st['mp4']):.0f}"
        job = dict(cmd=cmd, cwd=cwd, sig=sig)
        if ch == "hidden" and act == "revision_upload":
            job["revision_upload"] = True
        out.append((ch, tid, job, "ready"))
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
            rz.log(NAME, f"{key}: DRY would run {' '.join(job['cmd'])}"
                   + (" (supersede old video first)" if job.get("revision_upload") else ""))
            continue
        if job.get("revision_upload"):
            import rz_publish_hold as ph
            vids = ph.supersede_hidden(tid, reason="new READY revision after publish hold")
            rz.log(NAME, f"{key}: superseded old video(s) {vids} before revision upload")
        rz.log(NAME, f"{key}: uploading via {' '.join(job['cmd'])}")
        r = subprocess.run(job["cmd"], cwd=job["cwd"], capture_output=True, text=True, timeout=3600)
        st.data["tried"][key] = job["sig"]
        tail = rz.scrub((r.stdout + r.stderr)[-600:])
        if r.returncode == 0 and ch == "globeflip":
            after_globeflip_upload(st, tid, aiq.status(ch, tid))
        if r.returncode == 0:
            if ch == "hidden" and job.get("revision_upload"):
                import rz_publish_hold as ph
                rec = upload_record(ch, tid)
                if rec and rec.get("video_id"):
                    ph.after_revision_uploaded(tid, rec["video_id"], channel=ch)
                    rz.log(NAME, f"{key}: topic hold released for new video {rec['video_id']}; old videoIds stay held")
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
    try:
        import hidden_slot_cascade as hsc
        r2 = hsc.run(dry=dry)
        n = sum(1 for a in (r2.get("actions") or []) if a.get("op") == "move_evergreen")
        if n or r2.get("applied"):
            rz.log(NAME, f"slot cascade: {n} evergreen move(s) planned, applied={len(r2.get('applied') or [])} dry={dry}")
    except Exception as e:  # noqa: BLE001
        rz.log(NAME, f"slot cascade error {type(e).__name__}: {rz.scrub(str(e))[:200]}")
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
