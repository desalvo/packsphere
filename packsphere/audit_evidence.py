"""Portable bounded audit evidence with explicit authentication and offline verification.

Digest-only evidence detects accidents, not a malicious exporter. Supply an HMAC key
from a protected secret store when provenance matters.
"""

import hashlib
import hmac
import json
from sqlalchemy import select, func
from .db import AuditRecord
from .audit import as_dict

MAX_RECORDS = 10000
FIELDS = frozenset(
    (
        "id",
        "occurred_at",
        "actor_id",
        "tenant_id",
        "action",
        "resource",
        "method",
        "status_code",
        "outcome",
        "ip_address",
        "request_id",
    )
)


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value):
    return hashlib.sha256(_canonical(value)).hexdigest()


def _key(key):
    if key is not None and (not isinstance(key, bytes) or len(key) < 32):
        raise ValueError("Audit evidence HMAC key must contain at least 32 bytes")
    return key


def snapshot(db, *, tenant_id=None, limit=MAX_RECORDS, key=None):
    """Capture a contiguous ID window, failing rather than silently truncating it."""
    _key(key)
    if type(limit) is not int or not 1 <= limit <= MAX_RECORDS:
        raise ValueError("Invalid audit snapshot limit")
    if tenant_id is not None and (type(tenant_id) is not int or tenant_id < 1):
        raise ValueError("Invalid tenant ID")
    stmt = select(AuditRecord)
    if tenant_id is not None:
        stmt = stmt.where(AuditRecord.tenant_id == tenant_id)
    watermark = (
        db.scalar(select(func.max(AuditRecord.id)).where(AuditRecord.tenant_id == tenant_id))
        if tenant_id is not None
        else db.scalar(select(func.max(AuditRecord.id)))
    )
    watermark = watermark or 0
    rows = db.scalars(stmt.where(AuditRecord.id <= watermark).order_by(AuditRecord.id).limit(limit + 1)).all()
    if len(rows) > limit:
        raise ValueError("Audit evidence limit exceeded: use a larger limit or narrower dataset")
    records = [as_dict(row) for row in rows]
    payload = {
        "schema": "packsphere.audit.evidence.v1",
        "tenant_id": tenant_id,
        "watermark": watermark,
        "count": len(records),
        "records": records,
        "records_sha256": _digest(records),
    }
    if key is not None:
        payload["hmac_sha256"] = hmac.new(key, _canonical(payload), hashlib.sha256).hexdigest()
    return payload


def verify(document, *, key=None, require_authentication=False):
    _key(key)
    if not isinstance(document, dict):
        raise ValueError("Invalid audit evidence")
    fields = {"schema", "tenant_id", "watermark", "count", "records", "records_sha256"}
    signed = "hmac_sha256" in document
    if set(document) != fields | ({"hmac_sha256"} if signed else set()):
        raise ValueError("Invalid audit evidence schema")
    if document["schema"] != "packsphere.audit.evidence.v1":
        raise ValueError("Unsupported audit evidence schema")
    tenant = document["tenant_id"]
    if tenant is not None and (type(tenant) is not int or tenant < 1):
        raise ValueError("Invalid audit tenant")
    watermark = document["watermark"]
    rows = document["records"]
    if type(watermark) is not int or watermark < 0 or not isinstance(rows, list) or len(rows) > MAX_RECORDS:
        raise ValueError("Invalid audit evidence bounds")
    if type(document["count"]) is not int or document["count"] != len(rows):
        raise ValueError("Invalid audit evidence count")
    last = 0
    for row in rows:
        if not isinstance(row, dict) or set(row) != FIELDS:
            raise ValueError("Invalid audit record schema")
        identifier = row["id"]
        if type(identifier) is not int or not last < identifier <= watermark:
            raise ValueError("Unordered or invalid audit record ID")
        if tenant is not None and row["tenant_id"] != tenant:
            raise ValueError("Cross-tenant audit evidence")
        if not isinstance(row["occurred_at"], str) or not isinstance(row["request_id"], str):
            raise ValueError("Invalid audit record fields")
        last = identifier
    if not isinstance(document["records_sha256"], str) or not hmac.compare_digest(
        _digest(rows), document["records_sha256"]
    ):
        raise ValueError("Audit evidence integrity failure")
    if require_authentication and not signed:
        raise ValueError("Authenticated audit evidence required")
    if signed:
        if key is None:
            raise ValueError("Audit evidence HMAC key required")
        signature = document["hmac_sha256"]
        if not isinstance(signature, str) or len(signature) != 64:
            raise ValueError("Invalid audit evidence signature")
        unsigned = {k: v for k, v in document.items() if k != "hmac_sha256"}
        if not hmac.compare_digest(hmac.new(key, _canonical(unsigned), hashlib.sha256).hexdigest(), signature):
            raise ValueError("Audit evidence authentication failure")
    return {"verified": True, "authenticated": signed, "count": len(rows), "watermark": watermark, "tenant_id": tenant}


# Version 2 adds bounded pages and a fixed high-watermark to allow complete
# offline archives without silently omitting records beyond MAX_RECORDS.
def snapshot_page(db, *, tenant_id=None, after_id=0, through_id=None, limit=1000, key=None):
    _key(key)
    if tenant_id is not None and (type(tenant_id) is not int or tenant_id < 1):
        raise ValueError("Invalid audit tenant ID")
    if type(after_id) is not int or after_id < 0:
        raise ValueError("Invalid audit cursor")
    if type(limit) is not int or not 1 <= limit <= MAX_RECORDS:
        raise ValueError("Invalid audit page limit")
    ceiling = (
        db.scalar(select(func.max(AuditRecord.id)))
        if tenant_id is None
        else db.scalar(select(func.max(AuditRecord.id)).where(AuditRecord.tenant_id == tenant_id))
    )
    ceiling = ceiling or 0
    if through_id is None:
        through_id = ceiling
    if type(through_id) is not int or through_id < 0 or through_id > ceiling:
        raise ValueError("Invalid audit watermark")
    if after_id > through_id:
        raise ValueError("Audit cursor exceeds watermark")
    stmt = select(AuditRecord).where(AuditRecord.id > after_id, AuditRecord.id <= through_id)
    if tenant_id is not None:
        stmt = stmt.where(AuditRecord.tenant_id == tenant_id)
    rows = db.scalars(stmt.order_by(AuditRecord.id).limit(limit + 1)).all()
    has_more = len(rows) > limit
    rows = rows[:limit]
    records = [as_dict(row) for row in rows]
    cursor = records[-1]["id"] if records else after_id
    payload = {
        "schema": "packsphere.audit.evidence.page.v2",
        "tenant_id": tenant_id,
        "after_id": after_id,
        "through_id": through_id,
        "next_cursor": cursor,
        "has_more": has_more,
        "count": len(records),
        "records": records,
        "records_sha256": _digest(records),
    }
    if key is not None:
        payload["hmac_sha256"] = hmac.new(key, _canonical(payload), hashlib.sha256).hexdigest()
    return payload


def verify_page(document, *, key=None, require_authentication=False):
    _key(key)
    if not isinstance(document, dict):
        raise ValueError("Invalid audit evidence page")
    fields = {
        "schema",
        "tenant_id",
        "after_id",
        "through_id",
        "next_cursor",
        "has_more",
        "count",
        "records",
        "records_sha256",
    }
    signed = "hmac_sha256" in document
    if set(document) != fields | ({"hmac_sha256"} if signed else set()):
        raise ValueError("Invalid audit evidence page schema")
    if document["schema"] != "packsphere.audit.evidence.page.v2":
        raise ValueError("Unsupported audit evidence page")
    tenant = document["tenant_id"]
    if tenant is not None and (type(tenant) is not int or tenant < 1):
        raise ValueError("Invalid tenant")
    a, t, cursor = (document[k] for k in ("after_id", "through_id", "next_cursor"))
    if any(type(v) is not int or v < 0 for v in (a, t, cursor)) or not a <= cursor <= t:
        raise ValueError("Invalid cursor or watermark")
    rows = document["records"]
    if (
        not isinstance(rows, list)
        or len(rows) > MAX_RECORDS
        or type(document["count"]) is not int
        or document["count"] != len(rows)
    ):
        raise ValueError("Invalid page size")
    if type(document["has_more"]) is not bool or (document["has_more"] and not rows):
        raise ValueError("Invalid continuation flag")
    previous = a
    for row in rows:
        if not isinstance(row, dict) or set(row) != FIELDS:
            raise ValueError("Invalid audit record schema")
        identifier = row["id"]
        if type(identifier) is not int or not previous < identifier <= t:
            raise ValueError("Unordered audit record")
        if tenant is not None and (type(row["tenant_id"]) is not int or row["tenant_id"] != tenant):
            raise ValueError("Cross-tenant audit record")
        if not isinstance(row["occurred_at"], str) or not isinstance(row["request_id"], str):
            raise ValueError("Invalid audit record fields")
        previous = identifier
    if cursor != previous:
        raise ValueError("Audit continuation mismatch")
    if not isinstance(document["records_sha256"], str) or not hmac.compare_digest(
        _digest(rows), document["records_sha256"]
    ):
        raise ValueError("Audit page digest mismatch")
    if require_authentication and not signed:
        raise ValueError("Authentication required")
    if signed:
        signature = document["hmac_sha256"]
        if key is None or not isinstance(signature, str) or len(signature) != 64:
            raise ValueError("Audit evidence signature key required")
        unsigned = {k: v for k, v in document.items() if k != "hmac_sha256"}
        if not hmac.compare_digest(hmac.new(key, _canonical(unsigned), hashlib.sha256).hexdigest(), signature):
            raise ValueError("Audit page authentication failure")
    return {
        "verified": True,
        "authenticated": signed,
        "count": len(rows),
        "next_cursor": cursor,
        "through_id": t,
        "has_more": document["has_more"],
        "tenant_id": tenant,
    }


def verify_pages(pages, *, key=None, require_authentication=False):
    if not isinstance(pages, list) or not pages:
        raise ValueError("No audit evidence pages")
    previous = None
    total = 0
    for index, page in enumerate(pages):
        result = verify_page(page, key=key, require_authentication=require_authentication)
        if index == 0 and page["after_id"] != 0:
            raise ValueError("Audit archive must start at cursor zero")
        if previous is not None:
            if (
                previous["next_cursor"] != page["after_id"]
                or previous["through_id"] != page["through_id"]
                or previous["tenant_id"] != page["tenant_id"]
            ):
                raise ValueError("Audit archive discontinuity")
            if not previous["has_more"]:
                raise ValueError("Unexpected audit archive page")
        total += result["count"]
        previous = page
    if previous["has_more"]:
        raise ValueError("Audit archive is incomplete")
    return {
        "verified": True,
        "authenticated": all("hmac_sha256" in p for p in pages),
        "count": total,
        "through_id": previous["through_id"],
        "tenant_id": previous["tenant_id"],
        "pages": len(pages),
    }
