"""Regression tests for repository path, lock, and manifest integrity guards."""

import hashlib
import json
from test_core import client, auth  # noqa: F401


def publish_token(client, slug):
    headers = auth(client)
    assert client.post("/api/tenants", headers=headers, json={"slug": slug}).status_code in (200, 201)
    credential = client.post(
        f"/api/tenants/{slug}/credentials",
        headers=headers,
        json={"label": "regression", "scope": "publish", "lifetime_minutes": 15},
    )
    assert credential.status_code == 201
    return {"Authorization": "Bearer " + credential.json()["token"]}


def test_oci_tag_directory_symlink_refused(client, tmp_path):
    h = publish_token(client, "r41tags")
    root = tmp_path / "storage"
    folder = next(root.glob("oci/*/demo"), None)
    if folder is None:
        client.post("/v2/r41tags/demo/blobs/uploads/", headers=h)
        folder = next(x for x in root.glob("oci/*/demo") if x.parent.name.isdigit())
    target = folder / "tags"
    target.symlink_to(root, target_is_directory=True)
    response = client.get("/v2/r41tags/demo/tags/list")
    assert response.status_code == 503


def test_invalid_range_cannot_mutate_upload(client):
    h = publish_token(client, "r41range")
    base = "/v2/r41range/demo/blobs/uploads/"
    start = client.post(base, headers=h)
    assert start.status_code == 202
    path = start.headers["Location"]
    assert client.patch(path, headers={**h, "Content-Range": "2-5"}, content=b"data").status_code == 416
    assert client.patch(path, headers=h, content=b"data").status_code == 202
    assert client.patch(path, headers={**h, "Content-Range": "4-9"}, content=b"x").status_code == 416
    digest = "sha256:" + hashlib.sha256(b"data").hexdigest()
    assert client.put(path + "?digest=" + digest, headers=h).status_code == 201
    assert client.get("/v2/r41range/demo/blobs/" + digest).content == b"data"


def test_manifest_rejects_invalid_schema_after_valid_blob(client):
    h = publish_token(client, "r41schema")
    blob = b"config"
    digest = "sha256:" + hashlib.sha256(blob).hexdigest()
    prefix = "/v2/r41schema/demo"
    assert client.post(prefix + "/blobs/uploads/?digest=" + digest, content=blob, headers=h).status_code == 201
    mt = "application/vnd.oci.image.manifest.v1+json"
    manifest = {
        "schemaVersion": False,
        "mediaType": mt,
        "config": {"mediaType": "application/vnd.oci.image.config.v1+json", "digest": digest, "size": len(blob)},
        "layers": [],
    }
    assert (
        client.put(
            prefix + "/manifests/latest", headers={**h, "Content-Type": mt}, content=json.dumps(manifest)
        ).status_code
        == 400
    )
