"""Durable transactional outbox: retries and dead-letter inspection.

The database transaction protects internal validation and acknowledgement.
External side-effects require consumer-level idempotency using event_key.
"""

import json
from datetime import datetime, timedelta, timezone
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session
from .db import OutboxEvent, LedgerEvent
from .billing import UNITS
from .writer_fencing import guard_transaction


def _unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate outbox payload field")
        result[key] = value
    return result


def _retry_delay(base_seconds: int, attempts: int) -> int:
    """Cap exponential growth before exponentiation, even for corrupt counters."""
    if attempts < 1:
        raise ValueError("Invalid outbox attempt counter")
    return min(base_seconds * (1 << min(attempts - 1, 17)), 86400)


def validate_usage_event(db: Session, event: OutboxEvent):
    if event.event_type != "usage.recorded":
        raise ValueError("Unsupported outbox event type")
    payload = json.loads(event.payload, object_pairs_hook=_unique_fields)
    if not isinstance(payload, dict) or set(payload) != {"event_key", "kind", "quantity", "unit"}:
        raise ValueError("Invalid outbox payload schema")
    if (
        not isinstance(payload["event_key"], str)
        or not payload["event_key"]
        or event.event_key != "ledger:" + payload["event_key"]
        or type(payload["quantity"]) is not int
        or not isinstance(payload["kind"], str)
        or not isinstance(payload["unit"], str)
    ):
        raise ValueError("Outbox event identity or field type mismatch")
    ledger = db.scalar(select(LedgerEvent).where(LedgerEvent.event_key == payload["event_key"]))
    if ledger is None or ledger.tenant_id != event.tenant_id:
        raise ValueError("Missing or cross-tenant ledger event")
    if (ledger.kind, ledger.quantity, ledger.unit) != (payload["kind"], payload["quantity"], payload["unit"]):
        raise ValueError("Outbox payload differs from ledger")
    if ledger.kind not in UNITS or ledger.unit != UNITS[ledger.kind] or ledger.quantity < 0:
        raise ValueError("Invalid usage metric or ledger quantity")


def dispatch_batch(
    session_factory,
    handler=validate_usage_event,
    limit=100,
    *,
    max_attempts=5,
    base_retry_seconds=15,
    now=None,
    raise_on_error=True,
):
    """Dispatch eligible events, serializing concurrent PostgreSQL workers.

    On failure persist an exponential retry or dead-letter record; explicit
    raise_on_error keeps compatibility with the initial one-shot dispatcher.
    """
    if (
        type(limit) is not int
        or not 1 <= limit <= 1000
        or type(max_attempts) is not int
        or max_attempts < 1
        or type(base_retry_seconds) is not int
        or base_retry_seconds < 1
    ):
        raise ValueError("Invalid dispatcher settings")
    now = now or datetime.now(timezone.utc)
    delivered = 0
    for _ in range(limit):
        with session_factory() as db:
            guard_transaction(db)
            query = (
                select(OutboxEvent)
                .where(
                    OutboxEvent.delivered.is_(False),
                    OutboxEvent.dead_letter.is_(False),
                    or_(OutboxEvent.next_attempt_at.is_(None), OutboxEvent.next_attempt_at <= now),
                )
                .order_by(OutboxEvent.id)
                .limit(1)
            )
            if db.bind.dialect.name == "postgresql":
                query = query.with_for_update(skip_locked=True)
            event = db.scalar(query)
            if event is None:
                break
            try:
                # Savepoint rolls back partial handler writes without losing retry metadata.
                with db.begin_nested():
                    handler(db, event)
            except Exception as exc:
                event.attempts += 1
                event.last_error = f"{type(exc).__name__}: {exc}"[:500]
                if event.attempts >= max_attempts:
                    event.dead_letter = True
                    event.next_attempt_at = None
                else:
                    event.next_attempt_at = now + timedelta(seconds=_retry_delay(base_retry_seconds, event.attempts))
                db.commit()
                if raise_on_error:
                    raise
                continue
            event.delivered = True
            event.last_error = None
            event.next_attempt_at = None
            db.commit()
            delivered += 1
    return delivered


def outbox_stats(session_factory, tenant_id=None):
    if tenant_id is not None and (type(tenant_id) is not int or tenant_id < 1):
        raise ValueError("Invalid tenant")
    with session_factory() as db:
        base = select(func.count()).select_from(OutboxEvent)
        if tenant_id is not None:
            base = base.where(OutboxEvent.tenant_id == tenant_id)
        total = db.scalar(base) or 0
        delivered = db.scalar(base.where(OutboxEvent.delivered.is_(True))) or 0
        dead_letter = db.scalar(base.where(OutboxEvent.dead_letter.is_(True))) or 0
        return {
            "total": total,
            "pending": total - delivered - dead_letter,
            "delivered": delivered,
            "dead_letter": dead_letter,
        }


def requeue_dead_letter(db: Session, event_id: int, tenant_id: int):
    if any(type(v) is not int or v < 1 for v in (event_id, tenant_id)):
        raise ValueError("Invalid event or tenant")
    guard_transaction(db)
    event = db.scalar(
        select(OutboxEvent).where(
            OutboxEvent.id == event_id, OutboxEvent.tenant_id == tenant_id, OutboxEvent.dead_letter.is_(True)
        )
    )
    if event is None:
        return False
    # Do not automatically requeue malformed or cross-tenant billing messages.
    validate_usage_event(db, event)
    event.dead_letter = False
    event.attempts = 0
    event.next_attempt_at = None
    event.last_error = None
    db.commit()
    return True


def inspect_dead_letter(db: Session, event_id: int, tenant_id: int):
    """Read-only examination of the ledger linkage before manual replay."""
    if any(type(v) is not int or v < 1 for v in (event_id, tenant_id)):
        raise ValueError("Invalid event or tenant")
    event = db.scalar(
        select(OutboxEvent).where(
            OutboxEvent.id == event_id, OutboxEvent.tenant_id == tenant_id, OutboxEvent.dead_letter.is_(True)
        )
    )
    if event is None:
        return {"found": False, "valid": False}
    try:
        validate_usage_event(db, event)
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        return {"found": True, "valid": False, "reason": str(exc), "id": event.id}
    return {"found": True, "valid": True, "id": event.id, "event_key": event.event_key, "attempts": event.attempts}


def review_dead_letters(db: Session, tenant_id: int, *, limit: int = 100, apply: bool = False):
    """Inspect a bounded tenant batch and optionally requeue valid events atomically.

    A PostgreSQL row lock serializes review/requeue with dispatchers. Invalid
    records are never replayed; with apply=True, the entire selected batch must
    validate before any row is changed. Dry runs are strictly read-only.
    """
    if type(tenant_id) is not int or tenant_id < 1 or type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Invalid tenant or review limit")
    if type(apply) is not bool:
        raise ValueError("Invalid apply mode")
    guard_transaction(db, dry_run=not apply)
    query = (
        select(OutboxEvent)
        .where(OutboxEvent.tenant_id == tenant_id, OutboxEvent.dead_letter.is_(True), OutboxEvent.delivered.is_(False))
        .order_by(OutboxEvent.id)
        .limit(limit)
    )
    if apply and db.bind.dialect.name == "postgresql":
        query = query.with_for_update()
    rows = db.scalars(query).all()
    findings = []
    for event in rows:
        try:
            validate_usage_event(db, event)
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            findings.append({"id": event.id, "valid": False, "reason": str(exc)})
        else:
            findings.append({"id": event.id, "valid": True})
    safe = all(item["valid"] for item in findings)
    if apply and safe:
        for event in rows:
            event.dead_letter = False
            event.attempts = 0
            event.last_error = None
            event.next_attempt_at = None
        db.commit()
    return {
        "tenant_id": tenant_id,
        "reviewed": len(findings),
        "valid": safe,
        "requeued": len(rows) if apply and safe else 0,
        "dry_run": not apply,
        "events": findings,
    }
