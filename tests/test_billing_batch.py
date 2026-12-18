import pytest
from datetime import datetime, timezone
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from packsphere.db import Base, Tenant, User, BillingReceiptEvidence
from packsphere.billing_draft_store import create
from packsphere.billing_review import transition
from packsphere.billing_receipts import record_batch, reconcile


@pytest.fixture
def ready():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(User(id=1, username="admin", password_hash="x"))
        db.add_all([Tenant(id=1, slug="a", owner_id=1), Tenant(id=2, slug="b", owner_id=1)])
        db.commit()
        item, _ = create(
            db,
            1,
            key="bulk-1",
            slug="a",
            plan="community",
            start=datetime(2026, 1, 1, tzinfo=timezone.utc),
            end=datetime(2026, 2, 1, tzinfo=timezone.utc),
            tax_rate="0",
        )
        did = item["id"]
        reviewed = transition(db, 1, did, action="reviewed", actor_id=1, expected_sha256="0" * 64)
        yield db, did, reviewed["head_sha256"]
    engine.dispose()


def entries():
    return [
        {"reference": "bank-a", "amount_minor": 123, "currency": "EUR", "source": "bank"},
        {"reference": "bank-b", "amount_minor": 456, "currency": "EUR", "source": "bank"},
    ]


def test_atomic_batch_replay(ready):
    db, did, sha = ready
    result = record_batch(db, 1, did, actor_id=1, entries=entries(), expected_review_sha256=sha)
    assert result["batch_new_records"] == 2 and result["recorded_minor"] == 579
    repeat = record_batch(db, 1, did, actor_id=1, entries=entries(), expected_review_sha256=sha)
    assert repeat["batch_new_records"] == 0 and repeat["batch_replayed_records"] == 2
    assert len(db.scalars(select(BillingReceiptEvidence)).all()) == 2


def test_batch_all_or_nothing(ready):
    db, did, sha = ready
    invalid = entries()
    invalid[1]["amount_minor"] = -1
    with pytest.raises(ValueError):
        record_batch(db, 1, did, actor_id=1, entries=invalid, expected_review_sha256=sha)
    assert not db.scalars(select(BillingReceiptEvidence)).all()
    conflict = entries()
    conflict.append(dict(entries()[0], amount_minor=888))
    with pytest.raises(ValueError):
        record_batch(db, 1, did, actor_id=1, entries=conflict, expected_review_sha256=sha)
    assert not db.scalars(select(BillingReceiptEvidence)).all()


def test_review_guard_and_tenant_guard(ready):
    db, did, sha = ready
    with pytest.raises(ValueError):
        record_batch(db, 1, did, actor_id=1, entries=entries(), expected_review_sha256="0" * 64)
    with pytest.raises(LookupError):
        record_batch(db, 2, did, actor_id=1, entries=entries(), expected_review_sha256=sha)
    assert not db.scalars(select(BillingReceiptEvidence)).all()


def test_reject_tampered_existing_reference(ready):
    db, did, sha = ready
    record_batch(db, 1, did, actor_id=1, entries=entries(), expected_review_sha256=sha)
    row = db.scalar(select(BillingReceiptEvidence).where(BillingReceiptEvidence.reference == "bank-a"))
    row.amount_minor = 222
    db.commit()
    with pytest.raises(ValueError):
        record_batch(db, 1, did, actor_id=1, entries=entries(), expected_review_sha256=sha)


def test_preview_is_read_only_and_commit_is_approved(ready):
    from packsphere.billing_receipts import preview_batch

    db, did, sha = ready
    plan = preview_batch(db, 1, did, actor_id=1, entries=entries(), expected_review_sha256=sha)
    assert plan["new_count"] == 2 and plan["replay_count"] == 0
    assert not db.scalars(select(BillingReceiptEvidence)).all()
    saved = record_batch(
        db, 1, did, actor_id=1, entries=entries(), expected_review_sha256=sha, expected_preview_sha256=plan["sha256"]
    )
    assert saved["approved_preview_sha256"] == plan["sha256"]
    revised = preview_batch(db, 1, did, actor_id=1, entries=entries(), expected_review_sha256=sha)
    assert revised["new_count"] == 0 and revised["replay_count"] == 2
    assert revised["sha256"] != plan["sha256"]


def test_reject_stale_preview_without_writing(ready):
    from packsphere.billing_receipts import preview_batch

    db, did, sha = ready
    plan = preview_batch(db, 1, did, actor_id=1, entries=entries(), expected_review_sha256=sha)
    altered = entries()
    altered[0]["amount_minor"] += 1
    with pytest.raises(ValueError, match="preview changed"):
        record_batch(
            db, 1, did, actor_id=1, entries=altered, expected_review_sha256=sha, expected_preview_sha256=plan["sha256"]
        )
    assert not db.scalars(select(BillingReceiptEvidence)).all()


def test_unrelated_corrupt_evidence_rejects_entire_batch(ready):
    from packsphere.billing_receipts import preview_batch

    db, did, sha = ready
    record_batch(db, 1, did, actor_id=1, entries=entries(), expected_review_sha256=sha)
    row = db.scalar(select(BillingReceiptEvidence).where(BillingReceiptEvidence.reference == "bank-a"))
    row.amount_minor += 1
    db.commit()
    with pytest.raises(ValueError, match="integrity"):
        preview_batch(
            db, 1, did, actor_id=1, entries=[dict(entries()[0], reference="another")], expected_review_sha256=sha
        )
