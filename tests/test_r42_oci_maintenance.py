"""OCI upload recovery maintenance regression tests."""

import os
import time
from pathlib import Path
from test_core import client, auth  # noqa: F401


def _setup(client, slug):
    token = auth(client)
    assert client.post("/api/tenants", headers=token, json={"slug": slug}).status_code in (200, 201)
    issued = client.post(
        f"/api/tenants/{slug}/credentials",
        headers=token,
        json={"label": "maintenance", "scope": "publish", "lifetime_minutes": 15},
    )
    assert issued.status_code == 201
    return {"Authorization": "Bearer " + issued.json()["token"]}


def test_maintenance_requires_authorization(client):
    _setup(client, "maintauth")
    url = "/api/oci/maintauth/demo/uploads/maintenance"
    assert client.get(url).status_code in (401, 403)
    assert client.post(url, params={"dry_run": "false"}).status_code in (401, 403)


def test_maintenance_preview_and_cleanup(client, tmp_path):
    headers = _setup(client, "maintclean")
    upload = client.post("/v2/maintclean/demo/blobs/uploads/", headers=headers)
    assert upload.status_code == 202
    folder = next((tmp_path / "storage" / "oci").glob("*/demo/uploads"))
    uid = upload.headers["Docker-Upload-UUID"]
    part = folder / (uid + ".part")
    part.write_bytes(b"x" * 127)
    old = time.time() - 90000
    os.utime(part, (old, old))
    url = "/api/oci/maintclean/demo/uploads/maintenance"
    stats = client.get(url, headers=headers)
    assert stats.status_code == 200
    assert stats.json()["expired_sessions"] == 1
    assert stats.json()["reclaimable_bytes"] == 127
    preview = client.post(url, headers=headers)
    assert preview.json()["dry_run"] is True
    assert preview.json()["eligible_sessions"] == 1
    assert part.exists()
    purge = client.post(url, headers=headers, params={"dry_run": "false"})
    assert purge.status_code == 200
    assert purge.json()["deleted_sessions"] == 1
    assert purge.json()["reclaimed_bytes"] == 127
    assert not part.exists()
    assert client.get(url, headers=headers).json()["expired_sessions"] == 0


def test_maintenance_preserves_active_upload(client):
    headers = _setup(client, "maintfresh")
    upload = client.post("/v2/maintfresh/demo/blobs/uploads/", headers=headers)
    assert upload.status_code == 202
    url = "/api/oci/maintfresh/demo/uploads/maintenance"
    assert client.post(url, headers=headers, params={"dry_run": "false"}).json()["deleted_sessions"] == 0
    assert client.patch(upload.headers["Location"], headers=headers, content=b"fresh").status_code == 202


def test_maintenance_rejects_invalid_batch_limit(client):
    headers = _setup(client, "maintlimit")
    url = "/api/oci/maintlimit/demo/uploads/maintenance"
    for limit in (0, -1, 1001):
        assert client.post(url, headers=headers, params={"limit": limit}).status_code == 422


def test_maintenance_cursor_and_validation(client, tmp_path):
    headers = _setup(client, "maintcursor")
    base = "/v2/maintcursor/demo/blobs/uploads/"
    for _ in range(3):
        assert client.post(base, headers=headers).status_code == 202
    folder = next((tmp_path / "storage" / "oci").glob("*/demo/uploads"))
    for part in folder.glob("*.part"):
        os.utime(part, (time.time() - 90000, time.time() - 90000))
    url = "/api/oci/maintcursor/demo/uploads/maintenance"
    first = client.get(url, headers=headers, params={"limit": 2})
    assert first.status_code == 200
    assert len(first.json()["sessions"]) == 2
    assert first.json()["expired_sessions"] == 3
    second = client.get(url, headers=headers, params={"limit": 2, "after": first.json()["next_cursor"]})
    assert len(second.json()["sessions"]) == 1
    assert second.json()["next_cursor"] is None
    ids = [v["upload_id"] for v in first.json()["sessions"] + second.json()["sessions"]]
    assert len(set(ids)) == 3
    for params in ({"limit": 0}, {"limit": 1001}, {"after": "not-a-uuid"}):
        assert client.get(url, headers=headers, params=params).status_code == 422


def test_maintenance_reports_active_uploads(client, tmp_path):
    headers = _setup(client, "maintactivecount")
    response = client.post("/v2/maintactivecount/demo/blobs/uploads/", headers=headers)
    assert response.status_code == 202
    uid = response.headers["Docker-Upload-UUID"]
    folder = next((tmp_path / "storage" / "oci").glob("*/demo/uploads"))
    (folder / (uid + ".part")).write_bytes(b"pending-payload")
    data = client.get("/api/oci/maintactivecount/demo/uploads/maintenance", headers=headers).json()
    assert data["active_sessions"] == 1
    assert data["active_bytes"] == len(b"pending-payload")
    assert data["expired_sessions"] == 0
