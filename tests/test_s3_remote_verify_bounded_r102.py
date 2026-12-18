import hashlib
import pytest
from packsphere.s3_recovery import RecoveryError, _verify_remote_object

PAYLOAD = b"verified s3 bytes"
KEY = "tenants/1/blobs/sha256/" + hashlib.sha256(PAYLOAD).hexdigest()[:2] + "/" + hashlib.sha256(PAYLOAD).hexdigest()
ROW = {"key": KEY, "size": len(PAYLOAD), "sha256": hashlib.sha256(PAYLOAD).hexdigest()}


class Remote:
    def __init__(self, payload):
        self.payload = payload

    def download_fileobj(self, bucket, key, out):
        assert bucket == "test" and key == KEY
        out.write(self.payload)


def test_exact_remote_object_is_valid():
    _verify_remote_object(Remote(PAYLOAD), "test", ROW)


def test_oversized_remote_object_rejected_while_downloading():
    with pytest.raises(RecoveryError, match="exceeded declared"):
        _verify_remote_object(Remote(PAYLOAD + b"extra"), "test", ROW)


def test_short_remote_object_rejected_before_hashing():
    with pytest.raises(RecoveryError, match="size differs"):
        _verify_remote_object(Remote(PAYLOAD[:-1]), "test", ROW)


def test_modified_remote_object_rejected_by_digest():
    with pytest.raises(RecoveryError, match="differs from verified"):
        _verify_remote_object(Remote(b"X" + PAYLOAD[1:]), "test", ROW)
