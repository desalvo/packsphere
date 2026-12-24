"""POSIX/S3 writes retain their shared recovery lock throughout mutation."""

import hashlib
from contextlib import contextmanager
from unittest.mock import patch
import pytest
from packsphere.storage import PosixStore, S3Store


def digest(data):
    return hashlib.sha256(data).hexdigest()


def test_posix_fence_spans_publication(tmp_path):
    source = tmp_path / "source"
    source.write_bytes(b"payload")
    state = {"active": False, "checks": 0}

    @contextmanager
    def lock(engine, resource):
        assert (engine, resource) == ("db", "global")
        state["active"] = True

        def check():
            assert state["active"]
            state["checks"] += 1

        try:
            yield check
        finally:
            state["active"] = False

    store = PosixStore(tmp_path / "objects", fencing_engine="db", fencing_resource="global")
    with (
        patch("packsphere.storage.coordinated_writer_lock", lock),
        patch("packsphere.storage.os.replace", wraps=__import__("os").replace) as replace,
    ):
        target = store.put(1, digest(b"payload"), source)
        assert replace.call_count == 1
    assert target.read_bytes() == b"payload"
    assert not state["active"] and state["checks"] == 2


def test_s3_fence_spans_upload(tmp_path):
    source = tmp_path / "source"
    source.write_bytes(b"payload")
    state = {"active": False, "checks": 0}

    @contextmanager
    def lock(engine, resource):
        state["active"] = True

        def check():
            assert state["active"]
            state["checks"] += 1

        try:
            yield check
        finally:
            state["active"] = False

    class Client:
        def upload_fileobj(self, stream, bucket, key, ExtraArgs):
            assert state["active"]
            assert stream.read() == b"payload"

    store = S3Store("bucket", client=Client(), fencing_engine="db", fencing_resource="global")
    with patch("packsphere.storage.coordinated_writer_lock", lock):
        store.put(1, digest(b"payload"), source)
    assert not state["active"] and state["checks"] == 2


@pytest.mark.parametrize("cls", [PosixStore, S3Store])
def test_partial_fencing_configuration_refused(cls, tmp_path):
    with pytest.raises(ValueError, match="together"):
        cls(tmp_path if cls is PosixStore else "bucket", fencing_engine="db")


def test_posix_refuses_write_when_capture_busy(tmp_path):
    source = tmp_path / "source"
    source.write_bytes(b"payload")

    @contextmanager
    def busy(engine, resource):
        raise RuntimeError("capture busy")
        yield

    store = PosixStore(tmp_path / "objects", fencing_engine="db", fencing_resource="global")
    with patch("packsphere.storage.coordinated_writer_lock", busy):
        with pytest.raises(RuntimeError, match="capture busy"):
            store.put(1, digest(b"payload"), source)
    assert source.exists()
