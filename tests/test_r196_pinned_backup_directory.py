import os
from pathlib import Path
import pytest
import packsphere.backup_inventory as mod

NAME = "packsphere-db-20260101T120000Z-aaaaaaaaaaaa.dump"


def test_pinned_inventory_stable(tmp_path):
    root = tmp_path / "backup"
    root.mkdir()
    (root / NAME).write_bytes(b"contents")
    result = mod.inventory(root, hash_files=True)
    assert result["count"] == 1 and len(result["files"][0]["sha256"]) == 64


def test_directory_symlink_rejected(tmp_path):
    root = tmp_path / "real"
    root.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(root, target_is_directory=True)
    with pytest.raises(OSError):
        mod.inventory(alias)


def test_swapped_root_detected(tmp_path, monkeypatch):
    root = tmp_path / "backups"
    root.mkdir()
    (root / NAME).write_bytes(b"original")
    other = tmp_path / "other"
    other.mkdir()
    (other / NAME).write_bytes(b"changed")
    original_listdir = mod.os.listdir

    def swap(fd):
        result = original_listdir(fd)
        root.rename(tmp_path / "old")
        other.rename(root)
        return result

    monkeypatch.setattr(mod.os, "listdir", swap)
    with pytest.raises(ValueError, match="changed|replaced"):
        mod.inventory(root, hash_files=True)


def test_metadata_only_rejects_symlink(tmp_path):
    root = tmp_path / "backups"
    root.mkdir()
    external = tmp_path / "secret"
    external.write_bytes(b"secret")
    (root / NAME).symlink_to(external)
    with pytest.raises(ValueError):
        mod.inventory(root, hash_files=False)
