#!/usr/bin/env python3
"""One QC verdict for the whole run, with an exit code. No retry, no auto-fix.

    python3 tools/ci_qc_aggregate.py --dir ci_out --episode hs_f1 --episode hs_f2 --out-json ci_out/qc_aggregate.json
    python3 tools/ci_qc_aggregate.py --dir ci_out            # every <ep>.qa.json in the directory

Each episode's verdict comes from tools/ci_common.verdict(): the QA sidecar `nfmt.build` wrote
(amp.qa 14 checks + the format's style gate) plus the mp4 it points at.

Exit: 0 every episode PASS (WARN only counts as non-fatal), 1 anything else - a single FAIL, a
missing sidecar or a missing mp4 fails the job. The JSON it writes is the same table, so the
Telegram message, the sheet and the exit code cannot disagree.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ci_common as C  # noqa: E402


def episodes_in(directory: Path) -> list[str]:
    """Every episode with a sidecar in the directory (the disabled-episode-free default)."""
    return sorted({p.name[: -len(C.SIDECAR_SUFFIX)] for p in directory.glob(f"*{C.SIDECAR_SUFFIX}")})


def summarize(directory: Path, eps: list[str]) -> dict:
    rows = [C.verdict(str(directory), e) for e in eps]
    doc = {
        "schema": "hidden_shorts.qc_aggregate/1.0",
        "dir": str(directory),
        "episodes": rows,
        "status": "FAIL" if any(r["status"] == "FAIL" for r in rows) else
                  ("WARN" if any(r["status"] == "WARN" for r in rows) else "PASS"),
    }
    return doc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Aggregate the nfmt QA sidecars of one CI run.")
    ap.add_argument("--dir", type=Path, required=True, help="output directory holding <ep>.qa.json + <ep>.mp4")
    ap.add_argument("--episode", action="append", default=None,
                    help="episode id (repeatable); default: every *.qa.json in --dir")
    ap.add_argument("--out-json", type=Path, default=None)
    ap.add_argument("--allow-warn", action="store_true", default=True,
                    help="WARN (a style gate that did not run) does not fail the job; this is the default")
    args = ap.parse_args(argv)

    if not args.dir.is_dir():
        print(f"FAIL --dir {args.dir} does not exist (no render reached this job)", file=sys.stderr)
        doc = {"schema": "hidden_shorts.qc_aggregate/1.0", "dir": str(args.dir), "episodes": [],
               "status": "FAIL"}
    else:
        eps = [e for e in (args.episode or []) if e] or episodes_in(args.dir)
        if not eps:
            print(f"FAIL no QA sidecar (*{C.SIDECAR_SUFFIX}) in {args.dir}", file=sys.stderr)
            doc = {"schema": "hidden_shorts.qc_aggregate/1.0", "dir": str(args.dir), "episodes": [],
                   "status": "FAIL"}
        else:
            doc = summarize(args.dir, eps)

    for r in doc["episodes"]:
        tally = (f"QA {r['qa_pass']}/{r['qa_total']}" if r["qa_total"] else "QA -")
        dur = f"{round(r['duration'])}s" if r.get("duration") else "-"
        print(f"== {r['episode']}: {r['status']}  {tally}  style {r['style']}  {dur}")
        for f in r["fails"]:
            print(f"   - {f}")
    print("VERDICT", doc["status"], f"({len(doc['episodes'])} episode(s))")

    if args.out_json:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if doc["status"] in ("PASS", "WARN") else 1


if __name__ == "__main__":
    raise SystemExit(main())
