from datetime import datetime, timezone
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, Tenant, User, BillingReceiptEvidence
from packsphere.billing_draft_store import create
from packsphere.billing_review import transition
from packsphere.billing_receipts import record
from packsphere.billing_settlement import settlement


@pytest.fixture
def data():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(User(id=1, username="operator", password_hash="x"))
        db.add_all([Tenant(id=1, slug="alpha", owner_id=1), Tenant(id=2, slug="beta", owner_id=1)])
        db.commit()
        draft, _ = create(
            db,
            1,
            key="settlement",
            slug="alpha",
            plan="community",
            start=datetime(2026, 1, 1, tzinfo=timezone.utc),
            end=datetime(2026, 2, 1, tzinfo=timezone.utc),
            tax_rate="0",
        )
        yield db, draft["id"]
    engine.dispose()


def test_settlement_complete_partial_and_foreign_currency(data):
    db, did = data
    initial = settlement(db, 1, did)
    assert initial["administrative_status"] == "draft"
    assert not initial["verified_payment"]
    transition(db, 1, did, action="reviewed", actor_id=1, expected_sha256="0" * 64)
    none = settlement(db, 1, did)
    assert none["administrative_status"] == "no_evidence"
    record(db, 1, did, actor_id=1, reference="transfer1", amount_minor=123, currency="EUR")
    recorded = settlement(db, 1, did)
    assert recorded["recorded_minor"] == 123
    assert recorded["sha256"] == settlement(db, 1, did)["sha256"]
    record(db, 1, did, actor_id=1, reference="transfer2", amount_minor=500, currency="USD")
    mismatch = settlement(db, 1, did)
    assert mismatch["unmatched_currency_minor"] == {"USD": 500}
    assert mismatch["recorded_minor"] == 123
    assert mismatch["administrative_status"] == "currency_review_required"


def test_settlement_tenant_and_tamper(data):
    db, did = data
    with pytest.raises(LookupError):
        settlement(db, 2, did)
    transition(db, 1, did, action="reviewed", actor_id=1, expected_sha256="0" * 64)
    record(db, 1, did, actor_id=1, reference="receipt", amount_minor=200)
    row = db.query(BillingReceiptEvidence).one()
    row.amount_minor = 300
    db.commit()
    with pytest.raises(ValueError, match="integrity"):
        settlement(db, 1, did)
