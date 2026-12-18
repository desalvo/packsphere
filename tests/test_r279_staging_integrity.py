"""No remote recovery writes or successful result on locally corrupted staging."""

from unittest.mock import patch, Mock
import pytest
from packsphere import recovery_run as run

CERT = {"bundle_sha256": "a" * 64, "s3_objects": 1, "bucket_configuration": None}


def _restore(bundle, dst):
    dst.mkdir()
    (dst / "payload").write_bytes(b"original")
    return {"database_imported": False}


def test_changed_staging_blocks_remote_write(tmp_path):
    dest = tmp_path / "staging"

    def stage_and_mutate(root, certified, *, postgres_imported):
        original_save(root, certified, postgres_imported=postgres_imported)
        (root / "payload").write_bytes(b"corrupted")

    original_save = run._save_checkpoint
    with (
        patch.object(run.recovery_set, "verify", return_value=CERT),
        patch.object(run.recovery_set, "preflight", return_value={"destination_state": "empty"}),
        patch.object(run.offline_bundle, "restore", side_effect=_restore),
        patch.object(run.offline_bundle, "inspect_staged_restore", return_value={}),
        patch.object(run, "_save_checkpoint", side_effect=stage_and_mutate),
        patch.object(run.s3_recovery, "restore_s3") as remote,
    ):
        with pytest.raises(ValueError, match="checkpoint"):
            run.stage("att", "bundle", "export", dest, client=Mock(), bucket="destination")
        remote.assert_not_called()


def test_remote_mutation_prevents_success(tmp_path):
    dest = tmp_path / "staging"

    def remote_copy(*args, **kwargs):
        (dest / "payload").write_bytes(b"changed during restore")
        return {"uploaded": 1}

    with (
        patch.object(run.recovery_set, "verify", return_value=CERT),
        patch.object(run.recovery_set, "preflight", return_value={"destination_state": "empty"}),
        patch.object(run.offline_bundle, "restore", side_effect=_restore),
        patch.object(run.offline_bundle, "inspect_staged_restore", return_value={}),
        patch.object(run.s3_recovery, "restore_s3", side_effect=remote_copy),
        patch.object(
            run.s3_recovery,
            "verify_target_s3",
            return_value={"complete": True, "verified": 1, "missing": 0, "unexpected": 0},
        ),
    ):
        with pytest.raises(ValueError, match="checkpoint"):
            run.stage("att", "bundle", "export", dest, client=Mock(), bucket="destination")
