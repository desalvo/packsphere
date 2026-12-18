import json
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from packsphere import oci_replica_scheduler as scheduler


def make_db(history):
    db = Mock()
    db.bind.dialect.name = "postgresql"
    db.scalars.return_value = history
    db.add.side_effect = lambda job: setattr(job, "id", 42)
    return db


def test_unknown_latest_status_is_fail_closed(tmp_path, monkeypatch):
    d = tmp_path / "oci-replicas"
    d.mkdir()
    (d / "alpha.json").write_text("{}")
    monkeypatch.setattr(scheduler, "load_definition", lambda root, name: {"interval_seconds": 600})
    now = datetime(2026, 10, 16, tzinfo=timezone.utc)
    db = make_db(
        [
            SimpleNamespace(
                payload=json.dumps({"name": "alpha"}), status="unexpected", created_at=now - timedelta(days=1)
            )
        ]
    )
    assert scheduler.enqueue_due(db, tmp_path, now=now) == []
    db.add.assert_not_called()


def test_invalid_history_name_cannot_affect_valid_replica(tmp_path, monkeypatch):
    d = tmp_path / "oci-replicas"
    d.mkdir()
    (d / "alpha.json").write_text("{}")
    monkeypatch.setattr(scheduler, "load_definition", lambda root, name: {"interval_seconds": 600})
    db = make_db([SimpleNamespace(payload=json.dumps({"name": "../alpha"}), status="running")])
    assert scheduler.enqueue_due(db, tmp_path) == [42]


def test_naive_clock_rejected_without_db_access(tmp_path):
    db = make_db([])
    with pytest.raises(ValueError, match="timezone-aware"):
        scheduler.enqueue_due(db, tmp_path, now=datetime(2026, 10, 16))
    db.execute.assert_not_called()
