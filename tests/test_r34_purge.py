from datetime import datetime, timezone, timedelta
from packsphere.audit import event, purge, configure, page, query
from packsphere.db import Base, AuditRecord, make_engine, session_factory
from packsphere.config import Settings
from sqlalchemy import select
from test_core import client, auth


def test_purge_date_count_and_preview(tmp_path):
    settings = Settings(database_url=f"sqlite:///{tmp_path}/audit.db", jwt_secret="a" * 64, storage_root=str(tmp_path))
    engine = make_engine(settings)
    Base.metadata.create_all(engine)
    with session_factory(engine)() as db:
        configure(db, days=30, page_size=7)
        for i in range(6):
            r = event(db, actor_id=None, action="test", resource=f"/{i}", method="GET", status_code=200)
            r.occurred_at = datetime.now(timezone.utc) - timedelta(days=i * 10)
            db.commit()
        assert purge(db, dry_run=True, keep_latest=2)["eligible"] == 4
        assert page(db, query(db))["total"] == 6
        assert purge(db, keep_latest=2, batch_size=1)["deleted"] == 1
        assert purge(db, keep_latest=2, batch_size=10)["deleted"] == 3
        assert page(db, query(db))["total"] == 2
        assert purge(db, dry_run=True, before=datetime.now(timezone.utc) - timedelta(days=5))["eligible"] == 1
        assert purge(db, before=datetime.now(timezone.utc) - timedelta(days=5))["deleted"] == 1
        assert page(db, query(db))["total"] == 1
    engine.dispose()


def test_bad_purge_arguments_and_retention_independence(client):
    headers = auth(client)
    assert (
        client.patch(
            "/api/admin/audit/settings", headers=headers, json={"retention_days": 60, "page_size": 5}
        ).status_code
        == 200
    )
    for qs in [
        "keep_latest=-1",
        "batch_size=0",
        "batch_size=5001",
        "before=2035-01-01T00:00:00Z",
        "before=2020-01-01T00:00:00",
        "before=2020-01-01T00:00:00Z&keep_latest=3",
    ]:
        assert client.post("/api/admin/audit/purge?" + qs, headers=headers).status_code == 422
    assert client.post("/api/admin/audit/purge?keep_latest=0&dry_run=true", headers=headers).status_code == 200
    assert client.get("/api/admin/audit/settings", headers=headers).json() == {"retention_days": 60, "page_size": 5}
