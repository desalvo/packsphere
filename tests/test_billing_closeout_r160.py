from datetime import datetime, timezone
import copy
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, Tenant, User
from packsphere.billing_draft_store import create
from packsphere.billing_review import transition
from packsphere.billing_receipts import record
from packsphere.billing_closeout import closeout, verify_closeout


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(User(id=1, username="tester", password_hash="x"))
        session.add_all([Tenant(id=1, slug="alpha", owner_id=1), Tenant(id=2, slug="beta", owner_id=1)])
        session.commit()
        yield session
    engine.dispose()


def draft(db, tenant, key):
    doc, _ = create(
        db,
        tenant,
        key=key,
        slug="alpha" if tenant == 1 else "beta",
        plan="community",
        start=datetime(2026, 1, 1, tzinfo=timezone.utc),
        end=datetime(2026, 2, 1, tzinfo=timezone.utc),
        tax_rate="0",
    )
    return doc["id"]


def test_closeout_multiple_pages_tenants_and_receipts(db):
    ids = [draft(db, 1, f"k{i}") for i in range(4)]
    draft(db, 2, "other")
    transition(db, 1, ids[0], action="reviewed", actor_id=1, expected_sha256="0" * 64)
    record(db, 1, ids[0], actor_id=1, reference="transfer1", amount_minor=100)
    a = closeout(db, 1, page_size=1)
    b = closeout(db, 1, page_size=3)
    assert a == b
    assert a["count"] == 4
    assert a["summary"]["recorded_minor"] == 100
    assert verify_closeout(a)
    assert closeout(db, 2)["count"] == 1
    assert not a["fiscal_invoice"] and not a["verified_payment"]


def test_closeout_rejects_corruption(db):
    draft(db, 1, "one")
    value = closeout(db, 1)
    bad = copy.deepcopy(value)
    bad["items"][0]["expected_minor"] += 1
    with pytest.raises(ValueError, match="integrity"):
        verify_closeout(bad)
    bad = copy.deepcopy(value)
    bad["items"][0]["tenant_id"] = 2
    from packsphere.billing_receipts import digest

    bad["sha256"] = digest({k: v for k, v in bad.items() if k != "sha256"})
    with pytest.raises(ValueError, match="tenant"):
        verify_closeout(bad)


def test_closeout_limits(db):
    for kwargs in ({"page_size": 0}, {"page_size": 501}, {"max_drafts": 0}, {"max_drafts": True}):
        with pytest.raises(ValueError):
            closeout(db, 1, **kwargs)
    with pytest.raises(ValueError):
        closeout(db, True)
    draft(db, 1, "one")
    draft(db, 1, "two")
    with pytest.raises(ValueError, match="capacity"):
        closeout(db, 1, page_size=1, max_drafts=1)
