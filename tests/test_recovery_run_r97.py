from pathlib import Path
from unittest.mock import Mock, patch
import pytest
from packsphere import recovery_run


def test_reject_existing_target_before_source_read(tmp_path):
    target = tmp_path / "exists"
    target.mkdir()
    with pytest.raises(FileExistsError):
        recovery_run.stage("invalid", "invalid", "invalid", target)


def test_reject_incomplete_s3_configuration(tmp_path):
    with pytest.raises(ValueError, match="together"):
        recovery_run.stage("a", "b", "c", tmp_path / "fresh", client=Mock())


@patch.object(recovery_run.offline_bundle, "restore")
@patch.object(recovery_run.recovery_set, "preflight")
@patch.object(recovery_run.recovery_set, "verify")
def test_partial_s3_does_not_stage_without_resume(verify, preflight, restore, tmp_path):
    verify.return_value = {"s3_objects": 1}
    preflight.return_value = {"destination_state": "partial"}
    with pytest.raises(ValueError, match="resume"):
        recovery_run.stage("a", "b", "c", tmp_path / "fresh", client=Mock(), bucket="target")
    restore.assert_not_called()


@patch.object(recovery_run.offline_bundle, "restore")
@patch.object(recovery_run.recovery_set, "verify")
def test_staging_without_s3_has_no_activation(verify, restore, tmp_path):
    verify.return_value = {"s3_objects": 4, "bundle_sha256": "mock"}
    restore.return_value = {"staged": True}
    restore.side_effect = lambda bundle, dst: (dst.mkdir(), {"staged": True})[1]
    result = recovery_run.stage("a", "b", "c", tmp_path / "fresh")
    assert result["database_imported"] is False
    assert result["activation_required"] is True
    restore.assert_called_once()


@patch.object(recovery_run.s3_recovery, "verify_target_s3")
@patch.object(recovery_run.s3_recovery, "restore_s3")
@patch.object(recovery_run.offline_bundle, "restore")
@patch.object(recovery_run.recovery_set, "preflight")
@patch.object(recovery_run.recovery_set, "verify")
def test_full_staging_orders_verification_and_remote(verify, preflight, restore, s3restore, s3verify, tmp_path):
    verify.return_value = {"s3_objects": 2, "bundle_sha256": "mock"}
    preflight.return_value = {"destination_state": "empty"}
    restore.return_value = {"staged": True}
    s3restore.return_value = {"objects": 2}
    s3verify.return_value = {"complete": True, "verified": 2, "missing": 0, "unexpected": 0}
    restore.side_effect = lambda bundle, dst: (dst.mkdir(), {"staged": True})[1]
    with patch.object(recovery_run, "_verify_checkpoint", return_value={"files": {}}):
        result = recovery_run.stage("att", "bundle", "export", tmp_path / "fresh", client=Mock(), bucket="new")
    assert result["s3"]["objects"] == 2
    preflight.assert_called_once()
    s3verify.assert_called_once()
