from unittest.mock import Mock, patch
import pytest
from packsphere import recovery_run

CERT = {"bundle_sha256": "a", "s3_objects": 1}


def make_stage(tmp_path):
    root = tmp_path / "stage"
    root.mkdir()
    (root / "file").write_bytes(b"hello")
    recovery_run._save_checkpoint(root, CERT, postgres_imported=False)
    (tmp_path / ".stage.recovery.lock").write_bytes(b"")
    (tmp_path / ".stage.recovery.lock").chmod(0o600)
    return root


def test_verify_only_local_and_no_mutation(tmp_path):
    root = make_stage(tmp_path)
    before = {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in root.iterdir()}
    with (
        patch.object(recovery_run.recovery_set, "verify", return_value=CERT),
        patch.object(recovery_run.offline_bundle, "inspect_staged_restore"),
    ):
        result = recovery_run.verify_staged("att", "bundle", "export", root)
    assert result["verified"] and result["read_only"] and result["files_verified"] == 1
    assert before == {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in root.iterdir()}
    assert (tmp_path / ".stage.recovery.lock").is_file()


def test_verify_only_detects_tamper(tmp_path):
    root = make_stage(tmp_path)
    (root / "file").write_bytes(b"tampered")
    with patch.object(recovery_run.recovery_set, "verify", return_value=CERT):
        with pytest.raises(ValueError, match="checkpoint"):
            recovery_run.verify_staged("a", "b", "c", root)


def test_remote_verification_fail_closed(tmp_path):
    root = make_stage(tmp_path)
    with (
        patch.object(recovery_run.recovery_set, "verify", return_value=CERT),
        patch.object(recovery_run.offline_bundle, "inspect_staged_restore"),
        patch.object(
            recovery_run.s3_recovery,
            "verify_target_s3",
            return_value={"complete": False, "missing": 1, "unexpected": 0, "verified": 0},
        ),
    ):
        with pytest.raises(ValueError, match="Remote S3"):
            recovery_run.verify_staged("a", "b", "c", root, client=Mock(), bucket="target", verify_remote=True)


def test_remote_verification_pass(tmp_path):
    root = make_stage(tmp_path)
    with (
        patch.object(recovery_run.recovery_set, "verify", return_value=CERT),
        patch.object(recovery_run.offline_bundle, "inspect_staged_restore"),
        patch.object(
            recovery_run.s3_recovery,
            "verify_target_s3",
            return_value={"complete": True, "missing": 0, "unexpected": 0, "verified": 1},
        ),
    ):
        assert recovery_run.verify_staged("a", "b", "c", root, client=Mock(), bucket="target", verify_remote=True)[
            "remote_verified"
        ]


def test_verify_only_requires_remote_credentials(tmp_path):
    with pytest.raises(ValueError, match="client and bucket"):
        recovery_run.verify_staged("a", "b", "c", tmp_path, verify_remote=True)
