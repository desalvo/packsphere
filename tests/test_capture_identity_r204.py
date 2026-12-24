"""Conservative capture identity checks across directory and lock races."""

from pathlib import Path
from unittest.mock import patch
import pytest
from packsphere import coordinated_capture as cc


def test_lock_replacement_while_held_fails(tmp_path):
    lock = tmp_path / ".packsphere-capture.lock"
    with pytest.raises(cc.CaptureError, match="replaced while held"):
        with cc._exclusive_capture_parent(tmp_path):
            lock.unlink()
            lock.write_text("new lock")


def test_lock_unchanged_succeeds(tmp_path):
    with cc._exclusive_capture_parent(tmp_path):
        assert (tmp_path / ".packsphere-capture.lock").is_file()


def test_replaced_capture_destination_fails_closed(tmp_path):
    dst = tmp_path / "capture"

    def bundle(*args, **kwargs):
        Path(args[2]).write_bytes(b"bundle")

    def export(*args, **kwargs):
        Path(args[2]).mkdir()

    def attest(*args, **kwargs):
        Path(args[2]).write_text("{}")

    def verify(*args, **kwargs):
        original = dst.with_name("old-capture")
        dst.rename(original)
        dst.mkdir()
        return {"verified": True}

    with (
        patch.object(cc.offline_bundle, "create", side_effect=bundle),
        patch.object(cc.s3_recovery, "export_s3", side_effect=export),
        patch.object(cc.recovery_set, "create", side_effect=attest),
        patch.object(cc.recovery_set, "_verify_contents", side_effect=verify),
    ):
        with pytest.raises(cc.CaptureError, match="directory was replaced"):
            cc.capture(
                "db",
                "files",
                object(),
                "bucket",
                dst,
                freeze_assertion=lambda: True,
                capture_bucket_configuration=False,
            )
    assert not (dst / "recovery-set.json").exists()
