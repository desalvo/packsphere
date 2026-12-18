"""OCI monolithic/resumable uploads share digest-based billing identity."""

import hashlib
from test_core import client, auth  # noqa: F401


def test_oci_upload_metered_once_across_protocols(client):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "meteroci314"}).status_code == 201
    token = client.post(
        "/api/tenants/meteroci314/credentials",
        headers=h,
        json={"label": "push", "scope": "publish", "lifetime_minutes": 15},
    ).json()["token"]
    bearer = {"Authorization": "Bearer " + token}
    body = b"oci-metered-payload-314"
    digest = "sha256:" + hashlib.sha256(body).hexdigest()
    base = "/v2/meteroci314/repo/blobs/uploads/"
    assert client.post(base + "?digest=" + digest, headers=bearer, content=b"wrong").status_code == 400
    assert client.post(base + "?digest=" + digest, headers=bearer, content=body).status_code == 201
    assert client.post(base + "?digest=" + digest, headers=bearer, content=body).status_code == 201
    started = client.post(base, headers=bearer)
    assert started.status_code == 202
    location = started.headers["location"]
    assert client.patch(location, headers=bearer, content=body).status_code == 202
    assert client.put(location + "?digest=" + digest, headers=bearer, content=b"").status_code == 201
    estimate = client.get("/api/tenants/meteroci314/billing/estimate?plan=developer", headers=h).json()
    upload = next(x for x in estimate["lines"] if x["metric"] == "upload_bytes")
    assert upload["quantity"] == len(body)


def test_oci_metering_separates_repositories_and_rejects_bad_digest(client):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "meterociother314"}).status_code == 201
    token = client.post(
        "/api/tenants/meterociother314/credentials",
        headers=h,
        json={"label": "push", "scope": "publish", "lifetime_minutes": 15},
    ).json()["token"]
    headers = {"Authorization": "Bearer " + token}
    data = b"shared-across-projects"
    digest = "sha256:" + hashlib.sha256(data).hexdigest()
    for project in ("a", "b"):
        url = f"/v2/meterociother314/{project}/blobs/uploads/?digest={digest}"
        assert client.post(url, headers=headers, content=data + b"!").status_code == 400
        assert client.post(url, headers=headers, content=data).status_code == 201
    bill = client.get("/api/tenants/meterociother314/billing/estimate?plan=developer", headers=h).json()
    assert next(x for x in bill["lines"] if x["metric"] == "upload_bytes")["quantity"] == 2 * len(data)
