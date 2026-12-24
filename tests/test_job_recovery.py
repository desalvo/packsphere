from datetime import timedelta
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from ephemeral_credentials import TEST_PASSWORD
from packsphere.app import create_app
from packsphere.config import Settings
from packsphere.db import Base, GlobalJob, ServerOption
from packsphere.jobqueue import enqueue, claim, finish, renew, recover_expired, utcnow


def test_recovery_and_global_admission(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'q.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(ServerOption(key="max_concurrent_jobs", value=1))
        db.commit()
        first = enqueue(db, "backup", {})
        second = enqueue(db, "backup", {})
        a = claim(db, lease_seconds=60)
        assert a.id == first and a.attempts == 1
        assert claim(db) is None
        assert renew(db, first, token=a.lease_token)
        a.lease_until = utcnow() - timedelta(seconds=1)
        db.commit()
        b = claim(db)
        assert b.id == first and b.attempts == 2
        assert finish(db, first, token=b.lease_token)
        assert claim(db).id == second


def test_exhausted_leases_dead_end(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'q2.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        identity = enqueue(db, "backup", {})
        job = db.get(GlobalJob, identity)
        job.status = "running"
        job.attempts = 3
        job.lease_until = utcnow() - timedelta(seconds=1)
        db.commit()
        assert recover_expired(db) == 1
        assert job.status == "failed" and job.last_error


def test_admin_retry_endpoint(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'api.db'}",
        storage_root=str(tmp_path / "store"),
        jwt_secret="x" * 48,
        bootstrap_password=TEST_PASSWORD,
    )
    with TestClient(create_app(settings)) as client:
        token = client.post("/api/login", json={"username": "admin", "password": TEST_PASSWORD}).json()["access_token"]
        auth = {"Authorization": f"Bearer {token}"}
        job = client.post("/api/admin/jobs/backup", headers=auth).json()["job_id"]
        assert client.post(f"/api/admin/jobs/{job}/retry", headers=auth).status_code == 409
        with Session(create_engine(settings.database_url)) as db:
            row = db.get(GlobalJob, job)
            row.status = "failed"
            db.commit()
        result = client.post(f"/api/admin/jobs/{job}/retry", headers=auth)
        assert result.status_code == 200 and result.json()["status"] == "queued"
        assert client.get("/api/admin/jobs", headers=auth).json()[0]["attempts"] == 0
