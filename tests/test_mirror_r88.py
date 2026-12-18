"""Failed publication cleans only unpublished files and preserves last known good state."""

import pytest
from packsphere.mirror import MirrorError, run_mirror
from test_mirror import server  # fixture


def test_expired_lease_cleans_unpublished_snapshot(tmp_path, server):
    entry = {"name": "lease", "protocol": "http", "url": server}
    run_mirror(entry, tmp_path)
    directory = tmp_path / "lease"
    before = (directory / "CURRENT").read_text()
    snapshots = sorted(p.name for p in directory.glob("snapshot-*"))
    with pytest.raises(MirrorError, match="lease expired"):
        run_mirror(entry, tmp_path, pre_publish=lambda: False)
    assert (directory / "CURRENT").read_text() == before
    assert sorted(p.name for p in directory.glob("snapshot-*")) == snapshots


def test_barrier_denial_cleans_staged_inventory(tmp_path, server):
    entry = {"name": "denied", "protocol": "http", "url": server}
    run_mirror(entry, tmp_path)
    directory = tmp_path / "denied"
    before = (directory / "CURRENT").read_text()
    snapshots = sorted(p.name for p in directory.glob("snapshot-*"))
    inventories = sorted(p.name for p in directory.glob("inventory-*.json"))
    from contextlib import contextmanager

    @contextmanager
    def denied():
        raise RuntimeError("lease revoked")
        yield

    with pytest.raises(RuntimeError, match="lease revoked"):
        run_mirror(entry, tmp_path, publication_barrier=denied)
    assert (directory / "CURRENT").read_text() == before
    assert sorted(p.name for p in directory.glob("snapshot-*")) == snapshots
    assert sorted(p.name for p in directory.glob("inventory-*.json")) == inventories
