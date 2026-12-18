from datetime import datetime, timezone
import hashlib
import json
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, Tenant, User, BillingDraftRecord, BillingReviewEvent
from packsphere.billing_draft_store import create
from packsphere.billing_review import transition, history
from packsphere.billing_document import build_document, export_json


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


def prepare(db):
    row, _ = create(
        db,
        1,
        key="doc-1",
        slug="a",
        plan="community",
        start=datetime(2026, 1, 1, tzinfo=timezone.utc),
        end=datetime(2026, 2, 1, tzinfo=timezone.utc),
        tax_rate="0",
    )
    return row["id"]


def test_reviewed_document_is_repeatable_and_non_fiscal(db):
    pk = prepare(db)
    with pytest.raises(ValueError, match="reviewed"):
        build_document(db, 1, pk)
    transition(db, 1, pk, action="reviewed", actor_id=1, expected_sha256="0" * 64)
    left = build_document(db, 1, pk)
    right = build_document(db, 1, pk)
    assert left == right
    assert left["data"]["fiscal_invoice"] is False
    assert left["data"]["payment_instruction"] is False
    assert (
        left["sha256"]
        == hashlib.sha256(
            json.dumps(left["data"], sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        ).hexdigest()
    )
    assert json.loads(export_json(db, 1, pk))["sha256"] == left["sha256"]


def test_void_and_cross_tenant_rejected(db):
    pk = prepare(db)
    with pytest.raises(LookupError):
        build_document(db, 2, pk)
    reviewed = transition(db, 1, pk, action="reviewed", actor_id=1, expected_sha256="0" * 64)
    transition(db, 1, pk, action="void", actor_id=1, expected_sha256=reviewed["head_sha256"])
    with pytest.raises(ValueError, match="reviewed"):
        build_document(db, 1, pk)


def test_tampered_source_or_history_rejected(db):
    pk = prepare(db)
    transition(db, 1, pk, action="reviewed", actor_id=1, expected_sha256="0" * 64)
    record = db.query(BillingDraftRecord).one()
    record.payload_json = "{}"
    db.commit()
    with pytest.raises(ValueError, match="integrity"):
        build_document(db, 1, pk)
    db.refresh(record)
    # Restore original payload via a separate untouched draft rather than bypass integrity.
    record.payload_json = json.dumps({"sha256": "invalid"})
    db.commit()
    with pytest.raises(ValueError):
        build_document(db, 1, pk)
