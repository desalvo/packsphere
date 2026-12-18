"""Tests for standalone OCI recovery without an HTTP server."""

import os
import time
import uuid
import pytest
from packsphere.oci_maintenance import sweep


def _part(root, tenant="1", repo="demo", *, age=90000, content=b"abc"):
    folder = root / "oci" / tenant / repo / "uploads"
    folder.mkdir(parents=True, exist_ok=True)
    part = folder / (str(uuid.uuid4()) + ".part")
    part.write_bytes(content)
    timestamp = time.time() - age
    os.utime(part, (timestamp, timestamp))
    return part


def test_preview_and_delete_across_repositories(tmp_path):
    a = _part(tmp_path, "1", "one")
    b = _part(tmp_path, "2", "two", content=b"testing")
    before = sweep(tmp_path)
    assert before["eligible"] == 2 and before["eligible_bytes"] == 10
    assert before["deleted"] == 0 and a.exists()
    after = sweep(tmp_path, dry_run=False)
    assert after["deleted"] == 2 and after["reclaimed_bytes"] == 10
    assert not a.exists() and not b.exists()


def test_active_sessions_preserved(tmp_path):
    active = _part(tmp_path, age=1)
    assert sweep(tmp_path, dry_run=False)["deleted"] == 0
    assert active.exists()


def test_symlinked_repository_is_ignored(tmp_path):
    external = tmp_path / "external"
    external.mkdir()
    _part(external)
    home = tmp_path / "oci" / "1"
    home.mkdir(parents=True)
    (home / "evil").symlink_to(external / "oci" / "1" / "demo", target_is_directory=True)
    assert sweep(tmp_path, dry_run=False)["deleted"] == 0


def test_bounded_sweep(tmp_path):
    for _ in range(4):
        _part(tmp_path)
    report = sweep(tmp_path, limit=2, dry_run=False)
    assert report["scanned"] == 2 and report["limit_reached"]
    assert report["deleted"] == 2


def test_symlinked_lock_blocks_deletion(tmp_path):
    part = _part(tmp_path)
    lock = part.with_suffix(".lock")
    lock.symlink_to(part)
    report = sweep(tmp_path, dry_run=False)
    assert report["errors"] == 1 and part.exists()


@pytest.mark.parametrize("limit", [0, -1, 100001])
def test_invalid_limits(tmp_path, limit):
    with pytest.raises(ValueError):
        sweep(tmp_path, limit=limit)


def test_empty_storage(tmp_path):
    assert sweep(tmp_path)["scanned"] == 0
