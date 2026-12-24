"""Publication of a real authenticated recovery set, including the reader side."""

import secrets
import sqlite3

import pytest

from packsphere import coordinated_capture, recovery_set


class EmptyBucket:
    def list_objects_v2(self, **kwargs):
        return {"Contents": [], "IsTruncated": False}


def protected_key(path):
    path.write_bytes(secrets.token_bytes(64))
    path.chmod(0o600)
    return path


def capture(tmp_path, observe):
    db = tmp_path / "db.sqlite3"
    db_conn = sqlite3.connect(db)
    db_conn.execute("CREATE TABLE inventory (id integer primary key)")
    db_conn.close()
    files = tmp_path / "files"
    files.mkdir()
    (files / "payload").write_bytes(b"stored")
    return coordinated_capture.capture(
        db,
        files,
        EmptyBucket(),
        "bucket",
        tmp_path / "snapshot",
        freeze_assertion=observe,
        expected_freeze_token=41,
        capture_bucket_configuration=False,
        verify_local_sources=True,
        attestation_hmac_key_file=protected_key(tmp_path / "key"),
    )


def admit(tmp_path):
    root = tmp_path / "snapshot"
    return recovery_set.verify(
        root / "recovery-set.json",
        root / "database-posix.bundle",
        root / "s3-objects",
        hmac_key_file=tmp_path / "key",
        require_authentication=True,
    )


def test_staged_evidence_is_verified_before_readers_can_admit_it(tmp_path):
    root = tmp_path / "snapshot"
    refused = 0

    def observe():
        nonlocal refused
        if (root / "recovery-set.json").exists() and (root / ".capture-incomplete").exists():
            with pytest.raises(recovery_set.RecoverySetError, match="incomplete"):
                admit(tmp_path)
            refused += 1
        return 41

    assert capture(tmp_path, observe)["complete"]
    assert refused > 0
    assert admit(tmp_path)["verified"]
    protected_key(tmp_path / "key")
    with pytest.raises(recovery_set.RecoverySetError, match="authentication failed"):
        admit(tmp_path)


def test_lost_generation_while_certifying_never_publishes(tmp_path):
    root = tmp_path / "snapshot"

    def stale():
        return 42 if (root / "recovery-set.json").exists() else 41

    with pytest.raises(coordinated_capture.CaptureError, match="freeze"):
        capture(tmp_path, stale)
    assert (root / ".capture-incomplete").exists()
    assert not (root / "recovery-set.json").exists()


def test_reader_rechecks_marker_after_verification(tmp_path, monkeypatch):
    assert capture(tmp_path, lambda: 41)["complete"]
    check = recovery_set._verify_contents

    def concurrent_revocation(*args, **kwargs):
        verified = check(*args, **kwargs)
        (tmp_path / "snapshot" / ".capture-incomplete").symlink_to(tmp_path / "missing")
        return verified

    monkeypatch.setattr(recovery_set, "_verify_contents", concurrent_revocation)
    with pytest.raises(recovery_set.RecoverySetError, match="incomplete"):
        admit(tmp_path)
