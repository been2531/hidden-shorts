"""Low-res full-length preview for motion QA (captions + narration + SFX).

    python3 tools/preview_episode.py storyboards/hs_016_power_bank.json \
        --mp4 out/hs_016_power_bank/preview_hs_016.mp4

Does not edit the source storyboard. Overrides size/fps/encode only in memory.
"""
import argparse, json, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from amp.run import produce
from amp import storyboard as sblib


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sb")
    ap.add_argument("--mp4", required=True)
    ap.add_argument("--width", type=int, default=540)
    ap.add_argument("--height", type=int, default=960)
    ap.add_argument("--fps", type=int, default=24)
    args = ap.parse_args()

    sb = json.loads(json.dumps(sblib.load(args.sb)))
    sb["shot_defaults"] = {
        **sb.get("shot_defaults", {}),
        "width": args.width, "height": args.height, "fps": args.fps,
    }
    for sc in sb.get("scenes") or []:
        vis = sc.get("visual") or {}
        if vis.get("type") == "shot":
            vis["width"] = args.width
            vis["height"] = args.height
            vis["fps"] = args.fps
    sb["encode"] = {**sb.get("encode", {}), "crf": 20, "preset": "veryfast"}

    mp4_path = Path(args.mp4)
    if not mp4_path.is_absolute():
        mp4_path = ROOT / mp4_path
    mp4_path.parent.mkdir(parents=True, exist_ok=True)
    out_dir = mp4_path.parent / f"{mp4_path.stem}_work"
    dmin, dmax = (sb.get("duration_range") or [38, 40])[:2]
    log = produce(args.sb, sb, out_dir, dmin, dmax, verbose=True)
    src = out_dir / f"{sb['id']}.mp4"
    if not log.get("shots") or not src.exists():
        (mp4_path.parent / f"{mp4_path.stem}_log.json").write_text(json.dumps({
            "mp4": str(mp4_path), "src": str(src), "qa": log.get("qa"),
            "prerender": log.get("prerender"), "postrender": log.get("postrender"),
            "publish_status": log.get("publish_status"),
        }, indent=1, default=str))
        raise SystemExit(f"preview encode missing: {src} prerender={log.get('prerender', {}).get('ok')} why={log.get('prerender', {}).get('why')}")
    shutil.copy2(src, mp4_path)
    summary = {
        "mp4": str(mp4_path),
        "src": str(src),
        "duration_s": log.get("total"),
        "qa": log.get("qa"),
        "prerender": log.get("prerender"),
        "postrender": log.get("postrender"),
        "publish_status": log.get("publish_status"),
        "alert": log.get("alert"),
        "video_review": log.get("video_review"),
        "blender_hook": log.get("blender_hook"),
        "steps": log.get("steps"),
        "spans": log.get("spans"),
        "word_timing_source": log.get("word_timing_source"),
    }
    (mp4_path.parent / f"{mp4_path.stem}_log.json").write_text(json.dumps(summary, indent=1, default=str))
    print("PREVIEW_OK", mp4_path, "dur", log.get("total"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
