#!/usr/bin/env python3
"""episode_builder - one episode spec in, one film out (plan -> audio -> render -> qc).

The v2 film was five scripts with one episode's numbers spread through them.
This is the whole pipeline behind one file, and the episode is data:

    python -m engine.episode_builder --spec episodes/libya_vs_philippines.json \
        --stage all --deliver build/<spec id>/film.mp4

    --stage plan     validate the spec, lay the cuts on the measured takes
    --stage audio    produce (or reuse) the mix those cuts were derived from
    --stage frames   one still per cut + a contact sheet, for the eye
    --stage render   the film (segments, then a stream-copy join)
    --stage qc       the gates, the 0.5 s strip, the cut stills, the proof sheet
    --stage all      all of the above

The spec's contract (`episodes/README.md`): id/title/duration/fps, timing, audio,
encoder, style, and a list of scenes - each one a template name, the narration
lines it carries, the cue lines it turns on, and a `params` block the template
reads.  Nothing in the engine knows Libya.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import engine  # noqa: F401
from engine import audio as EA
from engine import fonts
from engine import render as ER
from engine import scene_templates as ST

HERE = Path(__file__).resolve().parent.parent
BUILD = HERE / "build" / "v3"          # the v3 film's original working dir (kept for old scripts)


def build_dir(spec_id: str | None = None) -> Path:
    """One working directory per episode: `build/<spec id>/`.

    Before this, every episode wrote build/v3 - a second spec overwrote the first
    one's plan, mix and traces, and a CI run could not tell which film the sheet
    was describing.  `spec_id` empty keeps the old `build/v3` name.
    """
    return HERE / "build" / (spec_id or "v3")
TEMPLATES = set(ST.TEMPLATES)
REQUIRED_SPEC = ("id", "duration", "fps", "timing", "scenes")


# --------------------------------------------------------------------- spec ---
def load_spec(path: Path) -> dict:
    """A spec is JSON or YAML - the same document, whichever is easier to edit."""
    path = Path(path)
    text = path.read_text()
    if path.suffix.lower() in (".yaml", ".yml"):
        import yaml

        spec = yaml.safe_load(text)
    else:
        spec = json.loads(text)
    missing = [k for k in REQUIRED_SPEC if k not in spec]
    if missing:
        raise ValueError(f"spec missing {missing}")
    if not spec["scenes"]:
        raise ValueError("spec has no scenes")
    seen = set()
    for sc in spec["scenes"]:
        for k in ("scene", "template", "lines"):
            if k not in sc:
                raise ValueError(f"scene {sc.get('scene')!r} missing {k!r}")
        if sc["template"] not in TEMPLATES:
            raise ValueError(f"scene {sc['scene']!r}: unknown template {sc['template']!r}")
        for lid in sc["lines"]:
            if lid in seen:
                raise ValueError(f"line {lid!r} used twice")
            seen.add(lid)
        if not sc["lines"]:
            raise ValueError(f"scene {sc['scene']!r} carries no lines")
    return spec


def estimate_duration(spec: dict, base: Path = HERE) -> float:
    """The length the narration needs: same breath/chapter rules as `build_plan`."""
    timing = spec["timing"]
    tp = Path(timing.get("takes", "build/takes.json"))
    if not tp.is_absolute():
        tp = base / tp
    takes = {t["id"]: t for t in json.loads(tp.read_text())["takes"]}
    cursor = float(timing.get("pre", 1.2))
    chapter = float(timing.get("chapter", 0.78))
    breath = float(timing.get("breath", 0.55))
    for sc in spec["scenes"]:
        ids = sc["lines"]
        for k, lid in enumerate(ids):
            cursor += takes[lid]["dur"] + (chapter if k == len(ids) - 1 else breath)
    return round(cursor - chapter + float(timing.get("tail", 1.16)), 2)


def build_plan(spec_path: Path, out: Path | None = None) -> tuple[dict, Path]:
    """Lay the cuts on the takes: identical rules to v2, so the same words land
    on the same frames and a reused mix stays in sync."""
    spec = load_spec(spec_path)
    base = HERE
    timing = spec["timing"]
    takes_path = Path(timing.get("takes", "build/takes.json"))
    if not takes_path.is_absolute():
        takes_path = base / takes_path
    doc = json.loads(takes_path.read_text())
    takes = {t["id"]: t for t in doc["takes"]}

    pre = float(timing.get("pre", 1.2))
    lead = float(timing.get("lead", 0.10))
    breath = float(timing.get("breath", 0.55))
    chapter = float(timing.get("chapter", 0.78))
    target = float(spec["duration"])

    cuts, lines, cues_by_scene = [], [], {}
    cursor = pre
    for si, sc in enumerate(spec["scenes"]):
        t0 = max(0.0, cursor - lead)
        ids = sc["lines"]
        cues_by_scene.setdefault(sc["scene"], {})
        for k, lid in enumerate(ids):
            if lid not in takes:
                raise KeyError(f"scene {sc['scene']!r}: take {lid!r} not in {takes_path}")
            tk = takes[lid]
            lines.append(dict(id=lid, cut=f"C{si}", start=round(cursor, 4), text=tk["text"],
                              src=str(tk.get("wav", "")), words=tk.get("words", []),
                              dur_hint=tk["dur"], emphasis=[]))
            for name, clid in (sc.get("cues") or {}).items():
                if clid == lid:
                    cues_by_scene[sc["scene"]][name] = round(cursor, 3)
            cursor += tk["dur"] + (chapter if k == len(ids) - 1 else breath)
        cuts.append(dict(id=f"C{si}", scene=sc["scene"], template=sc["template"],
                         t0=round(t0, 4), dur=round(cursor - t0, 4), lines=ids,
                         params=sc.get("params") or {}))
    last_word_end = cursor - chapter
    tail = round(target - last_word_end, 4)
    if tail < 0:
        raise ValueError(f"narration ends at {last_word_end:.2f}s, past the {target:.2f}s target")
    cuts[-1]["dur"] = round(target - cuts[-1]["t0"], 4)
    for c in cuts:
        c["t1"] = round(c["t0"] + c["dur"], 4)

    plan = dict(
        id=spec["id"], title=spec.get("title", ""), duration=target,
        fps=int(spec["fps"]),
        grid=spec.get("grid") or dict(mode="picture", ladder=[40, 43, 46, 50, 56, 64, 72, 80, 88, 96],
                                      pop_tol=0.09),
        bed=spec.get("bed") or dict(profile="docu_long", level_db=-21.0, duck_db=-5.0,
                                    lift_db=5.0, pulse_hz=52.0, lift_s=0.5),
        voice=spec.get("voice") or doc.get("voice"),
        gates=spec.get("gates") or dict(lra_max=10.0, sync_p95_ms=40.0),
        audio=spec.get("audio") or dict(mode="silent"),
        encoder=spec.get("encoder") or {},
        style=spec.get("style") or {},
        episode=dict(title=spec.get("title", ""), data=spec.get("data") or {},
                     media=spec.get("media") or {}, notes=spec.get("notes") or []),
        cuts=cuts, lines=lines, cues=[],
        story=dict(pre=pre, tail=tail, cues=cues_by_scene,
                   scenes=[s["scene"] for s in spec["scenes"]]),
    )
    out = Path(out or (build_dir(plan["id"]) / "plan.json"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n")
    print(f"  plan {out}  {target:.2f}s  {len(cuts)} cuts  tail {tail:.2f}s")
    for c in cuts:
        print(f"    {c['id']} {c['scene']:9s} {c['template']:22s} {c['t0']:6.2f} +{c['dur']:5.2f}")
    for k, v in cues_by_scene.items():
        if v:
            print(f"    cues {k}: " + " ".join(f"{a}={b:.2f}" for a, b in v.items()))
    return plan, out


# ------------------------------------------------------------------- frames ---
def frames_stage(plan: dict, out_dir: Path | None = None) -> Path:
    from PIL import Image, ImageDraw
    film = ER.Film(plan)
    film.prepare()
    out_dir = Path(out_dir or (BUILD / "frames"))
    out_dir.mkdir(parents=True, exist_ok=True)
    tiles = []
    for c in plan["cuts"]:
        t = c["t0"] + c["dur"] * 0.62
        p = out_dir / f"{c['id']}_{c['scene']}.png"
        film.still(t, p)
        tiles.append((c, p))
    # contact sheet, one row per cut
    tw, th = 640, 360
    sheet = Image.new("RGB", (tw, th * len(tiles) + 26), (10, 12, 16))
    d = ImageDraw.Draw(sheet)
    f = fonts.load(16, "600")          # the only face this sheet draws with
    for i, (c, p) in enumerate(tiles):
        im = Image.open(p).convert("RGB").resize((tw, th), Image.LANCZOS)
        sheet.paste(im, (0, i * th + 26))
        d.text((4, 4), f"{c['id']}  {c['scene']}  {c['template']}  t={c['t0']:.1f}+{c['dur']:.1f}s",
               fill=(230, 236, 244), font=f)
    sheet_path = out_dir.parent / "frames_sheet.jpg"
    sheet.save(sheet_path, quality=88)
    print(f"  frames sheet {sheet_path}")
    return sheet_path


# ----------------------------------------------------------------------- run ---
def run(spec_path: Path, stage="all", deliver: Path | None = None,
        strip: Path | None = None, proof: Path | None = None, seg: float = 12.0,
        build: Path | None = None, quiet: bool = False) -> dict:
    plan, plan_path = build_plan(spec_path)
    bd = Path(build) if build else build_dir(plan["id"])
    bd.mkdir(parents=True, exist_ok=True)
    res: dict = dict(id=plan["id"], plan=str(plan_path), build=str(bd))
    if stage in ("audio", "render", "qc", "all"):
        res["audio"] = EA.ensure_mix(plan, out=bd / "mix.wav")
    if stage in ("frames", "all"):
        res["frames"] = str(frames_stage(plan, out_dir=bd / "frames"))
    if stage in ("render", "qc", "all"):
        film = ER.Film(plan)
        silent = bd / "film_silent.mp4"
        r = film.render_segments(silent, seg=seg, quiet=quiet)
        res["render"] = r
        mix = bd / "mix.wav"
        out = Path(deliver or (bd / "film.mp4"))
        out.parent.mkdir(parents=True, exist_ok=True)
        res["mux"] = ER.mux(silent, mix, out,
                            bitrate=str((plan.get("encoder") or {}).get("audio_bitrate", "192k")))
        print(f"  deliver {out}  {res['mux']['mb']} MB")
    if stage in ("qc", "all"):
        from engine import qc_longform as QC
        out = Path(deliver or (bd / "film.mp4"))
        # the traces are written where the renderer put them (`<silent>_seg/`), not at a
        # guessed path: a missing traces file silently skipped the page/contrast gates
        traces = (res.get("render") or {}).get("traces") or (bd / "film_silent_seg" / "traces_all.json")
        res["qc"] = QC.run(out, plan=plan, traces=Path(traces),
                           strip_path=strip, proof=proof, work=bd,
                           report=bd / "qc.json")
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--stage", default="all",
                    choices=["plan", "audio", "frames", "render", "qc", "all"])
    ap.add_argument("--deliver", default=None)
    ap.add_argument("--strip", default=None)
    ap.add_argument("--proof", default=None)
    ap.add_argument("--segment", type=float, default=12.0)
    a = ap.parse_args(argv)
    res = run(Path(a.spec), a.stage, a.deliver and Path(a.deliver),
              a.strip and Path(a.strip), a.proof and Path(a.proof), seg=a.segment)
    print(json.dumps(res, indent=1, ensure_ascii=False)[-4000:])
    # P0-C: the process must fail when a gate fails - the old `return 0` made a
    # red film look green to every caller, including Actions.
    return 0 if (res.get("qc") or {}).get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(main())
