"""Read-only, tenant-scoped reconciliation of immutable non-fiscal billing drafts."""

import hashlib
import json
from sqlalchemy import select
from .db import BillingDraftRecord
from .billing_draft_store import read_record


def reconcile(db, tenant_id, *, after_id=0, limit=100):
    """Return an integrity-checked, stable page and a digest of its canonical contents.

    A corrupt record fails the entire request; no partial 'verified' report escapes.
    """
    if type(after_id) is not int or after_id < 0 or type(limit) is not int or not 1 <= limit <= 500:
        raise ValueError("Invalid billing reconciliation pagination")
    rows = db.scalars(
        select(BillingDraftRecord)
        .where(BillingDraftRecord.tenant_id == tenant_id, BillingDraftRecord.id > after_id)
        .order_by(BillingDraftRecord.id.asc())
        .limit(limit + 1)
    ).all()
    items = [read_record(row) for row in rows[:limit]]
    canonical = json.dumps(items, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return {
        "tenant_id": tenant_id,
        "items": items,
        "count": len(items),
        "next_after_id": items[-1]["id"] if len(rows) > limit else None,
        "sha256": hashlib.sha256(canonical).hexdigest(),
        "verified": True,
        "fiscal": False,
        "payable": False,
    }
