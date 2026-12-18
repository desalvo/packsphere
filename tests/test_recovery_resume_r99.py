import json
from unittest.mock import Mock, patch
import pytest
from packsphere import recovery_run


def test_checkpoint_verifies_complete_staging_and_mutations(tmp_path):
    root = tmp_path / "stage"
    root.mkdir()
    (root / "artifacts").mkdir()
    (root / "artifacts" / "pkg").write_bytes(b"hello")
    identity = {"bundle_sha256": "abc", "s3_objects": 3}
    recovery_run._save_checkpoint(root, identity, postgres_imported=False)
    with patch.object(recovery_run.offline_bundle, "inspect_staged_restore", return_value={"preflight_ok": True}):
        assert recovery_run._verify_checkpoint(root, identity)["files"]["artifacts/pkg"]["size"] == 5
        (root / "artifacts" / "pkg").write_bytes(b"altered")
        with pytest.raises(ValueError, match="checkpoint"):
            recovery_run._verify_checkpoint(root, identity)


def test_checkpoint_rejects_other_bundle_and_extra_file(tmp_path):
    root = tmp_path / "stage"
    root.mkdir()
    (root / "db.dump").write_bytes(b"PGDMP")
    identity = {"bundle_sha256": "abc", "s3_objects": 2}
    recovery_run._save_checkpoint(root, identity, postgres_imported=True)
    with pytest.raises(ValueError, match="checkpoint"):
        recovery_run._verify_checkpoint(root, {"bundle_sha256": "different", "s3_objects": 2})
    (root / "unexpected").write_bytes(b"x")
    with pytest.raises(ValueError, match="checkpoint"):
        recovery_run._verify_checkpoint(root, identity)


def test_resume_skips_local_restore_and_reimports(tmp_path):
    root = tmp_path / "stage"
    root.mkdir()
    (root / "database.dump").write_bytes(b"PGDMP")
    (root / "artifacts").mkdir()
    identity = {"bundle_sha256": "abc", "s3_objects": 1}
    recovery_run._save_checkpoint(root, identity, postgres_imported=True)
    with (
        patch.object(recovery_run.recovery_set, "verify", return_value=identity),
        patch.object(recovery_run.recovery_set, "preflight", return_value={"destination_state": "partial"}),
        patch.object(recovery_run.offline_bundle, "inspect_staged_restore", return_value={"preflight_ok": True}),
        patch.object(recovery_run.offline_bundle, "restore") as restore,
        patch.object(recovery_run.offline_bundle, "restore_postgres_bundle") as postgres,
        patch.object(recovery_run.s3_recovery, "restore_s3", return_value={"uploaded": 1}),
        patch.object(
            recovery_run.s3_recovery,
            "verify_target_s3",
            return_value={"complete": True, "verified": 1, "missing": 0, "unexpected": 0},
        ),
    ):
        out = recovery_run.stage(
            "a",
            "b",
            "c",
            root,
            client=Mock(),
            bucket="bucket",
            resume=True,
            postgres_source="postgresql://source/db",
            postgres_destination="postgresql://target/db",
        )
    assert out["database_imported"] is True and out["local"]["resumed"] is True
    restore.assert_not_called()
    postgres.assert_not_called()


def test_resume_rejects_missing_checkpoint(tmp_path):
    root = tmp_path / "stage"
    root.mkdir()
    with patch.object(recovery_run.recovery_set, "verify", return_value={"bundle_sha256": "abc", "s3_objects": 0}):
        with pytest.raises(ValueError, match="checkpoint"):
            recovery_run.stage("a", "b", "c", root, resume=True)
