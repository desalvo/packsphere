"""Tenant-scoped, fail-closed settlement portfolio with repeatable high-watermark scans.

Administrative evidence is not verified bank payment or a fiscal invoice.
"""

import hashlib
import hmac
from sqlalchemy import select, func
from .db import BillingDraftRecord
from .billing_settlement import settlement
from .billing_receipts import digest


def portfolio(db, tenant_id: int, *, after_id: int = 0, through_id: int | None = None, limit: int = 100) -> dict:
    if type(tenant_id) is not int or tenant_id <= 0 or type(after_id) is not int or after_id < 0:
        raise ValueError("Invalid portfolio scope")
    if type(limit) is not int or not 1 <= limit <= 500:
        raise ValueError("Invalid portfolio page limit")
    if through_id is not None and (type(through_id) is not int or through_id < 0):
        raise ValueError("Invalid portfolio watermark")
    if through_id is None:
        through_id = (
            db.scalar(select(func.max(BillingDraftRecord.id)).where(BillingDraftRecord.tenant_id == tenant_id)) or 0
        )
    query = (
        select(BillingDraftRecord.id)
        .where(
            BillingDraftRecord.tenant_id == tenant_id,
            BillingDraftRecord.id > after_id,
            BillingDraftRecord.id <= through_id,
        )
        .order_by(BillingDraftRecord.id)
        .limit(limit + 1)
    )
    ids = db.scalars(query).all()
    # Any corrupted draft, review chain or receipt invalidates the entire page.
    items = [settlement(db, tenant_id, record_id) for record_id in ids[:limit]]
    summary = {
        "expected_minor": sum(
            item["expected_minor"] for item in items if item["administrative_status"] not in ("draft", "void")
        ),
        "recorded_minor": sum(item["recorded_minor"] for item in items),
        "remaining_minor": sum(
            item["remaining_minor"] for item in items if item["administrative_status"] not in ("draft", "void")
        ),
        "excess_minor": sum(item["excess_minor"] for item in items),
        "requires_review": sum(
            item["administrative_status"] in ("currency_review_required", "over_recorded") for item in items
        ),
    }
    result = {
        "schema": "packsphere.billing.portfolio.v1",
        "tenant_id": tenant_id,
        "after_id": after_id,
        "through_id": through_id,
        "count": len(items),
        "next_after_id": ids[limit - 1] if len(ids) > limit else None,
        "currency": "EUR",
        "summary": summary,
        "items": items,
        "verified_payment": False,
        "fiscal_invoice": False,
        "notice": "Operator evidence only; bank settlement is not verified.",
    }
    result["sha256"] = digest(result)
    return result


def portfolio_snapshot(
    db,
    tenant_id: int,
    *,
    through_id: int | None = None,
    page_size: int = 100,
    max_records: int = 10000,
    include_evidence: bool = False,
) -> dict:
    """Produce one bounded, complete non-fiscal tenant portfolio reconciliation.

    A stable high watermark excludes drafts added during pagination. All pages are
    verified before emitting a result, so corruption cannot yield partial totals.
    This is not a database isolation guarantee for concurrent edits to old rows.
    """
    if type(include_evidence) is not bool:
        raise ValueError("Invalid portfolio evidence option")
    if type(max_records) is not int or not 1 <= max_records <= 100000:
        raise ValueError("Invalid portfolio snapshot limit")
    if type(page_size) is not int or not 1 <= page_size <= 500:
        raise ValueError("Invalid portfolio snapshot page size")
    first = portfolio(db, tenant_id, after_id=0, through_id=through_id, limit=page_size)
    watermark = first["through_id"]
    pages = []
    evidence = []
    page = first
    total = 0
    summary = {key: 0 for key in first["summary"]}
    while True:
        total += page["count"]
        if total > max_records:
            raise ValueError("Portfolio snapshot exceeds maximum record count")
        if page["through_id"] != watermark or page["tenant_id"] != tenant_id:
            raise ValueError("Portfolio snapshot scope changed")
        for key in summary:
            summary[key] += page["summary"][key]
        pages.append({"after_id": page["after_id"], "count": page["count"], "sha256": page["sha256"]})
        if include_evidence:
            evidence.append(page)
        cursor = page["next_after_id"]
        if cursor is None:
            break
        if cursor <= page["after_id"]:
            raise ValueError("Portfolio snapshot pagination did not advance")
        page = portfolio(db, tenant_id, after_id=cursor, through_id=watermark, limit=page_size)
    result = {
        "schema": "packsphere.billing.portfolio.snapshot.v1",
        "tenant_id": tenant_id,
        "through_id": watermark,
        "count": total,
        "summary": summary,
        "pages": pages,
        "currency": "EUR",
        "verified_payment": False,
        "fiscal_invoice": False,
        "notice": "Administrative evidence only; external payments are not verified.",
    }
    if include_evidence:
        result["evidence_pages"] = evidence
    result["sha256"] = digest(result)
    return result


def authenticate_portfolio_evidence(snapshot: dict, key: bytes) -> dict:
    """Authenticate verified offline evidence with a domain-separated HMAC."""
    if type(key) is not bytes or len(key) < 32:
        raise ValueError("Portfolio HMAC key must have at least 32 bytes")
    verify_portfolio_evidence(snapshot)
    result = dict(snapshot)
    result["authentication"] = {
        "algorithm": "hmac-sha256",
        "mac": hmac.new(
            key, ("packsphere.billing.portfolio.snapshot.v1\n" + snapshot["sha256"]).encode("ascii"), hashlib.sha256
        ).hexdigest(),
    }
    return result


def verify_portfolio_evidence(
    snapshot: dict, *, hmac_key: bytes | None = None, require_authentication: bool = False
) -> dict:
    """Verify a self-contained non-fiscal snapshot without database access.

    SHA-256 detects corruption, but is not proof of origin or bank settlement.
    """
    if type(require_authentication) is not bool:
        raise ValueError("Invalid authentication requirement")
    if type(snapshot) is not dict:
        raise ValueError("Invalid portfolio evidence schema")
    auth = snapshot.get("authentication")
    if require_authentication and auth is None:
        raise ValueError("Authenticated portfolio evidence required")
    if auth is not None:
        if (
            type(auth) is not dict
            or set(auth) != {"algorithm", "mac"}
            or auth["algorithm"] != "hmac-sha256"
            or type(auth["mac"]) is not str
            or len(auth["mac"]) != 64
            or any(c not in "0123456789abcdef" for c in auth["mac"])
        ):
            raise ValueError("Invalid portfolio authentication")
        if type(hmac_key) is not bytes or len(hmac_key) < 32:
            raise ValueError("Portfolio authentication key required")
    if (
        set(snapshot) - {"authentication"}
        != {
            "schema",
            "tenant_id",
            "through_id",
            "count",
            "summary",
            "pages",
            "currency",
            "verified_payment",
            "fiscal_invoice",
            "notice",
            "evidence_pages",
            "sha256",
        }
        or snapshot.get("schema") != "packsphere.billing.portfolio.snapshot.v1"
    ):
        raise ValueError("Invalid portfolio evidence schema")
    if type(snapshot["tenant_id"]) is not int or snapshot["tenant_id"] <= 0:
        raise ValueError("Invalid portfolio evidence tenant")
    if type(snapshot["through_id"]) is not int or snapshot["through_id"] < 0:
        raise ValueError("Invalid portfolio evidence watermark")
    if type(snapshot["count"]) is not int or not 0 <= snapshot["count"] <= 100000:
        raise ValueError("Invalid portfolio evidence count")
    if (
        snapshot["currency"] != "EUR"
        or snapshot["verified_payment"] is not False
        or snapshot["fiscal_invoice"] is not False
    ):
        raise ValueError("Invalid portfolio evidence claims")
    if (
        type(snapshot["notice"]) is not str
        or snapshot["notice"] != "Administrative evidence only; external payments are not verified."
    ):
        raise ValueError("Invalid portfolio evidence notice")
    if type(snapshot["pages"]) is not list or type(snapshot["evidence_pages"]) is not list:
        raise ValueError("Invalid portfolio evidence pages")
    if not 1 <= len(snapshot["pages"]) == len(snapshot["evidence_pages"]) <= 100001:
        raise ValueError("Invalid portfolio evidence page count")
    expected_keys = {"expected_minor", "recorded_minor", "remaining_minor", "excess_minor", "requires_review"}
    if type(snapshot["summary"]) is not dict or set(snapshot["summary"]) != expected_keys:
        raise ValueError("Invalid portfolio evidence totals")
    totals = dict.fromkeys(expected_keys, 0)
    last_id = 0
    count = 0
    for index, (metadata, page) in enumerate(zip(snapshot["pages"], snapshot["evidence_pages"])):
        if type(metadata) is not dict or set(metadata) != {"after_id", "count", "sha256"}:
            raise ValueError("Invalid portfolio page metadata")
        if type(page) is not dict or set(page) != {
            "schema",
            "tenant_id",
            "after_id",
            "through_id",
            "count",
            "next_after_id",
            "currency",
            "summary",
            "items",
            "verified_payment",
            "fiscal_invoice",
            "notice",
            "sha256",
        }:
            raise ValueError("Invalid portfolio page schema")
        if (
            page["schema"] != "packsphere.billing.portfolio.v1"
            or page["tenant_id"] != snapshot["tenant_id"]
            or page["through_id"] != snapshot["through_id"]
            or page["after_id"] != last_id
            or page["currency"] != "EUR"
            or page["verified_payment"] is not False
            or page["fiscal_invoice"] is not False
            or page["notice"] != "Operator evidence only; bank settlement is not verified."
        ):
            raise ValueError("Invalid portfolio page scope")
        if type(page["count"]) is not int or type(page["items"]) is not list or page["count"] != len(page["items"]):
            raise ValueError("Invalid portfolio page items")
        if metadata != {"after_id": last_id, "count": page["count"], "sha256": page["sha256"]}:
            raise ValueError("Portfolio page metadata mismatch")
        if (
            type(page["sha256"]) is not str
            or digest({k: v for k, v in page.items() if k != "sha256"}) != page["sha256"]
        ):
            raise ValueError("Portfolio page digest mismatch")
        if type(page["summary"]) is not dict or set(page["summary"]) != expected_keys:
            raise ValueError("Invalid portfolio page totals")
        calculated = dict.fromkeys(expected_keys, 0)
        previous_draft = last_id
        for item in page["items"]:
            if type(item) is not dict or set(item) != {
                "schema",
                "tenant_id",
                "draft_id",
                "draft_sha256",
                "review_sha256",
                "receipt_digest",
                "currency",
                "expected_minor",
                "recorded_minor",
                "remaining_minor",
                "excess_minor",
                "unmatched_currency_count",
                "unmatched_currency_minor",
                "administrative_status",
                "verified_payment",
                "fiscal_invoice",
                "notice",
                "sha256",
            }:
                raise ValueError("Invalid portfolio settlement schema")
            did = item["draft_id"]
            if type(did) is not int or not previous_draft < did <= snapshot["through_id"]:
                raise ValueError("Invalid portfolio settlement order")
            previous_draft = did
            if (
                item["tenant_id"] != snapshot["tenant_id"]
                or item["currency"] != "EUR"
                or item["verified_payment"] is not False
                or item["fiscal_invoice"] is not False
            ):
                raise ValueError("Invalid portfolio settlement scope")
            for key in ("expected_minor", "recorded_minor", "remaining_minor", "excess_minor"):
                if type(item[key]) is not int or item[key] < 0:
                    raise ValueError("Invalid portfolio settlement amount")
            if (
                type(item["sha256"]) is not str
                or digest({k: v for k, v in item.items() if k != "sha256"}) != item["sha256"]
            ):
                raise ValueError("Portfolio settlement digest mismatch")
            if item["remaining_minor"] != max(item["expected_minor"] - item["recorded_minor"], 0) or item[
                "excess_minor"
            ] != max(item["recorded_minor"] - item["expected_minor"], 0):
                raise ValueError("Portfolio settlement amount mismatch")
            status = item["administrative_status"]
            if status not in (
                "draft",
                "void",
                "currency_review_required",
                "no_evidence",
                "over_recorded",
                "fully_recorded",
                "partially_recorded",
            ):
                raise ValueError("Invalid portfolio settlement status")
            if status not in ("draft", "void"):
                calculated["expected_minor"] += item["expected_minor"]
                calculated["remaining_minor"] += item["remaining_minor"]
            calculated["recorded_minor"] += item["recorded_minor"]
            calculated["excess_minor"] += item["excess_minor"]
            calculated["requires_review"] += status in ("currency_review_required", "over_recorded")
        if calculated != page["summary"]:
            raise ValueError("Portfolio settlement totals do not reconcile")
        for key in expected_keys:
            if type(page["summary"][key]) is not int or page["summary"][key] < 0:
                raise ValueError("Invalid portfolio page amounts")
            totals[key] += page["summary"][key]
        count += page["count"]
        if index < len(snapshot["pages"]) - 1:
            if type(page["next_after_id"]) is not int or page["next_after_id"] <= last_id:
                raise ValueError("Invalid portfolio page cursor")
            if not page["items"] or page["items"][-1].get("draft_id") != page["next_after_id"]:
                raise ValueError("Portfolio cursor does not match evidence")
            last_id = page["next_after_id"]
        elif page["next_after_id"] is not None:
            raise ValueError("Portfolio final page has cursor")
    if count != snapshot["count"] or totals != snapshot["summary"]:
        raise ValueError("Portfolio evidence aggregate mismatch")
    if (
        type(snapshot["sha256"]) is not str
        or digest({k: v for k, v in snapshot.items() if k not in ("sha256", "authentication")}) != snapshot["sha256"]
    ):
        raise ValueError("Portfolio snapshot digest mismatch")
    if auth is not None:
        expected = hmac.new(
            hmac_key,
            ("packsphere.billing.portfolio.snapshot.v1\n" + snapshot["sha256"]).encode("ascii"),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(expected, auth["mac"]):
            raise ValueError("Portfolio authentication failed")
    return {
        "valid": True,
        "tenant_id": snapshot["tenant_id"],
        "count": count,
        "through_id": snapshot["through_id"],
        "sha256": snapshot["sha256"],
        "verified_payment": False,
        "fiscal_invoice": False,
    }
