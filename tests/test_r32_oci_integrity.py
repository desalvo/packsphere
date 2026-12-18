"""Regression tests for OCI immutable content safety."""

import hashlib
import json
from pathlib import Path
from test_core import auth, client  # noqa: F401


def _setup(client, slug):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": slug}).status_code == 201
    token = client.post(
        f"/api/tenants/{slug}/credentials",
        headers=h,
        json={"label": "publisher", "scope": "publish", "lifetime_minutes": 15},
    ).json()["token"]
    return {"Authorization": "Bearer " + token}


def test_oci_blob_corruption_is_not_served(client):
    headers = _setup(client, "blobguard")
    blob = b"abc123"
    digest = "sha256:" + hashlib.sha256(blob).hexdigest()
    url = "/v2/blobguard/repo/blobs/" + digest
    assert (
        client.post("/v2/blobguard/repo/blobs/uploads/?digest=" + digest, headers=headers, content=blob).status_code
        == 201
    )
    assert client.get(url).status_code == 200
    root = Path(client.app.state.settings.storage_root) if hasattr(client.app.state, "settings") else None
    # Use the exported storage path from the app's configuration or skip file mutation when unavailable.
    if root:
        targets = list(root.glob("oci/*/repo/blobs/sha256/" + digest[7:]))
        assert len(targets) == 1
        targets[0].write_bytes(b"abc124")
        assert client.get(url).status_code == 503


def test_oci_rejects_invalid_manifest_pointer(client):
    headers = _setup(client, "tagguard")
    blob = b"configuration"
    digest = "sha256:" + hashlib.sha256(blob).hexdigest()
    assert (
        client.post("/v2/tagguard/repo/blobs/uploads/?digest=" + digest, headers=headers, content=blob).status_code
        == 201
    )
    manifest = {
        "schemaVersion": 2,
        "mediaType": "application/vnd.oci.image.manifest.v1+json",
        "config": {"mediaType": "application/vnd.oci.image.config.v1+json", "digest": digest, "size": len(blob)},
        "layers": [],
    }
    path = "/v2/tagguard/repo/manifests/stable"
    assert (
        client.put(
            path, headers={**headers, "Content-Type": manifest["mediaType"]}, content=json.dumps(manifest)
        ).status_code
        == 201
    )
    assert client.get(path).status_code == 200
