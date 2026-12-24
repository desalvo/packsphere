"""r121 freeze-generation and capture-parent serialization regression tests."""

from pathlib import Path
from unittest.mock import patch
import pytest
from packsphere import coordinated_capture as cc


def _mock_capture(path, freeze, **kwargs):
    def bundle(db, root, destination, **kw):
        Path(destination).write_bytes(b"data")

    def export(client, bucket, destination, **kw):
        Path(destination).mkdir()

    with (
        patch.object(cc.offline_bundle, "create", side_effect=bundle),
        patch.object(cc.s3_recovery, "export_s3", side_effect=export),
        patch.object(cc.s3_bucket_configuration, "capture", side_effect=lambda c, b, p, **kw: Path(p).write_text("{}")),
        patch.object(cc.recovery_set, "create", side_effect=lambda b, e, p, **kw: Path(p).write_text("{}")),
        patch.object(cc.recovery_set, "_verify_contents", return_value={"verified": True}),
    ):
        return cc.capture("db", "artifacts", object(), "bucket", path, freeze_assertion=freeze, **kwargs)


def test_stable_generation_succeeds(tmp_path):
    result = _mock_capture(tmp_path / "capture", lambda: "generation-7", expected_freeze_token="generation-7")
    assert result["complete"]


def test_changed_generation_invalidates_attestation(tmp_path):
    checks = []

    def freeze():
        checks.append(1)
        return "generation-8" if len(checks) >= 5 else "generation-7"

    with pytest.raises(cc.CaptureError, match="generation"):
        _mock_capture(tmp_path / "capture", freeze, expected_freeze_token="generation-7")
    assert not (tmp_path / "capture" / "recovery-set.json").exists()


def test_boolean_not_accepted_as_integer_token(tmp_path):
    with pytest.raises(cc.CaptureError):
        _mock_capture(tmp_path / "capture", lambda: True, expected_freeze_token=1)
    assert not (tmp_path / "capture").exists()


def test_capture_parent_lock_is_exclusive(tmp_path):
    with cc._exclusive_capture_parent(tmp_path):
        with pytest.raises(cc.CaptureError, match="Another coordinated capture"):
            _mock_capture(tmp_path / "capture", lambda: True)
    assert not (tmp_path / "capture").exists()


def test_capture_parent_lock_rejects_symlink(tmp_path):
    target = tmp_path / "foreign"
    target.write_text("sentinel")
    (tmp_path / ".packsphere-capture.lock").symlink_to(target)
    with pytest.raises(OSError):
        _mock_capture(tmp_path / "capture", lambda: True)
    assert target.read_text() == "sentinel"
