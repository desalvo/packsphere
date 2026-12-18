import json
import os
from pathlib import Path
from unittest.mock import patch
import pytest
from packsphere import recovery_run

CERT = {"bundle_sha256": "abc", "s3_objects": 0}


def create_checkpoint(root):
    root.mkdir()
    recovery_run._save_checkpoint(root, CERT, postgres_imported=False)
    return root / recovery_run.CHECKPOINT


def test_checkpoint_roundtrip(tmp_path):
    root = tmp_path / "staged"
    create_checkpoint(root)
    with patch.object(recovery_run.offline_bundle, "inspect_staged_restore"):
        assert recovery_run._verify_checkpoint(root, CERT)["database_imported"] is False


def test_checkpoint_rejects_hardlink(tmp_path):
    root = tmp_path / "staged"
    file = create_checkpoint(root)
    os.link(file, tmp_path / "alias")
    with pytest.raises(ValueError, match="unsafe"):
        recovery_run._verify_checkpoint(root, CERT)


def test_checkpoint_rejects_symlink(tmp_path):
    root = tmp_path / "staged"
    file = create_checkpoint(root)
    file.rename(tmp_path / "real")
    file.symlink_to(tmp_path / "real")
    with pytest.raises((ValueError, OSError)):
        recovery_run._verify_checkpoint(root, CERT)


def test_checkpoint_rejects_extra_fields(tmp_path):
    root = tmp_path / "staged"
    file = create_checkpoint(root)
    record = json.loads(file.read_text())
    record["unexpected"] = True
    file.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="does not match"):
        recovery_run._verify_checkpoint(root, CERT)


def test_checkpoint_rejects_oversize(tmp_path):
    root = tmp_path / "staged"
    file = create_checkpoint(root)
    file.write_bytes(b"x" * 1048577)
    with pytest.raises(ValueError, match="unsafe"):
        recovery_run._verify_checkpoint(root, CERT)


def test_inventory_rejects_hardlinked_payload(tmp_path):
    root = tmp_path / "staged"
    root.mkdir()
    (root / "payload").write_bytes(b"valid")
    os.link(root / "payload", tmp_path / "alias")
    with pytest.raises(ValueError, match="Unsafe staged file"):
        recovery_run._files_inventory(root)


def test_inventory_rejects_symlink_payload(tmp_path):
    root = tmp_path / "staged"
    root.mkdir()
    (tmp_path / "outside").write_bytes(b"not staged")
    (root / "payload").symlink_to(tmp_path / "outside")
    with pytest.raises(OSError):
        recovery_run._files_inventory(root)


def test_inventory_uses_descriptor_and_verifies_digest(tmp_path):
    import hashlib

    root = tmp_path / "staged"
    root.mkdir()
    (root / "payload").write_bytes(b"correct content")
    assert recovery_run._files_inventory(root)["payload"] == {
        "size": 15,
        "sha256": hashlib.sha256(b"correct content").hexdigest(),
    }
