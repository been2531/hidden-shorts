#!/usr/bin/env python3
"""Hidden autoframe gate: render a pinned batch from a detached AMP worktree and
apply fixed QC constants.

Default mode is render_only=True: record the preview mp4 path and the check
result only. Do not mark READY, do not clear publish-hold pauses, do not copy a
passing summary into the main AMP out/ tree (so rz_auto_upload cannot pick it
up), and do not send Telegram. Storyboard captions, facts, and status strings
are left untouched.

Order: hs_021 → hs_018 → hs_019 → hs_020 → hs_016 → hs_017. Renders run one at
a time at nice 19 behind the shared load gate, from /workspace/amp-f549bb3
(detached origin/main pin, currently 0608c40), never by checking out Hidden's
dirty AMP worktree.

QC constants (not tunables):
  product long axis >= 60% of the caption-safe box (x 8–92%, y 8–64%)
  clipped frames == 0, empty frames == 0, caption-overlap frames == 0

  rz_hidden_autoframe_gate.py --once [--dry-run]
  rz_hidden_autoframe_gate.py --interval 90
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hidden_render_watch as hr  # noqa: E402
import rz_common as rz  # noqa: E402
import rz_loadgate as gate  # noqa: E402
import rz_publish_hold as ph  # noqa: E402

NAME = "rz_hidden_autoframe_gate"
ENGINE = os.environ.get("HS_AUTOF_ENGINE", "/workspace/amp-f549bb3")
ENGINE_COMMIT = os.environ.get("HS_AUTOF_COMMIT", "0608c40133fdf3170e20357962d7050a6ee9256e")
# render_only is the default so a passing preview cannot enter READY → upload.
RENDER_ONLY = os.environ.get("HS_AUTOF_RENDER_ONLY", "1").strip().lower() not in ("0", "false", "no", "off")
MAIN = os.environ.get("HS_REPO", "/workspace/autonomous-media-pipeline")
NOTIFY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "notify_telegram.py")
HIDDEN_RENDER_STATE = os.path.join(rz.ROOT, "state", "hidden_render.json")
LOG_DIR = os.path.join(rz.ROOT, "logs", "hidden_autoframe")
HOLD_PATH = os.path.join(rz.ROOT, "state", "hidden_render_hold")
TIMEOUT_S = int(os.environ.get("HS_RENDER_TIMEOUT", 3600))

# Fixed QC bar (Hidden 2026-11-10). Do not turn these into CLI flags.
SAFE_X0, SAFE_X1 = 0.08, 0.92
SAFE_Y0, SAFE_Y1 = 0.08, 0.64
LONG_AXIS_MIN = 0.60
EMPTY_RATIO_MAX = 0.85
CLIP_MAX = 0
EMPTY_MAX = 0
CAPTION_OVERLAP_MAX = 0
CAPTION_Y0, CAPTION_Y1 = 1282, 1376  # px at 1080×1920
FRAME_W, FRAME_H = 1080, 1920
SAMPLE_FRAMES = 10
SUPERSEDED_ENGINE_CHECKS = {"composition_ok", "autoframe_ok"}

EPISODES = (
    dict(tid="hs_021", stem="hs_021_ebike_battery", label="배터리 편"),
    dict(tid="hs_018", stem="hs_018_ai_glasses", label="AI 안경 편"),
    dict(tid="hs_019", stem="hs_019_usb_c_charger", label="USB-C 충전기 편"),
    dict(tid="hs_020", stem="hs_020_faa_floppy", label="플로피 편"),
    dict(tid="hs_016", stem="hs_016_power_bank", label="파워뱅크 편"),
    dict(tid="hs_017", stem="hs_017_macbook_logo", label="맥북 로고 편"),
)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def preview_mp4_path(sid):
    return os.path.join(ENGINE, "out", sid, f"{sid}.mp4")


def current_engine():
    return ENGINE_COMMIT[:12]


def job_done_for_engine(rec):
    """True when this topic was already finished on the pinned engine commit."""
    if rec.get("status") not in ("pass", "fail"):
        return False
    return (rec.get("engine_commit") or "")[:12] == current_engine()


def render_hold_reason():
    """If state/hidden_render_hold exists, return a skip reason; else None."""
    if not os.path.exists(HOLD_PATH):
        return None
    try:
        d = json.load(open(HOLD_PATH, encoding="utf-8"))
        return (d or {}).get("reason") or "hidden_render_hold present"
    except (OSError, ValueError):
        return "hidden_render_hold present"


def select_qc_rows(engine_rows, sampled_rows):
    """Prefer the engine's pre-caption autoframe rows; samples are fallback only."""
    if engine_rows:
        return list(engine_rows), "engine"
    return list(sampled_rows or []), "sampled"


def engine_head():
    try:
        p = subprocess.run(["git", "-C", ENGINE, "rev-parse", "HEAD"],
                           capture_output=True, text=True, timeout=15)
        return (p.stdout or "").strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def engine_ready():
    if not os.path.isdir(os.path.join(ENGINE, ".git")) and not os.path.isfile(os.path.join(ENGINE, ".git")):
        return False, f"engine worktree missing: {ENGINE}"
    head = engine_head()
    if not head.startswith(ENGINE_COMMIT[:12]):
        return False, f"engine HEAD {head[:12] or 'unknown'} is not {ENGINE_COMMIT[:12]}"
    sb = os.path.join(ENGINE, "storyboards", EPISODES[0]["stem"] + ".json")
    if not os.path.isfile(sb):
        return False, "engine storyboards missing"
    return True, head[:12]


def set_status_preserve(path, status):
    """Replace only the top-level JSON status string; leave every other byte alone."""
    raw = open(path, encoding="utf-8").read()
    new, n = re.subn(
        r'^(\s*"status"\s*:\s*)"(?:\\.|[^"\\])*"',
        lambda m: m.group(1) + json.dumps(status, ensure_ascii=False),
        raw, count=1, flags=re.M,
    )
    if n != 1:
        raise ValueError(f"status field not found uniquely in {os.path.basename(path)} (n={n})")
    d = os.path.dirname(path) or "."
    fd, tmp = __import__("tempfile").mkstemp(dir=d, prefix=".rz_", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(new)
        try:
            os.chmod(tmp, os.stat(path).st_mode & 0o777)
        except FileNotFoundError:
            pass
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return sha256(path)


def public_reason(kind, extra=""):
    """Owner-facing cause. No paths, hashes, commands, or JSON keys."""
    return {
        "render_fail": "영상을 만들지 못했어요",
        "long_axis": "제품이 화면에서 너무 작아요",
        "clipped": "제품이 화면 밖으로 잘렸어요",
        "empty": "빈 화면이 있어요",
        "caption": "자막과 제품이 겹쳤어요",
        "engine": "영상 검사를 통과하지 못했어요",
    }.get(kind, extra or "화면 검사에서 떨어졌어요")


def _clip_whys(whys):
    return [w for w in (whys or []) if w.startswith("focus ") and ("< safe" in w or "> safe" in w)]


def _row_flags(row):
    """Classify one autoframe (or sampled) row against the fixed constants."""
    fill = float(row.get("focus_fill") or 0)
    empty = float(row.get("empty_ratio") or 1)
    focus = row.get("focus_bbox")
    whys = list(row.get("why") or [])
    no_focus = (not focus) or any("no focus" in w or "no subject" in w for w in whys)
    clipped = bool(_clip_whys(whys))
    if "caption_touch" in row:
        cap_hit = bool(row.get("caption_touch"))
    elif focus and len(focus) == 4:
        # engine stills have no burned-in glyphs; a bbox that enters the strip is a real overlap
        cap_hit = not (focus[3] <= CAPTION_Y0 or focus[1] >= CAPTION_Y1 or focus[2] <= 0 or focus[0] >= FRAME_W)
        if any("caption band" in w for w in whys):
            clipped = True
    else:
        cap_hit = False
        if any("caption band" in w for w in whys):
            clipped = True
    long_fail = no_focus or fill < LONG_AXIS_MIN
    empty_fail = no_focus or (empty > EMPTY_RATIO_MAX and fill < LONG_AXIS_MIN)
    return dict(long_axis=long_fail, clipped=clipped, empty=empty_fail, caption=cap_hit,
                fill=fill, empty_ratio=empty)


def evaluate_qc(rows, engine_failed=None, caption_rows=None):
    """Apply the fixed bar to engine autoframe rows + optional caption rows + samples."""
    flags = [ _row_flags(r) for r in (rows or []) ]
    long_n = sum(1 for f in flags if f["long_axis"])
    clip_n = sum(1 for f in flags if f["clipped"])
    empty_n = sum(1 for f in flags if f["empty"])
    cap_n = sum(1 for f in flags if f["caption"])
    for cr in (caption_rows or []):
        if cr.get("ok") is False:
            cap_n += 1
    fills = [f["fill"] for f in flags if not f["empty"] or f["fill"]]
    engine_failed = list(engine_failed or [])
    if "focus_clear_of_caption" in engine_failed:
        cap_n += 1
    other = [c for c in engine_failed if c not in SUPERSEDED_ENGINE_CHECKS
             and c != "focus_clear_of_caption"]
    kind = None
    if not flags:
        kind = "render_fail"
    elif clip_n > CLIP_MAX:
        kind = "clipped"
    elif empty_n > EMPTY_MAX:
        kind = "empty"
    elif cap_n > CAPTION_OVERLAP_MAX:
        kind = "caption"
    elif long_n > 0:
        kind = "long_axis"
    elif other:
        kind = "engine"
    ok = kind is None
    return dict(
        ok=ok,
        kind=kind,
        public_reason=public_reason(kind) if kind else "",
        long_axis_fails=long_n,
        clip_fails=clip_n,
        empty_fails=empty_n,
        caption_fails=cap_n,
        other_engine=other,
        min_fill=round(min(fills), 3) if fills else 0.0,
        n_rows=len(flags),
    )


def _import_frame_check():
    extra = ENGINE
    if extra not in sys.path:
        sys.path.insert(0, extra)
    from tools.frame_check import autoframe_check, focus_clear_of_caption  # noqa: WPS433
    return autoframe_check, focus_clear_of_caption


def _caption_band_px(h, cap_h=FRAME_H):
    y0 = int(round(CAPTION_Y0 * h / cap_h))
    y1 = int(round(CAPTION_Y1 * h / cap_h))
    return y0, y1


def blank_caption_band(im):
    """Paint y 1282–1376 cream so burned-in caption glyphs are not counted as product."""
    from PIL import ImageDraw
    extra = ENGINE
    if extra not in sys.path:
        sys.path.insert(0, extra)
    from tools.frame_check import CREAM  # noqa: WPS433
    im = im.convert("RGB")
    w, h = im.size
    y0, y1 = _caption_band_px(h)
    ImageDraw.Draw(im).rectangle([0, y0, w - 1, y1], fill=tuple(CREAM))
    return im


def caption_band_touched(im):
    """True only if the product mask *outside* the caption strip touches that strip."""
    import numpy as np
    extra = ENGINE
    if extra not in sys.path:
        sys.path.insert(0, extra)
    from tools.frame_check import CREAM  # noqa: WPS433
    arr = np.asarray(im.convert("RGB")).astype("int16")
    h, w = arr.shape[:2]
    y0, y1 = _caption_band_px(h)
    cream = np.array(CREAM, dtype="int16")
    part = np.abs(arr - cream).sum(-1) > 48
    part[y0:y1 + 1, :] = False
    if not part.any():
        return False
    above = bool(part[max(0, y0 - 1), :].any()) if y0 > 0 else False
    below = bool(part[min(h - 1, y1 + 1), :].any()) if y1 + 1 < h else False
    return above or below


def sample_autoframe(fp, mid_episode=True):
    """Run the engine autoframe_check after excluding the caption strip from the mask."""
    from PIL import Image
    autoframe_check, _ = _import_frame_check()
    raw = Image.open(fp).convert("RGB")
    blanked = blank_caption_band(raw)
    tmp = fp + ".nocap.jpg"
    blanked.save(tmp, quality=95)
    try:
        row = autoframe_check(tmp, mid_episode=mid_episode)
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass
    row["caption_touch"] = caption_band_touched(raw)
    return row


def sample_mp4(mp4, dest, n=SAMPLE_FRAMES):
    """Extract n mid-episode stills (skip first/last 5%). Returns frame paths."""
    os.makedirs(dest, exist_ok=True)
    try:
        p = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", mp4],
            capture_output=True, text=True, timeout=30)
        dur = float((p.stdout or "0").strip() or 0)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        dur = 0
    if dur <= 0:
        return []
    lo, hi = dur * 0.05, dur * 0.95
    out = []
    for i in range(n):
        t = lo + (hi - lo) * (i / max(1, n - 1))
        fp = os.path.join(dest, f"sample_{i:02d}.jpg")
        r = subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", mp4,
             "-frames:v", "1", "-q:v", "3", fp],
            capture_output=True, text=True, timeout=60)
        if r.returncode == 0 and os.path.isfile(fp) and os.path.getsize(fp) > 0:
            out.append(fp)
    return out


def qc_from_outputs(sid, started_ts):
    """Read engine QA, supplement with sampled frames, return (qc_dict, summary, mp4)."""
    out_dir = os.path.join(ENGINE, "out", sid)
    sp = os.path.join(out_dir, "summary.json")
    try:
        if os.path.getmtime(sp) < started_ts - 1:
            return dict(ok=False, kind="render_fail", public_reason=public_reason("render_fail"),
                        detail="stale summary"), None, None
        summary = json.load(open(sp, encoding="utf-8"))
    except (OSError, ValueError):
        return dict(ok=False, kind="render_fail", public_reason=public_reason("render_fail"),
                    detail="no summary"), None, None
    mp4 = summary.get("mp4") or os.path.join(out_dir, f"{sid}.mp4")
    if not os.path.isfile(mp4) or os.path.getsize(mp4) == 0 or not (summary.get("duration_s") or 0) > 0:
        return dict(ok=False, kind="render_fail", public_reason=public_reason("render_fail"),
                    detail="mp4 missing"), summary, mp4
    logp = os.path.join(out_dir, "render_log.json")
    try:
        qa = (json.load(open(logp, encoding="utf-8")) or {}).get("qa") or {}
    except (OSError, ValueError):
        qa = {}
    rows = list(qa.get("autoframe") or [])
    cap_rows = list(qa.get("focus_caption") or [])
    engine_failed = list(summary.get("qa_failed") or [])
    sampled = []
    if not rows:
        sample_dir = os.path.join(out_dir, "_af_qc_frames")
        try:
            frames = sample_mp4(mp4, sample_dir)
            for i, fp in enumerate(frames):
                mid = 0 < i < max(1, len(frames) - 1)
                sampled.append(sample_autoframe(fp, mid_episode=mid))
        except Exception as ex:  # noqa: BLE001
            rz.log(NAME, "sample qc error:", rz.scrub(type(ex).__name__ + ": " + str(ex)[:200]))
    use_rows, source = select_qc_rows(rows, sampled)
    use_caps = cap_rows if source == "engine" else None
    qc = evaluate_qc(use_rows, engine_failed=engine_failed, caption_rows=use_caps)
    qc["n_engine_rows"] = len(rows)
    qc["n_sampled"] = len(sampled)
    qc["qc_source"] = source
    qc["engine_autoframe_ok"] = (qa.get("checks") or {}).get("autoframe_ok")
    return qc, summary, mp4


def cleanup_intermediates(sid):
    """Remove only intermediates this watcher created under the worktree out dir."""
    out_dir = os.path.join(ENGINE, "out", sid)
    for name in ("_af_qc_frames",):
        p = os.path.join(out_dir, name)
        if os.path.isdir(p):
            shutil.rmtree(p, ignore_errors=True)
    if not os.path.isdir(out_dir):
        return
    for name in os.listdir(out_dir):
        p = os.path.join(out_dir, name)
        if name.endswith("_work") and os.path.isdir(p):
            shutil.rmtree(p, ignore_errors=True)


def copy_outputs(sid, summary, qc, passed):
    """Copy final artifacts into the main AMP out/ tree so rz_auto_upload can see them."""
    src = os.path.join(ENGINE, "out", sid)
    dst = os.path.join(MAIN, "out", sid)
    os.makedirs(dst, exist_ok=True)
    names = [f"{sid}.mp4", "summary.json", "SUMMARY.md", "render_log.json",
             f"{sid}_contact_sheet.jpg", "contact_sheet.jpg"]
    copied = []
    for name in names:
        sp, dp = os.path.join(src, name), os.path.join(dst, name)
        if os.path.isfile(sp):
            shutil.copy2(sp, dp)
            copied.append(name)
    # Rewrite paths inside summary so qc_pass_hidden matches MAIN/out/<sid>/<sid>.mp4
    sp = os.path.join(dst, "summary.json")
    try:
        s = json.load(open(sp, encoding="utf-8"))
    except (OSError, ValueError):
        s = dict(summary or {})
    main_mp4 = os.path.join(dst, f"{sid}.mp4")
    s["mp4"] = main_mp4
    if s.get("contact_sheet"):
        cs = os.path.basename(s["contact_sheet"])
        if os.path.isfile(os.path.join(dst, cs)):
            s["contact_sheet"] = os.path.join(dst, cs)
    s["qa_pass"] = bool(passed)
    if passed:
        s["qa_failed"] = [c for c in (s.get("qa_failed") or [])
                          if c not in SUPERSEDED_ENGINE_CHECKS and c != "focus_clear_of_caption"]
    s["autoframe_gate"] = {k: qc.get(k) for k in
                           ("ok", "kind", "long_axis_fails", "clip_fails", "empty_fails",
                            "caption_fails", "min_fill", "n_rows", "n_engine_rows", "n_sampled",
                            "engine_autoframe_ok")}
    rz.atomic_write_json(sp, s)
    return main_mp4, copied


def mark_hidden_render_done(stem, sb_path):
    """Record this storyboard hash as already run so hidden_render_watch will not re-render it."""
    h = sha256(sb_path)
    try:
        data = json.load(open(HIDDEN_RENDER_STATE, encoding="utf-8")) if os.path.isfile(HIDDEN_RENDER_STATE) else {}
    except ValueError:
        data = {}
    runs = data.setdefault("runs", {})
    runs[h] = dict(stem=stem, status="done", kind="episode_ready",
                   reason="autoframe_gate handed off", started=rz.iso(), finished=rz.iso(),
                   attempts=1, via=NAME)
    data.setdefault("alerts_sent", {})
    data.setdefault("history", [])
    rz.atomic_write_json(HIDDEN_RENDER_STATE, data)
    return h


def notify_fail(label, reason, dry=False):
    msg = f"{label}이 화면 검사에서 떨어졌어요. {reason}"
    cmd = [sys.executable, NOTIFY,
           "--status", "❌",
           "--title", "화면 검사 실패",
           "--bot", "Hidden Systems",
           "--task", label,
           "--result", msg,
           "--immediate"]
    if dry:
        rz.log(NAME, "DRY telegram:", msg)
        return
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        rz.log(NAME, "telegram", (r.stdout or r.stderr or "").strip()[:80] or f"rc={r.returncode}")
    except (OSError, subprocess.TimeoutExpired) as e:
        rz.log(NAME, "telegram error:", type(e).__name__)


def render_one(st, ep, dry):
    stem, tid, label = ep["stem"], ep["tid"], ep["label"]
    sb = os.path.join(ENGINE, "storyboards", stem + ".json")
    sid = json.load(open(sb, encoding="utf-8")).get("id") or stem
    os.makedirs(LOG_DIR, exist_ok=True)
    log_path = os.path.join(LOG_DIR, f"{stem}_{rz.now().astimezone(rz.KST):%Y%m%d_%H%M}.log")
    job = st.data.setdefault("jobs", {}).setdefault(tid, {})
    job.update(stem=stem, sid=sid, status="running", started=rz.iso(), log=log_path)
    st.save()
    if dry:
        rz.log(NAME, f"DRY would render {tid} ({label}) from {ENGINE}")
        job.update(status="dry", finished=rz.iso())
        return "dry"
    cmd = ["nice", "-n", "19", sys.executable, "-m", "amp.make_episode", f"storyboards/{stem}.json"]
    rz.log(NAME, "RENDER", tid, "->", log_path)
    started_ts = time.time()
    with open(log_path, "w", encoding="utf-8") as lf:
        try:
            p = subprocess.run(cmd, cwd=ENGINE, stdout=lf, stderr=subprocess.STDOUT,
                               timeout=TIMEOUT_S, env=gate.gated_env())
            code = p.returncode
        except subprocess.TimeoutExpired:
            code = "timeout"
    kind, reason = hr.classify(code, log_path, os.path.join(ENGINE, "out", sid), started_ts)
    job.update(render_exit=code, render_kind=kind, render_reason=reason,
               wall_s=round(time.time() - started_ts, 1))
    if kind not in ("episode_ready", "qa_fail"):
        qc = dict(ok=False, kind="render_fail", public_reason=public_reason("render_fail"))
        return finish_fail(st, ep, sid, qc, dry)
    qc, summary, _mp4 = qc_from_outputs(sid, started_ts)
    job["qc"] = {k: qc.get(k) for k in ("ok", "kind", "public_reason", "long_axis_fails",
                                        "clip_fails", "empty_fails", "caption_fails",
                                        "min_fill", "n_rows", "n_engine_rows", "n_sampled")}
    if not qc.get("ok"):
        return finish_fail(st, ep, sid, qc, dry, summary)
    return finish_pass(st, ep, sid, qc, summary, dry)


def finish_fail(st, ep, sid, qc, dry, summary=None):
    tid, stem, label = ep["tid"], ep["stem"], ep["label"]
    reason = qc.get("public_reason") or public_reason(qc.get("kind"))
    mp4 = (summary or {}).get("mp4") if summary and os.path.isfile(str((summary or {}).get("mp4") or "")) else preview_mp4_path(sid)
    if not dry:
        if not RENDER_ONLY:
            main_sb = os.path.join(MAIN, "storyboards", stem + ".json")
            try:
                copy_outputs(sid, summary, qc, passed=False)
            except (OSError, ValueError) as e:
                rz.log(NAME, "copy on fail:", type(e).__name__)
            try:
                set_status_preserve(main_sb, f"DRAFT - autoframe QC failed: {reason}")
            except (OSError, ValueError) as e:
                rz.log(NAME, "status write:", type(e).__name__)
            notify_fail(label, reason, dry=dry)
        cleanup_intermediates(sid)
    job = st.data["jobs"][tid]
    job.update(status="fail", finished=rz.iso(), public_reason=reason,
               preview_mp4=mp4, engine_commit=current_engine(), render_only=RENDER_ONLY)
    st.save()
    rz.log(NAME, f"{tid} FAIL: {reason} preview={mp4}")
    return "fail"


def finish_pass(st, ep, sid, qc, summary, dry):
    tid, stem, label = ep["tid"], ep["stem"], ep["label"]
    mp4 = (summary or {}).get("mp4") if summary and os.path.isfile(str((summary or {}).get("mp4") or "")) else preview_mp4_path(sid)
    pause_cleared = False
    if not dry:
        if RENDER_ONLY:
            cleanup_intermediates(sid)
        else:
            main_sb = os.path.join(MAIN, "storyboards", stem + ".json")
            copy_outputs(sid, summary, qc, passed=True)
            if tid == "hs_018":
                pause_cleared = bool(ph.clear_topic_pause("hs_018"))
            set_status_preserve(main_sb, "READY")
            mark_hidden_render_done(stem, main_sb)
            cleanup_intermediates(sid)
    job = st.data["jobs"][tid]
    job.update(status="pass", finished=rz.iso(), pause_cleared=pause_cleared,
               public_reason="", preview_mp4=mp4, engine_commit=current_engine(),
               render_only=RENDER_ONLY)
    st.save()
    extra = " ; hs_018 pause cleared" if pause_cleared else ""
    rz.log(NAME, f"{tid} PASS ({label}) preview={mp4}{extra}")
    return "pass"


def recheck_topic(st, tid, dry=False):
    """Re-run QC on an already rendered preview. Does not render."""
    ep = next((e for e in EPISODES if e["tid"] == tid), None)
    if not ep:
        rz.log(NAME, f"recheck skip unknown topic {tid}")
        return None
    sid = ep["stem"]
    job = st.data.setdefault("jobs", {}).setdefault(tid, {})
    job.update(stem=ep["stem"], sid=sid)
    qc, summary, mp4 = qc_from_outputs(sid, started_ts=0)
    job["qc"] = {k: qc.get(k) for k in ("ok", "kind", "public_reason", "long_axis_fails",
                                        "clip_fails", "empty_fails", "caption_fails",
                                        "min_fill", "n_rows", "n_engine_rows", "n_sampled",
                                        "qc_source", "engine_autoframe_ok")}
    if mp4:
        job["preview_mp4"] = mp4
    if not qc.get("ok"):
        return finish_fail(st, ep, sid, qc, dry, summary)
    return finish_pass(st, ep, sid, qc, summary, dry)


def next_episode(st):
    jobs = st.data.setdefault("jobs", {})
    for ep in EPISODES:
        rec = jobs.get(ep["tid"]) or {}
        if job_done_for_engine(rec):
            continue
        return ep
    return None


def cycle(st, dry):
    held = render_hold_reason()
    if held:
        rz.log(NAME, "hold:", held)
        st.heartbeat(result="held", reason=held, dry_run=dry)
        return
    ok, why = engine_ready()
    if not ok:
        rz.alert(st, "watcher_error", "engine", f"autoframe gate engine not ready: {why}",
                 severity="error", dry_run=dry, repeat_hours=6)
        st.heartbeat(result="engine_missing", reason=why, dry_run=dry)
        return
    ep = next_episode(st)
    if not ep:
        done = st.data.get("jobs") or {}
        st.heartbeat(result="all_done",
                     engine_commit=current_engine(),
                     render_only=RENDER_ONLY,
                     passed=[e["tid"] for e in EPISODES if (done.get(e["tid"]) or {}).get("status") == "pass" and job_done_for_engine(done.get(e["tid"]) or {})],
                     failed=[e["tid"] for e in EPISODES if (done.get(e["tid"]) or {}).get("status") == "fail" and job_done_for_engine(done.get(e["tid"]) or {})],
                     dry_run=dry)
        return
    busy, why = rz.box_busy()
    if not busy:
        gok, gwhy = gate.check()
        if not gok:
            busy, why = True, f"loadgate: {gwhy}"
    if busy:
        rz.log(NAME, "yield:", why)
        st.heartbeat(result="yielded", reason=why, next=ep["tid"])
        return
    gok, gl = hr.gl_probe()
    # gl_probe uses hidden_render.REPO (main tree shotlib). Probe from the worktree instead.
    try:
        p = subprocess.run(["nice", "-n", "19", "node", "--input-type=module", "-e", hr.GL_PROBE_JS],
                           cwd=os.path.join(ENGINE, "shotlib"),
                           capture_output=True, text=True, timeout=120)
        gout = (p.stdout or "").strip().splitlines()
        gok = p.returncode == 0 and any(l.startswith("GL_OK") for l in gout)
        gl = (gout[-1] if gout else (p.stderr or "").strip()[-200:]) or f"rc {p.returncode}"
    except (OSError, subprocess.TimeoutExpired) as e:
        gok, gl = False, type(e).__name__
    if not gok:
        rz.log(NAME, "yield: WebGL probe failed", rz.scrub(gl)[:200])
        st.heartbeat(result="yielded", reason="webgl_probe_failed", detail=rz.scrub(gl)[:200], next=ep["tid"])
        return
    st.heartbeat(result="rendering", topic_id=ep["tid"], stem=ep["stem"])
    with open(os.path.join(rz.ROOT, "locks", "hidden_render.run.lock"), "a+") as lk:
        import fcntl
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            st.heartbeat(result="run_lock_busy", next=ep["tid"])
            return
        render_one(st, ep, dry)
    rec = (st.data.get("jobs") or {}).get(ep["tid"]) or {}
    st.heartbeat(result="rendered", topic_id=ep["tid"], status=rec.get("status"),
                 reason=rec.get("public_reason") or rec.get("render_reason"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--interval", type=int, default=90)
    ap.add_argument("--recheck", default="", help="comma-separated topic ids to QC without rendering")
    a = ap.parse_args()
    with rz.SingleInstance(NAME + ("_dry" if a.dry_run else "") + ("_recheck" if a.recheck else "")):
        st = rz.State(NAME + ("_dry" if a.dry_run else ""))
        if a.recheck:
            for tid in [t.strip() for t in a.recheck.split(",") if t.strip()]:
                recheck_topic(st, tid, dry=a.dry_run)
            if not a.dry_run:
                st.save()
            return
        while True:
            try:
                cycle(st, a.dry_run)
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
