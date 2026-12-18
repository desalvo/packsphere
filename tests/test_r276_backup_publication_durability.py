"""Publication after write must fail closed when POSIX directory fsync fails."""
import os
import pytest
from packsphere import backups
from packsphere.config import Settings

NAME = 'packsphere-db-20261019T000000Z-cccccccccccc.dump'


def setup(tmp_path):
    settings = Settings(database_url=f'sqlite:///{tmp_path / "db.sqlite"}',
                        storage_root=str(tmp_path / 'store'), jwt_secret='s' * 48)
    source = tmp_path / 'source'
    source.write_bytes(b'valid backup')
    return settings, source, backups.backup_root(settings) / NAME


def test_directory_sync_failure_revokes_own_publication(tmp_path, monkeypatch):
    settings, source, target = setup(tmp_path)
    real_fsync = backups.os.fsync
    calls = []

    def fail_directory(fd):
        if os.fstat(fd).st_mode & 0o170000 == 0o040000:
            calls.append('directory')
            raise OSError('directory fsync failed')
        return real_fsync(fd)

    monkeypatch.setattr(backups.os, 'fsync', fail_directory)
    with pytest.raises(OSError, match='directory fsync failed'):
        backups.write_file(settings, source, NAME)
    assert calls
    assert not target.exists()
    assert not list(target.parent.glob('.packsphere-stage-*'))
    monkeypatch.setattr(backups.os, 'fsync', real_fsync)
    backups.write_file(settings, source, NAME)
    assert target.read_bytes() == b'valid backup'


def test_failed_sync_does_not_remove_concurrent_replacement(tmp_path, monkeypatch):
    settings, source, target = setup(tmp_path)
    original_fsync = backups.os.fsync
    def replace_at_directory_sync(fd):
        if os.fstat(fd).st_mode & 0o170000 == 0o040000:
            target.unlink()
            target.write_bytes(b'another writer')
            raise OSError('sync failed')
        return original_fsync(fd)
    monkeypatch.setattr(backups.os, 'fsync', replace_at_directory_sync)
    with pytest.raises(OSError, match='sync failed'):
        backups.write_file(settings, source, NAME)
    assert target.read_bytes() == b'another writer'
    assert not list(target.parent.glob('.packsphere-stage-*'))
