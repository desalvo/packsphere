from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.app import create_app
from packsphere.config import Settings
from packsphere.db import Base, GlobalJob, ServerOption, User
from packsphere.jobqueue import enqueue, claim, finish


def test_admin_settings_and_user_quota(tmp_path):
    s = Settings(
        database_url=f"sqlite:///{tmp_path / 't.db'}",
        storage_root=str(tmp_path / "store"),
        jwt_secret="x" * 48,
        bootstrap_password="StrongPassword123!",
    )
    assert s.max_upload_bytes == 500 * 1024**2
    assert s.max_concurrent_jobs == 4
    with TestClient(create_app(s)) as c:
        h = {
            "Authorization": "Bearer "
            + c.post("/api/login", json={"username": "admin", "password": "StrongPassword123!"}).json()["access_token"]
        }
        limits = c.get("/api/admin/settings/limits", headers=h)
        assert limits.json()["max_concurrent_jobs"] == 4
        assert (
            c.patch(
                "/api/admin/settings/limits", headers=h, json={"max_concurrent_jobs": 2, "max_upload_bytes": 512}
            ).status_code
            == 200
        )
        assert (
            c.post("/api/users", headers=h, json={"username": "normal", "password": "StrongPassword123!"}).status_code
            == 201
        )
        users = c.get("/api/users", headers=h).json()
        assert next(u for u in users if u["username"] == "admin")["quota_bytes"] is None
        normal = next(u for u in users if u["username"] == "normal")
        assert normal["quota_bytes"] == 5 * 1024**3
        assert (
            c.patch(f"/api/admin/users/{normal['id']}/quota", headers=h, json={"quota_bytes": None}).json()[
                "quota_bytes"
            ]
            is None
        )
        assert c.post("/api/tenants", headers=h, json={"slug": "unlimited"}).status_code == 201
        assert (
            c.post("/api/tenants/unlimited/artifacts/too-big", headers=h, files={"file": ("x", b"x" * 513)}).status_code
            == 413
        )


def test_queue_global_limit(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'queue.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(ServerOption(key="max_concurrent_jobs", value=2))
        db.commit()
        for i in range(3):
            enqueue(db, "publish", {"n": i})
        a = claim(db)
        b = claim(db)
        assert a and b and claim(db) is None
        assert finish(db, a.id, token=a.lease_token)
        c = claim(db)
        assert c and c.id != a.id
        assert db.query(GlobalJob).count() == 3


def test_user_quota_is_enforced_on_upload(tmp_path):
    s = Settings(
        database_url=f"sqlite:///{tmp_path / 'q.db'}",
        storage_root=str(tmp_path / "store"),
        jwt_secret="x" * 48,
        bootstrap_password="StrongPassword123!",
        max_upload_bytes=200,
    )
    with TestClient(create_app(s)) as c:
        admin = {
            "Authorization": "Bearer "
            + c.post("/api/login", json={"username": "admin", "password": "StrongPassword123!"}).json()["access_token"]
        }
        c.post("/api/users", headers=admin, json={"username": "alice", "password": "StrongPassword123!"})
        alice = next(u for u in c.get("/api/users", headers=admin).json() if u["username"] == "alice")
        c.patch(f"/api/admin/users/{alice['id']}/quota", headers=admin, json={"quota_bytes": 3})
        u = {
            "Authorization": "Bearer "
            + c.post("/api/login", json={"username": "alice", "password": "StrongPassword123!"}).json()["access_token"]
        }
        assert c.post("/api/tenants", headers=u, json={"slug": "alice-project"}).status_code == 201
        assert (
            c.post("/api/tenants/alice-project/artifacts/small", headers=u, files={"file": ("a", b"abc")}).status_code
            == 201
        )
        assert (
            c.post("/api/tenants/alice-project/artifacts/another", headers=u, files={"file": ("a", b"x")}).status_code
            == 413
        )
