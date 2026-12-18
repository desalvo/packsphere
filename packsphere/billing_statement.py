"""Immutable, non-fiscal, tenant-scoped billing draft statement export.

All records are integrity-verified before any bytes are returned. A high-watermark
makes the export reproducible even when new records arrive concurrently.
"""

import csv
import hashlib
import io
import json
from sqlalchemy import select, func
from .db import BillingDraftRecord
from .billing_draft_store import read_record

MAX_ROWS = 10000


def statement(db, tenant_id, *, through_id=None):
    if type(tenant_id) is not int or tenant_id < 1:
        raise ValueError("Invalid tenant")
    if through_id is not None and (type(through_id) is not int or through_id < 0):
        raise ValueError("Invalid statement watermark")
    watermark = db.scalar(select(func.max(BillingDraftRecord.id)).where(BillingDraftRecord.tenant_id == tenant_id)) or 0
    if through_id is not None:
        watermark = min(watermark, through_id)
    rows = db.scalars(
        select(BillingDraftRecord)
        .where(BillingDraftRecord.tenant_id == tenant_id, BillingDraftRecord.id <= watermark)
        .order_by(BillingDraftRecord.id)
    ).all()
    if len(rows) > MAX_ROWS:
        raise ValueError("Billing statement exceeds maximum rows; use a smaller watermark")
    records = [read_record(row) for row in rows]
    columns = ("id", "created_at", "idempotency_key", "document_sha256", "document_json")
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow(columns)
    for record in records:
        doc = record["document"]
        canonical = json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

        # Prevent spreadsheet formula injection even if a future field becomes user-provided.
        def safe(v):
            v = str(v if v is not None else "")
            return "'" + v if v.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")) else v

        writer.writerow(
            [
                safe(record["id"]),
                safe(record["created_at"]),
                safe(record["idempotency_key"]),
                safe(doc["sha256"]),
                safe(canonical),
            ]
        )
    data = output.getvalue().encode("utf-8")
    return {
        "data": data,
        "sha256": hashlib.sha256(data).hexdigest(),
        "through_id": watermark,
        "count": len(records),
        "fiscal": False,
        "payable": False,
    }
