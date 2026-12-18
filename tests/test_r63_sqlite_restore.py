import sqlite3
import pytest
from packsphere.config import Settings
from packsphere.db import Base, make_engine, session_factory
from packsphere.backups import create_backup, backup_root
from packsphere.backup_restore import inspect_backup, restore_sqlite_to_new_file


def test_offline_restore_verified_and_no_overwrite(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'db.sqlite3'}", storage_root=str(tmp_path / "store"), jwt_secret="q" * 48
    )
    engine = make_engine(settings)
    Base.metadata.create_all(engine)
    factory = session_factory(engine)
    ident = create_backup(settings, factory)
    info = inspect_backup(settings, factory, ident)
    assert info["integrity"] == "ok" and info["tables"] > 0
    restored = tmp_path / "recovery.sqlite3"
    assert restore_sqlite_to_new_file(settings, factory, ident, restored)["restored"]
    connection = sqlite3.connect(restored)
    assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    connection.close()
    with pytest.raises(FileExistsError):
        restore_sqlite_to_new_file(settings, factory, ident, restored)


def test_restore_rejects_corrupted_backup(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'db.sqlite3'}", storage_root=str(tmp_path / "store"), jwt_secret="q" * 48
    )
    engine = make_engine(settings)
    Base.metadata.create_all(engine)
    factory = session_factory(engine)
    ident = create_backup(settings, factory)
    info = inspect_backup(settings, factory, ident)
    (backup_root(settings) / info["filename"]).write_bytes(b"tampered")
    with pytest.raises(ValueError, match="SHA-256"):
        restore_sqlite_to_new_file(settings, factory, ident, tmp_path / "recovery.sqlite3")
    assert not (tmp_path / "recovery.sqlite3").exists()
