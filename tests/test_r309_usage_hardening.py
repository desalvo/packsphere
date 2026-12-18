"""Metering identity and reconciliation regression tests (r309)."""

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from packsphere.db import Base, Tenant, User, LedgerEvent, OutboxEvent
from packsphere.usage_metering import record
from packsphere.usage_reconcile import reconcile_usage


def test_outbox_key_length_is_compatible_with_postgres_column():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        for key in ("x" * 144, "", "x" * 151):
            with pytest.raises(ValueError, match="key"):
                record(db, 1, key, "upload_bytes", 1)
        for tenant in (0, -1, True, "1"):
            with pytest.raises(ValueError, match="tenant"):
                record(db, tenant, "valid", "upload_bytes", 1)
        assert record(db, 1, "x" * 143, "upload_bytes", 1)
        db.flush()
        event = db.scalar(select(OutboxEvent))
        assert len(event.event_key) == 150


def test_reconcile_rejects_invalid_ledger_and_dead_letter_delivery():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        owner = User(username="r309audit", password_hash="stub")
        db.add(owner)
        db.flush()
        tenant = Tenant(slug="r309", owner_id=owner.id)
        db.add(tenant)
        db.flush()
        record(db, tenant.id, "valid", "upload_bytes", 5)
        db.commit()
        assert reconcile_usage(db, tenant.id)["consistent"]
        ledger = db.scalar(select(LedgerEvent))
        ledger.quantity = -4
        event = db.scalar(select(OutboxEvent))
        event.dead_letter = True
        db.commit()
        report = reconcile_usage(db, tenant.id)
        assert report["invalid_ledger"] == ["valid"]
        assert report["dead_letter_outbox"] == ["ledger:valid"]
        assert not report["consistent"]
