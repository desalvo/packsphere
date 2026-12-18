"""Recovery lock must remain bound to its path for the full restore."""

from unittest.mock import patch
import pytest
from packsphere import recovery_run


def test_stage_rejects_lock_replacement_during_restore(tmp_path):
    dst = tmp_path / "staged"
    lock = tmp_path / ".staged.recovery.lock"

    def replace(*args, **kwargs):
        lock.unlink()
        lock.write_text("replacement")
        lock.chmod(0o600)
        return {"verified": True}

    with patch.object(recovery_run, "_stage_unlocked", side_effect=replace):
        with pytest.raises(ValueError, match="lock was replaced"):
            recovery_run.stage("a", "b", "c", dst)


def test_stage_rejects_lock_unlinked_during_restore(tmp_path):
    dst = tmp_path / "staged"
    lock = tmp_path / ".staged.recovery.lock"

    def unlink(*args, **kwargs):
        lock.unlink()
        return {"verified": True}

    with patch.object(recovery_run, "_stage_unlocked", side_effect=unlink):
        with pytest.raises(ValueError, match="lock disappeared"):
            recovery_run.stage("a", "b", "c", dst)


def test_stage_keeps_lock_and_result_on_success(tmp_path):
    dst = tmp_path / "staged"
    with patch.object(recovery_run, "_stage_unlocked", return_value={"verified": True}):
        assert recovery_run.stage("a", "b", "c", dst)["verified"] is True
    assert (tmp_path / ".staged.recovery.lock").is_file()
