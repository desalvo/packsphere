"""r198: catalog consumers share strict validation and disallow archive aliases."""

import hashlib
import json
import os
import pytest
from packsphere.backup_catalog_auth import sign
from packsphere.backup_integrity import inspect, main
from packsphere.backup_inventory import inventory, verify_inventory

NAME = "packsphere-db-20260101T120000Z-aaaaaaaaaaaa.dump"


def setup(tmp_path):
    root = tmp_path / "backups"
    root.mkdir()
    archive = root / NAME
    archive.write_bytes(b"valid archive")
    key = tmp_path / "key"
    key.write_bytes(os.urandom(32))
    return root, archive, key


@pytest.mark.parametrize(
    "mutation",
    [
        lambda x: x["files"].append(dict(x["files"][0])),
        lambda x: x["files"][0].update(extra="ignored"),
        lambda x: x["files"][0].update(sha256="Z" * 64),
        lambda x: x["files"][0].update(bytes=True),
        lambda x: x["files"][0].update(name="../archive"),
        lambda x: x.update(count=True),
        lambda x: x.update(total_bytes=0),
        lambda x: x.update(unexpected="field"),
    ],
)
def test_inventory_rejects_invalid_signed_catalog(tmp_path, mutation):
    root, _, key = setup(tmp_path)
    payload = inventory(root, hash_files=True)
    mutation(payload)
    with pytest.raises(ValueError):
        verify_inventory(root, sign(payload, key), key_file=key)


@pytest.mark.parametrize(
    "mutation",
    [
        lambda x: x["files"].append(dict(x["files"][0])),
        lambda x: x["files"][0].update(extra="ignored"),
        lambda x: x["files"][0].update(name="../archive"),
        lambda x: x["files"][0].update(sha256="f" * 63),
        lambda x: x["files"][0].update(bytes=True),
    ],
)
def test_single_archive_rejects_malformed_authenticated_catalog(tmp_path, mutation, capsys):
    root, archive, key = setup(tmp_path)
    payload = inventory(root, hash_files=True)
    mutation(payload)
    catalog = tmp_path / "catalog.json"
    catalog.write_text(json.dumps(sign(payload, key)))
    assert main([str(archive), "--catalog", str(catalog), "--catalog-key-file", str(key)]) == 1


def test_integrity_rejects_hardlinked_archive(tmp_path):
    root, archive, _ = setup(tmp_path)
    os.link(archive, root / "alias")
    with pytest.raises(ValueError):
        inspect(archive)


def test_integrity_positive_authenticated_round_trip(tmp_path, capsys):
    root, archive, key = setup(tmp_path)
    catalog = tmp_path / "catalog.json"
    catalog.write_text(json.dumps(sign(inventory(root, hash_files=True), key)))
    assert main([str(archive), "--catalog", str(catalog), "--catalog-key-file", str(key)]) == 0
