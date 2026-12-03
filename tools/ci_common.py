"""One verdict per episode for the Actions workflow, read from the render's own QA sidecar.

`python -m nfmt.build <episode> --out OUT` writes OUT/<episode>.mp4 and OUT/<episode>.qa.json
(amp.qa 14 checks + the format's style gate). Everything in tools/ci_*.py reads that one file
through `verdict()` here, so the aggregate exit code, the comparison sheet and the Telegram
message can never disagree about what passed.

PASS    sidecar + mp4 present, every amp.qa check true, style gate pass (or not applicable)
WARN    all of the above, but the style gate could not run (recorded, not invented as a pass)
FAIL    anything missing, any amp.qa check false, or a style gate that ran and failed
"""
from __future__ import annotations

import json
import os
from pathlib import Path

SIDECAR_SUFFIX = ".qa.json"
FAIL, WARN, PASS = "FAIL", "WARN", "PASS"
LONGFORM_SCHEMA_PREFIX = "longform.qa/"


def load(path) -> dict | None:
    """A JSON file, or None. Never raises: a truncated sidecar is a FAIL, not a crash."""
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
        return doc if isinstance(doc, dict) else None
    except Exception:
        return None


def find_sidecar(out: str, ep: str) -> str | None:
    """<ep>.qa.json first, then any <ep>*.qa.json (a version tag can sit in the name)."""
    direct = os.path.join(out, f"{ep}{SIDECAR_SUFFIX}")
    if os.path.isfile(direct):
        return direct
    try:
        for p in sorted(Path(out).glob(f"{ep}*{SIDECAR_SUFFIX}")):
            if p.is_file():
                return str(p)
    except Exception:
        pass
    return None


def find_mp4(out: str, ep: str) -> str | None:
    direct = os.path.join(out, f"{ep}.mp4")
    if os.path.isfile(direct):
        return direct
    try:
        for p in sorted(Path(out).glob(f"{ep}*.mp4")):
            if p.is_file():
                return str(p)
    except Exception:
        pass
    return None


def _style(doc: dict) -> tuple[str, str]:
    """(status, detail) for the format's own style gate."""
    sg = doc.get("style_gate")
    if isinstance(sg, dict):
        if sg.get("applicable") is False:
            return "N/A", ""
        if sg.get("pass") is True:
            return PASS, ""
        if sg.get("pass") is False:
            raw = sg.get("checks") or []
            if isinstance(raw, dict):
                failed = [str(k) for k, v in raw.items() if v is False]
            else:
                failed = [str(c.get("name") or c.get("metric") or c) for c in raw
                          if isinstance(c, dict) and c.get("pass") is False]
            return FAIL, "style gate: " + (", ".join(failed[:3]) or "failed")
    # older sidecars only carried the flat flag
    if doc.get("style_gate_pass") is True:
        return PASS, ""
    if doc.get("style_gate_pass") is False:
        return FAIL, "style gate failed"
    for w in doc.get("warnings") or []:
        if "style gate failed to run" in str(w):
            return WARN, str(w)
    return "N/A", ""


def _longform_verdict(out: str, ep: str, doc: dict) -> dict:
    """verdict() for the 16:9 engine's own sidecar (longform.qa/1.0).

    Same contract as the shorts: one PASS/WARN/FAIL per episode, decided by the
    sidecar's own checks - never by whether the mp4 merely exists.
    """
    res = {"episode": ep, "status": FAIL, "fails": [], "qa": None, "qa_pass": None,
           "qa_total": None, "style": "N/A", "duration": doc.get("duration_s"),
           "mp4": None, "sidecar": None, "format": "longform",
           "size_mb": doc.get("size_mb"), "lufs": doc.get("lufs")}
    res["sidecar"] = find_sidecar(out, ep)
    res["mp4"] = find_mp4(out, ep) or doc.get("mp4")
    if not res["mp4"] or not os.path.isfile(res["mp4"]):
        res["fails"].append("mp4 missing next to the QA JSON")
    checks = doc.get("checks") or {}
    failed = list(doc.get("failed") or [k for k, v in checks.items() if v is False])
    res["qa_pass"] = sum(1 for v in checks.values() if v is True)
    res["qa_total"] = len(checks) or None
    res["qa"] = doc.get("pass")
    if not checks:
        res["fails"].append("QA checks missing from the sidecar")
    elif doc.get("pass") is False or failed:
        res["fails"].append("QA fail: " + ", ".join(failed[:4]))
    res["status"] = FAIL if res["fails"] else PASS
    return res


def verdict(out: str, ep: str) -> dict:
    """PASS | WARN | FAIL plus the reasons, the QA tally and the numbers the sheet prints."""
    res = {"episode": ep, "status": FAIL, "fails": [], "qa": None, "qa_pass": None, "qa_total": None,
           "style": "N/A", "duration": None, "mp4": None, "sidecar": None}
    side = find_sidecar(out, ep)
    if side is None:
        res["fails"].append("QA JSON missing (render did not finish or the sidecar was not written)")
        return res
    doc = load(side)
    if doc is None:
        res["fails"].append("QA JSON unreadable")
        return res
    if str(doc.get("schema") or "").startswith(LONGFORM_SCHEMA_PREFIX):
        return _longform_verdict(out, ep, doc)
    res["sidecar"] = side
    # the publish job downloads the artifacts, so the absolute path recorded on the render
    # runner does not exist there: the local copy next to the sidecar wins.
    res["mp4"] = find_mp4(out, ep) or doc.get("mp4")
    if not res["mp4"] or not os.path.isfile(res["mp4"]):
        res["fails"].append("mp4 missing next to the QA JSON")
    qa = doc.get("qa") or {}
    checks = qa.get("checks") or {}
    failed = list(qa.get("failed") or [k for k, v in checks.items() if v is False])
    res["qa_pass"] = qa.get("passed", sum(1 for v in checks.values() if v is True) if checks else None)
    res["qa_total"] = qa.get("n", len(checks) or None)
    res["qa"] = qa.get("pass")
    if not checks:
        res["fails"].append("QA checks missing from the sidecar")
    elif qa.get("pass") is False or failed:
        res["fails"].append("QA fail: " + ", ".join(failed[:4]))
    res["duration"] = doc.get("duration_s")
    res["style"], detail = _style(doc)
    if res["style"] == FAIL:
        res["fails"].append(detail or "style gate failed")
    if res["fails"]:
        res["status"] = FAIL
    elif res["style"] == WARN:
        res["status"] = WARN
        res["fails"].append(detail or "style gate did not run")
    else:
        res["status"] = PASS
    return res
