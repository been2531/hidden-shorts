#!/usr/bin/env python3
"""The CI path must run from a clean checkout: no box home directory anywhere in it."""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCANNED = ("tools", "ytupload", "nfmt", "longform")
# build/ and cache/ hold this machine's renders and tiles; they are gitignored artifacts,
# not code, and a stale path inside one of them cannot reach the CI run.
SKIP_PARTS = {"build", "cache"}


def _files():
    for d in SCANNED:
        for p in sorted((REPO / d).rglob("*")):
            if SKIP_PARTS & set(p.relative_to(REPO).parts):
                continue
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


def test_longform_has_no_absolute_or_box_paths():
    """The 16:9 engine must render from a clean checkout: no /workspace, no /home/box."""
    bad = []
    for p in _files():
        if not str(p.relative_to(REPO)).startswith("longform"):
            continue
        if p.suffix == ".md":      # README keeps the history of the paths this PR removed
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except Exception:
            continue
        for i, line in enumerate(text.splitlines(), start=1):
            if "/workspace" in line or "/home/box" in line:
                bad.append(f"{p.relative_to(REPO)}:{i}: {line.strip()[:90]}")
    assert bad == [], "box/workspace paths in the longform engine:\n" + "\n".join(bad)


def test_episode_specs_declare_no_absolute_paths():
    """A spec is data anyone can render: every path in it is relative to longform/."""
    import json
    bad = []
    for p in sorted((REPO / "longform" / "episodes").glob("*.json")):
        doc = json.loads(p.read_text(encoding="utf-8"))

        def walk(node, where=""):
            if isinstance(node, dict):
                for k, v in node.items():
                    walk(v, f"{where}.{k}" if where else k)
            elif isinstance(node, list):
                for i, v in enumerate(node):
                    walk(v, f"{where}[{i}]")
            elif isinstance(node, str) and node.startswith("/"):
                bad.append(f"{p.name}: {where} = {node!r}")

        walk(doc)
    assert bad == [], "absolute paths in an episode spec:\n" + "\n".join(bad)


def test_takes_manifest_has_no_machine_paths():
    import json
    takes = REPO / "longform" / "data" / "takes.json"
    if not takes.is_file():
        import pytest
        pytest.skip("longform/ is not in this workflow's sparse checkout")
    doc = json.loads(takes.read_text(encoding="utf-8"))
    for t in doc["takes"]:
        assert "wav" not in t, f"take {t['id']} still names a machine's wav: {t.get('wav')}"
    assert "voice" not in doc, "voice settings belong to the episode spec, not the takes file"


def test_ytupload_notifier_has_no_default_box_script():
    src = (REPO / "ytupload" / "core.py").read_text(encoding="utf-8")
    assert "NOTIFY_TELEGRAM_ENV" in src
    assert "notify_script()" in src
