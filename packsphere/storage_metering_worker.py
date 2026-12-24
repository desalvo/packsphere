"""Managed hourly storage observation with restart-safe ledger identity."""

from __future__ import annotations

import argparse
from contextlib import nullcontext
import json
import logging
import os
import signal
import threading

from sqlalchemy.exc import SQLAlchemyError

from .config import Settings
from .db import make_engine, session_factory
from .storage_metering import sample_current_hour
from .storage_integration import sample_integrated
from .publish_metering import reconcile_publishes
from .writer_fencing import coordinated_writer_lock, writer_lock_key


def run_loop(
    factory,
    root,
    *,
    once=False,
    interval_seconds=300,
    limit=1000,
    dry_run=False,
    integrated=False,
    stop=None,
    on_result=None,
    on_error=None,
    fencing_engine=None,
    fencing_resource=None,
):
    if (
        type(interval_seconds) is not int
        or not 1 <= interval_seconds <= 3600
        or type(limit) is not int
        or not 1 <= limit <= 10000
        or type(integrated) is not bool
        or type(dry_run) is not bool
    ):
        raise ValueError("Invalid worker options")
    if (fencing_engine is None) != (fencing_resource is None):
        raise ValueError("Fencing engine and resource must be configured together")
    stop = stop if stop is not None else threading.Event()
    completed = 0
    while not stop.is_set():
        try:
            guard = (
                coordinated_writer_lock(fencing_engine, fencing_resource)
                if fencing_engine is not None and not dry_run
                else nullcontext(lambda: None)
            )
            with guard as assert_lock:
                assert_lock()
                sample = sample_integrated if integrated else sample_current_hour
                result = sample(factory, root, limit=limit, dry_run=dry_run)
                result["publish_recovery"] = reconcile_publishes(factory, root, limit=limit, dry_run=dry_run)
                assert_lock()
            completed += 1
            if on_result:
                on_result(result)
        except Exception as exc:
            if on_error:
                on_error(exc)
            if once:
                raise
        if once:
            break
        stop.wait(interval_seconds)
    return completed


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true")
    parser.add_argument(
        "--integrated", action="store_true",
        help="Enroll tenants from next full UTC hour and settle completed hours using persisted upload changes",
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--interval-seconds", type=int, default=300)
    parser.add_argument("--limit", type=int, default=1000)
    args = parser.parse_args(argv)
    if not 1 <= args.interval_seconds <= 3600 or not 1 <= args.limit <= 10000:
        parser.error("Invalid interval or tenant page size")
    logging.basicConfig(level=logging.INFO)
    stop, old, engine = threading.Event(), {}, None

    def request_stop(signum, frame):
        stop.set()

    try:
        for sig in (signal.SIGTERM, signal.SIGINT):
            old[sig] = signal.signal(sig, request_stop)
        settings = Settings()
        engine = make_engine(settings)
        factory = session_factory(engine)
        resource = os.environ.get("PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE")
        if resource is not None:
            writer_lock_key(resource)
            if engine.dialect.name != "postgresql":
                raise ValueError("Recovery fencing requires PostgreSQL")
        run_loop(
            factory,
            settings.storage_root,
            once=args.once,
            integrated=args.integrated,
            interval_seconds=args.interval_seconds,
            limit=args.limit,
            dry_run=args.dry_run,
            stop=stop,
            on_result=lambda value: logging.info("Storage snapshot: %s", json.dumps(value, sort_keys=True)),
            on_error=lambda exc: logging.error("Storage snapshot failed: %s", type(exc).__name__),
            **({"fencing_engine": engine, "fencing_resource": resource} if resource is not None else {}),
        )
        return 0
    except (ValueError, OSError, RuntimeError, SQLAlchemyError):
        parser.exit(2, "Storage metering worker failed\n")
    finally:
        if engine is not None:
            engine.dispose()
        for sig, handler in old.items():
            signal.signal(sig, handler)


if __name__ == "__main__":
    raise SystemExit(main())
