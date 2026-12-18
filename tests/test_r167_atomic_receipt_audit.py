"""Receipt creation and security audit must succeed or fail in one commit."""

import pytest
from sqlalchemy import select
from packsphere.db import AuditRecord, BillingReceiptEvidence
from packsphere.billing_receipts import record, record_batch
from test_billing_receipts import db, draft
from test_billing_batch import ready, entries
from packsphere.billing_review import transition


def test_single_receipt_commits_audit_and_replay_is_silent(db):
    did = draft(db)
    transition(db, 1, did, action="reviewed", actor_id=1, expected_sha256="0" * 64)
    record(db, 1, did, actor_id=1, reference="atomic-1", amount_minor=99)
    assert [a.action for a in db.scalars(select(AuditRecord)).all()] == [
        "billing.draft.create",
        "billing.review.reviewed",
        "billing.receipt.recorded",
    ]
    record(db, 1, did, actor_id=1, reference="atomic-1", amount_minor=99)
    assert len(db.scalars(select(AuditRecord)).all()) == 3


def test_single_receipt_audit_failure_rolls_back(db, monkeypatch):
    import packsphere.billing_receipts as receipts

    did = draft(db)
    transition(db, 1, did, action="reviewed", actor_id=1, expected_sha256="0" * 64)

    def fail(*args, **kwargs):
        raise RuntimeError("audit unavailable")

    monkeypatch.setattr(receipts, "audit_event", fail)
    with pytest.raises(RuntimeError, match="audit unavailable"):
        record(db, 1, did, actor_id=1, reference="atomic-2", amount_minor=99)
    db.rollback()
    assert not db.scalars(select(BillingReceiptEvidence)).all()


def test_batch_audit_failure_rolls_back(ready, monkeypatch):
    import packsphere.billing_receipts as receipts

    db, did, sha = ready

    def fail(*args, **kwargs):
        raise RuntimeError("audit unavailable")

    monkeypatch.setattr(receipts, "audit_event", fail)
    with pytest.raises(RuntimeError, match="audit unavailable"):
        record_batch(db, 1, did, actor_id=1, entries=entries(), expected_review_sha256=sha)
    db.rollback()
    assert not db.scalars(select(BillingReceiptEvidence)).all()


def test_batch_audit_single_event_and_idempotency(ready):
    db, did, sha = ready
    record_batch(db, 1, did, actor_id=1, entries=entries(), expected_review_sha256=sha)
    assert [a.action for a in db.scalars(select(AuditRecord)).all()] == [
        "billing.draft.create",
        "billing.review.reviewed",
        "billing.receipt.batch",
    ]
    record_batch(db, 1, did, actor_id=1, entries=entries(), expected_review_sha256=sha)
    assert len(db.scalars(select(AuditRecord)).all()) == 3
