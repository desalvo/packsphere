from datetime import datetime, timezone
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, Tenant, User, BillingDraftRecord
from packsphere.billing_draft_store import create
from packsphere.billing_reconciliation import reconcile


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


def add(db, tenant, key):
    return create(
        db,
        tenant,
        key=key,
        slug="one" if tenant == 1 else "two",
        plan="community",
        start=datetime(2026, 1, 1, tzinfo=timezone.utc),
        end=datetime(2026, 2, 1, tzinfo=timezone.utc),
        tax_rate="0",
    )


def test_tenant_isolation_paging_and_digest(db):
    add(db, 1, "a")
    add(db, 2, "b")
    add(db, 1, "c")
    first = reconcile(db, 1, limit=1)
    second = reconcile(db, 1, after_id=first["next_after_id"])
    assert first["count"] == second["count"] == 1
    assert first["next_after_id"] is not None and second["next_after_id"] is None
    assert first == reconcile(db, 1, limit=1)
    assert all(item["document"]["tenant"] == "one" for item in first["items"] + second["items"])
    assert not first["fiscal"] and not first["payable"]


def test_corruption_fails_closed(db):
    record, _ = add(db, 1, "a")
    row = db.get(BillingDraftRecord, record["id"])
    row.document_sha256 = "0" * 64
    with pytest.raises(ValueError, match="integrity"):
        reconcile(db, 1)


@pytest.mark.parametrize("after,limit", [(-1, 10), (0, 0), (0, 501), ("1", 10), (True, 10)])
def test_bad_paging(db, after, limit):
    with pytest.raises(ValueError):
        reconcile(db, 1, after_id=after, limit=limit)
