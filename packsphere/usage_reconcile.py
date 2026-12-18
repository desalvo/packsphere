"""Read-only verification of ledger/outbox consistency, scoped to a tenant.

This detects omissions and corrupt pairs; it does not infer missing physical
uploads or certify billing accuracy.
"""

from sqlalchemy import select
from .db import LedgerEvent, OutboxEvent
from .outbox import validate_usage_event
from .billing import UNITS


def reconcile_usage(db, tenant_id: int) -> dict:
    if type(tenant_id) is not int or tenant_id < 1:
        raise ValueError("Invalid tenant id")
    ledgers = db.scalars(select(LedgerEvent).where(LedgerEvent.tenant_id == tenant_id)).all()
    outboxes = db.scalars(
        select(OutboxEvent).where(OutboxEvent.tenant_id == tenant_id, OutboxEvent.event_type == "usage.recorded")
    ).all()
    keys = {event.event_key for event in ledgers}
    by_key = {event.event_key for event in outboxes}
    missing = sorted("ledger:" + key for key in keys if "ledger:" + key not in by_key)
    # A globally unique outbox key can exist under another tenant: distinguish
    # foreign-tenant corruption from a genuinely absent outbox row.
    foreign_outboxes = (
        db.scalars(select(OutboxEvent).where(OutboxEvent.event_key.in_(missing))).all() if missing else []
    )
    cross_tenant_outbox = sorted(event.event_key for event in foreign_outboxes if event.tenant_id != tenant_id)
    # In particular detect invalid delivery-state combinations that would
    # otherwise silently disappear from pending/delivered counts.
    invalid_delivery_state = sorted(
        event.event_key
        for event in outboxes
        if (event.dead_letter and event.delivered)
        or (type(event.attempts) is not int or event.attempts < 0)
        or (event.delivered and event.next_attempt_at is not None)
    )
    orphan = sorted(key for key in by_key if not key.startswith("ledger:") or key[7:] not in keys)
    invalid_ledger = sorted(
        [
            event.event_key
            for event in ledgers
            if (
                event.kind not in UNITS
                or event.unit != UNITS.get(event.kind)
                or type(event.quantity) is not int
                or event.quantity < 0
            )
        ]
    )
    failed_delivery = sorted(event.event_key for event in outboxes if event.dead_letter)
    invalid = []
    for event in outboxes:
        try:
            validate_usage_event(db, event)
        except (ValueError, TypeError, KeyError) as error:
            invalid.append({"event_key": event.event_key, "error": str(error)})
    return {
        "tenant_id": tenant_id,
        "ledger_count": len(ledgers),
        "outbox_count": len(outboxes),
        "missing_outbox": missing,
        "orphan_outbox": orphan,
        "invalid_outbox": invalid,
        "invalid_ledger": invalid_ledger,
        "dead_letter_outbox": failed_delivery,
        "cross_tenant_outbox": cross_tenant_outbox,
        "invalid_delivery_state": invalid_delivery_state,
        "consistent": not (
            missing
            or orphan
            or invalid
            or invalid_ledger
            or failed_delivery
            or cross_tenant_outbox
            or invalid_delivery_state
        ),
    }


def main(argv=None):
    """Operational read-only audit; return nonzero if any inconsistency exists."""
    import argparse
    import json
    from .config import Settings
    from .db import make_engine, session_factory, Tenant

    parser = argparse.ArgumentParser(description="Audit tenant usage ledger/outbox pairs (read only)")
    parser.add_argument("--tenant-id", type=int, help="Restrict to one tenant ID")
    args = parser.parse_args(argv)
    if args.tenant_id is not None and args.tenant_id < 1:
        parser.error("Tenant ID must be positive")
    engine = make_engine(Settings())
    with session_factory(engine)() as db:
        tenant_ids = (
            [args.tenant_id] if args.tenant_id is not None else list(db.scalars(select(Tenant.id).order_by(Tenant.id)))
        )
        reports = [reconcile_usage(db, tid) for tid in tenant_ids]
    print(json.dumps({"reports": reports, "consistent": all(r["consistent"] for r in reports)}, sort_keys=True))
    return 0 if all(r["consistent"] for r in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
