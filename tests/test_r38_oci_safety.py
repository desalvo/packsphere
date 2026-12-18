import hashlib
import os
import time
from pathlib import Path

from test_core import auth, client  # noqa: F401
from packsphere.oci import sha256_file, SESSION_MAX_AGE_SECONDS, MAX_MANIFEST_BYTES


def setup_registry(client, slug):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": slug}).status_code in (200, 201)
    token = client.post(
        f"/api/tenants/{slug}/credentials",
        headers=h,
        json={"label": "publisher", "scope": "publish", "lifetime_minutes": 15},
    ).json()["token"]
    return {"Authorization": "Bearer " + token}


def test_digest_streaming_large_file(tmp_path):
    data = b"abcd" * 350_000
    path = tmp_path / "large.bin"
    path.write_bytes(data)
    assert sha256_file(path) == hashlib.sha256(data).hexdigest()


def test_expired_oci_upload_rejects_operations(client, tmp_path):
    headers = setup_registry(client, "expiry")
    url = client.post("/v2/expiry/demo/blobs/uploads/", headers=headers).headers["location"]
    root = tmp_path / "storage"
    # Derive the path from the UUID without assuming tenant-id ordering.
    matches = list(root.glob(f"oci/*/demo/uploads/{url.rsplit('/', 1)[-1]}.part"))
    assert len(matches) == 1
    old = time.time() - SESSION_MAX_AGE_SECONDS - 60
    os.utime(matches[0], (old, old))
    for method in ("get", "head", "patch", "put", "delete"):
        response = getattr(client, method)(url, headers=headers)
        assert response.status_code == 410, (method, response.text)


def test_reject_reversed_content_range(client):
    headers = setup_registry(client, "reversed")
    url = client.post("/v2/reversed/demo/blobs/uploads/", headers=headers).headers["location"]
    assert client.patch(url, headers={**headers, "Content-Range": "0-0"}, content=b"a").status_code == 202
    assert client.patch(url, headers={**headers, "Content-Range": "1-0"}, content=b"b").status_code == 416
    assert client.get(url, headers=headers).headers["range"] == "0-0"


def test_manifest_body_bound_enforced_before_parsing(client):
    headers = setup_registry(client, "manilimit")
    data = b" " * (MAX_MANIFEST_BYTES + 1)
    response = client.put(
        "/v2/manilimit/demo/manifests/latest",
        headers={**headers, "Content-Type": "application/vnd.oci.image.manifest.v1+json"},
        content=data,
    )
    assert response.status_code == 413
