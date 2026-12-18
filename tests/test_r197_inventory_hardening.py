"""Adversarial offline backup-catalog and inode alias regressions."""

import os
import pytest
from packsphere.backup_catalog_auth import sign
from packsphere.backup_inventory import inventory, verify_inventory
from packsphere.backup_integrity import main as integrity_main

NAME = "packsphere-db-20260101T120000Z-aaaaaaaaaaaa.dump"


def ready(tmp_path):
    root = tmp_path / "backup"
    root.mkdir()
    (root / NAME).write_bytes(b"backup payload")
    key = tmp_path / "key"
    key.write_bytes(os.urandom(32))
    return root, key


@pytest.mark.parametrize(
    "mutation",
    [
        lambda row: row.update(bytes=True),
        lambda row: row.update(sha256="0" * 64 + "a"),
        lambda row: row.update(sha256="Z" * 64),
        lambda row: row.update(name="../evil"),
        lambda row: row.update(extra="unexpected"),
        lambda row: row.pop("sha256"),
    ],
)
def test_authenticated_but_malformed_entries_rejected(tmp_path, mutation):
    root, key = ready(tmp_path)
    payload = inventory(root, hash_files=True)
    mutation(payload["files"][0])
    with pytest.raises(ValueError):
        verify_inventory(root, sign(payload, key), key_file=key)


def test_hardlinked_backup_rejected_even_in_metadata_only_mode(tmp_path):
    root, _ = ready(tmp_path)
    os.link(root / NAME, root / "packsphere-db-20260102T120000Z-bbbbbbbbbbbb.dump")
    with pytest.raises(ValueError, match="Hardlinked"):
        inventory(root, hash_files=False)


def test_integrity_refuses_bool_size_in_signed_catalog(tmp_path, capsys):
    import json

    root, key = ready(tmp_path)
    payload = inventory(root, hash_files=True)
    payload["files"][0]["bytes"] = True
    catalog = tmp_path / "catalog.json"
    catalog.write_text(json.dumps(sign(payload, key)))
    assert integrity_main([str(root / NAME), "--catalog", str(catalog), "--catalog-key-file", str(key)]) == 1
