#!/usr/bin/env python3
"""Static checks for docs/longform-rerender.yml.draft (and the installed copy when present).

The draft is the pipeline; these tests keep the safety properties the request fixed:

  * it may not run for a fork PR (no secrets, no upload) and may not use pull_request_target
  * upload is reachable only from workflow_dispatch, never from pull_request
  * the five secrets appear only in the publish job
  * it never redefines a gate threshold (qc_longform owns them)
  * it warms plates before the engine tests, and caches the plate cache
  * it carries no box-only path
  * the two copies (docs/ and .github/workflows/) stay identical when both exist
"""
from __future__ import annotations

import copy
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

REPO = Path(__file__).resolve().parents[1]
DRAFT = REPO / "docs" / "longform-rerender.yml.draft"
INSTALLED = REPO / ".github" / "workflows" / "longform-rerender.yml"

# Lines the draft carries that the installed workflow cannot yet have: the repository's GitHub
# App token has no `workflows` permission, so a push to .github/workflows/ is refused (PR #16).
# The owner installs the draft once (docs/longform-ci.md "설치"); until then, only these named
# lines may differ.  Nothing else in the two copies is allowed to drift.
PENDING_INSTALL = {"ci_out/*.srt", "ci_out/*.thumbnail.png"}
# Same reason, named as structure instead of paths: the scheduled-release input and the env line
# that hands it to the uploader.  They are popped from the draft before the two copies are
# compared, so a real drift anywhere else still fails the test.
PENDING_INPUT = "publish_at"
PENDING_ENV = "PUBLISH_AT"


def _doc(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _draft() -> dict:
    assert DRAFT.is_file(), "docs/longform-rerender.yml.draft must exist"
    return _doc(DRAFT)


def _text() -> str:
    return DRAFT.read_text(encoding="utf-8")


def test_is_a_separate_workflow_and_never_touches_hs_rerender():
    d = _draft()
    assert d["name"] == "longform-rerender"
    assert d["permissions"] == {"contents": "read"}
    text = _text()
    assert "hs-rerender.yml" not in [p for p in text.split() if p.endswith(".yml")]


def test_triggers_are_dispatch_and_pull_request_only():
    d = _draft()
    on = d.get(True) or d.get("on")
    assert set(on) == {"workflow_dispatch", "pull_request"}
    inputs = on["workflow_dispatch"]["inputs"]
    assert inputs["upload"]["type"] == "boolean" and inputs["upload"]["default"] is False
    assert inputs["spec"]["default"].startswith("episodes/")
    paths = on["pull_request"]["paths"]
    assert "longform/**" in paths and "tools/ci_*.py" in paths and "ytupload/**" in paths


def test_no_pull_request_target_anywhere():
    assert "pull_request_target" not in _text()


def test_fork_prs_are_excluded_by_the_plan_and_publish_guards():
    d = _draft()
    plan = d["jobs"]["plan"]
    assert "github.event.pull_request.head.repo.full_name == github.repository" in plan["if"]
    pub = d["jobs"]["publish_and_notify"]
    assert "always()" in pub["if"]
    assert "head.repo.full_name == github.repository" in pub["if"]


def test_upload_is_dispatch_only_and_never_on_a_pull_request():
    d = _draft()
    steps = d["jobs"]["publish_and_notify"]["steps"]
    up = [s for s in steps if "ci_yt_private_upload.py" in str(s.get("run", ""))]
    assert len(up) == 1
    cond = up[0]["if"]
    assert "github.event_name == 'workflow_dispatch'" in cond
    assert "needs.plan.outputs.upload == 'true'" in cond
    assert "pull_request" not in cond


def test_secrets_appear_only_in_the_publish_job():
    d = _draft()
    for name, job in d["jobs"].items():
        body = yaml.safe_dump(job)
        if name == "publish_and_notify":
            assert "secrets.YT_REFRESH_TOKEN" in body and "secrets.TELEGRAM_BOT_TOKEN" in body
        else:
            assert "secrets." not in body, f"{name} must not read secrets"


def test_plan_job_rejects_paths_outside_the_episodes_dir():
    run = yaml.safe_dump(_draft()["jobs"]["plan"])
    assert "episodes/" in run and "spec must be a path under" in run
    assert "spec must be a path under longform/episodes/" in run


def test_gate_thresholds_are_not_restated_in_the_workflow():
    # the header may *name* them (it says where they live); no line of YAML may set one
    code = [ln for ln in _text().splitlines() if not ln.lstrip().startswith("#")]
    for token in ("SIZE_BAND", "BG_DETAIL_MIN", "STATIC_MAX_S", "MOVED_MIN", "MARGIN"):
        assert all(token not in ln for ln in code), (
            f"{token} belongs to engine/qc_longform.py, not the workflow")
    assert "longform.qa/1.0" in _text()


def test_plates_are_warmed_before_the_engine_tests_and_cached():
    steps = _draft()["jobs"]["render"]["steps"]
    names = [s.get("name", "") for s in steps]
    warm = next(i for i, n in enumerate(names) if n.startswith("Plates"))
    tests = next(i for i, n in enumerate(names) if n.startswith("Engine tests"))
    assert warm < tests
    caches = [s for s in steps if str(s.get("uses", "")).startswith("actions/cache@")]
    assert caches, "the plate cache step is what makes a second run network-free"
    assert any("longform/cache/plates" in yaml.safe_dump(c) for c in caches)


def test_no_box_paths_in_the_workflow():
    assert "/home/box" not in _text()
    assert "/workspace" not in _text()


def test_python_is_pinned_and_fonts_are_installed_for_the_sheets():
    text = _text()
    assert 'python-version: "3.12"' in text
    assert "fonts-noto-cjk" in text and "fonts-dejavu-core" in text
    assert "longform/requirements.txt" in text


def _without_pending(doc: dict) -> dict:
    """A copy of a parsed workflow with the documented pending-install additions removed."""
    d = copy.deepcopy(doc)
    on = d.get(True) or d.get("on") or {}
    inputs = ((on.get("workflow_dispatch") or {}).get("inputs") or {})
    inputs.pop(PENDING_INPUT, None)
    steps = d["jobs"]["render"]["steps"]
    up = next(s for s in steps if s.get("name") == "Upload artifacts")
    rows = [r for r in str(up["with"]["path"]).splitlines() if r.strip()]
    up["with"]["path"] = "\n".join(r for r in rows if r.strip() not in PENDING_INSTALL) + "\n"
    # the publish job's summary artifact carries the same pending lines (the still must survive
    # the collect step), so the installed copy is read without them too
    summary = next(s for s in d["jobs"]["publish_and_notify"]["steps"]
                   if s.get("name", "").startswith("Publish artifacts"))
    srows = [r for r in str(summary["with"]["path"]).splitlines() if r.strip()]
    summary["with"]["path"] = "\n".join(r for r in srows if r.strip() not in PENDING_INSTALL) + "\n"
    # the upload step's env line is pending with the input it feeds
    upload = next(s for s in d["jobs"]["publish_and_notify"]["steps"]
                  if "ci_yt_private_upload.py" in str(s.get("run", "")))
    (upload.get("env") or {}).pop(PENDING_ENV, None)
    return d


@pytest.mark.skipif(not INSTALLED.is_file(), reason="workflow not installed yet (needs workflows permission)")
def test_installed_copy_matches_the_draft():
    draft, installed = _doc(DRAFT), _doc(INSTALLED)
    if draft == installed:            # the draft has been installed: nothing pending
        return
    assert _without_pending(draft) == _without_pending(installed), (
        "docs/longform-rerender.yml.draft and .github/workflows/longform-rerender.yml drifted "
        f"beyond the pending install lines {sorted(PENDING_INSTALL)}")


def test_the_render_artifact_list_carries_the_caption_track():
    """The publish job finds ci_out/<id>.en.srt only if the render job uploaded it."""
    steps = _draft()["jobs"]["render"]["steps"]
    up = next(s for s in steps if s.get("name") == "Upload artifacts")
    paths = [r.strip() for r in str(up["with"]["path"]).splitlines() if r.strip()]
    assert "ci_out/*.srt" in paths, paths


def test_the_render_artifact_list_carries_the_thumbnail_the_upload_sets():
    """thumbnails.set runs in the publish job, which only has what the render job uploaded."""
    steps = _draft()["jobs"]["render"]["steps"]
    up = next(s for s in steps if s.get("name") == "Upload artifacts")
    paths = [r.strip() for r in str(up["with"]["path"]).splitlines() if r.strip()]
    assert "ci_out/*.thumbnail.png" in paths, paths
    summary = next(s for s in _draft()["jobs"]["publish_and_notify"]["steps"]
                   if s.get("name", "").startswith("Publish artifacts"))
    kept = [r.strip() for r in str(summary["with"]["path"]).splitlines() if r.strip()]
    assert "ci_out/*.thumbnail.png" in kept, kept


def _upload_step() -> dict:
    return next(s for s in _draft()["jobs"]["publish_and_notify"]["steps"]
               if "ci_yt_private_upload.py" in str(s.get("run", "")))


def test_publish_at_is_an_optional_dispatch_input_defaulting_to_private():
    """Empty (the default) must mean the old run: private, no schedule."""
    inputs = (_draft().get(True) or _draft().get("on"))["workflow_dispatch"]["inputs"]
    field = inputs["publish_at"]
    assert field["default"] == "" and field["required"] is False
    assert "private" in field["description"].lower()


def test_publish_at_reaches_the_uploader_through_the_environment_not_the_shell():
    """The dispatch input is data: it goes in env, so the shell never parses the owner's string."""
    up = _upload_step()
    assert up["env"]["PUBLISH_AT"] == "${{ github.event.inputs.publish_at }}"
    assert "publish_at" not in up["run"], up["run"]
    # the scheduling tool stays the one already tested for the private guarantees
    assert "tools/ci_yt_private_upload.py" in up["run"]


def test_a_schedule_is_still_dispatch_only():
    """A pull_request run has no secrets and may not upload, so it may not schedule either."""
    up = _upload_step()
    assert "github.event_name == 'workflow_dispatch'" in up["if"]
    assert "pull_request" not in up["if"]
