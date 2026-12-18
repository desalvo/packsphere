"""End-to-end boundary tests: local witnesses and remote recovery finalization."""

from pathlib import Path
from unittest.mock import Mock, patch
import pytest
from packsphere import coordinated_capture as capture, recovery_run


def test_capture_refuses_local_mutation_before_s3_export(tmp_path):
    db = tmp_path / "database"
    db.write_bytes(b"original")
    files = tmp_path / "artifacts"
    files.mkdir()
    (files / "a").write_bytes(b"original")
    dest = tmp_path / "capture"

    def bundle(db_path, artifact_root, output, **kwargs):
        Path(output).write_bytes(b"bundle")
        (files / "a").write_bytes(b"changed")

    with (
        patch.object(capture.offline_bundle, "create", side_effect=bundle),
        patch.object(capture.s3_recovery, "export_s3") as export,
    ):
        with pytest.raises(capture.CaptureError, match="Local source files changed"):
            capture.capture(
                db,
                files,
                None,
                "bucket",
                dest,
                freeze_assertion=lambda: True,
                verify_local_sources=True,
                capture_bucket_configuration=False,
            )
    export.assert_not_called()
    assert (dest / ".capture-incomplete").is_file()
    assert not (dest / "recovery-set.json").exists()


def test_capture_refuses_local_mutation_during_s3_export(tmp_path):
    db = tmp_path / "database"
    db.write_bytes(b"original")
    files = tmp_path / "artifacts"
    files.mkdir()
    (files / "a").write_bytes(b"original")
    dest = tmp_path / "capture"

    def bundle(db_path, artifact_root, output, **kwargs):
        Path(output).write_bytes(b"bundle")

    def export(client, bucket, output, **kwargs):
        Path(output).mkdir()
        db.write_bytes(b"changed")

    with (
        patch.object(capture.offline_bundle, "create", side_effect=bundle),
        patch.object(capture.s3_recovery, "export_s3", side_effect=export),
        patch.object(capture.recovery_set, "create") as attest,
    ):
        with pytest.raises(capture.CaptureError, match="Local source files changed"):
            capture.capture(
                db,
                files,
                None,
                "bucket",
                dest,
                freeze_assertion=lambda: True,
                verify_local_sources=True,
                capture_bucket_configuration=False,
            )
    attest.assert_not_called()


def test_recovery_rechecks_remote_namespace_after_configuration_apply(tmp_path):
    dest = tmp_path / "restore"
    certified = {"s3_objects": 1, "bundle_sha256": "digest", "bucket_configuration": {"sha256": "trusted"}}
    good = {"complete": True, "missing": 0, "unexpected": 0, "verified": 1}
    bad = {"complete": False, "missing": 1, "unexpected": 0, "verified": 0}
    with (
        patch.object(recovery_run.recovery_set, "verify", return_value=certified),
        patch.object(recovery_run.recovery_set, "preflight", return_value={"destination_state": "empty"}),
        patch.object(recovery_run.offline_bundle, "restore", side_effect=lambda b, d: (d.mkdir(), {})[1]),
        patch.object(recovery_run, "_save_checkpoint"),
        patch.object(recovery_run, "_verify_checkpoint", return_value={"files": {}}),
        patch.object(recovery_run.s3_recovery, "restore_s3", return_value={"complete": True}),
        patch.object(recovery_run.s3_recovery, "verify_target_s3", side_effect=[good, bad]) as check,
        patch.object(
            recovery_run.s3_bucket_configuration, "restore", side_effect=[{"dry_run": True}, {"dry_run": False}]
        ),
        patch.object(
            recovery_run.s3_bucket_configuration,
            "compare_remote",
            side_effect=[{"complete": False}, {"complete": True}],
        ),
    ):
        with pytest.raises(ValueError, match="changed during recovery finalization"):
            recovery_run.stage(
                "att",
                "bundle",
                "s3",
                dest,
                client=Mock(),
                bucket="target",
                bucket_configuration="cfg",
                apply_bucket_configuration=True,
            )
    assert check.call_count == 2


def test_readonly_remote_verification_rechecks_local_checkpoint(tmp_path):
    dest = tmp_path / "restore"
    dest.mkdir()
    (dest / "artifact").write_bytes(b"original")
    certified = {"bundle_sha256": "digest", "s3_objects": 1}
    recovery_run._save_checkpoint(dest, certified, postgres_imported=False)
    (tmp_path / ".restore.recovery.lock").write_bytes(b"")
    (tmp_path / ".restore.recovery.lock").chmod(0o600)

    def remote(client, bucket, export, **kwargs):
        (dest / "artifact").write_bytes(b"changed")
        return {"complete": True, "missing": 0, "unexpected": 0, "verified": 1}

    with (
        patch.object(recovery_run.recovery_set, "verify", return_value=certified),
        patch.object(recovery_run.offline_bundle, "inspect_staged_restore"),
        patch.object(recovery_run.s3_recovery, "verify_target_s3", side_effect=remote),
    ):
        with pytest.raises(ValueError, match="checkpoint"):
            recovery_run.verify_staged("att", "bundle", "s3", dest, client=Mock(), bucket="target", verify_remote=True)
