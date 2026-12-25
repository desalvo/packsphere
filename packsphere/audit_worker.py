"""Independent audit-retention worker with graceful lifecycle and bounded polling."""

import argparse
import os
from contextlib import nullcontext

from .writer_fencing import coordinated_writer_lock, writer_lock_key
import logging
import signal
import threading

from .config import Settings
from .db import make_engine, session_factory
from .audit import periodic_purge


def run_loop(
    factory,
    *,
    once=False,
    interval_hours=24,
    stop_event=None,
    sleep=None,
    on_result=None,
    fencing_engine=None,
    fencing_resource=None,
):
    if isinstance(interval_hours, bool) or not isinstance(interval_hours, int) or not 1 <= interval_hours <= 720:
        raise ValueError("interval-hours must be between 1 and 720")
    stop_event = stop_event if stop_event is not None else threading.Event()
    sleep = sleep if sleep is not None else stop_event.wait
    if (fencing_engine is None) != (fencing_resource is None):
        raise ValueError("Audit fencing engine and resource must be configured together")
    cycles = 0
    while not stop_event.is_set():
        guard = (
            coordinated_writer_lock(fencing_engine, fencing_resource)
            if fencing_engine is not None
            else nullcontext(lambda: None)
        )
        with guard as assert_lock:
            assert_lock()
            count = periodic_purge(factory)
            assert_lock()
        cycles += 1
        if on_result:
            on_result(count)
        if once or stop_event.is_set():
            break
        sleep(interval_hours * 3600)
    return cycles


def main(argv=None):
    parser = argparse.ArgumentParser(description="PackSphere audit retention worker")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--interval-hours", type=int, default=24)
    args = parser.parse_args(argv)
    if not 1 <= args.interval_hours <= 720:
        parser.error("interval-hours must be between 1 and 720")
    logging.basicConfig(level=logging.INFO)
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
        engine = make_engine(Settings())
        fence_resource = os.environ.get("PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE")
        if fence_resource is not None:
            writer_lock_key(fence_resource)
            if engine.dialect.name != "postgresql":
                raise RuntimeError("Recovery writer fencing requires PostgreSQL")
        run_loop(
            session_factory(engine),
            once=args.once,
            **({"fencing_engine": engine, "fencing_resource": fence_resource} if fence_resource is not None else {}),
            interval_hours=args.interval_hours,
            stop_event=stop,
            on_result=lambda count: logging.info("Audit records purged: %d", count),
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
