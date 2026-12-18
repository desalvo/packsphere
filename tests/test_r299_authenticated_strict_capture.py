"""Strict recovery capture refuses unauthenticated or incomplete recovery sets."""

from unittest.mock import patch
import pytest
from packsphere import coordinated_capture as cc


def strict(tmp_path, **overrides):
    key = tmp_path / "key"
    if not key.exists():
        key.write_bytes(b"X" * 32)
        key.chmod(0o600)
    kwargs = dict(
        freeze_assertion=lambda: "epoch",
        expected_freeze_token="epoch",
        verify_local_sources=True,
        distributed_lock_engine=object(),
        distributed_lock_resource="tenant",
        require_strict_fencing=True,
        attestation_hmac_key_file=key,
    )
    kwargs.update(overrides)
    return cc.capture("db", "files", object(), "bucket", tmp_path / "capture", **kwargs)


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"attestation_hmac_key_file": None}, "HMAC key"),
        ({"capture_bucket_configuration": False}, "bucket configuration"),
        ({"attestation_hmac_key_file": "nonexistent"}, "protected attestation key"),
    ],
)
def test_missing_strict_recovery_evidence_fails_before_io(tmp_path, overrides, message):
    with patch.object(cc, "_capture_locked", side_effect=AssertionError("started")):
        with pytest.raises(cc.CaptureError, match=message):
            strict(tmp_path, **overrides)
    assert not (tmp_path / "capture").exists()


def test_insecure_key_fails_closed(tmp_path):
    key = tmp_path / "insecure"
    key.write_bytes(b"X" * 32)
    key.chmod(0o644)
    with pytest.raises(cc.CaptureError, match="protected attestation key"):
        strict(tmp_path, attestation_hmac_key_file=key)


def test_valid_strict_key_reaches_distributed_lock(tmp_path):
    with patch.object(cc, "distributed_mirror_lock", side_effect=RuntimeError("reached")):
        with pytest.raises(RuntimeError, match="reached"):
            strict(tmp_path)
