from unittest.mock import patch
from packsphere.recovery_set import preflight, RecoverySetError


def test_empty_target():
    with (
        patch("packsphere.recovery_set.verify", return_value={"s3_objects": 2}),
        patch("packsphere.s3_recovery.verify_target_s3", return_value={"verified": 0, "missing": 2, "complete": False}),
    ):
        out = preflight("a", "b", "c", object(), "bucket")
        assert out["destination_state"] == "empty" and out["action"] == "restore"


def test_complete_target():
    with (
        patch("packsphere.recovery_set.verify", return_value={"s3_objects": 2}),
        patch("packsphere.s3_recovery.verify_target_s3", return_value={"verified": 2, "missing": 0, "complete": True}),
    ):
        assert preflight("a", "b", "c", object(), "bucket")["action"] == "verify"


def test_partial_target_requires_resume():
    with (
        patch("packsphere.recovery_set.verify", return_value={"s3_objects": 2}),
        patch("packsphere.s3_recovery.verify_target_s3", return_value={"verified": 1, "missing": 1, "complete": False}),
    ):
        assert preflight("a", "b", "c", object(), "bucket")["action"] == "resume"


def test_inconsistent_inventory_fails():
    with (
        patch("packsphere.recovery_set.verify", return_value={"s3_objects": 2}),
        patch("packsphere.s3_recovery.verify_target_s3", return_value={"verified": 1, "missing": 0, "complete": False}),
    ):
        try:
            preflight("a", "b", "c", object(), "bucket")
        except RecoverySetError:
            pass
        else:
            raise AssertionError("Expected fail closed")


def test_attestation_failure_prevents_s3_request():
    with (
        patch("packsphere.recovery_set.verify", side_effect=RecoverySetError("invalid")),
        patch("packsphere.s3_recovery.verify_target_s3") as target,
    ):
        try:
            preflight("a", "b", "c", object(), "bucket")
        except RecoverySetError:
            pass
        else:
            raise AssertionError("Expected fail closed")
        target.assert_not_called()
