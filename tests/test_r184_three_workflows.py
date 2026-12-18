import hashlib
import json
from packsphere.backup_inventory import inventory, main as inventory_main
from packsphere.backup_integrity import main as verify_main
from packsphere.mirror_audit import main as mirror_main

NAME = "packsphere-db-20261015T120000Z-0123456789ab.dump"


def test_catalog_hash_and_verified_backup(tmp_path, capsys):
    archive = tmp_path / NAME
    archive.write_bytes(b"backup-test")
    data = inventory(tmp_path, hash_files=True)
    assert data["files"][0]["sha256"] == hashlib.sha256(b"backup-test").hexdigest()
    catalog = tmp_path / "catalog.json"
    catalog.write_text(json.dumps(data))
    assert verify_main([str(archive), "--catalog", str(catalog)]) == 0
    archive.write_bytes(b"changed")
    assert verify_main([str(archive), "--catalog", str(catalog)]) == 1


def test_catalog_rejects_symlink_duplicate_missing(tmp_path):
    archive = tmp_path / NAME
    archive.write_bytes(b"x")
    entry = {"name": NAME, "bytes": 1, "sha256": hashlib.sha256(b"x").hexdigest()}
    catalog = tmp_path / "catalog.json"
    catalog.write_text(json.dumps({"files": [entry, entry]}))
    assert verify_main([str(archive), "--catalog", str(catalog)]) == 1
    catalog.write_text(json.dumps({"files": []}))
    assert verify_main([str(archive), "--catalog", str(catalog)]) == 1
    link = tmp_path / "alias.json"
    link.symlink_to(catalog)
    assert verify_main([str(archive), "--catalog", str(link)]) == 1


def test_inventory_cli_hash(tmp_path, capsys):
    (tmp_path / NAME).write_bytes(b"data")
    assert inventory_main(["--root", str(tmp_path), "--hash-files"]) == 0
    assert json.loads(capsys.readouterr().out)["files"][0]["sha256"] == hashlib.sha256(b"data").hexdigest()


def test_mirror_audit_json_failure(tmp_path, capsys):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    assert mirror_main(["--root", str(tmp_path), "--max-mirrors", "1", "--json-errors"]) == 3
    assert json.loads(capsys.readouterr().out)["valid"] is False
