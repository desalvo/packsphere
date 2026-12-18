"""Local recovery serialization guards."""

import fcntl
import os
from pathlib import Path
from unittest.mock import patch

import pytest

from packsphere import recovery_run


def test_recovery_stage_serializes_and_keeps_lock(tmp_path):
    destination = tmp_path / "stage"
    with patch.object(recovery_run, "_stage_unlocked", return_value={"ok": True}) as delegate:
        assert recovery_run.stage("a", "b", "c", destination) == {"ok": True}
        assert recovery_run.stage("a", "b", "c", destination) == {"ok": True}
        assert delegate.call_count == 2
    lock = tmp_path / ".stage.recovery.lock"
    assert lock.is_file()
    assert lock.stat().st_mode & 0o077 == 0


def test_recovery_lock_rejects_parallel_attempt(tmp_path):
    path = tmp_path / ".stage.recovery.lock"
    fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(ValueError, match="already owns"):
            recovery_run.stage("a", "b", "c", tmp_path / "stage")
    finally:
        os.close(fd)


def test_recovery_rejects_link_lock(tmp_path):
    (tmp_path / "target").write_text("keep")
    (tmp_path / ".stage.recovery.lock").symlink_to(tmp_path / "target")
    with pytest.raises(OSError):
        recovery_run.stage("a", "b", "c", tmp_path / "stage")


def test_recovery_rejects_world_readable_lock(tmp_path):
    lock = tmp_path / ".stage.recovery.lock"
    lock.touch(mode=0o644)
    os.chmod(lock, 0o644)
    with pytest.raises(ValueError, match="Unsafe recovery lock"):
        recovery_run.stage("a", "b", "c", tmp_path / "stage")
