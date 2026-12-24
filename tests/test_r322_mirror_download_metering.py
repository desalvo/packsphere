"""B10 mirror download billing and HTTP method/range regressions."""

from pathlib import Path
from fastapi.testclient import TestClient
from ephemeral_credentials import TEST_JWT_SECRET, TEST_PASSWORD
from packsphere.app import create_app
from packsphere.config import Settings
from packsphere.mirror import snapshot_inventory, _atomic_json
import sqlite3


def test_tenant_mirror_range_and_head_accounting(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        storage_root=str(tmp_path / "store"),
        jwt_secret=TEST_JWT_SECRET,
        bootstrap_user="admin",
        bootstrap_password=TEST_PASSWORD,
    )
    with TestClient(create_app(settings)) as c:
        h = {
            "Authorization": "Bearer "
            + c.post("/api/login", json={"username": "admin", "password": TEST_PASSWORD}).json()["access_token"]
        }
        assert c.post("/api/tenants", headers=h, json={"slug": "mirroracct"}).status_code in (200, 201)
        assert (
            c.put(
                "/api/admin/mirrors",
                headers=h,
                json={
                    "mirrors": [
                        {
                            "name": "mtest",
                            "protocol": "https",
                            "url": "https://example.org/",
                            "tenant_slug": "mirroracct",
                        }
                    ]
                },
            ).status_code
            == 200
        )
        root = Path(settings.storage_root) / "mirrors" / "mtest"
        snap = root / ("snapshot-" + "a" * 32)
        snap.mkdir(parents=True)
        (snap / "file.dat").write_bytes(b"abcdefghij")
        _atomic_json(root / ("inventory-" + "a" * 32 + ".json"), snapshot_inventory(snap))
        (root / "CURRENT").write_text(snap.name + "\n")
        url = "/api/tenants/mirroracct/mirrors/mtest/download/file.dat"
        assert c.head(url, headers=h).status_code == 200
        partial = c.get(url, headers={**h, "Range": "bytes=2-5"})
        assert partial.status_code == 206 and partial.content == b"cdef"
        assert partial.headers.get("x-content-sha256")
        assert c.get(url, headers={**h, "Range": "bytes=20-30"}).status_code == 416
        assert c.get(url).status_code == 401
        assert c.get(url, headers=h).content == b"abcdefghij"
        with sqlite3.connect(tmp_path / "test.db") as db:
            rows = db.execute("SELECT quantity FROM ledger_events WHERE kind='download_bytes'").fetchall()
            assert sorted(row[0] for row in rows) == [4, 10]
