"""Fail-closed receipt audit leaves SQL session reusable without caller rollback."""

import pytest
from sqlalchemy import select
from packsphere.db import BillingReceiptEvidence, AuditRecord
from packsphere.billing_receipts import record, record_batch
from test_billing_receipts import db, draft
from test_billing_batch import ready, entries
from packsphere.billing_review import transition


def test_single_audit_failure_is_rolled_back_internally(db, monkeypatch):
    import packsphere.billing_receipts as service

    did = draft(db)
    transition(db, 1, did, action="reviewed", actor_id=1, expected_sha256="0" * 64)
    real = service.audit_event
    monkeypatch.setattr(service, "audit_event", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("audit down")))
    with pytest.raises(RuntimeError, match="audit down"):
        record(db, 1, did, actor_id=1, reference="fail-once", amount_minor=10)
    assert db.scalars(select(BillingReceiptEvidence)).all() == []
    monkeypatch.setattr(service, "audit_event", real)
    result = record(db, 1, did, actor_id=1, reference="fail-once", amount_minor=10)
    assert len(result["receipts"]) == 1
    assert [x.action for x in db.scalars(select(AuditRecord)).all()].count("billing.receipt.recorded") == 1


def test_batch_audit_failure_is_rolled_back_internally(ready, monkeypatch):
    import packsphere.billing_receipts as service

    session, did, sha = ready
    original = service.audit_event
    monkeypatch.setattr(service, "audit_event", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("audit down")))
    with pytest.raises(RuntimeError, match="audit down"):
        record_batch(session, 1, did, actor_id=1, entries=entries(), expected_review_sha256=sha)
    assert session.scalars(select(BillingReceiptEvidence)).all() == []
    monkeypatch.setattr(service, "audit_event", original)
    result = record_batch(session, 1, did, actor_id=1, entries=entries(), expected_review_sha256=sha)
    assert result["batch_new_records"] > 0
    assert [x.action for x in session.scalars(select(AuditRecord)).all()].count("billing.receipt.batch") == 1
