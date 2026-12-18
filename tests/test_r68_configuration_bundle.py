import json
import sqlite3
import pytest
from packsphere.offline_bundle import create, verify, restore


def fixture_files(tmp_path):
    db = tmp_path / "db.sqlite3"
    with sqlite3.connect(db) as con:
        con.execute("CREATE TABLE sample (id integer)")
    storage = tmp_path / "storage"
    storage.mkdir()
    (storage / "blob").write_bytes(b"data")
    return db, storage


def test_configuration_roundtrip(tmp_path):
    db, storage = fixture_files(tmp_path)
    cfg = tmp_path / "settings.json"
    cfg.write_text(json.dumps({"site_name": "Example", "timezone": "Europe/Rome", "max_upload_mib": 500}))
    bundle = tmp_path / "bundle.tar"
    assert create(db, storage, bundle, quiesced=True, configuration=cfg)["configuration_included"]
    assert verify(bundle)["files"]["configuration"] > 0
    report = restore(bundle, tmp_path / "restore")
    assert report["configuration_staged"]
    assert json.loads((tmp_path / "restore/configuration.json").read_text())["site_name"] == "Example"
    assert (tmp_path / "restore/artifacts/blob").read_bytes() == b"data"


@pytest.mark.parametrize(
    "values",
    [
        {"password": "secret"},
        {"database_url": "postgres://secret"},
        {"site_name": {"nested": "value"}},
        {},
        {"site_name": "a" * 5000},
    ],
)
def test_reject_unsafe_configuration(tmp_path, values):
    db, storage = fixture_files(tmp_path)
    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps(values))
    with pytest.raises(ValueError):
        create(db, storage, tmp_path / "bundle.tar", quiesced=True, configuration=cfg)
    assert not (tmp_path / "bundle.tar").exists()


def test_default_bundle_still_works(tmp_path):
    db, storage = fixture_files(tmp_path)
    bundle = tmp_path / "bundle.tar"
    create(db, storage, bundle, quiesced=True)
    assert verify(bundle)["verified"]
    assert not restore(bundle, tmp_path / "restore")["configuration_staged"]
