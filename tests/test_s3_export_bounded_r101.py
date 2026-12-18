import hashlib
import pytest
from packsphere.s3_recovery import export_s3, verify_export, RecoveryError


def k(data):
    digest = hashlib.sha256(data).hexdigest()
    return "tenants/1/blobs/sha256/" + digest[:2] + "/" + digest


class Fake:
    def __init__(self, listing, download):
        self.listing = listing
        self.download = download

    def list_objects_v2(self, **kwargs):
        return {"Contents": [{"Key": key, "Size": size} for key, size in self.listing.items()], "IsTruncated": False}

    def download_fileobj(self, bucket, key, writer):
        writer.write(self.download[key])


def test_declared_small_download_rejected_during_write(tmp_path):
    payload = b"abcd"
    root = tmp_path / "out"
    with pytest.raises(RecoveryError, match="exceeded"):
        export_s3(Fake({k(payload): 2}, {k(payload): payload}), "b", root)
    with pytest.raises(RecoveryError, match="Incomplete"):
        verify_export(root)


def test_declared_large_download_rejected(tmp_path):
    payload = b"abcd"
    root = tmp_path / "out"
    with pytest.raises(RecoveryError, match="shorter"):
        export_s3(Fake({k(payload): 7}, {k(payload): payload}), "b", root)
    with pytest.raises(RecoveryError):
        verify_export(root)


def test_valid_download_is_committed(tmp_path):
    payload = b"abcd"
    root = tmp_path / "out"
    export_s3(Fake({k(payload): len(payload)}, {k(payload): payload}), "b", root)
    assert verify_export(root)["objects"] == 1
    assert not (root / ".INCOMPLETE").exists()


def test_marker_blocks_partial_restore(tmp_path):
    payload = b"abcd"
    root = tmp_path / "out"
    export_s3(Fake({k(payload): 4}, {k(payload): payload}), "b", root)
    (root / ".INCOMPLETE").write_text("interrupted")
    with pytest.raises(RecoveryError, match="Incomplete"):
        verify_export(root)
