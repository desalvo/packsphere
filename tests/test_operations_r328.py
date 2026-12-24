from datetime import timedelta
import hashlib
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
import pytest
from sqlalchemy import select
from packsphere.audit import event, unresolved_intents
from packsphere.config import Settings
from packsphere.db import AuditRecord, GlobalJob, make_engine, session_factory
from packsphere.jobqueue import claim, enqueue, finish, lease_now
from packsphere.operations import immediate
from test_core import auth


def database(tmp_path):
    return session_factory(make_engine(Settings(database_url=f"sqlite:///{tmp_path / 'test.db'}")))


def test_queue_direct_admission_cancel_and_expiry(client, tmp_path):
    headers = auth(client)
    factory = database(tmp_path)
    assert (
        client.patch("/api/admin/settings/limits", headers=headers, json={"max_concurrent_jobs": 1}).status_code == 200
    )
    with immediate(factory, 1, "publish"):
        queued = client.post("/api/admin/jobs/backup", headers=headers).json()["job_id"]
        with factory() as db:
            assert claim(db) is None
        with patch("packsphere.app.create_backup") as create:
            response = client.post("/api/admin/backups", headers=headers)
            assert response.status_code == 429
            create.assert_not_called()
        assert client.get("/api/admin/metrics", headers=headers).json()["jobs"]["running"] == 1
        assert client.post(f"/api/admin/jobs/{queued}/cancel", headers=headers).status_code == 200
        assert client.post(f"/api/admin/jobs/{queued}/cancel", headers=headers).status_code == 409
    with factory() as db:
        assert claim(db) is None
        jid = enqueue(db, "mirror", {})
        job = claim(db)
        with pytest.raises(HTTPException) as exc:
            with immediate(factory, 1, "backup"):
                pytest.fail("capacity exceeded")
        assert exc.value.status_code == 429
        assert finish(db, jid, token=job.lease_token)
        stale = GlobalJob(
            kind="direct.publish",
            payload="{}",
            status="running",
            attempts=1,
            lease_until=lease_now(db) - timedelta(seconds=5),
        )
        db.add(stale)
        db.commit()
        assert claim(db) is None
        assert db.get(GlobalJob, stale.id).status == "failed"
        assert client.post(f"/api/admin/jobs/{stale.id}/retry", headers=headers).status_code == 409
    assert client.get("/metrics").status_code == 401
    assert "packsphere_jobs_cancelled 1" in client.get("/metrics", headers=headers).text
    result = client.get("/api/admin/metrics", headers=headers).json()
    assert result["jobs"]["failed"] == 1 and "failed_jobs" in result["alerts"]


def test_audit_registry_and_review(client, tmp_path):
    headers = auth(client)
    cred = client.post(
        "/api/tenants/default/credentials",
        headers=headers,
        json={"label": "CI", "scope": "publish", "lifetime_minutes": 5},
    ).json()
    blob = b"test layer"
    req = client.post(
        "/v2/default/project/blobs/uploads/?digest=sha256:" + hashlib.sha256(blob).hexdigest(),
        headers={"Authorization": "Bearer " + cred["token"]},
        content=blob,
    )
    assert req.status_code == 201
    factory = database(tmp_path)
    with factory.begin() as db:
        outcome = db.scalar(select(AuditRecord).filter_by(action="oci.post"))
        assert outcome and outcome.actor_id == 1 and outcome.tenant_id == 1 and outcome.status_code == 201
        assert db.scalar(select(AuditRecord).filter_by(request_id=outcome.request_id[:-8] + ":intent"))
        intent = event(
            db,
            actor_id=None,
            action="security.preflight",
            method="POST",
            status_code=200,
            resource="/api/admin/<resource>",
            request_id="d" * 28 + ":intent",
            commit=False,
        )
        intent.occurred_at = lease_now(db) - timedelta(hours=1)
    pending = "/api/admin/audit/unresolved"
    assert client.get(pending, headers=headers).json()[0]["id"] == intent.id
    assert client.get("/api/admin/metrics", headers=headers).json()["audit"]["unresolved"] == 1
    url = f"{pending}/{intent.id}/review?decision=indeterminate"
    assert client.post(url, headers=headers).status_code == 200
    assert client.post(url, headers=headers).status_code == 409
    assert client.get(pending, headers=headers).json() == []
    with factory() as db:
        assert unresolved_intents(db)["count"] == 0


def test_backup_verify_and_alert(client, tmp_path):
    headers = auth(client)
    res = client.post("/api/admin/backups", headers=headers)
    assert res.status_code == 201, res.text
    url = "/api/admin/backups/" + str(res.json()["id"]) + "/verify"
    assert client.get(url, headers=headers).json()["verified"]
    files = list(Path(tmp_path / "storage/backup").glob("*"))
    assert files
    files[0].write_bytes(b"synthetic-damage")
    assert client.get(url, headers=headers).status_code == 409
