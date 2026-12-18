"""Graceful drain during Kubernetes rolling updates or node termination."""

import signal
import threading
from packsphere.queue_worker import install_shutdown_handlers, should_continue


def test_signal_handlers_stop_new_admission_without_raising():
    stop = threading.Event()
    handlers = {}
    install_shutdown_handlers(stop, register=lambda sig, cb: handlers.setdefault(sig, cb))
    assert not stop.is_set()
    assert should_continue(shutdown_event=stop)
    assert signal.SIGTERM in handlers and signal.SIGINT in handlers
    handlers[signal.SIGTERM](signal.SIGTERM, None)
    assert stop.is_set()
    assert not should_continue(shutdown_event=stop)


def test_sigint_requests_graceful_drain():
    stop = threading.Event()
    handlers = {}
    install_shutdown_handlers(stop, register=lambda sig, cb: handlers.setdefault(sig, cb))
    handlers[signal.SIGINT](signal.SIGINT, None)
    assert stop.is_set()


def test_once_mode_exits_even_without_signal():
    assert not should_continue(shutdown_event=threading.Event(), once=True)
