"""Bounded, tenant-isolated non-fiscal administrative billing closeout.

A closeout is a point-in-time digest of reviewed drafts and externally declared
receipts, *not* an invoice or proof of bank settlement.
"""

import hashlib
import hmac
import json
from .billing_portfolio import portfolio
from .billing_receipts import digest


def closeout(db, tenant_id: int, *, page_size: int = 100, max_drafts: int = 10000) -> dict:
    if type(tenant_id) is not int or tenant_id <= 0:
        raise ValueError("Invalid tenant")
    if type(page_size) is not int or not 1 <= page_size <= 500:
        raise ValueError("Invalid page size")
    if type(max_drafts) is not int or not 1 <= max_drafts <= 100000:
        raise ValueError("Invalid closeout capacity")
    first = portfolio(db, tenant_id, limit=page_size)
    watermark = first["through_id"]
    page = first
    items = []
    seen = set()
    while True:
        if page["through_id"] != watermark:
            raise ValueError("Portfolio watermark changed")
        for item in page["items"]:
            did = item["draft_id"]
            if did in seen or (items and did <= items[-1]["draft_id"]):
                raise ValueError("Invalid portfolio cursor order")
            seen.add(did)
            items.append(item)
            if len(items) > max_drafts:
                raise ValueError("Closeout capacity exceeded")
        cursor = page["next_after_id"]
        if cursor is None:
            break
        if not page["items"] or cursor != items[-1]["draft_id"]:
            raise ValueError("Invalid portfolio cursor")
        page = portfolio(db, tenant_id, after_id=cursor, through_id=watermark, limit=page_size)
    statuses = {}
    for item in items:
        key = item["administrative_status"]
        statuses[key] = statuses.get(key, 0) + 1
    summary = {
        "expected_minor": sum(
            x["expected_minor"] for x in items if x["administrative_status"] not in ("draft", "void")
        ),
        "recorded_minor": sum(x["recorded_minor"] for x in items),
        "remaining_minor": sum(
            x["remaining_minor"] for x in items if x["administrative_status"] not in ("draft", "void")
        ),
        "excess_minor": sum(x["excess_minor"] for x in items),
        "requires_review": sum(
            x["administrative_status"] in ("currency_review_required", "over_recorded") for x in items
        ),
        "statuses": statuses,
    }
    result = {
        "schema": "packsphere.billing.closeout.v1",
        "tenant_id": tenant_id,
        "through_id": watermark,
        "count": len(items),
        "currency": "EUR",
        "summary": summary,
        "items": items,
        "fiscal_invoice": False,
        "verified_payment": False,
        "notice": "Administrative reconciliation only; external payments and fiscal issuance are unverified.",
    }
    result["sha256"] = digest(result)
    return result


def authenticate_closeout(payload: dict, key: bytes) -> dict:
    """Bind the verified report digest to a secret-held administrative signer."""
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError("Closeout HMAC key must have at least 32 bytes")
    verify_closeout(payload)
    result = dict(payload)
    result["authentication"] = {
        "algorithm": "hmac-sha256",
        "mac": hmac.new(
            key, ("packsphere.billing.closeout.v1\n" + payload["sha256"]).encode("ascii"), hashlib.sha256
        ).hexdigest(),
    }
    return result


def verify_closeout(payload: dict, *, hmac_key: bytes | None = None, require_authentication: bool = False) -> bool:
    """Verify the digest AND the internal arithmetic of an offline closeout.

    This detects internally inconsistent, even re-hashed reports; it cannot prove
    the originating database snapshot or any external payment.
    """
    if not isinstance(payload, dict):
        raise ValueError("Invalid closeout schema")
    auth = payload.get("authentication")
    if auth is not None:
        if (
            not isinstance(auth, dict)
            or set(auth) != {"algorithm", "mac"}
            or auth["algorithm"] != "hmac-sha256"
            or not isinstance(auth["mac"], str)
            or len(auth["mac"]) != 64
            or any(c not in "0123456789abcdef" for c in auth["mac"])
        ):
            raise ValueError("Invalid closeout authentication")
    if require_authentication and auth is None:
        raise ValueError("Authenticated closeout required")
    if auth is not None and hmac_key is None:
        raise ValueError("Closeout authentication key required")
    if (
        not isinstance(payload, dict)
        or set(payload) - {"authentication"}
        != {
            "schema",
            "tenant_id",
            "through_id",
            "count",
            "currency",
            "summary",
            "items",
            "fiscal_invoice",
            "verified_payment",
            "notice",
            "sha256",
        }
        or payload["schema"] != "packsphere.billing.closeout.v1"
    ):
        raise ValueError("Invalid closeout schema")
    if (
        type(payload["tenant_id"]) is not int
        or payload["tenant_id"] <= 0
        or type(payload["through_id"]) is not int
        or payload["through_id"] < 0
        or payload["currency"] != "EUR"
        or payload["fiscal_invoice"] is not False
        or payload["verified_payment"] is not False
        or not isinstance(payload["notice"], str)
    ):
        raise ValueError("Invalid closeout metadata")
    items = payload["items"]
    if (
        not isinstance(items, list)
        or type(payload["count"]) is not int
        or payload["count"] != len(items)
        or len(items) > 100000
    ):
        raise ValueError("Closeout item mismatch")
    summary = payload["summary"]
    if (
        not isinstance(summary, dict)
        or set(summary)
        != {"expected_minor", "recorded_minor", "remaining_minor", "excess_minor", "requires_review", "statuses"}
        or not isinstance(summary["statuses"], dict)
    ):
        raise ValueError("Invalid closeout summary")
    prev = 0
    statuses = {}
    totals = {
        key: 0 for key in ("expected_minor", "recorded_minor", "remaining_minor", "excess_minor", "requires_review")
    }
    allowed = {
        "draft",
        "void",
        "currency_review_required",
        "no_evidence",
        "over_recorded",
        "fully_recorded",
        "partially_recorded",
    }
    for item in items:
        if not isinstance(item, dict) or type(item.get("draft_id")) is not int or item["draft_id"] <= prev:
            raise ValueError("Closeout item order invalid")
        if item.get("tenant_id") != payload["tenant_id"] or type(item.get("tenant_id")) is not int:
            raise ValueError("Closeout tenant mismatch")
        if item["draft_id"] > payload["through_id"]:
            raise ValueError("Closeout watermark mismatch")
        if (
            item.get("schema") != "packsphere.billing.settlement.v1"
            or item.get("currency") != "EUR"
            or item.get("fiscal_invoice") is not False
            or item.get("verified_payment") is not False
        ):
            raise ValueError("Invalid settlement metadata")
        item_sha = item.get("sha256")
        if (
            not isinstance(item_sha, str)
            or len(item_sha) != 64
            or digest({k: v for k, v in item.items() if k != "sha256"}) != item_sha
        ):
            raise ValueError("Settlement integrity failure")
        status = item.get("administrative_status")
        if status not in allowed:
            raise ValueError("Invalid settlement status")
        amounts = {}
        for key in ("expected_minor", "recorded_minor", "remaining_minor", "excess_minor"):
            value = item.get(key)
            if type(value) is not int or value < 0:
                raise ValueError("Invalid settlement amount")
            amounts[key] = value
        if amounts["remaining_minor"] != max(amounts["expected_minor"] - amounts["recorded_minor"], 0) or amounts[
            "excess_minor"
        ] != max(amounts["recorded_minor"] - amounts["expected_minor"], 0):
            raise ValueError("Settlement arithmetic mismatch")
        statuses[status] = statuses.get(status, 0) + 1
        for key in ("recorded_minor", "excess_minor"):
            totals[key] += amounts[key]
        if status not in ("draft", "void"):
            for key in ("expected_minor", "remaining_minor"):
                totals[key] += amounts[key]
        totals["requires_review"] += status in ("currency_review_required", "over_recorded")
        prev = item["draft_id"]
    if summary["statuses"] != statuses or any(
        type(summary[k]) is not int or summary[k] != v for k, v in totals.items()
    ):
        raise ValueError("Closeout totals mismatch")
    sha = payload["sha256"]
    if (
        not isinstance(sha, str)
        or len(sha) != 64
        or digest({k: v for k, v in payload.items() if k not in ("sha256", "authentication")}) != sha
    ):
        raise ValueError("Closeout integrity failure")
    if auth is not None:
        if not isinstance(hmac_key, bytes) or len(hmac_key) < 32:
            raise ValueError("Closeout HMAC key must have at least 32 bytes")
        expected = hmac.new(
            hmac_key, ("packsphere.billing.closeout.v1\n" + sha).encode("ascii"), hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(expected, auth["mac"]):
            raise ValueError("Closeout authentication failed")
    return True
