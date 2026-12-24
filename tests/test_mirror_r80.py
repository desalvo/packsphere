from pathlib import Path
from fastapi.testclient import TestClient
from ephemeral_credentials import TEST_PASSWORD
from packsphere.app import create_app
from packsphere.config import Settings
from packsphere.mirror import snapshot_inventory, _atomic_json


def test_apt_rpm_mirror_native_clients_and_tenant_auth(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        storage_root=str(tmp_path / "storage"),
        jwt_secret="r80-mirror-test-secret-very-long",
        bootstrap_user="admin",
        bootstrap_password=TEST_PASSWORD,
    )
    with TestClient(create_app(settings)) as client:
        token = client.post("/api/login", json={"username": "admin", "password": TEST_PASSWORD}).json()["access_token"]
        admin = {"Authorization": "Bearer " + token}
        assert client.post("/api/tenants", json={"slug": "team"}, headers=admin).status_code in (200, 201)
        assert client.post("/api/tenants", json={"slug": "other"}, headers=admin).status_code in (200, 201)
        assert (
            client.put(
                "/api/admin/mirrors",
                headers=admin,
                json={
                    "mirrors": [
                        {
                            "name": "upstream",
                            "protocol": "https",
                            "url": "https://example.org/repo/",
                            "tenant_slug": "team",
                        }
                    ]
                },
            ).status_code
            == 200
        )
        root = Path(settings.storage_root) / "mirrors" / "upstream"
        snap = root / ("snapshot-" + "b" * 32)
        (snap / "dists/stable").mkdir(parents=True)
        (snap / "repodata").mkdir()
        (snap / "dists/stable/Release").write_bytes(b"Debian release metadata")
        (snap / "repodata/repomd.xml").write_bytes(b"<repomd/>")
        _atomic_json(root / ("inventory-" + "b" * 32 + ".json"), snapshot_inventory(snap))
        (root / "CURRENT").write_text(snap.name + "\n")
        url = "/repositories/mirrors/team/upstream/dists/stable/Release"
        assert client.get(url).status_code == 401
        assert client.get(url, headers=admin).status_code == 401  # JWT is not service token
        issued = client.post(
            "/api/tenants/team/credentials",
            json={"label": "mirror-ro", "scope": "read", "lifetime_minutes": 120},
            headers=admin,
        )
        assert issued.status_code in (200, 201), issued.text
        credential = issued.json()
        secret = next((v for k, v in credential.items() if isinstance(v, str) and v.startswith("ps_")), None)
        assert secret, credential
        h = {"Authorization": "Bearer " + secret}
        resp = client.get(url, headers=h)
        assert resp.status_code == 200 and resp.content == b"Debian release metadata"
        assert resp.headers["x-content-sha256"]
        assert client.head(url, headers=h).status_code == 200
        assert client.get("/repositories/mirrors/team/upstream/repodata/repomd.xml", headers=h).status_code == 200
        assert client.get("/repositories/mirrors/other/upstream/repodata/repomd.xml", headers=h).status_code == 401
        (snap / "repodata/repomd.xml").write_bytes(b"corrupted")
        assert client.get("/repositories/mirrors/team/upstream/repodata/repomd.xml", headers=h).status_code == 409
