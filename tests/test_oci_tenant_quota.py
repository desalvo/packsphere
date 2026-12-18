import hashlib
from test_core import auth, client  # noqa: F401


def test_oci_tenant_quota_across_repositories_and_unlimited_admin(client):
    header = auth(client)
    assert client.post("/api/tenants", headers=header, json={"slug": "tinyoci", "quota_bytes": 8}).status_code == 201
    credential = client.post(
        "/api/tenants/tinyoci/credentials",
        headers=header,
        json={"label": "publisher", "scope": "publish", "lifetime_minutes": 15},
    ).json()["token"]
    publisher = {"Authorization": "Bearer " + credential}

    def upload(project, data):
        digest = "sha256:" + hashlib.sha256(data).hexdigest()
        return client.post(f"/v2/tinyoci/{project}/blobs/uploads/?digest={digest}", headers=publisher, content=data)

    assert upload("first", b"12345").status_code == 201
    assert upload("second", b"12345").status_code == 413
    assert upload("second", b"12").status_code == 201
    assert upload("first", b"12345").status_code == 201  # Deduplicated
    assert client.post("/api/tenants", headers=header, json={"slug": "unlimitedoci"}).status_code == 201
    key = client.post(
        "/api/tenants/unlimitedoci/credentials",
        headers=header,
        json={"label": "publisher", "scope": "publish", "lifetime_minutes": 15},
    ).json()["token"]
    data = b"unlimited"
    digest = "sha256:" + hashlib.sha256(data).hexdigest()
    assert (
        client.post(
            f"/v2/unlimitedoci/project/blobs/uploads/?digest={digest}",
            headers={"Authorization": "Bearer " + key},
            content=data,
        ).status_code
        == 201
    )


def test_oci_resumable_completion_respects_shared_quota(client):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "smallchunks", "quota_bytes": 5}).status_code == 201
    key = client.post(
        "/api/tenants/smallchunks/credentials",
        headers=h,
        json={"label": "ci", "scope": "publish", "lifetime_minutes": 10},
    ).json()["token"]
    headers = {"Authorization": "Bearer " + key}
    digest = "sha256:" + hashlib.sha256(b"1234").hexdigest()
    assert (
        client.post(f"/v2/smallchunks/a/blobs/uploads/?digest={digest}", headers=headers, content=b"1234").status_code
        == 201
    )
    start = client.post("/v2/smallchunks/b/blobs/uploads/", headers=headers)
    assert start.status_code == 202
    location = start.headers["Location"]
    assert client.patch(location, headers=headers, content=b"ABC").status_code == 202
    checksum = "sha256:" + hashlib.sha256(b"ABC").hexdigest()
    assert client.put(location + "?digest=" + checksum, headers=headers).status_code == 413
