"""Automated QA on a rendered mp4. Returns dict with checks + overall pass."""
import json, re, subprocess
from .config import W, H, FPS

def _probe(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(p)], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)

def run(mp4, dur_range=(45, 90), lufs=(-15.5, -12.5), caption_report=None, shorts=None, spans=None, focus_samples=None, camera_plan=None):
    j = _probe(mp4); v = next(s for s in j["streams"] if s["codec_type"] == "video")
    a = next((s for s in j["streams"] if s["codec_type"] == "audio"), None)
    dur = float(j["format"]["duration"]); num, den = map(int, v["r_frame_rate"].split("/"))
    c = {}
    c["resolution_1080x1920"] = (v["width"], v["height"]) == (W, H)
    c["aspect_9_16"] = v["width"] * 16 == v["height"] * 9
    c["fps_30"] = num / den == FPS
    c["h264_yuv420p"] = v["codec_name"] == "h264" and v["pix_fmt"] == "yuv420p"
    c["audio_aac_present"] = bool(a and a["codec_name"] == "aac")
    c["duration_in_target"] = dur_range[0] <= dur <= dur_range[1]
    bd = subprocess.run(["ffmpeg", "-v", "info", "-i", str(mp4), "-vf", "blackdetect=d=0.4:pix_th=0.06", "-an", "-f", "null", "-"], capture_output=True, text=True).stderr
    blacks = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", bd); c["no_black_segments"] = not blacks
    eb = subprocess.run(["ffmpeg", "-nostats", "-i", str(mp4), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    I = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", eb)[-1]); tp = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", eb)[-1])
    c["loudness_-14_LUFS"] = lufs[0] <= I <= lufs[1]; c["true_peak_le_-1dB"] = tp <= -1.0
    sd = subprocess.run(["ffmpeg", "-i", str(mp4), "-vn", "-af", "silencedetect=n=-45dB:d=1.5", "-f", "null", "-"], capture_output=True, text=True).stderr
    sil = re.findall(r"silence_start: ([\d.]+)", sd); c["no_long_silence"] = not sil
    if caption_report is not None:
        c["captions_present"] = caption_report["events"] > 0
        c["captions_no_overflow"] = not caption_report["overflow"]
        if caption_report.get("script_words"):   # whisper once dropped 3/4 of the narration and QA still passed
            c["captions_cover_narration"] = caption_report["words"] >= 0.75 * caption_report["script_words"]
        if caption_report.get("safe_zone") is not None:
            c["captions_in_safe_zone"] = bool(caption_report["safe_zone"].get("ok"))
    extra = {}
    if focus_samples:
        import sys
        from pathlib import Path as _P
        sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
        from tools.frame_check import focus_clear_of_caption, composition_check, autoframe_check, story_structure_check, camera_path_check, camera_render_check
        rows = []
        comps = []
        autos = []
        all_ok = True
        comp_ok = True
        auto_ok = True
        n = len(focus_samples)
        for i, sample in enumerate(focus_samples):
            r = focus_clear_of_caption(sample["path"], sample["caption_bbox"])
            r["label"] = sample.get("label")
            rows.append(r)
            if not r.get("ok"):
                all_ok = False
            cr = composition_check(sample["path"])
            cr["label"] = sample.get("label")
            comps.append(cr)
            if not cr.get("ok"):
                comp_ok = False
            mid = 0 < i < n - 1
            ar = autoframe_check(sample["path"], mid_episode=mid)
            ar["label"] = sample.get("label")
            autos.append(ar)
            if not ar.get("ok"):
                auto_ok = False
        c["focus_clear_of_caption"] = all_ok
        c["composition_ok"] = comp_ok
        c["autoframe_ok"] = auto_ok
        extra["focus_caption"] = rows
        extra["composition"] = comps
        extra["autoframe"] = autos
        struct = story_structure_check([sample["path"] for sample in focus_samples])
        c["story_hook_assembled"] = bool(struct.get("hook_ok"))
        c["story_has_explode"] = bool(struct.get("explode_ok"))
        c["story_end_reassembled"] = bool(struct.get("end_ok"))
        extra["story"] = struct
    if camera_plan:
        from pathlib import Path as _P2
        import sys as _sys
        _sys.path.insert(0, str(_P2(__file__).resolve().parents[1]))
        from tools.frame_check import camera_path_check, camera_render_check
        cp = camera_path_check(camera_plan)
        c["camera_path_ok"] = bool(cp.get("ok"))
        extra["camera"] = cp
        cr = camera_render_check(camera_plan)
        c["camera_render_matches_plan"] = bool(cr.get("ok"))
        extra["camera_render"] = cr
    if mp4 and spans:
        from pathlib import Path as _P3
        import sys as _sys3
        _sys3.path.insert(0, str(_P3(__file__).resolve().parents[1]))
        from tools.frame_check import encoded_motion_check
        angles = None
        home = "front"
        if camera_plan:
            beats = list((camera_plan or {}).get("beats") or [])
            angles = [b.get("angle") for b in beats]
            home = (camera_plan or {}).get("home_angle") or "front"
        em = encoded_motion_check(
            mp4, spans, angles=angles, home_angle=home,
            work_dir=_P3(mp4).with_name(_P3(mp4).stem + "_encoded_motion"),
            beats=beats if camera_plan else None,
            plan_center=(camera_plan or {}).get("center"),
        )
        c["encoded_motion_ok"] = bool(em.get("ok"))
        extra["encoded_motion"] = em
    if shorts:   # YouTube-Shorts format checks (benchmark-derived): hook timing, beat pacing, seamless loop
        sd2 = subprocess.run(["ffmpeg", "-i", str(mp4), "-vn", "-af", "silencedetect=n=-35dB:d=0.05", "-f", "null", "-"], capture_output=True, text=True).stderr
        m0 = re.search(r"silence_start: (-?[\d.]+)\s.*?silence_end: ([\d.]+)", sd2, re.S)
        onset = float(m0.group(2)) if m0 and float(m0.group(1)) <= 0.01 else 0.0
        c["vo_onset_le_%.1fs" % shorts.get("onset_max", 0.3)] = onset <= shorts.get("onset_max", 0.3); extra["vo_onset_s"] = round(onset, 3)
        if spans:
            lens = [round(b - a, 2) for a, b, _ in spans]; extra["beat_lengths_s"] = lens
            lo, hi = shorts.get("beat_range", (1.5, 4.0)); c["beats_%.1f-%.1fs" % (lo, hi)] = all(lo - 0.05 <= x <= hi + 0.05 for x in lens)
        import numpy as np
        def grab(ts):
            # ts<0: true last decoded frame (decode the final 0.3 s, keep overwriting one image)
            import tempfile, os
            from PIL import Image
            with tempfile.TemporaryDirectory() as td:
                fp = os.path.join(td, "f.png")
                seek = ["-sseof", "-0.3"] if ts < 0 else ["-ss", str(ts)]
                subprocess.run(["ffmpeg", "-v", "error", "-y", *seek, "-i", str(mp4), "-vf", "scale=270:480", "-update", "1", *([] if ts < 0 else ["-frames:v", "1"]), fp], check=True)
                return np.asarray(Image.open(fp).convert("RGB")).astype(float)[:260]   # above caption band
        d = float(np.abs(grab(0.0) - grab(-1)).mean()); extra["loop_first_last_diff"] = round(d, 2)
        c["loop_first_last_match"] = d <= shorts.get("loop_max_diff", 12.0)
    return {"file": str(mp4), **extra, "duration": round(dur, 3), "size_bytes": int(j["format"]["size"]), "integrated_lufs": I,
            "true_peak_dbfs": tp, "black_segments": blacks, "silences": sil, "checks": c, "pass": all(c.values())}


# ---------------------------------------------------------------------------
# Post-render root cause: never retry the same parameters or the same check.
# ---------------------------------------------------------------------------

_CAUSE_RULES = (
    (
        "per-beat framing",
        (
            "scale changes", "product bottom", "caption y=", "caption band",
            "autoframe", "focus_fill", "focus fill", "empty_ratio", "cropped",
            "safe box", "encoded_fill", "autoframe_ok", "composition_ok", "hook cut",
            "subject clips",
        ),
        "Compute one camera per angle block from the union of states that are "
        "visible in each shot of the block. The focus-dominant shot sets the "
        "scale. Do not include hidden shells, and do not reframe each beat "
        "from ghosts or fades.",
    ),
    (
        "opacity stacking",
        ("haze", "ghost", "unoccluded", "focus contrast"),
        "For focus beats, slide non-focus parts out of frame or fade them to 0. "
        "Never leave partial-opacity layers overlapping the focus part.",
    ),
    (
        "in-shot motion or state leak",
        (
            "in-plane rotation", "focus scale decreases", "reverses direction", "centroid drift",
            "direction change", "speed change", "orbit", "layout blob",
            "camera_path_ok", "camera_render_matches_plan",
        ),
        "Lock the camera and object transform inside a shot except a constant "
        "push-in and authored explode translations. Do not let isolate or heat "
        "change the silhouette mid-hold.",
    ),
    (
        "heat or glow missing",
        ("emissive region", "glow", "thermal", "runaway",
         "hot-cell emissive", "warm tint"),
        "Judge heat by story intent: the hot cell's projected area must be "
        "mostly emissive and at least one neighbor must pick up a warm tint.",
    ),
)


def _why_lists(rep, post=None):
    rows = []
    checks = (rep or {}).get("checks") or {}
    for name, ok in checks.items():
        if ok is False:
            rows.append(str(name))
    for key in ("encoded_motion", "camera", "camera_render", "autoframe",
                "composition", "story", "postrender"):
        block = (rep or {}).get(key)
        if isinstance(block, dict):
            for w in block.get("why") or []:
                rows.append(str(w))
        elif isinstance(block, list):
            for item in block:
                if isinstance(item, dict):
                    for w in item.get("why") or []:
                        rows.append(str(w))
    if post:
        for w in post.get("why") or []:
            rows.append(str(w))
    # Preserve order, drop duplicates.
    seen, out = set(), []
    for w in rows:
        if w not in seen:
            seen.add(w)
            out.append(w)
    return out


def failed_check_ids(rep, post=None):
    """Stable ids for the checks that failed on this attempt."""
    return list(_why_lists(rep, post))


def classify_failures(rep, post=None):
    """Group failing checks by a shared cause and name the structural fix."""
    items = _why_lists(rep, post)
    grouped = []
    used = set()
    for cause, needles, fix in _CAUSE_RULES:
        matched = [w for w in items if any(n.lower() in w.lower() for n in needles)]
        if matched:
            grouped.append({"cause": cause, "checks": matched, "structural_fix": fix})
            used.update(matched)
    leftover = [w for w in items if w not in used]
    if leftover:
        grouped.append({
            "cause": "other",
            "checks": leftover,
            "structural_fix": (
                "Identify the shared cause and apply a structural engine fix. "
                "Do not retune the last attempt's parameters and re-render."
            ),
        })
    return grouped


def write_root_cause(out_dir, rep, post=None, attempts=None):
    """Write out/<episode>/root_cause.md grouping failures by shared cause."""
    from pathlib import Path
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    groups = classify_failures(rep, post)
    lines = [
        "# Root cause",
        "",
        "A failed render must not be retried blindly or patched at the gate.",
        "Group the failing checks, name the structural fix, and only retry when",
        "the next attempt changes something other than the last parameters.",
        "",
    ]
    if not groups:
        lines.append("No failing checks were recorded.")
    for g in groups:
        lines.append(f"## {g['cause']}")
        lines.append("")
        lines.append("Failing checks:")
        for w in g["checks"]:
            lines.append(f"- {w}")
        lines.append("")
        lines.append(f"Structural fix: {g['structural_fix']}")
        lines.append("")
    if attempts:
        lines.append("## Attempts")
        lines.append("")
        for a in attempts:
            n = a.get("attempt", "?")
            fails = a.get("failed_checks") or a.get("why") or []
            params = a.get("params")
            lines.append(f"- attempt {n}: qa_pass={a.get('qa_pass')} post_ok={a.get('post_ok')} fails={len(fails)}")
            if params:
                lines.append(f"  params: {params}")
        lines.append("")
    path = out_dir / "root_cause.md"
    path.write_text("\n".join(lines))
    return str(path)


def same_checks_failed_twice(attempts):
    """True when any check that failed on the previous attempt failed again."""
    if not attempts or len(attempts) < 2:
        return False
    prev = set(attempts[-2].get("failed_checks") or attempts[-2].get("why") or [])
    cur = set(attempts[-1].get("failed_checks") or attempts[-1].get("why") or [])
    return bool(prev and cur and (prev & cur))


def retry_is_allowed(previous_params, next_params, attempts=None):
    """A retry is allowed only when parameters actually change.

    If the same check has already failed twice, stop.
    """
    if next_params is None or next_params == previous_params:
        return False, "retry would reuse the last attempt's parameters"
    if same_checks_failed_twice(attempts or []):
        return False, "same check failed twice"
    return True, ""
