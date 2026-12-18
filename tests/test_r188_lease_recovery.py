"""A stale worker must not leave misleading lifecycle metadata."""

from datetime import timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, GlobalJob
from packsphere.jobqueue import enqueue, claim, recover_expired, utcnow, MAX_ATTEMPTS


def test_expired_lease_requeues_without_old_attempt_timestamps(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'q.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        identifier = enqueue(db, "work", {})
        first = claim(db)
        assert first.id == identifier
        first_token = first.lease_token
        first.lease_until = utcnow() - timedelta(seconds=10)
        first.finished_at = utcnow() - timedelta(seconds=20)
        db.commit()
        assert recover_expired(db) == 1
        job = db.get(GlobalJob, identifier)
        assert job.status == "queued"
        assert job.started_at is None
        assert job.finished_at is None
        assert job.lease_token is None
        db.commit()
        second = claim(db)
        assert second.id == identifier
        assert second.lease_token != first_token
        assert second.started_at is not None
        assert second.finished_at is None
    engine.dispose()


def test_terminal_expiry_records_final_timestamp(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'q.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        identifier = enqueue(db, "work", {})
        job = db.get(GlobalJob, identifier)
        now = utcnow()
        job.status = "running"
        job.attempts = MAX_ATTEMPTS
        job.lease_until = now - timedelta(seconds=1)
        job.lease_token = "stale"
        db.commit()
        assert recover_expired(db, now=now) == 1
        assert job.status == "failed"
        assert job.finished_at == now
        assert job.lease_token is None
        db.commit()
        assert claim(db) is None
    engine.dispose()
