"""Recovery operator gates consistently propagate authentication and coordinate staging."""

from unittest.mock import patch
import pytest
from packsphere import recovery_readiness, recovery_drill

CERT = {"bundle_sha256": "aa", "s3_objects": 0}
STAGED = {"database_imported_recorded": True}


def test_readiness_verifies_under_shared_lock_and_propagates_hmac(tmp_path):
    stage = tmp_path / "stage"
    stage.mkdir()
    with (
        patch.object(recovery_readiness.recovery_set, "verify", return_value=CERT) as verify,
        patch.object(recovery_readiness.recovery_run, "verify_staged", return_value=STAGED) as locked,
    ):
        result = recovery_readiness.assess(
            "att", "bundle", "s3", stage, hmac_key_file="secret", require_authentication=True
        )
    assert not result["ready_for_manual_activation"]
    assert result["checks"]["postgres_imported"]
    assert verify.call_args.kwargs["require_authentication"] is True
    assert locked.call_args.kwargs["hmac_key_file"] == "secret"
    assert locked.call_args.kwargs["require_authentication"] is True


def test_readiness_refuses_busy_or_unsafe_lock(tmp_path):
    stage = tmp_path / "stage"
    stage.mkdir()
    with (
        patch.object(recovery_readiness.recovery_set, "verify", return_value=CERT),
        patch.object(
            recovery_readiness.recovery_run,
            "verify_staged",
            side_effect=ValueError("Recovery destination is currently being modified"),
        ),
    ):
        with pytest.raises(ValueError, match="currently being modified"):
            recovery_readiness.assess(
                "a",
                "b",
                "c",
                stage,
                postgres_verified=True,
                s3_verified=True,
                secrets_verified=True,
                writers_stopped=True,
                operator_approved=True,
            )


def test_readiness_rejects_invalid_hmac_before_lock(tmp_path):
    stage = tmp_path / "stage"
    stage.mkdir()
    with (
        patch.object(
            recovery_readiness.recovery_set, "verify", side_effect=ValueError("Invalid attestation signature")
        ) as verify,
        patch.object(recovery_readiness.recovery_run, "verify_staged") as locked,
    ):
        with pytest.raises(ValueError, match="signature"):
            recovery_readiness.assess("a", "b", "c", stage, hmac_key_file="key", require_authentication=True)
    assert verify.call_count == 1
    locked.assert_not_called()


def test_rehearsal_propagates_hmac_to_every_phase(tmp_path):
    stage = tmp_path / "new"
    with (
        patch.object(recovery_drill.recovery_set, "verify", return_value=CERT) as verify,
        patch.object(recovery_drill.recovery_run, "stage", return_value={"database_imported": False}) as run,
        patch.object(recovery_drill.recovery_run, "_verify_checkpoint", return_value={"files": {}}),
        patch.object(
            recovery_drill.recovery_readiness,
            "assess",
            return_value={"ready_for_manual_activation": False, "activation_performed": False},
        ) as gate,
    ):
        result = recovery_drill.rehearse("a", "b", "c", stage, hmac_key_file="key", require_authentication=True)
    assert result["rehearsal_verified"] is True
    for call in (verify, run, gate):
        assert call.call_args.kwargs["hmac_key_file"] == "key"
        assert call.call_args.kwargs["require_authentication"] is True
