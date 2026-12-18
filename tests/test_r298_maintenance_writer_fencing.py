"""Cooperative fencing for backup, retention and queue maintenance paths."""

from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from packsphere import backup_worker, audit_worker


@contextmanager
def fence_probe(events):
    events.append("lock-enter")

    def assert_lock():
        events.append("lock-check")

    try:
        yield assert_lock
    finally:
        events.append("lock-exit")


def test_backup_cycle_holds_fence_across_all_mutations():
    events = []
    factory = MagicMock()
    factory.return_value.__enter__.return_value.get.return_value.filename = "backup.dump"
    with (
        patch.object(backup_worker, "coordinated_writer_lock", side_effect=lambda *_: fence_probe(events)),
        patch.object(backup_worker, "create_backup", side_effect=lambda *_: events.append("create") or 17),
        patch.object(backup_worker, "replicate_backup", side_effect=lambda *_: events.append("replicate")),
        patch.object(backup_worker, "cleanup", side_effect=lambda *a, **kw: events.append("cleanup")),
        patch.object(backup_worker, "periodic_purge", side_effect=lambda *_: events.append("audit")),
    ):
        assert backup_worker.backup_cycle(object(), factory, fencing_engine=object(), fencing_resource="shared") == 17
    assert events[0] == "lock-enter" and events[-1] == "lock-exit"
    assert [e for e in events if e in ("create", "replicate", "cleanup", "audit")] == [
        "create",
        "replicate",
        "cleanup",
        "audit",
    ]
    assert events.count("lock-check") == 5


def test_backup_fence_failure_prevents_mutation():
    with (
        patch.object(backup_worker, "coordinated_writer_lock", side_effect=RuntimeError("capture busy")),
        patch.object(backup_worker, "create_backup") as create,
    ):
        with pytest.raises(RuntimeError, match="capture busy"):
            backup_worker.backup_cycle(object(), object(), fencing_engine=object(), fencing_resource="shared")
        create.assert_not_called()


@pytest.mark.parametrize("engine,resource", [(object(), None), (None, "shared")])
def test_backup_rejects_partial_fencing(engine, resource):
    with pytest.raises(ValueError, match="configured together"):
        backup_worker.backup_cycle(object(), object(), fencing_engine=engine, fencing_resource=resource)


def test_backup_loop_forwards_fencing():
    engine = object()
    with patch.object(backup_worker, "backup_cycle", return_value=19) as cycle:
        assert (
            backup_worker.run_loop(
                SimpleNamespace(backup_interval_hours=1),
                object(),
                once=True,
                fencing_engine=engine,
                fencing_resource="shared",
            )
            == 1
        )
    assert cycle.call_args.kwargs == {"fencing_engine": engine, "fencing_resource": "shared"}


def test_audit_worker_holds_fence_during_purge():
    events = []
    with (
        patch.object(audit_worker, "coordinated_writer_lock", side_effect=lambda *_: fence_probe(events)),
        patch.object(audit_worker, "periodic_purge", side_effect=lambda *_: events.append("purge") or 3),
    ):
        assert audit_worker.run_loop(object(), once=True, fencing_engine=object(), fencing_resource="shared") == 1
    assert events == ["lock-enter", "lock-check", "purge", "lock-check", "lock-exit"]


def test_audit_fence_failure_prevents_purge():
    with (
        patch.object(audit_worker, "coordinated_writer_lock", side_effect=RuntimeError("capture busy")),
        patch.object(audit_worker, "periodic_purge") as purge,
    ):
        with pytest.raises(RuntimeError, match="capture busy"):
            audit_worker.run_loop(object(), once=True, fencing_engine=object(), fencing_resource="shared")
        purge.assert_not_called()


@pytest.mark.parametrize("engine,resource", [(object(), None), (None, "shared")])
def test_audit_rejects_partial_fencing(engine, resource):
    with pytest.raises(ValueError, match="configured together"):
        audit_worker.run_loop(object(), once=True, fencing_engine=engine, fencing_resource=resource)


def test_queued_backup_holds_fence_through_creation():
    from packsphere import queue_worker

    events = []
    with (
        patch("packsphere.writer_fencing.coordinated_writer_lock", side_effect=lambda *_: fence_probe(events)),
        patch.object(queue_worker, "create_backup", side_effect=lambda *_: events.append("create") or 33),
    ):
        assert queue_worker.run_queued_backup(object(), object(), engine=object(), fencing_resource="shared") == 33
    assert events == ["lock-enter", "lock-check", "create", "lock-check", "lock-exit"]


def test_queued_backup_busy_does_not_create():
    from packsphere import queue_worker

    with (
        patch("packsphere.writer_fencing.coordinated_writer_lock", side_effect=RuntimeError("capture busy")),
        patch.object(queue_worker, "create_backup") as create,
    ):
        with pytest.raises(RuntimeError, match="capture busy"):
            queue_worker.run_queued_backup(object(), object(), engine=object(), fencing_resource="shared")
    create.assert_not_called()


@pytest.mark.parametrize("engine,resource", [(object(), None), (None, "shared")])
def test_queued_backup_rejects_partial_fencing(engine, resource):
    from packsphere import queue_worker

    with pytest.raises(ValueError, match="configured together"):
        queue_worker.run_queued_backup(object(), object(), engine=engine, fencing_resource=resource)
