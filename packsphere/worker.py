"""Run the transactional-outbox dispatcher with graceful service shutdown."""

import argparse
import logging
import signal
import threading

from .config import Settings
from .db import make_engine, session_factory
from .outbox import dispatch_batch, outbox_stats
from .writer_fencing import WriterFenceBusy


def run_loop(factory, *, once=False, interval=5.0, limit=100, stop=None):
    """Drain in-flight batches on stop; never interrupt a database transaction."""
    if not 0 < interval or not 1 <= limit <= 1000:
        raise ValueError("Invalid outbox interval or batch limit")
    stop = stop if stop is not None else threading.Event()
    while not stop.is_set():
        try:
            done = dispatch_batch(factory, limit=limit, raise_on_error=False)
            logging.info("Outbox delivered=%s stats=%s", done, outbox_stats(factory))
        except WriterFenceBusy:
            if once:
                raise
            logging.info("Outbox dispatch deferred during coordinated capture")
        except Exception:
            logging.exception("Outbox batch failed, will retry")
            if once:
                raise
        if once:
            return
        stop.wait(interval)


def main(argv=None):
    parser = argparse.ArgumentParser(description="PackSphere outbox dispatcher")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--interval", type=float, default=5)
    parser.add_argument("--limit", type=int, default=100)
    args = parser.parse_args(argv)
    if not 0 < args.interval or not 1 <= args.limit <= 1000:
        parser.error("--interval must be positive and --limit must be between 1 and 1000")
    logging.basicConfig(level=logging.INFO)
    stop = threading.Event()
    old_handlers = {}
    for sig in (signal.SIGTERM, signal.SIGINT):
        old_handlers[sig] = signal.getsignal(sig)
        signal.signal(sig, lambda _signum, _frame: stop.set())
    engine = None
    try:
        engine = make_engine(Settings())
        run_loop(session_factory(engine), once=args.once, interval=args.interval, limit=args.limit, stop=stop)
    finally:
        if engine is not None:
            engine.dispose()
        for sig, handler in old_handlers.items():
            signal.signal(sig, handler)


if __name__ == "__main__":
    main()
