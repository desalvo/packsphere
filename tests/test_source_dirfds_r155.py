import os
from pathlib import Path
import pytest
from packsphere.source_consistency import inventory, SourceConsistencyError


def test_nested_regular_files_and_stable_inventory(tmp_path):
    db = tmp_path / "db"
    db.write_bytes(b"database")
    root = tmp_path / "artifacts"
    (root / "nested").mkdir(parents=True)
    (root / "nested" / "artifact").write_bytes(b"hello")
    items = inventory(db, root)
    assert [r[0] for r in items] == ["ARTIFACT/nested/artifact", "DATABASE"]
    assert items == inventory(db, root)


def test_directory_symlink_refused(tmp_path):
    db = tmp_path / "db"
    db.write_bytes(b"db")
    root = tmp_path / "r"
    root.mkdir()
    (root / "link").symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(SourceConsistencyError):
        inventory(db, root)


def test_fifo_refused_without_blocking(tmp_path):
    db = tmp_path / "db"
    db.write_bytes(b"db")
    root = tmp_path / "r"
    root.mkdir()
    os.mkfifo(root / "pipe")
    with pytest.raises(SourceConsistencyError):
        inventory(db, root)


def test_total_file_limit_includes_database(tmp_path):
    db = tmp_path / "db"
    db.write_bytes(b"db")
    root = tmp_path / "r"
    root.mkdir()
    (root / "a").write_bytes(b"a")
    with pytest.raises(SourceConsistencyError):
        inventory(db, root, max_files=1)


def test_byte_limit_and_invalid_limits(tmp_path):
    db = tmp_path / "db"
    db.write_bytes(b"abc")
    root = tmp_path / "r"
    root.mkdir()
    with pytest.raises(SourceConsistencyError):
        inventory(db, root, max_bytes=2)
    with pytest.raises(SourceConsistencyError):
        inventory(db, root, max_files=0)
