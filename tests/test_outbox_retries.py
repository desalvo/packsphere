from datetime import datetime, timedelta, timezone
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from packsphere.db import Base, User, Tenant, LedgerEvent, OutboxEvent
from packsphere.outbox import dispatch_batch, outbox_stats, requeue_dead_letter


def factory(tmp_path):
    engine = create_engine("sqlite:///" + str(tmp_path / "retry.db"))
    Base.metadata.create_all(engine)
    sf = sessionmaker(bind=engine, expire_on_commit=False)
    with sf() as db:
        db.add(User(id=1, username="example", password_hash="x"))
        db.add(Tenant(id=1, slug="example", owner_id=1))
        db.add(LedgerEvent(tenant_id=1, event_key="x", kind="upload_bytes", quantity=1, unit="bytes"))
        db.add(
            OutboxEvent(
                tenant_id=1,
                event_key="ledger:x",
                event_type="usage.recorded",
                payload='{"event_key":"x","kind":"upload_bytes","quantity":1,"unit":"bytes"}',
            )
        )
        db.commit()
    return sf


def test_retry_backoff_and_dead_letter(tmp_path):
    sf = factory(tmp_path)
    now = datetime(2026, 10, 13, tzinfo=timezone.utc)

    def fail(db, event):
        raise RuntimeError("simulated failure")

    assert dispatch_batch(sf, fail, now=now, max_attempts=2, raise_on_error=False) == 0
    with sf() as db:
        item = db.scalar(select(OutboxEvent))
        assert item.attempts == 1 and not item.dead_letter
    assert dispatch_batch(sf, fail, now=now, max_attempts=2, raise_on_error=False) == 0
    assert dispatch_batch(sf, fail, now=now + timedelta(seconds=15), max_attempts=2, raise_on_error=False) == 0
    assert outbox_stats(sf)["dead_letter"] == 1
    with sf() as db:
        assert not requeue_dead_letter(db, 1, 999)
        assert requeue_dead_letter(db, 1, 1)
    assert dispatch_batch(sf) == 1
    assert outbox_stats(sf)["delivered"] == 1


def test_handler_writes_rolled_back_on_failure(tmp_path):
    sf = factory(tmp_path)

    def bad(db, event):
        db.add(LedgerEvent(tenant_id=1, event_key="should-not-persist", kind="upload_bytes", quantity=1, unit="bytes"))
        db.flush()
        raise RuntimeError("fail after insert")

    dispatch_batch(sf, bad, raise_on_error=False)
    with sf() as db:
        assert db.scalar(select(LedgerEvent).where(LedgerEvent.event_key == "should-not-persist")) is None
