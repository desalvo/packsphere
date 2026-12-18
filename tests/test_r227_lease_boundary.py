"""An expired lease is never admitted as a still-running worker."""

from datetime import datetime, timezone, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, GlobalJob
from packsphere.jobqueue import enqueue, claim, recover_expired, renew, finish


def test_exact_deadline_recovers_and_rejects_old_owner(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'boundary.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        job_id = enqueue(session, "backup", {})
        job = claim(session)
        old_token = job.lease_token
        deadline = datetime.now(timezone.utc) + timedelta(seconds=100)
        job.lease_until = deadline
        session.commit()
        assert recover_expired(session, now=deadline) == 1
        session.commit()
        assert renew(session, job_id, token=old_token) is False
        assert finish(session, job_id, token=old_token) is False
        new_job = claim(session)
        assert new_job.id == job_id
        assert new_job.lease_token != old_token
    engine.dispose()
