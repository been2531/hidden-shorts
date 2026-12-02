#!/usr/bin/env python3
"""hs-rerender must be YAML that points at files which exist.

The breakage this file guards (2026-12-02): the "QC scripts unit tests" step was written as a
plain (unquoted) scalar with a shell line continuation,

    run: python -m pytest tests/test_ci_qc_aggregate.py tests/test_ci_sheet.py \\
         tests/test_ci_yt_private_upload.py -q

A plain scalar has no line continuation: YAML folds the break into a space, so bash gets the two
characters backslash + space. That is an escaped space, not a continuation, and the next argument
becomes " tests/test_ci_yt_private_upload.py" with a leading space - a path pytest cannot find.
pytest exits 2 and the step fails before running a single test. Inside a block scalar (`run: |`)
the backslash reaches bash unchanged, which is the form the steps use now.

Checked for both copies - the installed `.github/workflows/hs-rerender.yml` and the
`docs/hs-rerender.yml.draft` the bot copies from - so the two can never drift apart again:

  * both parse with yaml.safe_load and describe the same workflow,
  * no line ends in a backslash that YAML owns instead of the shell,
  * no run block carries a backslash followed by whitespace outside quotes,
  * every test file the pytest steps name exists,
  * every tools/ci_*.py a run block calls exists,
  * every path a step uses is inside the sparse checkout of its own job,
  * every artifact a step uploads is a name this run can actually write.
"""
from __future__ import annotations

import fnmatch
import re
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
WORKFLOW = REPO / ".github" / "workflows" / "hs-rerender.yml"
DRAFT = REPO / "docs" / "hs-rerender.yml.draft"
SOURCES = ((".github/workflows/hs-rerender.yml", WORKFLOW),
           ("docs/hs-rerender.yml.draft", DRAFT))

# What one run can leave in ci_out/, as globs: the mp4 named after the episode id, the QA sidecar
# the render step forces next to it, the aggregate the render step writes with --out-json, the
# comparison sheet and the upload report the last job writes.
WRITABLE_IN_CI_OUT = (
    "ci_out/*.mp4",
    "ci_out/*.qa.json",
    "ci_out/*.qc_aggregate.json",
    "ci_out/ci_sheet.jpg",
    "ci_out/upload_results.json",
)


def _docs():
    out = []
    for label, path in SOURCES:
        assert path.is_file(), f"{label} is missing; the workflow and its draft must both exist"
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert isinstance(doc, dict), f"{label} is not a YAML mapping"
        out.append((label, path, doc))
    return out


def _steps(doc):
    """(job name, step) for every mapping step in the workflow."""
    jobs = doc.get("jobs")
    assert isinstance(jobs, dict) and jobs, "the workflow has no jobs"
    for job_name, job in jobs.items():
        assert isinstance(job, dict), f"job {job_name} is not a mapping"
        for step in job.get("steps") or []:
            if isinstance(step, dict):
                yield job_name, job, step


def _runs(doc):
    """(job name, step name, run text) for every run block."""
    for job_name, _job, step in _steps(doc):
        run = step.get("run")
        if isinstance(run, str) and run.strip():
            yield job_name, str(step.get("name") or step.get("uses") or "?"), run


def _workflow_docs():
    return [(label, doc) for label, _path, doc in _docs()]


# ----------------------------------------------------------------- the two copies stay together
def test_both_copies_parse_and_are_the_same_workflow():
    (label_a, doc_a), (label_b, doc_b) = _workflow_docs()
    assert doc_a == doc_b, (f"{label_a} and {label_b} describe different workflows; the draft in "
                            "docs/ is the file that gets installed, so it must say the same thing")


# ----------------------------------------------------------------- no backslash YAML eats
def _plain_scalar_continuations(text: str):
    """(lineno, line) for a line ending in a backslash outside a block scalar.

    Inside `run: |` / `run: >` a trailing backslash is bash's line continuation. Anywhere else
    the value is a plain scalar, YAML folds the break into a space and bash receives "\\ ".
    """
    bad = []
    block_indent = None
    for lineno, raw in enumerate(text.splitlines(), start=1):
        stripped = raw.strip()
        indent = len(raw) - len(raw.lstrip(" "))
        if block_indent is not None:
            if stripped == "" or indent > block_indent:
                continue
            block_indent = None
        if re.search(r":\s*[|>][+-]?\d*\s*$", raw):
            block_indent = indent
            continue
        if stripped.endswith("\\"):
            bad.append((lineno, stripped))
    return bad


@pytest.mark.parametrize("label,path", SOURCES, ids=[s[0] for s in SOURCES])
def test_no_line_continuation_in_a_plain_yaml_scalar(label, path):
    text = path.read_text(encoding="utf-8")
    bad = _plain_scalar_continuations(text)
    assert bad == [], (
        f"{label}: a trailing backslash in a plain YAML scalar is folded into a space by YAML, "
        "so the shell gets an escaped space and the next argument keeps a leading space. "
        "Use a 'run: |' block:\n"
        + "\n".join(f"  line {n}: {line[:120]}" for n, line in bad))


def _bare_backslash_space(text: str):
    """(lineno, line) for backslash+space outside quotes - a path that starts with a space."""
    hits = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        quote = None
        i = 0
        while i < len(line):
            ch = line[i]
            if quote is not None:
                if ch == "\\" and quote == '"':
                    i += 2
                    continue
                if ch == quote:
                    quote = None
            elif ch in ("'", '"'):
                quote = ch
            elif ch == "\\" and i + 1 < len(line) and line[i + 1] in " \t":
                hits.append((lineno, line.strip()))
                break
            i += 1
    return hits


@pytest.mark.parametrize("label,path", SOURCES, ids=[s[0] for s in SOURCES])
def test_no_run_block_glues_the_next_token_with_a_backslash(label, path):
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    bad = []
    for job_name, step_name, run in _runs(doc):
        for lineno, line in _bare_backslash_space(run):
            bad.append(f"{job_name} / {step_name}: {line[:120]}")
    assert bad == [], (
        f"{label}: a backslash followed by whitespace outside quotes escapes that space, so the "
        "next token is glued on with a leading space:\n" + "\n".join(bad))


# ----------------------------------------------------------------- the files the steps name exist
def _py_tokens(run: str):
    """Repo-relative *.py paths a run block mentions."""
    return re.findall(r"(?<![\w$])[A-Za-z0-9_][A-Za-z0-9_./-]*\.py\b", run)


@pytest.mark.parametrize("label,path", SOURCES, ids=[s[0] for s in SOURCES])
def test_every_test_file_the_pytest_steps_name_exists(label, path):
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    missing, seen = [], []
    for job_name, step_name, run in _runs(doc):
        if "pytest" not in run:
            continue
        for tok in _py_tokens(run):
            if tok.startswith("/") or tok.startswith("."):
                missing.append(f"{job_name}: {tok} (must be repo-relative)")
                continue
            seen.append(tok)
            if not (REPO / tok).is_file():
                missing.append(f"{job_name} / {step_name}: {tok}")
    assert seen, f"{label}: no pytest step names any test file"
    assert missing == [], f"{label}: pytest points at files that do not exist:\n" + "\n".join(missing)


@pytest.mark.parametrize("label,path", SOURCES, ids=[s[0] for s in SOURCES])
def test_every_ci_tool_script_a_run_block_calls_exists(label, path):
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    called, missing = set(), []
    for job_name, step_name, run in _runs(doc):
        for tok in _py_tokens(run):
            if not tok.startswith("tools/ci_"):
                continue
            called.add(tok)
            if not (REPO / tok).is_file():
                missing.append(f"{job_name} / {step_name}: {tok}")
    assert called, f"{label}: no run block calls a tools/ci_*.py script"
    assert missing == [], f"{label}: a run block calls a CI script that is not in the repo:\n" + "\n".join(missing)


def test_the_pytest_step_runs_every_ci_test_file():
    """A new tests/test_ci_*.py that the workflow forgets silently never runs in CI."""
    doc = dict(_workflow_docs())[[s[0] for s in SOURCES][0]]
    named = set()
    for _job, _step_name, run in _runs(doc):
        if "pytest" in run:
            named.update(t for t in _py_tokens(run) if t.startswith("tests/"))
    on_disk = {f"tests/{p.name}" for p in sorted((REPO / "tests").glob("test_ci_*.py"))}
    assert on_disk <= named, (
        "these CI tests exist but the 'QC scripts unit tests' step does not run them: "
        + ", ".join(sorted(on_disk - named)))


# ----------------------------------------------------------------- paths vs the job's checkout
def _sparse(job):
    """The job's sparse-checkout entries, or None when the job checks out everything."""
    for step in job.get("steps") or []:
        if not isinstance(step, dict):
            continue
        with_ = step.get("with") or {}
        entries = with_.get("sparse-checkout")
        if isinstance(entries, str):
            return [ln.strip() for ln in entries.splitlines() if ln.strip() and not ln.strip().startswith("#")]
        if isinstance(entries, list):
            return [str(ln).strip() for ln in entries if str(ln).strip()]
    return None


def _path_heads(run: str):
    """First segment of every repo-looking path, plus `python -m <pkg>` targets."""
    heads = set()
    for tok in re.findall(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.${}-]+)+", run):
        heads.add(tok.split("/")[0])
    heads.update(re.findall(r"-m\s+([A-Za-z0-9_]+)\.", run))
    return heads


def test_every_path_a_job_uses_is_in_that_jobs_sparse_checkout():
    problems = []
    for label, doc in _workflow_docs():
        for job_name, job, _step in _steps(doc):
            sparse = _sparse(job)
            if sparse is None:
                continue
            for entry in sparse:
                if not (REPO / entry).exists():
                    problems.append(f"{label}: job {job_name} checks out '{entry}', which is not in the repo")
        for job_name, job, step in _steps(doc):
            sparse = _sparse(job)
            run = step.get("run")
            if sparse is None or not isinstance(run, str):
                continue
            for head in _path_heads(run):
                if not (REPO / head).is_dir():
                    continue  # ci_out, $OUT, an artifact directory: created by the run itself
                if head not in sparse:
                    problems.append(f"{label}: job {job_name} uses '{head}/...' "
                                    f"({str(step.get('name'))[:50]}) but does not check it out")
    assert problems == [], "\n".join(problems)


# ----------------------------------------------------------------- artifacts this run can write
def test_every_uploaded_artifact_is_a_name_this_run_can_write():
    problems = []
    for label, doc in _workflow_docs():
        for job_name, _job, step in _steps(doc):
            if not str(step.get("uses", "")).startswith("actions/upload-artifact"):
                continue
            raw = str((step.get("with") or {}).get("path") or "")
            for entry in [ln.strip() for ln in raw.splitlines() if ln.strip()]:
                if fnmatch.fnmatchcase(entry, "ci_out/*") and "${{" in entry:
                    # a matrix template: the render step names these after the episode id
                    assert re.fullmatch(r"ci_out/\$\{\{ matrix\.episode \}\}\.(mp4|qa\.json|qc_aggregate\.json)", entry), \
                        f"{label}: unexpected template artifact path {entry!r}"
                    continue
                if not any(fnmatch.fnmatchcase(entry, ok) for ok in WRITABLE_IN_CI_OUT):
                    problems.append(f"{label}: job {job_name} uploads {entry!r}; nothing in a run "
                                    f"writes that name (see WRITABLE_IN_CI_OUT)")
    assert problems == [], "\n".join(problems)
