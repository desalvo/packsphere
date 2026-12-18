"""Regression: strict DR first rejects missing independent proof inputs."""

from unittest.mock import patch
import pytest
from packsphere import recovery_readiness


def test_strict_preflight_rejects_missing_attestation_key_before_any_io(tmp_path):
    with (
        patch.object(recovery_readiness.recovery_set, "verify") as verify,
        patch.object(recovery_readiness.recovery_run, "verify_staged") as staged,
        patch.object(recovery_readiness.recovery_postgres, "verify_destination") as postgres,
        patch.object(recovery_readiness.s3_recovery, "verify_target_s3") as s3,
    ):
        with pytest.raises(ValueError, match="authenticated attestation key"):
            recovery_readiness.assess(
                "missing-attestation",
                "missing-bundle",
                "missing-export",
                tmp_path,
                strict_activation=True,
                s3_client=object(),
                s3_bucket="bucket",
                postgres_url="postgresql://dummy/db",
                postgres_content_evidence="missing-proof",
                postgres_content_key_file="missing-key",
            )
        verify.assert_not_called()
        staged.assert_not_called()
        postgres.assert_not_called()
        s3.assert_not_called()
