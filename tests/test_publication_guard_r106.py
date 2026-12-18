"""r106: refuse to build on top of an uncertain mirror publication."""

from contextlib import contextmanager
import pytest
from packsphere.mirror import MirrorError, run_mirror
from packsphere.mirror_reconcile import reconcile_state

ENTRY = {"name": "guard", "protocol": "https", "url": "https://example.test/repo", "retain_snapshots": 2}


def _download(monkeypatch):
    import packsphere.mirror as mirror

    def fake(entry, stage, budget, **kwargs):
        (stage / "package").write_bytes(b"ok")
        return 2

    monkeypatch.setattr(mirror, "_download_http", fake)


def test_lost_lease_blocks_subsequent_writers_until_offline_reconciliation(tmp_path, monkeypatch):
    _download(monkeypatch)

    @contextmanager
    def lost_after_swap():
        yield
        raise RuntimeError("lease lost")

    with pytest.raises(RuntimeError, match="lease lost"):
        run_mirror(ENTRY, tmp_path, publication_barrier=lost_after_swap)
    current = (tmp_path / "guard" / "CURRENT").read_text()
    with pytest.raises(MirrorError, match="reconciliation"):
        run_mirror(ENTRY, tmp_path)
    assert (tmp_path / "guard" / "CURRENT").read_text() == current
    result = reconcile_state(tmp_path, "guard", writers_stopped=True)
    assert result["state_reconciled"] is True
    assert run_mirror(ENTRY, tmp_path)["status"] == "ok"


def test_missing_state_with_existing_current_blocks_publish(tmp_path, monkeypatch):
    _download(monkeypatch)
    run_mirror(ENTRY, tmp_path)
    (tmp_path / "guard" / "state.json").unlink()
    with pytest.raises(MirrorError, match="reconciliation"):
        run_mirror(ENTRY, tmp_path)


def test_unmatched_state_pointer_blocks_publish(tmp_path, monkeypatch):
    _download(monkeypatch)
    run_mirror(ENTRY, tmp_path)
    state = tmp_path / "guard" / "state.json"
    data = state.read_text().replace("snapshot-", "different-")
    state.write_text(data)
    with pytest.raises(MirrorError, match="reconciliation"):
        run_mirror(ENTRY, tmp_path)


def test_normal_sequential_publishes_are_permitted(tmp_path, monkeypatch):
    _download(monkeypatch)
    assert run_mirror(ENTRY, tmp_path)["status"] == "ok"
    assert run_mirror(ENTRY, tmp_path)["status"] == "ok"
