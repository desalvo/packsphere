from datetime import timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, GlobalJob
from packsphere.jobqueue import enqueue, claim, renew, finish, utcnow


def test_old_worker_cannot_renew_or_finish_reclaimed_job(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'fencing.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        jid = enqueue(db, "backup", {})
        first = claim(db)
        original = first.lease_token
        assert original and not renew(db, jid) and not finish(db, jid)
        first.lease_until = utcnow() - timedelta(seconds=1)
        db.commit()
        second = claim(db)
        assert second.id == jid and second.lease_token != original
        assert not renew(db, jid, token=original)
        assert not finish(db, jid, token=original)
        assert db.get(GlobalJob, jid).status == "running"
        assert renew(db, jid, token=second.lease_token)
        assert finish(db, jid, token=second.lease_token)
        assert not finish(db, jid, token=second.lease_token)
