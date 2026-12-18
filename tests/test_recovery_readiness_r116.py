"""Independent remote S3 verification before permitting manual activation."""

from unittest.mock import patch
import pytest
from packsphere import recovery_readiness as r

CERT = {"bundle_sha256": "digest", "s3_objects": 2}


@pytest.fixture
def staged(tmp_path):
    path = tmp_path / "stage"
    path.mkdir()
    with (
        patch.object(r.recovery_set, "verify", return_value=CERT),
        patch.object(r.recovery_run, "verify_staged", return_value={"database_imported_recorded": True}),
    ):
        yield path


def test_remote_s3_read_only_success(staged):
    client = object()
    with patch.object(
        r.s3_recovery, "verify_target_s3", return_value={"verified": 2, "missing": 0, "unexpected": 0, "complete": True}
    ) as verify:
        result = r.assess(
            "a",
            "b",
            "source",
            staged,
            s3_client=client,
            s3_bucket="bucket",
            postgres_verified=True,
            secrets_verified=True,
            writers_stopped=True,
            operator_approved=True,
        )
    verify.assert_called_once_with(client, "bucket", "source", strict=True)
    assert result["ready_for_manual_activation"]
    assert result["s3_verification_mode"] == "remote-read-only"


def test_remote_mismatch_rejects_even_with_operator_flag(staged):
    with patch.object(r.s3_recovery, "verify_target_s3", return_value={"verified": 1, "missing": 1, "unexpected": 0}):
        with pytest.raises(ValueError, match="does not match"):
            r.assess("a", "b", "c", staged, s3_client=object(), s3_bucket="bucket", s3_verified=True)


def test_remote_extra_objects_rejected(staged):
    with patch.object(r.s3_recovery, "verify_target_s3", return_value={"verified": 2, "missing": 0, "unexpected": 1}):
        with pytest.raises(ValueError, match="does not match"):
            r.assess("a", "b", "c", staged, s3_client=object(), s3_bucket="bucket")


def test_incomplete_remote_configuration_rejected(staged):
    with pytest.raises(ValueError, match="provided together"):
        r.assess("a", "b", "c", staged, s3_client=object())


def test_read_only_remote_exception_fails_closed(staged):
    with patch.object(r.s3_recovery, "verify_target_s3", side_effect=ValueError("remote unavailable")):
        with pytest.raises(ValueError, match="remote unavailable"):
            r.assess("a", "b", "c", staged, s3_client=object(), s3_bucket="bucket")
