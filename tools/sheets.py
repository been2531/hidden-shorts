"""Verification sheet for one format: 3x5 frames from the encoded mp4 + measured numbers.

    python3 tools/sheets.py paper_diagram
    python3 tools/sheets.py doodle_story --run runs/nfmt/doodle_story --out out/nfmt/s4_sheet.png

The sheet is a *check*, not a deliverable: it pulls the frames straight out of the mp4 that
passed `amp.qa` (so what you look at is what ships), reports the same style metrics the gates
use, and prints duration / render time / loudness / caption chunks / voice from build_log.json.

Labels are English on purpose: the sheet has to render on any machine, and the only bundled
font stack is the OFL Latin set.
"""
import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from nfmt import build as nb          # noqa: E402
from nfmt import config               # noqa: E402


def qc_module(kind):
    if kind == "vec":
        from nfmt import style_vec_qc as qc
    elif kind == "spot":
        from nfmt.spot import qc
    else:
        from nfmt import style_qc as qc
    return qc


def frame_times(log, n_cells, total):
    """One frame per narration scene (beat start + 0.6 s), then even fill to n_cells."""
    times = []
    for a, b in log.get("scene_windows", []):
        t = a + 0.6
        if t < b - 0.1:
            times.append(round(t, 2))
    times = times[: n_cells - 1]
    while len(times) < n_cells:
        k = len(times)
        t = round(total * (k + 0.5) / n_cells, 2)
        if t not in times:
            times.append(t)
        else:
            times.append(round(min(total - 0.15, t + 0.4), 2))
    return sorted(times)[:n_cells]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("format")
    ap.add_argument("--run", default=None, help="run dir (default runs/nfmt/<format>)")
    ap.add_argument("--out", default=None)
    ap.add_argument("--cols", type=int, default=3)
    ap.add_argument("--rows", type=int, default=5)
    a = ap.parse_args()

    fmt = nb.make(a.format)
    key = getattr(fmt, "key", a.format)
    run = Path(a.run) if a.run else config.RUNS / key
    mp4 = run / f"{key}.mp4"
    log = json.loads((run / "build_log.json").read_text())
    qc = qc_module(getattr(fmt, "style_gate", None))
    total = log["duration_s"]

    cells = a.cols * a.rows
    times = frame_times(log, cells, total)
    rows_n = (len(times) + a.cols - 1) // a.cols
    tw = 300
    th = int(tw * config.H / config.W)
    pad, head, label, panel = 14, 132, 34, 470
    W = pad + a.cols * (tw + pad) + panel
    H = head + rows_n * (th + label + pad) + 44
    sheet = Image.new("RGB", (W, H), (247, 246, 242))
    d = ImageDraw.Draw(sheet)
    fb = lambda s: ImageFont.truetype(config.F_BOLD, s)
    fm = lambda s: ImageFont.truetype(config.F_SB, s)

    d.text((pad + 4, 22), f"{a.format} · {getattr(fmt, 'out_name', '')} · verification sheet",
           font=fb(30), fill=(26, 30, 38))
    d.text((pad + 4, 64), f"{total:.2f}s · {config.W}x{config.H} · {config.FPS} fps · H.264/AAC · "
                          f"{log['lufs_mix']} LUFS · voice {log.get('tts_voice')} {log.get('tts_rate')} · "
                          f"word clock {log.get('word_timing_source')}", font=fm(17), fill=(96, 104, 116))
    d.text((pad + 4, 92), f"QA {log['qa']['passed']}/{log['qa']['n']} "
                          f"{'PASS' if log['qa']['pass'] else 'FAIL ' + str(log['qa']['failed'])} · "
                          f"render {log['render_s']}s ({log['s_per_frame']*1000:.0f} ms/frame) · "
                          f"build {log['wall_s']}s · captions {log['caption_report'].get('chunks')} chunks",
           font=fm(17), fill=(96, 104, 116))

    rows = []
    for i, t in enumerate(times):
        im = qc.frame_at(str(mp4), t)
        if im is None:
            continue
        m = qc.metrics(im)
        rows.append((t, m))
        x = pad + (i % a.cols) * (tw + pad)
        y = head + (i // a.cols) * (th + label + pad)
        sheet.paste(im.resize((tw, th), Image.LANCZOS), (x, y))
        d.rectangle([x, y, x + tw - 1, y + th - 1], outline=(208, 206, 198), width=1)
        d.text((x + 5, y + 6), f"{t:.2f}s", font=fb(17), fill=(176, 60, 48))

    xr = pad + a.cols * (tw + pad) + 4
    yy = head
    d.text((xr, yy), "measured on the shipped frames", font=fm(17), fill=(26, 30, 38))
    yy += 30
    keys = [k for k in ("n90", "sat_hi", "soft", "bg", "colors_n90", "bg_frac", "red_frac")
            if rows and k in rows[0][1]][:5]
    d.text((xr, yy), f"{'t':>6}" + "".join(f"{k:>9}" for k in keys), font=fm(13), fill=(120, 126, 138))
    yy += 18
    for t, m in rows:
        d.text((xr, yy), f"{t:>6.2f}" + "".join(f"{m[k]:>9}" for k in keys), font=fm(13),
               fill=(52, 58, 70))
        yy += 17
    yy += 10
    g = qc.gate([m for _, m in rows])
    d.text((xr, yy), "style gate " + ("PASS" if g["pass"] else "FAIL"), font=fb(18),
           fill=(40, 130, 70) if g["pass"] else (190, 50, 40))
    yy += 26
    for k, v in g["checks"].items():
        d.text((xr, yy), f"{'ok ' if v else 'NO '} {k}", font=fm(14),
               fill=(52, 58, 70) if v else (190, 50, 40))
        yy += 17
    yy += 10
    for k in ("timed_words", "script_words", "frames", "duration_s", "lufs_vo"):
        if k in log:
            d.text((xr, yy), f"{k:14} {log[k]}", font=fm(14), fill=(52, 58, 70))
            yy += 17

    out = Path(a.out) if a.out else (config.OUT / f"{getattr(fmt, 'out_name', key).replace('.mp4', '')}_sheet.png")
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print(out, sheet.size, "gate", g["pass"])


if __name__ == "__main__":
    main()
