"""Fail-closed distributed scheduler transaction regression."""

from datetime import datetime, timezone
from unittest.mock import Mock
import pytest
from packsphere import oci_replica_scheduler as scheduler

NOW = datetime(2026, 10, 16, tzinfo=timezone.utc)


def database():
    db = Mock()
    db.bind.dialect.name = "postgresql"
    db.scalars.return_value = []
    return db


def test_history_failure_rolls_back_transaction(tmp_path):
    db = database()
    (tmp_path / "oci-replicas").mkdir()
    db.scalars.side_effect = RuntimeError("database disconnected")
    with pytest.raises(RuntimeError, match="database disconnected"):
        scheduler.enqueue_due(db, tmp_path, now=NOW)
    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_partial_batch_insert_failure_rolls_back(tmp_path, monkeypatch):
    directory = tmp_path / "oci-replicas"
    directory.mkdir()
    for name in ("first", "second"):
        (directory / (name + ".json")).write_text("{}")
    monkeypatch.setattr(scheduler, "load_definition", lambda root, name: {"interval_seconds": 600})
    db = database()
    db.flush.side_effect = [None, RuntimeError("insert failed")]
    with pytest.raises(RuntimeError, match="insert failed"):
        scheduler.enqueue_due(db, tmp_path, now=NOW)
    assert db.add.call_count == 2
    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_successful_batch_commits_once(tmp_path, monkeypatch):
    directory = tmp_path / "oci-replicas"
    directory.mkdir()
    (directory / "first.json").write_text("{}")
    monkeypatch.setattr(scheduler, "load_definition", lambda root, name: {"interval_seconds": 600})
    db = database()
    db.add.side_effect = lambda job: setattr(job, "id", 57)
    assert scheduler.enqueue_due(db, tmp_path, now=NOW) == [57]
    db.commit.assert_called_once()
    db.rollback.assert_not_called()
