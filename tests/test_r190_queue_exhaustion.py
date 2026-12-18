"""Exhausted queued work cannot be leased again after recovery/manual requeue."""

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, GlobalJob
from packsphere.jobqueue import enqueue, claim, MAX_ATTEMPTS


def test_exhausted_job_is_terminal_without_lease(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'db.sqlite'}")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        jid = enqueue(db, "test", {})
        job = db.get(GlobalJob, jid)
        job.attempts = MAX_ATTEMPTS
        db.commit()
        assert claim(db) is None
        db.refresh(job)
        assert job.status == "failed"
        assert job.lease_token is None
        assert job.lease_until is None
        assert job.finished_at is not None
    engine.dispose()


def test_exhausted_head_does_not_starve_next_job(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'db.sqlite'}")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        first = enqueue(db, "test", {})
        second = enqueue(db, "test", {})
        db.get(GlobalJob, first).attempts = MAX_ATTEMPTS
        db.commit()
        job = claim(db)
        assert job is not None and job.id == second
        assert db.get(GlobalJob, first).status == "failed"
    engine.dispose()
