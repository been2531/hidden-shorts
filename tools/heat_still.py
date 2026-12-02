"""One-still heat root-cause probe (no full render).

    python3 tools/heat_still.py hs_021 [--label heat_spread] [--u 0.5]

Renders a single 540x960 frame of the heat shot with the same spec
amp.shots.resolve builds (sample_us=[u]), behind the box load gate, then
saves still | visible-hot-cell mask | emissive pixels side by side in
out/<ep>/heat_debug/ with the measured numbers.
"""
from __future__ import annotations

import argparse, json, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def diag_sheet(im, dest: Path) -> dict:
    import numpy as np
    from PIL import Image
    from tools import frame_check as fc
    im = im.convert("RGB")
    if im.width > 540:
        im = im.resize((540, int(im.height * 540 / im.width)), Image.LANCZOS)
    a = np.asarray(im).astype(float)
    mask, glow = fc._visible_hot_cell_mask(im)
    def ov(m, col):
        o = a.copy()
        if m is not None:
            o[m] = o[m] * 0.35 + np.array(col) * 0.65
        return Image.fromarray(o.astype(np.uint8))
    sheet = Image.new("RGB", (im.width * 3, im.height), "white")
    sheet.paste(im, (0, 0)); sheet.paste(ov(mask, (0, 90, 255)), (im.width, 0)); sheet.paste(ov(glow, (0, 255, 0)), (im.width * 2, 0))
    dest.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(dest, quality=90)
    out = {"hot_cell_emissive": round(fc.hot_cell_emissive_frac(im), 4),
           "clipped_white": round(fc.hot_region_clip_frac(im), 4),
           "glow_px": int(glow.sum()) if glow is not None else 0,
           "mask_px": int(mask.sum()) if mask is not None else 0,
           "overlap_px": int((mask & glow).sum()) if mask is not None and glow is not None else 0}
    if mask is not None and mask.any():
        out["mask_rgb_p90"] = [round(float(x), 1) for x in np.percentile(a[mask], 90, axis=0)]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("ep"); ap.add_argument("--label", default="heat_spread"); ap.add_argument("--u", type=float, default=0.5)
    ap.add_argument("--no-gate", action="store_true")
    a = ap.parse_args(argv)
    from amp import storyboard as sbl
    from amp.shots import _walk, apply_house_look, _code_version, SHOTLIB
    sbp = next(iter(sorted((ROOT / "storyboards").glob(f"{a.ep}*.json"))))
    sb = sbl.load(str(sbp))
    out_dir = ROOT / "out" / sb["id"] / "heat_debug"
    spec = None
    for scene, si, owner, slot, v in list(_walk(sb)):
        if v.get("type") == "shot" and v.get("label") == a.label:
            raw = dict(v.get("params") or {})
            if v.get("object"):
                v["params"] = {**json.loads((SHOTLIB / "objects" / f"{v['object']}.json").read_text()), **raw}
            v["params"] = apply_house_look(v.get("params") or {}, scene, si, v, raw, sb)
            spec = {"template": v["template"], "params": v["params"], "seconds": v.get("seconds", 3.0),
                    "width": 540, "height": 960, "fps": v.get("fps", 30), "sample_us": [a.u],
                    "version": _code_version(v["template"])}
            break
    if spec is None:
        raise SystemExit(f"no shot labelled {a.label}")
    if not a.no_gate:
        sys.path.insert(0, str(Path(os.environ.get("ROUTINIZER") or (Path.home() / "routinizer"))))
        try:
            import rz_loadgate
            rz_loadgate.wait(timeout=3600, poll=30)
        except ImportError:
            pass
    work = out_dir / "still_work"
    if work.exists():
        import shutil; shutil.rmtree(work)
    jf = out_dir / "still_job.json"
    out_dir.mkdir(parents=True, exist_ok=True)
    jf.write_text(json.dumps([{**spec, "out": str(work)}]))
    t = time.time()
    p = subprocess.run(["nice", "-n", "19", "taskset", "-c", "0-1", "node", str(SHOTLIB / "runner.mjs"), str(jf)],
                       cwd=SHOTLIB, capture_output=True, text=True)
    if p.returncode:
        raise SystemExit(f"still render failed: {p.stdout[-600:]} {p.stderr[-400:]}")
    from PIL import Image
    fr = sorted(work.glob("*.jpg"))[0]
    still = out_dir / f"{a.label}_u{a.u:.2f}_540.jpg"
    Image.open(fr).convert("RGB").save(still, quality=92)
    res = diag_sheet(Image.open(still), out_dir / f"{a.label}_u{a.u:.2f}_540_diag.jpg")
    res.update({"still": str(still.relative_to(ROOT)), "render_s": round(time.time() - t, 1),
                "engine_version": spec["version"]})
    (out_dir / "heat_still.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res))


if __name__ == "__main__":
    main()
