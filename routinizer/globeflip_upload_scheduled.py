#!/usr/bin/env python3
"""upload_scheduled.py <meta.json> [--go]   (GlobeFlip episode upload step -> routinizer unified uploader)
Template source: /home/box/routinizer/repos/hidden-shorts-routinizer/routinizer/globeflip_upload_scheduled.py; per-episode copies
of this file all delegate to rz_youtube_upload.py, so every new copy inherits the unified path.
  - dry run unless --go (rz_youtube_upload.py upload --dry-run)
  - builds the EN .srt (country/upload/<slug>.en.srt) from the render if missing: flipcut ggt (gen_srt_fc.py) or the
    episode render script's own caption chunks (rz_srt_from_render.py)
  - everything else (topic approval, QC, thumbnail, channel guard, private-first + publish gate, captions, playlist,
    localizations check, first comment, never twice) is enforced by rz_youtube_upload.py with channels.json "globeflip".
Never calls thumbnails.set. Old inline uploader kept as upload_scheduled.py.bak_20261104_unified."""
import glob, json, os, subprocess, sys
RZ = "/home/box/routinizer"
SRT_DIR = "/workspace/next6/eng_test/country/upload"
meta = os.path.abspath(sys.argv[1]); go = "--go" in sys.argv
m = json.load(open(meta, encoding="utf-8"))
ep = os.path.dirname(meta); slug = os.path.basename(ep)
srt = m.get("captions_srt") or os.path.join(SRT_DIR, f"{slug}.en.srt")
if not os.path.exists(srt):
    ggt = os.path.join(ep, "ggt")
    if os.path.dirname(os.path.abspath(m.get("file", ""))) == ggt and os.path.exists(f"{ggt}/episode.json") and os.path.exists(f"{ggt}/build_ggt/timeline.json") and \
            "caps" in json.load(open(f"{ggt}/episode.json")):
        cmd = ["python3", f"{SRT_DIR}/gen_srt_fc.py", ggt, srt]
    else:
        rs = [f for f in sorted(glob.glob(f"{ep}/*.py") + glob.glob(f"{ep}/v*/*.py"), key=os.path.getmtime, reverse=True)
              if not os.path.basename(f).startswith("upload_") and "\nCHUNKS = {" in open(f, errors="ignore").read()]
        cmd = ["/workspace/venv-map/bin/python", f"{RZ}/rz_srt_from_render.py", rs[0], srt] if rs else None
    if cmd:
        print("building EN captions:", " ".join(cmd[1:]), flush=True)
        subprocess.run(["nice", "-n", "10"] + cmd, check=False)
    if not os.path.exists(srt):
        print("WARN: no EN .srt could be built; the unified uploader will refuse (captions required)", flush=True)
up = os.path.join(ep, "upload.json")
if go and os.path.exists(up) and json.load(open(up)).get("id") and "--replace" not in sys.argv:
    sys.exit(f"REFUSED: {slug} already uploaded as {json.load(open(up))['id']} ({up}); add --replace only for an approved re-upload")
args = ["python3", f"{RZ}/rz_youtube_upload.py", "upload", "--channel", "globeflip", "--meta", meta]
if m.get("file"):
    args += ["--video", m["file"]]
if not go:
    args.append("--dry-run")
sys.exit(subprocess.run(args).returncode)
