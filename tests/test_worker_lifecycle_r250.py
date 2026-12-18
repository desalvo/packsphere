import threading
from types import SimpleNamespace
from unittest.mock import patch, MagicMock
import pytest
from packsphere import audit_worker, backup_worker

SETTINGS = SimpleNamespace(backup_interval_hours=1)


@pytest.mark.parametrize(
    "module,method,kwargs",
    [
        (audit_worker, "periodic_purge", {"interval_hours": 1}),
        (backup_worker, "backup_cycle", {}),
    ],
)
def test_worker_drains_after_current_cycle(module, method, kwargs):
    stop = threading.Event()
    with patch.object(module, method, side_effect=lambda *a: stop.set() or 4) as job:
        args = (object(),) if module is audit_worker else (SETTINGS, object())
        assert module.run_loop(*args, stop_event=stop, sleep=lambda _: pytest.fail("sleep after signal"), **kwargs) == 1
        job.assert_called_once()


@pytest.mark.parametrize("module,method", [(audit_worker, "periodic_purge"), (backup_worker, "backup_cycle")])
def test_worker_does_not_run_after_stop_during_wait(module, method):
    stop = threading.Event()
    with patch.object(module, method, return_value=2) as job:
        args = (object(),) if module is audit_worker else (SETTINGS, object())
        assert module.run_loop(*args, stop_event=stop, sleep=lambda _: stop.set()) == 1
        job.assert_called_once()


@pytest.mark.parametrize("module,method", [(audit_worker, "periodic_purge"), (backup_worker, "backup_cycle")])
def test_worker_stopped_before_start(module, method):
    stop = threading.Event()
    stop.set()
    with patch.object(module, method) as job:
        args = (object(),) if module is audit_worker else (SETTINGS, object())
        assert module.run_loop(*args, stop_event=stop) == 0
        job.assert_not_called()


def test_audit_errors_do_not_claim_success():
    with patch.object(audit_worker, "periodic_purge", side_effect=RuntimeError("db")):
        with pytest.raises(RuntimeError, match="db"):
            audit_worker.run_loop(object(), once=True, on_result=lambda _: pytest.fail("false success"))


def test_backup_once_propagates_errors():
    with patch.object(backup_worker, "backup_cycle", side_effect=RuntimeError("failed")):
        with pytest.raises(RuntimeError, match="failed"):
            backup_worker.run_loop(SETTINGS, object(), once=True)


def test_backup_periodic_continues_after_error():
    stop = threading.Event()
    errors = []
    with patch.object(backup_worker, "backup_cycle", side_effect=[RuntimeError("failed"), 11]) as job:

        def sleep(_):
            if job.call_count == 2:
                stop.set()

        assert backup_worker.run_loop(SETTINGS, object(), stop_event=stop, sleep=sleep, on_error=errors.append) == 1
    assert len(errors) == 1


def test_backup_cycle_uses_record_before_replication():
    factory = MagicMock()
    factory.return_value.__enter__.return_value.get.return_value.filename = "backup.tar"
    with (
        patch.object(backup_worker, "create_backup", return_value=13),
        patch.object(backup_worker, "replicate_backup") as replicate,
        patch.object(backup_worker, "cleanup") as cleanup,
        patch.object(backup_worker, "periodic_purge") as purge,
    ):
        assert backup_worker.backup_cycle(object(), factory) == 13
        replicate.assert_called_once()
        cleanup.assert_called_once()
        purge.assert_called_once()


@pytest.mark.parametrize("bad", [0, 721, True, -2])
def test_audit_bad_intervals(bad):
    with pytest.raises(ValueError):
        audit_worker.run_loop(object(), interval_hours=bad)
