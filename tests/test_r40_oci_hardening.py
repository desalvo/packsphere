"""OCI repository integrity and tag pagination regression tests."""

import hashlib
import json
from test_core import auth


def _setup(client, slug="r40registry"):
    h = auth(client)
    client.post("/api/tenants", headers=h, json={"slug": slug})
    token = client.post(
        f"/api/tenants/{slug}/credentials", headers=h, json={"label": "r40", "scope": "publish", "lifetime_minutes": 15}
    ).json()["token"]
    return {"Authorization": "Bearer " + token}


def test_tags_paginate_with_oci_link_header(client):
    h = _setup(client)
    data = b"config"
    digest = "sha256:" + hashlib.sha256(data).hexdigest()
    base = "/v2/r40registry/demo"
    assert client.post(base + "/blobs/uploads/?digest=" + digest, headers=h, content=data).status_code == 201
    mt = "application/vnd.oci.image.manifest.v1+json"
    manifest = {
        "schemaVersion": 2,
        "mediaType": mt,
        "config": {"mediaType": "application/vnd.oci.image.config.v1+json", "digest": digest, "size": len(data)},
        "layers": [],
    }
    for tag in ("v1", "v2", "v3"):
        assert (
            client.put(
                base + "/manifests/" + tag, headers={**h, "Content-Type": mt}, content=json.dumps(manifest)
            ).status_code
            == 201
        )
    first = client.get(base + "/tags/list?n=2")
    assert first.status_code == 200
    assert first.json()["tags"] == ["v1", "v2"]
    assert "last=v2" in first.headers["link"]
    second = client.get(base + "/tags/list?n=2&last=v2")
    assert second.json()["tags"] == ["v3"]
    assert "link" not in second.headers
    empty = client.get(base + "/tags/list?n=0")
    assert empty.status_code == 200 and empty.json()["tags"] == [] and "link" not in empty.headers
    assert client.get(base + "/tags/list?n=-1").status_code == 400
    assert client.get(base + "/tags/list?n=1001").status_code == 400
    assert client.get(base + "/tags/list?last=invalid%2Ftag").status_code == 400


def test_manifest_media_type_mismatch_rejected(client):
    h = _setup(client, "r40media")
    data = b"config"
    digest = "sha256:" + hashlib.sha256(data).hexdigest()
    base = "/v2/r40media/demo"
    assert client.post(base + "/blobs/uploads/?digest=" + digest, headers=h, content=data).status_code == 201
    mt = "application/vnd.oci.image.manifest.v1+json"
    payload = {
        "schemaVersion": 2,
        "mediaType": "application/vnd.oci.image.index.v1+json",
        "config": {"mediaType": "application/vnd.oci.image.config.v1+json", "digest": digest, "size": len(data)},
        "layers": [],
    }
    assert (
        client.put(
            base + "/manifests/latest", headers={**h, "Content-Type": mt}, content=json.dumps(payload)
        ).status_code
        == 400
    )
    payload["mediaType"] = mt
    payload["schemaVersion"] = True
    assert (
        client.put(
            base + "/manifests/latest", headers={**h, "Content-Type": mt}, content=json.dumps(payload)
        ).status_code
        == 400
    )
