"""Protected, paginated OCI blob reconciliation diagnostics."""

import hashlib
from test_core import auth, client  # noqa: F401


def test_inventory_permissions_pagination_and_checksum(client):
    h = auth(client)
    client.post("/api/tenants", headers=h, json={"slug": "inventory"})
    credential = client.post(
        "/api/tenants/inventory/credentials",
        headers=h,
        json={"label": "publisher", "scope": "publish", "lifetime_minutes": 15},
    ).json()["token"]
    headers = {"Authorization": "Bearer " + credential}
    base = "/api/oci/inventory/demo/integrity"
    assert client.get(base).status_code == 401
    assert client.get(base, headers=headers).json()["count"] == 0
    for data in [b"first blob", b"second blob"]:
        digest = "sha256:" + hashlib.sha256(data).hexdigest()
        result = client.post("/v2/inventory/demo/blobs/uploads/?digest=" + digest, headers=headers, content=data)
        assert result.status_code == 201
    first = client.get(base + "?limit=1", headers=headers).json()
    assert first["count"] == 1 and first["next"] and first["corrupt"] == 0
    second = client.get(base + "?limit=1&after=" + first["next"], headers=headers).json()
    assert second["count"] == 1 and second["next"] is None
    assert {first["blobs"][0]["digest"], second["blobs"][0]["digest"]} == {
        "sha256:" + hashlib.sha256(x).hexdigest() for x in [b"first blob", b"second blob"]
    }
    for query in ("?limit=0", "?limit=1001", "?after=invalid"):
        assert client.get(base + query, headers=headers).status_code == 422
