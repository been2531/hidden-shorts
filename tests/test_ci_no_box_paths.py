#!/usr/bin/env python3
"""The CI path must run from a clean checkout: no box home directory anywhere in it."""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCANNED = ("tools", "ytupload", "nfmt")


def _files():
    for d in SCANNED:
        for p in sorted((REPO / d).rglob("*")):
            if p.is_file() and p.suffix in (".py", ".md", ".txt", ".json", ".yml", ".yaml", ""):
                yield p


def test_no_home_box_paths_in_the_ci_path():
    hits = []
    for p in _files():
        try:
            text = p.read_text(encoding="utf-8")
        except Exception:
            continue
        for i, line in enumerate(text.splitlines(), start=1):
            if "/home/box" in line:
                hits.append(f"{p.relative_to(REPO)}:{i}: {line.strip()[:90]}")
    assert hits == [], "box-only paths must not be in the CI path:\n" + "\n".join(hits)


def test_no_workspace_absolute_paths_in_the_ci_scripts():
    """The CI scripts may not assume this machine's /workspace layout."""
    bad = []
    for p in sorted((REPO / "tools").glob("ci_*.py")):
        text = p.read_text(encoding="utf-8")
        for i, line in enumerate(text.splitlines(), start=1):
            if re.search(r"[\"']/workspace/", line):
                bad.append(f"{p.name}:{i}: {line.strip()[:90]}")
    assert bad == [], "\n".join(bad)


def test_ytupload_notifier_has_no_default_box_script():
    src = (REPO / "ytupload" / "core.py").read_text(encoding="utf-8")
    assert "NOTIFY_TELEGRAM_ENV" in src
    assert "notify_script()" in src
