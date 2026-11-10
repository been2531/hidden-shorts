"""ONE command, whole deterministic chain, unattended:
    nice -n 19 python3 -m amp.make_episode storyboards/<id>.json [--out DIR] [--min 25 --max 60]
storyboard validate -> shots (shotlib templates + cache) + parallax -> TTS -> word timings -> captions -> voice FX + SFX mix
-> visuals + encode -> QA -> contact sheet -> timing log -> compact summary (summary.json + SUMMARY.md, printed).
The bot only reads SUMMARY.md / the printed summary. Judgment steps (topic, script/storyboard, final review, upload OK) stay with the bot/owner.
Exit codes: 0 = QA pass | 2 = QA fail (video written, see failed checks) | 10 = storyboard invalid | 11 = shot/parallax render failed | 12 = other pipeline error"""
import argparse, csv, json, subprocess, sys, time, traceback
from datetime import datetime
from pathlib import Path
from .config import ROOT, W, H

def contact_sheet(mp4, spans, out_jpg, cols=6, tw=240):
    from PIL import Image, ImageDraw, ImageFont
    th = round(tw * H / W); pts = [((a + b) / 2, lab) for a, b, lab in spans]
    cols = max(1, min(cols, len(pts) or 1)); rows = (len(pts) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * th), (244, 239, 228)); d = ImageDraw.Draw(sheet); f = ImageFont.load_default(18)
    for i, (t, lab) in enumerate(pts):
        p = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(mp4), "-frames:v", "1", "-vf", f"scale={tw}:{th}", "-f", "image2pipe", "-vcodec", "mjpeg", "-"], capture_output=True)
        if p.stdout:
            import io; im = Image.open(io.BytesIO(p.stdout)); x, y = (i % cols) * tw, (i // cols) * th; sheet.paste(im, (x, y))
            d.text((x + 6, y + 6), f"{t:.1f}s {lab}", fill=(255, 230, 80), font=f, stroke_width=2, stroke_fill=(0, 0, 0))
    sheet.save(out_jpg, quality=88); return str(out_jpg)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("sb"); ap.add_argument("--out"); ap.add_argument("--min", type=float); ap.add_argument("--max", type=float)
    a = ap.parse_args(); t0 = time.time()
    from . import storyboard, run
    try: sb = storyboard.load(a.sb)
    except Exception as e: print(json.dumps({"exit": 10, "error": str(e)})); return 10
    dr = sb.get("duration_range", [25, 60]); dmin = a.min if a.min is not None else dr[0]; dmax = a.max if a.max is not None else dr[1]
    out = Path(a.out or ROOT / "out" / sb["id"])
    try: log = run.produce(a.sb, sb, out, dmin, dmax)
    except RuntimeError as e:
        code = 11 if "shot render failed" in str(e) else 12
        print(json.dumps({"exit": code, "error": str(e)[:600]})); return code
    except Exception as e:
        (out / "error.txt").parent.mkdir(parents=True, exist_ok=True); (out / "error.txt").write_text(traceback.format_exc())
        print(json.dumps({"exit": 12, "error": repr(e)[:400], "trace": str(out / "error.txt")})); return 12
    mp4 = out / f"{sb['id']}.mp4"; ts = time.time()
    sheet = contact_sheet(mp4, log["spans"], out / f"{sb['id']}_contact_sheet.jpg"); log["steps"]["contact_sheet"] = round(time.time() - ts, 2)
    wall = round(time.time() - t0, 1); qa = log["qa"]; failed = [k for k, v in qa["checks"].items() if v is False] if isinstance(qa.get("checks"), dict) else []
    sh = log.get("shots", {}); runner = sh.get("runner", [])
    summ = {"exit": 0 if qa["pass"] else 2, "id": sb["id"], "mp4": str(mp4), "contact_sheet": sheet, "duration_s": log["total"], "wall_s": wall,
            "steps_s": log["steps"], "qa_pass": qa["pass"], "qa_failed": failed,
            "shots": {"total": len(sh.get("shots", [])), "cache_hits": sh.get("cache_hits", 0), "rendered": sh.get("rendered", 0),
                      "render_frames": sum(r.get("frames", 0) for r in runner), "s_per_frame": round(sum(r.get("render_s", 0) for r in runner) / max(1, sum(r.get("frames", 0) for r in runner)), 3)},
            "word_timing_source": log.get("word_timing_source"), "finished": datetime.now().strftime("%Y-%m-%d %H:%M KST")}
    (out / "summary.json").write_text(json.dumps(summ, indent=1))
    md = [f"# {sb['id']} — {'PASS' if qa['pass'] else 'QA FAIL'} (exit {summ['exit']})", f"- video: `{mp4}` ({log['total']:.1f} s)", f"- contact sheet: `{sheet}`",
          f"- wall time: **{wall/60:.1f} min** ({wall:.0f} s) — " + ", ".join(f"{k} {v:.0f}s" for k, v in log["steps"].items()),
          f"- shots: {summ['shots']['total']} ({summ['shots']['cache_hits']} cache hits, {summ['shots']['rendered']} rendered, {summ['shots']['render_frames']} frames @ {summ['shots']['s_per_frame']} s/frame)",
          f"- QA failed checks: {', '.join(failed) if failed else 'none'}", f"- finished {summ['finished']}"]
    (out / "SUMMARY.md").write_text("\n".join(md) + "\n")
    lf = ROOT / "out" / "episode_timings.csv"; new = not lf.exists()
    with lf.open("a", newline="") as f:
        w = csv.writer(f)
        if new: w.writerow(["finished", "id", "duration_s", "wall_s", "shots_s", "shots_rendered", "cache_hits", "qa_pass"])
        w.writerow([summ["finished"], sb["id"], log["total"], wall, log["steps"].get("shots"), summ["shots"]["rendered"], summ["shots"]["cache_hits"], qa["pass"]])
    print("\n".join(md)); return summ["exit"]

if __name__ == "__main__": raise SystemExit(main())
