"""Regression for retry state, audit, and lease metadata atomicity."""

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient
from ephemeral_credentials import TEST_PASSWORD
from packsphere.app import create_app
from packsphere.config import Settings
from packsphere.db import GlobalJob, AuditRecord


def test_retry_resets_lease_and_audits_once(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'retry.db'}",
        storage_root=str(tmp_path / "storage"),
        jwt_secret="x" * 48,
        bootstrap_password=TEST_PASSWORD,
    )
    with TestClient(create_app(settings)) as client:
        token = client.post("/api/login", json={"username": "admin", "password": TEST_PASSWORD}).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        job_id = client.post("/api/admin/jobs/backup", headers=headers).json()["job_id"]
        engine = create_engine(settings.database_url)
        with Session(engine) as db:
            row = db.get(GlobalJob, job_id)
            row.status = "failed"
            row.attempts = 2
            row.last_error = "old failure"
            row.lease_token = "stale-token"
            row.started_at = row.created_at
            row.finished_at = row.created_at
            db.commit()
        response = client.post(f"/api/admin/jobs/{job_id}/retry", headers=headers)
        assert response.status_code == 200, response.text
        assert client.post(f"/api/admin/jobs/{job_id}/retry", headers=headers).status_code == 409
        with Session(engine) as db:
            row = db.get(GlobalJob, job_id)
            assert (row.status, row.attempts, row.last_error, row.lease_token, row.started_at, row.finished_at) == (
                "queued",
                0,
                None,
                None,
                None,
                None,
            )
            records = list(db.scalars(select(AuditRecord).where(AuditRecord.action == "admin.job.retry")))
            assert len(records) == 1
