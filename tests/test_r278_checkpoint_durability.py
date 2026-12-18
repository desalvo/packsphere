import os
from pathlib import Path
from unittest.mock import patch

import pytest

from packsphere import recovery_run

CERT = {'bundle_sha256': 'abc', 's3_objects': 0}


def test_checkpoint_directory_sync_failure_retracts_checkpoint(tmp_path):
    real_fsync = os.fsync
    calls = 0

    def broken_fsync(fd):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError('directory sync refused')
        return real_fsync(fd)

    with patch.object(recovery_run.os, 'fsync', side_effect=broken_fsync):
        with pytest.raises(OSError, match='directory sync refused'):
            recovery_run._save_checkpoint(tmp_path, CERT, postgres_imported=False)
    assert not (tmp_path / recovery_run.CHECKPOINT).exists()
    assert not list(tmp_path.glob('.recovery-*'))
    recovery_run._save_checkpoint(tmp_path, CERT, postgres_imported=False)
    assert (tmp_path / recovery_run.CHECKPOINT).exists()


def test_checkpoint_does_not_overwrite_existing_checkpoint(tmp_path):
    checkpoint = tmp_path / recovery_run.CHECKPOINT
    checkpoint.write_text('existing')
    with pytest.raises(FileExistsError):
        recovery_run._save_checkpoint(tmp_path, CERT, postgres_imported=False)
    assert checkpoint.read_text() == 'existing'
    assert not list(tmp_path.glob('.recovery-*'))
