from datetime import datetime, timezone
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, Tenant, User, BillingDraftRecord
from packsphere.billing_draft_store import create, read_record


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(User(id=1, username="admin", password_hash="x"))
        session.add_all([Tenant(id=1, slug="one", owner_id=1), Tenant(id=2, slug="two", owner_id=1)])
        session.commit()
        yield session
    engine.dispose()


def args(key="request-1"):
    return dict(
        key=key,
        slug="one",
        plan="community",
        start=datetime(2026, 1, 1, tzinfo=timezone.utc),
        end=datetime(2026, 2, 1, tzinfo=timezone.utc),
        tax_rate="0",
    )


def test_idempotent_immutable_snapshot(db):
    first, created = create(db, 1, **args())
    second, created2 = create(db, 1, **args())
    assert created and not created2 and first["id"] == second["id"]
    assert not first["payable"] and first["document"]["billable"] is False
    assert db.query(BillingDraftRecord).count() == 1


def test_reusing_key_different_period_rejected(db):
    create(db, 1, **args())
    with pytest.raises(ValueError, match="reused"):
        create(db, 1, **{**args(), "tax_rate": "10"})


def test_cross_tenant_keys_independent(db):
    create(db, 1, **args())
    result, created = create(db, 2, **{**args(), "slug": "two"})
    assert created and result["document"]["tenant"] == "two"


def test_corrupted_record_rejected(db):
    result, _ = create(db, 1, **args())
    row = db.get(BillingDraftRecord, result["id"])
    row.payload_json = row.payload_json.replace("NON_FISCAL_PREVIEW", "INVOICE")
    with pytest.raises(ValueError, match="integrity"):
        read_record(row)


def test_invalid_key(db):
    with pytest.raises(ValueError, match="key"):
        create(db, 1, **args("../bad"))
