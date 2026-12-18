import json
import sqlite3
import pytest
from packsphere.offline_bundle import create, restore, inspect_staged_restore, stage_configuration


def sample(tmp_path, *, config=True):
    db = tmp_path / "backup.sqlite3"
    with sqlite3.connect(db) as conn:
        conn.execute("create table t (x integer)")
    storage = tmp_path / "storage"
    storage.mkdir()
    (storage / "one").write_bytes(b"hello")
    settings = tmp_path / "safe.json"
    settings.write_text(json.dumps({"site_name": "Recovered PackSphere", "timezone": "Europe/Rome"}))
    bundle = tmp_path / "recovery.tar"
    create(db, storage, bundle, quiesced=True, configuration=settings if config else None)
    root = tmp_path / "restored"
    restore(bundle, root)
    return root


def test_restore_inspection_and_configuration_stage(tmp_path):
    root = sample(tmp_path)
    report = inspect_staged_restore(root)
    assert report["preflight_ok"] and report["artifacts"] == {"files": 1, "bytes": 5}
    assert report["configuration_keys"] == ["site_name", "timezone"]
    assert report["installation_activated"] is False
    destination = tmp_path / "settings-reviewed.json"
    assert stage_configuration(root, destination)["configuration_applied"] is False
    assert json.loads(destination.read_text())["site_name"] == "Recovered PackSphere"
    assert destination.stat().st_mode & 0o777 == 0o600
    with pytest.raises(FileExistsError):
        stage_configuration(root, destination)


def test_restore_inspection_missing_or_corrupted_database(tmp_path):
    root = sample(tmp_path)
    (root / "database.sqlite3").write_bytes(b"broken")
    with pytest.raises((ValueError, sqlite3.DatabaseError)):
        inspect_staged_restore(root)


def test_restore_inspection_rejects_symlink(tmp_path):
    root = sample(tmp_path)
    (root / "artifacts" / "one").unlink()
    (root / "artifacts" / "one").symlink_to(root / "database.sqlite3")
    with pytest.raises(ValueError):
        inspect_staged_restore(root)


def test_missing_config_cannot_stage(tmp_path):
    root = sample(tmp_path, config=False)
    assert inspect_staged_restore(root)["configuration_present"] is False
    with pytest.raises(FileNotFoundError):
        stage_configuration(root, tmp_path / "settings.json")
