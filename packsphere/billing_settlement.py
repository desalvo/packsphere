"""Read-only administrative settlement of reviewed non-fiscal drafts and external evidence.

Never proves receipt of funds or marks an invoice as paid.
"""

from decimal import Decimal, InvalidOperation
from .billing_receipts import reconcile, digest
from .billing_draft_store import read_record
from .billing_review import history
from .db import BillingDraftRecord
from sqlalchemy import select


def settlement(db, tenant_id: int, draft_id: int) -> dict:
    row = db.scalar(
        select(BillingDraftRecord).where(BillingDraftRecord.tenant_id == tenant_id, BillingDraftRecord.id == draft_id)
    )
    if row is None:
        raise LookupError("Draft not found")
    document = read_record(row)["document"]
    review = history(db, tenant_id, draft_id)
    evidence = reconcile(db, tenant_id, draft_id)
    try:
        cents = Decimal(str(document["total_eur"])) * 100
    except (InvalidOperation, KeyError, TypeError) as exc:
        raise ValueError("Invalid draft total") from exc
    if not cents.is_finite() or cents < 0 or cents != cents.to_integral_value():
        raise ValueError("Invalid minor-unit total")
    expected = int(cents)
    matching = [r for r in evidence["receipts"] if r["currency"] == "EUR"]
    foreign = [r for r in evidence["receipts"] if r["currency"] != "EUR"]
    recorded = sum(r["amount_minor"] for r in matching)
    if review["state"] != "reviewed" and evidence["receipts"]:
        raise ValueError("Receipt evidence on a draft that is not reviewed")
    result = {
        "schema": "packsphere.billing.settlement.v1",
        "tenant_id": tenant_id,
        "draft_id": draft_id,
        "draft_sha256": row.document_sha256,
        "review_sha256": review["head_sha256"],
        "receipt_digest": evidence["sha256"],
        "currency": "EUR",
        "expected_minor": expected,
        "recorded_minor": recorded,
        "remaining_minor": max(expected - recorded, 0),
        "excess_minor": max(recorded - expected, 0),
        "unmatched_currency_count": len(foreign),
        "unmatched_currency_minor": {
            currency: sum(r["amount_minor"] for r in foreign if r["currency"] == currency)
            for currency in sorted({r["currency"] for r in foreign})
        },
        "administrative_status": (
            "void"
            if review["state"] == "void"
            else "draft"
            if review["state"] != "reviewed"
            else "currency_review_required"
            if foreign
            else "no_evidence"
            if not matching
            else "over_recorded"
            if recorded > expected
            else "fully_recorded"
            if recorded == expected
            else "partially_recorded"
        ),
        "verified_payment": False,
        "fiscal_invoice": False,
        "notice": "Operator-entered evidence only; bank settlement and fiscal status are not verified.",
    }
    result["sha256"] = digest(result)
    return result
