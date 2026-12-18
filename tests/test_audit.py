from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from test_core import client, auth
from packsphere.db import AuditRecord
from packsphere.audit import event, purge, export_csv, query, configure, page


def test_admin_audit_access_filters_and_csv(client):
    headers = auth(client)
    assert client.post("/api/tenants", headers=headers, json={"slug": "audited"}).status_code == 201
    assert client.post("/api/login", json={"username": "admin", "password": "bad"}).status_code == 401
    result = client.get("/api/admin/audit", headers=headers)
    assert result.status_code == 200
    assert result.json()["total"] >= 3
    assert result.json()["page_size"] == 10
    assert all("password" not in str(row) for row in result.json()["records"])
    failed = client.get("/api/admin/audit?outcome=denied&action=auth.login", headers=headers)
    assert failed.status_code == 200 and failed.json()["total"] >= 1
    search = client.get("/api/admin/audit?q=tenants", headers=headers)
    assert search.status_code == 200 and search.json()["total"] >= 1
    csv_result = client.get("/api/admin/audit/export", headers=headers)
    assert csv_result.status_code == 200 and "request_id" in csv_result.text
    assert "StrongPassword123!" not in csv_result.text
    assert client.get("/api/admin/audit?page_size=101", headers=headers).status_code == 422
    assert client.get("/api/admin/audit?page=0", headers=headers).status_code == 422


def test_admin_settings_and_manual_purge(client):
    headers = auth(client)
    assert client.get("/api/admin/audit/settings", headers=headers).json() == {"retention_days": 365, "page_size": 10}
    assert (
        client.patch(
            "/api/admin/audit/settings", headers=headers, json={"retention_days": 15, "page_size": 2}
        ).status_code
        == 200
    )
    assert client.patch("/api/admin/audit/settings", headers=headers, json={"retention_days": 0}).status_code == 422
    assert client.patch("/api/admin/audit/settings", headers=headers, json={"page_size": 101}).status_code == 422
    assert client.get("/api/admin/audit", headers=headers).json()["page_size"] == 2
    assert client.post("/api/admin/audit/purge?dry_run=true", headers=headers).status_code == 200
    assert client.post("/api/admin/audit/purge?dry_run=false", headers=headers).status_code == 200


def test_only_admin_can_read_audit(client):
    admin = auth(client)
    assert (
        client.post(
            "/api/users", headers=admin, json={"username": "ordinary", "password": "LongPassword123!"}
        ).status_code
        == 201
    )
    bearer = client.post("/api/login", json={"username": "ordinary", "password": "LongPassword123!"}).json()[
        "access_token"
    ]
    hdr = {"Authorization": "Bearer " + bearer}
    for method, path in [
        ("get", "/api/admin/audit"),
        ("get", "/api/admin/audit/settings"),
        ("get", "/api/admin/audit/export"),
        ("post", "/api/admin/audit/purge"),
        ("patch", "/api/admin/audit/settings"),
    ]:
        assert (
            getattr(client, method)(path, headers=hdr, **({"json": {}} if method == "patch" else {})).status_code == 403
        )
    assert client.get("/api/admin/audit").status_code == 401


def test_audit_retention_and_csv_injection(tmp_path):
    from packsphere.db import Base, make_engine, session_factory
    from packsphere.config import Settings

    settings = Settings(
        database_url=f"sqlite:///{tmp_path}/audit.db",
        jwt_secret="super-long-secret-value-for-testing-0123456789",
        storage_root=str(tmp_path),
    )
    engine = make_engine(settings)
    Base.metadata.create_all(engine)
    factory = session_factory(engine)
    with factory() as db:
        event(db, actor_id=None, action="test", resource="=cmd", method="POST", status_code=403)
        data = db.scalars(select(AuditRecord)).first()
        data.occurred_at = datetime.now(timezone.utc) - timedelta(days=400)
        db.commit()
        assert "'=cmd" in export_csv(db, query(db))
        assert purge(db, dry_run=True)["eligible"] == 1
        assert purge(db, dry_run=False)["deleted"] == 1
        assert page(db, query(db))["total"] == 0
    engine.dispose()
