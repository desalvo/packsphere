import threading
from unittest.mock import Mock
import pytest
from packsphere import publication_recovery_worker as worker


def test_once_returns_unresolved_exit_code(monkeypatch, tmp_path):
    monkeypatch.setattr(worker, "sweep", lambda *args, **kwargs: {"unresolved": 2})
    assert worker.run_periodic(None, tmp_path, once=True) == 2
    monkeypatch.setattr(worker, "sweep", lambda *args, **kwargs: {"unresolved": 0})
    assert worker.run_periodic(None, tmp_path, once=True) == 0


def test_stop_after_complete_sweep(monkeypatch, tmp_path):
    stopped = threading.Event()
    called = []

    def complete_sweep(*args, **kwargs):
        called.append("complete")
        stopped.set()
        return {"unresolved": 0}

    monkeypatch.setattr(worker, "sweep", complete_sweep)
    assert (
        worker.run_periodic(
            None, tmp_path, stop_event=stopped, interval_seconds=1, on_report=lambda report: called.append("report")
        )
        == 0
    )
    assert called == ["complete", "report"]


def test_stop_before_first_sweep(monkeypatch, tmp_path):
    stopped = threading.Event()
    stopped.set()
    monkeypatch.setattr(worker, "sweep", Mock(side_effect=AssertionError("Unexpected sweep")))
    assert worker.run_periodic(None, tmp_path, stop_event=stopped) == 0


@pytest.mark.parametrize("value", [0, -1, True, 720 * 3600 + 1, 0.5])
def test_invalid_interval(value, tmp_path):
    with pytest.raises(ValueError):
        worker.run_periodic(None, tmp_path, interval_seconds=value)
