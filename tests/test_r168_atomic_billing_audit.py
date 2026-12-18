"""Draft/review business mutations and security audit must commit atomically."""
from datetime import datetime, timezone
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, Tenant, User, BillingDraftRecord, BillingReviewEvent, AuditRecord
from packsphere import billing_draft_store, billing_review

@pytest.fixture
def db():
    engine = create_engine('sqlite://')
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(User(id=1, username='admin', password_hash='x'))
        session.add(Tenant(id=1, slug='one', owner_id=1))
        session.commit()
        yield session
    engine.dispose()

def draft(db, key='once'):
    return billing_draft_store.create(db, 1, key=key, slug='one', plan='community',
        start=datetime(2026, 1, 1, tzinfo=timezone.utc),
        end=datetime(2026, 2, 1, tzinfo=timezone.utc), tax_rate='0')

def test_draft_is_atomic_with_audit(db):
    document, created = draft(db)
    assert created
    assert db.query(AuditRecord).filter_by(action='billing.draft.create').count() == 1
    again, created = draft(db)
    assert not created and again['id'] == document['id']
    assert db.query(AuditRecord).filter_by(action='billing.draft.create').count() == 1

def test_draft_rolls_back_when_audit_fails(db, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError('audit unavailable')
    monkeypatch.setattr(billing_draft_store, 'audit_event', fail)
    with pytest.raises(RuntimeError, match='audit unavailable'):
        draft(db)
    assert db.query(BillingDraftRecord).count() == 0
    assert db.query(AuditRecord).count() == 0

def test_review_audit_and_rollback(db, monkeypatch):
    document, _ = draft(db)
    draft_id = document['id']
    original = billing_review.audit_event
    def fail(*args, **kwargs):
        raise RuntimeError('audit unavailable')
    monkeypatch.setattr(billing_review, 'audit_event', fail)
    with pytest.raises(RuntimeError, match='audit unavailable'):
        billing_review.transition(db, 1, draft_id, action='reviewed', actor_id=1,
                                  expected_sha256='0' * 64)
    assert db.query(BillingReviewEvent).count() == 0
    monkeypatch.setattr(billing_review, 'audit_event', original)
    result = billing_review.transition(db, 1, draft_id, action='reviewed', actor_id=1,
                                       expected_sha256='0' * 64)
    assert result['state'] == 'reviewed'
    assert db.query(AuditRecord).filter_by(action='billing.review.reviewed').count() == 1
