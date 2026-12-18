import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from packsphere.db import Base, User, Tenant, LedgerEvent, OutboxEvent
from packsphere.outbox import dispatch_batch, outbox_stats


@pytest.fixture
def factory(tmp_path):
    engine = create_engine("sqlite:///" + str(tmp_path / "outbox.db"))
    Base.metadata.create_all(engine)
    sf = sessionmaker(bind=engine, expire_on_commit=False)
    with sf() as db:
        db.add(User(id=1, username="example", password_hash="x"))
        db.add(Tenant(id=1, slug="sample", owner_id=1))
        db.add(LedgerEvent(tenant_id=1, event_key="event-1", kind="upload_bytes", quantity=12, unit="bytes"))
        db.add(
            OutboxEvent(
                tenant_id=1,
                event_key="ledger:event-1",
                event_type="usage.recorded",
                payload='{"event_key":"event-1","kind":"upload_bytes","quantity":12,"unit":"bytes"}',
            )
        )
        db.commit()
    return sf


def test_delivery_idempotent(factory):
    assert outbox_stats(factory)["pending"] == 1
    assert dispatch_batch(factory) == 1
    assert dispatch_batch(factory) == 0
    assert outbox_stats(factory) == {"total": 1, "pending": 0, "delivered": 1, "dead_letter": 0}


def test_failure_leaves_pending_for_recovery(factory):
    def failed(db, event):
        raise RuntimeError("simulated crash")

    with pytest.raises(RuntimeError, match="simulated crash"):
        dispatch_batch(factory, failed)
    assert outbox_stats(factory)["pending"] == 1
    from datetime import datetime, timedelta, timezone

    assert dispatch_batch(factory, now=datetime.now(timezone.utc) + timedelta(minutes=2)) == 1


def test_integrity_rejects_tampering(factory):
    with factory() as db:
        event = db.scalar(select(OutboxEvent))
        event.payload = '{"event_key":"event-1","kind":"upload_bytes","quantity":99,"unit":"bytes"}'
        db.commit()
    with pytest.raises(ValueError, match="differs"):
        dispatch_batch(factory)
    assert outbox_stats(factory)["pending"] == 1
