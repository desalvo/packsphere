"""r311: malformed billing data cannot be dispatched or manually replayed."""

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from packsphere.db import Base, User, Tenant, LedgerEvent, OutboxEvent
from packsphere.usage_metering import record
from packsphere.outbox import validate_usage_event, requeue_dead_letter


def test_invalid_metric_cannot_be_delivered_or_requeued():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        owner = User(username="r311", password_hash="stub")
        db.add(owner)
        db.flush()
        tenant = Tenant(slug="r311", owner_id=owner.id)
        db.add(tenant)
        db.flush()
        record(db, tenant.id, "r311evt", "upload_bytes", 5)
        db.commit()
        ledger = db.scalar(select(LedgerEvent).where(LedgerEvent.event_key == "r311evt"))
        event = db.scalar(select(OutboxEvent).where(OutboxEvent.event_key == "ledger:r311evt"))
        event.dead_letter = True
        ledger.unit = "unrecognized"
        db.commit()
        with pytest.raises(ValueError, match="Outbox payload differs|metric"):
            validate_usage_event(db, event)
        with pytest.raises(ValueError, match="Outbox payload differs|metric"):
            requeue_dead_letter(db, event.id, tenant.id)
        db.refresh(event)
        assert event.dead_letter
        ledger.unit = "bytes"
        db.commit()
        assert requeue_dead_letter(db, event.id, tenant.id)
        db.refresh(event)
        assert not event.dead_letter


def test_manual_requeue_rejects_invalid_ids():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        for values in [(True, 1), (0, 1), (1, 0), ("1", 1)]:
            with pytest.raises(ValueError, match="Invalid event or tenant"):
                requeue_dead_letter(db, *values)
