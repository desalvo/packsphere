import fcntl
import os
import time
from pathlib import Path

import pytest

from packsphere.oci_maintenance import sweep_staging


def test_staging_dry_run_and_purge(tmp_path):
    store = tmp_path / "oci" / "1" / "demo" / "blobs" / "sha256"
    store.mkdir(parents=True)
    orphan = store / ".upload-abcd"
    orphan.write_bytes(b"abandoned")
    os.utime(orphan, (time.time() - 90000, time.time() - 90000))
    assert sweep_staging(tmp_path)["eligible"] == 1
    assert orphan.exists()
    report = sweep_staging(tmp_path, dry_run=False)
    assert report["deleted"] == 1 and report["reclaimed_bytes"] == len(b"abandoned")
    assert not orphan.exists()


def test_staging_leaves_published_recent_and_symlink(tmp_path):
    store = tmp_path / "oci" / "1" / "demo" / "blobs" / "sha256"
    store.mkdir(parents=True)
    published = store / ("a" * 64)
    published.write_bytes(b"valid")
    recent = store / ".upload-fresh"
    recent.write_bytes(b"in flight")
    link = store / ".upload-link"
    link.symlink_to(published)
    assert sweep_staging(tmp_path, dry_run=False)["deleted"] == 0
    assert published.read_bytes() == b"valid"
    assert recent.exists() and link.is_symlink()


def test_staging_respects_lock_and_budget(tmp_path):
    store = tmp_path / "oci" / "1" / "demo" / "blobs" / "sha256"
    store.mkdir(parents=True)
    orphan = store / ".upload-lock"
    orphan.write_bytes(b"123456789")
    old = time.time() - 90000
    os.utime(orphan, (old, old))
    assert sweep_staging(tmp_path, dry_run=False, max_reclaim_bytes=4)["skipped_budget"] == 1
    with orphan.open("rb") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        assert sweep_staging(tmp_path, dry_run=False)["busy"] == 1
    assert sweep_staging(tmp_path, dry_run=False)["deleted"] == 1


@pytest.mark.parametrize(
    "options",
    [
        {"limit": 0},
        {"max_age_seconds": 0},
        {"tenant_id": True},
        {"max_reclaim_bytes": 0},
        {"repository": "../wrong"},
        {"now": float("nan")},
    ],
)
def test_staging_invalid_arguments(tmp_path, options):
    with pytest.raises(ValueError):
        sweep_staging(tmp_path, **options)
