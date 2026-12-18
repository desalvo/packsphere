import json
import os
import sqlite3
from pathlib import Path
import pytest
from packsphere.offline_bundle import create, verify, restore, decrypt_staged_secrets


def fixture(tmp_path):
    db = tmp_path / "db.sqlite3"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE demo(value TEXT)")
    storage = tmp_path / "storage"
    storage.mkdir()
    (storage / "blob").write_bytes(b"example")
    secrets = tmp_path / "secrets.json"
    secrets.write_text(json.dumps({"JWT_SECRET": "ultra-private-jwt-value", "DB_PASSWORD": "very-private-password"}))
    secrets.chmod(0o600)
    passfile = tmp_path / "passfile"
    passfile.write_text("long and strong recovery passphrase")
    passfile.chmod(0o600)
    return db, storage, secrets, passfile


def test_secret_bundle_encrypt_restore_decrypt(tmp_path):
    db, storage, secrets, pw = fixture(tmp_path)
    bundle = tmp_path / "bundle.tar"
    create(db, storage, bundle, quiesced=True, secrets=secrets, secrets_passphrase_file=pw)
    assert verify(bundle)["verified"]
    raw = bundle.read_bytes()
    assert b"ultra-private-jwt-value" not in raw
    assert b"very-private-password" not in raw
    restored = tmp_path / "restored"
    result = restore(bundle, restored)
    assert result["encrypted_secrets_staged"]
    assert (restored / "secrets.enc").exists()
    assert not (restored / "secrets.json").exists()
    destination = tmp_path / "recovered.json"
    decrypt_staged_secrets(restored, pw, destination)
    assert json.loads(destination.read_text())["JWT_SECRET"] == "ultra-private-jwt-value"
    assert destination.stat().st_mode & 0o777 == 0o600
    with pytest.raises(FileExistsError):
        decrypt_staged_secrets(restored, pw, destination)


def test_wrong_password_rejected(tmp_path):
    db, storage, secrets, pw = fixture(tmp_path)
    bundle = tmp_path / "bundle.tar"
    create(db, storage, bundle, quiesced=True, secrets=secrets, secrets_passphrase_file=pw)
    restore(bundle, tmp_path / "restored")
    pw.write_text("completely different passphrase")
    with pytest.raises(ValueError):
        decrypt_staged_secrets(tmp_path / "restored", pw, tmp_path / "output.json")
    assert not (tmp_path / "output.json").exists()


def test_unsafe_secret_inputs_rejected(tmp_path):
    db, storage, secrets, pw = fixture(tmp_path)
    secrets.chmod(0o644)
    with pytest.raises(ValueError):
        create(db, storage, tmp_path / "a.tar", quiesced=True, secrets=secrets, secrets_passphrase_file=pw)
    secrets.chmod(0o600)
    pw.chmod(0o644)
    with pytest.raises(ValueError):
        create(db, storage, tmp_path / "b.tar", quiesced=True, secrets=secrets, secrets_passphrase_file=pw)
    with pytest.raises(ValueError):
        create(db, storage, tmp_path / "c.tar", quiesced=True, secrets=secrets)
