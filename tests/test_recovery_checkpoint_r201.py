"""Regression tests for checkpoint and local lock inode pinning (r201)."""

import os
from unittest.mock import patch
import pytest
from packsphere import recovery_run as recovery

CERT = {"bundle_sha256": "abc", "s3_objects": 0}


def test_checkpoint_rejects_replacement_during_descriptor_read(tmp_path):
    root = tmp_path / "stage"
    root.mkdir()
    recovery._save_checkpoint(root, CERT, postgres_imported=False)
    real_lstat = type(root).lstat
    checkpoint = root / recovery.CHECKPOINT

    def replaced_lstat(path):
        if path == checkpoint:
            replacement = root / "replacement"
            replacement.write_bytes(checkpoint.read_bytes())
            checkpoint.unlink()
            os.replace(replacement, checkpoint)
        return real_lstat(path)

    with patch.object(type(root), "lstat", replaced_lstat):
        with pytest.raises(ValueError, match="changed during read"):
            recovery._verify_checkpoint(root, CERT)


def test_lock_replacement_blocks_staging(tmp_path):
    dest = tmp_path / "stage"
    lock_path = tmp_path / ".stage.recovery.lock"
    real_lstat = type(dest).lstat

    def replaced_lstat(path):
        if path == lock_path:
            lock_path.unlink()
            lock_path.write_bytes(b"")
        return real_lstat(path)

    with patch.object(type(dest), "lstat", replaced_lstat):
        with pytest.raises(ValueError, match="(?:lock pathname changed|lock was replaced)"):
            recovery.stage("a", "b", "c", dest)


def test_recovery_lock_rejects_hardlink(tmp_path):
    dest = tmp_path / "stage"
    lock = tmp_path / ".stage.recovery.lock"
    lock.touch(mode=0o600)
    os.link(lock, tmp_path / "other")
    with pytest.raises(ValueError, match="Unsafe recovery lock"):
        recovery.stage("a", "b", "c", dest)
