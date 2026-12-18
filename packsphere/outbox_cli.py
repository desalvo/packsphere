"""Operational CLI for transactional usage outbox; no direct external side effects."""

import argparse
import json
from sqlalchemy import select
from .config import Settings
from .db import OutboxEvent, make_engine, session_factory
from .outbox import dispatch_batch, outbox_stats, requeue_dead_letter, inspect_dead_letter, review_dead_letters


def list_dead_letters(factory, tenant_id, limit=100):
    if tenant_id < 1 or not 1 <= limit <= 1000:
        raise ValueError("Invalid tenant or limit")
    with factory() as db:
        rows = db.scalars(
            select(OutboxEvent)
            .where(OutboxEvent.tenant_id == tenant_id, OutboxEvent.dead_letter.is_(True))
            .order_by(OutboxEvent.id)
            .limit(limit)
        ).all()
        return [
            {
                "id": row.id,
                "event_key": row.event_key,
                "event_type": row.event_type,
                "attempts": row.attempts,
                "last_error": row.last_error,
            }
            for row in rows
        ]


def run_cli(argv=None, *, factory=None):
    parser = argparse.ArgumentParser(description="PackSphere transactional outbox operations")
    subs = parser.add_subparsers(dest="command", required=True)
    stats = subs.add_parser("stats")
    stats.add_argument("--tenant", type=int)
    inspect = subs.add_parser("inspect")
    inspect.add_argument("--tenant", type=int, required=True)
    inspect.add_argument("--event-id", type=int, required=True)
    dispatch = subs.add_parser("dispatch")
    dispatch.add_argument("--limit", type=int, default=100)
    dispatch.add_argument("--max-attempts", type=int, default=5)
    dispatch.add_argument("--retry-seconds", type=int, default=15)
    listing = subs.add_parser("dead-letters")
    listing.add_argument("--tenant", type=int, required=True)
    listing.add_argument("--limit", type=int, default=100)
    requeue = subs.add_parser("requeue")
    requeue.add_argument("--tenant", type=int, required=True)
    requeue.add_argument("--event-id", type=int, required=True)
    requeue.add_argument("--confirm", action="store_true", help="Required to change event state")
    requeue.add_argument("--validate", action="store_true", help="Require ledger integrity before replay")
    review = subs.add_parser("review", help="Dry-run or atomically requeue a validated tenant batch")
    review.add_argument("--tenant", type=int, required=True)
    review.add_argument("--limit", type=int, default=100)
    review.add_argument("--confirm", action="store_true", help="Requeue all selected events only if all validate")
    args = parser.parse_args(argv)
    if (
        args.command in {"dead-letters", "requeue", "inspect", "stats", "review"}
        and getattr(args, "tenant", None) is not None
        and args.tenant < 1
    ):
        parser.error("tenant must be positive")
    if args.command in {"requeue", "inspect"} and args.event_id < 1:
        parser.error("event ID must be positive")
    if args.command == "requeue" and not args.confirm:
        parser.error("requeue requires --confirm")
    engine = None
    if factory is None:
        engine = make_engine(Settings())
        factory = session_factory(engine)
    try:
        if args.command == "stats":
            result = outbox_stats(factory, args.tenant)
        elif args.command == "dispatch":
            try:
                count = dispatch_batch(
                    factory,
                    limit=args.limit,
                    max_attempts=args.max_attempts,
                    base_retry_seconds=args.retry_seconds,
                    raise_on_error=False,
                )
            except ValueError as exc:
                parser.error(str(exc))
            result = {"delivered_in_run": count, **outbox_stats(factory)}
        elif args.command == "review":
            with factory() as db:
                result = review_dead_letters(db, args.tenant, limit=args.limit, apply=args.confirm)
        elif args.command == "inspect":
            with factory() as db:
                result = inspect_dead_letter(db, args.event_id, args.tenant)
        elif args.command == "dead-letters":
            try:
                result = list_dead_letters(factory, args.tenant, args.limit)
            except ValueError as exc:
                parser.error(str(exc))
        else:
            with factory() as db:
                if args.validate:
                    inspection = inspect_dead_letter(db, args.event_id, args.tenant)
                    if not inspection["valid"]:
                        result = {"requeued": False, "inspection": inspection}
                    else:
                        result = {"requeued": requeue_dead_letter(db, args.event_id, args.tenant)}
                else:
                    result = {"requeued": requeue_dead_letter(db, args.event_id, args.tenant)}
        print(json.dumps(result, sort_keys=True))
        return (
            0
            if (
                args.command not in {"requeue", "review"}
                or (result["requeued"] if args.command == "requeue" else result["valid"])
            )
            else 1
        )
    finally:
        if engine is not None:
            engine.dispose()


def main():
    raise SystemExit(run_cli())


if __name__ == "__main__":
    main()
