"""Scheduler must scan the queue once and admit only eligible replicas."""

import json
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
from unittest.mock import Mock
from packsphere import oci_replica_scheduler as scheduler


def test_batch_schedule_once_and_throttle(tmp_path, monkeypatch):
    directory = tmp_path / "oci-replicas"
    directory.mkdir()
    for name in ("due", "running", "recent", "disabled"):
        (directory / (name + ".json")).write_text("{}")
    monkeypatch.setattr(
        scheduler, "load_definition", lambda root, name: {"interval_seconds": None if name == "disabled" else 600}
    )
    now = datetime(2026, 10, 16, tzinfo=timezone.utc)

    def old(name, status, minutes):
        return SimpleNamespace(
            payload=json.dumps({"name": name}), status=status, created_at=now - timedelta(minutes=minutes)
        )

    prior = [old("running", "running", 20), old("recent", "completed", 1), old("due", "completed", 20)]
    db = Mock()
    db.bind.dialect.name = "postgresql"
    db.scalars.return_value = prior
    next_id = iter((101,))

    def add(job):
        job.id = next(next_id)

    db.add.side_effect = add
    assert scheduler.enqueue_due(db, tmp_path, now=now) == [101]
    assert db.scalars.call_count == 1
    assert db.add.call_count == 1
    assert json.loads(db.add.call_args.args[0].payload)["name"] == "due"
    db.commit.assert_called_once()


def test_bad_payload_and_dry_runs_are_not_throttles(tmp_path, monkeypatch):
    directory = tmp_path / "oci-replicas"
    directory.mkdir()
    (directory / "foo.json").write_text("{}")
    monkeypatch.setattr(scheduler, "load_definition", lambda root, name: {"interval_seconds": 600})
    db = Mock()
    db.bind.dialect.name = "postgresql"
    db.scalars.return_value = [
        SimpleNamespace(payload="[]", status="running"),
        SimpleNamespace(payload="invalid", status="running"),
        SimpleNamespace(payload='{"name":"foo","dry_run":true}', status="running"),
    ]
    db.add.side_effect = lambda job: setattr(job, "id", 7)
    assert scheduler.enqueue_due(db, tmp_path) == [7]


def test_old_pending_job_does_not_block_newer_completed_replica(tmp_path, monkeypatch):
    directory = tmp_path / "oci-replicas"
    directory.mkdir()
    (directory / "alpha.json").write_text("{}")
    monkeypatch.setattr(scheduler, "load_definition", lambda root, name: {"interval_seconds": 600})
    now = datetime(2026, 10, 16, tzinfo=timezone.utc)

    def history(status, minutes):
        return SimpleNamespace(
            payload=json.dumps({"name": "alpha"}), status=status, created_at=now - timedelta(minutes=minutes)
        )

    db = Mock()
    db.bind.dialect.name = "postgresql"
    db.scalars.return_value = [history("completed", 30), history("queued", 80)]
    db.add.side_effect = lambda job: setattr(job, "id", 88)
    assert scheduler.enqueue_due(db, tmp_path, now=now) == [88]


def test_newest_pending_job_blocks_regardless_of_older_success(tmp_path, monkeypatch):
    directory = tmp_path / "oci-replicas"
    directory.mkdir()
    (directory / "alpha.json").write_text("{}")
    monkeypatch.setattr(scheduler, "load_definition", lambda root, name: {"interval_seconds": 600})
    now = datetime(2026, 10, 16, tzinfo=timezone.utc)

    def history(status, minutes):
        return SimpleNamespace(
            payload=json.dumps({"name": "alpha"}), status=status, created_at=now - timedelta(minutes=minutes)
        )

    db = Mock()
    db.bind.dialect.name = "postgresql"
    db.scalars.return_value = [history("running", 1), history("completed", 50)]
    assert scheduler.enqueue_due(db, tmp_path, now=now) == []
    db.add.assert_not_called()
