"""Cross-format quota admission for generic and OCI artifacts."""

import hashlib
from test_core import client, auth  # noqa: F401


def test_generic_storage_blocks_later_oci_blob(client):
    admin = auth(client)
    assert client.post("/api/tenants", headers=admin, json={"slug": "crossquota", "quota_bytes": 8}).status_code == 201
    assert (
        client.post(
            "/api/tenants/crossquota/artifacts/first", headers=admin, files={"file": ("first", b"12345")}
        ).status_code
        == 201
    )
    credential = client.post(
        "/api/tenants/crossquota/credentials",
        headers=admin,
        json={"label": "ci", "scope": "publish", "lifetime_minutes": 10},
    ).json()["token"]
    h = {"Authorization": "Bearer " + credential}
    data = b"abcd"
    digest = "sha256:" + hashlib.sha256(data).hexdigest()
    r = client.post(f"/v2/crossquota/demo/blobs/uploads/?digest={digest}", headers=h, content=data)
    assert r.status_code == 413, r.text
    data = b"abc"
    digest = "sha256:" + hashlib.sha256(data).hexdigest()
    assert (
        client.post(f"/v2/crossquota/demo/blobs/uploads/?digest={digest}", headers=h, content=data).status_code == 201
    )


def test_oci_blob_blocks_later_generic_upload(client):
    admin = auth(client)
    assert client.post("/api/tenants", headers=admin, json={"slug": "ocifirst", "quota_bytes": 7}).status_code == 201
    token = client.post(
        "/api/tenants/ocifirst/credentials",
        headers=admin,
        json={"label": "ci", "scope": "publish", "lifetime_minutes": 10},
    ).json()["token"]
    data = b"12345"
    digest = "sha256:" + hashlib.sha256(data).hexdigest()
    assert (
        client.post(
            f"/v2/ocifirst/demo/blobs/uploads/?digest={digest}",
            headers={"Authorization": "Bearer " + token},
            content=data,
        ).status_code
        == 201
    )
    assert (
        client.post("/api/tenants/ocifirst/artifacts/over", headers=admin, files={"file": ("over", b"ABC")}).status_code
        == 413
    )
    assert (
        client.post("/api/tenants/ocifirst/artifacts/fits", headers=admin, files={"file": ("fits", b"AB")}).status_code
        == 201
    )
