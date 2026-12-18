"""POSIX backup files are staged and atomically published."""

import pytest
from packsphere import backups
from packsphere.config import Settings

NAME = "packsphere-db-20261019T000000Z-bbbbbbbbbbbb.dump"


def config(tmp_path):
    return Settings(
        database_url=f"sqlite:///{tmp_path / 'db.sqlite'}", storage_root=str(tmp_path / "store"), jwt_secret="s" * 48
    )


def test_not_visible_during_copy(tmp_path, monkeypatch):
    settings = config(tmp_path)
    source = tmp_path / "source"
    source.write_bytes(b"complete content")
    target = backups.backup_root(settings) / NAME
    original = backups.shutil.copyfileobj

    def inspect(inp, out):
        out.write(b"incomplete")
        out.flush()
        assert not target.exists(), "partial backup must never be published"
        out.write(b" content")

    monkeypatch.setattr(backups.shutil, "copyfileobj", inspect)
    backups.write_file(settings, source, NAME)
    assert target.read_bytes() == b"incomplete content"
    assert not list(target.parent.glob(".packsphere-stage-*"))


def test_competing_writer_cannot_be_overwritten(tmp_path, monkeypatch):
    settings = config(tmp_path)
    source = tmp_path / "source"
    source.write_bytes(b"new")
    target = backups.backup_root(settings) / NAME

    def racing(inp, out):
        target.write_bytes(b"winner")
        out.write(b"loser")

    monkeypatch.setattr(backups.shutil, "copyfileobj", racing)
    with pytest.raises(FileExistsError):
        backups.write_file(settings, source, NAME)
    assert target.read_bytes() == b"winner"
    assert not list(target.parent.glob(".packsphere-stage-*"))


def test_failure_does_not_leave_partial_files(tmp_path, monkeypatch):
    settings = config(tmp_path)
    source = tmp_path / "source"
    source.write_bytes(b"new")
    target = backups.backup_root(settings) / NAME

    def fail(inp, out):
        out.write(b"partial")
        raise OSError("simulated I/O failure")

    monkeypatch.setattr(backups.shutil, "copyfileobj", fail)
    with pytest.raises(OSError, match="simulated"):
        backups.write_file(settings, source, NAME)
    assert not target.exists()
    assert not list(target.parent.glob(".packsphere-stage-*"))
