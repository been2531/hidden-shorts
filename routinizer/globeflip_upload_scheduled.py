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
RZ_CODE = os.path.dirname(os.path.realpath(__file__))
SRT_DIR = "/workspace/next6/eng_test/country/upload"
meta = os.path.abspath(sys.argv[1]); go = "--go" in sys.argv
m = json.load(open(meta, encoding="utf-8"))
ep = os.path.dirname(meta); slug = os.path.basename(ep)
srt = m.get("captions_srt") or os.path.join(SRT_DIR, f"{slug}.en.srt")
ggt_dir = os.path.join(ep, "ggt")
GGT = os.path.isfile(os.path.join(ggt_dir, "scenes.py")) and os.path.isfile(os.path.join(ggt_dir, "build_summary.json")) and not os.path.exists(os.path.join(ggt_dir, "ep_ggt.py"))
if GGT and not os.path.exists(srt):   # GGT: captions from lines.json + layout.json line times
    sys.path.insert(0, RZ_CODE)
    import rz_srt_from_ggt
    print("building EN captions:", rz_srt_from_ggt.write_for(ep), flush=True)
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
elif GGT:   # GGT: mp4 + hero cover from the build's package.json; publishAt = topic approval planned slot when meta has none
    pk = json.load(open(os.path.join(ep, "package.json"), encoding="utf-8"))
    args += ["--video", pk["mp4"], "--thumb", pk.get("cover") or os.path.join(ep, "thumb", f"cover_{slug}.jpg")]
    if not (m.get("publishAt") or m.get("publish_at_kst")):
        sys.path.insert(0, RZ_CODE)
        import rz_ai_queue
        pa = rz_ai_queue.approval_slot_utc("globeflip", slug)
        if pa:
            args += ["--publish-at", pa]
if not go:
    args.append("--dry-run")
sys.exit(subprocess.run(args).returncode)
