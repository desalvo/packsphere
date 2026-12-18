import sqlite3
import pytest
from packsphere import offline_bundle


def _bundle(tmp_path):
    db = tmp_path / "database.sqlite3"
    with sqlite3.connect(db) as connection:
        connection.execute("CREATE TABLE sample (n INTEGER)")
    storage = tmp_path / "objects"
    storage.mkdir()
    (storage / "blob").write_bytes(b"content")
    archive = tmp_path / "offline.tar"
    offline_bundle.create(db, storage, archive, quiesced=True)
    return archive


def test_publish_only_complete_restore(tmp_path):
    bundle = _bundle(tmp_path)
    target = tmp_path / "ready"
    report = offline_bundle.restore(bundle, target)
    assert report["staged"] and (target / "artifacts" / "blob").read_bytes() == b"content"
    assert (target / "database.sqlite3").exists()
    with pytest.raises(FileExistsError):
        offline_bundle.restore(bundle, target)


def test_failed_extraction_does_not_expose_target(tmp_path, monkeypatch):
    bundle = _bundle(tmp_path)
    target = tmp_path / "ready"

    def fail(*args, **kwargs):
        raise RuntimeError("interrupted artifact restore")

    monkeypatch.setattr(offline_bundle, "restore_snapshot", fail)
    with pytest.raises(RuntimeError):
        offline_bundle.restore(bundle, target)
    assert not target.exists()


def test_publication_race_no_overwrite(tmp_path, monkeypatch):
    bundle = _bundle(tmp_path)
    target = tmp_path / "ready"
    original = offline_bundle._publish_staged_directory

    def racing(source, destination):
        destination.mkdir()
        (destination / "owner").write_text("other worker")
        return original(source, destination)

    monkeypatch.setattr(offline_bundle, "_publish_staged_directory", racing)
    with pytest.raises(FileExistsError):
        offline_bundle.restore(bundle, target)
    assert (target / "owner").read_text() == "other worker"
