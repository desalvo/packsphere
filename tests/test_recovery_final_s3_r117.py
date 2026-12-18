"""Fail-closed post-restore verification and activation readiness."""

from unittest.mock import patch
import pytest
from packsphere import recovery_run as run, recovery_readiness as ready

CERT = {"bundle_sha256": "a" * 64, "s3_objects": 2, "bucket_configuration": None}


@pytest.fixture
def stub_stage(tmp_path):
    dest = tmp_path / "new"
    with (
        patch.object(run.recovery_set, "verify", return_value=CERT),
        patch.object(run.recovery_set, "preflight", return_value={"destination_state": "empty"}),
        patch.object(
            run.offline_bundle, "restore", side_effect=lambda *a: (dest.mkdir(), {"database_imported": False})[1]
        ),
        patch.object(run, "_save_checkpoint"),
        patch.object(run, "_verify_checkpoint", return_value={"files": {}}),
        patch.object(run.s3_recovery, "restore_s3", return_value={"objects": 2}) as restore,
        patch.object(run.s3_recovery, "verify_target_s3") as verify,
    ):
        yield dest, restore, verify


@pytest.mark.parametrize(
    "report",
    [
        {"verified": 1, "missing": 1, "unexpected": 0, "complete": False},
        {"verified": 2, "missing": 0, "unexpected": 1, "complete": False},
        {"verified": 2, "missing": 0, "unexpected": 0, "complete": False},
        {"verified": 2, "missing": 0, "unexpected": 0},
        {"verified": 1, "missing": 0, "unexpected": 0, "complete": True},
    ],
)
def test_stage_rejects_s3_mismatches(stub_stage, report):
    dest, restore, verify = stub_stage
    verify.return_value = report
    with pytest.raises(ValueError, match="Post-restore S3 verification failed"):
        run.stage("att", "bundle", "export", dest, client=object(), bucket="test")
    restore.assert_called_once()
    assert dest.exists()  # evidence retained; no automatic rollback
    assert verify.call_args.kwargs["strict"] is True


def test_stage_accepts_verified_complete_bucket(stub_stage):
    dest, _, verify = stub_stage
    verify.return_value = {"verified": 2, "missing": 0, "unexpected": 0, "complete": True}
    result = run.stage("att", "bundle", "export", dest, client=object(), bucket="test")
    assert result["s3_verification"]["complete"] is True


@pytest.mark.parametrize(
    "report",
    [
        {"verified": 2, "missing": 0, "unexpected": 0},
        {"verified": 2, "missing": 0, "unexpected": 0, "complete": False},
    ],
)
def test_readiness_rejects_incomplete_verification_report(tmp_path, report):
    d = tmp_path / "stage"
    d.mkdir()
    with (
        patch.object(ready.recovery_set, "verify", return_value=CERT),
        patch.object(ready.recovery_run, "verify_staged", return_value={"database_imported_recorded": True}),
        patch.object(ready.s3_recovery, "verify_target_s3", return_value=report),
    ):
        with pytest.raises(ValueError, match="does not match"):
            ready.assess(
                "a",
                "b",
                "c",
                d,
                s3_client=object(),
                s3_bucket="test",
                postgres_verified=True,
                secrets_verified=True,
                writers_stopped=True,
                operator_approved=True,
            )
