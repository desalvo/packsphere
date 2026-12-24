"""API admission and audit must be committed together."""

from fastapi.testclient import TestClient
from sqlalchemy import select
from ephemeral_credentials import TEST_PASSWORD
from packsphere.app import create_app
from packsphere.config import Settings
from packsphere.db import make_engine, session_factory, AuditRecord, GlobalJob


def test_backup_job_and_audit_share_committed_transaction(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        storage_root=str(tmp_path / "storage"),
        jwt_secret="atomic-admission-test-secret-123456789",
        bootstrap_user="admin",
        bootstrap_password=TEST_PASSWORD,
    )
    with TestClient(create_app(settings)) as client:
        login = client.post("/api/login", json={"username": "admin", "password": TEST_PASSWORD})
        assert login.status_code == 200
        headers = {"Authorization": "Bearer " + login.json()["access_token"]}
        result = client.post("/api/admin/jobs/backup", headers=headers)
        assert result.status_code == 202, result.text
        with session_factory(make_engine(settings))() as db:
            job = db.get(GlobalJob, result.json()["job_id"])
            assert job is not None and job.kind == "backup"
            assert (
                db.scalars(select(AuditRecord).where(AuditRecord.action == "admin.backup.enqueue")).first() is not None
            )
