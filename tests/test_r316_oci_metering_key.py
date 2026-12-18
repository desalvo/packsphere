"""Protect the OCI outbox key length while maintaining legacy identities."""

import hashlib
from packsphere.oci_metering_key import oci_upload_key


def test_short_oci_keys_remain_unchanged():
    digest = hashlib.sha256(b"x").hexdigest()
    assert oci_upload_key(2, "test/repo", digest) == f"oci-upload:2:test/repo:{digest}"


def test_long_oci_keys_bounded_distinct_and_stable():
    digest = hashlib.sha256(b"x").hexdigest()
    first = oci_upload_key(2, "a" * 150, digest)
    assert first == oci_upload_key(2, "a" * 150, digest)
    assert first != oci_upload_key(2, "a" * 149 + "b", digest)
    assert first != oci_upload_key(3, "a" * 150, digest)
    assert len(first) <= 143
    assert len("ledger:" + first) <= 150


def test_oci_key_invalid_inputs():
    import pytest

    for tenant, repo, digest in [(0, "r", "a" * 64), (1, "", "a" * 64), (1, "r", "Z" * 64)]:
        with pytest.raises(ValueError):
            oci_upload_key(tenant, repo, digest)


from test_core import client, auth  # noqa: F401


def test_long_repository_upload_is_accounted(client):
    from test_core import auth

    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "longocir316"}).status_code == 201
    token = client.post(
        "/api/tenants/longocir316/credentials",
        headers=h,
        json={"label": "push", "scope": "publish", "lifetime_minutes": 15},
    ).json()["token"]
    data = b"long repository accounting validation r316"
    digest = hashlib.sha256(data).hexdigest()
    project = "a" * 155
    url = f"/v2/longocir316/{project}/blobs/uploads/?digest=sha256:{digest}"
    result = client.post(url, headers={"Authorization": "Bearer " + token}, content=data)
    assert result.status_code == 201, result.text
    bill = client.get("/api/tenants/longocir316/billing/estimate?plan=developer", headers=h).json()
    assert next(x for x in bill["lines"] if x["metric"] == "upload_bytes")["quantity"] == len(data)
