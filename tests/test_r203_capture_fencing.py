"""Coordinated capture must reject lock aliases and completion marker replacement."""

import os
from pathlib import Path
from unittest.mock import patch
import pytest
from packsphere import coordinated_capture as cap


def test_capture_lock_rejects_hardlink(tmp_path):
    original = tmp_path / "original"
    original.write_text("keep")
    os.link(original, tmp_path / ".packsphere-capture.lock")
    with pytest.raises(cap.CaptureError, match="single-link"):
        with cap._exclusive_capture_parent(tmp_path):
            pass
    assert original.read_text() == "keep"


def test_capture_lock_detects_path_replacement_after_lock(tmp_path):
    import fcntl

    real_flock = fcntl.flock

    def swap(fd, mode):
        if mode == fcntl.LOCK_EX | fcntl.LOCK_NB:
            lock = tmp_path / ".packsphere-capture.lock"
            lock.rename(tmp_path / "old-lock")
            lock.write_bytes(b"replacement")
        return real_flock(fd, mode)

    with patch.object(fcntl, "flock", side_effect=swap):
        with pytest.raises(cap.CaptureError, match="pathname changed"):
            with cap._exclusive_capture_parent(tmp_path):
                pass


def test_capture_marker_replacement_fails_closed(tmp_path):
    destination = tmp_path / "capture"

    def bundle(_db, _files, output, **kwargs):
        Path(output).write_bytes(b"bundle")

    def export(_client, _bucket, output, **kwargs):
        Path(output).mkdir()

    def attest(_bundle, _export, output, **kwargs):
        Path(output).write_text("{}")

    def verify(*args, **kwargs):
        marker = destination / ".capture-incomplete"
        marker.unlink()
        marker.write_text("tampered")
        return {"verified": True}

    with (
        patch.object(cap.offline_bundle, "create", side_effect=bundle),
        patch.object(cap.s3_recovery, "export_s3", side_effect=export),
        patch.object(cap.recovery_set, "create", side_effect=attest),
        patch.object(cap.recovery_set, "_verify_contents", side_effect=verify),
    ):
        with pytest.raises(cap.CaptureError, match="marker was replaced"):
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
