"""Deterministic, non-fiscal administrative document for an approved billing draft."""

import hashlib
import json
from sqlalchemy import select
from .db import BillingDraftRecord
from .billing_draft_store import read_record
from .billing_review import history


def build_document(db, tenant_id: int, draft_id: int) -> dict:
    record = db.scalar(
        select(BillingDraftRecord).where(BillingDraftRecord.tenant_id == tenant_id, BillingDraftRecord.id == draft_id)
    )
    if record is None:
        raise LookupError("Draft not found")
    snapshot = read_record(record)
    review = history(db, tenant_id, draft_id)
    if review["state"] != "reviewed":
        raise ValueError("Only reviewed, non-void drafts can be exported")
    payload = {
        "schema": "packsphere.billing.administrative.v1",
        "tenant_id": tenant_id,
        "draft_id": draft_id,
        "draft_sha256": record.document_sha256,
        "review_head_sha256": review["head_sha256"],
        "review_event_ids": [e["id"] for e in review["events"]],
        "document": snapshot["document"],
        "fiscal_invoice": False,
        "payment_instruction": False,
        "watermark": "NON-FISCAL ADMINISTRATIVE STATEMENT - NOT PAYABLE",
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return {"data": payload, "sha256": hashlib.sha256(encoded).hexdigest()}


def export_json(db, tenant_id: int, draft_id: int) -> bytes:
    result = build_document(db, tenant_id, draft_id)
    return (json.dumps(result, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
