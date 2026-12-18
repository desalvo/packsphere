"""Regression checks for r310 accounting audit integrity."""

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from packsphere.db import Base, User, Tenant, OutboxEvent
from packsphere.usage_metering import record
from packsphere.usage_reconcile import reconcile_usage


def test_reconcile_detects_foreign_tenant_outbox_and_invalid_delivery_state():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        owner = User(username="r310owner", password_hash="stub")
        db.add(owner)
        db.flush()
        first = Tenant(slug="r310first", owner_id=owner.id)
        second = Tenant(slug="r310second", owner_id=owner.id)
        db.add_all([first, second])
        db.flush()
        record(db, first.id, "r310", "upload_bytes", 10)
        db.commit()
        assert reconcile_usage(db, first.id)["consistent"]
        outbox = db.scalar(select(OutboxEvent).where(OutboxEvent.event_key == "ledger:r310"))
        outbox.tenant_id = second.id
        db.commit()
        report = reconcile_usage(db, first.id)
        assert report["cross_tenant_outbox"] == ["ledger:r310"]
        assert report["missing_outbox"] == ["ledger:r310"]
        assert not report["consistent"]
        assert reconcile_usage(db, second.id)["orphan_outbox"] == ["ledger:r310"]
        outbox.tenant_id = first.id
        outbox.delivered = True
        outbox.dead_letter = True
        outbox.attempts = -1
        db.commit()
        report = reconcile_usage(db, first.id)
        assert report["invalid_delivery_state"] == ["ledger:r310"]
        assert report["dead_letter_outbox"] == ["ledger:r310"]
        assert not report["consistent"]


def test_idempotent_retry_requires_matching_outbox_pair():
    import pytest

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        owner = User(username="r310retry", password_hash="stub")
        db.add(owner)
        db.flush()
        tenant = Tenant(slug="r310retry", owner_id=owner.id)
        db.add(tenant)
        db.flush()
        assert record(db, tenant.id, "retry", "upload_bytes", 4)
        db.commit()
        assert record(db, tenant.id, "retry", "upload_bytes", 4) is False
        outbox = db.scalar(select(OutboxEvent).where(OutboxEvent.event_key == "ledger:retry"))
        outbox.payload = '{"bad": true}'
        db.commit()
        with pytest.raises(ValueError, match="payload mismatch"):
            record(db, tenant.id, "retry", "upload_bytes", 4)
        db.delete(outbox)
        db.commit()
        with pytest.raises(ValueError, match="pair missing"):
            record(db, tenant.id, "retry", "upload_bytes", 4)
