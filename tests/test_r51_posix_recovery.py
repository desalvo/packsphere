"""Crash-safe OCI resumable write primitives and public resumable workflow."""

import hashlib
import os

from packsphere.oci import rollback_partial_upload, durable_directory_sync
from test_core import auth, client  # noqa: F401


def test_rollback_restores_acknowledged_offset(tmp_path):
    partial = tmp_path / "upload.part"
    partial.write_bytes(b"acknowledged-unacknowledged")
    rollback_partial_upload(partial, len(b"acknowledged"))
    assert partial.read_bytes() == b"acknowledged"
    rollback_partial_upload(partial, len(b"acknowledged"))
    assert partial.read_bytes() == b"acknowledged"


def test_directory_sync_calls_fsync_and_closes_descriptor(tmp_path, monkeypatch):
    calls = []
    real_fsync, real_close = os.fsync, os.close

    def traced_fsync(fd):
        calls.append("fsync")
        real_fsync(fd)

    def traced_close(fd):
        calls.append("close")
        real_close(fd)

    monkeypatch.setattr(os, "fsync", traced_fsync)
    monkeypatch.setattr(os, "close", traced_close)
    durable_directory_sync(tmp_path)
    assert calls == ["fsync", "close"]


def test_invalid_patch_preserves_offset_for_successful_resume(client):
    admin = auth(client)
    assert client.post("/api/tenants", headers=admin, json={"slug": "recovery51"}).status_code == 201
    token = client.post(
        "/api/tenants/recovery51/credentials",
        headers=admin,
        json={"label": "recovery", "scope": "publish", "lifetime_minutes": 10},
    ).json()["token"]
    headers = {"Authorization": "Bearer " + token}
    location = client.post("/v2/recovery51/demo/blobs/uploads/", headers=headers).headers["Location"]
    assert client.patch(location, headers=headers, content=b"ack").status_code == 202
    assert client.patch(location, headers={**headers, "Content-Range": "3-10"}, content=b"fail").status_code == 416
    assert client.get(location, headers=headers).headers["Range"] == "0-2"
    digest = "sha256:" + hashlib.sha256(b"ackdone").hexdigest()
    assert client.patch(location, headers=headers, content=b"done").status_code == 202
    assert client.put(location + "?digest=" + digest, headers=headers).status_code == 201
    assert client.get("/v2/recovery51/demo/blobs/" + digest).content == b"ackdone"
