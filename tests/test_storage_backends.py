"""Isolated local and S3-compatible object-storage contract tests."""

import hashlib
from pathlib import Path
from types import SimpleNamespace
import pytest
from packsphere.storage import PosixStore, S3Store, StorageError, object_key, make_store


def test_storage_namespaces_and_posix_integrity(tmp_path):
    source = tmp_path / "upload"
    source.write_bytes(b"hello data")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    store = PosixStore(tmp_path / "data")
    store.put(1, digest, source)
    with store.materialize(1, digest) as path:
        assert path.read_bytes() == b"hello data"
    with pytest.raises(StorageError):
        with store.materialize(2, digest):
            pass
    (tmp_path / "data" / "1" / digest).write_bytes(b"tampered")
    with pytest.raises(StorageError):
        with store.materialize(1, digest):
            pass


def test_reject_invalid_coordinates():
    for ident, digest in ((-1, "f" * 64), (1, "../bad"), (0, "f" * 64)):
        with pytest.raises(ValueError):
            object_key(ident, digest)


class FakeS3:
    def __init__(self):
        self.objects = {}

    def upload_fileobj(self, handle, bucket, key, ExtraArgs):
        self.objects[(bucket, key)] = handle.read()
        assert ExtraArgs["Metadata"]["sha256"] == key.split("/")[-1]

    def download_fileobj(self, bucket, key, handle):
        handle.write(self.objects[(bucket, key)])


def test_s3_roundtrip_and_tamper(tmp_path):
    fake = FakeS3()
    backend = S3Store("artifacts", client=fake)
    content = b"s3 ceph rgw object"
    source = tmp_path / "source"
    source.write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    backend.put(13, digest, source)
    with backend.materialize(13, digest) as file:
        assert file.read_bytes() == content
    fake.objects[("artifacts", object_key(13, digest))] = b"bad"
    with pytest.raises(StorageError, match="integrity"):
        with backend.materialize(13, digest):
            pass


def test_backend_selection(tmp_path):
    for mode in ("local", "nfs", "cephfs"):
        assert isinstance(make_store(SimpleNamespace(storage_backend=mode, storage_root=tmp_path)), PosixStore)
    with pytest.raises(ValueError):
        make_store(SimpleNamespace(storage_backend="other", storage_root=tmp_path))


def test_s3_put_rejects_incorrect_source_hash(tmp_path):
    source = tmp_path / "upload"
    source.write_bytes(b"corruption")
    store = S3Store("artifacts", client=FakeS3())
    with pytest.raises(StorageError, match="digest mismatch"):
        store.put(1, "a" * 64, source)
