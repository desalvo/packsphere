"""Crash-safe coordinated acquisition acceptance tests."""

from pathlib import Path
from unittest.mock import patch
import pytest
from packsphere import coordinated_capture as cap


def _mocks():
    def bundle(*a, **k):
        Path(a[2]).write_bytes(b"bundle")

    def export(*a, **k):
        Path(a[2]).mkdir()

    def attest(*a, **k):
        Path(a[2]).write_text("{}")

    return bundle, export, attest


def test_success_removes_incomplete_marker_only_after_verification(tmp_path):
    bundle, export, attest = _mocks()
    destination = tmp_path / "recovery"

    def verify(*a, **k):
        assert (destination / ".capture-incomplete").is_file()
        assert (destination / "recovery-set.json").exists()
        return {"verified": True}

    with (
        patch.object(cap.offline_bundle, "create", side_effect=bundle),
        patch.object(cap.s3_recovery, "export_s3", side_effect=export),
        patch.object(cap.recovery_set, "create", side_effect=attest),
        patch.object(cap.recovery_set, "_verify_contents", side_effect=verify),
    ):
        result = cap.capture(
            "db",
            "files",
            None,
            "bucket",
            destination,
            freeze_assertion=lambda: True,
            capture_bucket_configuration=False,
        )
    assert result["complete"] is True
    assert not (destination / ".capture-incomplete").exists()


def test_failure_retains_marker_and_removes_attestation(tmp_path):
    bundle, export, attest = _mocks()
    destination = tmp_path / "recovery"
    with (
        patch.object(cap.offline_bundle, "create", side_effect=bundle),
        patch.object(cap.s3_recovery, "export_s3", side_effect=export),
        patch.object(cap.recovery_set, "create", side_effect=attest),
        patch.object(cap.recovery_set, "_verify_contents", return_value={"verified": False}),
    ):
        with pytest.raises(cap.CaptureError):
            cap.capture(
                "db",
                "files",
                None,
                "bucket",
                destination,
                freeze_assertion=lambda: True,
                capture_bucket_configuration=False,
            )
    assert (destination / ".capture-incomplete").exists()
    assert not (destination / "recovery-set.json").exists()


def test_existing_destination_is_never_reused(tmp_path):
    destination = tmp_path / "recovery"
    destination.mkdir()
    (destination / "keep").write_text("must survive")
    with pytest.raises(cap.CaptureError):
        cap.capture("db", "files", None, "bucket", destination, freeze_assertion=lambda: True)
    assert (destination / "keep").read_text() == "must survive"


def test_recovery_verify_refuses_unfinalized_capture_even_with_valid_attestation(tmp_path):
    from packsphere import recovery_set

    root = tmp_path / "capture"
    root.mkdir()
    (root / "recovery-set.json").write_text("{}")
    (root / ".capture-incomplete").write_text("unfinished")
    with pytest.raises(recovery_set.RecoverySetError, match="incomplete"):
        recovery_set.verify(root / "recovery-set.json", root / "bundle", root / "s3")
