import subprocess
from .config import W, H, FPS, NICE, FFMPEG_THREADS

def encode(frame_iter, vo_wav, ass_path, af, out_mp4, crf=20, preset="veryfast", extra_vf=""):   # storyboard "encode":{"crf","preset"}
    vf = (extra_vf + "," if extra_vf else "") + f"ass={ass_path}"
    cmd = NICE + ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                  "-i", str(vo_wav), "-filter_complex",
                  f"[0:v]noise=alls=1.4:allf=t+u,{vf}[v];[1:a]{af},aresample=48000[a]",
                  "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", str(preset), "-crf", str(crf),
                  "-pix_fmt", "yuv420p",
                  "-r", str(FPS), "-threads", FFMPEG_THREADS, "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                  "-movflags", "+faststart", "-shortest", str(out_mp4)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = 0
    for fr in frame_iter:
        p.stdin.write(fr); n += 1
    p.stdin.close()
    if p.wait() != 0: raise RuntimeError("ffmpeg encode failed")
    return n
