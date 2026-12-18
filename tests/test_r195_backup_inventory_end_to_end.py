import json, os
from pathlib import Path
import pytest
from packsphere.backup_inventory import main, inventory, verify_inventory
from packsphere.backup_catalog_auth import sign, load


def setup(tmp_path):
    root = tmp_path / "backups"
    root.mkdir()
    (root / "packsphere-db-20260101T120000Z-aaaaaaaaaaaa.dump").write_bytes(b"hello")
    key = tmp_path / "key"
    key.write_bytes(os.urandom(32))
    return root, key


def test_signed_round_trip(tmp_path, capsys):
    root, key = setup(tmp_path)
    assert main(["--root", str(root), "--sign-key-file", str(key)]) == 0
    signed = json.loads(capsys.readouterr().out)
    assert signed["authentication"]["algorithm"] == "HMAC-SHA256"
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(signed))
    assert main(["--root", str(root), "--verify-catalog", str(path), "--catalog-key-file", str(key)]) == 0
    assert json.loads(capsys.readouterr().out)["valid"]


def test_modified_archive_rejected(tmp_path):
    root, key = setup(tmp_path)
    signed = sign(inventory(root, hash_files=True), key)
    next(root.iterdir()).write_bytes(b"other")
    with pytest.raises(ValueError):
        verify_inventory(root, signed, key_file=key)


def test_missing_and_extra_rejected(tmp_path):
    root, key = setup(tmp_path)
    signed = sign(inventory(root, hash_files=True), key)
    old = next(root.iterdir())
    old.unlink()
    with pytest.raises(ValueError):
        verify_inventory(root, signed, key_file=key)
    old.write_bytes(b"hello")
    (root / "packsphere-db-20260102T120000Z-bbbbbbbbbbbb.dump").write_bytes(b"new")
    with pytest.raises(ValueError):
        verify_inventory(root, signed, key_file=key)


def test_tampered_catalog_and_wrong_key(tmp_path):
    root, key = setup(tmp_path)
    signed = sign(inventory(root, hash_files=True), key)
    signed["files"][0]["bytes"] += 1
    with pytest.raises(ValueError):
        verify_inventory(root, signed, key_file=key)
    signed = sign(inventory(root, hash_files=True), key)
    wrong = tmp_path / "wrong"
    wrong.write_bytes(os.urandom(32))
    with pytest.raises(ValueError):
        verify_inventory(root, signed, key_file=wrong)


def test_duplicate_json_keys_fail(tmp_path):
    p = tmp_path / "catalog"
    p.write_text('{"files":[],"files":[]}')
    with pytest.raises(ValueError, match="Duplicate"):
        load(p)


def test_symlink_and_empty_rejected(tmp_path):
    root, key = setup(tmp_path)
    archive = next(root.iterdir())
    archive.unlink()
    archive.symlink_to(key)
    with pytest.raises(ValueError):
        inventory(root, hash_files=True)
    archive.unlink()
    archive.touch()
    with pytest.raises(ValueError):
        inventory(root, hash_files=True)
