"""Outbox worker graceful drain and bounded dispatch tests."""

import signal
import threading
from unittest.mock import Mock

import pytest

from packsphere import worker


def test_stop_before_first_batch(monkeypatch):
    dispatch = Mock()
    monkeypatch.setattr(worker, "dispatch_batch", dispatch)
    stop = threading.Event()
    stop.set()
    worker.run_loop(object(), stop=stop)
    dispatch.assert_not_called()


def test_stop_during_batch_stops_before_next(monkeypatch):
    stop = threading.Event()
    seen = []

    def dispatch(*args, **kwargs):
        seen.append(kwargs)
        stop.set()
        return 1

    monkeypatch.setattr(worker, "dispatch_batch", dispatch)
    monkeypatch.setattr(worker, "outbox_stats", lambda sf: {"delivered": 1})
    worker.run_loop(object(), stop=stop, interval=0.01, limit=8)
    assert len(seen) == 1 and seen[0]["limit"] == 8


def test_once_dispatches_exactly_one_batch(monkeypatch):
    calls = []
    monkeypatch.setattr(worker, "dispatch_batch", lambda *a, **k: calls.append(1) or 0)
    monkeypatch.setattr(worker, "outbox_stats", lambda sf: {})
    worker.run_loop(object(), once=True)
    assert calls == [1]


def test_once_propagates_database_failures(monkeypatch):
    def broken(*a, **k):
        raise RuntimeError("DB unavailable")

    monkeypatch.setattr(worker, "dispatch_batch", broken)
    with pytest.raises(RuntimeError, match="DB unavailable"):
        worker.run_loop(object(), once=True)


@pytest.mark.parametrize("interval,limit", [(0, 1), (-1, 1), (1, 0), (1, 1001)])
def test_invalid_configuration(interval, limit):
    with pytest.raises(ValueError):
        worker.run_loop(object(), interval=interval, limit=limit)


def test_main_shutdown_disposes_engine_and_restores_handlers(monkeypatch):
    engine = Mock()
    monkeypatch.setattr(worker, "Settings", lambda: object())
    monkeypatch.setattr(worker, "make_engine", lambda _: engine)
    monkeypatch.setattr(worker, "session_factory", lambda _: object())
    handlers = {signal.SIGTERM: object(), signal.SIGINT: object()}
    installed = {}
    monkeypatch.setattr(worker.signal, "getsignal", lambda sig: handlers[sig])
    monkeypatch.setattr(worker.signal, "signal", lambda sig, h: installed.__setitem__(sig, h))

    def run(*args, **kwargs):
        installed[signal.SIGTERM](signal.SIGTERM, None)
        assert kwargs["stop"].is_set()

    monkeypatch.setattr(worker, "run_loop", run)
    worker.main(["--once"])
    engine.dispose.assert_called_once()
    assert installed == handlers
