"""Tenant-isolated, read-only administrative receipt evidence ledger.

Pages are bounded by a fixed ID watermark for reproducible exports. This
is not a bank payment confirmation or a fiscal ledger.
"""

from sqlalchemy import select, func
from .db import BillingReceiptEvidence
from .billing_receipts import _item, digest


def page(db, tenant_id, *, after_id=0, through_id=None, limit=100):
    if type(after_id) is not int or after_id < 0 or type(limit) is not int or not 1 <= limit <= 500:
        raise ValueError("Invalid receipt ledger pagination")
    if through_id is not None and (type(through_id) is not int or through_id < 0):
        raise ValueError("Invalid receipt ledger watermark")
    if through_id is None:
        through_id = (
            db.scalar(select(func.max(BillingReceiptEvidence.id)).where(BillingReceiptEvidence.tenant_id == tenant_id))
            or 0
        )
    if after_id > through_id:
        raise ValueError("Cursor exceeds receipt ledger watermark")
    rows = db.scalars(
        select(BillingReceiptEvidence)
        .where(
            BillingReceiptEvidence.tenant_id == tenant_id,
            BillingReceiptEvidence.id > after_id,
            BillingReceiptEvidence.id <= through_id,
        )
        .order_by(BillingReceiptEvidence.id.asc())
        .limit(limit + 1)
    ).all()
    items = [_item(row) for row in rows[:limit]]
    # Existing evidence must not silently become verified just because it is exported.
    totals = {}
    for item in items:
        if type(item["amount_minor"]) is not int or not 0 < item["amount_minor"] < 10**15:
            raise ValueError("Invalid receipt ledger amount")
        currency = item["currency"]
        if (
            not isinstance(currency, str)
            or len(currency) != 3
            or not currency.isascii()
            or not currency.isupper()
            or not currency.isalpha()
        ):
            raise ValueError("Invalid receipt ledger currency")
        totals[currency] = totals.get(currency, 0) + item["amount_minor"]
    result = dict(
        schema="packsphere.billing.receipt-ledger.v1",
        tenant_id=tenant_id,
        after_id=after_id,
        through_id=through_id,
        count=len(items),
        next_after_id=items[-1]["id"] if len(rows) > limit else None,
        totals_by_currency=dict(sorted(totals.items())),
        items=items,
        verified_payment=False,
        non_fiscal=True,
    )
    result["sha256"] = digest(result)
    return result


def verify_page(document):
    """Offline structural and integrity verification of a ledger page."""
    if not isinstance(document, dict) or set(document) != {
        "schema",
        "tenant_id",
        "after_id",
        "through_id",
        "count",
        "next_after_id",
        "totals_by_currency",
        "items",
        "verified_payment",
        "non_fiscal",
        "sha256",
    }:
        raise ValueError("Invalid receipt ledger document")
    payload = {k: v for k, v in document.items() if k != "sha256"}
    if not isinstance(document["sha256"], str) or digest(payload) != document["sha256"]:
        raise ValueError("Receipt ledger document integrity failure")
    if (
        document["schema"] != "packsphere.billing.receipt-ledger.v1"
        or document["verified_payment"] is not False
        or document["non_fiscal"] is not True
        or type(document["tenant_id"]) is not int
        or document["tenant_id"] <= 0
        or type(document["after_id"]) is not int
        or type(document["through_id"]) is not int
        or not 0 <= document["after_id"] <= document["through_id"]
        or type(document["count"]) is not int
        or not 0 <= document["count"] <= 500
        or not isinstance(document["items"], list)
        or len(document["items"]) != document["count"]
    ):
        raise ValueError("Invalid receipt ledger metadata")
    previous, totals = document["after_id"], {}
    for item in document["items"]:
        if not isinstance(item, dict) or set(item) != {
            "id",
            "tenant_id",
            "draft_id",
            "actor_id",
            "reference",
            "amount_minor",
            "currency",
            "source",
            "review_sha256",
            "sha256",
            "verified_payment",
            "fiscal_receipt",
        }:
            raise ValueError("Invalid receipt ledger entry")
        if (
            type(item["id"]) is not int
            or not previous < item["id"] <= document["through_id"]
            or type(item["tenant_id"]) is not int
            or item["tenant_id"] != document["tenant_id"]
            or item["verified_payment"] is not False
            or item["fiscal_receipt"] is not False
            or type(item["amount_minor"]) is not int
            or not 0 < item["amount_minor"] < 10**15
            or not isinstance(item["currency"], str)
            or len(item["currency"]) != 3
            or not item["currency"].isascii()
            or not item["currency"].isalpha()
            or not item["currency"].isupper()
        ):
            raise ValueError("Invalid receipt ledger entry")
        evidence = {
            k: item[k]
            for k in (
                "tenant_id",
                "draft_id",
                "actor_id",
                "reference",
                "amount_minor",
                "currency",
                "source",
                "review_sha256",
            )
        }
        if digest(evidence) != item["sha256"]:
            raise ValueError("Receipt ledger evidence integrity failure")
        totals[item["currency"]] = totals.get(item["currency"], 0) + item["amount_minor"]
        previous = item["id"]
    if dict(sorted(totals.items())) != document["totals_by_currency"]:
        raise ValueError("Receipt ledger totals mismatch")
    cursor = document["next_after_id"]
    if cursor is not None and (type(cursor) is not int or not document["items"] or cursor != previous):
        raise ValueError("Invalid receipt ledger cursor")
    if cursor is None and document["items"] and previous > document["through_id"]:
        raise ValueError("Receipt ledger invalid terminal cursor")
    if document["items"] and document["items"][0]["id"] <= document["after_id"]:
        raise ValueError("Receipt ledger cursor does not advance")
    return True


def verify_pages(documents):
    """Stream-verify complete ordered ledger pages without retaining the archive.

    Accept an iterable (not just a list); every page is checked before its
    totals are incorporated.  The iterator must finish with a terminal page.
    """
    try:
        iterator = iter(documents)
    except TypeError as exc:
        raise ValueError("Invalid receipt ledger pages") from exc
    tenant = watermark = None
    previous = 0
    totals = {}
    count = pages = 0
    terminal = False
    for document in iterator:
        if pages >= 10000 or terminal:
            raise ValueError("Receipt ledger has too many pages or trailing pages")
        verify_page(document)
        if pages == 0:
            tenant, watermark = document["tenant_id"], document["through_id"]
            if document["after_id"] != 0:
                raise ValueError("Receipt ledger must start at cursor zero")
        if document["tenant_id"] != tenant or document["through_id"] != watermark or document["after_id"] != previous:
            raise ValueError("Receipt ledger page continuity failure")
        cursor = document["next_after_id"]
        if cursor is None:
            terminal = True
        elif cursor <= previous:
            raise ValueError("Receipt ledger cursor does not advance")
        previous = cursor if cursor is not None else (document["items"][-1]["id"] if document["items"] else previous)
        count += document["count"]
        pages += 1
        for currency, amount in document["totals_by_currency"].items():
            totals[currency] = totals.get(currency, 0) + amount
    if not pages or not terminal:
        raise ValueError("Receipt ledger is incomplete")
    return {
        "verified": True,
        "tenant_id": tenant,
        "through_id": watermark,
        "pages": pages,
        "count": count,
        "totals_by_currency": dict(sorted(totals.items())),
    }
