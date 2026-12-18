import hashlib
import json
from pathlib import Path
from fastapi.testclient import TestClient
import pytest
from packsphere.app import create_app
from packsphere.config import Settings
from packsphere.mirror import run_mirror, MirrorError, snapshot_inventory, _atomic_json


def test_lease_guard_rejects_publication(tmp_path, monkeypatch):
    from packsphere import mirror

    monkeypatch.setattr(
        mirror,
        "_download_http",
        lambda entry, stage, budget, progress=None, previous=None: (stage / "a.txt").write_bytes(b"hi"),
    )
    entry = {"name": "guard", "protocol": "https", "url": "https://example.org/files/"}
    with pytest.raises(MirrorError, match="lease expired"):
        run_mirror(entry, tmp_path, pre_publish=lambda: False)
    assert not (tmp_path / "guard" / "CURRENT").exists()


def test_tenant_mirror_authenticated_read_only(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        storage_root=str(tmp_path / "store"),
        jwt_secret="mirror-r79-tests-secret-long-0123456789",
        bootstrap_user="admin",
        bootstrap_password="StrongPassword123!",
    )
    with TestClient(create_app(settings)) as c:
        token = c.post("/api/login", json={"username": "admin", "password": "StrongPassword123!"}).json()[
            "access_token"
        ]
        h = {"Authorization": "Bearer " + token}
        assert c.post("/api/tenants", json={"slug": "sample"}, headers=h).status_code in (200, 201)
        entry = {"name": "mirror1", "protocol": "https", "url": "https://example.org/", "tenant_slug": "sample"}
        assert c.put("/api/admin/mirrors", headers=h, json={"mirrors": [entry]}).status_code == 200
        root = Path(settings.storage_root) / "mirrors" / "mirror1"
        snap = root / ("snapshot-" + "a" * 32)
        snap.mkdir(parents=True)
        (snap / "test.bin").write_bytes(b"hello")
        _atomic_json(root / ("inventory-" + "a" * 32 + ".json"), snapshot_inventory(snap))
        (root / "CURRENT").write_text(snap.name + "\n")
        assert c.get("/api/tenants/sample/mirrors").status_code == 401
        assert c.get("/api/tenants/sample/mirrors", headers=h).json() == {"mirrors": ["mirror1"]}
        res = c.get("/api/tenants/sample/mirrors/mirror1/files", headers=h)
        assert res.status_code == 200 and res.json()["files"][0]["path"] == "test.bin"
        res = c.get("/api/tenants/sample/mirrors/mirror1/download/test.bin", headers=h)
        assert res.status_code == 200 and res.content == b"hello"
        (snap / "test.bin").write_bytes(b"corrupt")
        assert c.get("/api/tenants/sample/mirrors/mirror1/download/test.bin", headers=h).status_code == 409
