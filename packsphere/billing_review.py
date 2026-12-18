"""Administrative, non-fiscal draft review with an append-only integrity chain."""

import hashlib
import json
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from .db import BillingDraftRecord, BillingReviewEvent
from .billing_draft_store import read_record
from .audit import event as audit_event

ALLOWED = {"reviewed", "void"}


def _digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def history(db, tenant_id, draft_id):
    record = db.scalar(
        select(BillingDraftRecord).where(BillingDraftRecord.tenant_id == tenant_id, BillingDraftRecord.id == draft_id)
    )
    if record is None:
        raise LookupError("Draft not found")
    read_record(record)
    events = db.scalars(
        select(BillingReviewEvent)
        .where(BillingReviewEvent.tenant_id == tenant_id, BillingReviewEvent.draft_id == draft_id)
        .order_by(BillingReviewEvent.id)
    ).all()
    chain = "0" * 64
    state = "draft"
    result = []
    for event in events:
        payload = {
            "tenant_id": tenant_id,
            "draft_id": draft_id,
            "action": event.action,
            "actor_id": event.actor_id,
            "previous_sha256": chain,
            "document_sha256": record.document_sha256,
        }
        if event.previous_sha256 != chain or event.sha256 != _digest(payload) or event.action not in ALLOWED:
            raise ValueError("Billing review integrity failure")
        if state == "void" or (state == "reviewed" and event.action != "void"):
            raise ValueError("Billing review transition integrity failure")
        chain = event.sha256
        state = event.action
        result.append({"id": event.id, "action": event.action, "actor_id": event.actor_id, "sha256": chain})
    return {
        "draft_id": draft_id,
        "state": state,
        "events": result,
        "head_sha256": chain,
        "non_fiscal": True,
        "payable": False,
    }


def transition(db, tenant_id, draft_id, *, action, actor_id, expected_sha256):
    if action not in ALLOWED or not isinstance(expected_sha256, str) or len(expected_sha256) != 64:
        raise ValueError("Invalid review transition or expected digest")
    # Lock the immutable parent row in PostgreSQL to serialize competing reviewers.
    row = db.scalar(
        select(BillingDraftRecord)
        .where(BillingDraftRecord.tenant_id == tenant_id, BillingDraftRecord.id == draft_id)
        .with_for_update()
    )
    if row is None:
        raise LookupError("Draft not found")
    current = history(db, tenant_id, draft_id)
    if current["head_sha256"] != expected_sha256:
        raise ValueError("Billing review concurrent modification")
    if current["state"] == "void" or (current["state"] == "reviewed" and action != "void"):
        raise ValueError("Invalid billing review state transition")
    payload = {
        "tenant_id": tenant_id,
        "draft_id": draft_id,
        "action": action,
        "actor_id": actor_id,
        "previous_sha256": expected_sha256,
        "document_sha256": row.document_sha256,
    }
    event = BillingReviewEvent(
        tenant_id=tenant_id,
        draft_id=draft_id,
        action=action,
        actor_id=actor_id,
        previous_sha256=expected_sha256,
        sha256=_digest(payload),
    )
    db.add(event)
    try:
        db.flush()
        audit_event(
            db,
            actor_id=actor_id,
            tenant_id=tenant_id,
            action=f"billing.review.{action}",
            resource=f"/api/billing/drafts/{draft_id}/review",
            method="POST",
            status_code=200,
            commit=False,
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ValueError("Billing review concurrent modification") from None
    except Exception:
        db.rollback()
        raise
    return history(db, tenant_id, draft_id)
