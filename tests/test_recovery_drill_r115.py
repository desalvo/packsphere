from unittest.mock import patch
import pytest
from packsphere import recovery_drill

CERT = {"bundle_sha256": "abc", "s3_objects": 3}


def test_rehearsal_stage_checkpoint_and_activation_denial(tmp_path):
    target = tmp_path / "new"

    def stage(*args, **kwargs):
        target.mkdir()
        return {"database_imported": False}

    with (
        patch.object(recovery_drill.recovery_set, "verify", return_value=CERT) as verify,
        patch.object(recovery_drill.recovery_run, "stage", side_effect=stage) as staged,
        patch.object(recovery_drill.recovery_run, "_verify_checkpoint", return_value={"files": {"a": {}}}),
        patch.object(
            recovery_drill.recovery_readiness,
            "assess",
            return_value={"ready_for_manual_activation": False, "activation_performed": False},
        ),
    ):
        outcome = recovery_drill.rehearse("att", "bundle", "export", target)
    assert outcome["rehearsal_verified"]
    assert not outcome["s3_restored"] and not outcome["services_activated"]
    assert outcome["staged_files"] == 1
    assert staged.call_args.kwargs.get("client") is None
    verify.assert_called_once()


def test_rehearsal_refuses_existing_stage(tmp_path):
    with pytest.raises(FileExistsError):
        recovery_drill.rehearse("att", "bundle", "export", tmp_path)


def test_bad_attestation_aborts_before_stage(tmp_path):
    with (
        patch.object(recovery_drill.recovery_set, "verify", side_effect=ValueError("tampered")),
        patch.object(recovery_drill.recovery_run, "stage") as stage,
    ):
        with pytest.raises(ValueError, match="tampered"):
            recovery_drill.rehearse("a", "b", "c", tmp_path / "new")
    stage.assert_not_called()


def test_stage_checkpoint_tamper_blocks_success(tmp_path):
    dest = tmp_path / "new"
    with (
        patch.object(recovery_drill.recovery_set, "verify", return_value=CERT),
        patch.object(
            recovery_drill.recovery_run,
            "stage",
            side_effect=lambda *a, **k: (dest.mkdir(), {"database_imported": False})[1],
        ),
        patch.object(recovery_drill.recovery_run, "_verify_checkpoint", side_effect=ValueError("checkpoint changed")),
    ):
        with pytest.raises(ValueError, match="checkpoint changed"):
            recovery_drill.rehearse("a", "b", "c", dest)


def test_unexpected_activation_permission_is_fatal(tmp_path):
    dest = tmp_path / "new"
    with (
        patch.object(recovery_drill.recovery_set, "verify", return_value=CERT),
        patch.object(
            recovery_drill.recovery_run,
            "stage",
            side_effect=lambda *a, **k: (dest.mkdir(), {"database_imported": False})[1],
        ),
        patch.object(recovery_drill.recovery_run, "_verify_checkpoint", return_value={"files": {}}),
        patch.object(
            recovery_drill.recovery_readiness,
            "assess",
            return_value={"ready_for_manual_activation": True, "activation_performed": False},
        ),
    ):
        with pytest.raises(ValueError, match="never permit"):
            recovery_drill.rehearse("a", "b", "c", dest)


def test_bucket_configuration_forwarded(tmp_path):
    dest = tmp_path / "new"
    with (
        patch.object(recovery_drill.recovery_set, "verify", return_value=CERT) as verification,
        patch.object(
            recovery_drill.recovery_run,
            "stage",
            side_effect=lambda *a, **k: (dest.mkdir(), {"database_imported": False})[1],
        ),
        patch.object(recovery_drill.recovery_run, "_verify_checkpoint", return_value={"files": {}}),
        patch.object(
            recovery_drill.recovery_readiness,
            "assess",
            return_value={"ready_for_manual_activation": False, "activation_performed": False},
        ) as assess,
    ):
        recovery_drill.rehearse("a", "b", "c", dest, bucket_configuration="cfg")
    assert verification.call_args.kwargs["bucket_configuration"] == "cfg"
    assert assess.call_args.kwargs["bucket_configuration"] == "cfg"
