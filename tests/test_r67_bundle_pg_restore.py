from unittest.mock import Mock
import pytest
from packsphere.offline_bundle import restore_postgres_bundle


def test_refuses_source_destination_without_touching_files(tmp_path):
    dest = tmp_path / "new"
    with pytest.raises(ValueError, match="source database"):
        restore_postgres_bundle(
            tmp_path / "unused.tar", dest, "postgresql://u:pw@host/main", source_url="postgresql://u@host/main"
        )
    assert not dest.exists()


def test_refuses_non_postgres_and_existing_destination(tmp_path):
    with pytest.raises(ValueError, match="PostgreSQL"):
        restore_postgres_bundle(
            tmp_path / "unused.tar", tmp_path / "target", "sqlite:///target.db", source_url="postgresql://u@host/main"
        )
    target = tmp_path / "existing"
    target.mkdir()
    with pytest.raises(FileExistsError):
        restore_postgres_bundle(
            tmp_path / "unused.tar", target, "postgresql://u@host/restore", source_url="postgresql://u@host/main"
        )


def test_refuses_missing_pg_restore(tmp_path, monkeypatch):
    monkeypatch.setattr("packsphere.offline_bundle.shutil.which", lambda _: None)
    with pytest.raises(RuntimeError, match="pg_restore"):
        restore_postgres_bundle(
            tmp_path / "unused.tar",
            tmp_path / "target",
            "postgresql://u@host/restore",
            source_url="postgresql://u@host/main",
        )
