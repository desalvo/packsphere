import hashlib
import pytest
from packsphere.backup_integrity import inspect, main as integrity_main
from packsphere.backup_inventory import inventory, main as inventory_main
from packsphere.mirror_audit import audit_all, main as mirror_main
from packsphere.mirror import MirrorError


def test_mirror_fleet_scan_limit(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    with pytest.raises(MirrorError, match="limit"):
        audit_all(tmp_path, max_mirrors=1)
    with pytest.raises(ValueError):
        audit_all(tmp_path, max_mirrors=0)
    with pytest.raises(MirrorError):
        mirror_main(["--root", str(tmp_path), "--max-mirrors", "1"])


def test_backup_integrity_and_mismatch(tmp_path):
    p = tmp_path / "db.dump"
    p.write_bytes(b"backup")
    digest = hashlib.sha256(b"backup").hexdigest()
    assert inspect(p, digest)["sha256"] == digest
    assert integrity_main([str(p), "--sha256", digest]) == 0
    assert integrity_main([str(p), "--sha256", "0" * 64]) == 1
    p.write_bytes(b"changed")
    assert integrity_main([str(p), "--sha256", digest]) == 1


def test_backup_integrity_rejects_symlink_special_and_empty(tmp_path):
    p = tmp_path / "real"
    p.write_bytes(b"data")
    link = tmp_path / "link"
    link.symlink_to(p)
    assert integrity_main([str(link)]) == 1
    empty = tmp_path / "empty"
    empty.touch()
    assert integrity_main([str(empty)]) == 1
    folder = tmp_path / "folder"
    folder.mkdir()
    assert integrity_main([str(folder)]) == 1


def test_backup_inventory_count_and_limit(tmp_path):
    p = tmp_path / "packsphere-db-20261015T120000Z-0123456789ab.dump"
    p.write_bytes(b"123")
    assert inventory(tmp_path)["total_bytes"] == 3
    assert inventory_main(["--root", str(tmp_path)]) == 0
    with pytest.raises(ValueError):
        inventory(tmp_path, max_files=0)
    link = tmp_path / "packsphere-db-20261015T120001Z-0123456789ab.dump"
    link.symlink_to(p)
    assert inventory_main(["--root", str(tmp_path)]) == 1
