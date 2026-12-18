from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from packsphere.db import Base, Tenant, User, LedgerEvent, OutboxEvent
from packsphere.usage_metering import record
from packsphere.usage_reconcile import reconcile_usage


def test_usage_reconcile_detects_all_pair_faults():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        u = User(username="audit", password_hash="stub")
        db.add(u)
        db.flush()
        t = Tenant(slug="audit", owner_id=u.id)
        db.add(t)
        db.flush()
        assert record(db, t.id, "a", "upload_bytes", 12)
        db.commit()
        assert reconcile_usage(db, t.id)["consistent"]
        db.add(LedgerEvent(tenant_id=t.id, event_key="missing", kind="upload_bytes", quantity=1, unit="bytes"))
        db.commit()
        report = reconcile_usage(db, t.id)
        assert report["missing_outbox"] == ["ledger:missing"]
        evt = db.scalar(select(OutboxEvent).where(OutboxEvent.event_key == "ledger:a"))
        evt.payload = '{"broken":true}'
        db.commit()
        assert reconcile_usage(db, t.id)["invalid_outbox"]
        assert not reconcile_usage(db, t.id)["consistent"]


def test_usage_reconcile_tenant_isolation():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        u = User(username="audit2", password_hash="stub")
        db.add(u)
        db.flush()
        tenants = [Tenant(slug="tenant" + str(i), owner_id=u.id) for i in range(2)]
        db.add_all(tenants)
        db.flush()
        record(db, tenants[0].id, "isolation", "upload_bytes", 3)
        db.commit()
        assert reconcile_usage(db, tenants[1].id)["consistent"]
        assert reconcile_usage(db, tenants[1].id)["ledger_count"] == 0


def test_storage_metering_rejects_future_hours(tmp_path):
    from datetime import datetime, timedelta, timezone
    from packsphere.storage_metering import sample_hour
    from pytest import raises

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        with raises(ValueError, match="future"):
            sample_hour(db, tmp_path, datetime.now(timezone.utc) + timedelta(days=2))
