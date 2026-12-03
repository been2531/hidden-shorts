#!/usr/bin/env python3
"""ci_run - the CI entry point: one spec in, one mp4 and one QA sidecar out.

Before this, the pieces were separate commands and the exit code lied: the
builder printed "SOME GATES FAILED" and returned 0, so an Actions step stayed
green over a failed film.  This module is the whole contract the workflow calls:

    python -m engine.ci_run --spec episodes/libya_vs_philippines.json --out ci_out

  out/<id>.mp4            the delivered film
  out/<id>.qa.json        longform.qa/1.0 - checks{gate: bool}, duration_s, size_mb,
                          lufs, failed[] - read by tools/ci_common.verdict()
  out/<id>.en.srt         the English caption track, cut from the narration clock that was
                          already measured (engine.captions; no second transcription)
  out/<id>.sheet.jpg      9 cut stills in one 16:9 strip (what the eye checks)
  out/<id>.thumbnail.png  the 1280x720 still (drawn from the spec, or the opening cut)
  out/<id>.plates.json    every plate, its hash key and whether it was a cache hit
  exit 0 only when every gate passed and every declared plate was produced.

`--stage` mirrors engine.episode_builder (`plates`, `plan`, `audio`, `render`, `qc`,
`all`); `all` is the CI path.  Nothing here relaxes a gate: the thresholds live in
engine.qc_longform and are read, never set.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import engine  # noqa: F401  (path bootstrap)
from engine import captions as CAP
from engine import episode_builder as EB
from engine import ffmpeg as FF
from engine import plates as PL
from engine import thumbnail as TH

HERE = Path(__file__).resolve().parent.parent          # longform/
SCHEMA = "longform.qa/1.0"


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def cut_sheet(stills: list[str], out: Path, title: str = "") -> Path | None:
    """The nine cut stills as one image: a reviewer sees the film without the mp4."""
    from PIL import Image, ImageDraw
    from engine import fonts
    imgs = []
    for s in stills:
        try:
            imgs.append((Path(s).stem, Image.open(s).convert("RGB")))
        except Exception:
            continue
    if not imgs:
        return None
    tw, th, pad, head = 640, 360, 6, 34
    cols = 3
    rows = (len(imgs) + cols - 1) // cols
    W = cols * tw + (cols + 1) * pad
    H = head + rows * (th + 22) + pad
    sheet = Image.new("RGB", (W, H), (10, 12, 16))
    d = ImageDraw.Draw(sheet)
    f = fonts.load(18, "600")
    fs = fonts.load(12, "500")
    d.text((pad, 8), title[:110], fill=(230, 236, 244), font=f)
    for i, (name, im) in enumerate(imgs):
        x = pad + (i % cols) * (tw + pad)
        y = head + (i // cols) * (th + 22)
        sheet.paste(im.resize((tw, th), Image.LANCZOS), (x, y))
        d.text((x + 4, y + th + 4), name.replace("_", " ")[:70], fill=(196, 204, 214), font=fs)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=88)
    return out


def build(spec_path: Path, out_dir: Path, *, stage: str = "all", force_plates: bool = False,
          seg: float = 12.0, quiet: bool = False) -> dict:
    spec = EB.load_spec(Path(spec_path))
    ep_id = spec["id"]
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    bd = EB.build_dir(ep_id)
    report: dict = dict(schema=SCHEMA, id=ep_id, title=spec.get("title", ""), at=_now(),
                        spec=str(spec_path), build=str(bd), stage=stage,
                        ffmpeg=FF.version_line(),
                        encoder=spec.get("encoder") or {}, notes=[])
    t0 = time.time()

    # 1) plates: a declared plate that cannot be built stops the run here, not at frame 1200
    if stage in ("plates", "all"):
        rep = PL.warm(Path(spec_path), force=force_plates, quiet=quiet)
        (out_dir / f"{ep_id}.plates.json").write_text(
            json.dumps(rep, indent=1, ensure_ascii=False) + "\n")
        report["credits"] = sorted({r.get("credit") for r in rep["plates"] if r.get("credit")})
        report["plates"] = dict(n=len(rep["plates"]), built=rep["built"],
                                missing=[dict(scene=m["scene"], where=m["where"],
                                              kind=m["kind"], error=m.get("error"))
                                         for m in rep["missing"]])
        if rep["missing"]:
            report["pass"] = False
            report["failed"] = [f"plate {m['scene']}/{m['where']} ({m['kind']}): {m.get('error')}"
                                for m in rep["missing"]]
            report["seconds"] = round(time.time() - t0, 1)
            report["mp4"] = None
            report["checks"] = {}
            (out_dir / f"{ep_id}.qa.json").write_text(
                json.dumps(report, indent=1, ensure_ascii=False) + "\n")
            print(f"\nPLATES MISSING - {len(rep['missing'])} (no render attempted)", file=sys.stderr)
            return report
        if stage == "plates":
            report["checks"] = {}
            report["failed"] = []
            report["pass"] = True
            report["mp4"] = None
            report["seconds"] = round(time.time() - t0, 1)
            return report

    # 2) plan -> audio -> render -> qc, all inside build/<id>/
    deliver = out_dir / f"{ep_id}.mp4"
    qa_stage = "all" if stage == "all" else stage
    res = EB.run(Path(spec_path), "all" if qa_stage == "all" else qa_stage,
                 deliver=deliver, seg=seg, build=bd, quiet=quiet)

    # 2b) the caption track: the same narration clock the mix was built from, one level
    #     finer than the gated subtitle windows.  Written whenever audio exists (also on a
    #     failing gate, so a reviewer can still read the film they are judging); a caption
    #     problem is recorded and never turns a green film red.
    cap: dict = {}
    if stage in ("audio", "render", "qc", "all") and res.get("audio"):
        try:
            cap = CAP.build_for_run(bd, out_dir / f"{ep_id}.{CAP.SRT_LANG}.srt", res.get("audio"))
        except Exception as e:  # noqa: BLE001 - the film is already made; say so, do not fail it
            cap = {"path": None, "error": f"{type(e).__name__}: {str(e)[:200]}"}
        if cap.get("path"):
            report["notes"].append(
                f"captions {CAP.SRT_LANG}: {cap['cues']} cues, {cap['estimated']} estimated, "
                f"max {cap['max_cps']} cps -> {Path(cap['path']).name}")
            if not quiet:
                print(f"  captions {Path(cap['path']).name}  {cap['cues']} cues  "
                      f"{cap['words']} words  max {cap['max_cps']} cps"
                      + (f"  ({cap['estimated']} estimated)" if cap["estimated"] else ""))
        else:
            why = cap.get("error") or "no narration in this run"
            report["notes"].append(f"captions {CAP.SRT_LANG}: not written ({why})")
            print(f"  captions: not written ({why})", file=sys.stderr)
    qc = (res.get("qc") or {})
    checks = dict(qc.get("checks") or {})
    failed = [k for k, v in checks.items() if v is False]
    file_p = qc.get("file") or {}
    audio_p = qc.get("audio") or {}
    ok = bool(qc.get("ok")) and not failed and deliver.is_file()

    report.update(dict(
        mp4=str(deliver) if deliver.is_file() else None,
        duration_s=file_p.get("seconds"), size_mb=file_p.get("mb"),
        lufs=audio_p.get("I"), true_peak=audio_p.get("TP"), lra=audio_p.get("LRA"),
        checks=checks, failed=failed,
        plan=res.get("plan"), audio=res.get("audio"), render=res.get("render"),
        mux=res.get("mux"),
        gates=[dict(gate=g["gate"], passed=g["passed"], detail=g.get("detail", ""))
               for g in (qc.get("check_details") or [])],
    ))
    report["pass"] = bool(ok) if qa_stage in ("all", "qc") else True
    if qa_stage not in ("all", "qc"):
        # partial stage (plan/audio/render): nothing to certify yet - no sidecar, so no
        # reader can mistake a half-run for a verdict
        print(f"\n{ep_id}: stage {qa_stage} done ({report.get('seconds')}s)")
        return report
    sheet = cut_sheet(qc.get("cuts") or [], out_dir / f"{ep_id}.sheet.jpg", spec.get("title", ""))
    report["sheet"] = str(sheet) if sheet else None
    # the 1280x720 still YouTube gets: composed from the spec when it names a layout,
    # else a frame of the opening cut - the film-frame path every old spec still takes
    try:
        plan_doc = res.get("plan")
        if isinstance(plan_doc, str) and Path(plan_doc).is_file():
            plan_doc = json.loads(Path(plan_doc).read_text())
        if deliver.is_file() and isinstance(plan_doc, dict):
            th = TH.build_for_run(deliver, plan_doc, out_dir / f"{ep_id}.thumbnail.png")
            report["thumbnail"] = th
            if not quiet:
                where = f"t={th['at']}s" if "at" in th else f"{th.get('layout', 'designed')}"
                print(f"  thumbnail {Path(th['path']).name}  {where}  {TH.TW}x{TH.TH}")
        else:
            report["thumbnail"] = None
            report["notes"].append("thumbnail: not written (no plan to time the opening cut on)")
    except Exception as e:  # a thumbnail must never turn a green film red
        report["thumbnail"] = None
        report["notes"].append(f"thumbnail: not written ({type(e).__name__}: {str(e)[:160]})")
    report["seconds"] = round(time.time() - t0, 1)
    (out_dir / f"{ep_id}.qa.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n")
    print(f"\n{ep_id}: {'PASS' if ok else 'FAIL'}  {report.get('duration_s')}s  "
          f"{report.get('size_mb')} MB  {len(checks)} gates"
          + (f"  failed: {', '.join(failed)}" if failed else ""))
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="long-form CI run: spec -> mp4 + longform.qa/1.0")
    ap.add_argument("--spec", default="episodes/libya_vs_philippines.json")
    ap.add_argument("--out", default="ci_out")
    ap.add_argument("--stage", default="all",
                    choices=["plates", "plan", "audio", "render", "qc", "all"])
    ap.add_argument("--force-plates", action="store_true")
    ap.add_argument("--segment", type=float, default=12.0)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)
    rep = build(Path(a.spec), Path(a.out), stage=a.stage, force_plates=a.force_plates,
                seg=a.segment, quiet=a.quiet)
    return 0 if rep.get("pass") else 1


if __name__ == "__main__":
    sys.exit(main())
