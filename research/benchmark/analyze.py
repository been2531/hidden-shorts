"""Technique analysis of downloaded reference shorts (frames/shot timing only; media is deleted afterwards)."""
import json, re, subprocess, sys, glob, os
import numpy as np
def run(c): return subprocess.run(c, capture_output=True, text=True)
def frame(p, t, w=180):
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", p, "-frames:v", "1", "-vf", f"scale={w}:-2", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True)
    return np.frombuffer(r.stdout, np.uint8).astype(float)
out = {}
for p in sorted(glob.glob("media/*.mp4")):
    vid = os.path.basename(p)[:-4]
    pr = json.loads(run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", p]).stdout)
    dur = float(pr["format"]["duration"])
    sc = run(["nice", "-n", "19", "ffmpeg", "-i", p, "-vf", "scale=180:-2,select='gt(scene,0.28)',showinfo", "-an", "-f", "null", "-"]).stderr
    cuts = [round(float(x), 2) for x in re.findall(r"pts_time:([\d.]+)", sc)]
    shots = [b - a for a, b in zip([0] + cuts, cuts + [dur])]
    sd = run(["ffmpeg", "-i", p, "-vn", "-af", "silencedetect=n=-40dB:d=0.15", "-f", "null", "-"]).stderr
    ends = re.findall(r"silence_end: ([\d.]+)", sd); starts = re.findall(r"silence_start: ([\d.]+)", sd)
    first_audio = 0.0 if (not starts or float(starts[0]) > 0.05) else float(ends[0]) if ends else None
    eb = run(["ffmpeg", "-nostats", "-i", p, "-vn", "-af", "ebur128", "-f", "null", "-"]).stderr
    I = re.findall(r"I:\s+(-?[\d.]+) LUFS", eb)
    f0, fl = frame(p, 0.05), frame(p, max(0, dur - 0.1))
    loop_diff = float(np.abs(f0 - fl).mean()) if f0.size == fl.size and f0.size else None
    # words-per-second from auto subs
    wps = None; first_word = None
    vtts = glob.glob(f"subs/{vid}*.vtt")
    if vtts:
        txt = open(vtts[0]).read(); words = re.findall(r"<(\d+:\d+:\d+\.\d+)><c>\s*([^<]+)</c>", txt)
        cues = re.findall(r"(\d+:\d+:\d+\.\d+) -->", txt)
        def sec(s): h, m, x = s.split(":"); return int(h) * 3600 + int(m) * 60 + float(x)
        if cues: first_word = round(sec(cues[0]), 2)
        plain = re.sub(r"<[^>]+>", "", txt); lines = [l.strip() for l in plain.splitlines() if l.strip() and "-->" not in l and not l.startswith(("WEBVTT", "Kind:", "Language:"))]
        uniq = []; [uniq.append(l) for l in lines if not uniq or uniq[-1] != l]
        nw = len(" ".join(dict.fromkeys(uniq)).split()); wps = round(nw / dur, 2)
    out[vid] = {"duration": round(dur, 2), "cuts": len(cuts), "avg_shot_s": round(float(np.mean(shots)), 2), "median_shot_s": round(float(np.median(shots)), 2),
                "first_cut_s": cuts[0] if cuts else None, "cuts_first_5s": sum(1 for c in cuts if c < 5), "first_audio_s": first_audio, "first_sub_cue_s": first_word,
                "words_per_s": wps, "lufs": float(I[-1]) if I else None, "first_last_frame_diff": round(loop_diff, 1) if loop_diff is not None else None}
    # contact: 0,0.5,1,2,3 s + last 1s
    ts = [0.05, 0.5, 1.0, 2.0, 3.0, dur - 1.0, dur - 0.1]
    os.makedirs("sheets", exist_ok=True)
    inputs = sum([["-ss", str(max(0, t)), "-i", p] for t in ts], [])
    run(["ffmpeg", "-v", "error", "-y"] + inputs + ["-filter_complex", "".join(f"[{i}:v]scale=200:-2,setsar=1,pad=200:356:0:0[v{i}];" for i in range(len(ts))) + "".join(f"[v{i}]" for i in range(len(ts))) + f"hstack={len(ts)}", "-frames:v", "1", f"sheets/{vid}.jpg"])
    print(vid, out[vid], flush=True)
json.dump(out, open("analysis.json", "w"), indent=1)
