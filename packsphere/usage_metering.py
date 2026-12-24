"""Insert usage ledger and delivery outbox into an existing business transaction.

Callers own the commit and roll back these entries with the corresponding write.
"""

import json
from sqlalchemy import select, text
from .db import LedgerEvent, OutboxEvent, StorageClock, StorageDelta
from .jobqueue import lease_now
from .billing import UNITS
from .outbox import validate_usage_event


def record(db, tenant_id: int, key: str, kind: str, quantity: int) -> bool:
    if kind not in UNITS or type(quantity) is not int or quantity < 0:
        raise ValueError("Invalid usage event")
    if type(tenant_id) is not int or tenant_id < 1:
        raise ValueError("Invalid tenant id")
    # Outbox keys add 'ledger:' (7 characters) to the 150-char DB column.
    if not isinstance(key, str) or not 1 <= len(key) <= 143:
        raise ValueError("Invalid usage key")
    if db.get_bind().dialect.name == "postgresql":
        # A concurrent replay can race the first insert before its unique key
        # becomes visible. Serialize only that key, then validate the stored pair.
        db.execute(text("SELECT pg_advisory_xact_lock(62844, hashtext(:key))"), {"key": key})
    old = db.scalar(select(LedgerEvent).where(LedgerEvent.event_key == key))
    if old is not None:
        if (old.tenant_id, old.kind, old.quantity, old.unit) != (tenant_id, kind, quantity, UNITS[kind]):
            raise ValueError("Usage event identity collision")
        paired = db.scalar(select(OutboxEvent).where(OutboxEvent.event_key == "ledger:" + key))
        if paired is None or paired.tenant_id != tenant_id or paired.event_type != "usage.recorded":
            raise ValueError("Usage ledger/outbox pair missing or inconsistent")
        try:
            payload = json.loads(paired.payload)
        except (ValueError, TypeError) as exc:
            raise ValueError("Usage ledger/outbox payload corrupted") from exc
        if payload != {"event_key": key, "kind": kind, "quantity": quantity, "unit": UNITS[kind]}:
            raise ValueError("Usage ledger/outbox payload mismatch")
        validate_usage_event(db, paired)
        return False
    if kind == "upload_bytes" and key.startswith(("artifact-upload:", "oci-upload:", "oci-upload-v2:")):
        # Only a new server-managed upload changes occupancy. Replays return above.
        if db.get(StorageClock, tenant_id, with_for_update=True) is not None:
            db.add(StorageDelta(event_key=key, tenant_id=tenant_id, observed_at=lease_now(db), byte_count=quantity))
    db.add(LedgerEvent(tenant_id=tenant_id, event_key=key, kind=kind, quantity=quantity, unit=UNITS[kind]))
    db.add(
        OutboxEvent(
            tenant_id=tenant_id,
            event_key="ledger:" + key,
            event_type="usage.recorded",
            payload=json.dumps({"event_key": key, "kind": kind, "quantity": quantity, "unit": UNITS[kind]}),
        )
    )
    return True
