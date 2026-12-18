import hashlib
import pytest
from packsphere.s3_recovery import RecoveryError, _verify_remote_object, _StreamingDigestWriter

DATA = b"f" * (1024 * 128)
ENTRY = {"key": "test", "size": len(DATA), "sha256": hashlib.sha256(DATA).hexdigest()}


class Remote:
    def __init__(self, payload):
        self.payload = payload

    def download_fileobj(self, bucket, key, output):
        for i in range(0, len(self.payload), 4096):
            output.write(self.payload[i : i + 4096])


def test_streaming_verification_accepts_chunked_file():
    _verify_remote_object(Remote(DATA), "b", ENTRY)


def test_streaming_verification_rejects_overlong_file_before_acceptance():
    with pytest.raises(RecoveryError, match="exceeded"):
        _verify_remote_object(Remote(DATA + b"bad"), "b", ENTRY)


def test_streaming_verification_rejects_short_file():
    with pytest.raises(RecoveryError, match="size differs"):
        _verify_remote_object(Remote(DATA[:-1]), "b", ENTRY)


def test_streaming_verification_rejects_corrupt_digest():
    with pytest.raises(RecoveryError, match="differs from verified"):
        _verify_remote_object(Remote(b"x" + DATA[1:]), "b", ENTRY)


def test_streaming_digest_rejects_bad_lengths_and_data():
    with pytest.raises(RecoveryError):
        _StreamingDigestWriter(True)
    with pytest.raises(RecoveryError):
        _StreamingDigestWriter(-1)
    with pytest.raises(RecoveryError):
        _StreamingDigestWriter(4).write("not bytes")
