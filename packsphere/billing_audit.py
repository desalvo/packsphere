"""Tenant-scoped, immutable administrative billing audit snapshot (non-fiscal)."""

import csv
import hashlib
import io
import json
from sqlalchemy import select, func
from .db import BillingDraftRecord
from .billing_draft_store import read_record
from .billing_review import history


def audit_snapshot(db, tenant_id, *, through_id=None, limit=10000):
    if not isinstance(tenant_id, int) or tenant_id <= 0:
        raise ValueError("Invalid tenant")
    if not isinstance(limit, int) or not 1 <= limit <= 10000:
        raise ValueError("Invalid audit limit")
    maximum = db.scalar(select(func.max(BillingDraftRecord.id)).where(BillingDraftRecord.tenant_id == tenant_id)) or 0
    if through_id is None:
        through_id = maximum
    if not isinstance(through_id, int) or through_id < 0 or through_id > maximum:
        raise ValueError("Invalid billing watermark")
    records = db.scalars(
        select(BillingDraftRecord)
        .where(BillingDraftRecord.tenant_id == tenant_id, BillingDraftRecord.id <= through_id)
        .order_by(BillingDraftRecord.id.asc())
        .limit(limit + 1)
    ).all()
    if len(records) > limit:
        raise ValueError("Billing audit exceeds limit: split by an earlier watermark")
    items = []
    for record in records:
        document = read_record(record)["document"]
        review = history(db, tenant_id, record.id)
        items.append(
            {
                "draft_id": record.id,
                "document_sha256": record.document_sha256,
                "state": review["state"],
                "review_head_sha256": review["head_sha256"],
                "review_events": len(review["events"]),
                "total_eur": document["total_eur"],
                "currency": document["currency"],
            }
        )
    payload = {
        "tenant_id": tenant_id,
        "through_id": through_id,
        "count": len(items),
        "non_fiscal": True,
        "payable": False,
        "items": items,
    }
    payload["sha256"] = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return payload


def audit_csv(snapshot):
    if snapshot.get("non_fiscal") is not True or snapshot.get("payable") is not False:
        raise ValueError("Non-fiscal audit required")
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(
        ["draft_id", "document_sha256", "state", "review_head_sha256", "review_events", "total_eur", "currency"]
    )
    for entry in snapshot["items"]:
        writer.writerow(
            [
                entry[key]
                for key in (
                    "draft_id",
                    "document_sha256",
                    "state",
                    "review_head_sha256",
                    "review_events",
                    "total_eur",
                    "currency",
                )
            ]
        )
    data = out.getvalue().encode("utf-8")
    return {
        "data": data,
        "sha256": hashlib.sha256(data).hexdigest(),
        "through_id": snapshot["through_id"],
        "count": snapshot["count"],
    }
