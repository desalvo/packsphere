"""Failed exclusive writes cannot strand partial backups or remove existing ones."""

import pytest
from packsphere import backups
from packsphere.config import Settings

NAME = "packsphere-db-20261019T000000Z-aaaaaaaaaaaa.dump"


def settings(tmp_path):
    return Settings(
        database_url=f"sqlite:///{tmp_path / 'db.sqlite'}", storage_root=str(tmp_path / "store"), jwt_secret="s" * 48
    )


def test_partial_copy_is_removed_and_retry_succeeds(tmp_path, monkeypatch):
    config = settings(tmp_path)
    source = tmp_path / "source"
    source.write_bytes(b"valid new content")
    real_copy = backups.shutil.copyfileobj

    def interrupted(inp, out):
        out.write(b"partial")
        raise OSError("disk full")

    monkeypatch.setattr(backups.shutil, "copyfileobj", interrupted)
    with pytest.raises(OSError, match="disk full"):
        backups.write_file(config, source, NAME)
    target = backups.backup_root(config) / NAME
    assert not target.exists()
    monkeypatch.setattr(backups.shutil, "copyfileobj", real_copy)
    backups.write_file(config, source, NAME)
    assert target.read_bytes() == b"valid new content"


def test_exclusive_write_does_not_delete_preexisting_file(tmp_path, monkeypatch):
    config = settings(tmp_path)
    source = tmp_path / "source"
    source.write_bytes(b"new")
    target = backups.backup_root(config) / NAME
    target.parent.mkdir(parents=True)
    target.write_bytes(b"old")
    with pytest.raises(FileExistsError):
        backups.write_file(config, source, NAME)
    assert target.read_bytes() == b"old"


def test_failed_copy_preserves_replacement_inode(tmp_path, monkeypatch):
    config = settings(tmp_path)
    source = tmp_path / "source"
    source.write_bytes(b"new")
    target = backups.backup_root(config) / NAME

    def replaced(inp, out):
        out.write(b"partial")
        assert not target.exists()
        target.write_bytes(b"concurrent replacement")
        raise OSError("failed after replacement")

    monkeypatch.setattr(backups.shutil, "copyfileobj", replaced)
    with pytest.raises(OSError):
        backups.write_file(config, source, NAME)
    assert target.read_bytes() == b"concurrent replacement"
