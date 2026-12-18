"""Tests for the conservative recovery activation readiness gate."""

from unittest.mock import patch
import pytest
from packsphere import recovery_readiness

CERT = {"bundle_sha256": "abc", "s3_objects": 2}
CHECK = {"database_imported_recorded": True}


@pytest.fixture
def ready_stage(tmp_path):
    root = tmp_path / "stage"
    root.mkdir()
    with (
        patch.object(recovery_readiness.recovery_set, "verify", return_value=CERT),
        patch.object(recovery_readiness.recovery_run, "verify_staged", return_value=CHECK),
    ):
        yield root


def test_default_fail_closed(ready_stage):
    result = recovery_readiness.assess("a", "b", "c", ready_stage)
    assert result["ready_for_manual_activation"] is False
    assert result["activation_performed"] is False
    assert result["checks"]["staging_checkpoint_integrity"]


def test_explicit_manual_evidence_allows_readiness_not_activation(ready_stage):
    result = recovery_readiness.assess(
        "a",
        "b",
        "c",
        ready_stage,
        postgres_verified=True,
        s3_verified=True,
        secrets_verified=True,
        writers_stopped=True,
        operator_approved=True,
    )
    assert result["ready_for_manual_activation"] is True
    assert result["activation_performed"] is False


def test_bucket_configuration_cannot_be_assumed_applied(tmp_path):
    root = tmp_path / "stage"
    root.mkdir()
    with (
        patch.object(
            recovery_readiness.recovery_set, "verify", return_value={**CERT, "bucket_configuration": {"sha256": "x"}}
        ),
        patch.object(recovery_readiness.recovery_run, "verify_staged", return_value=CHECK),
    ):
        result = recovery_readiness.assess(
            "a",
            "b",
            "c",
            root,
            bucket_configuration="config.json",
            postgres_verified=True,
            s3_verified=True,
            secrets_verified=True,
            writers_stopped=True,
            operator_approved=True,
        )
    assert not result["ready_for_manual_activation"]
    assert not result["checks"]["bucket_configuration_independently_verified"]


def test_missing_stage_rejected(tmp_path):
    with patch.object(recovery_readiness.recovery_set, "verify", return_value=CERT):
        with pytest.raises(ValueError, match="existing real directory"):
            recovery_readiness.assess("a", "b", "c", tmp_path / "missing")


def test_symlink_stage_rejected(tmp_path):
    root = tmp_path / "stage"
    root.mkdir()
    link = tmp_path / "alias"
    link.symlink_to(root)
    with patch.object(recovery_readiness.recovery_set, "verify", return_value=CERT):
        with pytest.raises(ValueError, match="real directory"):
            recovery_readiness.assess("a", "b", "c", link)


def test_checkpoint_failure_is_fatal(ready_stage):
    with patch.object(recovery_readiness.recovery_run, "verify_staged", side_effect=ValueError("tampered")):
        with pytest.raises(ValueError, match="tampered"):
            recovery_readiness.assess("a", "b", "c", ready_stage)


def test_nonboolean_evidence_not_accepted(ready_stage):
    result = recovery_readiness.assess(
        "a",
        "b",
        "c",
        ready_stage,
        postgres_verified=1,
        s3_verified=True,
        secrets_verified=True,
        writers_stopped=True,
        operator_approved=True,
    )
    assert not result["ready_for_manual_activation"]


def test_bucket_configuration_requires_separate_evidence(tmp_path):
    root = tmp_path / "stage"
    root.mkdir()
    with (
        patch.object(
            recovery_readiness.recovery_set, "verify", return_value={**CERT, "bucket_configuration": {"sha256": "x"}}
        ),
        patch.object(recovery_readiness.recovery_run, "verify_staged", return_value=CHECK),
    ):
        result = recovery_readiness.assess(
            "a",
            "b",
            "c",
            root,
            bucket_configuration="config.json",
            postgres_verified=True,
            s3_verified=True,
            secrets_verified=True,
            bucket_configuration_verified=True,
            writers_stopped=True,
            operator_approved=True,
        )
    assert result["ready_for_manual_activation"]
    assert not result["activation_performed"]
