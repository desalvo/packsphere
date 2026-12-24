"""Bounded, tenant-serialized recovery of expired storage reservations.

This worker releases *admission holds*, not on-disk OCI blobs. It never
reconciles committed storage with accounting or deletes published artifacts.
"""

import argparse
import json
import logging
import signal
import threading
from datetime import datetime, timezone
from sqlalchemy import select
from .config import Settings
from .db import StorageReservation, Tenant, make_engine, session_factory
from .reservations import lock_tenant
from .writer_fencing import WriterFenceBusy, guard_transaction


def sweep(factory, *, now=None, tenant_id=None, limit=1000, dry_run=False):
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 10000:
        raise ValueError("limit must be between 1 and 10000")
    if tenant_id is not None and (isinstance(tenant_id, bool) or not isinstance(tenant_id, int) or tenant_id <= 0):
        raise ValueError("tenant_id must be a positive integer")
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("now must have a timezone")
    totals = {"expired": 0, "bytes_released": 0, "tenants_examined": 0, "dry_run": dry_run, "limit": limit}
    with factory() as session:
        tids = [tenant_id] if tenant_id is not None else list(session.scalars(select(Tenant.id).order_by(Tenant.id)))
    for tid in tids:
        if totals["expired"] >= limit:
            break
        with factory() as session:
            # Serializes against new reservations and finalization on PostgreSQL.
            guard_transaction(session, dry_run=dry_run)
            lock_tenant(session, tid)
            query = (
                select(StorageReservation)
                .where(
                    StorageReservation.tenant_id == tid,
                    StorageReservation.state == "reserved",
                    StorageReservation.expires_at <= now,
                )
                .order_by(StorageReservation.expires_at, StorageReservation.id)
                .limit(limit - totals["expired"])
            )
            rows = list(session.scalars(query))
            totals["tenants_examined"] += 1
            totals["expired"] += len(rows)
            totals["bytes_released"] += sum(row.bytes_reserved for row in rows)
            if not dry_run:
                for row in rows:
                    row.state = "expired"
                session.commit()
    return totals


def run_loop(
    factory,
    *,
    once=False,
    dry_run=False,
    interval_hours=24,
    tenant_id=None,
    limit=1000,
    stop_event=None,
    sleep=None,
    on_result=None,
):
    """Finish the current transaction, then drain without starting another sweep.

    stop_event is injectable to make signal handling and sleep testable.
    """
    if isinstance(interval_hours, bool) or not isinstance(interval_hours, int) or not 1 <= interval_hours <= 720:
        raise ValueError("interval_hours must be between 1 and 720")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 10000:
        raise ValueError("limit must be between 1 and 10000")
    if tenant_id is not None and (isinstance(tenant_id, bool) or not isinstance(tenant_id, int) or tenant_id <= 0):
        raise ValueError("tenant_id must be positive")
    stop_event = stop_event if stop_event is not None else threading.Event()
    sleep = sleep if sleep is not None else stop_event.wait
    count = 0
    while not stop_event.is_set():
        try:
            result = sweep(factory, tenant_id=tenant_id, limit=limit, dry_run=dry_run)
        except WriterFenceBusy:
            if once:
                raise
            logging.info("Reservation cleanup deferred during coordinated capture")
            sleep(30)
            continue
        count += 1
        if on_result is not None:
            on_result(result)
        if once:
            break
        if stop_event.is_set():
            break
        sleep(interval_hours * 3600)
    return count


def main(argv=None):
    parser = argparse.ArgumentParser(description="Expire abandoned PackSphere storage reservations")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--interval-hours", type=int, default=24)
    parser.add_argument("--tenant-id", type=int)
    parser.add_argument("--limit", type=int, default=1000)
    args = parser.parse_args(argv)
    if not 1 <= args.interval_hours <= 720:
        parser.error("interval-hours must be between 1 and 720")
    if not 1 <= args.limit <= 10000:
        parser.error("limit must be between 1 and 10000")
    if args.tenant_id is not None and args.tenant_id <= 0:
        parser.error("tenant-id must be positive")
    logging.basicConfig(level=logging.INFO)
    stop = threading.Event()
    previous = {}

    def request_stop(signum, frame):
        stop.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            previous[sig] = signal.signal(sig, request_stop)
        except ValueError:  # Signal handlers can only be installed by the main thread.
            pass
    engine = None
    try:
        engine = make_engine(Settings())
        factory = session_factory(engine)
        run_loop(
            factory,
            once=args.once,
            dry_run=args.dry_run,
            interval_hours=args.interval_hours,
            tenant_id=args.tenant_id,
            limit=args.limit,
            stop_event=stop,
            on_result=lambda result: logging.info("Reservation cleanup: %s", json.dumps(result, sort_keys=True)),
        )
        return 0
    finally:
        try:
            if engine is not None:
                engine.dispose()
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)


if __name__ == "__main__":
    main()
