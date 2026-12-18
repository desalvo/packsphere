from datetime import datetime, timezone
import hashlib
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, User, Tenant, BillingReviewEvent, BillingDraftRecord
from packsphere.billing_draft_store import create
from packsphere.billing_review import transition
from packsphere.billing_audit import audit_snapshot, audit_csv


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(User(id=1, username="admin", password_hash="x"))
        session.add_all([Tenant(id=1, slug="a", owner_id=1), Tenant(id=2, slug="b", owner_id=1)])
        session.commit()
        yield session
    engine.dispose()


def draft(db, tenant, key):
    return create(
        db,
        tenant,
        key=key,
        slug="a" if tenant == 1 else "b",
        plan="community",
        start=datetime(2026, 1, 1, tzinfo=timezone.utc),
        end=datetime(2026, 2, 1, tzinfo=timezone.utc),
        tax_rate="0",
    )[0]["id"]


def test_review_audit_and_csv(db):
    a = draft(db, 1, "first")
    transition(db, 1, a, action="reviewed", actor_id=1, expected_sha256="0" * 64)
    result = audit_snapshot(db, 1)
    assert result["count"] == 1 and result["items"][0]["state"] == "reviewed"
    assert result["items"][0]["review_events"] == 1 and not result["payable"]
    exported = audit_csv(result)
    assert exported["sha256"] == hashlib.sha256(exported["data"]).hexdigest()
    assert b"reviewed" in exported["data"]


def test_tenant_isolation_and_stable_watermark(db):
    a = draft(db, 1, "one")
    draft(db, 2, "other")
    first = audit_snapshot(db, 1)
    draft(db, 1, "two")
    repeat = audit_snapshot(db, 1, through_id=a)
    assert repeat == first
    assert audit_snapshot(db, 2)["count"] == 1


def test_tampered_draft_fails_closed(db):
    draft(db, 1, "one")
    row = db.query(BillingDraftRecord).one()
    row.document_sha256 = "a" * 64
    db.commit()
    with pytest.raises(ValueError, match="integrity"):
        audit_snapshot(db, 1)


def test_tampered_review_fails_closed(db):
    a = draft(db, 1, "one")
    transition(db, 1, a, action="reviewed", actor_id=1, expected_sha256="0" * 64)
    row = db.query(BillingReviewEvent).one()
    row.action = "void"
    db.commit()
    with pytest.raises(ValueError, match="integrity"):
        audit_snapshot(db, 1)


def test_invalid_and_bounded(db):
    draft(db, 1, "one")
    with pytest.raises(ValueError):
        audit_snapshot(db, 1, through_id=999)
    with pytest.raises(ValueError):
        audit_snapshot(db, 1, limit=0)
    with pytest.raises(ValueError, match="exceeds limit"):
        audit_snapshot(db, 1, limit=1) if draft(db, 1, "two") else None
