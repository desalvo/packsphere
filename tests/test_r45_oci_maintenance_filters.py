"""Operational controls for scoped and byte-bounded OCI cleanup."""

import os
import time
import uuid
import pytest
from packsphere.oci_maintenance import sweep


def part(root, tenant="1", repo="demo", content=b"old"):
    directory = root / "oci" / tenant / repo / "uploads"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{uuid.uuid4()}.part"
    path.write_bytes(content)
    old = time.time() - 90000
    os.utime(path, (old, old))
    return path


def test_scoped_tenant_and_repository(tmp_path):
    selected = part(tmp_path, "2", "chosen")
    other_repo = part(tmp_path, "2", "other")
    other_tenant = part(tmp_path, "3", "chosen")
    result = sweep(tmp_path, tenant_id=2, repository="chosen", dry_run=False)
    assert result["deleted"] == 1
    assert result["tenant_filter"] == 2
    assert result["repository_filter"] == "chosen"
    assert not selected.exists() and other_repo.exists() and other_tenant.exists()


def test_budget_skips_large_candidate_but_can_process_small_one(tmp_path):
    large = part(tmp_path, content=b"1234567890")
    small = part(tmp_path, content=b"a")
    result = sweep(tmp_path, max_reclaim_bytes=1, dry_run=False)
    assert result["deleted"] == 1 and result["bytes_limit_reached"]
    assert result["skipped_budget"] == 1
    assert large.exists() != small.exists()


def test_dry_run_preserves_files_with_budget(tmp_path):
    file = part(tmp_path, content=b"one")
    result = sweep(tmp_path, max_reclaim_bytes=3)
    assert result["eligible_bytes"] == 3 and result["deleted"] == 0 and file.exists()


@pytest.mark.parametrize(
    "options",
    [
        {"tenant_id": 0},
        {"tenant_id": True},
        {"tenant_id": "1"},
        {"repository": "../oops"},
        {"repository": ""},
        {"max_reclaim_bytes": 0},
        {"max_reclaim_bytes": True},
        {"max_reclaim_bytes": 1024**4 + 1},
        {"dry_run": "false"},
        {"now": float("nan")},
        {"now": float("inf")},
    ],
)
def test_invalid_scopes_and_budgets(tmp_path, options):
    with pytest.raises(ValueError):
        sweep(tmp_path, **options)
