"""Offline readiness must distinguish asserted evidence from live verification."""

from unittest.mock import patch
import pytest
from packsphere import recovery_readiness as r

CERT = {"bundle_sha256": "digest", "s3_objects": 2, "bucket_configuration": {"sha256": "hash"}}


@pytest.fixture
def staged(tmp_path):
    root = tmp_path / "stage"
    root.mkdir()
    with (
        patch.object(r.recovery_set, "verify", return_value=CERT),
        patch.object(r.recovery_run, "verify_staged", return_value={"database_imported_recorded": True}),
    ):
        yield root


def params():
    return {
        "postgres_verified": True,
        "s3_verified": True,
        "secrets_verified": True,
        "writers_stopped": True,
        "operator_approved": True,
        "bucket_configuration_verified": True,
    }


def test_strict_s3_cannot_be_satisfied_by_boolean(staged):
    with pytest.raises(ValueError, match="S3 client"):
        r.assess("a", "b", "c", staged, bucket_configuration="config", require_live_s3=True, **params())


def test_strict_s3_passes_only_after_live_verification(staged):
    with patch.object(
        r.s3_recovery, "verify_target_s3", return_value={"complete": True, "missing": 0, "unexpected": 0, "verified": 2}
    ):
        report = r.assess(
            "a",
            "b",
            "c",
            staged,
            bucket_configuration="config",
            s3_client=object(),
            s3_bucket="bucket",
            require_live_s3=True,
            **params(),
        )
    assert report["ready_for_manual_activation"]
    assert report["independent_s3_required"]
    assert report["blocking_checks"] == []


def test_live_bucket_configuration_requires_attestation(staged):
    with patch.object(r.recovery_set, "verify", return_value={"bundle_sha256": "digest", "s3_objects": 2}):
        with pytest.raises(ValueError, match="attested bucket configuration"):
            r.assess(
                "a", "b", "c", staged, s3_client=object(), s3_bucket="bucket", require_live_bucket_configuration=True
            )


def test_live_bucket_configuration_mismatch_blocks_activation(staged):
    with (
        patch.object(
            r.s3_recovery,
            "verify_target_s3",
            return_value={"complete": True, "missing": 0, "unexpected": 0, "verified": 2},
        ),
        patch.object(
            r.s3_bucket_configuration, "compare_remote", return_value={"complete": False, "mismatches": ["policy"]}
        ),
    ):
        with pytest.raises(ValueError, match="configuration does not match"):
            r.assess(
                "a",
                "b",
                "c",
                staged,
                bucket_configuration="config",
                s3_client=object(),
                s3_bucket="bucket",
                require_live_bucket_configuration=True,
                **params(),
            )


def test_live_bucket_configuration_success(staged):
    with (
        patch.object(
            r.s3_recovery,
            "verify_target_s3",
            return_value={"complete": True, "missing": 0, "unexpected": 0, "verified": 2},
        ),
        patch.object(
            r.s3_bucket_configuration, "compare_remote", return_value={"complete": True, "mismatches": []}
        ) as compare,
    ):
        result = r.assess(
            "a",
            "b",
            "c",
            staged,
            bucket_configuration="config",
            s3_client=object(),
            s3_bucket="bucket",
            require_live_s3=True,
            require_live_bucket_configuration=True,
            **params(),
        )
    assert result["ready_for_manual_activation"]
    assert result["bucket_configuration_checked_remotely"]
    compare.assert_called_once()


def test_missing_check_explained_in_report(staged):
    result = r.assess("a", "b", "c", staged, bucket_configuration="config")
    assert not result["ready_for_manual_activation"]
    assert "operator_approved" in result["blocking_checks"]
    assert "postgres_independently_verified" in result["blocking_checks"]
    assert result["activation_performed"] is False
