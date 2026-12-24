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


def test_direct_failure_acknowledgement_is_atomic(client, tmp_path):
    headers = auth(client)
    factory = database(tmp_path)
    base = "/api/admin/jobs"
    with factory.begin() as db:
        db.add_all(
            GlobalJob(kind=kind, status=state, payload="{}", attempts=1, last_error="diagnostic")
            for kind, state in [("direct.publish", "failed"), ("backup", "failed"), ("direct.verify", "running")]
        )
    ids = [row["id"] for row in client.get(base, headers=headers).json()]
    assert client.get(base + "?limit=1&status=failed", headers=headers).json()[0]["id"] == ids[1]
    assert client.get(base + f"?before={ids[1]}", headers=headers).json()[0]["id"] == ids[2]
    for query in ("limit=101", "limit=0", "before=0", "status=bogus"):
        assert client.get(base + "?" + query, headers=headers).status_code == 422
    for job in ids[:2]:
        assert client.post(f"{base}/{job}/acknowledge", headers=headers).status_code == 409
    url = f"{base}/{ids[2]}/acknowledge"
    assert client.post(url).status_code == 401
    with patch("packsphere.operations.append_in_business_transaction", side_effect=HTTPException(503, "offline")):
        assert client.post(url, headers=headers).status_code == 503
    assert client.post(url, headers=headers).status_code == 200
    assert client.post(url, headers=headers).status_code == 409
    assert client.post(f"{base}/{ids[2]}/retry", headers=headers).status_code == 409
    with factory() as db:
        row = db.get(GlobalJob, ids[2])
        assert (row.status, row.last_error, row.attempts) == ("acknowledged", "diagnostic", 1)
        event = db.scalars(select(AuditRecord).filter_by(action="admin.job.acknowledge")).one()
        assert event.actor_id == 1 and event.resource == url
    assert client.post(f"{base}/{ids[1]}/retry", headers=headers).status_code == 200
    metrics = client.get("/metrics", headers=headers).text
    assert "packsphere_jobs_acknowledged 1" in metrics
    assert 'packsphere_alert_active{alert="failed_jobs"} 0' in metrics


def test_metrics_inventory_and_admin_scope(client, tmp_path):
    import yaml
    from ephemeral_credentials import fresh_password

    headers = auth(client)
    credentials = {"username": "guest", "password": fresh_password()}
    assert client.post("/api/users", headers=headers, json=credentials).status_code == 201
    guest = {"Authorization": "Bearer " + client.post("/api/login", json=credentials).json()["access_token"]}
    for path in ("/metrics", "/api/admin/metrics", "/api/admin/jobs"):
        assert client.get(path, headers=guest).status_code == 403
    assert client.post("/api/admin/jobs/1/acknowledge", headers=guest).status_code == 403
    with patch("packsphere.operations.shutil.disk_usage") as disk:
        disk.return_value.total = 100
        disk.return_value.free = 9
        metrics = client.get("/api/admin/metrics", headers=headers).json()
        assert metrics["indicators"]["low_space"]
        text = client.get("/metrics", headers=headers).text
        assert text.count("packsphere_alert_active{") == 6
        for key, value in metrics["indicators"].items():
            assert f'packsphere_alert_active{{alert="{key}"}} {int(value)}' in text
        disk.return_value.free = 10
        assert 'packsphere_alert_active{alert="low_space"} 0' in client.get("/metrics", headers=headers).text
    rules = yaml.safe_load((Path(__file__).parents[1] / "monitoring/prometheus-rules.yaml").read_text())
    assert rules["groups"][0]["rules"][0]["expr"] == "packsphere_alert_active == 1"
