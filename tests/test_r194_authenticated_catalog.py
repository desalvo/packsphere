import hashlib
import json
import os
from pathlib import Path
import pytest
from packsphere.backup_catalog_auth import sign, verify, load, main
from packsphere.backup_integrity import main as integrity_main


def setup(tmp_path):
    secret = tmp_path / "key"
    secret.write_bytes(os.urandom(32))
    archive = tmp_path / "database.dump"
    archive.write_bytes(b"database image")
    catalog = {
        "count": 1,
        "files": [
            {
                "name": archive.name,
                "bytes": archive.stat().st_size,
                "sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
            }
        ],
    }
    return secret, archive, catalog


def test_signed_catalog_verified_by_backup_integrity(tmp_path, capsys):
    secret, archive, data = setup(tmp_path)
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(sign(data, secret)))
    assert integrity_main([str(archive), "--catalog", str(path), "--catalog-key-file", str(secret)]) == 0
    assert json.loads(capsys.readouterr().out)["valid"]


def test_modified_catalog_fails_closed(tmp_path):
    secret, archive, data = setup(tmp_path)
    signed = sign(data, secret)
    signed["files"][0]["sha256"] = "0" * 64
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(signed))
    assert integrity_main([str(archive), "--catalog", str(path), "--catalog-key-file", str(secret)]) == 1


def test_unsigned_catalog_rejected_when_required(tmp_path):
    secret, archive, data = setup(tmp_path)
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(data))
    assert integrity_main([str(archive), "--catalog", str(path), "--catalog-key-file", str(secret)]) == 1


def test_wrong_secret_fails(tmp_path):
    secret, archive, data = setup(tmp_path)
    another = tmp_path / "other"
    another.write_bytes(os.urandom(32))
    with pytest.raises(ValueError):
        verify(sign(data, secret), another)


def test_symlink_secret_and_catalog_rejected(tmp_path):
    secret, archive, data = setup(tmp_path)
    link = tmp_path / "link"
    link.symlink_to(secret)
    with pytest.raises(OSError):
        sign(data, link)
    path = tmp_path / "cat"
    path.write_text(json.dumps(data))
    catlink = tmp_path / "catlink"
    catlink.symlink_to(path)
    with pytest.raises(OSError):
        load(catlink)


def test_cli_sign_verify(tmp_path, capsys):
    secret, archive, data = setup(tmp_path)
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(data))
    assert main([str(path), "--key-file", str(secret), "--sign"]) == 0
    signed = json.loads(capsys.readouterr().out)
    path.write_text(json.dumps(signed))
    assert main([str(path), "--key-file", str(secret), "--verify"]) == 0


def test_catalog_key_requires_catalog(tmp_path):
    secret, archive, _ = setup(tmp_path)
    assert integrity_main([str(archive), "--catalog-key-file", str(secret)]) == 1
