"""Tenant-scoped immutable billing simulation snapshots, with request idempotency."""

import hashlib
import json
import re
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from .db import BillingDraftRecord
from .invoice_drafts import draft, verify
from .audit import event as audit_event

KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,119}$")


def create(db, tenant_id, *, key, slug, plan, start, end, tax_rate):
    if not isinstance(key, str) or not KEY.fullmatch(key):
        raise ValueError("Invalid idempotency key")
    request = dict(
        tenant_id=tenant_id, slug=slug, plan=plan, start=start.isoformat(), end=end.isoformat(), tax_rate=str(tax_rate)
    )
    fingerprint = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
    existing = db.scalar(
        select(BillingDraftRecord).where(
            BillingDraftRecord.tenant_id == tenant_id, BillingDraftRecord.idempotency_key == key
        )
    )
    if existing:
        if existing.request_sha256 != fingerprint:
            raise ValueError("Idempotency key reused for different request")
        return read_record(existing), False
    document = draft(db, tenant_id, slug=slug, plan=plan, start=start, end=end, tax_rate=tax_rate)
    record = BillingDraftRecord(
        tenant_id=tenant_id,
        idempotency_key=key,
        request_sha256=fingerprint,
        document_sha256=document["sha256"],
        payload_json=json.dumps(document, sort_keys=True),
    )
    try:
        db.add(record)
        db.flush()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(
            select(BillingDraftRecord).where(
                BillingDraftRecord.tenant_id == tenant_id, BillingDraftRecord.idempotency_key == key
            )
        )
        if not existing or existing.request_sha256 != fingerprint:
            raise ValueError("Idempotency key reused for different request") from None
        return read_record(existing), False
    try:
        audit_event(
            db,
            actor_id=None,
            tenant_id=tenant_id,
            action="billing.draft.create",
            resource=f"/api/billing/drafts/{record.id}",
            method="POST",
            status_code=201,
            commit=False,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    return read_record(record), True


def read_record(record):
    document = json.loads(record.payload_json)
    if not verify(document) or record.document_sha256 != document["sha256"]:
        raise ValueError("Stored billing draft integrity failure")
    return {
        "id": record.id,
        "created_at": record.created_at.isoformat() if record.created_at else None,
        "idempotency_key": record.idempotency_key,
        "document": document,
        "payable": False,
    }


def get_draft(db, tenant_id, draft_id):
    """Retrieve one immutable draft, enforcing tenant isolation and integrity."""
    if type(tenant_id) is not int or tenant_id < 1 or type(draft_id) is not int or draft_id < 1:
        raise ValueError("Invalid draft identifier")
    record = db.scalar(
        select(BillingDraftRecord).where(BillingDraftRecord.tenant_id == tenant_id, BillingDraftRecord.id == draft_id)
    )
    return read_record(record) if record is not None else None


def list_drafts(db, tenant_id, *, after_id=0, through_id=None, limit=100):
    """Bounded ascending cursor pagination with a stable tenant-specific watermark."""
    if (
        type(tenant_id) is not int
        or tenant_id < 1
        or type(after_id) is not int
        or after_id < 0
        or type(limit) is not int
        or not 1 <= limit <= 500
        or (through_id is not None and (type(through_id) is not int or through_id < 0))
    ):
        raise ValueError("Invalid draft pagination")
    if through_id is None:
        through_id = (
            db.scalar(select(func.max(BillingDraftRecord.id)).where(BillingDraftRecord.tenant_id == tenant_id)) or 0
        )
    rows = db.scalars(
        select(BillingDraftRecord)
        .where(
            BillingDraftRecord.tenant_id == tenant_id,
            BillingDraftRecord.id > after_id,
            BillingDraftRecord.id <= through_id,
        )
        .order_by(BillingDraftRecord.id)
        .limit(limit + 1)
    ).all()
    selected = rows[:limit]
    items = [read_record(row) for row in selected]
    return {
        "drafts": items,
        "count": len(items),
        "through_id": through_id,
        "next_after_id": selected[-1].id if len(rows) > limit else None,
        "has_more": len(rows) > limit,
    }
