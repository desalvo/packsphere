"""Scheduled verified publication recovery. Never creates or deletes storage objects.

The default is a dry-run. Applying recoveries requires explicit --apply-verified.
Every pass commits only previously verified journal state transitions; unresolved
records cause an alert-capable exit status for one-shot invocations.
"""

from __future__ import annotations

import argparse
import json
import logging
import signal
import threading
from pathlib import Path

from .config import Settings
from .db import make_engine, session_factory
from .publication_journal import recover_verified_artifacts, recover_verified_oci
from .writer_fencing import WriterFenceBusy, guard_transaction


def sweep(
    factory,
    root: Path,
    *,
    tenant_id: int | None = None,
    age_seconds: int = 3600,
    limit: int = 1000,
    dry_run: bool = True,
    include_generic: bool = True,
    include_oci: bool = True,
):
    if type(dry_run) is not bool or type(limit) is not int or not 1 <= limit <= 10000:
        raise ValueError("Invalid worker options")
    if type(age_seconds) is not int or not 60 <= age_seconds <= 365 * 86400:
        raise ValueError("Invalid recovery age")
    if tenant_id is not None and (type(tenant_id) is not int or tenant_id <= 0):
        raise ValueError("Invalid tenant ID")
    if not include_generic and not include_oci:
        raise ValueError("At least one publication type is required")
    result = {
        "dry_run": dry_run,
        "age_seconds": age_seconds,
        "limit": limit,
        "scanned": 0,
        "verified": 0,
        "committed": 0,
        "unresolved": 0,
        "reports": {},
    }
    # Reserve capacity for both families before performing any write. The previous
    # generic-first loop could starve OCI indefinitely under a steady backlog.
    families = [
        (name, fn)
        for name, fn, enabled in (
            ("generic", recover_verified_artifacts, include_generic),
            ("oci", recover_verified_oci, include_oci),
        )
        if enabled
    ]
    if len(families) == 2:
        # Alternating which family gets the extra slot on odd budgets avoids
        # persistent bias while keeping a hard global scan ceiling.
        from datetime import datetime, timezone

        odd_to_oci = datetime.now(timezone.utc).toordinal() % 2 == 0
        generic_share = limit // 2 + (int(not odd_to_oci) if limit % 2 else 0)
        oci_share = limit - generic_share
        budgets = {"generic": generic_share, "oci": oci_share}
        if limit == 1:
            # A single entry cannot serve two types in one pass. The alternating
            # daily slot avoids starvation on repeated daily sweeps.
            budgets = {"generic": int(not odd_to_oci), "oci": int(odd_to_oci)}
    else:
        budgets = {families[0][0]: limit}
    # Recover both journal families inside the same database transaction.  A
    # failure in either verifier must never commit only half of the sweep.
    with factory() as session:
        try:
            guard_transaction(session, dry_run=dry_run)
            for name, fn in families:
                budget = budgets[name]
                if budget == 0:
                    continue
                report = fn(
                    session, root, tenant_id=tenant_id, older_than_seconds=age_seconds, limit=budget, dry_run=dry_run
                )
                result["reports"][name] = report
                result["scanned"] += report["scanned"]
                result["verified"] += report["verified"]
                result["committed"] += report["committed"]
                result["unresolved"] += sum(not entry["would_commit"] for entry in report["items"])
            if not dry_run:
                session.commit()
            else:
                session.rollback()
        except Exception:
            session.rollback()
            raise
    result["budgets"] = budgets
    return result


def run_periodic(
    factory,
    root: Path,
    *,
    stop_event=None,
    interval_seconds=86400,
    once=False,
    on_report=None,
    registry_settings=None,
    **options,
):
    """Run complete transactional sweeps, draining before the next sweep on shutdown.

    stop_event is also injectable to test shutdown without real operating-system signals.
    A stop request during a sweep never interrupts its database transaction.
    """
    if type(interval_seconds) is not int or not 1 <= interval_seconds <= 720 * 3600:
        raise ValueError("Invalid publication recovery interval")
    stop_event = stop_event if stop_event is not None else threading.Event()
    while not stop_event.is_set():
        try:
            from .registry_store import worker_checkout

            with worker_checkout(registry_settings, write=not options.get("dry_run", True)):
                result = sweep(factory, root, **options)
        except WriterFenceBusy:
            if once:
                raise
            logging.info("Publication recovery deferred during coordinated capture")
            stop_event.wait(min(30, interval_seconds))
            continue
        if on_report is not None:
            on_report(result)
        if once:
            return 2 if result["unresolved"] else 0
        if stop_event.wait(interval_seconds):
            break
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Safely reconcile published POSIX artifacts and OCI journal entries")
    parser.add_argument("--once", action="store_true", help="Perform one pass and exit")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--apply-verified", action="store_true", help="Confirm proven stored journal entries")
    action.add_argument("--dry-run", action="store_true", help="Preview only (default)")
    parser.add_argument("--interval-hours", type=int, default=24)
    parser.add_argument("--age-seconds", type=int, default=3600)
    parser.add_argument("--limit", type=int, default=1000)
    parser.add_argument("--tenant-id", type=int)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--oci-only", action="store_true")
    scope.add_argument("--generic-only", action="store_true")
    args = parser.parse_args(argv)
    if not 1 <= args.interval_hours <= 720:
        parser.error("interval-hours must be between 1 and 720")
    if not 60 <= args.age_seconds <= 365 * 86400:
        parser.error("age-seconds must be between 60 and 31536000")
    if not 1 <= args.limit <= 10000:
        parser.error("limit must be between 1 and 10000")
    if args.tenant_id is not None and args.tenant_id <= 0:
        parser.error("tenant-id must be positive")
    settings = Settings()
    backend = settings.storage_backend.lower()
    if backend not in ("local", "posix", "nfs", "cephfs") and not (backend == "s3" and args.oci_only):
        parser.error("POSIX recovery only. With S3 generic artifacts, use --oci-only for local OCI blobs.")
    logging.basicConfig(level=logging.INFO)
    engine = make_engine(settings)
    stop_event = threading.Event()
    prior_handlers = {}

    def request_stop(signum, frame):
        stop_event.set()

    try:
        # Only the main thread can install process signal handlers. Restoring them
        # in finally prevents accidental interference with embedded CLI invocations.
        if threading.current_thread() is threading.main_thread():
            for signum in (signal.SIGTERM, signal.SIGINT):
                prior_handlers[signum] = signal.getsignal(signum)
                signal.signal(signum, request_stop)
        factory = session_factory(engine)
        return run_periodic(
            factory,
            Path(settings.storage_root),
            registry_settings=settings,
            stop_event=stop_event,
            interval_seconds=args.interval_hours * 3600,
            once=args.once,
            on_report=lambda report: logging.info("Publication recovery: %s", json.dumps(report, sort_keys=True)),
            tenant_id=args.tenant_id,
            age_seconds=args.age_seconds,
            limit=args.limit,
            dry_run=not args.apply_verified,
            include_generic=not args.oci_only,
            include_oci=not args.generic_only,
        )
    finally:
        for signum, previous in prior_handlers.items():
            signal.signal(signum, previous)
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
