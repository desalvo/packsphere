"""HA lease clock regression tests."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base
from packsphere import jobqueue as q


def test_database_clock_used_on_postgresql():
    frozen = datetime(2035, 1, 2, tzinfo=timezone.utc)
    db = Mock()
    db.bind.dialect.name = "postgresql"
    db.scalar.return_value = frozen
    assert q.lease_now(db) == frozen
    assert "clock_timestamp()" in str(db.scalar.call_args.args[0])


def test_naive_database_clock_is_interpreted_as_utc():
    db = Mock()
    db.bind.dialect.name = "postgresql"
    db.scalar.return_value = datetime(2035, 1, 2)
    assert q.lease_now(db).tzinfo == timezone.utc


def test_sqlite_uses_local_dev_clock(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'q.db'}")
    Base.metadata.create_all(engine)
    frozen = datetime(2035, 1, 2, tzinfo=timezone.utc)
    monkeypatch.setattr(q, "utcnow", lambda: frozen)
    with Session(engine) as db:
        assert q.lease_now(db) == frozen
        identity = q.enqueue(db, "backup", {})
        claimed = q.claim(db, lease_seconds=60)
        assert claimed.id == identity
        assert q.aware_utc(claimed.lease_until) == frozen + timedelta(seconds=60)


def test_timestamp_normalization():
    value = datetime(2035, 1, 2)
    assert q.aware_utc(value) == value.replace(tzinfo=timezone.utc)
    assert q.aware_utc(None) is None
