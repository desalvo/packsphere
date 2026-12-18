import os
import pytest
from packsphere import recovery_set
from test_recovery_set_r95 import setup


def test_signed_or_unsigned_extra_attestation_fields_rejected(tmp_path):
    import json

    bundle, export, _ = setup(tmp_path)
    attestation = tmp_path / "attestation.json"
    recovery_set.create(bundle, export, attestation, writers_stopped=True)
    data = json.loads(attestation.read_text())
    data["unexpected"] = "ignored-before"
    attestation.write_text(json.dumps(data))
    with pytest.raises(recovery_set.RecoverySetError, match="Unexpected"):
        recovery_set.verify(attestation, bundle, export)


def test_attestation_hardlink_refused(tmp_path):
    bundle, export, _ = setup(tmp_path)
    attestation = tmp_path / "attestation.json"
    recovery_set.create(bundle, export, attestation, writers_stopped=True)
    os.link(attestation, tmp_path / "alias")
    with pytest.raises(recovery_set.RecoverySetError):
        recovery_set.verify(attestation, bundle, export)


def test_pinned_reader_rejects_symlink_and_hardlink(tmp_path):
    path = tmp_path / "source"
    path.write_bytes(b"hello")
    (tmp_path / "link").symlink_to(path)
    with pytest.raises(OSError):
        recovery_set._sha(tmp_path / "link")
    os.link(path, tmp_path / "hardlink")
    with pytest.raises(recovery_set.RecoverySetError):
        recovery_set._sha(path)


def test_pinned_reader_enforces_max_size(tmp_path):
    path = tmp_path / "oversize"
    path.write_bytes(b"a" * 30)
    with pytest.raises(recovery_set.RecoverySetError, match="size limit"):
        recovery_set._read_pinned(path, maximum=10)
