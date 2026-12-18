"""Manual, non-fiscal reconciliation of external receipt references. Never charges money."""

import hashlib
import json
import re
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from .db import BillingDraftRecord, BillingReceiptEvidence
from .billing_draft_store import read_record
from .billing_review import history
from .audit import event as audit_event

REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}$")
SOURCE = re.compile(r"^[a-z][a-z0-9_-]{0,39}$")


def digest(payload):
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _item(row):
    payload = dict(
        tenant_id=row.tenant_id,
        draft_id=row.draft_id,
        actor_id=row.actor_id,
        reference=row.reference,
        amount_minor=row.amount_minor,
        currency=row.currency,
        source=row.source,
        review_sha256=row.review_sha256,
    )
    if digest(payload) != row.evidence_sha256:
        raise ValueError("Receipt evidence integrity failure")
    return dict(id=row.id, **payload, sha256=row.evidence_sha256, verified_payment=False, fiscal_receipt=False)


def reconcile(db, tenant_id, draft_id):
    record = db.scalar(
        select(BillingDraftRecord).where(BillingDraftRecord.id == draft_id, BillingDraftRecord.tenant_id == tenant_id)
    )
    if record is None:
        raise LookupError("Draft not found")
    read_record(record)
    review = history(db, tenant_id, draft_id)
    rows = db.scalars(
        select(BillingReceiptEvidence)
        .where(BillingReceiptEvidence.tenant_id == tenant_id, BillingReceiptEvidence.draft_id == draft_id)
        .order_by(BillingReceiptEvidence.id)
    ).all()
    items = [_item(row) for row in rows]
    # Never present mixed-currency minor units as a single monetary amount.
    totals_by_currency = {}
    for item in items:
        totals_by_currency[item["currency"]] = totals_by_currency.get(item["currency"], 0) + item["amount_minor"]
    totals_by_currency = dict(sorted(totals_by_currency.items()))
    result = dict(
        draft_id=draft_id,
        review_state=review["state"],
        receipts=items,
        recorded_minor=sum(item["amount_minor"] for item in items) if len(totals_by_currency) <= 1 else None,
        totals_by_currency=totals_by_currency,
        verified_payment=False,
        non_fiscal=True,
    )
    result["sha256"] = digest(result)
    return result


def record(db, tenant_id, draft_id, *, actor_id, reference, amount_minor, currency="EUR", source="external"):
    if (
        not isinstance(reference, str)
        or not REF.fullmatch(reference)
        or not isinstance(source, str)
        or not SOURCE.fullmatch(source)
        or not isinstance(currency, str)
        or not re.fullmatch("[A-Z]{3}", currency)
        or type(amount_minor) is not int
        or not 0 < amount_minor < 10**15
    ):
        raise ValueError("Invalid receipt reference, currency or positive minor-unit amount")
    parent = db.scalar(
        select(BillingDraftRecord)
        .where(BillingDraftRecord.id == draft_id, BillingDraftRecord.tenant_id == tenant_id)
        .with_for_update()
    )
    if parent is None:
        raise LookupError("Draft not found")
    current = history(db, tenant_id, draft_id)
    if current["state"] != "reviewed":
        raise ValueError("Receipts require a reviewed, non-void draft")
    payload = dict(
        tenant_id=tenant_id,
        draft_id=draft_id,
        actor_id=actor_id,
        reference=reference,
        amount_minor=amount_minor,
        currency=currency,
        source=source,
        review_sha256=current["head_sha256"],
    )
    sha = digest(payload)
    old = db.scalar(
        select(BillingReceiptEvidence).where(
            BillingReceiptEvidence.tenant_id == tenant_id,
            BillingReceiptEvidence.source == source,
            BillingReceiptEvidence.reference == reference,
        )
    )
    if old:
        if old.evidence_sha256 != sha or _item(old)["sha256"] != sha:
            raise ValueError("External receipt reference already used")
        return reconcile(db, tenant_id, draft_id)
    try:
        with db.begin_nested():
            db.add(BillingReceiptEvidence(**payload, evidence_sha256=sha))
            db.flush()
            audit_event(
                db,
                actor_id=actor_id,
                tenant_id=tenant_id,
                action="billing.receipt.recorded",
                resource=f"/billing/drafts/{draft_id}/receipts",
                method="POST",
                status_code=201,
                commit=False,
            )
    except IntegrityError:
        db.rollback()
        raise ValueError("External receipt reference already used") from None
    except Exception:
        db.rollback()
        raise
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    return reconcile(db, tenant_id, draft_id)


def _plan_batch(db, tenant_id, draft_id, *, actor_id, entries, expected_review_sha256, lock_parent=True):
    """Single validation path for preview and commit. No mutations."""
    if not isinstance(entries, list) or not 1 <= len(entries) <= 500:
        raise ValueError("Receipt batch must contain 1..500 entries")
    if not isinstance(expected_review_sha256, str) or not re.fullmatch("[0-9a-f]{64}", expected_review_sha256):
        raise ValueError("Invalid expected review digest")
    query = select(BillingDraftRecord).where(
        BillingDraftRecord.id == draft_id, BillingDraftRecord.tenant_id == tenant_id
    )
    parent = db.scalar(query.with_for_update() if lock_parent else query)
    if parent is None:
        raise LookupError("Draft not found")
    read_record(parent)
    current = history(db, tenant_id, draft_id)
    if current["state"] != "reviewed" or current["head_sha256"] != expected_review_sha256:
        raise ValueError("Receipt batch requires the current reviewed draft")
    existing = db.scalars(select(BillingReceiptEvidence).where(BillingReceiptEvidence.tenant_id == tenant_id)).all()
    # Reject corruption in existing tenant evidence, even in rows unrelated to the incoming batch.
    index = {}
    for row in existing:
        _item(row)
        index[(row.source, row.reference)] = row
    seen = {}
    new_rows = []
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"reference", "amount_minor", "currency", "source"}:
            raise ValueError("Invalid receipt batch entry")
        reference, amount_minor, currency, source = (
            entry[k] for k in ("reference", "amount_minor", "currency", "source")
        )
        if (
            not isinstance(reference, str)
            or not REF.fullmatch(reference)
            or not isinstance(source, str)
            or not SOURCE.fullmatch(source)
            or not isinstance(currency, str)
            or not re.fullmatch("[A-Z]{3}", currency)
            or type(amount_minor) is not int
            or not 0 < amount_minor < 10**15
        ):
            raise ValueError("Invalid receipt batch entry")
        payload = dict(
            tenant_id=tenant_id,
            draft_id=draft_id,
            actor_id=actor_id,
            reference=reference,
            amount_minor=amount_minor,
            currency=currency,
            source=source,
            review_sha256=current["head_sha256"],
        )
        sha = digest(payload)
        key = (source, reference)
        if key in seen and seen[key] != sha:
            raise ValueError("Conflicting duplicate receipt in batch")
        if key in seen:
            continue
        seen[key] = sha
        old = index.get(key)
        if old is not None:
            if old.evidence_sha256 != sha or _item(old)["sha256"] != sha:
                raise ValueError("External receipt reference already used")
        else:
            new_rows.append(BillingReceiptEvidence(**payload, evidence_sha256=sha))
    manifest = dict(
        schema="packsphere.billing.receipt-batch-preview.v1",
        tenant_id=tenant_id,
        draft_id=draft_id,
        review_sha256=current["head_sha256"],
        distinct_count=len(seen),
        new_count=len(new_rows),
        replay_count=len(seen) - len(new_rows),
        references=[
            {"source": source, "reference": reference, "sha256": sha}
            for (source, reference), sha in sorted(seen.items())
        ],
        verified_payment=False,
        fiscal_receipt=False,
    )
    manifest["sha256"] = digest(manifest)
    return new_rows, manifest


def preview_batch(db, tenant_id, draft_id, *, actor_id, entries, expected_review_sha256):
    """Read-only deterministic preview; commit always revalidates independently."""
    _, manifest = _plan_batch(
        db,
        tenant_id,
        draft_id,
        actor_id=actor_id,
        entries=entries,
        expected_review_sha256=expected_review_sha256,
        lock_parent=False,
    )
    return manifest


def record_batch(db, tenant_id, draft_id, *, actor_id, entries, expected_review_sha256, expected_preview_sha256=None):
    """Atomic batch with optional optimistic approval of the exact preview."""
    new_rows, manifest = _plan_batch(
        db, tenant_id, draft_id, actor_id=actor_id, entries=entries, expected_review_sha256=expected_review_sha256
    )
    if expected_preview_sha256 is not None and expected_preview_sha256 != manifest["sha256"]:
        raise ValueError("Batch preview changed since approval")
    try:
        with db.begin_nested():
            db.add_all(new_rows)
            db.flush()
            if new_rows:
                audit_event(
                    db,
                    actor_id=actor_id,
                    tenant_id=tenant_id,
                    action="billing.receipt.batch",
                    resource=f"/billing/drafts/{draft_id}/receipts/batch",
                    method="POST",
                    status_code=201,
                    commit=False,
                )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ValueError("Concurrent receipt reference conflict") from None
    except Exception:
        db.rollback()
        raise
    result = reconcile(db, tenant_id, draft_id)
    result["batch_new_records"] = len(new_rows)
    result["batch_replayed_records"] = manifest["replay_count"]
    result["approved_preview_sha256"] = manifest["sha256"]
    return result
