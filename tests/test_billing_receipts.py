from datetime import datetime, timezone
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, Tenant, User, BillingReceiptEvidence
from packsphere.billing_draft_store import create
from packsphere.billing_review import transition
from packsphere.billing_receipts import record, reconcile


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(User(id=1, username="admin", password_hash="x"))
        db.add_all([Tenant(id=1, slug="a", owner_id=1), Tenant(id=2, slug="b", owner_id=1)])
        db.commit()
        yield db
    engine.dispose()


def draft(db):
    item, _ = create(
        db,
        1,
        key="receipt-1",
        slug="a",
        plan="community",
        start=datetime(2026, 1, 1, tzinfo=timezone.utc),
        end=datetime(2026, 2, 1, tzinfo=timezone.utc),
        tax_rate="0",
    )
    return item["id"]


def test_receipt_lifecycle_and_idempotency(db):
    did = draft(db)
    with pytest.raises(ValueError, match="reviewed"):
        record(db, 1, did, actor_id=1, reference="tx-1", amount_minor=100)
    transition(db, 1, did, action="reviewed", actor_id=1, expected_sha256="0" * 64)
    a = record(db, 1, did, actor_id=1, reference="tx-1", amount_minor=100)
    b = record(db, 1, did, actor_id=1, reference="tx-1", amount_minor=100)
    assert a == b and a["recorded_minor"] == 100 and not a["verified_payment"]
    with pytest.raises(ValueError, match="already used"):
        record(db, 1, did, actor_id=1, reference="tx-1", amount_minor=101)


def test_cross_tenant_and_bad_inputs(db):
    did = draft(db)
    with pytest.raises(LookupError):
        reconcile(db, 2, did)
    with pytest.raises(LookupError):
        record(db, 2, did, actor_id=1, reference="r", amount_minor=1)
    for value in (0, -1, True, 1.5):
        with pytest.raises(ValueError):
            record(db, 1, did, actor_id=1, reference="r", amount_minor=value)


def test_tamper_detection(db):
    did = draft(db)
    transition(db, 1, did, action="reviewed", actor_id=1, expected_sha256="0" * 64)
    record(db, 1, did, actor_id=1, reference="bank-42", amount_minor=200)
    row = db.query(BillingReceiptEvidence).one()
    row.amount_minor = 300
    db.commit()
    with pytest.raises(ValueError, match="integrity"):
        reconcile(db, 1, did)
