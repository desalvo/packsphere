"""Read-only verification must coordinate with the recovery writer."""

import fcntl
import os
from unittest.mock import patch
import pytest
from packsphere import recovery_run


def _lock(tmp_path):
    path = tmp_path / ".stage.recovery.lock"
    path.write_bytes(b"")
    path.chmod(0o600)
    return path


def test_read_only_verifier_never_creates_missing_lock(tmp_path):
    stage = tmp_path / "stage"
    stage.mkdir()
    with pytest.raises(ValueError, match="Missing recovery destination lock"):
        recovery_run.verify_staged("a", "b", "c", stage)
    assert not list(tmp_path.glob("*.lock"))


def test_verifier_rejects_writer_lock(tmp_path):
    stage = tmp_path / "stage"
    stage.mkdir()
    fd = os.open(_lock(tmp_path), os.O_RDWR)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(ValueError, match="currently being modified"):
            recovery_run.verify_staged("a", "b", "c", stage)
    finally:
        os.close(fd)


def test_verifier_rejects_unsafe_hardlinked_lock(tmp_path):
    stage = tmp_path / "stage"
    stage.mkdir()
    lock = _lock(tmp_path)
    os.link(lock, tmp_path / "alias")
    with pytest.raises(ValueError, match="Unsafe recovery lock"):
        recovery_run.verify_staged("a", "b", "c", stage)


def test_verifier_rechecks_lock_identity_after_work(tmp_path):
    stage = tmp_path / "stage"
    stage.mkdir()
    lock = _lock(tmp_path)

    def replace(*args, **kwargs):
        lock.unlink()
        lock.write_bytes(b"")
        return {"verified": True}

    with patch.object(recovery_run, "_verify_staged_unlocked", side_effect=replace):
        with pytest.raises(ValueError, match="replaced"):
            recovery_run.verify_staged("a", "b", "c", stage)


def test_verifier_passes_authentication_options_under_lock(tmp_path):
    stage = tmp_path / "stage"
    stage.mkdir()
    _lock(tmp_path)
    with patch.object(recovery_run, "_verify_staged_unlocked", return_value={"verified": True}) as check:
        result = recovery_run.verify_staged("a", "b", "c", stage, hmac_key_file="key", require_authentication=True)
    assert result["verified"]
    assert check.call_args.kwargs["require_authentication"] is True
    assert check.call_args.kwargs["hmac_key_file"] == "key"
