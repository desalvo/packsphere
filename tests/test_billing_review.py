from datetime import datetime, timezone
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, Tenant, User, BillingReviewEvent
from packsphere.billing_draft_store import create
from packsphere.billing_review import history, transition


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


def prepare(db):
    return create(
        db,
        1,
        key="review-1",
        slug="a",
        plan="community",
        start=datetime(2026, 1, 1, tzinfo=timezone.utc),
        end=datetime(2026, 2, 1, tzinfo=timezone.utc),
        tax_rate="0",
    )[0]["id"]


def test_review_lifecycle(db):
    draft_id = prepare(db)
    first = history(db, 1, draft_id)
    reviewed = transition(db, 1, draft_id, action="reviewed", actor_id=1, expected_sha256=first["head_sha256"])
    assert reviewed["state"] == "reviewed" and not reviewed["payable"]
    voided = transition(db, 1, draft_id, action="void", actor_id=1, expected_sha256=reviewed["head_sha256"])
    assert voided["state"] == "void" and len(voided["events"]) == 2
    with pytest.raises(ValueError, match="state transition"):
        transition(db, 1, draft_id, action="reviewed", actor_id=1, expected_sha256=voided["head_sha256"])


def test_stale_revision_rejected(db):
    draft_id = prepare(db)
    zero = history(db, 1, draft_id)["head_sha256"]
    transition(db, 1, draft_id, action="reviewed", actor_id=1, expected_sha256=zero)
    with pytest.raises(ValueError, match="concurrent"):
        transition(db, 1, draft_id, action="void", actor_id=1, expected_sha256=zero)


def test_cross_tenant_hidden(db):
    draft_id = prepare(db)
    with pytest.raises(LookupError):
        history(db, 2, draft_id)
    with pytest.raises(LookupError):
        transition(db, 2, draft_id, action="reviewed", actor_id=1, expected_sha256="0" * 64)


def test_event_tampering_fail_closed(db):
    draft_id = prepare(db)
    transition(db, 1, draft_id, action="reviewed", actor_id=1, expected_sha256="0" * 64)
    row = db.query(BillingReviewEvent).one()
    row.action = "void"
    db.commit()
    with pytest.raises(ValueError, match="integrity"):
        history(db, 1, draft_id)
