import json
from pathlib import Path
import pytest
from packsphere.mirror import MirrorError, snapshot_inventory
from packsphere.mirror_reconcile import inspect_mirror, reconcile_state


def ready(tmp_path):
    home = tmp_path / "demo"
    snap = home / ("snapshot-" + "a" * 32)
    snap.mkdir(parents=True)
    (snap / "dists").mkdir()
    (snap / "dists" / "Release").write_bytes(b"archive metadata")
    (home / "CURRENT").write_text(snap.name + "\n")
    (home / ("inventory-" + "a" * 32 + ".json")).write_text(json.dumps(snapshot_inventory(snap)))
    return home, snap


def test_detect_and_reconcile(tmp_path):
    home, snap = ready(tmp_path)
    assert inspect_mirror(tmp_path, "demo")["reconciliation_required"]
    with pytest.raises(MirrorError):
        reconcile_state(tmp_path, "demo")
    report = reconcile_state(tmp_path, "demo", writers_stopped=True)
    assert report["state_reconciled"]
    assert not inspect_mirror(tmp_path, "demo")["reconciliation_required"]
    assert json.loads((home / "state.json").read_text())["requires_queue_review"]
    assert (home / "CURRENT").read_text().strip() == snap.name


def test_reject_modified_content(tmp_path):
    home, snap = ready(tmp_path)
    (snap / "dists" / "Release").write_bytes(b"tampered")
    with pytest.raises(MirrorError):
        reconcile_state(tmp_path, "demo", writers_stopped=True)
    assert not (home / "state.json").exists()


def test_reject_current_symlink(tmp_path):
    home, snap = ready(tmp_path)
    (home / "CURRENT").unlink()
    (home / "CURRENT").symlink_to(snap)
    with pytest.raises(MirrorError):
        inspect_mirror(tmp_path, "demo")


def test_reject_state_symlink(tmp_path):
    home, snap = ready(tmp_path)
    (home / "state.json").symlink_to(home / "CURRENT")
    with pytest.raises(MirrorError):
        reconcile_state(tmp_path, "demo", writers_stopped=True)


def test_idempotent(tmp_path):
    home, snap = ready(tmp_path)
    reconcile_state(tmp_path, "demo", writers_stopped=True)
    assert reconcile_state(tmp_path, "demo", writers_stopped=True)["state_reconciled"] is False
