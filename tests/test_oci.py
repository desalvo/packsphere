import hashlib
import json
from test_core import auth, client  # noqa: F401


def test_oci_manifest_blob_and_isolation(client):
    h = auth(client)
    client.post("/api/tenants", headers=h, json={"slug": "images"})
    credential = client.post(
        "/api/tenants/images/credentials", headers=h, json={"label": "ci", "scope": "publish", "lifetime_minutes": 15}
    ).json()["token"]
    bearer = {"Authorization": "Bearer " + credential}
    blob = b"oci blob bytes"
    digest = "sha256:" + hashlib.sha256(blob).hexdigest()
    url = "/v2/images/demo/blobs/uploads/?digest=" + digest
    assert client.post(url, content=b"incorrect", headers=bearer).status_code == 400
    result = client.post(url, content=blob, headers=bearer)
    assert result.status_code == 201, result.text
    assert client.get("/v2/images/demo/blobs/" + digest).content == blob
    assert client.head("/v2/images/demo/blobs/" + digest).status_code == 200
    manifest = {
        "schemaVersion": 2,
        "mediaType": "application/vnd.oci.image.manifest.v1+json",
        "config": {"mediaType": "application/vnd.oci.image.config.v1+json", "digest": digest, "size": len(blob)},
        "layers": [],
    }
    path = "/v2/images/demo/manifests/v1"
    response = client.put(path, content=json.dumps(manifest), headers={**bearer, "Content-Type": manifest["mediaType"]})
    assert response.status_code == 201, response.text
    assert client.get(path).json() == manifest
    assert client.get("/v2/images/demo/tags/list").json()["tags"] == ["v1"]
    assert client.get("/v2/unknown/demo/tags/list").status_code == 404
    assert client.post(url, content=blob).status_code == 401
    assert client.put("/v2/images/demo/manifests/../secret", content=b"{}", headers=bearer).status_code != 201


def test_chunked_upload_resume_digest_and_cancel(client):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "chunks"}).status_code in (200, 201)
    token = client.post(
        "/api/tenants/chunks/credentials",
        headers=h,
        json={"label": "oci-chunks", "scope": "publish", "lifetime_minutes": 10},
    ).json()["token"]
    headers = {"Authorization": "Bearer " + token}
    base = "/v2/chunks/demo/blobs/uploads/"
    response = client.post(base, headers=headers)
    assert response.status_code == 202, response.text
    location = response.headers["Location"]
    assert client.patch(location, headers=headers, content=b"hello ").status_code == 202
    assert client.get(location, headers=headers).status_code == 204
    assert client.patch(location, headers={**headers, "Content-Range": "0-4"}, content=b"wrong").status_code == 416
    assert client.patch(location, headers={**headers, "Content-Range": "6-10"}, content=b"world").status_code == 202
    assert client.put(location + "?digest=sha256:" + "0" * 64, headers=headers).status_code == 400
    digest = "sha256:" + hashlib.sha256(b"hello world").hexdigest()
    response = client.put(location + "?digest=" + digest, headers=headers)
    assert response.status_code == 201, response.text
    assert client.get("/v2/chunks/demo/blobs/" + digest).content == b"hello world"
    assert client.get(location, headers=headers).status_code == 404
    response = client.post(base, headers=headers)
    assert client.delete(response.headers["Location"], headers=headers).status_code == 204
    assert client.post(base).status_code == 401


def test_manifest_descriptors_must_resolve(client):
    h = auth(client)
    client.post("/api/tenants", headers=h, json={"slug": "verified"})
    token = client.post(
        "/api/tenants/verified/credentials", headers=h, json={"label": "ci", "scope": "publish", "lifetime_minutes": 15}
    ).json()["token"]
    headers = {"Authorization": "Bearer " + token, "Content-Type": "application/vnd.oci.image.manifest.v1+json"}
    digest = "sha256:" + hashlib.sha256(b"config").hexdigest()
    manifest = {
        "schemaVersion": 2,
        "mediaType": headers["Content-Type"],
        "config": {"mediaType": "application/vnd.oci.image.config.v1+json", "digest": digest, "size": 6},
        "layers": [],
    }
    url = "/v2/verified/demo/manifests/latest"
    assert client.put(url, headers=headers, content=json.dumps(manifest)).status_code == 400
    assert (
        client.post("/v2/verified/demo/blobs/uploads/?digest=" + digest, headers=headers, content=b"config").status_code
        == 201
    )
    assert client.put(url, headers=headers, content=json.dumps(manifest)).status_code == 201
    manifest["config"]["size"] = 7
    assert client.put(url, headers=headers, content=json.dumps(manifest)).status_code == 400
    index = {
        "schemaVersion": 2,
        "mediaType": "application/vnd.oci.image.index.v1+json",
        "manifests": [{"mediaType": headers["Content-Type"], "digest": "sha256:" + "f" * 64, "size": 5}],
    }
    assert (
        client.put(
            "/v2/verified/demo/manifests/index",
            headers={**headers, "Content-Type": index["mediaType"]},
            content=json.dumps(index),
        ).status_code
        == 400
    )


def test_private_oci_repository_enforces_read_access(client):
    h = auth(client)
    client.post("/api/tenants", headers=h, json={"slug": "restricted"})
    pub = client.post(
        "/api/tenants/restricted/credentials",
        headers=h,
        json={"label": "pub", "scope": "publish", "lifetime_minutes": 15},
    ).json()["token"]
    reader = client.post(
        "/api/tenants/restricted/credentials",
        headers=h,
        json={"label": "read", "scope": "upload", "lifetime_minutes": 15},
    ).json()["token"]
    pub_header = {"Authorization": "Bearer " + pub}
    read_header = {"Authorization": "Bearer " + reader}
    blob = b"confidential"
    digest = "sha256:" + hashlib.sha256(blob).hexdigest()
    url = "/v2/restricted/demo/blobs/" + digest
    assert (
        client.post("/v2/restricted/demo/blobs/uploads/?digest=" + digest, headers=pub_header, content=blob).status_code
        == 201
    )
    visibility = "/api/oci/restricted/demo/visibility"
    assert client.put(visibility, json={"visibility": "private"}).status_code == 401
    assert client.put(visibility, headers=read_header, json={"visibility": "private"}).status_code == 403
    assert client.put(visibility, headers=pub_header, json={"visibility": "private"}).status_code == 200
    assert client.get(url).status_code == 401
    assert client.head(url).status_code == 401
    assert client.get("/v2/restricted/demo/tags/list").status_code == 401
    assert client.get("/v2/restricted/demo/manifests/latest").status_code == 401
    assert client.get(url, headers=read_header).content == blob
    assert client.get("/v2/restricted/demo/tags/list", headers=read_header).status_code == 200
    assert client.put(visibility, headers=pub_header, json={"visibility": "public"}).status_code == 200
    assert client.get(url).content == blob
