"""Automated QA on a rendered mp4. Returns dict with checks + overall pass."""
import json, re, subprocess
from .config import W, H, FPS

def _probe(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(p)], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)

def run(mp4, dur_range=(45, 90), lufs=(-15.5, -12.5), caption_report=None):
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
    return {"file": str(mp4), "duration": round(dur, 3), "size_bytes": int(j["format"]["size"]), "integrated_lufs": I,
            "true_peak_dbfs": tp, "black_segments": blacks, "silences": sil, "checks": c, "pass": all(c.values())}
