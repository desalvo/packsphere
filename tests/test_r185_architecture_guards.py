import hashlib
import hmac
import json
from pathlib import Path
from unittest.mock import patch
import pytest
from packsphere import recovery_set
from packsphere.mirror_fencing import mirror_lock_key


def test_distinct_publication_lock_identity():
    assert mirror_lock_key("primary") != mirror_lock_key("publication:primary")


def test_authenticated_recovery_set_roundtrip(tmp_path):
    key = tmp_path / "key"
    key.write_bytes(b"k" * 32)
    key.chmod(0o600)
    bundle = tmp_path / "bundle.zip"
    bundle.write_bytes(b"bundle")
    export = tmp_path / "export"
    export.mkdir()
    attestation = tmp_path / "attest.json"
    with (
        patch("packsphere.offline_bundle.verify", return_value={"ok": True}),
        patch.object(recovery_set, "_scan_s3", return_value={"objects": 0, "total_bytes": 0, "manifest_sha256": "x"}),
    ):
        recovery_set.create(bundle, export, attestation, writers_stopped=True, hmac_key_file=key)
        assert recovery_set.verify(attestation, bundle, export, hmac_key_file=key, require_authentication=True)[
            "verified"
        ]
        forged = json.loads(attestation.read_text())
        forged["s3"]["objects"] = 1
        attestation.write_text(json.dumps(forged))
        with pytest.raises(recovery_set.RecoverySetError, match="authentication"):
            recovery_set.verify(attestation, bundle, export, hmac_key_file=key)


def test_unsigned_attestation_rejected_in_strict_mode(tmp_path):
    a = tmp_path / "attestation"
    a.write_text(json.dumps({"format": recovery_set.FORMAT, "writers_stopped_acknowledged": True}))
    key = tmp_path / "key"
    key.write_bytes(b"z" * 32)
    key.chmod(0o600)
    with pytest.raises(recovery_set.RecoverySetError, match="authentication"):
        recovery_set.verify(a, tmp_path / "bundle", tmp_path / "export", hmac_key_file=key, require_authentication=True)


def test_queue_row_lock_present():
    from inspect import getsource
    from packsphere.jobqueue import renew, finish, recover_expired

    assert ".with_for_update()" in getsource(renew)
    assert ".with_for_update()" in getsource(finish)
    assert "skip_locked=True" in getsource(recover_expired)
