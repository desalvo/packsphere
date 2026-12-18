import sqlite3
import pytest
from packsphere.offline_bundle import create, verify, restore


def test_offline_bundle_roundtrip(tmp_path):
    db = tmp_path / "db.sqlite3"
    conn = sqlite3.connect(db)
    conn.execute("create table example (id integer)")
    conn.commit()
    conn.close()
    storage = tmp_path / "storage"
    storage.mkdir()
    (storage / "tenant").mkdir()
    (storage / "tenant" / "x").write_bytes(b"payload")
    bundle = tmp_path / "backup.tar"
    with pytest.raises(ValueError):
        create(db, storage, bundle)
    create(db, storage, bundle, quiesced=True)
    assert verify(bundle)["verified"] is True
    report = restore(bundle, tmp_path / "recovered")
    assert report["database_imported"] is False
    assert (tmp_path / "recovered/artifacts/tenant/x").read_bytes() == b"payload"
    with pytest.raises(FileExistsError):
        restore(bundle, tmp_path / "recovered")


def test_reject_modified_archive(tmp_path):
    db = tmp_path / "db.sqlite3"
    c = sqlite3.connect(db)
    c.execute("create table t(x)")
    c.commit()
    c.close()
    storage = tmp_path / "data"
    storage.mkdir()
    (storage / "file").write_text("hello")
    bundle = tmp_path / "bundle.tar"
    create(db, storage, bundle, quiesced=True)
    data = bytearray(bundle.read_bytes())
    position = data.find(b"hello")
    assert position != -1
    data[position : position + 5] = b"wrong"
    bundle.write_bytes(data)
    with pytest.raises(ValueError):
        verify(bundle)
