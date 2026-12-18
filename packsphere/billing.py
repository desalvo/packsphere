"""Deterministic, side-effect-free usage rating. No payment processing."""

from decimal import Decimal, ROUND_HALF_UP
from sqlalchemy import select
from .db import LedgerEvent

# Per million bytes, million byte-hours or job; currency is EUR.
RATE_CARDS = {
    "community": {"upload_bytes": "0", "download_bytes": "0", "storage_byte_hours": "0", "publish_jobs": "0"},
    "developer": {
        "upload_bytes": "0.01",
        "download_bytes": "0.05",
        "storage_byte_hours": "0.002",
        "publish_jobs": "0.10",
    },
    "team": {"upload_bytes": "0.005", "download_bytes": "0.03", "storage_byte_hours": "0.001", "publish_jobs": "0.05"},
}
UNITS = {"upload_bytes": "bytes", "download_bytes": "bytes", "storage_byte_hours": "byte_hours", "publish_jobs": "jobs"}
DENOMINATORS = {
    "upload_bytes": 1_000_000,
    "download_bytes": 1_000_000,
    "storage_byte_hours": 1_000_000,
    "publish_jobs": 1,
}


def quote(db, tenant_id, plan="community", start=None, end=None):
    if plan not in RATE_CARDS:
        raise ValueError("Unknown plan")
    query = select(LedgerEvent).where(LedgerEvent.tenant_id == tenant_id)
    if start is not None:
        query = query.where(LedgerEvent.created_at >= start)
    if end is not None:
        query = query.where(LedgerEvent.created_at < end)
    counts = {k: 0 for k in UNITS}
    for event in db.scalars(query):
        if event.kind not in counts or event.unit != UNITS[event.kind] or event.quantity < 0:
            raise ValueError("Invalid ledger event")
        counts[event.kind] += event.quantity
    lines = []
    total = Decimal(0)
    for kind, qty in counts.items():
        rate = Decimal(RATE_CARDS[plan][kind])
        amount = (Decimal(qty) / DENOMINATORS[kind] * rate).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
        total += amount
        lines.append(
            {"metric": kind, "quantity": qty, "unit": UNITS[kind], "rate_eur": str(rate), "amount_eur": str(amount)}
        )
    return {
        "plan": plan,
        "currency": "EUR",
        "billable": False,
        "note": "Estimate only: no invoice, subscription, or charge is created",
        "lines": lines,
        "total_eur": str(total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
    }
