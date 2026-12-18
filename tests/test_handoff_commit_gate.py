"""Ensure app/CI code changes cannot omit the portable handoff checkpoint."""

from scripts.check_handoff_commit import REQUIRED, validate


def test_source_commit_needs_all_handoff_files():
    assert set(validate({"packsphere/oci.py"})) == REQUIRED


def test_code_with_complete_checkpoint_passes():
    assert validate({"scripts/new_feature.py", *REQUIRED}) == []


def test_docs_only_changes_do_not_require_checkpoint():
    assert validate({"docs/PackSphere-USER-EN.pdf"}) == []


def test_deploy_or_ci_change_requires_checkpoint():
    assert "HANDOFF.md" in validate({"deploy/server.yaml", ".github/workflows/ci.yml"})


def test_partial_checkpoint_is_rejected():
    assert validate({"pyproject.toml", ".handoff/state.json", ".handoff/history.jsonl"}) == ["HANDOFF.md"]
