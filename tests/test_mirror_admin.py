from fastapi.testclient import TestClient
from packsphere.app import create_app
from packsphere.config import Settings


def test_admin_mirror_configuration_and_permissions(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        storage_root=str(tmp_path / "store"),
        jwt_secret="secure-admin-mirror-tests-0123456789",
        bootstrap_user="admin",
        bootstrap_password="StrongPassword123!",
    )
    with TestClient(create_app(settings)) as c:
        assert c.get("/api/admin/mirrors").status_code == 401
        token = c.post("/api/login", json={"username": "admin", "password": "StrongPassword123!"}).json()[
            "access_token"
        ]
        h = {"Authorization": "Bearer " + token}
        entry = {"name": "upstream", "protocol": "https", "url": "https://example.org/repo/", "retain_snapshots": 3}
        assert c.put("/api/admin/mirrors", headers=h, json={"mirrors": [entry]}).status_code == 200
        r = c.get("/api/admin/mirrors", headers=h)
        assert r.status_code == 200 and r.json()[0]["configuration"]["name"] == "upstream"
        assert r.json()[0]["status"]["status"] == "never-run"
        assert c.put("/api/admin/mirrors", headers=h, json={"mirrors": [dict(entry, token="leak")]}).status_code == 422
        assert c.post("/api/admin/mirrors/nonexistent/run", headers=h).status_code == 404
        assert (
            c.post("/api/users", headers=h, json={"username": "reader", "password": "StrongPassword123!"}).status_code
            == 201
        )
        rt = c.post("/api/login", json={"username": "reader", "password": "StrongPassword123!"}).json()["access_token"]
        rh = {"Authorization": "Bearer " + rt}
        assert c.get("/api/admin/mirrors", headers=rh).status_code == 403
        assert c.put("/api/admin/mirrors", headers=rh, json={"mirrors": []}).status_code == 403
        assert c.post("/api/admin/mirrors/upstream/run", headers=rh).status_code == 403
