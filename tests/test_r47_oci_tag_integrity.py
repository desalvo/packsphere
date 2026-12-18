"""Tag-pointer integrity diagnostics: broken manifests, pagination and scope."""

import hashlib
from test_core import auth, client  # noqa: F401


def test_tag_integrity_access_and_invalid_pointers(client, tmp_path):
    headers = auth(client)
    client.post("/api/tenants", headers=headers, json={"slug": "tagcheck"})
    token = client.post(
        "/api/tenants/tagcheck/credentials",
        headers=headers,
        json={"label": "publisher", "scope": "publish", "lifetime_minutes": 15},
    ).json()["token"]
    authz = {"Authorization": "Bearer " + token}
    endpoint = "/api/oci/tagcheck/demo/integrity/tags"
    assert client.get(endpoint).status_code == 401
    assert client.get(endpoint, headers=authz).json()["count"] == 0
    # Create a real OCI image manifest with an uploaded configuration blob.
    import json

    blob = b"{}"
    digest = "sha256:" + hashlib.sha256(blob).hexdigest()
    assert (
        client.post("/v2/tagcheck/demo/blobs/uploads/?digest=" + digest, headers=authz, content=blob).status_code == 201
    )
    media = "application/vnd.oci.image.manifest.v1+json"
    content = json.dumps(
        {
            "schemaVersion": 2,
            "mediaType": media,
            "config": {"mediaType": "application/vnd.oci.image.config.v1+json", "digest": digest, "size": len(blob)},
            "layers": [],
        }
    ).encode()
    assert (
        client.put(
            "/v2/tagcheck/demo/manifests/good", headers={**authz, "Content-Type": media}, content=content
        ).status_code
        == 201
    )
    result = client.get(endpoint, headers=authz).json()
    assert result["tags"][0]["tag"] == "good" and result["broken"] == 0
    for query in ("?limit=0", "?limit=1001", "?after=not%20a%20tag"):
        assert client.get(endpoint + query, headers=authz).status_code == 422
