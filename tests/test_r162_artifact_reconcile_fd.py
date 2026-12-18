import hashlib
import os
from pathlib import Path
from unittest.mock import patch
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, Artifact, Tenant, User
from packsphere.artifact_reconcile import inspect_tenant, _inspect_object


def test_fd_inspection_rejects_symlinks_and_special_objects(tmp_path):
    folder = tmp_path / "objects"
    folder.mkdir()
    (folder / "data").write_bytes(b"correct")
    (folder / "link").symlink_to("data")
    os.mkfifo(folder / "fifo")
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    try:
        with pytest.raises(OSError):
            _inspect_object(fd, "link", verify_hash=True)
        with pytest.raises(ValueError):
            _inspect_object(fd, "fifo", verify_hash=True)
        assert _inspect_object(fd, "data", verify_hash=True) == (7, hashlib.sha256(b"correct").hexdigest())
    finally:
        os.close(fd)


def test_detects_concurrent_entry_swap(tmp_path):
    import packsphere.artifact_reconcile as m

    folder = tmp_path / "objects"
    folder.mkdir()
    (folder / "object").write_bytes(b"original")
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    real_stat = m.os.stat
    swapped = False

    def stat_swap(path, *args, **kwargs):
        nonlocal swapped
        if path == "object" and "dir_fd" in kwargs and not swapped:
            swapped = True
            (folder / "object").rename(folder / "old")
            (folder / "object").write_bytes(b"changed")
        return real_stat(path, *args, **kwargs)

    try:
        with patch.object(m.os, "stat", side_effect=stat_swap):
            with pytest.raises(ValueError, match="pathname changed"):
                m._inspect_object(fd, "object", verify_hash=True)
    finally:
        os.close(fd)


def test_tenant_directory_symlink_never_scanned(tmp_path):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(User(id=1, username="admin", password_hash="x"))
        db.add(Tenant(id=1, slug="tenant", owner_id=1))
        db.commit()
        other = tmp_path / "elsewhere"
        other.mkdir()
        (tmp_path / "1").symlink_to(other, target_is_directory=True)
        report = inspect_tenant(db, tmp_path, 1)
        assert not report["healthy"]
        assert report["issues"][0]["type"] == "unsafe_tenant_directory"
