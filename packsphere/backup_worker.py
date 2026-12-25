"""Scheduled backup lifecycle: complete a cycle before draining on shutdown.

Run as a single leader; optional cooperative writer fencing covers the full cycle.
"""

import argparse
import os
from contextlib import nullcontext

from .writer_fencing import coordinated_writer_lock, writer_lock_key
import logging
import signal
import threading

from .config import Settings
from .db import Base, BackupRecord, make_engine, session_factory
from .backups import create_backup, cleanup, replicate_backup
from .audit import periodic_purge


def backup_cycle(settings, factory, *, fencing_engine=None, fencing_resource=None):
    """Execute a full cycle or raise, without claiming partial success."""
    if (fencing_engine is None) != (fencing_resource is None):
        raise ValueError("Backup fencing engine and resource must be configured together")
    guard = (
        coordinated_writer_lock(fencing_engine, fencing_resource)
        if fencing_engine is not None
        else nullcontext(lambda: None)
    )
    with guard as assert_lock:
        return _backup_cycle_locked(settings, factory, assert_lock)


def _backup_cycle_locked(settings, factory, assert_lock):
    assert_lock()
    ident = create_backup(settings, factory)
    assert_lock()
    with factory() as db:
        record = db.get(BackupRecord, ident)
        if record is None:
            raise RuntimeError("New backup record not found")
        filename = record.filename
    replicate_backup(settings, filename)
    assert_lock()
    cleanup(settings, factory, dry_run=False)
    assert_lock()
    periodic_purge(factory)
    assert_lock()
    return ident


def run_loop(
    settings,
    factory,
    *,
    once=False,
    stop_event=None,
    sleep=None,
    on_result=None,
    on_error=None,
    fencing_engine=None,
    fencing_resource=None,
):
    stop_event = stop_event if stop_event is not None else threading.Event()
    sleep = sleep if sleep is not None else stop_event.wait
    interval = settings.backup_interval_hours
    if isinstance(interval, bool) or not isinstance(interval, (int, float)) or not 1 <= interval <= 720:
        raise ValueError("backup_interval_hours must be between 1 and 720")
    if (fencing_engine is None) != (fencing_resource is None):
        raise ValueError("Backup fencing engine and resource must be configured together")
    cycles = 0
    while not stop_event.is_set():
        try:
            options = (
                {"fencing_engine": fencing_engine, "fencing_resource": fencing_resource}
                if fencing_engine is not None
                else {}
            )
            ident = backup_cycle(settings, factory, **options)
            cycles += 1
            if on_result:
                on_result(ident)
        except Exception as exc:
            if on_error:
                on_error(exc)
            if once:
                raise
        if once or stop_event.is_set():
            break
        sleep(interval * 3600)
    return cycles


def main(argv=None):
    parser = argparse.ArgumentParser(description="PackSphere scheduled database backups")
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args(argv)
    settings = Settings()
    logging.basicConfig(level=logging.INFO)
    if not settings.backup_enabled:
        return 0
    stop = threading.Event()
    previous = {}

    def request_stop(signum, frame):
        stop.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            previous[sig] = signal.signal(sig, request_stop)
        except ValueError:
            pass
    engine = None
    try:
        engine = make_engine(settings)
        Base.metadata.create_all(engine)
        factory = session_factory(engine)
        fence_resource = os.environ.get("PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE")
        if fence_resource is not None:
            writer_lock_key(fence_resource)
            if engine.dialect.name != "postgresql":
                raise RuntimeError("Recovery writer fencing requires PostgreSQL")
        run_loop(
            settings,
            factory,
            once=args.once,
            stop_event=stop,
            **({"fencing_engine": engine, "fencing_resource": fence_resource} if fence_resource is not None else {}),
            on_result=lambda ident: logging.info("Completed backup cycle id=%s", ident),
            on_error=lambda exc: logging.exception("Scheduled backup cycle failed"),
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
